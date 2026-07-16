import os
import json
import ssl
import threading
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import FastAPI, status
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from paho.mqtt import client as mqtt

# Read environment variables
SERVICE_NAME = os.getenv("SERVICE_NAME", "analytics-service")
SERVICE_VERSION = os.getenv("SERVICE_VERSION", "0.5.0")
AUTH_TOKEN = os.getenv("AUTH_TOKEN", "local-dev-token")

app = FastAPI(
    title="FIT4110 Lab 05 - Analytics Service",
    version=SERVICE_VERSION,
    description="Analytics Service with real-time web dashboard and MQTT statistics aggregator.",
)

# In-Memory Statistics Storage
STATS = {
    "total_access": 0,
    "total_alerts": 0,
    "motion_detections": 0,
    "avg_temperature": 0.0,
    "sensor_status_normal": 0,
    "sensor_status_warning": 0,
    "sensor_status_danger": 0,
}

temp_readings: List[float] = []
recent_access_logs: List[Dict] = []
recent_alert_logs: List[Dict] = []

class HealthResponse(BaseModel):
    status: str
    service: str
    version: str

# MQTT Callback logic
def on_connect(client, userdata, flags, rc, properties=None):
    print(f"[MQTT Analytics] Connected to broker with code {rc}")
    topics = [
        ("smart-campus/events/sensor", 1),
        ("smart-campus/events/access", 1),
        ("smart-campus/events/camera", 1)
    ]
    client.subscribe(topics)
    print(f"[MQTT Analytics] Subscribed to events topics: sensor, access, camera")

def on_message(client, userdata, msg):
    global temp_readings, recent_access_logs, recent_alert_logs
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        
        # 1. Process Sensor events
        if msg.topic == "smart-campus/events/sensor":
            status_str = payload.get("status", "normal")
            if status_str == "normal":
                STATS["sensor_status_normal"] += 1
            elif status_str == "warning":
                STATS["sensor_status_warning"] += 1
                STATS["total_alerts"] += 1
                recent_alert_logs.insert(0, {
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "source": "Cảm biến",
                    "level": "Warning",
                    "msg": f"Cảnh báo tại {payload.get('location')}: {payload.get('reason')}"
                })
            elif status_str == "danger":
                STATS["sensor_status_danger"] += 1
                STATS["total_alerts"] += 1
                recent_alert_logs.insert(0, {
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "source": "Cảm biến",
                    "level": "Danger",
                    "msg": f"NGUY HIỂM tại {payload.get('location')}: {payload.get('reason')}"
                })
                
            temp = payload.get("temperature_c")
            if temp is not None:
                temp_readings.append(float(temp))
                if len(temp_readings) > 20:
                    temp_readings.pop(0)
                STATS["avg_temperature"] = round(sum(temp_readings) / len(temp_readings), 1)

        # 2. Process Access events
        elif msg.topic == "smart-campus/events/access":
            result = payload.get("access_result", "denied")
            uid = payload.get("uid", "Unknown")
            name = payload.get("full_name") or "Khách lạ"
            location = payload.get("location", "Unknown Gate")
            direction = payload.get("direction", "IN")
            reason = payload.get("reason", "unknown")

            if result == "granted":
                STATS["total_access"] += 1
            else:
                STATS["total_alerts"] += 1
                recent_alert_logs.insert(0, {
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "source": "Cổng cửa",
                    "level": "Danger",
                    "msg": f"Từ chối truy cập: Thẻ {uid} ({name}) tại {location} - Lý do: {reason}"
                })

            recent_access_logs.insert(0, {
                "time": datetime.now().strftime("%H:%M:%S"),
                "name": name,
                "uid": uid,
                "gate": location,
                "direction": direction,
                "result": result.upper()
            })

            # Limit list sizes
            if len(recent_access_logs) > 10:
                recent_access_logs.pop()

        # 3. Process Camera events
        elif msg.topic == "smart-campus/events/camera":
            risk = payload.get("risk_level", "none")
            camera_id = payload.get("camera_id", "unknown")
            location = payload.get("location", "unknown")
            unknown = payload.get("unknown_person", False)

            if payload.get("motion_detected"):
                STATS["motion_detections"] += 1

            if risk in ["high", "warning"] or unknown:
                STATS["total_alerts"] += 1
                recent_alert_logs.insert(0, {
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "source": "Camera AI",
                    "level": "Danger" if risk == "high" else "Warning",
                    "msg": f"Phát hiện nguy cơ an ninh tại {location}. Người lạ: {unknown}"
                })

        # Limit alert list sizes
        if len(recent_alert_logs) > 10:
            recent_alert_logs.pop()

    except Exception as e:
        print(f"[MQTT Analytics] Error processing message: {e}")

