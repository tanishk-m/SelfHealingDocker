"""
==============================================================================
Frontend Service - Flask Web Application
Port: 5001
Provides a web UI for the self-healing infrastructure dashboard
Includes /health and /metrics endpoints for monitoring
==============================================================================
"""

import os
import time
import logging
import psutil
import requests
from flask import Flask, jsonify, render_template_string
from prometheus_client import (
    Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
app = Flask(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("frontend")

BACKEND_URL = os.environ.get("BACKEND_URL", "http://backend:5000")
START_TIME = time.time()

# ---------------------------------------------------------------------------
# Prometheus Metrics
# ---------------------------------------------------------------------------
REQUEST_COUNT = Counter(
    "frontend_requests_total",
    "Total HTTP requests to frontend",
    ["method", "endpoint", "status"]
)
REQUEST_LATENCY = Histogram(
    "frontend_request_latency_seconds",
    "Request latency in seconds",
    ["endpoint"]
)
UPTIME_GAUGE = Gauge(
    "frontend_uptime_seconds",
    "Frontend service uptime in seconds"
)
HEALTH_STATUS = Gauge(
    "frontend_health_status",
    "Frontend health status (1=healthy, 0=unhealthy)"
)
CPU_USAGE = Gauge("frontend_cpu_usage_percent", "CPU usage percentage")
MEMORY_USAGE = Gauge("frontend_memory_usage_percent", "Memory usage percentage")

# ---------------------------------------------------------------------------
# HTML Template for the Dashboard
# ---------------------------------------------------------------------------
DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Self-Healing Docker Infrastructure</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
            color: #e0e0e0;
            min-height: 100vh;
            padding: 2rem;
        }
        .container { max-width: 1200px; margin: 0 auto; }
        h1 {
            text-align: center;
            font-size: 2.5rem;
            background: linear-gradient(90deg, #00d2ff, #3a7bd5);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 2rem;
        }
        .grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 1.5rem;
        }
        .card {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 16px;
            padding: 1.5rem;
            backdrop-filter: blur(10px);
            transition: transform 0.3s ease, box-shadow 0.3s ease;
        }
        .card:hover {
            transform: translateY(-5px);
            box-shadow: 0 10px 40px rgba(0, 210, 255, 0.2);
        }
        .card h2 {
            font-size: 1.3rem;
            margin-bottom: 1rem;
            color: #00d2ff;
        }
        .status-badge {
            display: inline-block;
            padding: 0.3rem 1rem;
            border-radius: 20px;
            font-weight: bold;
            font-size: 0.85rem;
        }
        .healthy { background: #00c853; color: #000; }
        .unhealthy { background: #ff1744; color: #fff; }
        .metric-row {
            display: flex;
            justify-content: space-between;
            padding: 0.5rem 0;
            border-bottom: 1px solid rgba(255,255,255,0.05);
        }
        .metric-label { color: #aaa; }
        .metric-value { font-weight: bold; color: #fff; }
        .links a {
            display: inline-block;
            margin: 0.5rem 0.5rem 0 0;
            padding: 0.5rem 1rem;
            background: linear-gradient(90deg, #3a7bd5, #00d2ff);
            color: #fff;
            text-decoration: none;
            border-radius: 8px;
            font-size: 0.9rem;
            transition: opacity 0.2s;
        }
        .links a:hover { opacity: 0.8; }
        footer {
            text-align: center;
            margin-top: 3rem;
            color: #666;
            font-size: 0.85rem;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🛡️ AI Self-Healing Docker Infrastructure</h1>
        <div class="grid">
            <div class="card">
                <h2>Frontend Service</h2>
                <div class="metric-row">
                    <span class="metric-label">Status</span>
                    <span class="status-badge healthy" id="fe-status">HEALTHY</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">Port</span>
                    <span class="metric-value">5001</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">Uptime</span>
                    <span class="metric-value" id="fe-uptime">{{ uptime }}</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">CPU</span>
                    <span class="metric-value">{{ cpu }}%</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">Memory</span>
                    <span class="metric-value">{{ memory }}%</span>
                </div>
            </div>

            <div class="card">
                <h2>Backend Service</h2>
                <div class="metric-row">
                    <span class="metric-label">Status</span>
                    <span class="status-badge {{ backend_class }}" id="be-status">
                        {{ backend_status }}
                    </span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">Port</span>
                    <span class="metric-value">5000</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">Response</span>
                    <span class="metric-value">{{ backend_response }}</span>
                </div>
            </div>

            <div class="card">
                <h2>Monitoring Stack</h2>
                <div class="links">
                    <a href="http://localhost:9090" target="_blank">📊 Prometheus</a>
                    <a href="http://localhost:3000" target="_blank">📈 Grafana</a>
                    <a href="http://localhost:8080" target="_blank">📦 cAdvisor</a>
                </div>
            </div>

            <div class="card">
                <h2>AI Engine</h2>
                <div class="metric-row">
                    <span class="metric-label">Model</span>
                    <span class="metric-value">IsolationForest</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">Scan Interval</span>
                    <span class="metric-value">30s</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">Metrics Tracked</span>
                    <span class="metric-value">CPU, Memory, Restarts</span>
                </div>
            </div>

            <div class="card">
                <h2>Recovery Engine</h2>
                <div class="metric-row">
                    <span class="metric-label">Docker Socket</span>
                    <span class="metric-value">Mounted</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">Auto-Restart</span>
                    <span class="metric-value">Enabled</span>
                </div>
            </div>

            <div class="card">
                <h2>Alert System</h2>
                <div class="metric-row">
                    <span class="metric-label">Channel</span>
                    <span class="metric-value">Telegram</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">Events</span>
                    <span class="metric-value">Anomaly + Recovery</span>
                </div>
            </div>
        </div>
        <footer>
            AI-Enhanced Self-Healing Docker Infrastructure &copy; 2025
        </footer>
    </div>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Helper: update resource gauges
# ---------------------------------------------------------------------------
def _update_resource_metrics():
    """Update CPU and memory gauges."""
    try:
        CPU_USAGE.set(psutil.cpu_percent(interval=0))
        MEMORY_USAGE.set(psutil.virtual_memory().percent)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    """Render the main dashboard page."""
    start = time.time()
    _update_resource_metrics()

    # Probe the backend
    backend_status = "UNHEALTHY"
    backend_class = "unhealthy"
    backend_response = "N/A"
    try:
        resp = requests.get(f"{BACKEND_URL}/health", timeout=3)
        if resp.status_code == 200:
            backend_status = "HEALTHY"
            backend_class = "healthy"
            backend_response = resp.json().get("message", "OK")
    except Exception as exc:
        backend_response = str(exc)[:60]

    uptime = f"{int(time.time() - START_TIME)}s"
    cpu = round(psutil.cpu_percent(interval=0), 1)
    memory = round(psutil.virtual_memory().percent, 1)

    REQUEST_COUNT.labels("GET", "/", 200).inc()
    REQUEST_LATENCY.labels("/").observe(time.time() - start)

    return render_template_string(
        DASHBOARD_HTML,
        uptime=uptime,
        cpu=cpu,
        memory=memory,
        backend_status=backend_status,
        backend_class=backend_class,
        backend_response=backend_response,
    )


@app.route("/health")
def health():
    """Health check endpoint for Docker and Prometheus."""
    _update_resource_metrics()
    UPTIME_GAUGE.set(time.time() - START_TIME)
    HEALTH_STATUS.set(1)
    REQUEST_COUNT.labels("GET", "/health", 200).inc()
    return jsonify({
        "status": "healthy",
        "service": "frontend",
        "uptime": round(time.time() - START_TIME, 2),
        "message": "Frontend is running"
    }), 200


@app.route("/metrics")
def metrics():
    """Prometheus metrics endpoint."""
    _update_resource_metrics()
    UPTIME_GAUGE.set(time.time() - START_TIME)
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    logger.info("Starting Frontend Service on port 5001...")
    app.run(host="0.0.0.0", port=5001, debug=False)
