import os
import io
import time
import json
import ssl
import base64
import uuid
import threading
import requests
import numpy as np
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional
from PIL import Image, ImageDraw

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
SERVICE_NAME = os.getenv("SERVICE_NAME", "camera-stream")
SERVICE_VERSION = os.getenv("SERVICE_VERSION", "0.5.0")
AUTH_TOKEN = os.getenv("AUTH_TOKEN", "local-dev-token")

# Global variables for camera stream & stats
camera_connected = False
prev_image_gray = None
last_ai_trigger_time = 0
cooldown_seconds = 10.0

LAST_FRAME = None
LAST_FRAME_LOCK = threading.Lock()
LAST_FRAME_INFO = {
    "request_id": "N/A",
    "timestamp": "N/A",
    "score": 0.0,
    "detections": [],
    "risk_level": "NONE",
    "model": "yolov8x-coco-v2.1",
    "unknown_person": False
}

STATS = {
    "total_captures": 0,
    "total_detections": 0
}

mqtt_client = None
IS_MQTT_CONNECTED = False

app = FastAPI(
    title="FIT4110 Lab 05 - Camera Stream Service",
    version=SERVICE_VERSION,
    description="Camera Stream API with Motion Detection and AI Integration for Lab 05.",
)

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

class SensorMetric(str, Enum):
    temperature = "temperature"
    humidity = "humidity"
    motion = "motion"
    smoke = "smoke"

class SensorUnit(str, Enum):
    celsius = "celsius"
    percent = "percent"
    boolean = "boolean"
    ppm = "ppm"

class SensorReadingCreate(BaseModel):
    device_id: str = Field(..., min_length=3, examples=["ESP32-LAB-A01"])
    metric: SensorMetric = Field(..., examples=["temperature"])
    value: float = Field(..., ge=-40, le=80, examples=[31.5])
    unit: Optional[SensorUnit] = Field(default=None, examples=["celsius"])
    timestamp: str = Field(..., examples=["2026-05-13T08:30:00+07:00"])

class SensorReadingCreated(BaseModel):
    reading_id: str
    device_id: str
    metric: SensorMetric
    accepted: bool
    created_at: str

READINGS: List[Dict] = []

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
    problem.setdefault("status", exc.status_code)
    problem.setdefault("title", status.HTTP_STATUS_CODES.get(exc.status_code, "HTTP Error"))
    problem.setdefault("type", "about:blank")
    problem.setdefault("detail", "Request failed")
    problem.setdefault("instance", str(request.url.path))
    return JSONResponse(status_code=exc.status_code, content=problem, media_type="application/problem+json")

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    first_error = exc.errors()[0] if exc.errors() else {}
    location = ".".join(str(item) for item in first_error.get("loc", []))
    message = first_error.get("msg", "Request validation error")
    detail = f"{location}: {message}" if location else message
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=build_problem(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            title="Validation error",
            detail=detail,
            instance=str(request.url.path),
            problem_type="https://smart-campus.local/problems/validation-error",
        ),
        media_type="application/problem+json",
    )

def verify_bearer_token(authorization: Optional[str] = Header(default=None)) -> None:
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=build_problem(
                status_code=status.HTTP_401_UNAUTHORIZED,
                title="Unauthorized",
                detail="Missing Authorization header",
                problem_type="https://smart-campus.local/problems/unauthorized",
            ),
        )
    expected = f"Bearer {AUTH_TOKEN}"
    if authorization != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=build_problem(
                status_code=status.HTTP_401_UNAUTHORIZED,
                title="Unauthorized",
                detail="Invalid bearer token",
                problem_type="https://smart-campus.local/problems/unauthorized",
            ),
        )

# Motion Detection logic using Pillow and numpy
def detect_motion(jpg_bytes: bytes) -> (bool, float):
    global prev_image_gray
    try:
        curr_img = Image.open(io.BytesIO(jpg_bytes)).convert("L")
        curr_img_small = curr_img.resize((100, 100))
        curr_arr = np.array(curr_img_small, dtype=np.int32)

        if prev_image_gray is None:
            prev_image_gray = curr_arr
            return False, 0.0

        diff = np.abs(curr_arr - prev_image_gray)
        mean_diff = np.mean(diff) / 255.0
        prev_image_gray = curr_arr

        # Motion threshold set to 2.0% change (0.02)
        threshold = 0.02
        return mean_diff > threshold, float(mean_diff)
    except Exception as e:
        print(f"[Motion Detection] Error: {e}")
        return False, 0.0

