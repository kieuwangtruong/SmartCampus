import os
import csv
import json
import ssl
import threading
import uuid
import requests
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
from paho.mqtt import client as mqtt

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
SERVICE_NAME = os.getenv("SERVICE_NAME", "access-gate")
SERVICE_VERSION = os.getenv("SERVICE_VERSION", "0.5.0")
AUTH_TOKEN = os.getenv("AUTH_TOKEN", "local-dev-token")
CORE_BUSINESS_URL = os.getenv("CORE_BUSINESS_URL", "http://localhost:8081")
CORE_BUSINESS_TOKEN = os.getenv("CORE_BUSINESS_TOKEN", "lab-token")

app = FastAPI(
    title="FIT4110 Lab 05 - Access Gate Service",
    version=SERVICE_VERSION,
    description="Access Gate API with MQTT Integration for Lab 05.",
)

# Load UID Whitelist from CSV
WHITELIST: Dict[str, Dict] = {}
WHITELIST_PATH = os.path.join(os.path.dirname(__file__), "uid_whitelist.csv")

if os.path.exists(WHITELIST_PATH):
    try:
        with open(WHITELIST_PATH, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                uid_clean = row["uid"].strip().upper()
                WHITELIST[uid_clean] = row
        print(f"[Whitelist] Loaded {len(WHITELIST)} UIDs from {WHITELIST_PATH}")
    except Exception as e:
        print(f"[Whitelist] Failed to load whitelist: {e}")
else:
    print(f"[Whitelist] File not found at {WHITELIST_PATH}")

# Dashboard In-Memory Swipe Logs
SWIPE_LOGS: List[Dict] = [
    {
        "timestamp": "2026-06-19T11:00:32",
        "uid": "7A:9B:11:22:33:05",
        "full_name": "Không xác định",
        "direction": "VÀO",
        "gate_id": "LAB-A101",
        "status": "TỪ CHỐI",
        "reason": "Thẻ không hợp lệ"
    },
    {
        "timestamp": "2026-06-19T11:00:42",
        "uid": "04:A1:B2:C3:D4:04",
        "full_name": "Pham Thu Dung",
        "direction": "RA",
        "gate_id": "LAB-A101",
        "status": "CẤP QUYỀN",
        "reason": "Thẻ Sinh viên hợp lệ"
    },
    {
        "timestamp": "2026-06-19T11:00:53",
        "uid": "04:A1:B2:C3:D4:01",
        "full_name": "Nguyen Van An",
        "direction": "RA",
        "gate_id": "GATE-A",
        "status": "CẤP QUYỀN",
        "reason": "Thẻ Sinh viên hợp lệ"
    }
]
SWIPE_LOGS_LOCK = threading.Lock()

def add_swipe_log(uid: str, full_name: Optional[str], direction: str, door_id: str, access_result: str, reason: str, timestamp_str: Optional[str] = None):
    global SWIPE_LOGS
    
    dir_clean = direction.strip().upper()
    dir_vi = "VÀO" if dir_clean in ["IN", "VÀO"] else "RA"
    gate_clean = door_id.strip().upper()
    status_vi = "CẤP QUYỀN" if access_result == "granted" else "TỪ CHỐI"
    
    reason_clean = reason.strip().lower()
    if access_result == "granted":
        if "uid_matched" in reason_clean or "core_check" in reason_clean or "allow" in reason_clean:
            if full_name and "SV" in str(full_name) or "student" in reason_clean or any(x in str(full_name).lower() for x in ["nguyen", "pham", "tran", "le"]):
                reason_vi = "Thẻ Sinh viên hợp lệ"
            else:
                reason_vi = "Thẻ hợp lệ"
        else:
            reason_vi = "Thẻ hợp lệ"
    else:
        if "blocked" in reason_clean or "lock" in reason_clean:
            reason_vi = "Thẻ bị khóa"
        elif "outside" in reason_clean or "hours" in reason_clean:
            reason_vi = "Ngoài giờ quy định"
        elif "not_found" in reason_clean or "invalid" in reason_clean or "register" in reason_clean:
            reason_vi = "Thẻ không hợp lệ"
        else:
            reason_vi = "Thẻ không hợp lệ"

    if not timestamp_str:
        timestamp_str = datetime.now().isoformat()
    elif "Z" not in timestamp_str and "+" not in timestamp_str:
        # Pad with ISO format if needed
        pass
        
    log_entry = {
        "timestamp": timestamp_str,
        "uid": uid.strip().upper(),
        "full_name": full_name or "Không xác định",
        "direction": dir_vi,
        "gate_id": gate_clean,
        "status": status_vi,
        "reason": reason_vi
    }
    
    with SWIPE_LOGS_LOCK:
        SWIPE_LOGS.append(log_entry)
        if len(SWIPE_LOGS) > 100:
            SWIPE_LOGS.pop(0)

# Models for API
class ProblemDetails(BaseModel):
    type: str = "about:blank"
    title: str
    status: int = Field(..., ge=400, le=599)
    detail: str
    instance: Optional[str] = None

class HealthResponse(BaseModel):
    status: str
    service: str
    version: str

class SwipeRequest(BaseModel):
    card_id: str = Field(..., examples=["RFID-2026-001"])
    gate_id: str = Field(..., examples=["gate-main"])
    direction: str = Field(..., examples=["IN"])
    timestamp: str = Field(..., examples=["2026-05-02T07:30:00"])

class SwipeResponse(BaseModel):
    access_granted: bool
    reason: str
    person_id: Optional[str] = None

class AccessLogPayload(BaseModel):
    decisionId: str
    decision: str
    cardId: str
    gateId: str
    direction: str
    policyId: Optional[str] = None
    reasonCode: Optional[str] = None
    reasonDetail: Optional[str] = None
    checkedAt: Optional[str] = None

# Helpers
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

def map_uid_to_card_id(uid: str) -> str:
    try:
        last_part = uid.strip().split(":")[-1]
        val = int(last_part, 16)
        return f"RFID-2026-{val:03d}"
    except Exception:
        return "RFID-2026-001"

def map_door_to_gate_id(door_id: str) -> str:
    door_clean = door_id.lower()
    if "gate-a" in door_clean or "gate-main" in door_clean or "gate-01" in door_clean:
        return "GATE-01"
    return "GATE-02"

def check_access_with_core_business(card_id: str, gate_id: str, direction: str, timestamp: str) -> Optional[Dict]:
    url = f"{CORE_BUSINESS_URL}/access/check"
    headers = {
        "Authorization": f"Bearer {CORE_BUSINESS_TOKEN}",
        "Content-Type": "application/json"
    }
    
    direction_upper = direction.upper() if direction else "IN"
    if direction_upper not in ["IN", "OUT"]:
        direction_upper = "IN"
        
    ts_formatted = timestamp
    if "Z" not in ts_formatted and "+" not in ts_formatted:
        ts_formatted = ts_formatted + "Z"

    payload = {
        "cardId": card_id,
        "gateId": gate_id,
        "direction": direction_upper,
        "timestamp": ts_formatted
    }
    
    try:
        res = requests.post(url, json=payload, headers=headers, timeout=2.0)
        if res.status_code == 200:
            return res.json()
        else:
            print(f"[Warning] Core Business returned HTTP status: {res.status_code}")
    except Exception as e:
        print(f"[Warning] Failed to contact Core Business at {url}: {e}")
    return None

def process_and_publish_access_data(client: mqtt.Client, raw: Dict):
    required = ["event_id", "event_type", "timestamp", "uid", "door_id", "direction"]
    missing = [f for f in required if f not in raw]
    if missing:
        print(f"[MQTT] Invalid raw access event. Missing fields: {missing}")
        return

    uid_raw = raw["uid"]
    uid_clean = uid_raw.strip().upper()
    door_id = raw["door_id"]
    direction = raw["direction"]
    location = raw.get("location", "Main Gate A")

    card_id = map_uid_to_card_id(uid_raw)
    gate_id = map_door_to_gate_id(door_id)

    core_decision = check_access_with_core_business(
        card_id=card_id,
        gate_id=gate_id,
        direction=direction,
        timestamp=raw["timestamp"]
    )

    if core_decision is not None:
        decision = core_decision.get("decision", "DENY")
        access_result = "granted" if decision == "ALLOW" else "denied"
        reason = core_decision.get("reasonCode", "core_check")
        
        student_info = WHITELIST.get(uid_clean, {})
        student_id = student_info.get("student_id", "SV000") if access_result == "granted" else None
        full_name = student_info.get("full_name", "Unknown Student") if access_result == "granted" else None
        class_name = student_info.get("class_name", "Unknown Class") if access_result == "granted" else None
    else:
        print(f"[Warning] Core Business offline. Falling back to local whitelist for UID: {uid_clean}")
        is_matched = uid_clean in WHITELIST
        student_info = WHITELIST.get(uid_clean, {})
        if is_matched:
            access_result = "granted"
            reason = "uid_matched"
            student_id = student_info.get("student_id", "SV000")
            full_name = student_info.get("full_name", "Unknown Student")
            class_name = student_info.get("class_name", "Unknown Class")
        else:
            access_result = "denied"
            reason = "uid_not_found"
            student_id = None
            full_name = None
            class_name = None

    # Save to logs
    add_swipe_log(
        uid=uid_raw,
        full_name=full_name,
        direction=direction,
        door_id=door_id,
        access_result=access_result,
        reason=reason,
        timestamp_str=raw.get("timestamp")
    )

    processed_event_id = f"access-event-{uuid.uuid4().hex[:8]}"
    processed_payload = {
        "event_id": processed_event_id,
        "event_type": "access.swipe.processed",
        "source_service": "team-gate",
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "raw_event_id": raw["event_id"],
        "uid": uid_raw,
        "student_id": student_id,
        "full_name": full_name,
        "class_name": class_name,
        "door_id": door_id,
        "location": location,
        "direction": direction,
        "access_result": access_result,
        "reason": reason,
    }

    output_topic = os.getenv("MQTT_OUTPUT_TOPIC", "smart-campus/events/access")
    client.publish(output_topic, json.dumps(processed_payload), qos=1)
    print(f"[MQTT] Processed RFID swipe {uid_raw} ({card_id}) -> {access_result} ({reason}). Published to {output_topic}")

# MQTT Client Initialization
mqtt_client = None

def run_mqtt_client():
    global mqtt_client
    host = os.getenv("MQTT_HOST", "f6f78e87db4a4c189dd3d706745a5e93.s1.eu.hivemq.cloud")
    port = int(os.getenv("MQTT_PORT", "8883"))
    username = os.getenv("MQTT_USERNAME", "DVKN2026")
    password = os.getenv("MQTT_PASSWORD", "ThaiBao12A@")
    input_topic = os.getenv("MQTT_INPUT_TOPIC", "smart-campus/raw/access/rfid-uid")

    def on_connect(client, userdata, flags, rc, properties=None):
        print(f"[MQTT] Connected to broker with code {rc}")
        client.subscribe(input_topic, qos=1)
        print(f"[MQTT] Subscribed to topic: {input_topic}")

    def on_message(client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
            process_and_publish_access_data(client, payload)
        except Exception as e:
            print(f"[MQTT] Error processing RFID message: {e}")

    mqtt_client = mqtt.Client(client_id=f"de3-gate-{uuid.uuid4().hex[:4]}", protocol=mqtt.MQTTv5)
    mqtt_client.username_pw_set(username, password)
    mqtt_client.tls_set(tls_version=ssl.PROTOCOL_TLS_CLIENT)
    mqtt_client.on_connect = on_connect
    mqtt_client.on_message = on_message

    try:
        mqtt_client.connect(host, port, keepalive=60)
        mqtt_client.loop_forever()
    except Exception as e:
        print(f"[MQTT] Connection loop crashed: {e}")

@app.on_event("startup")
def startup_event():
    # Run MQTT client in background thread
    mqtt_thread = threading.Thread(target=run_mqtt_client, daemon=True)
    mqtt_thread.start()
    print("[FastAPI] Background MQTT thread launched.")

# FastAPI Endpoints
@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service=SERVICE_NAME, version=SERVICE_VERSION)

@app.post("/swipes", response_model=SwipeResponse, status_code=status.HTTP_200_OK)
def swipe_card(payload: SwipeRequest) -> SwipeResponse:
    card_id = payload.card_id
    gate_id = map_door_to_gate_id(payload.gate_id)
    
    core_decision = check_access_with_core_business(
        card_id=card_id,
        gate_id=gate_id,
        direction=payload.direction,
        timestamp=payload.timestamp
    )
    
    if core_decision is not None:
        decision = core_decision.get("decision", "DENY")
        access_granted = (decision == "ALLOW")
        reason = core_decision.get("reasonCode", "core_check")
        
        student_id = None
        for uid_clean, info in WHITELIST.items():
            mapped = map_uid_to_card_id(uid_clean)
            if mapped == card_id:
                student_id = info.get("student_id")
                break
        if not student_id:
            student_id = "SV001" if access_granted else None
    else:
        print(f"[Warning] Core Business offline. Falling back to local whitelist for card: {card_id}")
        uid_to_check = None
        for uid_clean, info in WHITELIST.items():
            mapped = map_uid_to_card_id(uid_clean)
            if mapped == card_id:
                uid_to_check = uid_clean
                break
        
        if uid_to_check and uid_to_check in WHITELIST:
            access_granted = True
            reason = "Valid student card"
            student_id = WHITELIST[uid_to_check].get("student_id")
        else:
            access_granted = False
            reason = "Invalid student card"
            student_id = None
            
    processed_event_id = f"access-event-{uuid.uuid4().hex[:8]}"
    
    student_info = {}
    uid_clean = None
    for k, v in WHITELIST.items():
        if map_uid_to_card_id(k) == card_id:
            uid_clean = k
            student_info = v
            break
            
    full_name = student_info.get("full_name") if student_id else None
    class_name = student_info.get("class_name") if student_id else None

    processed_payload = {
        "event_id": processed_event_id,
        "event_type": "access.swipe.processed",
        "source_service": "team-gate",
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "raw_event_id": f"raw-rfid-http-{uuid.uuid4().hex[:6]}",
        "uid": uid_clean or card_id,
        "student_id": student_id,
        "full_name": full_name,
        "class_name": class_name,
        "door_id": payload.gate_id,
        "location": "Main Gate A",
        "direction": payload.direction,
        "access_result": "granted" if access_granted else "denied",
        "reason": reason,
    }
    
    global mqtt_client
    if mqtt_client:
        output_topic = os.getenv("MQTT_OUTPUT_TOPIC", "smart-campus/events/access")
        mqtt_client.publish(output_topic, json.dumps(processed_payload), qos=1)
        print(f"[MQTT HTTP] Published swipe result to {output_topic}: {access_granted}")
        
    # Save to logs
    add_swipe_log(
        uid=uid_clean or card_id,
        full_name=full_name,
        direction=payload.direction,
        door_id=payload.gate_id,
        access_result="granted" if access_granted else "denied",
        reason=reason,
        timestamp_str=payload.timestamp
    )
        
    return SwipeResponse(
        access_granted=access_granted,
        reason=reason,
        person_id=student_id
    )

@app.post("/access-log")
def create_access_log(payload: AccessLogPayload):
    card_id = payload.cardId
    uid_clean = None
    full_name = None
    for k, v in WHITELIST.items():
        if map_uid_to_card_id(k) == card_id:
            uid_clean = k
            full_name = v.get("full_name")
            break
            
    add_swipe_log(
        uid=uid_clean or card_id,
        full_name=full_name,
        direction=payload.direction,
        door_id=payload.gateId,
        access_result="granted" if payload.decision.upper() == "ALLOW" else "denied",
        reason=payload.reasonDetail or payload.reasonCode or "Core Access",
        timestamp_str=payload.checkedAt
    )
    return {"status": "success", "message": "Log processed successfully"}

@app.get("/api/dashboard/logs")
def get_dashboard_logs():
    global SWIPE_LOGS
    with SWIPE_LOGS_LOCK:
        # Return reversed to have newest logs first
        return {"logs": list(reversed(SWIPE_LOGS))}

@app.get("/", response_class=HTMLResponse)
def get_landing_page():
    # --- DYNAMIC B3 ACCESS CONTROL STATION DASHBOARD ---
    html_content = """<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Trạm Kiểm Soát B3 - Smart Campus</title>
    <!-- Fonts & Icons -->
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
    <script src="https://unpkg.com/lucide@latest"></script>
    <style>
        :root {
            --bg-primary: #eef2f6;
            --bg-card: #ffffff;
            --border-subtle: #e2e8f0;
            --text-primary: #0f172a;
            --text-secondary: #64748b;
            --text-muted: #94a3b8;
            
            --accent-blue: #2563eb;
            --accent-emerald: #10b981;
            --accent-red: #ef4444;
            --accent-amber: #d97706;
            
            --radius-lg: 12px;
            --radius-xl: 16px;
            --transition-base: all 0.2s ease-in-out;
            --font-main: 'Plus Jakarta Sans', sans-serif;
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            font-family: var(--font-main);
            background-color: var(--bg-primary);
            color: var(--text-primary);
            min-height: 100vh;
            padding: 40px 24px;
        }

        .container {
            max-width: 1200px;
            margin: 0 auto;
            display: flex;
            flex-direction: column;
            gap: 24px;
        }

        /* HEADER */
        .header-panel {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 16px;
            padding: 0 8px;
        }

        .title-section h1 {
            font-size: 32px;
            font-weight: 800;
            color: var(--text-primary);
            letter-spacing: -0.5px;
        }
        
        .title-section h1 span {
            color: var(--accent-blue);
        }

        .title-section p {
            color: var(--text-secondary);
            font-size: 14px;
            font-weight: 500;
            margin-top: 4px;
        }

        .status-badge {
            display: flex;
            align-items: center;
            gap: 8px;
            background: #e8f5e9;
            border: 1px solid #c8e6c9;
            color: #2e7d32;
            padding: 8px 16px;
            border-radius: 30px;
            font-size: 13px;
            font-weight: 600;
            box-shadow: 0 2px 10px rgba(46, 125, 50, 0.05);
        }

        .status-dot {
            width: 8px;
            height: 8px;
            background-color: #2e7d32;
            border-radius: 50%;
            position: relative;
        }

        .status-dot::after {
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

        /* CARD CONTAINER */
        .dashboard-card {
            background: var(--bg-card);
            border-radius: var(--radius-xl);
            box-shadow: 0 10px 35px rgba(0, 0, 0, 0.03);
            border: 1px solid var(--border-subtle);
            padding: 32px;
            display: flex;
            flex-direction: column;
            gap: 24px;
        }

        .card-header-bar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #f1f5f9;
            padding-bottom: 20px;
        }

        .card-title-text {
            font-size: 18px;
            font-weight: 700;
            color: var(--text-primary);
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .card-title-text i {
            color: var(--accent-blue);
        }

        .update-indicator {
            font-size: 12px;
            color: var(--text-secondary);
            display: flex;
            align-items: center;
            gap: 6px;
            font-weight: 500;
        }

        /* TABLE */
        .table-container {
            overflow-x: auto;
            width: 100%;
        }

        table {
            width: 100%;
            border-collapse: collapse;
            text-align: left;
        }

        th {
            padding: 12px 16px;
            font-size: 11px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.8px;
            color: var(--text-muted);
            border-bottom: 1px solid #f1f5f9;
        }

        td {
            padding: 16px;
            border-bottom: 1px solid #f1f5f9;
            font-size: 14px;
            color: #334155;
            vertical-align: middle;
        }

        tr:last-child td {
            border-bottom: none;
        }

        .time-bold {
            font-weight: 700;
            color: #1e293b;
        }

        .date-sub {
            font-size: 11px;
            color: var(--text-muted);
            margin-top: 2px;
        }

        .uid-capsule {
            font-family: monospace;
            font-size: 12px;
            font-weight: 600;
            background: rgba(37, 99, 235, 0.08);
            border: 1px solid rgba(37, 99, 235, 0.15);
            color: var(--accent-blue);
            padding: 4px 10px;
            border-radius: 6px;
            display: inline-block;
        }

        .holder-text {
            font-weight: 600;
            color: var(--accent-blue);
        }
        
        .holder-unknown {
            font-style: italic;
            color: var(--text-muted);
        }

        .direction-pill {
            font-size: 11px;
            font-weight: 700;
            padding: 4px 10px;
            border-radius: 4px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            display: inline-block;
            text-align: center;
        }

        .direction-pill.in {
            background: rgba(37, 99, 235, 0.1);
            color: var(--accent-blue);
            border: 1px solid rgba(37, 99, 235, 0.15);
        }

        .direction-pill.out {
            background: rgba(217, 119, 6, 0.1);
            color: var(--accent-amber);
            border: 1px solid rgba(217, 119, 6, 0.15);
        }

        .gate-cell {
            display: inline-flex;
            align-items: center;
            gap: 6px;
        }
        
        .gate-indicator {
            width: 4px;
            height: 12px;
            background-color: var(--accent-amber);
            border-radius: 2px;
            display: inline-block;
        }

        .status-pill {
            font-size: 11px;
            font-weight: 700;
            padding: 4px 10px;
            border-radius: 4px;
            display: inline-block;
            text-align: center;
        }

        .status-pill.allow {
            background: rgba(16, 185, 129, 0.1);
            color: var(--accent-emerald);
            border: 1px solid rgba(16, 185, 129, 0.15);
        }

        .status-pill.deny {
            background: rgba(239, 68, 68, 0.1);
            color: var(--accent-red);
            border: 1px solid rgba(239, 68, 68, 0.15);
        }

        .reason-text {
            font-weight: 500;
            color: #475569;
        }

        /* EMPTY FEED */
        .empty-stream {
            text-align: center;
            padding: 40px;
            color: var(--text-muted);
            font-style: italic;
            font-size: 14px;
        }

        /* FOOTER */
        .portal-bar {
            text-align: center;
            font-size: 12px;
            color: var(--text-secondary);
            border-top: 1px solid var(--border-subtle);
            padding-top: 20px;
            margin-top: 16px;
            display: flex;
            justify-content: center;
            align-items: center;
            gap: 16px;
            flex-wrap: wrap;
        }

        .portal-bar a {
            color: var(--accent-blue);
            text-decoration: none;
            display: flex;
            align-items: center;
            gap: 4px;
            font-weight: 600;
        }

        .portal-bar a:hover {
            text-decoration: underline;
        }
    </style>
</head>
<body>
    <div class="container">
        <!-- HEADER -->
        <div class="header-panel">
            <div class="title-section">
                <h1>Trạm Kiểm Soát <span>B3</span></h1>
                <p>Hệ Thống Giám Sát Ra Vào Thời Gian Thực (Smart Campus)</p>
            </div>
            <div class="status-badge">
                <span class="status-dot"></span>
                Hệ thống đang chạy
            </div>
        </div>

        <!-- MAIN TABLE CARD -->
        <div class="dashboard-card">
            <div class="card-header-bar">
                <span class="card-title-text">
                    <i data-lucide="list"></i> Nhật ký quẹt thẻ gần đây
                </span>
                <span class="update-indicator">
                    <i data-lucide="refresh-cw" class="pulsing"></i> Tự động cập nhật sau mỗi 5s
                </span>
            </div>

            <div class="table-container">
                <table>
                    <thead>
                        <tr>
                            <th>THỜI GIAN</th>
                            <th>MÃ THẺ (UID)</th>
                            <th>CHỦ THẺ</th>
                            <th>HƯỚNG ĐI</th>
                            <th>KHU VỰC CỔNG</th>
                            <th>TRẠNG THÁI</th>
                            <th>LÝ DO HỆ THỐNG</th>
                        </tr>
                    </thead>
                    <tbody id="logs-tbody">
                        <!-- Filled by JS -->
                    </tbody>
                </table>
            </div>
        </div>

        <!-- PORTAL FOOTER -->
        <div class="portal-bar">
            <span>Hệ thống Smart Campus Operations — FIT4110 &copy; 2026</span>
            <span>|</span>
            <a href="http://127.0.0.1:8081/" target="_blank"><i data-lucide="external-link"></i> Giao diện Core Business (8081)</a>
            <a href="http://127.0.0.1:8005/" target="_blank"><i data-lucide="external-link"></i> Giao diện Analytics (8005)</a>
            <a href="/docs" target="_blank"><i data-lucide="book-open"></i> Swagger API</a>
        </div>
    </div>

    <script>
        async function fetchLogs() {
            try {
                const res = await fetch('/api/dashboard/logs');
                if (!res.ok) return;
                const data = await res.json();
                
                const tbody = document.getElementById('logs-tbody');
                if (data.logs.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="7" class="empty-stream">Không có nhật ký quẹt thẻ nào...</td></tr>';
                    return;
                }

                tbody.innerHTML = '';
                data.logs.forEach(log => {
                    // Format timestamp
                    const dateObj = new Date(log.timestamp);
                    const timeStr = dateObj.toLocaleTimeString('vi-VN');
                    const dateStr = dateObj.toLocaleDateString('vi-VN');

                    const tr = document.createElement('tr');
                    
                    // Time cell
                    const tdTime = document.createElement('td');
                    tdTime.innerHTML = `<div class="time-bold">${timeStr}</div><div class="date-sub">${dateStr}</div>`;
                    tr.appendChild(tdTime);

                    // UID cell
                    const tdUid = document.createElement('td');
                    tdUid.innerHTML = `<span class="uid-capsule">${log.uid}</span>`;
                    tr.appendChild(tdUid);

                    // Holder cell
                    const tdHolder = document.createElement('td');
                    if (log.full_name === 'Không xác định') {
                        tdHolder.innerHTML = `<span class="holder-unknown">Không xác định</span>`;
                    } else {
                        tdHolder.innerHTML = `<span class="holder-text">${log.full_name}</span>`;
                    }
                    tr.appendChild(tdHolder);

                    // Direction cell
                    const tdDir = document.createElement('td');
                    const dirClass = log.direction === 'VÀO' ? 'in' : 'out';
                    tdDir.innerHTML = `<span class="direction-pill ${dirClass}">${log.direction}</span>`;
                    tr.appendChild(tdDir);

                    // Gate cell
                    const tdGate = document.createElement('td');
                    tdGate.innerHTML = `<div class="gate-cell"><span class="gate-indicator"></span> ${log.gate_id}</div>`;
                    tr.appendChild(tdGate);

                    // Status cell
                    const tdStatus = document.createElement('td');
                    const statusClass = log.status === 'CẤP QUYỀN' ? 'allow' : 'deny';
                    tdStatus.innerHTML = `<span class="status-pill ${statusClass}">${log.status}</span>`;
                    tr.appendChild(tdStatus);

                    // Reason cell
                    const tdReason = document.createElement('td');
                    tdReason.innerHTML = `<span class="reason-text">${log.reason}</span>`;
                    tr.appendChild(tdReason);

                    tbody.appendChild(tr);
                });
            } catch (e) {
                console.error("Fetch logs error:", e);
            }
        }

        window.onload = () => {
            lucide.createIcons();
            fetchLogs();
            // Refresh table logs every 3 seconds to keep it live
            setInterval(fetchLogs, 3000);
        };
    </script>
</body>
</html>"""
    return HTMLResponse(content=html_content, status_code=200)
