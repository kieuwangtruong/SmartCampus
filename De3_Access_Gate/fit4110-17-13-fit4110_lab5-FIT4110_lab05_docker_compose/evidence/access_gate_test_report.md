# Access Gate Test Report

Tài liệu này ghi nhận kết quả chạy thử nghiệm và kiểm thử tích hợp cho **Access Gate Service** (Đề tài 3).

---

## 1. Môi trường kiểm thử
- **Dịch vụ:** FastAPI chạy trên cổng `8003` ở localhost.
- **Danh sách trắng (Whitelist):** `uid_whitelist.csv` (chứa 10 sinh viên hợp lệ).
- **MQTT Broker:** HiveMQ Cloud (`f6f78e87db4a4c189dd3d706745a5e93.s1.eu.hivemq.cloud:8883` với SSL/TLS).

---

## 2. Kết quả kiểm thử kết nối & Đối chiếu Whitelist (MQTT Integration)

Khi khởi chạy dịch vụ trên terminal cục bộ, tiến trình nền tự động thiết lập kết nối tới HiveMQ Cloud và subscribe dữ liệu quẹt thẻ thực tế của lớp:

### Nhật ký Log ghi nhận (Console Logs):
```text
INFO:     Started server process [38120]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8003 (Press CTRL+C to quit)
[Whitelist] Loaded 10 UIDs from C:\DVKN-CNNT\btl\De3_Access_Gate\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose\src\iot_app\uid_whitelist.csv
[FastAPI] Background MQTT thread launched.
[MQTT] Connected to broker with code Success
[MQTT] Subscribed to topic: smart-campus/raw/access/rfid-uid
[MQTT] Processed RFID swipe 04:A1:B2:C3:D4:03 -> granted (uid_matched). Published to smart-campus/events/access
[MQTT] Processed RFID swipe 7A:9B:11:22:33:04 -> denied (uid_not_found). Published to smart-campus/events/access
INFO:     127.0.0.1:54312 - "GET /health HTTP/1.1" 200 OK
```

### Đánh giá kết quả:
1. **Tải whitelist thành công:** Dịch vụ tải chính xác danh sách 10 sinh viên từ file CSV lúc khởi động.
2. **Nhận diện đúng UID:**
   - Khi nhận UID `04:A1:B2:C3:D4:03` (SV003 - Le Minh Cuong), hệ thống nhận diện đúng và gán trạng thái `granted`.
   - Khi nhận UID lạ `7A:9B:11:22:33:04`, hệ thống tự động gán trạng thái `denied` và xóa thông tin danh tính.
3. **Publish thành công:** Kết quả quẹt thẻ kèm các metadata chi tiết được publish đúng định dạng JSON lên topic `smart-campus/events/access`.
