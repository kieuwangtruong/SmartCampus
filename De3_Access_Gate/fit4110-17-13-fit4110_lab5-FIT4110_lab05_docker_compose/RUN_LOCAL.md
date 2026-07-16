# Hướng dẫn chạy cục bộ (RUN_LOCAL.md) - Access Gate Service

Dịch vụ này nhận diện sự kiện quẹt thẻ RFID thô, đối chiếu danh sách trắng và publish kết quả xử lý ra HiveMQ Cloud.

---

## 1. Chuẩn bị môi trường

Đảm bảo bạn đã cài đặt Python 3.11+ trên máy tính.

### Cài đặt Dependencies
Chạy lệnh sau để cài đặt các thư viện cần thiết:
```bash
pip install -r requirements.txt
```

---

## 2. Cấu hình biến môi trường (.env)

Sao chép file `.env.example` thành `.env` và chỉnh sửa các tham số nếu cần. Mặc định file `.env` đã được cấu hình:
```env
APP_HOST=0.0.0.0
APP_PORT=8000
AUTH_TOKEN=local-dev-token
SERVICE_NAME=access-gate
SERVICE_VERSION=0.5.0

# HiveMQ Configuration
MQTT_HOST=f6f78e87db4a4c189dd3d706745a5e93.s1.eu.hivemq.cloud
MQTT_PORT=8883
MQTT_USERNAME=DVKN2026
MQTT_PASSWORD=ThaiBao12A@
MQTT_INPUT_TOPIC=smart-campus/raw/access/rfid-uid
MQTT_OUTPUT_TOPIC=smart-campus/events/access
```

---

## 3. Khởi chạy Dịch vụ

Chạy lệnh uvicorn sau để khởi động API FastAPI trên cổng `8003` (để tránh xung đột với Đề 1 và Đề 2):
```bash
python -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8003 --reload
```

Khi chạy thành công:
1. API health check sẽ chạy ở địa chỉ `http://127.0.0.1:8003`.
2. Dịch vụ tự động chạy background thread subscribe dữ liệu quẹt thẻ thô từ topic `smart-campus/raw/access/rfid-uid`, tự động phân loại granted/denied và publish kết quả.

---

## 4. Chạy với Docker

Nếu muốn chạy bằng Docker độc lập:
```bash
# Build image
docker build -t access-gate:latest .

# Chạy container
docker run -d -p 8003:8000 --name access-gate --env-file .env access-gate:latest
```
