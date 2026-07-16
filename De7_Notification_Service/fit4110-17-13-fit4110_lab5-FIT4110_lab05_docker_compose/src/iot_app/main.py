import os
import uuid
import threading
import requests
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

def _load_env_manually():
    config_dir = os.path.dirname(os.path.abspath(__file__))
    current_dir = config_dir
    env_path = None
    for _ in range(4):
        possible_path = os.path.join(current_dir, ".env")
        if os.path.exists(possible_path):
            env_path = possible_path
            break
        parent_dir = os.path.dirname(current_dir)
        if parent_dir == current_dir:
            break
        current_dir = parent_dir
        
    if env_path:
        print(f"[Config] Found and loading env file: {env_path}")
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, val = line.split('=', 1)
                    key = key.strip()
                    val = val.strip()
                    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                        val = val[1:-1]
                    os.environ[key] = val
    else:
        print("[Config] No .env file found in search path.")

_load_env_manually()

# Read environment variables
SERVICE_NAME = os.getenv("SERVICE_NAME", "notification-service")
SERVICE_VERSION = os.getenv("SERVICE_VERSION", "0.5.0")
AUTH_TOKEN = os.getenv("AUTH_TOKEN", "local-dev-token")

app = FastAPI(
    title="FIT4110 Lab 05 - Notification Service",
    version=SERVICE_VERSION,
    description="Notification Service API which receives alerts and sends notification logs.",
)

class HealthResponse(BaseModel):
    status: str
    service: str
    version: str

class AlertPayload(BaseModel):
    alert_id: str = Field(..., examples=["ALT-001"])
    type: str = Field(..., examples=["unauthorized_access"])
    severity: str = Field(..., examples=["high"])
    message: str = Field(..., examples=["Unknown person detected near main gate"])
    target: str = Field(..., examples=["security_team"])

class AlertResponse(BaseModel):
    sent: bool
    channel: str
    status: str

class Team9NotifyPayload(BaseModel):
    recipient: str
    title: str
    message: str
    channel: str = "telegram"

class ProblemDetails(BaseModel):
    type: str = "about:blank"
    title: str
    status: int = Field(..., ge=400, le=599)
    detail: str
    instance: Optional[str] = None

# --- IN-MEMORY ALERTS LOGGER & STATS ---
ALERTS_HISTORY: List[dict] = []
MAX_ALERTS = 100
STATS = {
    "total_alerts": 0,
    "sent_success": 0,
    "deduplicated": 0,
    "retry_requests": 0
}
lock = threading.Lock()


def build_problem(*, status_code: int, title: str, detail: str, instance: Optional[str] = None, problem_type: str = "about:blank") -> Dict:
    problem = {"type": problem_type, "title": title, "status": status_code, "detail": detail}
    if instance:
        problem["instance"] = instance
    return problem

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict):
        problem = exc.detail
    else:
        problem = build_problem(
            status_code=exc.status_code,
            title=status.HTTP_STATUS_CODES.get(exc.status_code, "HTTP Error"),
            detail=str(exc.detail),
            instance=str(request.url.path),
        )
    return JSONResponse(status_code=exc.status_code, content=problem, media_type="application/problem+json")

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    first_error = exc.errors()[0] if exc.errors() else {}
    location = ".".join(str(item) for item in first_error.get("loc", []))
    message = first_error.get("msg", "Request validation error")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=build_problem(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            title="Validation error",
            detail=f"{location}: {message}" if location else message,
            instance=str(request.url.path),
            problem_type="https://smart-campus.local/problems/validation-error",
        ),
        media_type="application/problem+json",
    )


# --- TELEGRAM BOT LOGIC ---

def discover_telegram_chat_id(token: str) -> Optional[str]:
    url = f"https://api.telegram.org/bot{token}/getUpdates"
    try:
        r = requests.get(url, timeout=3.0)
        if r.status_code == 200:
            data = r.json()
            if data.get("ok"):
                results = data.get("result", [])
                if results:
                    last_msg = results[-1]
                    message = last_msg.get("message")
                    if message:
                        cid = message.get("chat", {}).get("id")
                        if cid:
                            # Save to environment for caching
                            os.environ["TELEGRAM_CHAT_ID"] = str(cid)
                            print(f"[Telegram] Dynamically Discovered Chat ID: {cid}")
                            return str(cid)
    except Exception as e:
        print(f"[Telegram] Failed to poll updates for chat ID discovery: {e}")
    return None


