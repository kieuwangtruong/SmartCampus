# BÁO CÁO TÍCH HỢP HỆ THỐNG SMART CAMPUS (BUỔI 6)
### ĐỀ SỐ 6: CORE BUSINESS SERVICE (NHÓM 12)

---

## 1. VAI TRÒ CỦA NHÓM TRONG HỆ THỐNG SMART CAMPUS
* **Tên Dịch Vụ:** Core Business Service (Dịch vụ Xử lý Nghiệp vụ Trung tâm)
* **Vai trò:** Trung tâm điều phối và ra quyết định chính cho toàn bộ hệ thống Smart Campus. Service đóng vai trò vừa là **Provider** (cung cấp API xác thực thẻ cho Access Gate), vừa là **Consumer** (gọi các dịch vụ AI Vision để đối khớp khuôn mặt, gọi Notification Service để phát cảnh báo, và subscribe/publish các topic trên MQTT Broker).
* **Vị trí trong luồng tích hợp:**
  ```mermaid
  graph TD
      Gate[Nhóm 3: Access Gate] -- "1. POST /access/check" --> Core[Nhóm 12: Core Business]
      Core -- "2. POST /vision/face-match" --> AI[Nhóm 4: AI Vision]
      Core -- "3. Save Transaction" --> DB[(PostgreSQL DB)]
      Core -- "4. Publish Decision" --> MQTT[MQTT Broker - HiveMQ]
      Core -- "5. POST /alerts (nếu bị từ chối)" --> Notify[Nhóm 7: Notification]
      
      Sensor[Nhóm 1: IoT Ingestion] -- "MQTT Sensor Topic" --> MQTT
      Camera[Nhóm 2: Camera Stream] -- "MQTT Camera Topic" --> MQTT
      MQTT -- "Subscribe Anomalies" --> Core
  ```

---

## 2. DỮ LIỆU ĐẦU VÀO (INPUT)
Dịch vụ Core Business nhận dữ liệu từ 2 nguồn giao tiếp chính:

### 2.1. Nhận qua HTTP REST (Từ Nhóm 3 - Access Gate)
* **Endpoint:** `POST /access/check`
* **Mô tả:** Nhận thông tin quẹt thẻ vật lý từ cổng kiểm soát.
* **Payload đầu vào (JSON Schema):**
  ```json
  {
    "cardId": "RFID-2026-001",
    "gateId": "GATE-01",
    "direction": "IN",
    "timestamp": "2026-06-18T08:00:00Z"
  }
  ```
  * *Ràng buộc:*
    * `cardId`: Bắt buộc đúng định dạng `RFID-YYYY-NNN` (ví dụ: `RFID-2026-001`).
    * `gateId`: Bắt buộc đúng định dạng `GATE-NN` (ví dụ: `GATE-01`).
    * `direction`: Chỉ chấp nhận `"IN"` hoặc `"OUT"`.
    * `timestamp`: Kiểu chuỗi định dạng ISO 8601 (Không được nằm trong tương lai).

### 2.2. Nhận qua MQTT Broker (Từ Nhóm 1 - IoT và Nhóm 2 - Camera Stream)
Service đăng ký (Subscribe) các topic để nhận dữ liệu sự kiện thời gian thực:
* **Topic cảm biến môi trường (Nhóm 1):** `smart-campus/events/sensor`
  ```json
  {
    "device_id": "TEMP-01",
    "location": "Server Room A",
    "status": "danger",
    "reason": "Nhiệt độ phòng máy vượt quá 45 độ C"
  }
  ```
* **Topic cảnh báo an ninh camera (Nhóm 2):** `smart-campus/events/camera`
  ```json
  {
    "camera_id": "CAM-02",
    "location": "West Gate",
    "risk_level": "warning",
    "unknown_person": true
  }
  ```

---

## 3. XỬ LÝ NGHIỆP VỤ TRUNG TÂM (BUSINESS LOGIC)
Khi có yêu cầu quẹt thẻ tại cổng gửi về `/access/check`, Core Business Service xử lý theo các bước nghiêm ngặt sau:

