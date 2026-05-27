"""
==============================================================================
Recovery Engine - Self-Healing Service
Uses Docker SDK to auto-restart anomalous/stopped containers
Mounts docker.sock for container management
==============================================================================
"""

import os
import time
import logging
import threading
import docker
import requests
from flask import Flask, jsonify, request as flask_request
from prometheus_client import Counter, Gauge, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("recovery-engine")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
ALERT_SERVICE_URL = os.environ.get("ALERT_SERVICE_URL", "http://alert-service:5004")
MONITORED_CONTAINERS = os.environ.get("MONITORED_CONTAINERS", "frontend,backend").split(",")
HEALTH_CHECK_INTERVAL = 20  # seconds

# Docker client
try:
    docker_client = docker.from_env()
    logger.info("Docker client initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize Docker client: {e}")
    docker_client = None

# Prometheus Metrics
RECOVERIES_TOTAL = Counter("recovery_actions_total", "Total recovery actions", ["container", "action"])
CONTAINER_STATUS = Gauge("recovery_container_status", "Container status (1=running)", ["container"])
ENGINE_HEALTH = Gauge("recovery_engine_health", "Engine health (1=running)")

# Recovery log
recovery_log = []


def restart_container(container_name: str, reason: str = "anomaly") -> dict:
    """Restart a specific container using Docker SDK."""
    result = {"container": container_name, "action": "restart", "success": False, "reason": reason}

    if not docker_client:
        result["error"] = "Docker client not available"
        logger.error(result["error"])
        return result

    try:
        container = docker_client.containers.get(container_name)
        old_status = container.status
        logger.info(f"Restarting container '{container_name}' (current: {old_status}, reason: {reason})")

        container.restart(timeout=10)
        time.sleep(3)

        container.reload()
        new_status = container.status
        result["success"] = True
        result["old_status"] = old_status
        result["new_status"] = new_status
        result["timestamp"] = time.time()

        RECOVERIES_TOTAL.labels(container_name, "restart").inc()
        logger.info(f"Container '{container_name}' restarted: {old_status} -> {new_status}")

        # Log recovery
        recovery_log.append(result)
        if len(recovery_log) > 50:
            recovery_log.pop(0)

        # Send recovery alert
        _send_recovery_alert(container_name, old_status, new_status, reason)

    except docker.errors.NotFound:
        result["error"] = f"Container '{container_name}' not found"
        logger.error(result["error"])
    except Exception as e:
        result["error"] = str(e)
        logger.error(f"Failed to restart '{container_name}': {e}")

    return result


def _send_recovery_alert(container: str, old: str, new: str, reason: str):
    """Send a recovery notification to the alert service."""
    try:
        payload = {
            "event": "container_recovered",
            "container": container,
            "message": (
                f"✅ CONTAINER RECOVERED\n"
                f"Container: {container}\n"
                f"Previous: {old}\n"
                f"Current: {new}\n"
                f"Reason: {reason}\n"
                f"Action: Auto-restart completed"
            )
        }
        requests.post(f"{ALERT_SERVICE_URL}/alert", json=payload, timeout=5)
    except Exception as e:
        logger.error(f"Failed to send recovery alert: {e}")


def health_monitor_loop():
    """Background loop: check monitored containers and restart stopped ones."""
    ENGINE_HEALTH.set(1)
    logger.info(f"Health monitor started. Watching: {MONITORED_CONTAINERS}")
    time.sleep(20)  # Initial delay

    while True:
        if docker_client:
            for name in MONITORED_CONTAINERS:
                try:
                    container = docker_client.containers.get(name.strip())
                    status = container.status
                    is_running = 1 if status == "running" else 0
                    CONTAINER_STATUS.labels(name).set(is_running)

                    if status != "running":
                        logger.warning(f"Container '{name}' is {status}. Initiating recovery...")
                        restart_container(name.strip(), reason=f"status={status}")
                except docker.errors.NotFound:
                    logger.warning(f"Container '{name}' not found")
                    CONTAINER_STATUS.labels(name).set(0)
                except Exception as e:
                    logger.error(f"Error checking '{name}': {e}")
        time.sleep(HEALTH_CHECK_INTERVAL)


# ---------------------------------------------------------------------------
# Flask Routes
# ---------------------------------------------------------------------------
@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "recovery-engine", "docker": docker_client is not None}), 200


@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


@app.route("/recover", methods=["POST"])
def recover():
    """API endpoint: trigger recovery for a container."""
    data = flask_request.get_json(force=True)
    container = data.get("container")
    reason = data.get("action", "api_triggered")

    if not container:
        return jsonify({"error": "container name required"}), 400

    result = restart_container(container, reason)
    status_code = 200 if result["success"] else 500
    return jsonify(result), status_code


@app.route("/log")
def get_log():
    """Return recent recovery actions."""
    return jsonify({"recovery_log": recovery_log[-20:]})


@app.route("/status")
def status():
    """Return current status of monitored containers."""
    statuses = {}
    if docker_client:
        for name in MONITORED_CONTAINERS:
            try:
                c = docker_client.containers.get(name.strip())
                statuses[name] = c.status
            except Exception:
                statuses[name] = "not_found"
    return jsonify({"monitored": statuses, "recoveries": len(recovery_log)})


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    monitor = threading.Thread(target=health_monitor_loop, daemon=True)
    monitor.start()
    logger.info("Recovery Engine starting on port 5003...")
    app.run(host="0.0.0.0", port=5003, debug=False)