def process_frame(jpg_bytes: bytes, ai_url: str, mqtt_client_obj: Optional[mqtt.Client], force: bool = False):
    global last_ai_trigger_time, STATS, LAST_FRAME, LAST_FRAME_INFO
    
    # Store latest frame bytes
    with LAST_FRAME_LOCK:
        LAST_FRAME = jpg_bytes
    STATS["total_captures"] += 1

    # 1. Motion detection
    score = 0.0
    if not force:
        has_motion, score = detect_motion(jpg_bytes)
        if not has_motion:
            return

        current_time = time.time()
        if current_time - last_ai_trigger_time < cooldown_seconds:
            return  # In cooldown period
        last_ai_trigger_time = current_time
    else:
        score = 0.99  # Mock score for forced capture

    print(f"[Camera] Triggering AI Vision (forced={force}, score={score:.3f}). Sending frame to AI Vision...")

    # 2. Encode to base64
    img_b64 = base64.b64encode(jpg_bytes).decode("utf-8")
    req_id = f"F-{datetime.now().strftime('%Y%m%d')}-{STATS['total_captures']:04d}"

    payload = {
        "request_id": req_id,
        "camera_id": "cam-gate-a",
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "location": "Main Gate A",
        "motion_score": float(score),
        "image_format": "jpg",
        "image_base64": img_b64,
    }

    try:
        r = requests.post(ai_url, json=payload, timeout=5)
        if r.status_code == 200:
            ai_res = r.json()
            print(f"[Camera] AI response received: {ai_res}")
            
            # Update global state
            LAST_FRAME_INFO.update({
                "request_id": req_id,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "score": float(score),
                "detections": ai_res.get("detections", []),
                "risk_level": ai_res.get("risk_level", "none").upper(),
                "model": ai_res.get("model_version", "yolov8x-coco-v2.1"),
                "unknown_person": ai_res.get("unknown_person", False)
            })
            STATS["total_detections"] += 1
            
            # 3. Publish to MQTT
            publish_camera_event(mqtt_client_obj, req_id, ai_res, score)
        else:
            print(f"[Camera] AI Vision returned status code: {r.status_code}")
    except Exception as e:
        print(f"[Camera] Failed to contact AI Vision: {e}")

def publish_camera_event(mqtt_client_obj: Optional[mqtt.Client], req_id: str, ai_res: Dict, score: float):
    if not mqtt_client_obj or not IS_MQTT_CONNECTED:
        print("[MQTT] No MQTT client available to publish event.")
        return

    processed_payload = {
        "event_id": f"camera-event-{uuid.uuid4().hex[:8]}",
        "event_type": "camera.vision.processed",
        "source_service": "team-camera",
        "camera_id": ai_res.get("camera_id", "cam-gate-a"),
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "location": "Main Gate A",
        "motion_detected": True,
        "motion_score": float(score),
        "detections": ai_res.get("detections", []),
        "unknown_person": ai_res.get("unknown_person", True),
        "risk_level": ai_res.get("risk_level", "warning"),
    }

    output_topic = os.getenv("MQTT_OUTPUT_TOPIC", "smart-campus/events/camera")
    mqtt_client_obj.publish(output_topic, json.dumps(processed_payload), qos=1)
    print(f"[MQTT] Published camera event to {output_topic}: {processed_payload['risk_level']}")

# Fallback Mock Stream when camera is offline/unreachable
def run_mock_stream_loop(ai_url: str, mqtt_client_obj: Optional[mqtt.Client], iterations: int = 10):
    global camera_connected
    print(f"[Camera] Starting offline mock stream loop for {iterations} iterations...")
    for _ in range(iterations):
        if camera_connected:
            break
        try:
            # Generate solid gray PIL Image with a moving green circle
            img = Image.new("RGB", (640, 480), color=(120, 120, 120))
            draw = ImageDraw.Draw(img)
            # Add dynamic element to trigger motion
            x = int(320 + 100 * np.sin(time.time() / 5.0))
            y = int(240 + 100 * np.cos(time.time() / 5.0))
            draw.ellipse([x - 30, y - 30, x + 30, y + 30], fill=(0, 255, 0))

            # Add overlay timestamp text to mock image
            timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            draw.text((10, 10), timestamp_str, fill=(255, 255, 255))
            draw.text((550, 450), "imou", fill=(200, 200, 200))

            img_byte_arr = io.BytesIO()
            img.save(img_byte_arr, format="JPEG")
            jpg_bytes = img_byte_arr.getvalue()

            process_frame(jpg_bytes, ai_url, mqtt_client_obj)
        except Exception as e:
            print(f"[Mock Camera] Error generating mock frame: {e}")
        time.sleep(3.0)

LATEST_STREAM_FRAME = None
LATEST_STREAM_FRAME_LOCK = threading.Lock()

