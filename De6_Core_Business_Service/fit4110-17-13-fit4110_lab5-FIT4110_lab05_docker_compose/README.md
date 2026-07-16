# Smart Campus — Core Business Service (Đề 6 - Nhóm 12)

Dịch vụ **Core Business Service (De6)** là bộ não trung tâm của nền tảng vận hành thông minh **Smart Campus Operations Platform (Product B)**. 

Dịch vụ này chịu trách nhiệm thu thập, phân tích nghiệp vụ, đưa ra quyết định xác thực ra vào tại các cổng, phối hợp với dịch vụ AI Vision (De4), gửi cảnh báo qua Notification (De7) và lưu trữ nhật ký giao dịch vào cơ sở dữ liệu PostgreSQL.

---

## 1. Thành viên thực hiện (Nhóm 12)
- **Tên nhóm:** Nhóm 12 - Lớp Dịch vụ kết nối và Công nghệ nền tảng (FIT4110)
- **Sản phẩm:** Product B

---

## 2. Công nghệ sử dụng
- **Backend Framework:** FastAPI (Python 3.11)
- **Cơ sở dữ liệu:** PostgreSQL 15 (lưu trữ danh sách chính sách ra vào và lịch sử giao dịch)
- **Giao thức liên lạc:** 
  - **HTTP REST API:** Giao tiếp đồng bộ để xác thực thẻ (Access Gate -> Core) và đối khớp khuôn mặt (Core -> AI Vision).
  - **MQTT (HiveMQ Cloud):** Giao tiếp bất đồng bộ để nhận sự kiện cảm biến (De1), camera (De2) và publish quyết định ra vào (De6 -> Analytics De5).

---

## 3. Cấu trúc thư mục dịch vụ
Thư mục dự án được tổ chức chuẩn hóa theo mô hình microservices khuyến nghị:
```text
De6_Core_Business_Service/fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose/
├── openapi.yaml                 # Hợp đồng API chuẩn OpenAPI/Swagger
├── service_boundary.md          # Định nghĩa ranh giới dịch vụ
├── Dockerfile                   # Hướng dẫn đóng gói container
├── docker-compose.yml           # File compose chạy đơn lẻ
├── RUN_LOCAL.md                 # Hướng dẫn chạy localhost không qua Docker
├── requirements.txt             # Danh sách thư viện Python phụ thuộc
├── src/
│   ├── core_app/
│   │   ├── main.py              # File khởi chạy chính của API & MQTT client
│   │   ├── config.py            # Cấu hình biến môi trường và IP liên kết
│   │   ├── db.py                # Kết nối và khởi tạo database PostgreSQL
│   │   ├── services/
│   │   │   ├── policy_engine.py  # Xử lý nghiệp vụ phân quyền ra vào
│   │   │   └── integration_client.py # Client gọi API AI Vision và Notification
│   │   └── templates/
│   │       └── dashboard.html   # Giao diện Dashboard Glassmorphic kiểm soát an ninh
├── tests/
│   ├── postman_collection.json  # Bộ kiểm thử tích hợp API qua Postman
│   └── environment_local.json   # Môi trường chạy kiểm thử cục bộ
└── evidence/
    └── core_business_test_report.md # Minh chứng kết quả kiểm thử và khả năng chịu lỗi
```

---

## 4. Giao diện Dashboard Trung tâm B6
Dịch vụ cung cấp một giao diện giám sát Glassmorphic hiện đại tại `http://localhost:8081` để theo dõi các luồng dữ liệu thời gian thực:
- **Thống kê tổng quan:** Tổng số lượt xử lý, số dịch vụ đang hoạt động trực tuyến, số thẻ bị chặn, số sự cố khẩn cấp.
- **Giám sát Camera Cổng:** Nhúng luồng camera an ninh thời gian thực trực tiếp từ trường học.
- **Nhật ký Sự kiện Live:** Cập nhật tức thời các giao dịch quẹt thẻ ra vào và cảnh báo cảm biến vượt ngưỡng từ HiveMQ.
- **Form kiểm tra thủ công:** Cho phép quản trị viên giả lập gửi yêu cầu `/access/check` ngay trên giao diện web.
- **Nút sơ tán khẩn cấp (Evacuation):** Mở khóa toàn bộ các cửa khi có tín hiệu hỏa hoạn.

---

## 5. Hướng dẫn chạy và tích hợp

### Cách 1: Chạy Master Docker Compose (Khuyên dùng)
Để chạy toàn bộ hệ thống gồm 7 dịch vụ kết nối với nhau, hãy di chuyển ra thư mục gốc dự án và chạy:
```bash
docker compose up -d --build
```

### Cách 2: Chạy riêng lẻ dịch vụ Core Business (Local)
Vui lòng đọc hướng dẫn chi tiết tại tệp [RUN_LOCAL.md](file:///c:/DVKN-CNNT/btl/De6_Core_Business_Service/fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose/RUN_LOCAL.md).

### Kiểm tra kiểm thử API:
Bộ sưu tập các request kiểm thử tự động được cung cấp tại thư mục `tests/`. Bạn có thể chạy kiểm tra thông qua Postman Runner hoặc sử dụng công cụ **Newman** để kiểm thử tự động qua giao diện dòng lệnh.
