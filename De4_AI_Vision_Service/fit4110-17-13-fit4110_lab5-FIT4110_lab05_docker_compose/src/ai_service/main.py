"""
Simple AI service mock for Lab 05.

This service exposes two endpoints:

* `GET /health` – returns status, service name and version.
* `POST /predict` – returns a dummy list of detected objects and confidences.

You can replace this file with your actual inference code (e.g. YOLOv8 model).
"""

import os
import base64
import uuid
import threading
import random
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, Response, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import List, Optional

SERVICE_NAME = "ai-service"
SERVICE_VERSION = "0.5.0"

app = FastAPI(
    title="FIT4110 Lab 05 - AI Service",
    version=SERVICE_VERSION,
    description="Mock AI service used in Docker Compose stack.",
)

class Prediction(BaseModel):
    objects: List[str]
    confidence: List[float]


class FaceMatchRequest(BaseModel):
    requestType: str
    traceId: str
    imageRef: Optional[str] = None
    embedding: Optional[List[float]] = None


class FaceMatchResult(BaseModel):
    matchId: str
    traceId: str
    decision: str
    confidence: float
    subjectId: Optional[str] = None
    reason: Optional[str] = None
    modelVersion: str
    processedAt: str


class DetectionBBox(BaseModel):
    x: int
    y: int
    width: int
    height: int


class DetectionItem(BaseModel):
    label: str
    confidence: float
    bbox: Optional[DetectionBBox] = None


class DetectionRequest(BaseModel):
    request_id: str
    camera_id: str
    timestamp: str
    location: str
    motion_score: float
    image_format: Optional[str] = "jpg"
    image_base64: Optional[str] = None
    snapshot_url: Optional[str] = None


class DetectionResponse(BaseModel):
    request_id: str
    camera_id: str
    timestamp: str
    detections: List[DetectionItem]
    unknown_person: bool
    risk_level: str


# --- IN-MEMORY REQUEST LOGGING SERVICE ---
RECENT_REQUESTS: List[dict] = []
MAX_REQUESTS = 50
lock = threading.Lock()


def add_recent_request(request_data: dict):
    global RECENT_REQUESTS
    with lock:
        # Check for duplicates by ID
        for idx, r in enumerate(RECENT_REQUESTS):
            if r["id"] == request_data["id"]:
                RECENT_REQUESTS[idx] = request_data
                return
        RECENT_REQUESTS.insert(0, request_data)
        if len(RECENT_REQUESTS) > MAX_REQUESTS:
            RECENT_REQUESTS.pop()


def get_mock_images() -> dict:
    images = {}
    base_dir = r"c:\DVKN-CNNT\btl\bainhomkhac"
    if not os.path.exists(base_dir):
        # Fallback to relative path
        base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "bainhomkhac")
    if os.path.exists(base_dir):
        try:
            for filename in os.listdir(base_dir):
                if filename.lower().endswith((".jpg", ".jpeg", ".png")):
                    filepath = os.path.join(base_dir, filename)
                    with open(filepath, "rb") as f:
                        images[filename] = base64.b64encode(f.read()).decode("utf-8")
        except Exception:
            pass
    return images


