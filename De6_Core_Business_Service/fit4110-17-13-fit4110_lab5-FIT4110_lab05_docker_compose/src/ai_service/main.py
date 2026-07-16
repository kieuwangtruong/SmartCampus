"""
Simple AI service mock for Lab 05.

This service exposes three endpoints:

* `GET /health` – returns status, service name and version.
* `POST /predict` – returns a dummy list of detected objects and confidences.
* `POST /vision/face-match` – returns simulated face match decisions.
"""

from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Optional
import uuid
from datetime import datetime, timezone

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


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": SERVICE_NAME, "version": SERVICE_VERSION}


@app.post("/predict", response_model=Prediction)
def predict() -> Prediction:
    # This dummy implementation always returns two objects
    return Prediction(objects=["person", "bicycle"], confidence=[0.98, 0.85])


@app.post("/vision/face-match", response_model=FaceMatchResult)
def face_match(payload: FaceMatchRequest) -> FaceMatchResult:
    # Logic giả lập khớp khuôn mặt cho buổi demo
    decision = "MATCH"
    confidence = 0.95
    subject_id = "SV001"
    
    # Nếu trong link ảnh chứa "003" hoặc "004", mock kết quả không khớp (mismatch/low confidence)
    if payload.imageRef and ("003" in payload.imageRef or "004" in payload.imageRef):
        decision = "MISMATCH"
        confidence = 0.35
        subject_id = None
        
    return FaceMatchResult(
        matchId=str(uuid.uuid4()),
        traceId=payload.traceId,
        decision=decision,
        confidence=confidence,
        subjectId=subject_id,
        reason="Mock decision" if decision == "MISMATCH" else None,
        modelVersion="v2.1.0",
        processedAt=datetime.now(timezone.utc).isoformat(timespec="seconds")
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000)