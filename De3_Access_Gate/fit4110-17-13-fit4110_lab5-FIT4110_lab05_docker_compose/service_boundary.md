# Service Boundary - Access Gate Service

Tài liệu này xác định ranh giới và trách nhiệm của **Access Gate Service** (Đề tài 3) trong hệ thống Smart Campus.

---

## 1. Phạm vi trách nhiệm (Scope of Responsibility)
Dịch vụ này quản lý và giám sát hoạt động ra/vào của sinh viên/nhân viên tại các cổng kiểm soát (Gate). Dịch vụ chịu trách nhiệm:
- Lắng nghe sự kiện quẹt thẻ thô (raw RFID UID scan event) từ các đầu đọc thẻ thông qua MQTT.
- Validate định dạng dữ liệu đầu vào (Schema Validation).
- Đối chiếu mã thẻ (`uid`) nhận được với cơ sở dữ liệu/danh sách trắng hợp lệ (`uid_whitelist.csv`) được lưu trữ cục bộ.
- Phân loại kết quả truy cập:
  - Nếu mã thẻ hợp lệ: Trả về trạng thái `granted`, gán thông tin chi tiết của sinh viên (`student_id`, `full_name`, `class_name`).
  - Nếu mã thẻ không hợp lệ: Trả về trạng thái `denied` (từ chối truy cập).
- Đóng gói thông tin xử lý hoàn chỉnh và publish sự kiện processed lên HiveMQ topic `smart-campus/events/access` để các dịch vụ tiếp theo tiêu thụ (ví dụ: gửi cảnh báo khi quẹt thẻ thất bại).

---

## 2. Ranh giới Giao tiếp (Communication Boundaries)

### 2.1. Dữ liệu Đầu vào (Input Interface)
- **Phương thức chính:** MQTT Subscriber
  - **Topic:** `smart-campus/raw/access/rfid-uid`
  - **MQTT Broker:** HiveMQ Cloud (`f6f78e87db4a4c189dd3d706745a5e93.s1.eu.hivemq.cloud:8883` với SSL/TLS)
- **Phương thức phụ trợ (REST API):**
  - **Endpoint:** `GET /health` (Kiểm tra sức khỏe dịch vụ).

### 2.2. Dữ liệu Đầu ra (Output Interface)
- **Phương thức chính:** MQTT Publisher
  - **Topic:** `smart-campus/events/access`
  - **MQTT Broker:** HiveMQ Cloud (cùng broker kết nối)

---

## 3. Quản lý Dữ liệu (Data Store / Registry)
- **Danh sách trắng (Whitelist):** Danh sách UID thẻ và thông tin sinh viên hợp lệ được quản lý tĩnh trong file [uid_whitelist.csv](file:///C:/DVKN-CNNT/btl/De3_Access_Gate/fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose/src/iot_app/uid_whitelist.csv). Dữ liệu được tải trực tiếp lên bộ nhớ RAM khi ứng dụng khởi động.
- **Tính độc lập:** Dịch vụ không can thiệp vào logic phân quyền thời gian hay nghiệp vụ kiểm tra chéo (đối khớp khuôn mặt) của Core Business, nó chỉ chịu trách nhiệm dịch mã UID thô thành định danh sinh viên kèm kết quả đối chiếu whitelist cơ bản.
