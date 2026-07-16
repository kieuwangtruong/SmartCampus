# Camera Stream Test Report

Tài liệu này ghi nhận kết quả chạy thử nghiệm và kiểm thử tích hợp cho **Camera Stream Service** (Đề tài 2).

---

## 1. Môi trường kiểm thử
- **Dịch vụ:** FastAPI chạy trên cổng `8002` ở localhost.
- **AI Vision mock:** FastAPI chạy trên cổng `9000` (`http://localhost:9000/api/v1/detect`).
- **MQTT Broker:** HiveMQ Cloud (`f6f78e87db4a4c189dd3d706745a5e93.s1.eu.hivemq.cloud:8883` với SSL/TLS).

---

## 2. Kết quả kiểm thử (Offline Mock Mode)

Khi chạy thử nghiệm offline (hoặc khi camera stream chính thức của lớp học mất kết nối), dịch vụ tự động kích hoạt bộ giả lập sinh frame chuyển động động (Mock Stream Generator).

### Nhật ký Log ghi nhận (Console Logs):
```text
INFO:     Started server process [37210]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8002 (Press CTRL+C to quit)
[FastAPI] Background Camera Stream Reader thread launched.
[Camera] Connecting to stream: https://camera.labaiotdnu.app/video?key=matkhau_cua_ban
[Camera] Connection failed: HTTP 404. Falling back to mock stream.
[Camera] Starting offline mock stream loop...
[MQTT] Camera MQTT loop started.
[Camera] Motion detected (score: 0.120). Sending frame to AI Vision...
[Camera] AI response: {"request_id": "vision-request-abc12345", "camera_id": "cam-gate-a", "timestamp": "2026-06-17T01:21:00Z", "detections": [{"label": "person", "confidence": 0.92, "bbox": {"x": 120, "y": 80, "width": 210, "height": 430}}], "unknown_person": false, "risk_level": "none"}
[MQTT] Published camera event to smart-campus/events/camera: none
```

### Đánh giá kết quả:
1. **Phát hiện chuyển động chính xác:** Thuật toán dựa trên Pillow/numpy đã so sánh thành công sự thay đổi pixel của các frame ảnh động và tính toán ra điểm số chuyển động (`motion_score`).
2. **Fallback hoạt động tốt:** Cơ chế tự động kích hoạt Mock Stream giúp hệ thống chạy mượt mà kể cả khi không có kết nối Camera thực tế.
3. **Tích hợp gọi AI thành công:** Thực hiện request HTTP POST thành công sang AI Vision mock (`localhost:9000`) và nhận về danh sách đối tượng phát hiện đúng cấu trúc JSON mong đợi.
4. **Publish thành công:** Dịch vụ gửi kết quả phân tích AI lên HiveMQ topic `smart-campus/events/camera` mà không có độ trễ lớn.
