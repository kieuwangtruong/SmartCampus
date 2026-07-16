import subprocess
import os
import sys
import time

services = [
    {
        "name": "De1 (IoT Ingestion)",
        "dir": r"De1_IoT_Ingestion_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose",
        "cmd": r".\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8001"
    },
    {
        "name": "De2 (Camera Stream)",
        "dir": r"De2_Camera_Stream_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose",
        "cmd": r".\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8002"
    },
    {
        "name": "De3 (Access Gate)",
        "dir": r"De3_Access_Gate\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose",
        "cmd": r".\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8003"
    },
    {
        "name": "De4 (AI Vision)",
        "dir": r"De4_AI_Vision_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose",
        "cmd": r".\.venv\Scripts\python.exe -m uvicorn ai_service.main:app --app-dir src --host 127.0.0.1 --port 9000"
    },
    {
        "name": "De5 (Analytics)",
        "dir": r"De5_Analytics_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose",
        "cmd": r".\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8005"
    },
    {
        "name": "De6 (Core Business)",
        "dir": r"De6_Core_Business_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose",
        "cmd": r".\.venv\Scripts\python.exe -m uvicorn core_app.main:app --app-dir src --host 127.0.0.1 --port 8081"
    },
    {
        "name": "De7 (Notification)",
        "dir": r"De7_Notification_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose",
        "cmd": r".\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8080"
    }
]

base_dir = r"c:\DVKN-CNNT\btl"

print("Starting all 7 services in background...")
processes = []

for svc in services:
    svc_dir = os.path.join(base_dir, svc["dir"])
    print(f"Launching {svc['name']}...")
    try:
        # Launch using Popen so it runs in background and survives
        p = subprocess.Popen(
            svc["cmd"],
            shell=True,
            cwd=svc_dir,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | 0x00000008 # DETACHED_PROCESS
        )
        processes.append((svc["name"], p.pid))
        print(f"  Launched {svc['name']} with PID {p.pid}")
    except Exception as e:
        print(f"  Failed to launch {svc['name']}: {e}")

time.sleep(3)
print("\nActive processes launched:")
for name, pid in processes:
    print(f"  {name}: PID {pid}")

print("\nEntering daemon monitoring loop. Press Ctrl+C to terminate.")
try:
    while True:
        # Check if any process has died
        time.sleep(1)
except KeyboardInterrupt:
    print("\nDaemon terminated. Exiting.")

