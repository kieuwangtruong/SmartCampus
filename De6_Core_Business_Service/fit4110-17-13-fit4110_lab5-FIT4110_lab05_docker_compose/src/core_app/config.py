import os

def _load_env_manually():
    config_dir = os.path.dirname(os.path.abspath(__file__))
    current_dir = config_dir
    env_path = None
    for _ in range(4):
        possible_path = os.path.join(current_dir, ".env")
        if os.path.exists(possible_path):
            env_path = possible_path
            break
        parent_dir = os.path.dirname(current_dir)
        if parent_dir == current_dir:
            break
        current_dir = parent_dir
        
    if env_path:
        print(f"[Config] Found and loading env file: {env_path}")
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, val = line.split('=', 1)
                    key = key.strip()
                    val = val.strip()
                    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                        val = val[1:-1]
                    os.environ[key] = val
    else:
        print("[Config] No .env file found in search path.")

_load_env_manually()

SERVICE_NAME = os.getenv("SERVICE_NAME", "core-business")
SERVICE_VERSION = os.getenv("SERVICE_VERSION", "1.0.0")
AUTH_TOKEN = os.getenv("AUTH_TOKEN", "lab-token")

# Database Configuration
DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")
DB_NAME = os.getenv("POSTGRES_DB", "coredb")

# Partner IPs and Ports
IP_NHOM_1 = os.getenv("IP_NHOM_1", "127.0.0.1")
PORT_NHOM_1 = os.getenv("PORT_NHOM_1", "8001")

IP_NHOM_2 = os.getenv("IP_NHOM_2", "127.0.0.1")
PORT_NHOM_2 = os.getenv("PORT_NHOM_2", "8002")

IP_NHOM_3 = os.getenv("IP_NHOM_3", "127.0.0.1")
PORT_NHOM_3 = os.getenv("PORT_NHOM_3", "8003")

IP_NHOM_4 = os.getenv("IP_NHOM_4", "127.0.0.1")
PORT_NHOM_4 = os.getenv("PORT_NHOM_4", "9000")

IP_NHOM_5 = os.getenv("IP_NHOM_5", "127.0.0.1")
PORT_NHOM_5 = os.getenv("PORT_NHOM_5", "8005")

IP_NHOM_7 = os.getenv("IP_NHOM_7", "127.0.0.1")
PORT_NHOM_7 = os.getenv("PORT_NHOM_7", "8080")

# Downstream Services
NOTIFICATION_SERVICE_URL = os.getenv("NOTIFICATION_SERVICE_URL", f"http://{IP_NHOM_7}:{PORT_NHOM_7}")
VISION_SERVICE_URL = os.getenv("VISION_SERVICE_URL", f"http://{IP_NHOM_4}:{PORT_NHOM_4}")
