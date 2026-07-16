# 📂 Thư mục Minh Chứng Tích Hợp (Đề 6 — Core Business Service)

Thư mục này dùng để lưu trữ toàn bộ minh chứng vận hành của nhóm để giảng viên chấm điểm cho **Tiêu chí G: Minh chứng đầy đủ (1.5 điểm)**.

Bạn hãy chụp ảnh màn hình và lưu các file vào thư mục này theo đúng quy định dưới đây:

## 📸 Danh sách các minh chứng cần chụp:

1.  **`docker-compose-ps.png`**:
    *   *Cách chụp:* Mở Terminal/PowerShell tại thư mục dự án, gõ lệnh `docker compose ps` rồi chụp màn hình hiển thị cả 3 container (`fit4110-api-lab05`, `fit4110-db-lab05`, `fit4110-ai-lab05`) đều đang chạy (`running`).
2.  **`health-local.png`**:
    *   *Cách chụp:* Gọi API `/health` qua trình duyệt hoặc Postman/Curl từ localhost: `http://localhost:8081/health`. Chụp lại JSON kết quả trả về `200 OK`.
3.  **`health-partner.png`**:
    *   *Cách chụp:* Nhờ nhóm đối tác (ví dụ Đề 3) gõ lệnh `curl http://<IP_CỦA_BẠN>:8081/health` từ máy của họ. Chụp lại màn hình terminal của đối tác gọi thành công.
4.  **`integration-evidence.png`**:
    *   *Cách chụp:* Chụp kết quả gửi request `/access/check` (dùng Postman hoặc Curl) cho cả 2 trường hợp:
        *   Trường hợp `ALLOW` (Kịch bản 3.1).
        *   Trường hợp `DENY` do thẻ bị khóa hoặc nhận diện khuôn mặt không khớp (Kịch bản 3.2 hoặc 3.3).
5.  **`logs-compose.txt`**:
    *   *Cách xuất:* Sau khi demo xong toàn bộ các luồng (quẹt thẻ, nhận tin cảm biến MQTT, gửi cảnh báo sang Đề 7), chạy lệnh sau để xuất toàn bộ log của hệ thống ra file:
        ```bash
        docker compose logs > reports/logs-compose.txt
        ```

*(Lưu ý: Nếu có quay video demo ngắn dưới 1 phút thể hiện toàn bộ luồng tích hợp, hãy đặt tên là `demo-integration-de6.mp4` và lưu vào thư mục này).*
