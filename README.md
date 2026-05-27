# 🛡️ AI-Enhanced Self-Healing Docker Infrastructure

> Automated monitoring, anomaly detection, and self-recovery for containerized microservices.

![Python](https://img.shields.io/badge/Python-3.11-blue)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)
![Prometheus](https://img.shields.io/badge/Prometheus-Monitoring-E6522C)
![Grafana](https://img.shields.io/badge/Grafana-Dashboards-F46800)
![scikit-learn](https://img.shields.io/badge/scikit--learn-IsolationForest-F7931E)

---

## 📋 Overview

This project implements a **production-grade self-healing Docker infrastructure** that automatically detects anomalies in running containers and recovers them without human intervention.

### Key Components

| Service | Port | Description |
|---------|------|-------------|
| **Frontend** | 5001 | Flask web dashboard showing system status |
| **Backend** | 5000 | Flask REST API with health & metrics endpoints |
| **AI Engine** | 5002 | IsolationForest anomaly detection on container metrics |
| **Recovery Engine** | 5003 | Docker SDK-based auto-restart for failed containers |
| **Alert Service** | 5004 | Telegram notifications for anomalies & recoveries |
| **Prometheus** | 9090 | Metrics collection and storage |
| **Grafana** | 3000 | Pre-configured monitoring dashboards |
| **cAdvisor** | 8080 | Container resource usage metrics |

---

## 🏗️ Architecture

```
┌──────────────┐     ┌──────────────┐
│   Frontend   │────▶│   Backend    │
│  (Flask:5001)│     │ (Flask:5000) │
└──────┬───────┘     └──────┬───────┘
       │                    │
       ▼                    ▼
┌──────────────┐     ┌──────────────┐
│   cAdvisor   │────▶│  Prometheus  │
│   (:8080)    │     │   (:9090)    │
└──────────────┘     └──────┬───────┘
                            │
                   ┌────────┼────────┐
                   ▼        ▼        ▼
            ┌──────────┐ ┌────────┐ ┌──────────┐
            │ AI Engine│ │Grafana │ │  Alerts  │
            │ (:5002)  │ │(:3000) │ │ (:5004)  │
            └────┬─────┘ └────────┘ └──────────┘
                 │                        ▲
                 ▼                        │
            ┌──────────┐                  │
            │ Recovery │──────────────────┘
            │ (:5003)  │
            └──────────┘
```

### How It Works

1. **cAdvisor** collects container-level CPU, memory, and network metrics
2. **Prometheus** scrapes and stores all metrics every 10-15 seconds
3. **AI Engine** fetches metrics from Prometheus every 30s, trains an **IsolationForest** model, and scores containers for anomalies
4. On anomaly detection, the **Recovery Engine** auto-restarts the affected container via Docker SDK
5. **Telegram Alerts** notify operators of both anomalies and successful recoveries
6. **Grafana** provides real-time visualization with pre-configured dashboards

---

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose installed
- (Optional) Telegram Bot Token & Chat ID for alerts

### Launch

```bash
# Clone the repository
git clone <repo-url>
cd self-healing-docker

# (Optional) Set Telegram credentials
export TELEGRAM_BOT_TOKEN=your_bot_token
export TELEGRAM_CHAT_ID=your_chat_id

# Build and launch the entire stack
docker-compose up --build
```

### Access Services

| Service | URL |
|---------|-----|
| Frontend Dashboard | http://localhost:5001 |
| Backend API | http://localhost:5000 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 (admin/admin123) |
| cAdvisor | http://localhost:8080 |

---

## 📁 Project Structure

```
self-healing-docker/
├── docker-compose.yml              # Main orchestration file
├── Jenkinsfile                     # Jenkins CI/CD pipeline
├── .github/workflows/ci.yml       # GitHub Actions CI
├── prometheus/prometheus.yml       # Prometheus scrape config
├── grafana/
│   ├── dashboards/dashboard.json   # Pre-built Grafana dashboard
│   └── provisioning/               # Auto-provision datasources & dashboards
├── services/
│   ├── frontend/                   # Flask dashboard (port 5001)
│   ├── backend/                    # Flask API (port 5000)
│   ├── ai-engine/                  # IsolationForest anomaly detection
│   ├── recovery-engine/            # Docker SDK auto-recovery
│   └── alerts/                     # Telegram notification service
├── monitoring/prometheus/          # Monitoring config (mirror)
├── info.txt                        # Project information
├── instructions.txt                # Step-by-step run instructions
└── README.md                       # This file
```

---

## 🤖 AI Engine Details

- **Algorithm**: Isolation Forest (scikit-learn)
- **Features**: CPU usage %, Memory usage (MB), Restart count
- **Training**: Online learning with rolling window of last 100 samples
- **Scan Interval**: Every 30 seconds (configurable via `SCAN_INTERVAL`)
- **Contamination**: 10% (configurable)
- **Minimum Samples**: 10 data points before predictions begin

---

## 🔧 Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | — | Telegram bot API token |
| `TELEGRAM_CHAT_ID` | — | Telegram chat/group ID |
| `SCAN_INTERVAL` | 30 | AI scan interval (seconds) |
| `ANOMALY_THRESHOLD` | -0.3 | IsolationForest score threshold |
| `MONITORED_CONTAINERS` | frontend,backend | Comma-separated container names |

### Grafana

- **Default login**: admin / admin123
- Dashboard auto-provisions on startup
- Prometheus datasource pre-configured

---

## 🧪 Testing

```bash
# Test backend health
curl http://localhost:5000/health

# Test frontend health
curl http://localhost:5001/health

# Test Telegram alerts
curl http://localhost:5004/test

# View AI engine status
curl http://localhost:5002/status

# View recovery log
curl http://localhost:5003/log
```

---

## 📊 CI/CD

### Jenkins
The `Jenkinsfile` includes stages for: Checkout → Lint → Build → Unit Test → Integration Test → Security Scan → Deploy.

### GitHub Actions
The `.github/workflows/ci.yml` runs on push/PR to main with: Lint → Build → Integration Tests → Security Scan.

---

## 📝 License

MIT License — free for educational and production use.

---

## 👤 Author

Built as a demonstration of AI-powered DevOps infrastructure with automated monitoring, anomaly detection, and self-healing capabilities.