```mermaid
flowchart TD
    Start([Nhận yêu cầu /access/check]) --> Validate{1. Kiểm tra Schema & Regex?}
    Validate -- Sai định dạng --> Err422[Trả lỗi 422 - Problem Details]
    Validate -- Hợp lệ --> CardCheck{2. Thẻ có trên hệ thống?}
    
    CardCheck -- Không tồn tại --> DenyUnknown[Quyết định: DENY - UNKNOWN_CARD]
    CardCheck -- Tồn tại --> StatusCheck{3. Trạng thái thẻ?}
    
    StatusCheck -- EXPIRED --> DenyExp[Quyết định: DENY - CARD_EXPIRED]
    StatusCheck -- BLOCKED --> DenyBlock[Quyết định: DENY - CARD_BLOCKED]
    StatusCheck -- ACTIVE --> PolicyCheck{4. Phù hợp chính sách thời gian?}
    
    PolicyCheck -- Sai giờ/ngày --> DenyTime[Quyết định: DENY - OUTSIDE_HOURS]
    PolicyCheck -- Đúng chính sách --> AIFace{5. Gọi AI Vision đối khớp khuôn mặt?}
    
    AIFace -- Trùng khớp >= 98% --> Allow[Quyết định: ALLOW - VALID_CARD]
    AIFace -- Không khớp / Lỗi --> DenyFace[Quyết định: DENY - CARD_BLOCKED]
    
    DenyUnknown & DenyExp & DenyBlock & DenyTime & DenyFace & Allow --> SaveDB[6. Lưu lịch sử vào PostgreSQL]
    SaveDB --> PubMQTT[7. Publish kết quả lên MQTT topic decision]
    PubMQTT --> AlertCheck{8. Có phải vi phạm an ninh nghiêm trọng?}
    
    AlertCheck -- Đúng --> CallNotify[9. POST /alerts gửi Nhóm 7]
    AlertCheck -- Không --> ReturnResponse([10. Trả kết quả JSON cho Access Gate])
    CallNotify --> ReturnResponse
```

### Các quy tắc kiểm tra cụ thể:
1. **Khớp vai trò và khung giờ hoạt động:**
   * **EMPLOYEE (Nhân viên):** Chỉ được phép ra vào từ `07:00` đến `18:00` các ngày từ Thứ 2 đến Thứ 6 (`MON`, `TUE`, `WED`, `THU`, `FRI`).
   * **STUDENT (Học viên):** Được phép từ `06:00` đến `22:00` từ Thứ 2 đến Thứ 7 (`MON` đến `SAT`).
   * **VISITOR (Khách):** Chỉ được phép từ `08:00` đến `17:00` từ Thứ 2 đến Thứ 6.
   * **VIP:** Được hưởng mọi quyền ra vào của cả Employee và Student, ưu tiên kiểm tra trước.
2. **Kiểm tra Sinh trắc học (AI Face Match):**
   * Nếu các quy tắc trên được thông qua (`ALLOW`), Core App sẽ gửi yêu cầu đối khớp khuôn mặt qua ảnh chụp tại camera cổng sang AI Vision Service (Nhóm 4).
   * Chỉ khi AI Vision phản hồi `MATCH` với độ tin cậy cao mới ra quyết định cho phép mở cổng (`ALLOW`). Nếu không khớp, chuyển đổi quyết định thành `DENY` với mã lý do `CARD_BLOCKED` để bảo vệ an ninh.

### 3.2. Cơ chế xử lý, lưu trữ và hiển thị ảnh từ Camera
Để tối ưu hóa băng thông truyền tải và đảm bảo tốc độ phản hồi mở cổng (dưới 1-2 giây), hệ thống tích hợp liên nhóm (Nhóm 2, Nhóm 4 và Nhóm B6) áp dụng cơ chế xử lý hình ảnh như sau:

