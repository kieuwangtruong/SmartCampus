import urllib.request
import json
import sys

services = {
    "De1 (IoT Ingestion)": "http://127.0.0.1:8001/health",
    "De2 (Camera Stream)": "http://127.0.0.1:8002/health",
    "De3 (Access Gate)": "http://127.0.0.1:8003/health",
    "De4 (AI Vision)": "http://127.0.0.1:9000/health",
    "De5 (Analytics)": "http://127.0.0.1:8005/health",
    "De6 (Core Business)": "http://127.0.0.1:8081/health",
    "De7 (Notification)": "http://127.0.0.1:8080/health"
}

def test_services():
    print("\n" + "="*50)
    print("HEALTH CHECK FOR SMART CAMPUS SERVICES")
    print("="*50)
    
    online_count = 0
    for name, url in services.items():
        try:
            req = urllib.request.Request(url, method='GET')
            with urllib.request.urlopen(req, timeout=2) as response:
                status_code = response.getcode()
                body = json.loads(response.read().decode('utf-8'))
                status_text = body.get("status", "ok")
                print(f"[ ONLINE ] {name:<22} : ONLINE (HTTP {status_code}) -> status: {status_text}")
                online_count += 1
        except Exception as e:
            print(f"[OFFLINE ] {name:<22} : OFFLINE ({str(e)})")
            
    print("="*50)
    print(f"Summary: {online_count}/{len(services)} services are ONLINE.")
    print("="*50 + "\n")
    return online_count == len(services)

if __name__ == "__main__":
    test_services()
