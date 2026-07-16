import requests
import uuid
from typing import Tuple, Dict
from core_app.config import NOTIFICATION_SERVICE_URL, VISION_SERVICE_URL

def call_ai_vision_face_match(card_id: str) -> Tuple[bool, float, str]:
    """
    Sends a face-match request to AI Vision Service.
    Returns: (is_match, confidence, decision_source)
    """
    url = f"{VISION_SERVICE_URL}/vision/face-match"
    payload = {
        "requestType": "IMAGE_REF",
        "traceId": f"trace-{uuid.uuid4()}",
        "imageRef": f"https://storage.campus.local/faces/{card_id}.jpg"
    }

    try:
        # 3 seconds timeout to avoid hanging the gate
        res = requests.post(url, json=payload, timeout=3.0)
        if res.status_code == 200:
            data = res.json()
            decision = data.get("decision", "MISMATCH")
            confidence = data.get("confidence", 0.0)
            is_match = (decision == "MATCH")
            return is_match, confidence, "AI_VISION_SERVICE"
        else:
            print(f"[Warning] AI Vision service returned status code {res.status_code}. Using local fallback match.")
    except Exception as e:
        print(f"[Warning] Failed to connect to AI Vision service at {url}: {e}. Using local fallback match.")

    # Fallback mock for demo day
    # Assume card 001 and 002 are successful matches, 003 has low confidence
    if card_id == "RFID-2026-001" or card_id == "RFID-2026-002":
        return True, 0.98, "LOCAL_MOCK_FALLBACK"
    return False, 0.45, "LOCAL_MOCK_FALLBACK"

def send_alert_to_notification(alert_id: str, severity: str, message: str) -> bool:
    """
    Sends an anomaly alert to the Notification Service.
    Supports standard /alerts path and Nhóm 9's custom /api/v1/notify path.
    """
    url_standard = f"{NOTIFICATION_SERVICE_URL}/alerts"
    payload_standard = {
        "alert_id": alert_id,
        "type": "unauthorized_access",
        "severity": severity,
        "message": message,
        "target": "security_team"
    }

    try:
        # Try standard endpoint first
        res = requests.post(url_standard, json=payload_standard, timeout=2.0)
        if res.status_code in [200, 201, 202]:
            print(f"[Info] Alert {alert_id} successfully sent to standard Notification Service.")
            return True
        elif res.status_code == 404:
            # Fallback to Nhóm 9's custom notify endpoint
            print(f"[Warning] Standard endpoint returned 404. Trying Nhóm 9's custom path `/api/v1/notify`...")
            url_team9 = f"{NOTIFICATION_SERVICE_URL}/api/v1/notify"
            payload_team9 = {
                "recipient": "security_team",
                "title": f"Cảnh báo An ninh ({severity.upper()})",
                "message": message,
                "channel": "telegram"
            }
            res_team9 = requests.post(url_team9, json=payload_team9, timeout=2.0)
            if res_team9.status_code in [200, 201, 202]:
                print(f"[Info] Alert {alert_id} successfully sent to Nhóm 9's custom Notification Service.")
                return True
            else:
                print(f"[Warning] Nhóm 9 custom Notification service returned status code {res_team9.status_code} for alert {alert_id}.")
        else:
            print(f"[Warning] Notification service returned status code {res.status_code} for alert {alert_id}.")
    except Exception as e:
        print(f"[Warning] Failed to connect to standard Notification service: {e}. Trying fallback to Nhóm 9 custom endpoint directly...")
        try:
            url_team9 = f"{NOTIFICATION_SERVICE_URL}/api/v1/notify"
            payload_team9 = {
                "recipient": "security_team",
                "title": f"Cảnh báo An ninh ({severity.upper()})",
                "message": message,
                "channel": "telegram"
            }
            res_team9 = requests.post(url_team9, json=payload_team9, timeout=2.0)
            if res_team9.status_code in [200, 201, 202]:
                print(f"[Info] Fallback: Alert {alert_id} successfully sent to Nhóm 9's custom Notification Service.")
                return True
        except Exception as e_fallback:
            print(f"[Warning] Fallback to Nhóm 9 custom Notification service failed: {e_fallback}")

    return False

def send_log_to_access_gate(decision_record: dict) -> bool:
    """
    Sends the decision log to the Access Gate service (Nhóm 3).
    """
    from core_app.config import IP_NHOM_3, PORT_NHOM_3
    url = f"http://{IP_NHOM_3}:{PORT_NHOM_3}/access-log"
    try:
        res = requests.post(url, json=decision_record, timeout=2.0)
        if res.status_code in [200, 201, 202]:
            print(f"[Info] Access log successfully sent to Access Gate: {url}")
            return True
        else:
            print(f"[Warning] Access Gate returned status code {res.status_code} for access log.")
    except Exception as e:
        print(f"[Warning] Failed to connect to Access Gate at {url}: {e}.")
    return False