def load_mock_images_on_startup():
    global RECENT_REQUESTS
    mock_images_dict = get_mock_images()
    mock_images = list(mock_images_dict.values())
    
    # Placeholder 1x1 grey GIF if no images loaded
    if not mock_images:
        mock_images = ["R0lGODlhAQABAIAAAMLCwgAAACH5BAAAAAAALAAAAAABAAEAAAICRAEAOw=="]

    t_now = datetime.now(timezone.utc)
    
    # 1. API v1 detect request (Person detected)
    req_id_1 = f"F-{t_now.strftime('%Y%m%d')}-0001"
    recent_1 = {
        "id": req_id_1,
        "method": "POST",
        "path": "/api/v1/detect",
        "status_code": "201 Created",
        "timestamp": (t_now - timedelta(minutes=5)).isoformat(timespec="seconds"),
        "time_display": (t_now - timedelta(minutes=5)).strftime("%H:%M:%S.000"),
        "camera_id": "CAM-001",
        "image_base64": mock_images[0 % len(mock_images)],
        "response_json": {
            "cameraId": "CAM-001",
            "riskLevel": "LOW",
            "timestamp": (t_now - timedelta(minutes=5)).isoformat(timespec="seconds"),
            "detectionId": req_id_1,
            "modelVersion": "yolov8x-coco-v2.1",
            "detectionType": "OBJECT",
            "detectedObjects": [
                {
                    "label": "PERSON",
                    "confidence": 0.8367946147918701,
                    "boundingBox": {"x": 120, "y": 240, "width": 80, "height": 180}
                },
                {
                    "label": "OTHER",
                    "confidence": 0.5532746315002441,
                    "boundingBox": {"x": 120, "y": 240, "width": 80, "height": 180}
                }
            ]
        }
    }

    # 2. Face match request (Match decision)
    trace_id_2 = f"T-FM-{t_now.strftime('%Y%m%d')}-0002"
    recent_2 = {
        "id": trace_id_2,
        "method": "POST",
        "path": "/vision/face-match",
        "status_code": "200 OK",
        "timestamp": (t_now - timedelta(minutes=10)).isoformat(timespec="seconds"),
        "time_display": (t_now - timedelta(minutes=10)).strftime("%H:%M:%S.000"),
        "camera_id": trace_id_2,
        "image_base64": mock_images[1 % len(mock_images)],
        "response_json": {
            "matchId": str(uuid.uuid4()),
            "traceId": trace_id_2,
            "decision": "MATCH",
            "confidence": 0.95,
            "subjectId": "SV001",
            "reason": None,
            "modelVersion": "v2.1.0",
            "processedAt": (t_now - timedelta(minutes=10)).isoformat(timespec="seconds")
        }
    }

    # 3. API v1 detect request (No threat)
    req_id_3 = f"F-{t_now.strftime('%Y%m%d')}-0003"
    recent_3 = {
        "id": req_id_3,
        "method": "POST",
        "path": "/api/v1/detect",
        "status_code": "201 Created",
        "timestamp": (t_now - timedelta(minutes=15)).isoformat(timespec="seconds"),
        "time_display": (t_now - timedelta(minutes=15)).strftime("%H:%M:%S.000"),
        "camera_id": "CAM-001",
        "image_base64": mock_images[2 % len(mock_images)],
        "response_json": {
            "cameraId": "CAM-001",
            "riskLevel": "NONE",
            "timestamp": (t_now - timedelta(minutes=15)).isoformat(timespec="seconds"),
            "detectionId": req_id_3,
            "modelVersion": "yolov8x-coco-v2.1",
            "detectionType": "OBJECT",
            "detectedObjects": []
        }
    }

    # 4. Predict request (Dummy YOLO prediction)
    req_id_4 = f"P-{uuid.uuid4().hex[:8]}"
    recent_4 = {
        "id": req_id_4,
        "method": "POST",
        "path": "/predict",
        "status_code": "200 OK",
        "timestamp": (t_now - timedelta(minutes=20)).isoformat(timespec="seconds"),
        "time_display": (t_now - timedelta(minutes=20)).strftime("%H:%M:%S.000"),
        "camera_id": "N/A",
        "image_base64": None,
        "response_json": {
            "objects": ["person", "bicycle"],
            "confidence": [0.98, 0.85]
        }
    }

    with lock:
        RECENT_REQUESTS.clear()
        RECENT_REQUESTS.extend([recent_1, recent_2, recent_3, recent_4])


# Load mock data on initialization
load_mock_images_on_startup()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": SERVICE_NAME, "version": SERVICE_VERSION}


@app.post("/predict", response_model=Prediction)
def predict() -> Prediction:
    res = Prediction(objects=["person", "bicycle"], confidence=[0.98, 0.85])
    t_now = datetime.now(timezone.utc)
    req_id = f"P-{uuid.uuid4().hex[:8]}"
    request_log = {
        "id": req_id,
        "method": "POST",
        "path": "/predict",
        "status_code": "200 OK",
        "timestamp": t_now.isoformat(timespec="seconds"),
        "time_display": t_now.strftime("%H:%M:%S.%f")[:-3],
        "camera_id": "N/A",
        "image_base64": None,
        "response_json": {
            "objects": res.objects,
            "confidence": res.confidence
        }
    }
    add_recent_request(request_log)
    return res


