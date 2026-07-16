# SMART CAMPUS OPERATIONS PLATFORM — INTEGRATION FLOW (BUỔI 6)
## Tài liệu tích hợp liên nhóm — Product B

> **Kịch bản thực tế buổi demo:**
> - Nhóm 2 (Camera Stream): dùng **camera thật** chụp ảnh khuôn mặt thật
> - Nhóm 4 (AI Vision): nhận ảnh thật từ Nhóm 2, nhưng **trả về kết quả giả lập (Mock JSON)**
> - Nhóm 3 (Access Gate): gửi **fake data quẹt thẻ** theo kịch bản có sẵn
> - Nhóm 6 (Core Business): đối chiếu với **DB thật (PostgreSQL)**, ra quyết định thật
> - Nhóm 5 (Analytics): bắt sự kiện qua MQTT, hiển thị Dashboard

---

## 1. Bảng IP & Port (Cập nhật đầu buổi demo)

> Cập nhật cột IP ngay sau khi bật iPhone Hotspot (dải `172.20.10.x`)

| Nhóm | Tên dịch vụ         | IP máy demo       | Port chính | Giao thức chính |
| :--: | :------------------ | :---------------: | :--------: | :-------------- |
| 1    | IoT Ingestion       | `172.20.10.__`    | `8001`     | MQTT Publish    |
| 2    | Camera Stream       | `172.20.10.__`    | `8002`     | REST + MQTT Pub |
| 3    | Access Gate         | `172.20.10.__`    | `8003`     | REST Consumer   |
| 4    | AI Vision           | `172.20.10.__`    | `9000`     | REST Provider   |
| 5    | Analytics           | `172.20.10.__`    | `8005`     | MQTT Subscribe  |
| 6    | Core Business       | `172.20.10.__`    | `8081`     | REST + MQTT     |
| 7    | Notification        | `172.20.10.__`    | `8080`     | REST Provider   |

---

## 2. MQTT Broker (HiveMQ Cloud — Chung toàn hệ thống)

```
Host:     <hivemq-broker-host>.hivemq.cloud
Port:     8883 (TLS/SSL)
Protocol: mqtts
```

| Topic                              | Publisher      | Subscriber(s)         | Mô tả                                  |
| :--------------------------------- | :------------- | :-------------------- | :------------------------------------- |
| `smart-campus/events/sensor`       | Nhóm 1         | Nhóm 6, Nhóm 5        | Dữ liệu cảm biến IoT (nhiệt độ, độ ẩm)|
| `smart-campus/events/camera`       | Nhóm 2         | Nhóm 6, Nhóm 5        | Cảnh báo an ninh camera                |
| `smart-campus/events/decision`     | Nhóm 6         | Nhóm 5                | Kết quả quyết định ra/vào              |

---

## 3. Luồng Chính 1: Xác thực Quẹt Thẻ (Đồng bộ - HTTP REST)

### 3.1 Sơ đồ luồng

```
[Người dùng quẹt thẻ tại cổng]
         │
         ▼
 Nhóm 3 (Access Gate)
 POST /access/check → Nhóm 6
         │
         ▼
 Nhóm 6 (Core Business) ─── Đối chiếu DB PostgreSQL
         │                   (Kiểm tra thẻ hợp lệ, khung giờ, vai trò)
         ▼
 POST /vision/face-match → Nhóm 4
         │
         ▼
 Nhóm 4 (AI Vision) ─── Nhận ảnh thật từ Nhóm 2
         │               Trả về Mock JSON (không quét DB ảnh)
         ▼
 Nhóm 6 nhận kết quả → Ra quyết định ALLOW / DENY
         │
         ├── Lưu DB PostgreSQL (nhật ký giao dịch)
         ├── Publish MQTT → smart-campus/events/decision
         ├── (Nếu DENY) POST /alerts → Nhóm 7
         │
         ▼
 HTTP Response → Nhóm 3 (Access Gate)
         │
         ▼
 [Mở cổng hoặc Hiển thị thông báo từ chối]
```