1. **Luồng nhận và đối soát khuôn mặt:**
   * **Không truyền file ảnh nhị phân trực tiếp qua REST API của Core (B6):** Gói tin `POST /access/check` từ cổng (Nhóm 3) gửi đến Core (B6) chỉ chứa dữ liệu dạng văn bản (cardId, gateId, direction, timestamp).
   * **Định danh ảnh thẻ gốc:** Core (B6) tự động sinh ra đường dẫn ảnh tĩnh đại diện cho khuôn mặt gốc của chủ thẻ: `imageRef = "https://storage.campus.local/faces/{cardId}.jpg"` và gửi đường dẫn này sang Nhóm 4 (AI Vision).
   * **Nhận ảnh từ Camera:** Camera của Nhóm 2 (Camera Stream) truyền tải video dạng luồng (RTSP hoặc MJPEG stream) liên tục sang máy chủ. Nhóm 4 (AI Vision) sẽ lắng nghe luồng này. Khi có sự kiện quẹt thẻ, họ tự động trích xuất khung hình hiện tại (live frame) từ cổng tương ứng và so khớp với ảnh gốc lấy từ `imageRef`.

2. **Phương án lưu trữ ảnh (Storage):**
   * **Ảnh thẻ gốc (Reference Photos):** Lưu trữ trên máy chủ tệp tĩnh (Static File Server, Nginx hoặc Cloud Storage) dưới tên file chính là mã thẻ (ví dụ: `RFID-2026-001.jpg`) để các dịch vụ khác truy cập qua HTTP.
   * **Ảnh chụp từ Camera (Captured Frames):** Trích xuất tạm thời vào bộ nhớ RAM của Nhóm 4 để so khớp nhanh. Chỉ khi phát hiện vi phạm (mismatch khuôn mặt, người lạ đột nhập), ảnh chụp live frame mới được lưu trữ vĩnh viễn vào DB/Thư mục cảnh báo để làm minh chứng an ninh.

3. **Cơ chế hiển thị ảnh lên Dashboard:**
   * **Hiển thị luồng Live Stream từ Camera (Nhóm 2):** Nhóm 2 cung cấp luồng MJPEG. Trên giao diện Dashboard, chỉ cần nhúng link luồng vào thẻ `<img>`:
     ```html
     <img src="http://192.168.60.48:8000/camera/stream/gate-01" alt="Live Camera" />
     ```
   * **Hiển thị ảnh thẻ gốc của chủ thẻ:** Khi có sự kiện check thẻ, Dashboard tải ảnh từ thư mục lưu trữ tĩnh của Core (B6):
     ```html
     <img src="http://localhost:8081/static/faces/RFID-2026-001.jpg" onerror="this.src='https://api.dicebear.com/7.x/initials/svg?seed=MinhHieu'" />
     ```

---

## 4. DỮ LIỆU ĐẦU RA (OUTPUT)
Sau khi xử lý, Core Business Service sinh ra các đầu ra tương ứng:

### 4.1. Phản hồi HTTP cho Access Gate (Nhóm 3)
* **Trường hợp ĐƯỢC PHÉP RA VÀO (ALLOW):**
  ```json
  {
    "decision": "ALLOW",
    "decisionId": "48b6f3c2-d3a9-450f-a78b-d779f048d281",
    "cardId": "RFID-2026-001",
    "gateId": "GATE-01",
    "policyId": "POL-001",
    "reasonCode": "VALID_CARD",
    "expiresAt": null,
    "checkedAt": "2026-06-18T08:00:02Z"
  }
  ```
* **Trường hợp BỊ TỪ CHỐI (DENY):**
  ```json
  {
    "decision": "DENY",
    "decisionId": "f78a2e1d-8c4b-4720-9bfb-2c6e1d7a90f1",
    "cardId": "RFID-2026-003",
    "gateId": "GATE-01",
    "reasonCode": "CARD_EXPIRED",
    "reasonDetail": "Thẻ RFID-2026-003 của Bùi Thế Đạt đã hết hạn",
    "checkedAt": "2026-06-18T08:05:12Z"
  }
  ```