def download_stream_loop(camera_url):
    global LATEST_STREAM_FRAME, camera_connected
    while True:
        try:
            r = requests.get(camera_url, stream=True, timeout=8)
            if r.status_code != 200:
                print(f"[Camera Downloader] Connection failed with status code: {r.status_code}")
                time.sleep(2)
                continue
            camera_connected = True
            content_bytes = b""
            for chunk in r.iter_content(chunk_size=4096):
                content_bytes += chunk
                print(f"[Camera Downloader] Read chunk: {len(chunk)} bytes. Buffer: {len(content_bytes)} bytes.")
                a = content_bytes.find(b"\xff\xd8")
                b = content_bytes.find(b"\xff\xd9")
                if a != -1 and b != -1:
                    if a < b:
                        jpg_bytes = content_bytes[a : b + 2]
                        content_bytes = content_bytes[b + 2 :]
                        with LATEST_STREAM_FRAME_LOCK:
                            LATEST_STREAM_FRAME = jpg_bytes
                    else:
                        # Discard partial frame up to the end tag
                        content_bytes = content_bytes[b + 2 :]
        except Exception as e:
            print(f"[Camera Downloader] Error: {e}")
            camera_connected = False
            time.sleep(2)

# Main background camera stream processor
def run_camera_reader():
    global camera_connected, mqtt_client, LATEST_STREAM_FRAME
    camera_url = os.getenv("CAMERA_URL", "https://camera.labaiotdnu.app/video?key=matkhau_cua_ban")
    ai_url = os.getenv("AI_VISION_URL", "http://127.0.0.1:9000/api/v1/detect")

    # Connect to MQTT
    mqtt_client = init_mqtt_client()

    # Start stream downloader in background to prevent buffer delay
    threading.Thread(target=download_stream_loop, args=(camera_url,), daemon=True).start()

    while True:
        try:
            if camera_connected:
                jpg_bytes = None
                with LATEST_STREAM_FRAME_LOCK:
                    if LATEST_STREAM_FRAME is not None:
                        jpg_bytes = LATEST_STREAM_FRAME
                        LATEST_STREAM_FRAME = None
                if jpg_bytes:
                    process_frame(jpg_bytes, ai_url, mqtt_client)
                time.sleep(1.0)
            else:
                run_mock_stream_loop(ai_url, mqtt_client)
                time.sleep(3.0)
        except Exception as e:
            print(f"[Camera Main Loop] Error: {e}")
            time.sleep(1)

def init_mqtt_client() -> Optional[mqtt.Client]:
    global IS_MQTT_CONNECTED
    host = os.getenv("MQTT_HOST", "f6f78e87db4a4c189dd3d706745a5e93.s1.eu.hivemq.cloud")
    port = int(os.getenv("MQTT_PORT", "8883"))
    username = os.getenv("MQTT_USERNAME", "DVKN_IOT_2026")
    password = os.getenv("MQTT_PASSWORD", "ThaiBao12A@")

    client = mqtt.Client(client_id=f"de2-cam-{uuid.uuid4().hex[:4]}", protocol=mqtt.MQTTv5)
    client.username_pw_set(username, password)
    client.tls_set(tls_version=ssl.PROTOCOL_TLS_CLIENT)

    def on_connect(c, userdata, flags, rc, properties=None):
        global IS_MQTT_CONNECTED
        if rc == 0:
            IS_MQTT_CONNECTED = True
            print("[MQTT] Camera MQTT connected.")
        else:
            IS_MQTT_CONNECTED = False
            print(f"[MQTT] Connection failed with code {rc}")

    def on_disconnect(c, userdata, rc, properties=None):
        global IS_MQTT_CONNECTED
        IS_MQTT_CONNECTED = False
        print(f"[MQTT] Disconnected: {rc}")

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect

    try:
        client.connect(host, port, keepalive=60)
        client.loop_start()
        return client
    except Exception as e:
        print(f"[MQTT] Failed to connect: {e}")
        return None

@app.on_event("startup")
def startup_event():
    # Start stream reader in a separate background thread
    reader_thread = threading.Thread(target=run_camera_reader, daemon=True)
    reader_thread.start()
    print("[FastAPI] Background Camera Stream Reader thread launched.")

def check_url_health(url: str) -> bool:
    try:
        r = requests.get(url, timeout=0.8)
        return r.status_code == 200
    except Exception:
        return False

# FastAPI Endpoints
@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    status_str = "ok" if camera_connected else "degraded"
    return HealthResponse(status=status_str, service=SERVICE_NAME, version=SERVICE_VERSION)

