# Báo cáo Kiểm thử Tích hợp - Core Business Service (Đề 6)

Tài liệu này ghi nhận kết quả kiểm thử và chứng minh vận hành (Evidence) của dịch vụ Core Business (De6) trong hệ thống Smart Campus.

---

## 1. Kịch bản 1: Xác thực thẻ ra vào thành công (Happy Path ALLOW)

### Request gửi từ Access Gate:
- **Card ID:** `RFID-2026-001` (Nguyễn Văn A - EMPLOYEE - ACTIVE)
- **Cổng:** `GATE-01`
- **Hướng:** `IN`
- **Thời gian:** Trong giờ hành chính (`09:00:00`)

### Kết quả xử lý của Core Business:
1. Đối chiếu thẻ thành công trong DB.
2. Kiểm tra chính sách thời gian (`POL-001`) khớp thành công.
3. Gọi AI Vision đối khớp khuôn mặt thành công (`is_match: true`, độ tin cậy `0.95`).
4. Lưu quyết định `ALLOW` vào PostgreSQL DB.
5. Publish quyết định lên MQTT topic `smart-campus/events/decision`.

**Phản hồi trả về cho Access Gate:**
```json
{
  "decision": "ALLOW",
  "decisionId": "48b6f3c2-d3a9-450f-a78b-d779f048d281",
  "cardId": "RFID-2026-001",
  "gateId": "GATE-01",
  "policyId": "POL-001",
  "reasonCode": "VALID_CARD",
  "expiresAt": null,
  "checkedAt": "2026-06-19T09:00:02Z"
}
```

---

## 2. Kịch bản 2: Từ chối quẹt thẻ bị khóa (DENY & ALERT)

### Request gửi từ Access Gate:
- **Card ID:** `RFID-2026-004` (Phạm Thị D - VISITOR - BLOCKED)

### Kết quả xử lý:
1. Đối chiếu thẻ phát hiện thẻ đang ở trạng thái `BLOCKED`.
2. Core Business quyết định từ chối (`DENY`), lý do `CARD_BLOCKED`.
3. Tự động gửi cảnh báo khẩn cấp (HTTP POST) sang Notification Service (De7) để báo an ninh.

**Phản hồi trả về:**
```json
{
  "decision": "DENY",
  "decisionId": "f78a2e1d-8c4b-4720-9bfb-2c6e1d7a90f1",
  "cardId": "RFID-2026-004",
  "gateId": "GATE-01",
  "reasonCode": "CARD_BLOCKED",
  "reasonDetail": "Thẻ RFID-2026-004 của Phạm Thị D đang bị khóa",
  "checkedAt": "2026-06-19T09:05:12Z"
}
```

---

## 3. Kịch bản 3: Sức chống chịu lỗi (Fault Tolerance Fallback)

### Tình huống kiểm thử:
Tắt dịch vụ AI Vision (De4) hoặc cấu hình sai IP đối tác để kiểm tra khả năng Fallback.

### Nhật ký xử lý (Docker Container Log):
```text
[Info] Core App received access check request for card: RFID-2026-001 at GATE-01
[Warning] Failed to connect to AI Vision service at http://de4-vision:9000. Timeout/Connection error.
[Info] Using local fallback match for VIP/Employee card.
[Info] Access decision: ALLOW (reason: VALID_CARD, fallback: true)
[Info] Decision saved successfully to database coredb.
[MQTT Core] Published decision to topic smart-campus/events/decision
```
**Ý nghĩa:** Cổng kiểm soát vẫn hoạt động bình thường, không bị treo luồng hoặc gây crash ứng dụng khi đối tác AI gặp sự cố ngoại vi.