@app.post("/vision/face-match", response_model=FaceMatchResult)
def face_match(payload: FaceMatchRequest) -> FaceMatchResult:
    decision = "MATCH"
    confidence = 0.95
    subject_id = "SV001"
    
    if payload.imageRef and "003" in payload.imageRef:
        decision = "MISMATCH"
        confidence = 0.35
        subject_id = None
        
    result = FaceMatchResult(
        matchId=str(uuid.uuid4()),
        traceId=payload.traceId,
        decision=decision,
        confidence=confidence,
        subjectId=subject_id,
        reason=None,
        modelVersion="v2.1.0",
        processedAt=datetime.now(timezone.utc).isoformat(timespec="seconds")
    )

    # Resolve mock image reference for face matching logs
    img_b64 = None
    mock_imgs = get_mock_images()
    if mock_imgs:
        matched_img = None
        for filename, b64 in mock_imgs.items():
            if payload.imageRef and filename in payload.imageRef:
                matched_img = b64
                break
        if not matched_img:
            matched_img = list(mock_imgs.values())[1 % len(mock_imgs)]
        img_b64 = matched_img

    t_now = datetime.now(timezone.utc)
    request_log = {
        "id": payload.traceId,
        "method": "POST",
        "path": "/vision/face-match",
        "status_code": "200 OK",
        "timestamp": result.processedAt,
        "time_display": t_now.strftime("%H:%M:%S.%f")[:-3],
        "camera_id": payload.traceId,
        "image_base64": img_b64,
        "response_json": {
            "matchId": result.matchId,
            "traceId": result.traceId,
            "decision": result.decision,
            "confidence": result.confidence,
            "subjectId": result.subjectId,
            "reason": result.reason,
            "modelVersion": result.modelVersion,
            "processedAt": result.processedAt
        }
    }
    add_recent_request(request_log)

    return result


@app.post("/api/v1/detect", response_model=DetectionResponse)
def detect(payload: DetectionRequest) -> DetectionResponse:
    detections = []
    unknown_person = False
    risk_level = "none"

    if random.random() < 0.8:
        detections.append(
            DetectionItem(
                label="person",
                confidence=0.92,
                bbox=DetectionBBox(x=120, y=80, width=210, height=430)
            )
        )
        if random.random() < 0.5:
            unknown_person = True
            risk_level = "warning"
        else:
            unknown_person = False
            risk_level = "none"

    if payload.motion_score > 0.8:
        risk_level = "warning"

    response = DetectionResponse(
        request_id=payload.request_id,
        camera_id=payload.camera_id,
        timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        detections=detections,
        unknown_person=unknown_person,
        risk_level=risk_level
    )

    detected_objects_formatted = []
    for d in detections:
        detected_objects_formatted.append({
            "label": d.label.upper(),
            "confidence": d.confidence,
            "boundingBox": {
                "x": d.bbox.x if d.bbox else 0,
                "y": d.bbox.y if d.bbox else 0,
                "width": d.bbox.width if d.bbox else 0,
                "height": d.bbox.height if d.bbox else 0
            }
        })

    log_response_json = {
        "cameraId": payload.camera_id,
        "riskLevel": risk_level.upper(),
        "timestamp": response.timestamp,
        "detectionId": payload.request_id,
        "modelVersion": "yolov8x-coco-v2.1",
        "detectionType": "OBJECT",
        "detectedObjects": detected_objects_formatted
    }

    t_now = datetime.now(timezone.utc)
    request_log = {
        "id": payload.request_id,
        "method": "POST",
        "path": "/api/v1/detect",
        "status_code": "201 Created",
        "timestamp": response.timestamp,
        "time_display": t_now.strftime("%H:%M:%S.%f")[:-3],
        "camera_id": payload.camera_id,
        "image_base64": payload.image_base64,
        "response_json": log_response_json
    }
    
    add_recent_request(request_log)

    return response


@app.post("/vision/detect")
def vision_detect(payload: DetectionRequest) -> DetectionResponse:
    res = detect(payload)
    with lock:
        if RECENT_REQUESTS and RECENT_REQUESTS[0]["id"] == payload.request_id:
            RECENT_REQUESTS[0]["path"] = "/vision/detect"
    return res