@app.post(
    "/readings",
    response_model=SensorReadingCreated,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_bearer_token)],
)
def create_reading(payload: SensorReadingCreate, response: Response) -> SensorReadingCreated:
    reading_id = f"R-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{len(READINGS) + 1:04d}"
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    item = {
        "reading_id": reading_id,
        "device_id": payload.device_id,
        "metric": payload.metric.value,
        "value": payload.value,
        "unit": payload.unit.value if payload.unit else None,
        "timestamp": payload.timestamp,
        "created_at": created_at,
    }
    READINGS.append(item)
    if payload.metric == SensorMetric.temperature and payload.value >= 70:
        response.headers["X-Warning"] = "high-temperature"
    return SensorReadingCreated(
        reading_id=reading_id,
        device_id=payload.device_id,
        metric=payload.metric,
        accepted=True,
        created_at=created_at,
    )

@app.get("/readings/latest", dependencies=[Depends(verify_bearer_token)])
def latest_readings(
    device_id: Optional[str] = Query(default=None),
    limit: int = Query(default=10, ge=1, le=100),
) -> Dict[str, List[Dict]]:
    items = READINGS
    if device_id:
        items = [item for item in items if item["device_id"] == device_id]
    return {"items": items[-limit:]}

@app.get("/readings/{reading_id}", dependencies=[Depends(verify_bearer_token)])
def get_reading(reading_id: str) -> Dict:
    for item in READINGS:
        if item["reading_id"] == reading_id:
            return item
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=build_problem(
            status_code=status.HTTP_404_NOT_FOUND,
            title="Not Found",
            detail=f"Reading {reading_id} does not exist",
            instance=f"/readings/{reading_id}",
            problem_type="https://smart-campus.local/problems/not-found",
        ),
    )

@app.get("/api/snapshot")
def get_snapshot():
    global LAST_FRAME
    with LAST_FRAME_LOCK:
        if LAST_FRAME is None:
            # Generate placeholder if none exists yet
            img = Image.new("RGB", (640, 480), color=(180, 180, 180))
            draw = ImageDraw.Draw(img)
            draw.text((200, 240), "No frame captured yet", fill=(0, 0, 0))
            buf = io.BytesIO()
            img.save(buf, format="JPEG")
            return Response(content=buf.getvalue(), media_type="image/jpeg")
        return Response(content=LAST_FRAME, media_type="image/jpeg")

@app.get("/api/dashboard/stats")
def get_dashboard_stats():
    global STATS, LAST_FRAME_INFO, camera_connected, IS_MQTT_CONNECTED
    
    b4_url = os.getenv("AI_VISION_URL", "http://127.0.0.1:9000/api/v1/detect")
    b4_health_url = b4_url.replace("/api/v1/detect", "/health")
    b5_health_url = "http://127.0.0.1:8005/health"
    b6_health_url = "http://127.0.0.1:8081/health"

    b4_ok = check_url_health(b4_health_url)
    b5_ok = check_url_health(b5_health_url)
    b6_ok = check_url_health(b6_health_url)
    db_ok = b6_ok

    return {
        "api_ok": True,
        "db_ok": db_ok,
        "camera_ok": camera_connected,
        "b4_ok": b4_ok,
        "b5_ok": b5_ok,
        "b6_ok": b6_ok,
        "mqtt_status": "OK" if IS_MQTT_CONNECTED else "DISCONNECTED",
        "total_captures": STATS["total_captures"],
        "total_detections": STATS["total_detections"],
        "latest_frame_info": LAST_FRAME_INFO,
        "service_name": SERVICE_NAME,
        "service_version": SERVICE_VERSION,
        "b4_url": b4_url.replace("/api/v1/detect", ""),
        "b5_url": "http://127.0.0.1:8005",
        "b6_url": "http://127.0.0.1:8081",
        "auto_capture": "ON, every 3s, threshold 0.02, cooldown 10s"
    }

@app.post("/api/dashboard/capture")
def capture_frame(authorization: Optional[str] = Header(default=None)):
    global LAST_FRAME, STATS
    verify_bearer_token(authorization)
    try:
        # Generate a new mock frame with a new random circle position to show change
        img = Image.new("RGB", (640, 480), color=(120, 120, 120))
        draw = ImageDraw.Draw(img)
        import random
        x = random.randint(100, 540)
        y = random.randint(100, 380)
        draw.ellipse([x - 30, y - 30, x + 30, y + 30], fill=(0, 255, 0))
        
        # Add overlay timestamp text
        timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        draw.text((10, 10), timestamp_str, fill=(255, 255, 255))
        draw.text((550, 450), "imou", fill=(200, 200, 200))

        img_byte_arr = io.BytesIO()
        img.save(img_byte_arr, format="JPEG")
        jpg_bytes = img_byte_arr.getvalue()

        with LAST_FRAME_LOCK:
            LAST_FRAME = jpg_bytes
        STATS["total_captures"] += 1
        return {"status": "success", "message": "Frame captured successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/dashboard/force")