### 4.2. Event gửi lên MQTT Broker (Tất cả các bên cùng giám sát)
* **Topic:** `smart-campus/events/decision`
* **Payload:** Chứa thông tin chi tiết quyết định (cấu trúc tương tự như response HTTP để các nhóm Analytics, Dashboard tiêu thụ).

### 4.3. Phát cảnh báo lỗi / An ninh gửi tới Notification Service (Nhóm 7)
* **Endpoint gọi:** `POST /alerts`
* **Nghiệp vụ:** Khi phát hiện quẹt thẻ giả mạo (`UNKNOWN_CARD`), thẻ bị đánh cắp/khóa (`CARD_BLOCKED`) hoặc ra vào trái phép giờ quy định (`OUTSIDE_HOURS`).
* **Payload cảnh báo:**
  ```json
  {
    "alert_id": "ALT-A8B9C102",
    "type": "unauthorized_access",
    "severity": "high",
    "message": "Cảnh báo: Phát hiện quẹt thẻ bị từ chối. Lý do: Nhận diện khuôn mặt không khớp. Thẻ: RFID-2026-003 tại cổng GATE-01.",
    "target": "security_team"
  }
  ```

---

## 5. TÍCH HỢP LIÊN NHÓM VÀ ĐỊA CHỈ ĐẦU CUỐI (ENDPOINTS)
Để chuẩn bị cho Buổi 6, danh sách IP và Port tích hợp được quy hoạch như sau:

| Nhóm tích hợp | Tên dịch vụ | Hướng tích hợp | Phương thức & Địa chỉ kết nối | Trạng thái tích hợp |
| :--- | :--- | :--- | :--- | :--- |
| **Nhóm 3 (Access Gate)** | Access Gate API | Nhóm 3 gọi Nhóm 12 (REST) | **Nhóm 3** thực hiện `POST` tới `http://<IP_MAY_NHOM_12>:8081/access/check` | Đã khớp Contract |
| **Nhóm 4 (AI Vision)** | AI Face Match Service | Nhóm 12 gọi Nhóm 4 (REST) | **Nhóm 12** thực hiện `POST` tới `http://<IP_MAY_NHOM_4>:9000/vision/face-match` | Đã khớp Contract & Mock Fallback |
| **Nhóm 7 (Notification)** | Notification API | Nhóm 12 gọi Nhóm 7 (REST) | **Nhóm 12** thực hiện `POST` tới `http://<IP_MAY_NHOM_7>:8080/alerts` | Đã khớp Contract & Mock Fallback |
| **Nhóm 1 (IoT Ingestion)** | Sensor Publisher | Nhận qua Broker (MQTT) | Topic: `smart-campus/events/sensor` trên HiveMQ Broker | Hoạt động tốt |
| **Nhóm 2 (Camera Stream)** | Camera Threat Pub | Nhận qua Broker (MQTT) | Topic: `smart-campus/events/camera` trên HiveMQ Broker | Hoạt động tốt |
| **Hệ thống chung** | Core Decision Pub | Phát lên Broker (MQTT) | Topic: `smart-campus/events/decision` trên HiveMQ Broker | Hoạt động tốt |

---

## 6. HƯỚNG DẪN CÁC BƯỚC THIẾT LẬP VÀ CHẠY DEMO (MINH CHỨNG)
Khi lên lớp ở Buổi 6, hãy thực hiện theo đúng các bước sau để lấy minh chứng cho báo cáo:

### Bước 1: Kết nối mạng iPhone Hotspot chung
1. Chọn máy demo của nhóm có cấu hình tốt nhất (tối thiểu 8GB RAM).
2. Kết nối Wi-Fi vào iPhone Hotspot của Product B (đảm bảo Hotspot đã bật chế độ *Maximize Compatibility*).
3. Mở Terminal trên máy và gõ lệnh lấy IP LAN:
   * **Windows (PowerShell):** `ipconfig` (tìm địa chỉ IPv4 của card Wi-Fi, ví dụ: `172.20.10.5`).
   * **macOS/Linux:** `ipconfig getifaddr en0` hoặc `hostname -I`.