### 3.2 Chi tiết API Contract

#### BƯỚC 1: Nhóm 3 → Nhóm 6
```
Method:   POST
URL:      http://<IP_NHOM_6>:8081/access/check
Headers:  Content-Type: application/json
```

**Request Body:**
```json
{
  "cardId": "RFID-2026-001",
  "gateId": "GATE-01",
  "direction": "IN",
  "timestamp": "2026-06-19T09:00:00Z"
}
```

**Ràng buộc:**
- `cardId`: Bắt buộc đúng format `RFID-YYYY-NNN`
- `gateId`: Bắt buộc đúng format `GATE-NN`
- `direction`: Chỉ nhận `"IN"` hoặc `"OUT"`
- `timestamp`: ISO 8601, không được nằm trong tương lai

**Response ALLOW (200 OK):**
```json
{
  "decision": "ALLOW",
  "decisionId": "48b6f3c2-d3a9-450f-a78b-d779f048d281",
  "cardId": "RFID-2026-001",
  "gateId": "GATE-01",
  "policyId": "POL-001",
  "reasonCode": "VALID_CARD",
  "expiresAt": null,
  "checkedAt": "2026-06-19T09:00:02Z"
}
```

**Response DENY (200 OK):**
```json
{
  "decision": "DENY",
  "decisionId": "f78a2e1d-8c4b-4720-9bfb-2c6e1d7a90f1",
  "cardId": "RFID-2026-003",
  "gateId": "GATE-01",
  "reasonCode": "CARD_EXPIRED",
  "reasonDetail": "Thẻ RFID-2026-003 đã hết hạn",
  "checkedAt": "2026-06-19T09:05:12Z"
}
```

**Response Lỗi Schema (422):**
```json
{
  "type": "https://tools.ietf.org/html/rfc7807",
  "title": "Validation Error",
  "status": 422,
  "detail": "cardId không đúng định dạng RFID-YYYY-NNN"
}
```

#### BƯỚC 2: Nhóm 6 → Nhóm 4
```
Method:   POST
URL:      http://<IP_NHOM_4>:9000/vision/face-match
Headers:  Content-Type: application/json
Timeout:  3 giây (Nhóm 6 tự ngắt nếu quá 3s)
```

**Request Body (Nhóm 6 gửi sang Nhóm 4):**
```json
{
  "cardId": "RFID-2026-001",
  "gateId": "GATE-01",
  "timestamp": "2026-06-19T09:00:01Z"
}
```

**Response từ Nhóm 4 (Mock — Trường hợp KHỚP):**
```json
{
  "is_match": true,
  "confidence": 0.99,
  "risk_level": "low"
}
```

**Response từ Nhóm 4 (Mock — Trường hợp KHÔNG KHỚP):**
```json
{
  "is_match": false,
  "confidence": 0.41,
  "risk_level": "high"
}
```

> **Lưu ý Nhóm 4:** Ảnh nhận từ Nhóm 2 chỉ để hiển thị lên UI demo. Kết quả `is_match` trả về là Mock JSON cứng, **không cần** chạy thuật toán nhận diện thật.

#### BƯỚC 3: Nhóm 6 → Nhóm 7 (Chỉ khi có vi phạm nghiêm trọng)
```
Method:   POST
URL:      http://<IP_NHOM_7>:8080/alerts
Headers:  Content-Type: application/json
```

**Request Body:**
```json
{
  "alert_id": "ALT-A8B9C102",
  "type": "unauthorized_access",
  "severity": "high",
  "message": "Phát hiện quẹt thẻ bị từ chối. Lý do: Khuôn mặt không khớp. Thẻ: RFID-2026-003 tại GATE-01.",
  "target": "security_team"
}
```

**Response từ Nhóm 7 (200 OK):**
```json
{
  "sent": true,
  "channel": "telegram",
  "status": "delivered"
}
```

---

