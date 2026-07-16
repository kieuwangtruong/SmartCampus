# Hướng dẫn chạy cục bộ (RUN_LOCAL.md) - Camera Stream Service

Dịch vụ này kết nối trực tiếp với camera stream, thực hiện lọc chuyển động bằng Pillow/numpy, gọi AI Vision Service và publish kết quả lên HiveMQ Cloud.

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
SERVICE_NAME=camera-stream
SERVICE_VERSION=0.5.0

# Camera & AI configuration
CAMERA_URL=https://camera.labaiotdnu.app/video?key=matkhau_cua_ban
AI_VISION_URL=http://localhost:9000/api/v1/detect

# HiveMQ Configuration
MQTT_HOST=f6f78e87db4a4c189dd3d706745a5e93.s1.eu.hivemq.cloud
MQTT_PORT=8883
MQTT_USERNAME=DVKN_IOT_2026
MQTT_PASSWORD=ThaiBao12A@
MQTT_OUTPUT_TOPIC=smart-campus/events/camera
```

---

## 3. Khởi chạy Dịch vụ

Chạy lệnh uvicorn sau để khởi động API FastAPI trên cổng `8002` (cần đổi sang cổng 8002 để tránh xung đột với Đề 1 chạy ở cổng 8000):
```bash
python -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8002 --reload
```

---

## 4. Chạy với Docker

Nếu muốn chạy bằng Docker độc lập:
```bash
# Build image
docker build -t camera-stream:latest .

# Chạy container
docker run -d -p 8002:8000 --name camera-stream --env-file .env camera-stream:latest
```
