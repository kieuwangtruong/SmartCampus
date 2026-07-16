# 📋 Báo Cáo & Kịch Bản Thuyết Trình Demo — Đề Tài 6: Core Business Service
> **Học phần:** FIT4110 — Dịch vụ kết nối và Công nghệ nền tảng  
> **Nhóm thực hiện:** Nhóm 12 — Product B  
> **Thành viên:** [Điền tên các thành viên của nhóm vào đây]

Tài liệu này được biên soạn bám sát theo đúng **Mẫu 6 bước trình bày** và **Rubric chấm điểm 10.0** của Giảng viên để phục vụ buổi bảo vệ/demo tích hợp.

---

## 1. Vai Trò Của Dịch Vụ (Service Boundary)
*   **Tên Service:** Core Business Service (Dịch vụ xử lý nghiệp vụ trung tâm).
*   **Vai trò trong Smart Campus:** 
    *   Là "não bộ" của toàn bộ hệ thống Smart Campus. Dịch vụ này không sinh ra dữ liệu gốc mà chịu trách nhiệm tiếp nhận các sự kiện thô từ cảm biến, camera và cổng cửa, áp dụng các quy tắc chính sách (Access Control Policy & Anomaly Rules) để đưa ra quyết định (Cho phép/Từ chối ra vào, Tạo cảnh báo an ninh).
*   **Mô hình kết nối:** Đóng vai trò vừa là **Consumer** vừa là **Provider**:
    *   **Consumer (Nhận dữ liệu):** Nhận dữ liệu cảm biến (từ Đề 1 qua MQTT), sự kiện quẹt thẻ (từ Đề 3 qua HTTP REST) và kết quả nhận diện khuôn mặt (từ Đề 4 qua HTTP REST).
    *   **Provider (Gửi dữ liệu):** Cung cấp quyết định ra vào cho Đề 3, gửi cảnh báo (Alerts) cho Đề 7 qua HTTP REST, cung cấp dữ liệu quyết định cho Đề 5 (Analytics) để vẽ biểu đồ qua MQTT.

---

## 2. Dữ Liệu Đầu Vào (Input Data)
Core Business tiếp nhận 3 nguồn dữ liệu đầu vào chính:

1.  **Sự kiện quẹt thẻ (từ Đề 3 - Access Gate via HTTP POST `/access/check`):**
    ```json
    {
      "cardId": "RFID-2026-004",
      "gateId": "GATE-01",
      "direction": "IN",
      "timestamp": "2026-06-17T03:54:24Z"
    }
    ```
2.  **Sự kiện cảm biến (từ Đề 1 - IoT Ingestion via MQTT Topic `smart-campus/events/sensor`):**
    *   Nhận dữ liệu trạng thái môi trường đã được Đề 1 phân loại (`normal`, `warning`, `danger`).
3.  **Sự kiện hình ảnh (từ Đề 2 - Camera Stream via MQTT Topic `smart-campus/events/camera`):**
    *   Nhận thông tin phát hiện chuyển động hoặc cảnh báo người lạ từ camera.

---

## 3. Xử Lý Nghiệp Vụ (Business Logic & Policy Engine)
Khi nhận được Input, Core Business thực hiện quy trình xử lý 3 bước:

### Bước 3.1: Validate & Chuẩn hóa dữ liệu (RFC 7807)
*   Kiểm tra định dạng Regex của các trường: `cardId` phải có dạng `RFID-YYYY-NNN`, `gateId` phải là `GATE-NN`.
*   Validate logic thời gian: Từ chối nếu thời gian quẹt thẻ lớn hơn thời gian hiện tại của hệ thống (quẹt thẻ trong tương lai).

### Bước 3.2: Áp dụng Quy tắc Chính sách (Policy Engine)
*   **Chính sách Ra/Vào (Access Control):** Đối chiếu vai trò của chủ thẻ với 3 nhóm chính sách mặc định:
    1.  **POL-001 (Nhân viên - EMPLOYEE):** Cho phép ra vào từ `07:00 - 18:00` các ngày từ Thứ 2 đến Thứ 6.
    2.  **POL-002 (Học viên - STUDENT):** Cho phép ra vào từ `06:00 - 22:00` từ Thứ 2 đến Thứ 7.
    3.  **POL-003 (Khách - VISITOR):** Cho phép ra vào từ `08:00 - 17:00` từ Thứ 2 đến Thứ 6.
