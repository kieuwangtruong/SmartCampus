import psycopg2
from psycopg2.extras import RealDictCursor
from core_app.config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME

def get_db_connection():
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            connect_timeout=3
        )
        return conn
    except Exception as e:
        print(f"[Warning] PostgreSQL connection failed: {e}. Falling back to local state.")
        return None

def init_db():
    conn = get_db_connection()
    if conn is None:
        return
    try:
        with conn.cursor() as cur:
            # 1. Create policies table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS policies (
                    policy_id VARCHAR(50) PRIMARY KEY,
                    name VARCHAR(200) NOT NULL,
                    description TEXT,
                    scope VARCHAR(50) NOT NULL,
                    allowed_time_start VARCHAR(10) NOT NULL,
                    allowed_time_end VARCHAR(10) NOT NULL,
                    allowed_days VARCHAR(100) NOT NULL,
                    status VARCHAR(50) NOT NULL,
                    priority INTEGER NOT NULL,
                    created_at VARCHAR(100) NOT NULL,
                    updated_at VARCHAR(100),
                    expires_at VARCHAR(100)
                );
            """)

            # 2. Create decisions table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS decisions (
                    decision_id VARCHAR(50) PRIMARY KEY,
                    decision VARCHAR(10) NOT NULL,
                    card_id VARCHAR(50) NOT NULL,
                    gate_id VARCHAR(50) NOT NULL,
                    direction VARCHAR(10) NOT NULL,
                    policy_id VARCHAR(50),
                    reason_code VARCHAR(50) NOT NULL,
                    reason_detail TEXT,
                    checked_at VARCHAR(100) NOT NULL
                );
            """)

            # 3. Seed default policies if table is empty
            cur.execute("SELECT COUNT(*) FROM policies;")
            count = cur.fetchone()[0]
            if count == 0:
                cur.execute("""
                    INSERT INTO policies (policy_id, name, description, scope, allowed_time_start, allowed_time_end, allowed_days, status, priority, created_at)
                    VALUES 
                    ('POL-001', 'Giờ hành chính — Nhân viên', 'Cho phép nhân viên ra vào trong giờ hành chính', 'EMPLOYEE', '07:00', '18:00', 'MON,TUE,WED,THU,FRI', 'ACTIVE', 10, '2026-01-01T00:00:00Z'),
                    ('POL-002', 'Khung giờ học viên', 'Cho phép học viên ra vào từ sáng sớm đến tối muộn', 'STUDENT', '06:00', '22:00', 'MON,TUE,WED,THU,FRI,SAT', 'ACTIVE', 20, '2026-01-01T00:00:00Z'),
                    ('POL-003', 'Khung giờ khách', 'Cho phép khách ra vào trong giờ làm việc', 'VISITOR', '08:00', '17:00', 'MON,TUE,WED,THU,FRI', 'ACTIVE', 30, '2026-01-01T00:00:00Z');
                """)
                conn.commit()
                print("[Info] Seeded default access policies in DB.")
            else:
                print("[Info] Access policies already seeded.")
            
            print("[Info] PostgreSQL Database initialized successfully.")
    except Exception as e:
        print(f"[Error] Failed to initialize PostgreSQL database: {e}")
    finally:
        conn.close()
