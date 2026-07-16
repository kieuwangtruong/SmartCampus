import requests
import json
import sys

# Force stdout to use UTF-8 encoding for Vietnamese characters
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

headers = {
    "Authorization": "Bearer lab-token",
    "Content-Type": "application/json"
}

print("=== 1. TESTING AI VISION INTEGRATION (NHÓM 4) ===")
payload_allow = {
    "cardId": "RFID-2026-001",
    "gateId": "GATE-01",
    "direction": "IN",
    "timestamp": "2026-06-18T10:00:00+07:00"
}
try:
    print(f"Sending check request for valid card: {payload_allow['cardId']}...")
    res = requests.post("http://localhost:8081/access/check", json=payload_allow, headers=headers, timeout=5.0)
    print("Local HTTP Status:", res.status_code)
    print("Local Response:")
    print(json.dumps(res.json(), indent=2, ensure_ascii=False))
except Exception as e:
    print("Error sending allow request:", e)

print("\n=== 2. TESTING NOTIFICATION INTEGRATION (NHÓM 7) ===")
payload_deny = {
    "cardId": "RFID-2026-004",
    "gateId": "GATE-01",
    "direction": "IN",
    "timestamp": "2026-06-18T10:00:00+07:00"
}
try:
    print(f"Sending check request for blocked card: {payload_deny['cardId']}...")
    res = requests.post("http://localhost:8081/access/check", json=payload_deny, headers=headers, timeout=5.0)
    print("Local HTTP Status:", res.status_code)
    print("Local Response:")
    print(json.dumps(res.json(), indent=2, ensure_ascii=False))
except Exception as e:
    print("Error sending deny request:", e)