## 4. Luồng Chính 2: Camera → AI Vision (Truyền ảnh thật)

### 4.1 Sơ đồ luồng

```
[Camera thật bắt ảnh khuôn mặt người đứng trước cổng]
         │
         ▼
 Nhóm 2 (Camera Stream)
 POST /vision/analyze → Nhóm 4 (gửi file ảnh thật)
         │
         ▼
 Nhóm 4 (AI Vision)
         ├── Lưu ảnh vào latest_face_capture (buffer tạm)
         ├── Hiển thị ảnh lên UI để giảng viên thấy ảnh THẬT
         └── (Chờ Nhóm 6 gọi /vision/face-match)
```

### 4.2 Chi tiết API Contract

#### Nhóm 2 → Nhóm 4 (Gửi ảnh thật)
```
Method:   POST
URL:      http://<IP_NHOM_4>:9000/vision/analyze
Headers:  Content-Type: multipart/form-data
```

**Form Data:**
```
file: [binary .jpg file]        ← Ảnh thật từ camera
camera_id: "CAM-GATE-01"
gate_id: "GATE-01"
timestamp: "2026-06-19T09:00:00Z"
```

**Hoặc gửi dạng JSON (Base64):**
```json
{
  "camera_id": "CAM-GATE-01",
  "gate_id": "GATE-01",
  "image_base64": "/9j/4AAQSkZJRgABAQEASABIAAD...",
  "timestamp": "2026-06-19T09:00:00Z"
}
```

**Response từ Nhóm 4 (200 OK):**
```json
{
  "received": true,
  "camera_id": "CAM-GATE-01",
  "message": "Frame captured and buffered successfully"
}
```

---

## 5. Luồng Bất đồng bộ: MQTT Events

### 5.1 Nhóm 2 → MQTT Broker (Publish cảnh báo camera)

**Topic:** `smart-campus/events/camera`

**Payload:**
```json
{
  "camera_id": "CAM-02",
  "location": "West Gate",
  "risk_level": "warning",
  "unknown_person": true,
  "timestamp": "2026-06-19T09:40:00Z"
}
```

### 5.2 Nhóm 1 → MQTT Broker (Publish dữ liệu cảm biến)

**Topic:** `smart-campus/events/sensor`

**Payload:**
```json
{
  "device_id": "TEMP-01",
  "location": "Server Room A",
  "temperature": 46.5,
  "humidity": 80,
  "motion": false,
  "status": "danger",
  "reason": "Nhiệt độ phòng máy vượt quá 45 độ C",
  "timestamp": "2026-06-19T09:40:00Z"
}
```

### 5.3 Nhóm 6 → MQTT Broker (Publish kết quả quyết định)

**Topic:** `smart-campus/events/decision`

**Payload:**
```json
{
  "decision": "ALLOW",
  "decisionId": "48b6f3c2-d3a9-450f-a78b-d779f048d281",
  "cardId": "RFID-2026-001",
  "gateId": "GATE-01",
  "reasonCode": "VALID_CARD",
  "checkedAt": "2026-06-19T09:00:02Z"
}
```

> Nhóm 5 (Analytics) subscribe topic này để cộng dồn số liệu cho Dashboard.

---

## 6. Database Nhóm 6 — Dữ liệu mẫu (Seed Data)

> **Chỉ Nhóm 6 có DB thật (PostgreSQL).** Các nhóm khác dùng dữ liệu fake/mock theo bảng này.

### Bảng thẻ mẫu (Thống nhất giữa tất cả các nhóm)

| cardId          | Tên chủ thẻ      | Vai trò  | Trạng thái | Khung giờ cho phép                    |
| :-------------- | :--------------- | :------- | :--------- | :------------------------------------ |
| `RFID-2026-001` | Nguyễn Văn A     | EMPLOYEE | ACTIVE     | T2-T6, 07:00 - 18:00                  |
| `RFID-2026-002` | Trần Thị B       | STUDENT  | ACTIVE     | T2-T7, 06:00 - 22:00                  |
| `RFID-2026-003` | Lê Văn C         | EMPLOYEE | EXPIRED    | — (thẻ hết hạn)                       |
| `RFID-2026-004` | Phạm Thị D       | VISITOR  | BLOCKED    | — (thẻ bị khóa)                       |
| `RFID-2026-005` | Hoàng Văn E      | VIP      | ACTIVE     | Mọi thời điểm                         |