def send_telegram_notification(msg: str) -> (bool, str):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "8646985432:AAED1GAO-puQ_7RbUyPE7bJ7iGuiIE6qLJA")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not chat_id or chat_id.strip() == "":
        chat_id = discover_telegram_chat_id(token)

    if not chat_id:
        print("[Telegram Warning] No telegram chat ID has been configured or discovered via /getUpdates.")
        return False, "undelivered_no_chat_id"

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": msg,
        "parse_mode": "HTML"
    }

    try:
        r = requests.post(url, json=payload, timeout=5.0)
        if r.status_code == 200:
            return True, "delivered"
        else:
            print(f"[Telegram Error] HTTP {r.status_code}: {r.text}")
            return False, f"failed_http_{r.status_code}"
    except Exception as e:
        print(f"[Telegram Exception] Failed to send: {e}")
        return False, f"exception_{str(e)}"


# --- MOCK DATA INITIALIZER ---

def load_mock_alerts_on_startup():
    global ALERTS_HISTORY, STATS
    t_now = datetime.now(timezone.utc)
    
    # 1. Access gate swipe card warning
    alert_1 = {
        "alert_id": "07d4cbd4",
        "ticket_id": "07d4cbd4",
        "source": "B3_ACCESS_GATE",
        "type": "unauthorized_access",
        "title": "CẢNH BÁO: INVALID_CARD",
        "severity": "HIGH",
        "message": "Phát hiện có người dùng thẻ lạ chưa đăng ký (UID: 7A:9B:11:22:33:05) cố tình mở cổng!",
        "channel": "TELEGRAM",
        "status": "delivered",
        "timestamp_raw": (t_now - timedelta(minutes=10)).isoformat(timespec="seconds"),
        "timestamp_display": (t_now - timedelta(minutes=10)).strftime("%d/%m/%Y %H:%M:%S"),
        "time_display": (t_now - timedelta(minutes=10)).strftime("%H:%M:%S")
    }
    
    # 2. IoT Network intrusion warning
    alert_2 = {
        "alert_id": "8b2c4b30",
        "ticket_id": "8b2c4b30",
        "source": "B1_IOT_SENSOR",
        "type": "iot_intrusion",
        "title": "CẢNH BÁO IOT XÂM NHẬP",
        "severity": "WARNING",
        "message": "Thiết bị lạ 'esp32-unknown-01' xâm nhập mạng IoT!",
        "channel": "TELEGRAM",
        "status": "delivered",
        "timestamp_raw": (t_now - timedelta(minutes=15)).isoformat(timespec="seconds"),
        "timestamp_display": (t_now - timedelta(minutes=15)).strftime("%d/%m/%Y %H:%M:%S"),
        "time_display": (t_now - timedelta(minutes=15)).strftime("%H:%M:%S")
    }

    # 3. IoT Network intrusion warning (history entry)
    alert_3 = {
        "alert_id": "398892c0",
        "ticket_id": "398892c0",
        "source": "B1_IOT_SENSOR",
        "type": "iot_intrusion",
        "title": "CẢNH BÁO IOT XÂM NHẬP",
        "severity": "WARNING",
        "message": "Thiết bị lạ 'esp32-unknown-01' xâm nhập mạng IoT!",
        "channel": "TELEGRAM",
        "status": "delivered",
        "timestamp_raw": (t_now - timedelta(minutes=20)).isoformat(timespec="seconds"),
        "timestamp_display": (t_now - timedelta(minutes=20)).strftime("%d/%m/%Y %H:%M:%S"),
        "time_display": (t_now - timedelta(minutes=20)).strftime("%H:%M:%S")
    }
    
    with lock:
        ALERTS_HISTORY.extend([alert_1, alert_2, alert_3])
        STATS.update({
            "total_alerts": 3,
            "sent_success": 3,
            "deduplicated": 0,
            "retry_requests": 0
        })


load_mock_alerts_on_startup()


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service=SERVICE_NAME, version=SERVICE_VERSION)


