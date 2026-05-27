"""
==============================================================================
Alert Service - Telegram Notification Service
Sends alerts via Telegram Bot API for anomaly detection and recovery events
==============================================================================
"""

import os
import time
import logging
import requests
from flask import Flask, jsonify, request as flask_request
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("alert-service")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "your_bot_token_here")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "your_chat_id_here")
TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"

# Prometheus Metrics
ALERTS_SENT = Counter("alerts_sent_total", "Total alerts sent", ["event_type", "status"])

# Alert history
alert_history = []


def send_telegram_message(message: str) -> bool:
    """Send a message via Telegram Bot API."""
    if TELEGRAM_BOT_TOKEN == "your_bot_token_here":
        logger.warning("Telegram bot token not configured. Alert logged locally only.")
        logger.info(f"[LOCAL ALERT] {message}")
        ALERTS_SENT.labels("telegram", "skipped").inc()
        return False

    try:
        payload = {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "HTML"
        }
        resp = requests.post(TELEGRAM_API_URL, json=payload, timeout=10)

        if resp.status_code == 200:
            logger.info("Telegram alert sent successfully")
            ALERTS_SENT.labels("telegram", "success").inc()
            return True
        else:
            logger.error(f"Telegram API error: {resp.status_code} {resp.text}")
            ALERTS_SENT.labels("telegram", "failed").inc()
            return False

    except Exception as e:
        logger.error(f"Failed to send Telegram message: {e}")
        ALERTS_SENT.labels("telegram", "error").inc()
        return False


# ---------------------------------------------------------------------------
# Flask Routes
# ---------------------------------------------------------------------------
@app.route("/health")
def health():
    return jsonify({
        "status": "healthy",
        "service": "alert-service",
        "telegram_configured": TELEGRAM_BOT_TOKEN != "your_bot_token_here"
    }), 200


@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


@app.route("/alert", methods=["POST"])
def receive_alert():
    """Receive an alert and forward it to Telegram."""
    data = flask_request.get_json(force=True)
    event = data.get("event", "unknown")
    container = data.get("container", "unknown")
    message = data.get("message", "No message provided")

    # Build formatted message
    header = "🛡️ <b>Self-Healing Docker Infrastructure</b>\n"
    timestamp = f"⏰ {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}\n"
    full_message = f"{header}{timestamp}\n{message}"

    # Store in history
    entry = {
        "event": event,
        "container": container,
        "message": message,
        "timestamp": time.time(),
        "telegram_sent": False
    }

    # Send to Telegram
    sent = send_telegram_message(full_message)
    entry["telegram_sent"] = sent
    alert_history.append(entry)

    # Keep last 100 alerts
    if len(alert_history) > 100:
        alert_history.pop(0)

    return jsonify({"status": "received", "telegram_sent": sent}), 200


@app.route("/history")
def history():
    """Return recent alert history."""
    return jsonify({"alerts": alert_history[-20:]})


@app.route("/test")
def test_alert():
    """Send a test alert to verify Telegram integration."""
    message = (
        "🧪 <b>TEST ALERT</b>\n"
        "Self-Healing Docker Infrastructure\n"
        "Telegram integration is working correctly!"
    )
    sent = send_telegram_message(message)
    return jsonify({"test": "sent" if sent else "skipped", "configured": TELEGRAM_BOT_TOKEN != "your_bot_token_here"})


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    logger.info("Alert Service starting on port 5004...")
    configured = "YES" if TELEGRAM_BOT_TOKEN != "your_bot_token_here" else "NO (using local logging)"
    logger.info(f"Telegram configured: {configured}")
    app.run(host="0.0.0.0", port=5004, debug=False)