### Kịch bản test theo dữ liệu mẫu

| Kịch bản | cardId dùng     | Kết quả mong đợi                   | reasonCode       |
| :------- | :-------------- | :--------------------------------- | :--------------- |
| Hợp lệ   | `RFID-2026-001` | `ALLOW`                            | `VALID_CARD`     |
| Sinh viên | `RFID-2026-002` | `ALLOW` (nếu đúng giờ)             | `VALID_CARD`     |
| Hết hạn  | `RFID-2026-003` | `DENY`                             | `CARD_EXPIRED`   |
| Bị khóa  | `RFID-2026-004` | `DENY` + Gọi sang Nhóm 7 cảnh báo | `CARD_BLOCKED`   |
| VIP      | `RFID-2026-005` | `ALLOW` (bất kỳ giờ nào)          | `VALID_CARD`     |
| Không tồn tại | `RFID-9999-999` | `DENY`                        | `UNKNOWN_CARD`   |

---

## 7. Xử lý lỗi khi Nhóm đối tác bị offline

| Tình huống | Nhóm bị offline | Xử lý tại Nhóm 6 | Kết quả trả về cho Nhóm 3 |
| :--- | :--- | :--- | :--- |
| AI Vision timeout (>3s) | Nhóm 4 | Dùng **Mock Fallback cục bộ**: mặc định `is_match: true` cho VIP/Employee | Vẫn trả `ALLOW`/`DENY` bình thường |
| Notification bị lỗi | Nhóm 7 | Ghi log nội bộ, **không crash**, không retry vô hạn | Vẫn trả `DENY` bình thường cho Nhóm 3 |

**Log mong đợi khi Nhóm 4 bị lỗi:**
```
[Warning] Failed to connect to AI Vision at http://172.20.10.y:9000 (timeout=3s). Using local fallback.
```

**Log mong đợi khi Nhóm 7 bị lỗi:**
```
[Warning] Failed to send alert to Notification Service. Alert logged locally.
```

---

## 8. Checklist tích hợp đầu Buổi 6

### Thứ tự thực hiện tại lớp:

```
[0:00 - 0:10]  Bật iPhone Hotspot, bật Maximize Compatibility, cắm sạc
[0:10 - 0:20]  Tất cả các nhóm kết nối vào cùng Hotspot, lấy IP (dải 172.20.10.x)
[0:20 - 0:25]  Điền IP vào bảng chung (Mục 1 ở trên), chia sẻ cho tất cả
[0:25 - 0:35]  Từng nhóm cập nhật file .env với IP đối tác, chạy docker compose up -d --build
[0:35 - 0:45]  Kiểm tra GET /health của từng nhóm
[0:45 - 0:55]  Test luồng quẹt thẻ thật: Nhóm 3 → Nhóm 6, Nhóm 2 → Nhóm 4
[0:55 - 1:00]  Chốt sẵn sàng, bắt đầu demo
```

### File .env mẫu cho từng nhóm:

**Nhóm 6 (Core Business) — cần điền IP của Nhóm 4 và Nhóm 7:**
```bash
# Nhóm 6 .env
DB_URL=postgresql://postgres:password@db:5432/campus_db
PORT=8081

VISION_SERVICE_URL=http://172.20.10._:9000      # IP máy Nhóm 4
NOTIFICATION_SERVICE_URL=http://172.20.10._:8080 # IP máy Nhóm 7

MQTT_BROKER=<hivemq-host>.hivemq.cloud
MQTT_PORT=8883
MQTT_USERNAME=<username>
MQTT_PASSWORD=<password>

AI_VISION_TIMEOUT=3.0
NOTIFY_TIMEOUT=3.0
```