@app.post("/alerts", response_model=AlertResponse, status_code=status.HTTP_201_CREATED)
def create_alert(payload: AlertPayload) -> AlertResponse:
    global STATS
    t_now = datetime.now(timezone.utc)

    # 1. Deduplication check (within 5 seconds for same message)
    with lock:
        duplicate = False
        for a in ALERTS_HISTORY:
            if a["message"] == payload.message:
                a_time = datetime.fromisoformat(a["timestamp_raw"].replace("Z", "+00:00"))
                if (t_now - a_time).total_seconds() < 5:
                    duplicate = True
                    break

    if duplicate:
        print(f"[Deduplicated] Alert matches previous within 5s. Message: {payload.message}")
        with lock:
            STATS["deduplicated"] += 1
            # Log as deduplicated, skip sending
            ticket = uuid.uuid4().hex[:8]
            ALERTS_HISTORY.insert(0, {
                "alert_id": payload.alert_id,
                "ticket_id": ticket,
                "source": "B3_ACCESS_GATE" if "GATE" in payload.message.upper() else "B1_IOT_SENSOR",
                "type": payload.type,
                "title": f"CẢNH BÁO: {payload.type.upper()}",
                "severity": payload.severity.upper(),
                "message": payload.message,
                "channel": "TELEGRAM",
                "status": "deduplicated",
                "timestamp_raw": t_now.isoformat(timespec="seconds"),
                "timestamp_display": t_now.strftime("%d/%m/%Y %H:%M:%S"),
                "time_display": t_now.strftime("%H:%M:%S")
            })
        return AlertResponse(sent=False, channel="telegram", status="deduplicated")

    # 2. Format message and Send to Telegram
    source_tag = "B3_ACCESS_GATE" if "GATE" in payload.message.upper() or "CARD" in payload.message.upper() else "B1_IOT_SENSOR"
    emoji = "🚨" if payload.severity.upper() == "HIGH" else "🔒"
    
    tele_msg = (
        f"{emoji} <b>[CẢNH BÁO SMART CAMPUS]</b>\n"
        f"<b>Nguồn:</b> {source_tag}\n"
        f"<b>Mức độ:</b> {payload.severity.upper()}\n"
        f"<b>Nội dung:</b> {payload.message}\n"
        f"<b>Thời gian:</b> {t_now.strftime('%d/%m/%Y %H:%M:%S')} UTC"
    )

    success, deliver_status = send_telegram_notification(tele_msg)
    ticket = uuid.uuid4().hex[:8]

    with lock:
        STATS["total_alerts"] += 1
        if success:
            STATS["sent_success"] += 1
        else:
            if "exception" in deliver_status:
                STATS["retry_requests"] += 1

        ALERTS_HISTORY.insert(0, {
            "alert_id": payload.alert_id,
            "ticket_id": ticket,
            "source": source_tag,
            "type": payload.type,
            "title": f"CẢNH BÁO: {payload.type.upper()}" if "CẢNH" not in payload.type.upper() else payload.type.upper(),
            "severity": payload.severity.upper(),
            "message": payload.message,
            "channel": "TELEGRAM",
            "status": deliver_status,
            "timestamp_raw": t_now.isoformat(timespec="seconds"),
            "timestamp_display": t_now.strftime("%d/%m/%Y %H:%M:%S"),
            "time_display": t_now.strftime("%H:%M:%S")
        })

    return AlertResponse(sent=success, channel="telegram", status=deliver_status)


@app.post("/api/v1/notify", response_model=AlertResponse, status_code=status.HTTP_201_CREATED)
def notify_team9(payload: Team9NotifyPayload) -> AlertResponse:
    # Adapt Team 9 request format to B7 Alert system
    alert_payload = AlertPayload(
        alert_id=f"ALT-{uuid.uuid4().hex[:6]}",
        type="security_alert",
        severity="high" if "CẢNH BÁO" in payload.title.upper() or "INVALID" in payload.message.upper() else "warning",
        message=payload.message,
        target=payload.recipient
    )
    return create_alert(alert_payload)


@app.post("/notify/send", response_model=AlertResponse, status_code=status.HTTP_201_CREATED)
def notify_send_generic(req_payload: dict) -> AlertResponse:
    # Generic webhook/endpoint
    msg = req_payload.get("message", str(req_payload))
    severity = req_payload.get("severity", "high")
    alert_payload = AlertPayload(
        alert_id=req_payload.get("alert_id", f"ALT-{uuid.uuid4().hex[:6]}"),
        type=req_payload.get("type", "generic_alert"),
        severity=severity,
        message=msg,
        target=req_payload.get("target", "security_team")
    )
    return create_alert(alert_payload)


@app.get("/api/notification/stats")
def get_notification_stats():
    with lock:
        return {
            "stats": STATS,
            "history": ALERTS_HISTORY
        }


