Làm gì (Nhiệm vụ): Tiếp nhận thông tin (từ cảm biến, camera, cổng cửa) $\rightarrow$ Kiểm tra thẻ & đối chiếu chính sách ra vào $\rightarrow$ Ra quyết định (Cho phép/Từ chối) và báo động nếu có bất thường.
Vai trò (Trong hệ thống): Là "Não bộ trung tâm" liên kết và điều phối dữ liệu giữa cả 7 dịch vụ trong hệ thống Smart Campus.
Vừa là Consumer vừa là Provider (Kết nối chéo nhiều nhất hệ thống):
Consumer: Đăng ký nhận dữ liệu từ Đề 1 (IoT Sensor), Đề 2 (Camera Stream) và nhận HTTP Request xác thực thẻ từ Đề 3 (Access Gate).
Provider: Cung cấp quyết định ra vào cho Đề 3, gửi cảnh báo sang Đề 7 (Notification), đẩy số liệu quyết định qua MQTT sang Đề 5 (Analytics).

### 2. Dữ liệu đầu vào (Input)
*   **Sự kiện quẹt thẻ (Từ Đề 3 qua HTTP REST POST `/access/check`):**
    *   Nhận `cardId`, `gateId`, `direction`, `timestamp`.
*   **Cảnh báo cảm biến (Từ Đề 1 qua MQTT Topic `smart-campus/events/sensor`):**
    *   Nhận trạng thái nhiệt độ/độ ẩm đã phân loại (`normal`, `warning`, `danger`).
*   **Sự kiện camera (Từ Đề 2 qua MQTT Topic `smart-campus/events/camera`):**
    *   Nhận cảnh báo phát hiện chuyển động và phát hiện người lạ.

### 3. Xử lý nghiệp vụ (Policy Engine)
*   **Validate & Chuẩn hóa:** Kiểm tra Regex của `cardId` (`RFID-YYYY-NNN`) và `gateId` (`GATE-NN`). Chặn nếu thời gian quẹt ở tương lai.
*   **Kiểm tra trạng thái thẻ:** Thẻ bị khóa (`BLOCKED`) hoặc hết hạn (`EXPIRED`) $\rightarrow$ Từ chối (`DENY`) ngay.
*   **Áp dụng chính sách (Rule):**
    *   *Nhân viên (EMPLOYEE):* Cho phép ra vào từ `07:00 - 18:00` (Thứ 2 - Thứ 6).
    *   *Học viên (STUDENT):* Cho phép ra vào từ `06:00 - 22:00` (Thứ 2 - Thứ 7).
*   **Đối sánh khuôn mặt (AI Vision):** Nếu các chính sách trên hợp lệ (`ALLOW`), gửi yêu cầu REST sang Đề 4 xác thực khuôn mặt. Nếu không khớp (`is_match = false`) $\rightarrow$ Phủ quyết thành Từ chối (`DENY`).

### 4. Dữ liệu đầu ra (Output)
*   **HTTP Response (Cho Đề 3):** Trả về kết quả quyết định dạng JSON:
    *   Trạng thái: `"decision": "ALLOW"` (Cho phép) hoặc `"decision": "DENY"` (Từ chối).
    *   Mã lý do (`reasonCode`): `CARD_BLOCKED`, `OUTSIDE_HOURS`, `VALID_CARD` kèm thông tin chi tiết (`reasonDetail`).
*   **HTTP Alert Request (Cho Đề 7):** Payload cảnh báo bất thường:
    *   Mức độ (`severity`): `high` hoặc `medium`.
    *   Nội dung (`message`): Chi tiết sự cố cảm biến vượt ngưỡng hoặc thẻ bị cấm/khóa.
*   **Nhật ký quyết định:** Lưu lịch sử quyết định (`decisionId`, `cardId`, `gateId`, `decision`, `checkedAt`) vào DB PostgreSQL/local cache.

### 5. Dữ liệu gửi đi đâu? (Downstream Integration)
*   **Đề 3 (Access Gate):** Nhận quyết định ra vào qua HTTP Response của API `/access/check` để mở/đóng cổng cửa.
*   **Đề 7 (Notification Service):** Nhận tin nhắn cảnh báo qua HTTP POST tới endpoint `http://172.20.10.x:8080/alerts` để phát thông báo đa kênh.
*   **Đề 5 (Analytics Service):** Nhận dữ liệu phân tích gián tiếp khi Đề 6 publish các quyết định lên MQTT Broker ở topic `smart-campus/events/alerts` để cập nhật Dashboard.

### 6. Minh chứng demo (Demo Evidences)
*   **docker-compose ps:** Cho thấy các container của nhóm (`api` Core, `db` Postgres, và `ai-service`) hoạt động ổn định.
*   **GET /health:** `curl http://localhost:8081/health` trả về `200 OK` (JSON trạng thái).
*   **Log xử lý & Tích hợp:**
    *   Log Đề 6 phát hiện bất thường và gửi sang Đề 7: `[Info] Alert ALT-... successfully sent to Notification Service.`
    *   Log Đề 7 nhận cảnh báo và in ra hộp thoại: `🔔 [CẢNH BÁO MỚI] ID: ALT-... | Mức độ: HIGH...`
*   **Request/Response & Payload MQTT:** JSON log đối khớp thẻ của Đề 3 và các sự kiện cảnh báo Đề 6 đẩy lên MQTT Broker cho Đề 5.



