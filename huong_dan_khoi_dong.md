# 🚀 Hướng Dẫn Cài Đặt & Chạy Hệ Thống Smart Campus Trên Máy Mới

> **Hướng dẫn này dành cho máy tính Windows hoàn toàn mới, chưa cài gì.**
> Tất cả lệnh chạy trong **PowerShell** (mở bằng quyền **Administrator**).

> ⚠️ **KHÔNG CẦN CÀI DOCKER.** Hệ thống chạy hoàn toàn bằng Python local. Docker là tùy chọn phụ.

---

## 📋 Bảng Tổng Quan 7 Dịch Vụ

| # | Tên Service | Port | Giao diện |
|---|------------|------|-----------|
| 1 | De1 – IoT Ingestion | `8001` | http://127.0.0.1:8001 |
| 2 | De2 – Camera Stream | `8002` | http://127.0.0.1:8002 |
| 3 | De3 – Access Gate | `8003` | http://127.0.0.1:8003 |
| 4 | De4 – AI Vision | `9000` | http://127.0.0.1:9000 |
| 5 | De5 – Analytics | `8005` | http://127.0.0.1:8005 |
| 6 | De6 – Core Business | `8081` | http://127.0.0.1:8081 |
| 7 | De7 – Notification | `8080` | http://127.0.0.1:8080 |

---

## 📦 BƯỚC 1 – Cài Python (Bắt buộc)

### 1.1 Tải Python 3.12

- Vào https://www.python.org/downloads/
- Tải **Python 3.12.x** (phiên bản 3.12.1 trở lên)

### 1.2 Cài đặt

- **✅ Tick vào "Add Python to PATH"** (QUAN TRỌNG!)
- Chọn **"Install Now"**
- Đợi cài xong

### 1.3 Kiểm tra

```powershell
python --version
```
→ Kết quả mong đợi: `Python 3.12.x`

```powershell
pip --version
```
→ Kết quả mong đợi: `pip 24.x.x from ...`

---

## 📂 BƯỚC 2 – Copy Thư Mục Dự Án

Copy toàn bộ thư mục `btl` sang máy mới vào đường dẫn:

```
c:\DVKN-CNNT\btl
```

> ⚠️ **Đường dẫn phải giống y hệt** `c:\DVKN-CNNT\btl` vì các script dùng đường dẫn tuyệt đối.

> ⚠️ **XÓA thư mục `.venv`** trong từng service (nếu copy theo). Chúng ta sẽ tạo mới ở bước sau.

Cấu trúc thư mục sau khi copy:

```
c:\DVKN-CNNT\btl\
├── De1_IoT_Ingestion_Service\
├── De2_Camera_Stream_Service\
├── De3_Access_Gate\
├── De4_AI_Vision_Service\
├── De5_Analytics_Service\
├── De6_Core_Business_Service\
├── De7_Notification_Service\
├── run_all_background.py
├── run_all_local.ps1
├── test_health_all.py
├── toggle_env.py
└── huong_dan_khoi_dong.md  (file này)
```

---

## 🔀 BƯỚC 3 – Chuyển Sang Chế Độ Local

Đảm bảo các file `.env` được set đúng cho chế độ **local** (127.0.0.1):

```powershell
cd c:\DVKN-CNNT\btl
python toggle_env.py --mode local
```

> Script này tự động cập nhật tất cả file `.env` để các service gọi nhau qua `127.0.0.1` thay vì tên container Docker.

---

## 🛠️ BƯỚC 4 – Tạo Virtual Environment & Cài Thư Viện

**Copy toàn bộ** khối lệnh dưới đây, dán vào PowerShell rồi chạy:

```powershell
# === De1: IoT Ingestion ===
cd "c:\DVKN-CNNT\btl\De1_IoT_Ingestion_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# === De2: Camera Stream ===
cd "c:\DVKN-CNNT\btl\De2_Camera_Stream_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# === De3: Access Gate ===
cd "c:\DVKN-CNNT\btl\De3_Access_Gate\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# === De4: AI Vision ===
cd "c:\DVKN-CNNT\btl\De4_AI_Vision_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# === De5: Analytics ===
cd "c:\DVKN-CNNT\btl\De5_Analytics_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# === De6: Core Business ===
cd "c:\DVKN-CNNT\btl\De6_Core_Business_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# === De7: Notification ===
cd "c:\DVKN-CNNT\btl\De7_Notification_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

Write-Host "`nDONE! All 7 virtual environments created." -ForegroundColor Green
```

> ⏱️ Mất khoảng **3-5 phút** tuỳ tốc độ mạng.

---

## 🚀 BƯỚC 5 – Khởi Động Tất Cả Service

### Cách 1: Chạy nền bằng Python (khuyên dùng)

```powershell
cd c:\DVKN-CNNT\btl
python run_all_background.py
```

> Nhấn `Ctrl+C` để thoát script (service vẫn chạy nền).

### Cách 2: Mở 7 cửa sổ riêng (dễ xem log)

```powershell
cd c:\DVKN-CNNT\btl
.\run_all_local.ps1
```

> Nếu bị lỗi **"Execution Policy"**, chạy lệnh sau trước:
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
> ```

---

## ✅ BƯỚC 6 – Kiểm Tra Sức Khỏe (Health Check)

Đợi **10 giây** sau khi khởi động, rồi chạy:

```powershell
cd c:\DVKN-CNNT\btl
python test_health_all.py
```

**Kết quả mong đợi:**

