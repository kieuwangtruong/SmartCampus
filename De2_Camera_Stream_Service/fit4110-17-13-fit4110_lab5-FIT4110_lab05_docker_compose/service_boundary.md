# Service Boundary - Camera Stream Service

Tài liệu này xác định ranh giới và trách nhiệm của **Camera Stream Service** (Đề tài 2) trong hệ thống Smart Campus.

---

## 1. Phạm vi trách nhiệm (Scope of Responsibility)
Dịch vụ này là điểm kết nối và xử lý luồng video đầu tiên của campus. Dịch vụ chịu trách nhiệm:
- Kết nối tới luồng video MJPEG từ Pi Camera.
- Lọc frame ảnh (Throttling) để giảm tần suất gửi dữ liệu (ví dụ: chỉ lấy 1 frame mỗi giây hoặc khi phát hiện chuyển động).
- Thực hiện thuật toán phát hiện chuyển động cục bộ (Motion Detection) để xác định xem có sự kiện chuyển động hay không, tránh gây tải cho hệ thống AI.
- Thực hiện tiền xử lý ảnh (Resize, chuyển grayscale, nén định dạng JPEG).
- Đóng gói và gửi frame ảnh dưới dạng base64 qua API REST của **AI Vision Service** (`POST /api/v1/detect`).
- Nhận kết quả phân tích từ AI Vision Service, sau đó đóng gói thành sự kiện nghiệp vụ và publish kết quả lên HiveMQ topic `smart-campus/events/camera` phục vụ cho nhóm Core Business.

---

## 2. Ranh giới Giao tiếp (Communication Boundaries)

### 2.1. Dữ liệu Đầu vào (Input Interface)
- **Phương thức chính:** MJPEG Video Stream
  - **URL:** `https://camera.labaiotdnu.app/video?key=matkhau_cua_ban`
- **Phương thức kiểm tra (REST API):**
  - **Endpoint:** `GET /health` (Kiểm tra sức khỏe dịch vụ, trả về `ok` khi camera kết nối bình thường, `degraded` khi camera mất kết nối và đang chạy chế độ Mock).

### 2.2. Dữ liệu Đầu ra (Output Interface)
- **Gọi API ngoài (REST Client):**
  - **Endpoint:** `POST /api/v1/detect` (Gọi tới AI Vision Service, mặc định chạy ở `http://localhost:9000/api/v1/detect`).
- **Publish kết quả:** MQTT Publisher
  - **Topic:** `smart-campus/events/camera`
  - **MQTT Broker:** HiveMQ Cloud (`f6f78e87db4a4c189dd3d706745a5e93.s1.eu.hivemq.cloud:8883` với SSL/TLS)

---

## 3. Khử lỗi và Fallback (Error Handling & Mock Mode)
- **Offline Mocking:** Khi camera stream bị lỗi kết nối hoặc trong môi trường offline, dịch vụ tự động chuyển sang chế độ giả lập frame (solid colors + moving shapes) để đảm bảo không bị gián đoạn và có thể kiểm thử toàn bộ hệ thống offline.
- **AI Timeout Handling:** Tự động bắt lỗi và ghi nhận log `ai_timeout` hoặc `ai_unavailable` khi AI Vision Service gặp sự cố kết nối, đảm bảo không sập ứng dụng chính.