def run_mqtt_client():
    host = os.getenv("MQTT_HOST", "f6f78e87db4a4c189dd3d706745a5e93.s1.eu.hivemq.cloud")
    port = int(os.getenv("MQTT_PORT", "8883"))
    username = os.getenv("MQTT_USERNAME", "DVKN_IOT_2026")
    password = os.getenv("MQTT_PASSWORD", "ThaiBao12A@")

    client = mqtt.Client(client_id=f"de5-analytics-{uuid.uuid4().hex[:4]}", protocol=mqtt.MQTTv5)
    client.username_pw_set(username, password)
    client.tls_set(tls_version=ssl.PROTOCOL_TLS_CLIENT)
    client.on_connect = on_connect
    client.on_message = on_message

    try:
        client.connect(host, port, keepalive=60)
        client.loop_forever()
    except Exception as e:
        print(f"[MQTT Analytics] Connection loop crashed: {e}")

@app.on_event("startup")
def startup_event():
    threading.Thread(target=run_mqtt_client, daemon=True).start()
    print("[FastAPI] Background MQTT Analytics thread launched.")

@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service=SERVICE_NAME, version=SERVICE_VERSION)

@app.get("/api/v1/metrics")
def get_metrics():
    return {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "stats": STATS,
        "recent_access": recent_access_logs,
        "recent_alerts": recent_alert_logs,
        "temperature_history": temp_readings
    }