# --- NEW ENDPOINTS FOR DASHBOARD MONITORING ---

@app.get("/api/vision/requests")
def get_recent_requests():
    with lock:
        trimmed_requests = []
        for r in RECENT_REQUESTS:
            trimmed_r = {k: v for k, v in r.items() if k != "image_base64"}
            trimmed_r["has_image"] = r.get("image_base64") is not None
            trimmed_requests.append(trimmed_r)
        return trimmed_requests


@app.get("/api/vision/snapshot/{request_id}")
def get_snapshot(request_id: str):
    with lock:
        for r in RECENT_REQUESTS:
            if r["id"] == request_id:
                img_b64 = r.get("image_base64")
                if img_b64:
                    try:
                        img_data = base64.b64decode(img_b64)
                        return Response(content=img_data, media_type="image/jpeg")
                    except Exception:
                        pass
                break
    # Return grey placeholder
    try:
        from PIL import Image, ImageDraw
        import io
        img = Image.new("RGB", (640, 480), color=(15, 23, 42))
        draw = ImageDraw.Draw(img)
        draw.text((220, 230), "No Camera Image Data Available", fill=(148, 163, 184))
        img_byte_arr = io.BytesIO()
        img.save(img_byte_arr, format="JPEG")
        return Response(content=img_byte_arr.getvalue(), media_type="image/jpeg")
    except Exception:
        return Response(content=b"", media_type="image/jpeg")