4. Cung cấp IP này cho Nhóm 3 (Access Gate) để họ cấu hình vào file `.env` của họ.

### Bước 2: Cập nhật file cấu hình `.env` của nhóm mình
Mở file `.env` tại thư mục gốc của project và cập nhật IP của các máy đối tác:
```bash
# Cấu hình IP máy thật của các nhóm đối tác nhận được từ bảng chung
IP_NHOM_3=172.20.10.x   # IP máy Nhóm 3 (Access Gate)
IP_NHOM_4=172.20.10.y   # IP máy Nhóm 4 (AI Vision)
IP_NHOM_7=172.20.10.z   # IP máy Nhóm 7 (Notification)

# Đầu cuối URL tích hợp tương ứng
VISION_SERVICE_URL=http://172.20.10.y:9000
NOTIFICATION_SERVICE_URL=http://172.20.10.z:8080
```

### Bước 3: Khởi động hệ thống bằng Docker Compose
Mở Terminal tại thư mục có file `docker-compose.yml` và chạy các lệnh:
```bash
# 1. Dọn dẹp container cũ và build mới
docker compose down -v
docker compose up -d --build

# 2. Kiểm tra danh sách container đang hoạt động (TIÊU CHÍ B - 1.5đ)
docker compose ps
```
> [!IMPORTANT]
> **Minh chứng cần chụp ảnh 1:** Ảnh chụp màn hình kết quả lệnh `docker compose ps` cho thấy cả 3 container `fit4110-api-lab05` (State: running), `fit4110-db-lab05` (State: running), và `fit4110-ai-lab05` (State: running) đều đang ở trạng thái Healthy/Up.

### Bước 4: Kiểm tra trạng thái sẵn sàng (TIÊU CHÍ C - 1.0đ)
Chạy kiểm tra endpoint `/health` của chính mình và DB/AI nội bộ:
```bash
# Kiểm tra API Core Business
curl -i http://localhost:8081/health

# Kiểm tra DB Postgres
docker exec -it fit4110-db-lab05 pg_isready -U postgres
```
> [!IMPORTANT]
> **Minh chứng cần chụp ảnh 2:** Ảnh chụp màn hình lệnh `curl /health` trả về kết quả HTTP Status `200 OK` kèm thông tin JSON: `{"status":"ok","service":"core-business",...}`.

---

## 7. KIỂM THỬ XỬ LÝ LỖI & SỰ CỐ (TIÊU CHÍ F - 1.0đ)
Để chứng minh hệ thống hoạt động ổn định và có khả năng chống chịu lỗi (Fault Tolerance) cao khi các nhóm đối tác gặp sự cố hoặc offline, chúng ta sẽ thực hiện 2 kịch bản test sau:

### Kịch bản 1: AI Vision Service của đối tác (Nhóm 4) bị offline / lỗi timeout
1. **Mô tả:** Khi Access Gate quẹt thẻ hợp lệ, Core App gọi đối khớp ảnh sang AI Vision Service của đối tác nhưng kết nối bị lỗi hoặc timeout quá 3 giây.
2. **Cách kiểm tra:** Nhóm 12 cấu hình một IP không có thật cho `VISION_SERVICE_URL` hoặc tắt container AI Vision của đối tác đi. Sau đó thực hiện gửi request `/access/check`.
3. **Kết quả mong đợi:**
   * Trong log của container `api` xuất hiện dòng cảnh báo: `[Warning] Failed to connect to AI Vision service at... Using local fallback match.`
   * Hệ thống tự động chuyển sang cơ chế **Fallback cục bộ (Mock Fallback)**: vẫn xử lý và trả về kết quả quyết định ra vào thành công cho Gate (với các thẻ VIP/Employee mặc định như `RFID-2026-001`), tránh gây nghẽn cổng kiểm soát.
   * Hệ thống **không bị crash**, không bị treo luồng vô hạn (luôn tự động ngắt kết nối sau `timeout=3.0` giây).

