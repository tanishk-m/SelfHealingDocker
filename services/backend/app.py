"""
==============================================================================
Backend Service - Flask REST API
Port: 5000
Provides API endpoints and /health for monitoring
==============================================================================
"""

import os
import time
import logging
import psutil
from flask import Flask, jsonify, request
from prometheus_client import (
    Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
)

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("backend")

START_TIME = time.time()

# Prometheus Metrics
REQUEST_COUNT = Counter("backend_requests_total", "Total requests", ["method", "endpoint", "status"])
REQUEST_LATENCY = Histogram("backend_request_latency_seconds", "Latency", ["endpoint"])
UPTIME_GAUGE = Gauge("backend_uptime_seconds", "Uptime in seconds")
HEALTH_STATUS = Gauge("backend_health_status", "Health (1=healthy)")
CPU_USAGE = Gauge("backend_cpu_usage_percent", "CPU usage %")
MEMORY_USAGE = Gauge("backend_memory_usage_percent", "Memory usage %")


def _update_metrics():
    try:
        CPU_USAGE.set(psutil.cpu_percent(interval=0))
        MEMORY_USAGE.set(psutil.virtual_memory().percent)
    except Exception:
        pass


@app.route("/")
def index():
    REQUEST_COUNT.labels("GET", "/", 200).inc()
    return jsonify({
        "service": "backend",
        "status": "running",
        "version": "1.0.0",
        "endpoints": ["/", "/health", "/metrics", "/api/status", "/api/containers"]
    })


@app.route("/health")
def health():
    _update_metrics()
    UPTIME_GAUGE.set(time.time() - START_TIME)
    HEALTH_STATUS.set(1)
    REQUEST_COUNT.labels("GET", "/health", 200).inc()
    return jsonify({
        "status": "healthy",
        "service": "backend",
        "uptime": round(time.time() - START_TIME, 2),
        "message": "Backend is running",
        "cpu_percent": psutil.cpu_percent(interval=0),
        "memory_percent": psutil.virtual_memory().percent
    }), 200


@app.route("/api/status")
def api_status():
    """Return overall system status."""
    _update_metrics()
    REQUEST_COUNT.labels("GET", "/api/status", 200).inc()
    return jsonify({
        "system": "self-healing-docker",
        "backend_uptime": round(time.time() - START_TIME, 2),
        "cpu": psutil.cpu_percent(interval=0),
        "memory": psutil.virtual_memory().percent,
        "timestamp": time.time()
    })


@app.route("/api/containers")
def api_containers():
    """Placeholder: list monitored containers."""
    REQUEST_COUNT.labels("GET", "/api/containers", 200).inc()
    return jsonify({
        "monitored": ["frontend", "backend"],
        "note": "Recovery engine manages these via Docker SDK"
    })


@app.route("/metrics")
def metrics():
    _update_metrics()
    UPTIME_GAUGE.set(time.time() - START_TIME)
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


if __name__ == "__main__":
    logger.info("Starting Backend Service on port 5000...")
    app.run(host="0.0.0.0", port=5000, debug=False)