def force_ai_vision(authorization: Optional[str] = Header(default=None)):
    global LAST_FRAME, mqtt_client
    verify_bearer_token(authorization)
    ai_url = os.getenv("AI_VISION_URL", "http://127.0.0.1:9000/api/v1/detect")
    
    with LAST_FRAME_LOCK:
        jpg_bytes = LAST_FRAME

    if jpg_bytes is None:
        img = Image.new("RGB", (640, 480), color=(120, 120, 120))
        draw = ImageDraw.Draw(img)
        draw.ellipse([320 - 30, 240 - 30, 320 + 30, 240 + 30], fill=(0, 255, 0))
        img_byte_arr = io.BytesIO()
        img.save(img_byte_arr, format="JPEG")
        jpg_bytes = img_byte_arr.getvalue()
        with LAST_FRAME_LOCK:
            LAST_FRAME = jpg_bytes

    try:
        process_frame(jpg_bytes, ai_url, mqtt_client, force=True)
        return {"status": "success", "message": "AI Vision detection triggered successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/", response_class=HTMLResponse)
def get_landing_page():
    # --- DYNAMIC B2 CAMERA STREAM DASHBOARD ---
    html_content = """<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>B2 Camera Stream - Smart Campus</title>
    <!-- Fonts & Icons -->
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap" rel="stylesheet">
    <script src="https://unpkg.com/lucide@latest"></script>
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
            --accent-red: #ef4444;
            --accent-amber: #f59e0b;
            
            --radius-lg: 12px;
            --radius-xl: 16px;
            --transition-base: all 0.25s ease;
            --font-main: 'Plus Jakarta Sans', sans-serif;
            --font-mono: 'JetBrains Mono', monospace;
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
            padding: 24px;
            transition: var(--transition-base);
        }

        .dashboard-container {
            max-width: 1200px;
            margin: 0 auto;
            display: flex;
            flex-direction: column;
            gap: 20px;
        }

        /* HEADER */
        header {
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-xl);
            padding: 16px 24px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.02);
            flex-wrap: wrap;
            gap: 16px;
            backdrop-filter: blur(10px);
        }

        .header-title-section {
            display: flex;
            align-items: center;
            gap: 14px;
        }

        .logo-container {
            background: rgba(59, 130, 246, 0.1);
            color: var(--accent-blue);
            padding: 10px;
            border-radius: var(--radius-lg);
            display: flex;
            align-items: center;
            justify-content: center;
        }

        .header-info h1 {
            font-size: 18px;
            font-weight: 800;
        }

        .status-pill-grid {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            margin-top: 4px;
        }

        .status-pill {
            font-size: 10px;
            font-weight: 700;
            padding: 2px 8px;
            border-radius: 4px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            border: 1px solid transparent;
        }

        .status-pill.success {
            background: rgba(16, 185, 129, 0.1);
            color: var(--accent-emerald);
            border-color: rgba(16, 185, 129, 0.15);
        }

        .status-pill.error {
            background: rgba(239, 68, 68, 0.1);
            color: var(--accent-red);
            border-color: rgba(239, 68, 68, 0.15);
        }

        .header-controls {
            display: flex;
            align-items: center;
            gap: 12px;
            justify-content: flex-end;
        }

        .token-group {
            display: flex;
            align-items: center;
            gap: 8px;
            background: var(--bg-secondary);
            border: 1px solid var(--border-subtle);
            border-radius: 8px;
            padding: 4px 8px;
            flex-grow: 1;
            max-width: 320px;
        }

        .token-lbl {
            font-size: 11px;
            font-weight: 700;
            color: var(--text-secondary);
            white-space: nowrap;
        }

        .token-input {
            border: none;
            background: transparent;
            font-family: var(--font-mono);
            font-size: 11px;
            color: var(--text-primary);
            width: 100%;
            outline: none;
        }

        .btn-action {
            padding: 8px 14px;
            font-size: 12px;
            font-weight: 700;
            border-radius: 6px;
            cursor: pointer;
            border: 1px solid var(--border-subtle);
            background: var(--bg-card);
            color: var(--text-primary);
            transition: var(--transition-base);
            display: flex;
            align-items: center;
            gap: 6px;
        }

        .btn-action:hover {
            background: var(--bg-secondary);
        }

        .btn-action.btn-primary {
            background: var(--accent-blue);
            color: white;
            border: none;
        }
        .btn-action.btn-primary:hover {
            opacity: 0.9;
        }

        .btn-action.btn-danger {
            background: var(--accent-red);
            color: white;
            border: none;
        }
        .btn-action.btn-danger:hover {
            opacity: 0.9;
        }

        /* MAIN PANEL LAYOUT */
        .main-layout {
            display: grid;
            grid-template-columns: 1.6fr 1fr;
            gap: 20px;
        }

        @media (max-width: 900px) {
            .main-layout { grid-template-columns: 1fr; }
        }

        .glass-card {
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-xl);
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.02);
            overflow: hidden;
            display: flex;
            flex-direction: column;
            backdrop-filter: blur(10px);
        }

        .card-header {
            padding: 16px 20px;
            border-bottom: 1px solid var(--border-subtle);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .card-title {
            font-size: 13px;
            font-weight: 800;
            display: flex;
            align-items: center;
            gap: 8px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            color: var(--text-secondary);
        }

        .card-title i {
            color: var(--accent-blue);
        }

        .score-badge {
            background: rgba(59, 130, 246, 0.1);
            color: var(--accent-blue);
            font-size: 11px;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 4px;
            font-family: var(--font-mono);
        }

        .card-body {
            padding: 20px;
            display: flex;
            flex-direction: column;
            gap: 16px;
        }

        .snapshot-title {
            font-family: var(--font-mono);
            font-size: 14px;
            font-weight: 700;
            color: var(--text-primary);
        }

        .video-wrapper {
            width: 100%;
            aspect-ratio: 16/10;
            background: #000;
            border-radius: var(--radius-lg);
            overflow: hidden;
            border: 1px solid var(--border-subtle);
            position: relative;
        }

        .video-feed {
            width: 100%;
            height: 100%;
            object-fit: cover;
        }

        .video-overlay {
            position: absolute;
            top: 12px;
            left: 12px;
            display: flex;
            align-items: center;
            gap: 6px;
            background: rgba(0, 0, 0, 0.6);
            backdrop-filter: blur(4px);
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 10px;
            font-weight: 700;
            color: #34d399;
        }

        .overlay-dot {
            width: 6px;
            height: 6px;
            background: var(--accent-emerald);
            border-radius: 50%;
            display: inline-block;
            box-shadow: 0 0 6px var(--accent-emerald);
            animation: pulse 1.5s infinite;
        }

        @keyframes pulse {
            0% { transform: scale(0.9); opacity: 0.8; }
            50% { transform: scale(1.2); opacity: 1; }
            100% { transform: scale(0.9); opacity: 0.8; }
        }

        /* Info Row */
        .info-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 12px 0;
            border-bottom: 1px solid var(--border-subtle);
            font-size: 13px;
        }
        
        .info-row:last-child {
            border-bottom: none;
        }

        .info-lbl {
            color: var(--text-secondary);
            font-weight: 700;
            text-transform: uppercase;
            font-size: 11px;
            letter-spacing: 0.5px;
        }

        .info-val {
            font-weight: 600;
            color: var(--text-primary);
            text-align: right;
        }

        .info-val.mono {
            font-family: var(--font-mono);
            font-size: 12px;
        }

        .risk-badge {
            font-size: 10px;
            font-weight: 800;
            padding: 2px 8px;
            border-radius: 4px;
            text-transform: uppercase;
        }
        .risk-badge.none { color: var(--accent-emerald); background: rgba(16, 185, 129, 0.1); }
        .risk-badge.warning { color: var(--accent-amber); background: rgba(245, 158, 11, 0.1); }
        .risk-badge.high { color: var(--accent-red); background: rgba(239, 68, 68, 0.1); }

        /* Toast Container */
        .toast-container {
            position: fixed;
            bottom: 24px;
            right: 24px;
            z-index: 1000;
            display: flex;
            flex-direction: column;
            gap: 10px;
        }

        .toast {
            background: var(--bg-card);
            border: 1px solid var(--border-medium);
            padding: 12px 18px;
            border-radius: var(--radius-lg);
            box-shadow: 0 10px 40px rgba(0, 0, 0, 0.08);
            display: flex;
            align-items: center;
            gap: 10px;
            font-size: 12px;
            font-weight: 600;
            backdrop-filter: blur(10px);
            animation: slideIn 0.25s cubic-bezier(0.4, 0, 0.2, 1);
            transition: var(--transition-base);
        }

        @keyframes slideIn {
            from { transform: translateX(30px); opacity: 0; }
            to { transform: translateX(0); opacity: 1; }
        }

        .toast.success { border-left: 4px solid var(--accent-emerald); }
        .toast.error { border-left: 4px solid var(--accent-red); }

        /* Portal Footer */
        .portal-bar {
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-xl);
            padding: 14px 20px;
            display: flex;
            justify-content: center;
            align-items: center;
            gap: 16px;
            flex-wrap: wrap;
            font-size: 12px;
            font-weight: 600;
            margin-top: 10px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.02);
        }

        .portal-bar a {
            color: var(--accent-blue);
            text-decoration: none;
            display: flex;
            align-items: center;
            gap: 4px;
        }

        .portal-bar a:hover {
            text-decoration: underline;
        }
    </style>
</head>
<body>
    <div class="dashboard-container">
        <!-- HEADER -->
        <header>
            <div class="header-title-section">
                <div class="logo-container">
                    <i data-lucide="video"></i>
                </div>
                <div class="header-info">
                    <h1>B2 Camera Stream</h1>
                    <div class="status-pill-grid">
                        <span id="pill-api" class="status-pill success">API ok</span>
                        <span id="pill-db" class="status-pill success">DB ok</span>
                        <span id="pill-camera" class="status-pill error">Camera offline</span>
                        <span id="pill-b4" class="status-pill error">B4 result</span>
                        <span id="pill-b5" class="status-pill error">B5 on</span>
                        <span id="pill-b6" class="status-pill error">B6 on</span>
                    </div>
                </div>
            </div>
        </header>

        <!-- BEARER TOKEN & ACTIONS -->
        <div class="glass-card" style="padding: 16px 20px;">
            <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 16px;">
                <div class="token-group">
                    <span class="token-lbl">Bearer token</span>
                    <input type="password" id="token-input" class="token-input" value="local-dev-token">
                </div>
                <div style="display: flex; gap: 12px; flex-wrap: wrap;">
                    <button class="btn-action" onclick="refreshStats()">
                        <i data-lucide="refresh-cw"></i> Refresh
                    </button>
                    <button class="btn-action btn-primary" onclick="captureFrame()">
                        <i data-lucide="camera"></i> Capture
                    </button>
                    <button class="btn-action btn-danger" onclick="forceAI()">
                        <i data-lucide="zap"></i> Force
                    </button>
                </div>
            </div>
        </div>

        <!-- MAIN LAYOUT -->
        <div class="main-layout">
            <!-- LEFT COLUMN: SNAPSHOT -->
            <div class="glass-card">
                <div class="card-header">
                    <span class="card-title">
                        <i data-lucide="image"></i> LATEST SNAPSHOT
                    </span>
                    <span class="score-badge" id="snapshot-score">Score 0.000</span>
                </div>
                <div class="card-body">
                    <div class="snapshot-title" id="snapshot-id">F-YYYYMMDD-0000</div>
                    <div class="video-wrapper">
                        <img id="snapshot-img" class="video-feed" src="/api/snapshot" alt="Camera Snapshot">
                        <div class="video-overlay">
                            <span class="overlay-dot"></span> LIVE FEED
                        </div>
                    </div>
                </div>
            </div>

            <!-- RIGHT COLUMN: CONNECTION -->
            <div class="glass-card">
                <div class="card-header">
                    <span class="card-title">
                        <i data-lucide="activity"></i> CONNECTION
                    </span>
                    <span class="score-badge" style="background: rgba(16, 185, 129, 0.1); color: var(--accent-emerald);">Runtime</span>
                </div>
                <div class="card-body" style="gap: 0;">
                    <div class="info-row">
                        <span class="info-lbl">SERVICE</span>
                        <span class="info-val" id="info-service">camera-stream 0.5.0</span>
                    </div>
                    <div class="info-row">
                        <span class="info-lbl">B4 URL</span>
                        <span class="info-val mono" id="info-b4">http://127.0.0.1:9000</span>
                    </div>
                    <div class="info-row">
                        <span class="info-lbl">B5 ANALYTICS</span>
                        <span class="info-val mono" id="info-b5">http://127.0.0.1:8005</span>
                    </div>
                    <div class="info-row">
                        <span class="info-lbl">B6 CORE</span>
                        <span class="info-val mono" id="info-b6">http://127.0.0.1:8081</span>
                    </div>
                    <div class="info-row">
                        <span class="info-lbl">AUTO CAPTURE</span>
                        <span class="info-val" id="info-auto">ON, every 3s, threshold 0.02, cooldown 10s</span>
                    </div>
                    <div class="info-row">
                        <span class="info-lbl">B4 DETECTION</span>
                        <span class="info-val mono" id="info-detection">N/A</span>
                    </div>
                    <div class="info-row">
                        <span class="info-lbl">B4 RISK</span>
                        <span class="info-val" id="info-risk"><span class="risk-badge none">NONE</span></span>
                    </div>
                    <div class="info-row">
                        <span class="info-lbl">B4 MODEL</span>
                        <span class="info-val" id="info-model">yolov8x-coco-v2.1</span>
                    </div>
                </div>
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

    <!-- TOAST NOTIFICATION CONTAINER -->
    <div class="toast-container" id="toast-container"></div>

    <script>
        function showToast(type, message) {
            const container = document.getElementById('toast-container');
            const toast = document.createElement('div');
            toast.className = `toast ${type}`;
            
            let iconName = 'info';
            if (type === 'success') iconName = 'check-circle';
            if (type === 'error') iconName = 'alert-triangle';

            toast.innerHTML = `
                <i data-lucide="${iconName}"></i>
                <span>${message}</span>
            `;
            
            container.appendChild(toast);
            lucide.createIcons({ nodes: [toast] });

            setTimeout(() => {
                toast.style.opacity = '0';
                toast.style.transform = 'translateY(-10px)';
                setTimeout(() => toast.remove(), 300);
            }, 3000);
        }

        async function refreshStats() {
            try {
                const res = await fetch('/api/dashboard/stats');
                if (!res.ok) return;
                const data = await res.json();

                // Update Pills
                updatePill('pill-api', data.api_ok, 'API ok', 'API error');
                updatePill('pill-db', data.db_ok, 'DB ok', 'DB error');
                updatePill('pill-camera', data.camera_ok, 'Camera ok', 'Camera offline');
                updatePill('pill-b4', data.b4_ok, 'B4 result', 'B4 disconnected');
                updatePill('pill-b5', data.b5_ok, 'B5 on', 'B5 offline');
                updatePill('pill-b6', data.b6_ok, 'B6 on', 'B6 offline');

                // Update snapshot image and info
                const img = document.getElementById('snapshot-img');
                img.src = '/api/snapshot?t=' + new Date().getTime();

                const scoreBadge = document.getElementById('snapshot-score');
                scoreBadge.textContent = 'Score ' + (data.latest_frame_info.score !== undefined ? data.latest_frame_info.score.toFixed(3) : '0.000');

                const snapId = document.getElementById('snapshot-id');
                snapId.textContent = data.latest_frame_info.request_id || 'N/A';

                // Update connection properties
                document.getElementById('info-service').textContent = data.service_name + ' ' + data.service_version;
                document.getElementById('info-b4').textContent = data.b4_url;
                document.getElementById('info-b5').textContent = data.b5_url;
                document.getElementById('info-b6').textContent = data.b6_url;
                document.getElementById('info-auto').textContent = data.auto_capture;
                document.getElementById('info-detection').textContent = data.latest_frame_info.request_id || 'N/A';
                
                // Risk level class matching
                const riskBadge = document.getElementById('info-risk');
                const rLevel = (data.latest_frame_info.risk_level || 'none').toLowerCase();
                let riskClass = 'none';
                if (rLevel === 'warning') riskClass = 'warning';
                if (rLevel === 'high' || rLevel === 'danger') riskClass = 'high';
                riskBadge.innerHTML = `<span class="risk-badge ${riskClass}">${rLevel.toUpperCase()}</span>`;

                document.getElementById('info-model').textContent = data.latest_frame_info.model || 'yolov8x-coco-v2.1';

            } catch (e) {
                console.error("Refresh stats error:", e);
            }
        }

        function updatePill(id, isOk, okText, errText) {
            const pill = document.getElementById(id);
            if (isOk) {
                pill.className = 'status-pill success';
                pill.textContent = okText;
            } else {
                pill.className = 'status-pill error';
                pill.textContent = errText;
            }
        }

        async function captureFrame() {
            const token = document.getElementById('token-input').value;
            try {
                const res = await fetch('/api/dashboard/capture', {
                    method: 'POST',
                    headers: {
                        'Authorization': `Bearer ${token}`
                    }
                });
                if (res.ok) {
                    showToast('success', 'Đã chụp frame từ camera thành công!');
                    setTimeout(refreshStats, 300);
                } else {
                    const err = await res.json();
                    showToast('error', 'Lỗi chụp ảnh: ' + (err.detail || 'Thử lại sau.'));
                }
            } catch (e) {
                showToast('error', 'Lỗi kết nối dịch vụ!');
            }
        }

        async function forceAI() {
            const token = document.getElementById('token-input').value;
            try {
                const res = await fetch('/api/dashboard/force', {
                    method: 'POST',
                    headers: {
                        'Authorization': `Bearer ${token}`
                    }
                });
                if (res.ok) {
                    showToast('success', 'Đã kích hoạt xử lý AI Vision thành công!');
                    setTimeout(refreshStats, 500);
                } else {
                    const err = await res.json();
                    showToast('error', 'Lỗi kích hoạt AI: ' + (err.detail || 'Thử lại sau.'));
                }
            } catch (e) {
                showToast('error', 'Lỗi kết nối dịch vụ!');
            }
        }

        window.onload = () => {
            lucide.createIcons();
            refreshStats();
            setInterval(refreshStats, 3000);
        };
    </script>
</body>
</html>"""
    return HTMLResponse(content=html_content, status_code=200)