# Service Boundary - Core Business Service (Đề 6)

Tài liệu này xác định ranh giới và trách nhiệm của **Core Business Service** (Đề tài 6, Nhóm 12) trong hệ thống Smart Campus.

---

## 1. Phạm vi trách nhiệm (Scope of Responsibility)
Dịch vụ này đóng vai trò là "Bộ não trung tâm" của toàn bộ hệ thống Smart Campus. Dịch vụ chịu trách nhiệm:
- **Xác thực quyền ra vào:** Nhận yêu cầu từ cổng kiểm soát (De3), đối chiếu với cơ sở dữ liệu để kiểm tra tính hợp lệ của thẻ (trạng thái hoạt động, thời hạn thẻ).
- **Áp dụng chính sách thời gian (Policy Engine):** So khớp khung giờ ra vào của từng đối tượng (Nhân viên, Học viên, Khách) và từng ngày trong tuần.
- **Tích hợp kiểm soát sinh trắc học:** Gọi dịch vụ AI Vision (De4) để đối sánh khuôn mặt thực tế với ảnh gốc của chủ thẻ trước khi cấp quyền mở cổng.
- **Ủy quyền và Cảnh báo:** Đẩy tín hiệu mở cổng hoặc hiển thị lỗi ra cổng (De3), tự động gửi cảnh báo khẩn cấp tới dịch vụ Báo động (De7) và ghi nhật ký quyết định.
- **Tiêu thụ và xử lý sự kiện môi trường:** Subscribe các topic MQTT từ cảm biến (De1) và camera an ninh (De2) để tự động kích hoạt còi/đèn báo (De7) khi có nguy cơ hỏa hoạn hoặc xâm nhập.

---

## 2. Ranh giới Giao tiếp (Communication Boundaries)

### 2.1. Dữ liệu Đầu vào (Input Interface)
- **Phương thức REST API (Provider):**
  - **Endpoint:** `POST /access/check` (Nhận từ Access Gate - De3, yêu cầu Bearer Token).
  - **Endpoint:** `GET /health` (Kiểm tra sức khỏe dịch vụ).
  - **Endpoint:** `GET /policies/access` (Cung cấp danh sách chính sách).
- **Phương thức MQTT Subscriber:**
  - **Topic cảm biến:** `smart-campus/events/sensor` (Nhận từ IoT Ingestion - De1 để theo dõi nhiệt độ, khói, CO2).
  - **Topic an ninh:** `smart-campus/events/camera` (Nhận từ Camera Stream - De2 để theo dõi chuyển động).

### 2.2. Dữ liệu Đầu ra (Output Interface)
- **Gọi API ngoài (REST Client):**
  - **AI Face Match:** `POST /vision/face-match` (Gọi tới AI Vision Service - De4 để đối khớp khuôn mặt).
  - **Notification Alerts:** `POST /alerts` (Gọi tới Notification Service - De7 để phát chuông/còi khẩn cấp).
- **Publish sự kiện:** MQTT Publisher
  - **Topic quyết định:** `smart-campus/events/decision` (Phát lên HiveMQ Broker cho Analytics - De5).

---

## 3. Khử lỗi và Độ tin cậy (Fault Tolerance & Fallback)
- **AI Vision Fallback:** Khi AI Vision (De4) bị offline hoặc phản hồi quá 3.0 giây, Core Business tự động áp dụng chế độ Mock Fallback (mặc định khớp khuôn mặt cho thẻ VIP/Employee) để không làm tắc nghẽn cổng ra vào và ghi nhận cảnh báo lỗi kết nối.
- **Notification Fallback:** Khi Notification (De7) gặp sự cố, Core Business vẫn tiếp tục xử lý và ghi log cảnh báo cục bộ, không gây crash luồng xác thực chính.
- **Cơ sở dữ liệu độc lập:** Dữ liệu lịch sử giao dịch và danh sách chính sách được quản lý bền vững thông qua cơ sở dữ liệu PostgreSQL (`coredb`).