### Kịch bản 2: Notification Service của đối tác (Nhóm 7) bị lỗi / không phản hồi
1. **Mô tả:** Khi có quẹt thẻ vi phạm, Core App phát alert sang Notification Service nhưng không kết nối được.
2. **Cách kiểm tra:** Cấu hình sai IP Nhóm 7 và thực hiện quẹt thẻ bị cấm (ví dụ: thẻ bị khóa `RFID-2026-004`).
3. **Kết quả mong đợi:**
   * Trong log của container `api` xuất hiện cảnh báo: `[Warning] Failed to connect to Notification service... Alert logged locally.`
   * Hệ thống vẫn trả ra response `DENY` bình thường cho Access Gate, giao dịch bị từ chối được lưu trữ an toàn trong DB hoặc bộ nhớ đệm nội bộ. Quyết định hoàn thành trơn tru không bị gián đoạn.

---

## 8. KỊCH BẢN DEMO BUỔI 6 (TIÊU CHÍ H - 1.0đ)
Khi thuyết trình và demo trước giảng viên, hãy thực hiện ngắn gọn và rõ ràng theo đúng kịch bản 4 bước sau:

* **Bước 1: Trình bày vai trò nghiệp vụ (30 giây):**
  * *"Nhóm 12 đảm nhận vai trò Core Business Service - Bộ não trung tâm của Smart Campus. Chúng em thực hiện nhiệm vụ xác thực quyền ra vào tại cổng dựa trên chính sách thời gian, tích hợp AI Vision của Nhóm 4 để chống giả mạo bằng nhận diện khuôn mặt, đồng thời phát cảnh báo an ninh tới Nhóm 7 và publish quyết định lên MQTT Broker."*
* **Bước 2: Demo luồng chính - Cho phép ra vào (ALLOW) (1 phút):**
  * Nhóm 3 (Access Gate) gửi request quẹt thẻ nhân viên `RFID-2026-001` trong giờ hành chính.
  * Chỉ ra log của Core Business: Gọi đối khớp khuôn mặt sang AI Vision thành công -> Quyết định `ALLOW` được lưu vào PostgreSQL DB và publish lên MQTT Topic `smart-campus/events/decision`.
  * Nhóm 3 nhận response `ALLOW` và hiển thị mở cổng.
* **Bước 3: Demo luồng phụ - Từ chối ra vào (DENY & ALERT) (1 phút):**
  * Nhóm 3 gửi request quẹt thẻ bị khóa `RFID-2026-004` hoặc thẻ quẹt ngoài giờ quy định.
  * Chỉ ra Core Business tự động ra quyết định `DENY` -> ghi log vi phạm an ninh -> Tự động gọi HTTP POST sang Notification Service (Nhóm 7) để phát thông báo chuông/còi khẩn cấp.
* **Bước 4: Demo cơ chế xử lý lỗi/sự cố (30 giây):**
  * Tắt giả lập dịch vụ AI Vision để chứng minh cơ chế tự động chuyển sang Fallback cục bộ của Core App, giúp hệ thống hoạt động bình thường mà không bị crash hay treo máy.

---
> [!TIP]
> **Mẹo chuẩn bị file minh chứng nộp bài:**
> Sau khi kết thúc buổi demo, hãy gom toàn bộ ảnh chụp màn hình (định dạng `.png` hoặc `.jpg`) đặt tên theo đúng mô tả tại mục 16 của file [RUN_COMPOSE.md](file:///c:/Users/Admin/Downloads/Telegram%20Desktop/btl/btl/De6_Core_Business_Service/fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose/RUN_COMPOSE.md) và lưu vào thư mục `reports/` trước khi đóng gói nộp bài lab để đạt điểm tối đa tiêu chí G (1.5đ).