@app.get("/", response_class=HTMLResponse)
def get_landing_page():
    html_content = r"""<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI Vision Inspector - Smart Campus</title>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-primary: #f8fafc;
            --bg-secondary: #f1f5f9;
            --bg-panel: #ffffff;
            --border-subtle: #e2e8f0;
            --text-primary: #0f172a;
            --text-secondary: #475569;
            --text-muted: #94a3b8;
            --accent-blue: #3b82f6;
            --accent-emerald: #10b981;
            --accent-rose: #f43f5e;
            --radius-md: 8px;
            --radius-lg: 12px;
        }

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
        }

        /* Header Styles */
        header {
            height: 64px;
            background: var(--bg-panel);
            border-bottom: 1px solid var(--border-subtle);
            backdrop-filter: blur(20px);
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 0 24px;
            z-index: 10;
        }

        .header-title-area {
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .logo-icon {
            color: var(--accent-blue);
            font-size: 20px;
            display: flex;
            align-items: center;
        }

        .header-title-area h1 {
            font-size: 18px;
            font-weight: 700;
            background: linear-gradient(135deg, var(--text-primary) 0%, var(--accent-blue) 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .header-actions {
            display: flex;
            align-items: center;
            gap: 16px;
        }

        .btn-contract {
            background: rgba(59, 130, 246, 0.1);
            color: var(--accent-blue);
            border: 1px solid rgba(59, 130, 246, 0.2);
            padding: 8px 16px;
            border-radius: var(--radius-md);
            text-decoration: none;
            font-size: 13px;
            font-weight: 600;
            transition: all 0.2s ease;
        }

        .btn-contract:hover {
            background: rgba(59, 130, 246, 0.2);
            border-color: var(--accent-blue);
            transform: translateY(-1px);
        }

        .status-pill {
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

        .status-dot {
            width: 8px;
            height: 8px;
            background-color: var(--accent-emerald);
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

        /* Workspace Grid */
        .workspace {
            display: flex;
            flex: 1;
            height: calc(100vh - 64px);
            overflow: hidden;
        }

        .panel {
            display: flex;
            flex-direction: column;
            height: 100%;
            overflow: hidden;
            border-right: 1px solid var(--border-subtle);
            background-color: var(--bg-secondary);
        }

        .panel:last-child {
            border-right: none;
        }

        .panel-header {
            padding: 16px 20px;
            font-size: 12px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 1.5px;
            color: var(--text-secondary);
            border-bottom: 1px solid var(--border-subtle);
            background: var(--bg-secondary);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        /* Left Panel - Recent Requests */
        .panel-requests {
            width: 340px;
            min-width: 320px;
        }

        .request-list {
            flex: 1;
            overflow-y: auto;
            padding: 16px;
        }

        .request-card {
            background: var(--bg-panel);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 14px;
            margin-bottom: 12px;
            cursor: pointer;
            transition: all 0.2s ease;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.02);
        }

        .request-card:hover {
            background: rgba(255, 255, 255, 0.8);
            border-color: var(--border-subtle);
        }

        .request-card.active {
            background: rgba(59, 130, 246, 0.08);
            border-color: var(--accent-blue);
            box-shadow: 0 0 12px rgba(59, 130, 246, 0.15);
        }

        .card-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }

        .request-path {
            font-weight: 600;
            font-size: 13px;
            color: var(--text-primary);
        }

        .method-tag {
            color: var(--accent-blue);
            font-weight: 700;
            margin-right: 4px;
        }

        .status-badge {
            font-size: 11px;
            font-weight: 600;
            padding: 2px 8px;
            border-radius: 4px;
        }

        .status-ok {
            background: rgba(59, 130, 246, 0.1);
            color: var(--accent-blue);
            border: 1px solid rgba(59, 130, 246, 0.2);
        }

        .status-created {
            background: rgba(16, 185, 129, 0.1);
            color: var(--accent-emerald);
            border: 1px solid rgba(16, 185, 129, 0.2);
        }

        .card-bottom {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 12px;
            color: var(--text-muted);
        }

        .camera-id {
            color: var(--text-secondary);
        }

        /* Middle Panel - Inspection View */
        .panel-inspection {
            flex: 1;
            background-color: var(--bg-secondary);
            display: flex;
            flex-direction: column;
        }

        .inspection-content {
            flex: 1;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 24px;
            overflow: hidden;
            position: relative;
        }

        .image-wrapper {
            position: relative;
            max-width: 100%;
            max-height: 100%;
            background: var(--bg-primary);
            border-radius: var(--radius-lg);
            border: 1px solid var(--border-subtle);
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.05);
            overflow: hidden;
            display: flex;
            justify-content: center;
            align-items: center;
        }

        #inspector-img {
            max-width: 100%;
            max-height: 70vh;
            display: block;
            object-fit: contain;
        }

        /* Bounding Box Overlays */
        .bbox-overlay {
            position: absolute;
            border: 2px solid var(--accent-emerald);
            box-sizing: border-box;
            pointer-events: none;
            transition: all 0.15s ease;
        }

        .bbox-label {
            position: absolute;
            top: -22px;
            left: -2px;
            color: #ffffff;
            font-size: 10px;
            font-weight: 700;
            padding: 2px 6px;
            white-space: nowrap;
            border-radius: 2px 2px 0 0;
            letter-spacing: 0.5px;
        }

        /* Right Panel - JSON Viewer */
        .panel-json {
            width: 460px;
            min-width: 380px;
        }

        .json-content {
            flex: 1;
            overflow-y: auto;
            background-color: #0f172a;
            padding: 20px;
        }

        pre {
            margin: 0;
            font-family: 'JetBrains Mono', monospace;
            font-size: 13px;
            line-height: 1.6;
            color: #cbd5e1;
            white-space: pre-wrap;
            word-break: break-all;
        }

        /* Code Color Highlighting */
        .j-key { color: var(--accent-rose); font-weight: 600; }
        .j-string { color: var(--accent-emerald); }
        .j-number { color: var(--accent-blue); }
        .j-boolean { color: #f59e0b; }
        .j-null { color: var(--text-muted); }
    </style>
</head>
<body>
    <header>
        <div class="header-title-area">
            <span class="logo-icon">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"></path><circle cx="12" cy="13" r="4"></circle></svg>
            </span>
            <h1>AI Vision Inspector</h1>
        </div>
        <div class="header-actions">
            <a href="/docs" class="btn-contract" target="_blank">OpenAPI Contract</a>
            <div class="status-pill">
                <span class="status-dot"></span>
                Listening on /vision/detect
            </div>
        </div>
    </header>

    <div class="workspace">
        <!-- Left Panel: Recent Requests (Split) -->
        <div class="panel panel-requests">
            <div class="panel-header">
                <span>Detections (201 Created)</span>
            </div>
            <div class="request-list" id="detection-list" style="flex: 1; overflow-y: auto;">
                <!-- Detections go here -->
            </div>
            
            <div class="panel-header" style="border-top: 1px solid var(--border-color);">
                <span>Face Match & API (200 OK)</span>
            </div>
            <div class="request-list" id="face-match-list" style="flex: 1; overflow-y: auto; border-top: none;">
                <!-- Face matches go here -->
            </div>
        </div>

        <!-- Middle Panel: Inspection View -->
        <div class="panel panel-inspection">
            <div class="panel-header">
                <span>Inspection View</span>
            </div>
            <div class="inspection-content">
                <div class="image-wrapper" id="image-wrapper">
                    <img id="inspector-img" src="" alt="Inspection frame" style="display: none;">
                </div>
            </div>
        </div>

        <!-- Right Panel: JSON Viewer -->
        <div class="panel panel-json">
            <div class="panel-header">
                <span>Response Payload</span>
            </div>
            <div class="json-content">
                <pre><code id="json-code">Select a request from the list to view its response payload.</code></pre>
            </div>
        </div>
    </div>

    <script>
        let requestsCache = [];
        let selectedRequestId = null;
        let resizeTimeout = null;

        // Code highlight script
        function syntaxHighlight(json) {
            if (typeof json !== 'string') {
                 json = JSON.stringify(json, undefined, 2);
            }
            json = json.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
            return json.replace(/("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+-]?\d+)?)/g, function (match) {
                let cls = 'j-number';
                if (/^"/.test(match)) {
                    if (/:$/.test(match)) {
                        cls = 'j-key';
                    } else {
                        cls = 'j-string';
                    }
                } else if (/true|false/.test(match)) {
                    cls = 'j-boolean';
                } else if (/null/.test(match)) {
                    cls = 'j-null';
                }
                return '<span class="' + cls + '">' + match + '</span>';
            });
        }

        async function pollRequests() {
            try {
                const response = await fetch('/api/vision/requests');
                if (!response.ok) throw new Error("HTTP connection failed");
                const data = await response.json();
                
                // Redraw list if data changes
                if (JSON.stringify(data) !== JSON.stringify(requestsCache)) {
                    requestsCache = data;
                    renderRequestList(data);
                    
                    // Auto select the newest request on start
                    if (data.length > 0 && !selectedRequestId) {
                        selectRequest(data[0].id);
                    }
                }
            } catch (e) {
                console.error("Error polling requests:", e);
            }
        }

        function renderRequestList(requests) {
            const detectList = document.getElementById('detection-list');
            const faceList = document.getElementById('face-match-list');
            detectList.innerHTML = '';
            faceList.innerHTML = '';
            
            const detections = requests.filter(r => r.status_code.includes('201'));
            const otherRequests = requests.filter(r => !r.status_code.includes('201'));
            
            if (detections.length === 0) {
                detectList.innerHTML = '<div style="text-align: center; color: var(--text-muted); font-size: 13px; margin-top: 20px;">No detection requests.</div>';
            } else {
                detections.forEach(r => {
                    const card = createRequestCard(r);
                    detectList.appendChild(card);
                });
            }
            
            if (otherRequests.length === 0) {
                faceList.innerHTML = '<div style="text-align: center; color: var(--text-muted); font-size: 13px; margin-top: 20px;">No match requests.</div>';
            } else {
                otherRequests.forEach(r => {
                    const card = createRequestCard(r);
                    faceList.appendChild(card);
                });
            }
        }

        function createRequestCard(r) {
            const card = document.createElement('div');
            card.className = 'request-card' + (r.id === selectedRequestId ? ' active' : '');
            card.setAttribute('data-id', r.id);
            card.onclick = () => selectRequest(r.id);
            
            const is201 = r.status_code.includes('201');
            const badgeClass = is201 ? 'status-created' : 'status-ok';
            
            card.innerHTML = `
                <div class="card-top">
                    <span class="request-path">
                        <span class="method-tag">${r.method}</span>
                        ${r.path}
                    </span>
                    <span class="status-badge ${badgeClass}">${r.status_code}</span>
                </div>
                <div class="card-bottom">
                    <span class="camera-id">${r.camera_id}</span>
                    <span class="timestamp">${r.time_display}</span>
                </div>
            `;
            return card;
        }

        function selectRequest(id) {
            selectedRequestId = id;
            
            // Toggle active card CSS using data-id
            const cards = document.querySelectorAll('.request-card');
            cards.forEach(card => {
                if (card.getAttribute('data-id') === id) {
                    card.classList.add('active');
                } else {
                    card.classList.remove('active');
                }
            });
            
            const req = requestsCache.find(r => r.id === id);
            if (!req) return;
            
            // Load image
            const img = document.getElementById('inspector-img');
            const wrapper = document.getElementById('image-wrapper');
            
            // Clean older bounding boxes
            wrapper.querySelectorAll('.bbox-overlay').forEach(el => el.remove());
            
            if (req.has_image) {
                img.style.display = 'block';
                img.src = '/api/vision/snapshot/' + id;
                img.onload = () => drawBoxes(req);
            } else {
                img.style.display = 'none';
                img.src = '';
                
                // Show clean placeholder in wrapper
                const overlay = document.createElement('div');
                overlay.className = 'bbox-overlay';
                overlay.style.cssText = 'left:0; top:0; width:100%; height:100%; display:flex; justify-content:center; align-items:center; border:none; color:var(--text-muted); font-size:13px;';
                overlay.textContent = 'No frame image available for this request';
                wrapper.appendChild(overlay);
            }
            
            // Render JSON
            document.getElementById('json-code').innerHTML = syntaxHighlight(req.response_json);
        }

        function drawBoxes(req) {
            const wrapper = document.getElementById('image-wrapper');
            wrapper.querySelectorAll('.bbox-overlay').forEach(el => el.remove());
            
            let detections = [];
            const resp = req.response_json;
            
            if (resp.detectedObjects) {
                detections = resp.detectedObjects;
            } else if (resp.detections) {
                detections = resp.detections;
            }
            
            if (detections.length === 0) return;
            
            const img = document.getElementById('inspector-img');
            const naturalW = img.naturalWidth;
            const naturalH = img.naturalHeight;
            const renderW = img.clientWidth;
            const renderH = img.clientHeight;
            
            if (naturalW === 0 || renderW === 0) return;
            
            const scaleX = renderW / naturalW;
            const scaleY = renderH / naturalH;
            
            // Account for centering offset of the image inside wrapper
            const offsetX = (wrapper.clientWidth - renderW) / 2;
            const offsetY = (wrapper.clientHeight - renderH) / 2;
            
            detections.forEach(det => {
                let bbox = det.boundingBox || det.bbox;
                if (!bbox) return;
                
                const label = det.label || "OBJECT";
                const conf = det.confidence ? Math.round(det.confidence * 100) : null;
                
                const overlay = document.createElement('div');
                overlay.className = 'bbox-overlay';
                
                // Color formatting
                let color = 'var(--accent-blue)';
                if (label.toUpperCase() === 'PERSON') {
                    color = 'var(--accent-emerald)';
                } else if (['UNKNOWN', 'DANGER', 'WARNING'].includes(label.toUpperCase())) {
                    color = 'var(--accent-rose)';
                }
                
                overlay.style.borderColor = color;
                overlay.style.left = (bbox.x * scaleX + offsetX) + 'px';
                overlay.style.top = (bbox.y * scaleY + offsetY) + 'px';
                overlay.style.width = (bbox.width * scaleX) + 'px';
                overlay.style.height = (bbox.height * scaleY) + 'px';
                
                const labelDiv = document.createElement('div');
                labelDiv.className = 'bbox-label';
                labelDiv.style.backgroundColor = color;
                labelDiv.textContent = conf ? `${label.toUpperCase()} (${conf}%)` : label.toUpperCase();
                
                overlay.appendChild(labelDiv);
                wrapper.appendChild(overlay);
            });
        }

        // Redraw boxes on resize
        window.addEventListener('resize', () => {
            clearTimeout(resizeTimeout);
            resizeTimeout = setTimeout(() => {
                if (selectedRequestId) {
                    const req = requestsCache.find(r => r.id === selectedRequestId);
                    if (req && req.has_image) {
                        drawBoxes(req);
                    }
                }
            }, 100);
        });

        // Initialize polling
        pollRequests();
        setInterval(pollRequests, 2000);
    </script>
</body>
</html>"""
    return HTMLResponse(content=html_content, status_code=200)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000)