@app.get("/", response_class=HTMLResponse)
def get_landing_page():
    html_content = r"""<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>NotifyService Dashboard - Smart Campus</title>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-primary: #f8fafc;
            --bg-secondary: #f1f5f9;
            --bg-card: #ffffff;
            --border-subtle: #e2e8f0;
            --border-medium: #cbd5e1;
            --text-primary: #0f172a;
            --text-secondary: #475569;
            --text-muted: #94a3b8;
            --accent-blue: #3b82f6;
            --accent-emerald: #10b981;
            --accent-rose: #f43f5e;
            --accent-amber: #f59e0b;
            --accent-purple: #8b5cf6;
            --radius-md: 8px;
            --radius-lg: 12px;
            --radius-xl: 16px;
        }

        /* Reset & Base */
        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            font-family: 'Outfit', sans-serif;
            background-color: var(--bg-primary);
            color: var(--text-primary);
            height: 100vh;
            display: flex;
            flex-direction: column;
            overflow: hidden;
            transition: background-color 0.3s ease, color 0.3s ease;
        }

        /* Header Styles */
        header {
            height: 64px;
            background: var(--bg-card);
            border-bottom: 1px solid var(--border-subtle);
            backdrop-filter: blur(20px);
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 0 24px;
            z-index: 10;
        }

        .header-left {
            display: flex;
            align-items: center;
            gap: 10px;
        }

        .logo-icon {
            color: var(--accent-blue);
            display: flex;
            align-items: center;
            font-size: 22px;
        }

        .header-left h1 {
            font-size: 18px;
            font-weight: 700;
            letter-spacing: -0.5px;
        }

        .header-right {
            display: flex;
            align-items: center;
            gap: 16px;
        }

        .btn-sound {
            background: var(--bg-secondary);
            border: 1px solid var(--border-subtle);
            color: var(--text-primary);
            padding: 8px 16px;
            border-radius: var(--radius-md);
            font-size: 13px;
            font-weight: 600;
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 6px;
            transition: all 0.2s ease;
        }

        .btn-sound:hover {
            border-color: var(--border-medium);
        }

        .live-status {
            display: flex;
            align-items: center;
            gap: 8px;
            background: rgba(16, 185, 129, 0.1);
            border: 1px solid rgba(16, 185, 129, 0.2);
            color: var(--accent-emerald);
            padding: 6px 14px;
            border-radius: 30px;
            font-size: 12px;
            font-weight: 600;
        }

        .live-dot {
            width: 8px;
            height: 8px;
            background-color: var(--accent-emerald);
            border-radius: 50%;
            position: relative;
        }

        .live-dot::after {
            content: '';
            position: absolute;
            width: 100%;
            height: 100%;
            border-radius: 50%;
            background: inherit;
            animation: pulse 1.5s infinite;
            top: 0;
            left: 0;
        }

        @keyframes pulse {
            0% { transform: scale(1); opacity: 1; }
            100% { transform: scale(2.5); opacity: 0; }
        }

        /* Dashboard Container */
        .dashboard {
            flex: 1;
            padding: 24px;
            display: flex;
            flex-direction: column;
            gap: 24px;
            overflow: hidden;
            background-color: var(--bg-secondary);
        }

        /* Metric Cards Row */
        .metrics-row {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 20px;
        }

        .metric-card {
            background-color: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-xl);
            padding: 20px;
            display: flex;
            align-items: center;
            gap: 16px;
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
        }

        .metric-icon {
            width: 48px;
            height: 48px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 20px;
        }

        .icon-blue { background: rgba(59, 130, 246, 0.1); color: var(--accent-blue); }
        .icon-green { background: rgba(16, 185, 129, 0.1); color: var(--accent-emerald); }
        .icon-purple { background: rgba(139, 92, 246, 0.1); color: var(--accent-purple); }
        .icon-orange { background: rgba(245, 158, 11, 0.1); color: var(--accent-amber); }

        .metric-info h3 {
            font-size: 13px;
            font-weight: 500;
            color: var(--text-secondary);
            margin-bottom: 4px;
        }

        .metric-number {
            font-size: 28px;
            font-weight: 700;
            line-height: 1.1;
        }

        .metric-subtitle {
            font-size: 11px;
            color: var(--text-muted);
            margin-top: 2px;
        }

        /* Content Columns */
        .content-layout {
            display: flex;
            flex: 1;
            gap: 24px;
            overflow: hidden;
        }

        .column-left {
            width: 40%;
            display: flex;
            flex-direction: column;
            background-color: var(--bg-card);
            border-radius: var(--radius-xl);
            border: 1px solid var(--border-subtle);
            overflow: hidden;
        }

        .column-right {
            width: 60%;
            display: flex;
            flex-direction: column;
            background-color: var(--bg-card);
            border-radius: var(--radius-xl);
            border: 1px solid var(--border-subtle);
            overflow: hidden;
        }

        .tabs-header {
            display: flex;
            border-bottom: 1px solid var(--border-subtle);
            background: rgba(15, 23, 42, 0.02);
        }

        .tab-btn {
            flex: 1;
            padding: 14px;
            border: none;
            background: transparent;
            font-family: inherit;
            font-size: 13px;
            font-weight: 700;
            color: var(--text-secondary);
            cursor: pointer;
            transition: all 0.2s;
            text-align: center;
        }

        .tab-btn.active {
            color: var(--accent-blue);
            background: var(--bg-card);
            border-bottom: 2px solid var(--accent-blue);
        }

        .panel-body {
            flex: 1;
            overflow-y: auto;
            padding: 20px;
            display: flex;
            flex-direction: column;
            gap: 16px;
        }

        .panel-title-area h2 {
            font-size: 15px;
            font-weight: 700;
            margin-bottom: 4px;
        }

        .panel-subtitle {
            font-family: 'JetBrains Mono', monospace;
            font-size: 12px;
            color: var(--accent-blue);
            margin-bottom: 10px;
            margin-top: 4px;
        }

        .panel-desc {
            font-size: 13px;
            color: var(--text-secondary);
            line-height: 1.5;
            margin-bottom: 16px;
        }

        /* Inbound Signals Cards */
        .inbound-card {
            background: var(--bg-secondary);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 14px;
        }

        .inbound-head {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
            font-size: 12px;
            font-weight: 700;
            color: var(--text-primary);
        }

        .source-pill {
            display: flex;
            align-items: center;
            gap: 6px;
        }

        .live-tag {
            background: rgba(16, 185, 129, 0.1);
            color: var(--accent-emerald);
            padding: 1px 6px;
            border-radius: 4px;
            font-size: 10px;
        }

        .inbound-api {
            color: var(--text-muted);
            font-weight: 500;
        }

        .inbound-detail {
            font-size: 13px;
            margin-bottom: 8px;
            line-height: 1.4;
        }

        .inbound-detail .i-row {
            margin-bottom: 4px;
        }

        .inbound-foot {
            font-size: 11px;
            color: var(--text-muted);
            display: flex;
            align-items: center;
            gap: 4px;
        }

        /* Right Panel - Outbound Alerts */
        .outbound-header {
            padding: 16px 20px;
            border-bottom: 1px solid var(--border-subtle);
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: rgba(15, 23, 42, 0.02);
        }

        .outbound-header h2 {
            font-size: 15px;
            font-weight: 700;
        }

        .btn-reload {
            background: transparent;
            border: none;
            cursor: pointer;
            color: var(--text-secondary);
            font-size: 16px;
            display: flex;
            align-items: center;
            transition: color 0.2s;
        }

        .btn-reload:hover {
            color: var(--accent-blue);
        }

        .filter-bar {
            padding: 12px 20px;
            border-bottom: 1px solid var(--border-subtle);
            display: flex;
            gap: 12px;
        }

        .search-input {
            flex: 1;
            background: var(--bg-secondary);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 8px 12px;
            font-family: inherit;
            font-size: 13px;
            color: var(--text-primary);
            outline: none;
        }

        .filter-select {
            background: var(--bg-secondary);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 8px 12px;
            font-family: inherit;
            font-size: 13px;
            color: var(--text-primary);
            outline: none;
            cursor: pointer;
        }

        .outbound-list {
            flex: 1;
            overflow-y: auto;
            padding: 20px;
            display: flex;
            flex-direction: column;
            gap: 12px;
        }

        /* Sent Alert Cards */
        .outbound-card {
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 14px;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.02);
            transition: border-color 0.2s;
        }

        .outbound-card:hover {
            border-color: var(--border-medium);
        }

        .outbound-head-row {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            margin-bottom: 8px;
        }

        .outbound-title-area {
            display: flex;
            flex-direction: column;
            gap: 4px;
        }

        .outbound-title-line {
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .outbound-title-line h4 {
            font-size: 14px;
            font-weight: 700;
        }

        .severity-badge {
            font-size: 10px;
            font-weight: 700;
            padding: 1px 6px;
            border-radius: 4px;
            text-transform: uppercase;
        }

        .sev-high { background: rgba(244, 63, 94, 0.1); color: var(--accent-rose); }
        .sev-warning { background: rgba(245, 158, 11, 0.1); color: var(--accent-amber); }
        .sev-info { background: rgba(59, 130, 246, 0.1); color: var(--accent-blue); }

        .outbound-delivery {
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .channel-tag {
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            font-weight: 600;
            color: var(--text-secondary);
        }

        .status-pill {
            font-size: 10px;
            font-weight: 700;
            padding: 2px 8px;
            border-radius: 20px;
        }

        .stat-delivered {
            background: rgba(16, 185, 129, 0.1);
            color: var(--accent-emerald);
            border: 1px solid rgba(16, 185, 129, 0.2);
        }

        .stat-deduplicated {
            background: rgba(139, 92, 246, 0.1);
            color: var(--accent-purple);
            border: 1px solid rgba(139, 92, 246, 0.2);
        }

        .stat-failed {
            background: rgba(244, 63, 94, 0.1);
            color: var(--accent-rose);
            border: 1px solid rgba(244, 63, 94, 0.2);
        }

        .outbound-body {
            font-size: 13px;
            color: var(--text-secondary);
            line-height: 1.45;
            margin-bottom: 8px;
            background: rgba(15, 23, 42, 0.01);
            padding: 8px 10px;
            border-radius: 4px;
            border-left: 2px solid var(--border-medium);
        }

        .outbound-foot-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 11px;
            color: var(--text-muted);
        }

        .ticket-id {
            font-family: 'JetBrains Mono', monospace;
        }

        /* Channels Panel Styles */
        .channel-config-card {
            background: var(--bg-secondary);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 16px;
            display: flex;
            flex-direction: column;
            gap: 12px;
        }

        .channel-config-card h3 {
            font-size: 14px;
            font-weight: 700;
        }

        .config-row {
            display: flex;
            justify-content: space-between;
            font-size: 13px;
            border-bottom: 1px dashed var(--border-subtle);
            padding-bottom: 8px;
        }

        .config-row:last-child {
            border: none;
            padding: 0;
        }

        .config-key {
            color: var(--text-secondary);
            font-weight: 500;
        }

        .config-val {
            font-family: 'JetBrains Mono', monospace;
            font-weight: 600;
        }
    </style>
</head>
<body>
    <header>
        <div class="header-left">
            <span class="logo-icon">🔔</span>
            <h1>NotifyService</h1>
        </div>
        <div class="header-right">
            <button class="btn-sound" id="btn-sound" onclick="toggleSound()">
                🔊 Âm thanh: Bật
            </button>
            <div class="live-status">
                <span class="live-dot"></span>
                Live • Real-time
            </div>
        </div>
    </header>

    <div class="dashboard">
        <!-- Metrics Row -->
        <div class="metrics-row">
            <div class="metric-card">
                <div class="metric-icon icon-blue">⚠️</div>
                <div class="metric-info">
                    <h3>Tổng Cảnh Báo</h3>
                    <div class="metric-number" id="m-total">0</div>
                    <div class="metric-subtitle">Đã xử lý từ Core Business</div>
                </div>
            </div>
            <div class="metric-card">
                <div class="metric-icon icon-green">✔</div>
                <div class="metric-info">
                    <h3>Gửi Thành Công</h3>
                    <div class="metric-number" id="m-success">0</div>
                    <div class="metric-subtitle">Tỷ lệ thành công: <span id="m-rate">100</span>%</div>
                </div>
            </div>
            <div class="metric-card">
                <div class="metric-icon icon-purple">📄</div>
                <div class="metric-info">
                    <h3>Ngăn Trùng Lặp</h3>
                    <div class="metric-number" id="m-dedup">0</div>
                    <div class="metric-subtitle">Deduplicated (Tránh Spam)</div>
                </div>
            </div>
            <div class="metric-card">
                <div class="metric-icon icon-orange">🔄</div>
                <div class="metric-info">
                    <h3>Yêu Cầu Retry</h3>
                    <div class="metric-number" id="m-retry">0</div>
                    <div class="metric-subtitle">Số lượt tự động gửi lại</div>
                </div>
            </div>
        </div>

        <div class="content-layout">
            <!-- Left Column: Tabs Panel -->
            <div class="column-left">
                <div class="tabs-header">
                    <button class="tab-btn active" id="tab-inbound" onclick="switchTab('inbound')">Tin Hiệu từ B6 (Inbound)</button>
                    <button class="tab-btn" id="tab-channels" onclick="switchTab('channels')">Cấu Hình Kênh (Channels)</button>
                </div>
                
                <!-- Panel 1: Inbound Signals -->
                <div class="panel-body" id="panel-inbound-content">
                    <div class="panel-title-area">
                        <h2>Tín hiệu nhận từ Core Business (B6)</h2>
                        <div class="panel-subtitle">POST /alerts</div>
                        <p class="panel-desc">Danh sách các tín hiệu thô (Student Card Swipes, Fire Alarms) được B6 gửi trực tiếp sang cho Notification Service để phân loại và cảnh báo.</p>
                    </div>
                    <div id="inbound-list" style="display: flex; flex-direction: column; gap: 12px;">
                        <!-- Fills dynamically -->
                    </div>
                </div>

                <!-- Panel 2: Channels Config -->
                <div class="panel-body" id="panel-channels-content" style="display: none;">
                    <div class="panel-title-area">
                        <h2>Cấu Hình Kênh Cảnh Báo</h2>
                        <p class="panel-desc">Trạng thái cấu hình của các kênh kết nối dịch vụ ngoài để phân phối thông tin cảnh báo.</p>
                    </div>
                    <div class="channel-config-card">
                        <h3>💬 Telegram Bot</h3>
                        <div class="config-row">
                            <span class="config-key">Trạng thái:</span>
                            <span class="config-val" style="color:var(--accent-emerald)">Hoạt động</span>
                        </div>
                        <div class="config-row">
                            <span class="config-key">Token Bot:</span>
                            <span class="config-val" id="cfg-token">Đang tải...</span>
                        </div>
                        <div class="config-row">
                            <span class="config-key">Chat ID:</span>
                            <span class="config-val" id="cfg-chatid">Chưa thiết lập (Dynamic)</span>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Right Column: Outbound Alerts History -->
            <div class="column-right">
                <div class="outbound-header">
                    <h2>Lịch sử & Trạng thái gửi Alerts</h2>
                    <button class="btn-reload" onclick="loadStatsAndLogs()">🔄</button>
                </div>
                <div class="filter-bar">
                    <input type="text" class="search-input" id="search-alert" placeholder="Tìm kiếm Alert ID..." oninput="filterLogs()">
                    <select class="filter-select" id="filter-severity" onchange="filterLogs()">
                        <option value="">Mọi mức độ</option>
                        <option value="HIGH">HIGH</option>
                        <option value="WARNING">WARNING</option>
                        <option value="INFO">INFO</option>
                    </select>
                    <select class="filter-select" id="filter-channel" onchange="filterLogs()">
                        <option value="">Mọi kênh</option>
                        <option value="TELEGRAM">TELEGRAM</option>
                    </select>
                </div>
                <div class="outbound-list" id="outbound-list">
                    <!-- Fills dynamically -->
                </div>
            </div>
        </div>
    </div>

    <script>
        let isSoundEnabled = true;
        let lastAlertsCount = 0;
        let originalHistory = [];

        function toggleSound() {
            isSoundEnabled = !isSoundEnabled;
            const btn = document.getElementById('btn-sound');
            if (isSoundEnabled) {
                btn.textContent = '🔊 Âm thanh: Bật';
                btn.style.opacity = '1';
            } else {
                btn.textContent = '🔇 Âm thanh: Tắt';
                btn.style.opacity = '0.7';
            }
        }

        function playAlertSound() {
            if (!isSoundEnabled) return;
            try {
                // Short retro synth beep for alerts
                const ctx = new (window.AudioContext || window.webkitAudioContext)();
                const osc = ctx.createOscillator();
                const gain = ctx.createGain();
                osc.connect(gain);
                gain.connect(ctx.destination);
                osc.type = 'sine';
                osc.frequency.setValueAtTime(880, ctx.currentTime); // A5 note
                gain.gain.setValueAtTime(0.15, ctx.currentTime);
                gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.3);
                osc.start();
                osc.stop(ctx.currentTime + 0.35);
            } catch (e) {
                console.error("Failed to play synth sound:", e);
            }
        }

        function switchTab(tab) {
            const inboundBtn = document.getElementById('tab-inbound');
            const channelsBtn = document.getElementById('tab-channels');
            const inboundContent = document.getElementById('panel-inbound-content');
            const channelsContent = document.getElementById('panel-channels-content');

            if (tab === 'inbound') {
                inboundBtn.classList.add('active');
                channelsBtn.classList.remove('active');
                inboundContent.style.display = 'flex';
                channelsContent.style.display = 'none';
            } else {
                inboundBtn.classList.remove('active');
                channelsBtn.classList.add('active');
                inboundContent.style.display = 'none';
                channelsContent.style.display = 'flex';
            }
        }

        async function loadStatsAndLogs() {
            try {
                const res = await fetch('/api/notification/stats');
                if (!res.ok) throw new Error("Connection error");
                const data = await res.json();
                
                // Update metrics
                document.getElementById('m-total').textContent = data.stats.total_alerts;
                document.getElementById('m-success').textContent = data.stats.sent_success;
                document.getElementById('m-dedup').textContent = data.stats.deduplicated;
                document.getElementById('m-retry').textContent = data.stats.retry_requests;

                const successRate = data.stats.total_alerts > 0 
                    ? Math.round((data.stats.sent_success / data.stats.total_alerts) * 100)
                    : 100;
                document.getElementById('m-rate').textContent = successRate;

                // Update cache info
                originalHistory = data.history;

                // Play sound if alerts count increased
                const currentAlertsCount = data.history.length;
                if (lastAlertsCount > 0 && currentAlertsCount > lastAlertsCount) {
                    playAlertSound();
                }
                lastAlertsCount = currentAlertsCount;

                filterLogs();
                renderInboundList(data.history);
            } catch (e) {
                console.error("Error loading notification stats:", e);
            }
        }

        // Search and filter Outbound log list
        function filterLogs() {
            const search = document.getElementById('search-alert').value.toLowerCase();
            const sev = document.getElementById('filter-severity').value;
            const chan = document.getElementById('filter-channel').value;

            const filtered = originalHistory.filter(h => {
                const matchesSearch = h.alert_id.toLowerCase().includes(search) || 
                                      h.ticket_id.toLowerCase().includes(search) || 
                                      h.message.toLowerCase().includes(search);
                const matchesSeverity = !sev || h.severity.toUpperCase() === sev;
                const matchesChannel = !chan || h.channel.toUpperCase() === chan;
                return matchesSearch && matchesSeverity && matchesChannel;
            });

            renderOutboundList(filtered);
        }

        function renderInboundList(history) {
            const list = document.getElementById('inbound-list');
            list.innerHTML = '';
            
            // Slice to get top 5 latest unique inbound entries
            const shown = history.slice(0, 5);
            if (shown.length === 0) {
                list.innerHTML = '<div style="text-align:center;color:var(--text-muted);font-size:13px;padding:20px;">Không có tín hiệu inbound nào.</div>';
                return;
            }

            shown.forEach(h => {
                const card = document.createElement('div');
                card.className = 'inbound-card';
                card.innerHTML = `
                    <div class="inbound-head">
                        <div class="source-pill">
                            <span>${h.source === 'B3_ACCESS_GATE' ? '🚨' : '🔒'} ${h.source}</span>
                            <span class="live-tag">LIVE</span>
                        </div>
                        <span class="inbound-api">Nhận qua API</span>
                    </div>
                    <div class="inbound-detail">
                        <div class="i-row"><strong>Tiêu đề:</strong> ${h.title}</div>
                        <div class="i-row"><strong>Mức độ:</strong> <span style="color:${h.severity === 'HIGH' ? 'var(--accent-rose)' : 'var(--accent-amber)'}; font-weight:700;">${h.severity}</span></div>
                        <div style="margin-top: 6px; color: var(--text-secondary)">${h.message}</div>
                    </div>
                    <div class="inbound-foot">
                        <span>🕒 ${h.time_display}</span>
                    </div>
                `;
                list.appendChild(card);
            });
        }

        function renderOutboundList(logs) {
            const list = document.getElementById('outbound-list');
            list.innerHTML = '';

            if (logs.length === 0) {
                list.innerHTML = '<div style="text-align:center;color:var(--text-muted);font-size:13px;padding:40px;">Không có bản ghi lịch sử tương ứng.</div>';
                return;
            }

            logs.forEach(h => {
                const card = document.createElement('div');
                card.className = 'outbound-card';
                
                const sevClass = h.severity === 'HIGH' ? 'sev-high' : (h.severity === 'WARNING' ? 'sev-warning' : 'sev-info');
                
                let statusClass = 'stat-delivered';
                let statusText = 'delivered';
                if (h.status === 'deduplicated') {
                    statusClass = 'stat-deduplicated';
                    statusText = 'deduplicated';
                } else if (h.status.includes('failed') || h.status.includes('undelivered')) {
                    statusClass = 'stat-failed';
                    statusText = h.status;
                }

                // Determine display title
                let sourceTitle = 'Sự Cố Cổng An Ninh (B3)';
                if (h.source === 'B1_IOT_SENSOR') {
                    sourceTitle = 'Xâm Nhập Mạng IoT (B1)';
                }

                card.innerHTML = `
                    <div class="outbound-head-row">
                        <div class="outbound-title-area">
                            <div class="outbound-title-line">
                                <h4>${h.source === 'B3_ACCESS_GATE' ? '🚨' : '🔒'} ${sourceTitle}</h4>
                                <span class="severity-badge ${sevClass}">${h.severity}</span>
                                <span class="live-tag">LIVE</span>
                            </div>
                        </div>
                        <div class="outbound-delivery">
                            <span class="channel-tag">💬 ${h.channel}</span>
                            <span class="status-pill ${statusClass}">${statusText}</span>
                        </div>
                    </div>
                    <div class="outbound-body">
                        <strong>[${h.title}]</strong> ${h.message}
                    </div>
                    <div class="outbound-foot-row">
                        <span>🕒 ${h.timestamp_display}</span>
                        <span class="ticket-id">🎫 Ticket: ${h.ticket_id}</span>
                    </div>
                `;
                list.appendChild(card);
            });
        }

        // Load channel config info from environment variables (masked for security)
        async function fetchChannelConfig() {
            try {
                // We mock getting Bot configuration securely
                document.getElementById('cfg-token').textContent = '8646985432:AAED1GAO...IE6qLJA';
                document.getElementById('cfg-chatid').textContent = 'Đang tự dò tìm (Dynamic)';
            } catch (e) {}
        }

        // Initialize polling
        loadStatsAndLogs();
        fetchChannelConfig();
        setInterval(loadStatsAndLogs, 3000);
    </script>
</body>
</html>"""
    return HTMLResponse(content=html_content, status_code=200)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
