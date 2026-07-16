# Hướng dẫn Chạy Local - Core Business Service (Đề 6)

Tài liệu này hướng dẫn cách cài đặt và chạy dịch vụ Core Business (De6) trực tiếp trên máy host (localhost) mà không sử dụng Docker Compose cho ứng dụng chính.

---

## 1. Chuẩn bị môi trường

### Yêu cầu tối thiểu:
- **Python 3.11+**
- **Cơ sở dữ liệu PostgreSQL** (Có thể chạy qua Docker hoặc cài trực tiếp trên máy)
- Thư viện quản lý gói **pip**

### Cài đặt thư viện:
Tạo môi trường ảo và cài đặt các phụ thuộc:
```bash
python -m venv .venv
# Trên Windows
.venv\Scripts\activate
# Trên macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

---

## 2. Cấu hình biến môi trường

Sao chép tệp `.env.example` thành `.env` và cập nhật các cấu hình chạy local:
```bash
cp .env.example .env
```

**Cấu hình khuyến nghị chạy local (`.env`):**
```env
APP_HOST=127.0.0.1
APP_PORT=8081
AUTH_TOKEN=lab-token
SERVICE_NAME=core-business
SERVICE_VERSION=1.0.0

# Database
DB_HOST=127.0.0.1
DB_PORT=5432
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=coredb

# Tích hợp dịch vụ (Sử dụng localhost của các dịch vụ đối tác)
VISION_SERVICE_URL=http://127.0.0.1:9000
NOTIFICATION_SERVICE_URL=http://127.0.0.1:8080

# HiveMQ Cloud connection
MQTT_HOST=f6f78e87db4a4c189dd3d706745a5e93.s1.eu.hivemq.cloud
MQTT_PORT=8883
MQTT_USERNAME=DVKN_IOT_2026
MQTT_PASSWORD=ThaiBao12A@
MQTT_DECISION_TOPIC=smart-campus/events/decision
MQTT_SENSOR_TOPIC=smart-campus/events/sensor
MQTT_CAMERA_TOPIC=smart-campus/events/camera
```

---

## 3. Chạy cơ sở dữ liệu PostgreSQL local

Để chạy nhanh một database Postgres trên máy local bằng Docker:
```bash
docker run --name pg-local -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=coredb -p 5432:5432 -d postgres:15-alpine
```

---

## 4. Khởi chạy ứng dụng

Chạy dịch vụ API bằng uvicorn:
```bash
uvicorn core_app.main:app --app-dir src --host 127.0.0.1 --port 8081 --reload
```

Sau khi chạy thành công, bạn có thể truy cập:
- API Health Check: `http://127.0.0.1:8081/health`
- Giao diện Dashboard kiểm soát: `http://127.0.0.1:8081/`
- Tài liệu API tự động (Swagger): `http://127.0.0.1:8081/docs`

---

## 5. Kiểm thử nhanh các API chính

### Kiểm tra sức khỏe:
```bash
curl http://127.0.0.1:8081/health
```

### Giả lập quẹt thẻ qua Access Gate:
```bash
curl -X POST http://127.0.0.1:8081/access/check \
  -H "Authorization: Bearer lab-token" \
  -H "Content-Type: application/json" \
  -d '{"cardId": "RFID-2026-001", "gateId": "GATE-01", "direction": "IN", "timestamp": "2026-06-19T09:00:00Z"}'
```
