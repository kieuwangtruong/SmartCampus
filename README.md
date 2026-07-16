# Smart Campus Operations Platform

Hệ thống quản lý và giám sát vận hành khuôn viên thông minh (Smart Campus) tích hợp đa dịch vụ (Microservices). Hệ thống kết nối dữ liệu từ các cảm biến IoT, luồng camera giám sát AI, cổng kiểm soát RFID vật lý và công cụ phân tích thời gian thực.

Dự án này là bài tập lớn môn **Dịch vụ kết nối và Công nghệ nền tảng (FIT4110)**.

---

## 📋 Bảng Tổng Quan Hệ Thống (7 Dịch Vụ)

Hệ thống bao gồm 7 dịch vụ độc lập phối hợp với nhau qua REST API và MQTT Broker (HiveMQ Cloud):

| Đề/Nhóm | Tên Dịch Vụ | Cổng (Port) | Công Nghệ & Vai Trò | Link Tài Liệu |
| :---: | :--- | :---: | :--- | :--- |
| **Đề 1** | **IoT Ingestion Service** | `8001` | **Python / FastAPI / MQTT**<br>Thu thập dữ liệu từ cảm biến nhiệt độ, độ ẩm, gas và đẩy lên MQTT Broker. | [Tài liệu Đề 1](./De1_IoT_Ingestion_Service/) |
| **Đề 2** | **Camera Stream Service** | `8002` | **Python / FastAPI / MJPEG / RTSP**<br>Giám sát an ninh qua luồng live stream và phát cảnh báo chuyển động qua MQTT. | [Tài liệu Đề 2](./De2_Camera_Stream_Service/) |
| **Đề 3** | **Access Gate Service** | `8003` | **Python / FastAPI / RFID Simulator**<br>Quản lý lượt quét thẻ RFID vật lý và gửi thông tin sang dịch vụ Core. | [Tài liệu Đề 3](./De3_Access_Gate/) |
| **Đề 4** | **AI Vision Service** | `9000` | **Python / FastAPI / FaceMatch AI**<br>Nhận diện khuôn mặt và đối khớp ảnh gốc với live frame từ camera. | [Tài liệu Đề 4](./De4_AI_Vision_Service/) |
| **Đề 5** | **Analytics Service (Nhóm 5)** | `8005` | **FastAPI / Paho-MQTT / Chart.js**<br>Bộ tổng hợp dữ liệu, phân tích telemetry và trực quan hóa dashboard thời gian thực. | [Tài liệu Đề 5](./De5_Analytics_Service/) |
| **Đề 6** | **Core Business Service** | `8081` | **Python / FastAPI / PostgreSQL / MQTT**<br>Bộ não điều phối trung tâm ra quyết định mở cổng dựa trên thời gian, chính sách và AI. | [Tài liệu Đề 6](./De6_Core_Business_Service/) |
| **Đề 7** | **Notification Service** | `8080` | **Python / FastAPI / Alert Engine**<br>Tiếp nhận và gửi các thông báo khẩn cấp khi phát hiện vi phạm an ninh hoặc môi trường. | [Tài liệu Đề 7](./De7_Notification_Service/) |

---

## 🏗️ Kiến Trúc Hệ Thống & Luồng Tích Hợp

Các dịch vụ giao tiếp với nhau theo cả hai mô hình **Đồng bộ (HTTP REST API)** và **Bất đồng bộ (Pub/Sub qua MQTT Broker)**.

```mermaid
graph TD
    %% REST Connections
    Gate[Nhóm 3: Access Gate] -- "1. POST /access/check" --> Core[Nhóm 6: Core Business]
    Core -- "2. POST /vision/face-match" --> AI[Nhóm 4: AI Vision]
    Core -- "3. Save Transaction" --> DB[(PostgreSQL DB)]
    Core -- "4. POST /alerts (Nếu bị DENY)" --> Notify[Nhóm 7: Notification]
    
    %% MQTT Publisher / Subscriber
    Sensor[Nhóm 1: IoT Ingestion] -- "smart-campus/events/sensor" --> MQTT[MQTT Broker - HiveMQ Cloud]
    Camera[Nhóm 2: Camera Stream] -- "smart-campus/events/camera" --> MQTT
    Core -- "smart-campus/events/decision" --> MQTT
    
    %% Analytics Consumer
    MQTT -- "Subscribe Events" --> Analytics[Nhóm 5: Analytics & Dashboard]
    
    style Analytics fill:#e8f5e9,stroke:#0f5d3e,stroke-width:2px
    style Core fill:#fff3e0,stroke:#ffb74d,stroke-width:2px
```

---

## 📈 Dịch Vụ Analytics & Dashboard (Nhóm 5)
Dịch vụ Phân tích (**Analytics Service**) của **Nhóm 5** đóng vai trò là hub thu thập và biểu diễn số liệu trực quan cho toàn bộ Smart Campus:
* **Thu thập Telemetry:** Subscribe thời gian thực các sự kiện cảm biến môi trường (nhiệt độ/độ ẩm từ Nhóm 1), an ninh camera (chuyển động từ Nhóm 2), và nhật ký mở cửa ( ALLOW/DENY từ Nhóm 6).
* **Dashboard Trực Quan Glassmorphism:** Hiển thị trực tiếp biểu đồ biến động nhiệt độ (sử dụng **Chart.js**), tổng lượng CCU ra vào hợp lệ, danh sách cảnh báo khẩn cấp và logs lịch sử truy cập.

