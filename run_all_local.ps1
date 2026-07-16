# PowerShell script to start all 7 Smart Campus services locally in separate windows

Write-Host "Starting all 7 services in separate PowerShell windows..." -ForegroundColor Cyan

# 1. De1: IoT Ingestion (Port 8001)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd C:\DVKN-CNNT\btl\De1_IoT_Ingestion_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose; Write-Host 'Starting De1 IoT Ingestion...' -ForegroundColor Yellow; .\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8001"

# 2. De2: Camera Stream (Port 8002)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd C:\DVKN-CNNT\btl\De2_Camera_Stream_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose; Write-Host 'Starting De2 Camera Stream...' -ForegroundColor Yellow; .\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8002"

# 3. De3: Access Gate (Port 8003)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd C:\DVKN-CNNT\btl\De3_Access_Gate\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose; Write-Host 'Starting De3 Access Gate...' -ForegroundColor Yellow; .\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8003"

# 4. De4: AI Vision (Port 9000)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd C:\DVKN-CNNT\btl\De4_AI_Vision_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose; Write-Host 'Starting De4 AI Vision...' -ForegroundColor Yellow; .\.venv\Scripts\python.exe -m uvicorn ai_service.main:app --app-dir src --host 127.0.0.1 --port 9000"

# 5. De5: Analytics (Port 8005)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd C:\DVKN-CNNT\btl\De5_Analytics_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose; Write-Host 'Starting De5 Analytics...' -ForegroundColor Yellow; .\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8005"

# 6. De6: Core Business (Port 8081)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd C:\DVKN-CNNT\btl\De6_Core_Business_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose; Write-Host 'Starting De6 Core Business...' -ForegroundColor Yellow; .\.venv\Scripts\python.exe -m uvicorn core_app.main:app --app-dir src --host 127.0.0.1 --port 8081"

# 7. De7: Notification (Port 8080)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd C:\DVKN-CNNT\btl\De7_Notification_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose; Write-Host 'Starting De7 Notification...' -ForegroundColor Yellow; .\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8080"

Write-Host "All windows launched successfully!" -ForegroundColor Green
