from datetime import datetime, timezone, timedelta
from typing import Dict, Tuple, List, Optional
from core_app.db import get_db_connection

# Mock Database of Card Profiles
CARD_PROFILES = {
    "RFID-2026-001": {"person_id": "SV001", "name": "Nguyễn Đình Minh Hiếu", "role": "EMPLOYEE", "status": "ACTIVE"},
    "RFID-2026-002": {"person_id": "EM001", "name": "Nguyễn Công Hiệp", "role": "EMPLOYEE", "status": "ACTIVE"},
    "RFID-2026-003": {"person_id": "SV002", "name": "Bùi Thế Đạt", "role": "STUDENT", "status": "EXPIRED"},
    "RFID-2026-004": {"person_id": "VI001", "name": "Khách Vãng Lai", "role": "VISITOR", "status": "BLOCKED"},
    "RFID-2026-005": {"person_id": "SV003", "name": "Sinh Viên VIP", "role": "VIP", "status": "ACTIVE"}
}

DAY_MAP = {0: "MON", 1: "TUE", 2: "WED", 3: "THU", 4: "FRI", 5: "SAT", 6: "SUN"}

def get_policies_from_db_or_fallback() -> List[Dict]:
    conn = get_db_connection()
    fallback = [
        {
            "policy_id": "POL-001", "name": "Giờ hành chính — Nhân viên", "scope": "EMPLOYEE",
            "allowed_time_start": "07:00", "allowed_time_end": "18:00", "allowed_days": "MON,TUE,WED,THU,FRI",
            "status": "ACTIVE", "priority": 10
        },
        {
            "policy_id": "POL-002", "name": "Khung giờ học viên", "scope": "STUDENT",
            "allowed_time_start": "06:00", "allowed_time_end": "22:00", "allowed_days": "MON,TUE,WED,THU,FRI,SAT",
            "status": "ACTIVE", "priority": 20
        },
        {
            "policy_id": "POL-003", "name": "Khung giờ khách", "scope": "VISITOR",
            "allowed_time_start": "08:00", "allowed_time_end": "17:00", "allowed_days": "MON,TUE,WED,THU,FRI",
            "status": "ACTIVE", "priority": 30
        }
    ]
    if conn is None:
        return fallback

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT policy_id, name, description, scope, allowed_time_start, allowed_time_end, allowed_days, status, priority
                FROM policies
                WHERE status = 'ACTIVE';
            """)
            rows = cur.fetchall()
            policies = []
            for row in rows:
                policies.append({
                    "policy_id": row[0],
                    "name": row[1],
                    "description": row[2],
                    "scope": row[3],
                    "allowed_time_start": row[4],
                    "allowed_time_end": row[5],
                    "allowed_days": row[6],
                    "status": row[7],
                    "priority": row[8]
                })
            return policies if policies else fallback
    except Exception as e:
        print(f"[Warning] Failed to fetch active policies from DB: {e}. Using fallback.")
        return fallback
    finally:
        conn.close()

def evaluate_policy(card_id: str, gate_id: str, direction: str, timestamp_str: str) -> Tuple[str, Dict]:
    # 1. Look up card profile
    profile = CARD_PROFILES.get(card_id)
    if not profile:
        return "DENY", {
            "reason_code": "UNKNOWN_CARD",
            "reason_detail": f"Thẻ {card_id} không tồn tại trên hệ thống"
        }

    # 2. Check card status
    if profile["status"] == "EXPIRED":
        return "DENY", {
            "reason_code": "CARD_EXPIRED",
            "reason_detail": f"Thẻ {card_id} của {profile['name']} đã hết hạn"
        }
    if profile["status"] == "BLOCKED":
        return "DENY", {
            "reason_code": "CARD_BLOCKED",
            "reason_detail": f"Thẻ {card_id} của {profile['name']} đang bị khóa"
        }

    # 3. Parse timestamp to find day and time
    # Support timezone offsets like +07:00 by stripping or replacing
    TZ_VN = timezone(timedelta(hours=7))
    try:
        # Simple parsing logic supporting basic ISO format
        cleaned_ts = timestamp_str.replace("Z", "+00:00")
        if ":" in cleaned_ts[-6:] and (cleaned_ts[-6] in ["+", "-"]):
            # Strip timezone suffix to parse easily or use standard isoformat
            dt = datetime.fromisoformat(cleaned_ts)
        else:
            dt = datetime.fromisoformat(cleaned_ts.split(".")[0])
    except Exception as e:
        print(f"[Error] Failed to parse timestamp {timestamp_str}: {e}")
        # Default to now if parsing fails
        dt = datetime.now(TZ_VN)

    if dt.tzinfo is not None:
        dt = dt.astimezone(TZ_VN)
    else:
        dt = dt.replace(tzinfo=TZ_VN)

    day_of_week = DAY_MAP[dt.weekday()]
    time_str = dt.strftime("%H:%M")

    # 4. Get active policies
    policies = get_policies_from_db_or_fallback()

    # 5. Filter and evaluate policies
    user_role = profile["role"]
    matching_policies = []

    for policy in policies:
        # Check scope compatibility
        scope = policy["scope"]
        if scope == "ALL" or scope == user_role or (user_role == "VIP" and scope in ["STUDENT", "EMPLOYEE"]):
            matching_policies.append(policy)

    # Sort by priority ascending (lower number = higher priority)
    matching_policies.sort(key=lambda p: p["priority"])

    outside_hours = False
    
    for p in matching_policies:
        allowed_days = [d.strip() for d in p["allowed_days"].split(",")]
        
        # Check day of week
        if day_of_week in allowed_days:
            # Check time range
            start = p["allowed_time_start"]
            end = p["allowed_time_end"]
            
            if start <= time_str <= end:
                reason = "VIP_ACCESS" if user_role == "VIP" else "VALID_CARD"
                return "ALLOW", {
                    "policy_id": p["policy_id"],
                    "reason_code": reason,
                    "reason_detail": f"Phù hợp với chính sách {p['name']}",
                    "expires_at": None
                }
            else:
                outside_hours = True

    if outside_hours:
        return "DENY", {
            "reason_code": "OUTSIDE_HOURS",
            "reason_detail": f"Quẹt thẻ ngoài giờ quy định ({time_str} vào ngày {day_of_week})"
        }

    return "DENY", {
        "reason_code": "NO_POLICY",
        "reason_detail": "Không tìm thấy chính sách cho phép ra vào"
    }
