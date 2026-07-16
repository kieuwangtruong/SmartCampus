# Hướng dẫn khởi chạy các dịch vụ (Terminal Commands)

Tài liệu này tổng hợp danh sách các thư mục làm việc và lệnh tương ứng để khởi chạy cả 7 dịch vụ trên môi trường cục bộ.

---

## 🛠️ Danh sách lệnh khởi chạy:

### 1. Đề 1 (IoT Ingestion Service) - Cổng `8001`
*   **Thư mục làm việc**:  
    `C:\DVKN-CNNT\btl\De1_IoT_Ingestion_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose`
*   **Lệnh chạy**:
    ```powershell
    .\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8001
    ```

### 2. Đề 2 (Camera Stream Service) - Cổng `8002`
*   **Thư mục làm việc**:  
    `C:\DVKN-CNNT\btl\De2_Camera_Stream_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose`
*   **Lệnh chạy**:
    ```powershell
    .\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8002
    ```

### 3. Đề 3 (Access Gate Service) - Cổng `8003`
*   **Thư mục làm việc**:  
    `C:\DVKN-CNNT\btl\De3_Access_Gate\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose`
*   **Lệnh chạy**:
    ```powershell
    .\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8003
    ```

### 4. Đề 4 (AI Vision Service) - Cổng `9000`
*   **Thư mục làm việc**:  
    `C:\DVKN-CNNT\btl\De4_AI_Vision_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose`
*   **Lệnh chạy**:
    ```powershell
    .\.venv\Scripts\python.exe -m uvicorn ai_service.main:app --app-dir src --host 127.0.0.1 --port 9000
    ```

### 5. Đề 5 (Analytics Service) - Cổng `8005`
*   **Thư mục làm việc**:  
    `C:\DVKN-CNNT\btl\De5_Analytics_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose`
*   **Lệnh chạy**:
    ```powershell
    .\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8005
    ```

### 6. Đề 6 (Core Business Service) - Cổng `8081`
*   **Thư mục làm việc**:  
    `C:\DVKN-CNNT\btl\De6_Core_Business_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose`
*   **Lệnh chạy**:
    ```powershell
    .\.venv\Scripts\python.exe -m uvicorn core_app.main:app --app-dir src --host 127.0.0.1 --port 8081
    ```

### 7. Đề 7 (Notification Service) - Cổng `8080`
*   **Thư mục làm việc**:  
    `C:\DVKN-CNNT\btl\De7_Notification_Service\fit4110-17-13-fit4110_lab5-FIT4110_lab05_docker_compose`
*   **Lệnh chạy**:
    ```powershell
    .\.venv\Scripts\python.exe -m uvicorn iot_app.main:app --app-dir src --host 127.0.0.1 --port 8080
    ```


    .\run_all_local.ps1