*   **Kiểm tra trạng thái thẻ (Card Status):**
    *   Nếu thẻ có trạng thái `EXPIRED` (Hết hạn - ví dụ thẻ `RFID-2026-003` của Bùi Thế Đạt) $\rightarrow$ Từ chối (`DENY`).
    *   Nếu thẻ có trạng thái `BLOCKED` (Bị khóa - ví dụ thẻ `RFID-2026-004` của Khách Vãng Lai) $\rightarrow$ Từ chối (`DENY`).

### Bước 3.3: Tích hợp AI Face Match (Đề 4)
*   Khi thẻ thuộc nhóm được phép (`ALLOW`), hệ thống sẽ gọi chéo sang **Đề 4 (AI Vision)** qua API `/vision/face-match` để so khớp khuôn mặt camera chụp được với ảnh hồ sơ thẻ. Nếu không khớp (`is_match = false`) $\rightarrow$ Phủ quyết quyết định, chuyển thành `DENY` (lý do: giả mạo thẻ).

---

## 4. Dữ Liệu Đầu Ra (Output Data)
*   **Quyết định phản hồi cho Đề 3 (HTTP Response):**
    *   *Trường hợp bị từ chối (DENY):*
        ```json
        {
          "decision": "DENY",
          "decisionId": "4af2d3cb-19b9-4ae4-9a7b-0dd5afb25c8d",
          "cardId": "RFID-2026-004",
          "gateId": "GATE-01",
          "reasonCode": "CARD_BLOCKED",
          "reasonDetail": "Thẻ RFID-2026-004 của Khách Vãng Lai đang bị khóa",
          "checkedAt": "2026-06-17T03:54:24Z"
        }
        ```
    *   *Trường hợp được phép (ALLOW):*
        ```json
        {
          "decision": "ALLOW",
          "decisionId": "c05624af-14c2-477b-bde0-580638b4ab2a",
          "cardId": "RFID-2026-001",
          "gateId": "GATE-01",
          "policyId": "POL-001",
          "reasonCode": "VALID_CARD",
          "checkedAt": "2026-06-17T03:54:17Z"
        }
        ```

---

## 5. Điểm Đến Của Dữ Liệu (Downstream Integration)
Core Business chuyển giao thông tin xử lý tới hai dịch vụ khác:

1.  **Gửi Cảnh báo tới Đề 7 (Notification Service) via HTTP POST `/alerts`:**
    *   Khi có bất thường (Nhiệt độ cảnh báo nguy hiểm từ Đề 1, phát hiện người lạ từ Đề 2/4, hoặc quẹt thẻ bị khóa/hết hạn từ Đề 3), Core Business gọi API của Đề 7 để gửi tin nhắn cảnh báo đa kênh (Console/Telegram).
2.  **Đồng bộ quyết định tới Đề 5 (Analytics Service) via MQTT Broker:**
    *   Mỗi quyết định được lưu trữ và gián tiếp cung cấp dữ liệu qua luồng sự kiện để Đề 5 hiển thị trực quan lên dashboard.

---

## 6. Minh Chứng Vận Hành (Demo Evidences)
Để đạt điểm tối đa ở phần này, nhóm chuẩn bị sẵn các minh chứng thực tế:

*   **Trạng thái Container:** `docker compose ps` (hoặc log chạy local) cho thấy ứng dụng đang chạy ổn định.
*   **Healthcheck:**
    *   `GET http://localhost:8081/health` $\rightarrow$ Trả về `200 OK`
        ```json
        {
          "status": "ok",
          "service": "core-business",
          "time": "2026-06-17T03:59:00Z"
        }
        ```
*   **Khả năng xử lý Lỗi & Timeout:**
    *   Khi DB (PostgreSQL) offline, hệ thống tự động in log cảnh báo và chuyển vùng lưu trữ sang bộ nhớ tạm (`LOCAL_DECISIONS`) giúp API không bị treo hoặc chết đứng.
    *   Cấu hình `connect_timeout` hợp lý để không block luồng xử lý chính.
*   **Log vận hành tích hợp:**
    *   Log Đề 6 nhận sự kiện và gửi thành công sang Đề 7:
        `[Info] Alert ALT-C8A1E057 successfully sent to Notification Service.`
    *   Màn hình Đề 7 nhận cảnh báo và in ra hộp thoại:
        `🔔 [CẢNH BÁO MỚI] ID: ALT-C8A1E057 | Mức độ: MEDIUM | Nội dung: [Cảnh báo Cảm biến]...`