@app.get("/", response_class=HTMLResponse)
def get_dashboard():
    # Premium glassmorphic dark-mode dashboard
    html_content = """
    <!DOCTYPE html>
    <html lang="vi">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Smart Campus — Analytics Dashboard</title>
        <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap" rel="stylesheet">
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            :root {
                --bg-gradient: linear-gradient(135deg, #f8fafc 0%, #e2e8f0 100%);
                --glass-bg: rgba(255, 255, 255, 0.7);
                --glass-border: rgba(0, 0, 0, 0.06);
                --text-primary: #0f172a;
                --text-secondary: #475569;
                --accent-primary: #3b82f6;
                --accent-success: #10b981;
                --accent-danger: #ef4444;
                --accent-warning: #f59e0b;
            }
            * {
                box-sizing: border-box;
                margin: 0;
                padding: 0;
                font-family: 'Outfit', sans-serif;
            }
            body {
                background: var(--bg-gradient);
                color: var(--text-primary);
                min-height: 100vh;
                padding: 2rem;
                overflow-x: hidden;
            }
            .container {
                max-width: 1400px;
                margin: 0 auto;
            }
            header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 2.5rem;
                padding: 1.5rem;
                background: var(--glass-bg);
                border: 1px solid var(--glass-border);
                border-radius: 20px;
                backdrop-filter: blur(12px);
                box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.05);
            }
            h1 {
                font-size: 1.8rem;
                font-weight: 700;
                background: linear-gradient(to right, #3b82f6, #06b6d4);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
            }
            .status-badge {
                display: flex;
                align-items: center;
                gap: 0.5rem;
                font-size: 0.9rem;
                background: rgba(16, 185, 129, 0.15);
                color: var(--accent-success);
                padding: 0.5rem 1rem;
                border-radius: 30px;
                font-weight: 600;
            }
            .status-dot {
                width: 8px;
                height: 8px;
                background: var(--accent-success);
                border-radius: 50%;
                animation: pulse 1.5s infinite;
            }
            @keyframes pulse {
                0% { transform: scale(0.9); opacity: 0.6; }
                50% { transform: scale(1.2); opacity: 1; }
                100% { transform: scale(0.9); opacity: 0.6; }
            }
            .grid {
                display: grid;
                grid-template-columns: repeat(4, 1fr);
                gap: 1.5rem;
                margin-bottom: 2rem;
            }
            .card {
                background: var(--glass-bg);
                border: 1px solid var(--glass-border);
                border-radius: 20px;
                padding: 1.5rem;
                backdrop-filter: blur(12px);
                box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.05);
                transition: transform 0.3s ease, border-color 0.3s ease;
            }
            .card:hover {
                transform: translateY(-5px);
                border-color: rgba(59, 130, 246, 0.3);
            }
            .card-title {
                font-size: 0.9rem;
                color: var(--text-secondary);
                text-transform: uppercase;
                margin-bottom: 0.8rem;
                font-weight: 600;
            }
            .card-value {
                font-size: 2.2rem;
                font-weight: 700;
            }
            .main-layout {
                display: grid;
                grid-template-columns: 2fr 1fr;
                gap: 1.5rem;
            }
            .panel {
                background: var(--glass-bg);
                border: 1px solid var(--glass-border);
                border-radius: 20px;
                padding: 1.5rem;
                backdrop-filter: blur(12px);
                box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.05);
            }
            .panel-header {
                font-size: 1.2rem;
                font-weight: 700;
                margin-bottom: 1.2rem;
                border-bottom: 1px solid var(--glass-border);
                padding-bottom: 0.8rem;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }
            table {
                width: 100%;
                border-collapse: collapse;
                text-align: left;
            }
            th, td {
                padding: 0.8rem;
                border-bottom: 1px solid rgba(0, 0, 0, 0.05);
            }
            th {
                color: var(--text-secondary);
                font-size: 0.85rem;
                text-transform: uppercase;
            }
            td {
                font-size: 0.95rem;
            }
            .tag {
                padding: 0.25rem 0.6rem;
                border-radius: 6px;
                font-size: 0.8rem;
                font-weight: 600;
                display: inline-block;
            }
            .tag-granted { background: rgba(16, 185, 129, 0.15); color: var(--accent-success); }
            .tag-denied { background: rgba(239, 68, 68, 0.15); color: var(--accent-danger); }
            .tag-danger { background: rgba(239, 68, 68, 0.15); color: var(--accent-danger); }
            .tag-warning { background: rgba(251, 191, 36, 0.15); color: var(--accent-warning); }
            .log-list {
                display: flex;
                flex-direction: column;
                gap: 1rem;
                max-height: 400px;
                overflow-y: auto;
            }
            .log-item {
                background: rgba(0, 0, 0, 0.02);
                border: 1px solid var(--glass-border);
                border-radius: 12px;
                padding: 0.8rem 1rem;
                display: flex;
                flex-direction: column;
                gap: 0.4rem;
            }
            .log-meta {
                display: flex;
                justify-content: space-between;
                font-size: 0.8rem;
            }
            .chart-container {
                height: 250px;
                margin-top: 1rem;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <header>
                <div>
                    <h1>Smart Campus Operations Platform</h1>
                    <p style="color: var(--text-secondary); font-size: 0.9rem; margin-top: 0.3rem;">Analytics & Real-time Metrics Dashboard — Đề tài 5</p>
                </div>
                <div class="status-badge">
                    <div class="status-dot"></div>
                    Live Connection
                </div>
            </header>

            <div class="grid">
                <div class="card">
                    <div class="card-title">Lượt ra vào hợp lệ</div>
                    <div class="card-value" id="val-access" style="color: var(--accent-success);">0</div>
                </div>
                <div class="card">
                    <div class="card-title">Cảnh báo hệ thống</div>
                    <div class="card-value" id="val-alerts" style="color: var(--accent-danger);">0</div>
                </div>
                <div class="card">
                    <div class="card-title">Nhiệt độ trung bình</div>
                    <div class="card-value" id="val-temp" style="color: var(--accent-warning);">0.0°C</div>
                </div>
                <div class="card">
                    <div class="card-title">Chuyển động Camera</div>
                    <div class="card-value" id="val-motion" style="color: var(--accent-primary);">0</div>
                </div>
            </div>

            <div class="main-layout">
                <div class="panel">
                    <div class="panel-header">
                        Nhật ký ra vào cổng (Access Gate Logs)
                    </div>
                    <table>
                        <thead>
                            <tr>
                                <th>Thời gian</th>
                                <th>Học viên / Nhân viên</th>
                                <th>Mã Thẻ</th>
                                <th>Cổng</th>
                                <th>Hướng</th>
                                <th>Kết quả</th>
                            </tr>
                        </thead>
                        <tbody id="access-table-body">
                            <tr>
                                <td colspan="6" style="text-align: center; color: var(--text-secondary);">Đang đợi dữ liệu...</td>
                            </tr>
                        </tbody>
                    </table>

                    <div class="panel-header" style="margin-top: 2.5rem;">
                        Biểu đồ nhiệt độ thời gian thực (Temperature Timeline)
                    </div>
                    <div class="chart-container">
                        <canvas id="tempChart"></canvas>
                    </div>
                </div>

                <div class="panel">
                    <div class="panel-header">
                        Nhật ký cảnh báo an ninh (Alert Logs)
                    </div>
                    <div class="log-list" id="alert-log-list">
                        <div style="text-align: center; padding: 2rem; color: var(--text-secondary);">Hệ thống an toàn. Chưa ghi nhận cảnh báo.</div>
                    </div>
                </div>
            </div>
        </div>

        <script>
            // Initialize Temperature Chart
            const ctx = document.getElementById('tempChart').getContext('2d');
            const tempChart = new Chart(ctx, {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [{
                        label: 'Nhiệt độ (°C)',
                        data: [],
                        borderColor: '#fbbf24',
                        backgroundColor: 'rgba(251, 191, 36, 0.1)',
                        fill: true,
                        tension: 0.4,
                        borderWidth: 2
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false }
                    },
                    scales: {
                        y: {
                            grid: { color: 'rgba(0, 0, 0, 0.05)' },
                            ticks: { color: '#475569' },
                            suggestedMin: 20,
                            suggestedMax: 45
                        },
                        x: {
                            grid: { display: false },
                            ticks: { color: '#475569' }
                        }
                    }
                }
            });

            function updateDashboard() {
                fetch('/api/v1/metrics')
                    .then(res => res.json())
                    .then(data => {
                        // Update grid values
                        document.getElementById('val-access').innerText = data.stats.total_access;
                        document.getElementById('val-alerts').innerText = data.stats.total_alerts;
                        document.getElementById('val-temp').innerText = data.stats.avg_temperature + '°C';
                        document.getElementById('val-motion').innerText = data.stats.motion_detections;

                        // Update Access Table
                        const accessBody = document.getElementById('access-table-body');
                        if (data.recent_access.length > 0) {
                            accessBody.innerHTML = data.recent_access.map(log => `
                                <tr>
                                    <td>${log.time}</td>
                                    <td style="font-weight: 600;">${log.name}</td>
                                    <td><code>${log.uid}</code></td>
                                    <td>${log.gate}</td>
                                    <td>${log.direction}</td>
                                    <td><span class="tag tag-${log.result.toLowerCase() == 'granted' ? 'granted' : 'denied'}">${log.result}</span></td>
                                </tr>
                            `).join('');
                        } else {
                            accessBody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: var(--text-secondary);">Đang đợi dữ liệu ra vào...</td></tr>`;
                        }

                        // Update Alert Logs
                        const alertList = document.getElementById('alert-log-list');
                        if (data.recent_alerts.length > 0) {
                            alertList.innerHTML = data.recent_alerts.map(log => `
                                <div class="log-item">
                                    <div class="log-meta">
                                        <span style="color: var(--text-secondary);">${log.time} | Nguồn: ${log.source}</span>
                                        <span class="tag tag-${log.level.toLowerCase()}">${log.level}</span>
                                    </div>
                                    <div style="font-size: 0.95rem; font-weight: 500;">${log.msg}</div>
                                </div>
                            `).join('');
                        } else {
                            alertList.innerHTML = `<div style="text-align: center; padding: 2rem; color: var(--text-secondary);">Hệ thống an toàn. Chưa ghi nhận cảnh báo.</div>`;
                        }

                        // Update Temp Chart
                        const temps = data.temperature_history;
                        tempChart.data.labels = temps.map((_, i) => i + 1);
                        tempChart.data.datasets[0].data = temps;
                        tempChart.update();
                    })
                    .catch(err => console.error("Error fetching metrics:", err));
            }

            // Poll metrics every 2 seconds
            setInterval(updateDashboard, 2000);
            updateDashboard();
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content, status_code=status.HTTP_200_OK)