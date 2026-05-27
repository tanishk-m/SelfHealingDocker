"""
==============================================================================
AI Engine - Anomaly Detection Service
Uses IsolationForest (scikit-learn) on CPU, memory, restart_count
Fetches metrics from Prometheus every SCAN_INTERVAL seconds
Notifies recovery engine and alert service on anomalies
==============================================================================
"""

import os
import time
import logging
import threading
import numpy as np
import requests
from flask import Flask, jsonify
from prometheus_client import Counter, Gauge, generate_latest, CONTENT_TYPE_LATEST
from sklearn.ensemble import IsolationForest

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("ai-engine")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
PROMETHEUS_URL = os.environ.get("PROMETHEUS_URL", "http://prometheus:9090")
ALERT_SERVICE_URL = os.environ.get("ALERT_SERVICE_URL", "http://alert-service:5004")
RECOVERY_ENGINE_URL = os.environ.get("RECOVERY_ENGINE_URL", "http://recovery-engine:5003")
SCAN_INTERVAL = int(os.environ.get("SCAN_INTERVAL", "30"))
ANOMALY_THRESHOLD = float(os.environ.get("ANOMALY_THRESHOLD", "-0.3"))
MONITORED_CONTAINERS = ["frontend", "backend"]

# Prometheus metrics
ANOMALIES_DETECTED = Counter("ai_anomalies_detected_total", "Total anomalies", ["container"])
SCANS_TOTAL = Counter("ai_scans_total", "Total scans performed")
MODEL_SCORE = Gauge("ai_model_score", "Latest anomaly score", ["container"])
ENGINE_STATUS = Gauge("ai_engine_status", "Engine status (1=running)")

# Store historical data for model training
metrics_history = {c: [] for c in MONITORED_CONTAINERS}
MIN_SAMPLES = 10  # Minimum samples before model can predict


def query_prometheus(query: str) -> float:
    """Execute a PromQL instant query and return the first result value."""
    try:
        resp = requests.get(
            f"{PROMETHEUS_URL}/api/v1/query",
            params={"query": query},
            timeout=5
        )
        data = resp.json()
        if data["status"] == "success" and data["data"]["result"]:
            return float(data["data"]["result"][0]["value"][1])
    except Exception as e:
        logger.warning(f"Prometheus query failed: {query} -> {e}")
    return 0.0


def fetch_container_metrics(container_name: str) -> dict:
    """Fetch CPU, memory, and restart count for a container from Prometheus."""
    cpu = query_prometheus(
        f'rate(container_cpu_usage_seconds_total{{name="{container_name}"}}[1m]) * 100'
    )
    memory = query_prometheus(
        f'container_memory_usage_bytes{{name="{container_name}"}} / 1048576'
    )
    restarts = query_prometheus(
        f'{container_name.replace("-","_")}_health_status or vector(0)'
    )
    return {"cpu": cpu, "memory": memory, "restart_count": restarts}


def detect_anomalies():
    """Run IsolationForest anomaly detection on collected metrics."""
    logger.info("Starting anomaly detection scan...")
    SCANS_TOTAL.inc()

    for container in MONITORED_CONTAINERS:
        try:
            metrics = fetch_container_metrics(container)
            sample = [metrics["cpu"], metrics["memory"], metrics["restart_count"]]
            metrics_history[container].append(sample)

            # Keep last 100 samples
            if len(metrics_history[container]) > 100:
                metrics_history[container] = metrics_history[container][-100:]

            logger.info(f"[{container}] CPU={metrics['cpu']:.2f}% MEM={metrics['memory']:.2f}MB Restarts={metrics['restart_count']}")

            # Need minimum samples to train
            if len(metrics_history[container]) < MIN_SAMPLES:
                logger.info(f"[{container}] Collecting data ({len(metrics_history[container])}/{MIN_SAMPLES})")
                continue

            # Train IsolationForest
            X = np.array(metrics_history[container])
            model = IsolationForest(
                n_estimators=100,
                contamination=0.1,
                random_state=42
            )
            model.fit(X)

            # Score the latest sample
            score = model.decision_function([sample])[0]
            prediction = model.predict([sample])[0]
            MODEL_SCORE.labels(container).set(score)

            logger.info(f"[{container}] Score={score:.4f} Prediction={'NORMAL' if prediction == 1 else 'ANOMALY'}")

            if prediction == -1 or score < ANOMALY_THRESHOLD:
                logger.warning(f"ANOMALY DETECTED in {container}! Score: {score:.4f}")
                ANOMALIES_DETECTED.labels(container).inc()
                _handle_anomaly(container, metrics, score)

        except Exception as e:
            logger.error(f"Error scanning {container}: {e}")


def _handle_anomaly(container: str, metrics: dict, score: float):
    """Notify recovery engine and alert service about detected anomaly."""
    payload = {
        "container": container,
        "metrics": metrics,
        "anomaly_score": score,
        "timestamp": time.time(),
        "action": "investigate_and_recover"
    }

    # Notify recovery engine
    try:
        requests.post(f"{RECOVERY_ENGINE_URL}/recover", json=payload, timeout=5)
        logger.info(f"Recovery engine notified for {container}")
    except Exception as e:
        logger.error(f"Failed to notify recovery engine: {e}")

    # Notify alert service
    try:
        alert_payload = {
            "event": "anomaly_detected",
            "container": container,
            "message": (
                f"🚨 ANOMALY DETECTED\n"
                f"Container: {container}\n"
                f"Score: {score:.4f}\n"
                f"CPU: {metrics['cpu']:.2f}%\n"
                f"Memory: {metrics['memory']:.2f}MB\n"
                f"Action: Auto-recovery initiated"
            )
        }
        requests.post(f"{ALERT_SERVICE_URL}/alert", json=alert_payload, timeout=5)
        logger.info(f"Alert service notified for {container}")
    except Exception as e:
        logger.error(f"Failed to notify alert service: {e}")


def scanner_loop():
    """Background loop that runs anomaly detection at regular intervals."""
    ENGINE_STATUS.set(1)
    # Wait for Prometheus to start collecting data
    logger.info(f"AI Engine starting. Waiting 15s for Prometheus warm-up...")
    time.sleep(15)

    while True:
        try:
            detect_anomalies()
        except Exception as e:
            logger.error(f"Scanner loop error: {e}")
        time.sleep(SCAN_INTERVAL)


# ---------------------------------------------------------------------------
# Flask Routes
# ---------------------------------------------------------------------------
@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "ai-engine"}), 200


@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


@app.route("/status")
def status():
    history_sizes = {c: len(h) for c, h in metrics_history.items()}
    return jsonify({
        "service": "ai-engine",
        "model": "IsolationForest",
        "scan_interval": SCAN_INTERVAL,
        "monitored": MONITORED_CONTAINERS,
        "samples_collected": history_sizes
    })


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Start scanner in background thread
    scanner_thread = threading.Thread(target=scanner_loop, daemon=True)
    scanner_thread.start()
    logger.info("AI Engine starting on port 5002...")
    app.run(host="0.0.0.0", port=5002, debug=False)