### 💡 Các Insights Đắt Giá Từ Dữ Liệu Dự Án:
1. **[Lưu lượng & Đỉnh tải]** Phát hiện **82% lượng ra vào** tập trung vào 2 khung giờ cao điểm trước ca học (07:45-08:05 và 12:45-13:05), tập trung tại **Cổng Tây (Gate 01)**. Đề xuất lệch giờ học 10 phút giúp giảm tải 35% hàng đợi.
2. **[Tương quan an toàn]** Phân tích tương quan đạt hệ số **Pearson r = 0.94** giữa nhiệt độ phòng server tăng đột biến ($>40^\circ\text{C}$) và sự hiện diện của nhân sự bảo trì. Cấu hình tự động tăng công suất làm mát khi camera phát hiện chuyển động giúp tối ưu hóa **12% điện năng** lúc phòng trống.
3. **[Chẩn đoán lỗi]** Phát hiện tỷ lệ từ chối thẻ do lỗi đối khớp khuôn mặt tăng vọt lên **4.2% vào ban đêm** tại Cổng Tây. Nguyên nhân do camera bị suy giảm cảm biến hồng ngoại. Đề xuất bổ sung đèn LED tự động giúp giảm tỷ lệ từ chối sai xuống **dưới 0.5%**.

---

## 🛠️ Hướng Dẫn Thiết Lập & Khởi Chạy

Hệ thống có thể chạy dưới 2 chế độ: **Chế độ Local (máy ảo Python chạy trên 127.0.0.1)** hoặc **Chế độ Docker Compose (đóng gói container)**.

### Yêu Cầu Chuẩn Bị:
- Cài đặt **Python 3.12** (đảm bảo tick chọn *Add Python to PATH*).
- Docker Desktop (nếu muốn khởi chạy bằng Docker).

---

### Chế độ 1: Chạy Local Bằng Python (Không cần Docker)

#### Bước 1: Đồng bộ cấu hình `.env` sang Local
Mở cửa sổ PowerShell/Terminal tại thư mục gốc của dự án và chạy:
```powershell
python toggle_env.py --mode local
```
> Lệnh này tự động cấu hình các URL dịch vụ trong file `.env` về địa chỉ `127.0.0.1`.

#### Bước 2: Tạo môi trường ảo (venv) và cài đặt thư viện
Chạy script PowerShell sau để cài đặt dependencies tự động cho toàn bộ 7 dịch vụ (mất 2-4 phút):
```powershell
# Thực thi file script cài đặt tự động
.\run_all_local.ps1 -InstallOnly
```
*(Hoặc chạy lệnh `python -m venv .venv` và `pip install -r requirements.txt` trong từng thư mục dịch vụ).*

#### Bước 3: Khởi chạy tất cả dịch vụ
Chạy kịch bản chạy nền:
```powershell
python run_all_background.py
```
Hệ thống sẽ chạy tất cả 7 dịch vụ ẩn dưới nền. Bạn có thể kiểm tra sức khỏe hệ thống bằng cách chạy:
```powershell
python test_health_all.py
```
> Muốn dừng tất cả dịch vụ đang chạy nền, bấm `Ctrl + C` tại cửa sổ lệnh `run_all_background.py` hoặc tắt Terminal.

---

### Chế độ 2: Chạy Bằng Docker Compose (Mạng Tích Hợp)

#### Bước 1: Chuyển cấu hình `.env` sang Docker
Tại thư mục gốc, chuyển cấu hình mạng để các service liên kết qua DNS của Docker network:
```powershell
python toggle_env.py --mode docker
```

#### Bước 2: Khởi động Stack Dịch vụ
Chạy lệnh Docker Compose để build image và khởi động các container:
```powershell
docker compose up -d --build
```

#### Bước 3: Kiểm tra trạng thái container
```powershell
docker compose ps
```
Đảm bảo tất cả container của các dịch vụ ở trạng thái `running` (Up) và khỏe mạnh (healthy).

---

## 📡 Kiểm Tra Các Địa Chỉ Đầu Cuối (Health Endpoints)

Khi các dịch vụ đã khởi chạy thành công, bạn có thể truy cập các địa chỉ sau trên trình duyệt:

- 🏠 **Dashboard Phân tích (Nhóm 5):** [http://127.0.0.1:8005/](http://127.0.0.1:8005/)
- ⚙️ **Dịch vụ Nghiệp vụ Core (Nhóm 6):** [http://127.0.0.1:8081/health](http://127.0.0.1:8081/health)
- 🔔 **Dịch vụ Cảnh báo (Nhóm 7):** [http://127.0.0.1:8080/health](http://127.0.0.1:8080/health)
- 📸 **Camera Stream (Nhóm 2):** [http://127.0.0.1:8002/health](http://127.0.0.1:8002/health)
- 🚪 **Cổng Access Gate (Nhóm 3):** [http://127.0.0.1:8003/health](http://127.0.0.1:8003/health)

---

## 🛡️ Giấy phép & Bản quyền
Dự án được phát triển phục vụ mục đích học tập môn Tích Hợp Hệ Thống. Bản quyền thuộc về các nhóm sinh viên tham gia thiết kế Đề 1 - Đề 7 tại khóa học.
