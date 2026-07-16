import os
import sys
import argparse

def update_env_file(filepath, key_values):
    if not os.path.exists(filepath):
        print(f"[Warning] File not found: {filepath}")
        return

    lines = []
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    updated_keys = set()
    new_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=")[0].strip()
            if key in key_values:
                new_lines.append(f"{key}={key_values[key]}\n")
                updated_keys.add(key)
                continue
        new_lines.append(line)

    # Append any key-value pairs that were not in the file
    for key, value in key_values.items():
        if key not in updated_keys:
            new_lines.append(f"{key}={value}\n")

    with open(filepath, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)
    print(f"[Success] Updated {filepath} keys: {list(key_values.keys())}")

def main():
    parser = argparse.ArgumentParser(description="Toggle .env files between docker and local run modes.")
    parser.add_argument("--mode", choices=["docker", "local"], required=True, help="Mode to toggle to.")
    args = parser.parse_args()

    base_path = r"c:\DVKN-CNNT\btl"

    if args.mode == "docker":
        print("Toggling configuration to DOCKER COMPOSE mode...")
        # De2: Camera Stream calling De4 AI Vision
        update_env_file(
            os.path.join(base_path, "De2_Camera_Stream_Service", "fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose", ".env"),
            {"AI_VISION_URL": "http://de4-vision:9000/api/v1/detect"}
        )
        # De3: Access Gate calling De6 Core Business
        update_env_file(
            os.path.join(base_path, "De3_Access_Gate", "fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose", ".env"),
            {"CORE_BUSINESS_URL": "http://de6-core:8000"}
        )
        # De6: Core Business calling DB, De4, De7
        update_env_file(
            os.path.join(base_path, "De6_Core_Business_Service", "fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose", ".env"),
            {
                "DB_HOST": "db-core",
                "DB_PORT": "5432",
                "VISION_SERVICE_URL": "http://de4-vision:9000",
                "NOTIFICATION_SERVICE_URL": "http://de7-notify:8000",
                "IP_NHOM_1": "de1-iot",
                "PORT_NHOM_1": "8000",
                "IP_NHOM_2": "de2-camera",
                "PORT_NHOM_2": "8000",
                "IP_NHOM_3": "de3-gate",
                "PORT_NHOM_3": "8000",
                "IP_NHOM_4": "de4-vision",
                "PORT_NHOM_4": "9000",
                "IP_NHOM_5": "de5-analytics",
                "PORT_NHOM_5": "8000",
                "IP_NHOM_7": "de7-notify",
                "PORT_NHOM_7": "8000"
            }
        )
    else:
        print("Toggling configuration to LOCALHOST mode...")
        # De2: Camera Stream calling De4 AI Vision
        update_env_file(
            os.path.join(base_path, "De2_Camera_Stream_Service", "fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose", ".env"),
            {"AI_VISION_URL": "http://127.0.0.1:9000/api/v1/detect"}
        )
        # De3: Access Gate calling De6 Core Business
        update_env_file(
            os.path.join(base_path, "De3_Access_Gate", "fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose", ".env"),
            {"CORE_BUSINESS_URL": "http://127.0.0.1:8081"}
        )
        # De6: Core Business calling DB, De4, De7
        update_env_file(
            os.path.join(base_path, "De6_Core_Business_Service", "fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose", ".env"),
            {
                "DB_HOST": "127.0.0.1",
                "DB_PORT": "5432",
                "VISION_SERVICE_URL": "http://127.0.0.1:9000",
                "NOTIFICATION_SERVICE_URL": "http://127.0.0.1:8080",
                "IP_NHOM_1": "127.0.0.1",
                "PORT_NHOM_1": "8001",
                "IP_NHOM_2": "127.0.0.1",
                "PORT_NHOM_2": "8002",
                "IP_NHOM_3": "127.0.0.1",
                "PORT_NHOM_3": "8003",
                "IP_NHOM_4": "127.0.0.1",
                "PORT_NHOM_4": "9000",
                "IP_NHOM_5": "127.0.0.1",
                "PORT_NHOM_5": "8005",
                "IP_NHOM_7": "127.0.0.1",
                "PORT_NHOM_7": "8080"
            }
        )

if __name__ == "__main__":
    main()