```
==================================================
HEALTH CHECK FOR SMART CAMPUS SERVICES
==================================================
[ ONLINE ] De1 (IoT Ingestion)   : ONLINE (HTTP 200)
[ ONLINE ] De2 (Camera Stream)   : ONLINE (HTTP 200)
[ ONLINE ] De3 (Access Gate)     : ONLINE (HTTP 200)
[ ONLINE ] De4 (AI Vision)       : ONLINE (HTTP 200)
[ ONLINE ] De5 (Analytics)       : ONLINE (HTTP 200)
[ ONLINE ] De6 (Core Business)   : ONLINE (HTTP 200)
[ ONLINE ] De7 (Notification)    : ONLINE (HTTP 200)
==================================================
Summary: 7/7 services are ONLINE.
==================================================
```

---

## 🛑 DỪNG TẤT CẢ SERVICE

```powershell
cd c:\DVKN-CNNT\btl
foreach ($port in @(8001, 8002, 8003, 9000, 8005, 8081, 8080)) {
  $pids = netstat -ano | Select-String ":$port\s" | ForEach-Object { ($_ -split '\s+')[-1] } | Sort-Object -Unique
  foreach ($pid in $pids) {
    if ($pid -and $pid -ne "0") {
      Write-Host "Killing PID $pid on port $port" -ForegroundColor Yellow
      taskkill /F /PID $pid 2>$null
    }
  }
}
Write-Host "Done! All ports freed." -ForegroundColor Green
```

---

## 🔄 QUY TRÌNH NHANH (những lần sau – đã cài xong rồi)

Mỗi khi mở máy hoặc khởi động lại:

```powershell
cd c:\DVKN-CNNT\btl
python run_all_background.py
# Đợi 10 giây
python test_health_all.py
```

---

## 🔧 CHẠY TỪNG SERVICE RIÊNG LẺ

### De1 – IoT Ingestion (Port 8001)
```powershell
cd "c:\DVKN-CNNT\btl\De1_IoT_Ingestion_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
.\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8001
```

### De2 – Camera Stream (Port 8002)
```powershell
cd "c:\DVKN-CNNT\btl\De2_Camera_Stream_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
.\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8002
```

### De3 – Access Gate (Port 8003)
```powershell
cd "c:\DVKN-CNNT\btl\De3_Access_Gate\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
.\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8003
```

### De4 – AI Vision (Port 9000)
```powershell
cd "c:\DVKN-CNNT\btl\De4_AI_Vision_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
.\.venv\Scripts\python.exe -m uvicorn ai_service.main:app --app-dir src --host 127.0.0.1 --port 9000
```

### De5 – Analytics (Port 8005)
```powershell
cd "c:\DVKN-CNNT\btl\De5_Analytics_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
.\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8005
```

### De6 – Core Business (Port 8081)
```powershell
cd "c:\DVKN-CNNT\btl\De6_Core_Business_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
.\.venv\Scripts\python.exe -m uvicorn core_app.main:app --app-dir src --host 127.0.0.1 --port 8081
```

### De7 – Notification (Port 8080)
```powershell
cd "c:\DVKN-CNNT\btl\De7_Notification_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose"
.\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8080
```

---

## 📦 Thư Viện Mỗi Service (Tham Khảo)

| Service | Thư viện |
|---------|----------|
| **De1** | fastapi, uvicorn, pydantic, requests, paho-mqtt |
| **De2** | fastapi, uvicorn, pydantic, requests, paho-mqtt, Pillow, numpy |
| **De3** | fastapi, uvicorn, pydantic, requests, paho-mqtt |
| **De4** | fastapi, uvicorn, pydantic, requests |
| **De5** | fastapi, uvicorn, pydantic, requests, paho-mqtt |
| **De6** | fastapi, uvicorn, pydantic, requests, psycopg2-binary, paho-mqtt |
| **De7** | fastapi, uvicorn, pydantic, requests |

---

## 🐳 (TÙY CHỌN) Chạy Bằng Docker Compose

> **Chỉ dùng nếu máy mới đã cài Docker Desktop.** Nếu không có Docker → bỏ qua mục này.

### Cài Docker Desktop
- Tải từ https://www.docker.com/products/docker-desktop/
- Cài xong → mở Docker Desktop → đợi engine sẵn sàng

### Chuyển env sang chế độ Docker
```powershell
cd c:\DVKN-CNNT\btl
python toggle_env.py --mode docker
```

### Chạy toàn bộ
```powershell
cd c:\DVKN-CNNT\btl
docker-compose up --build -d
```

### Dừng
```powershell
docker-compose down
```

### Quay lại chế độ Local (nếu muốn)
```powershell
python toggle_env.py --mode local
```

---

## ❓ XỬ LÝ SỰ CỐ

| Vấn đề | Giải pháp |
|--------|-----------|
| `python` không nhận lệnh | Cài lại Python, **nhớ tick "Add to PATH"** |
| Lỗi `Execution Policy` khi chạy `.ps1` | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` |
| Port đã bị chiếm | Chạy lệnh kill port ở mục **Dừng Tất Cả Service** |
| `ModuleNotFoundError` | Vào thư mục service đó → chạy lại `.\.venv\Scripts\pip.exe install -r requirements.txt` |
| `Address already in use` | Port đang bị chiếm → kill port |
| Service OFFLINE khi health check | Chạy lệnh riêng lẻ của service đó để xem log lỗi |
| `.venv` không tạo được | Kiểm tra Python đã cài đúng, thử `python -m venv .venv` lại |
| Lỗi `psycopg2` ở De6 | Package `psycopg2-binary` đã có sẵn trong requirements, chạy lại pip install |