**Nhóm 3 (Access Gate) — cần điền IP của Nhóm 6:**
```bash
# Nhóm 3 .env
PORT=8003
CORE_SERVICE_URL=http://172.20.10._:8081         # IP máy Nhóm 6
```

**Nhóm 2 (Camera Stream) — cần điền IP của Nhóm 4:**
```bash
# Nhóm 2 .env
PORT=8002
AI_VISION_URL=http://172.20.10._:9000            # IP máy Nhóm 4

MQTT_BROKER=<hivemq-host>.hivemq.cloud
MQTT_PORT=8883
MQTT_USERNAME=<username>
MQTT_PASSWORD=<password>
MQTT_TOPIC_CAMERA=smart-campus/events/camera
```

**Nhóm 4 (AI Vision) — cần điền IP của Nhóm 2 (nếu cần pull ảnh):**
```bash
# Nhóm 4 .env
PORT=9000
MOCK_AI=true        # Bật chế độ Mock — trả kết quả fake
```

**Nhóm 5 (Analytics) — cần IP Nhóm 6 và MQTT:**
```bash
# Nhóm 5 .env
PORT=8005
CORE_SERVICE_URL=http://172.20.10._:8081         # IP máy Nhóm 6 (nếu cần pull thêm data)

MQTT_BROKER=<hivemq-host>.hivemq.cloud
MQTT_PORT=8883
MQTT_USERNAME=<username>
MQTT_PASSWORD=<password>
MQTT_TOPICS=smart-campus/events/sensor,smart-campus/events/camera,smart-campus/events/decision
```

---

## 9. Health Check Endpoint (Bắt buộc tất cả các nhóm)

```
GET /health → 200 OK
```

| Nhóm | URL Health Check                      |
| :--: | :------------------------------------ |
| 1    | `http://172.20.10.__:8001/health`     |
| 2    | `http://172.20.10.__:8002/health`     |
| 3    | `http://172.20.10.__:8003/health`     |
| 4    | `http://172.20.10.__:9000/health`     |
| 5    | `http://172.20.10.__:8005/health`     |
| 6    | `http://172.20.10.__:8081/health`     |
| 7    | `http://172.20.10.__:8080/health`     |

**Response mẫu (200 OK):**
```json
{
  "status": "ok",
  "service": "core-business",
  "timestamp": "2026-06-19T09:00:00Z"
}
```

---

## 10. Kịch bản Demo Buổi 6 (4 bước ngắn gọn)

**Bước 1 — Trình bày vai trò (30 giây)**
> *"Nhóm 6 là Core Business — Não bộ trung tâm. Nhận yêu cầu quẹt thẻ từ Nhóm 3, tích hợp AI Vision của Nhóm 4, phát cảnh báo qua Nhóm 7, và publish kết quả lên MQTT cho Nhóm 5 Analytics."*

**Bước 2 — Demo ALLOW (1 phút)**
- Nhóm 2 chụp ảnh thật trước camera → Nhóm 4 nhận và hiển thị.
- Nhóm 3 gửi thẻ `RFID-2026-001` → Nhóm 6 trả `ALLOW` → Nhóm 3 hiển thị mở cổng.
- Nhóm 5 cập nhật Dashboard: +1 lượt vào.

**Bước 3 — Demo DENY + Alert (1 phút)**
- Nhóm 3 gửi thẻ `RFID-2026-004` (bị khóa) → Nhóm 6 trả `DENY` → Nhóm 6 tự động gọi Nhóm 7 → Telegram/Discord nhận cảnh báo.

**Bước 4 — Demo Fault Tolerance (30 giây)**
- Tắt container Nhóm 4 → Nhóm 3 gửi thẻ → Nhóm 6 tự động dùng Fallback cục bộ, hệ thống **không crash**, vẫn trả kết quả bình thường.
