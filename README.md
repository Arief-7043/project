# Real-Time Observability and Intelligent Alerting Platform

Production-style microservices platform inspired by Datadog/Grafana/CloudWatch patterns.

## 1) System Architecture (Text Diagram)

```text
 [Metric Sources / Agents]
            |
            v
   +------------------+
   | Ingestion Service |---(Redis Streams: metrics.raw)--+
   +------------------+                                  |
                                                         v
                                                +-------------------+
                                                | Stream Processor  |
                                                | Z-score + Health  |
                                                +-------------------+
                                                         |
                                  (Redis Streams: metrics.processed)
                                                         |
                                                         v
                                                +-------------------+
                                                | ML Anomaly Svc    |
                                                | Isolation Forest  |
                                                +-------------------+
                                                         |
                                   (Redis Streams: metrics.scored)
                                                         |
                                                         v
                                                +-------------------+
                                                | Alerting Service  |
                                                | Dedup + Rate Limit|
                                                +-------------------+
                                                         |
                                       (Redis Streams: alerts.active)
                                                         |
                                                         v
 +--------------------+       +----------------+       +----------------+
 | API Gateway (JWT + |<----->| PostgreSQL     |<----->| Redis Cache    |
 | RBAC + Dashboard)  |       | metrics/alerts |       | streams/cache  |
 +--------------------+       +----------------+       +----------------+
```

## 2) Components

- **API Gateway (FastAPI):** auth, RBAC, dashboard APIs, log stream endpoint.
- **Ingestion Service:** receives metrics and generates synthetic high-frequency traffic (1s cadence).
- **Stream Processor:** computes statistical anomaly signal (Z-score) + health score (0-100).
- **ML Service:** maintains Isolation Forest model, trains/retrains, publishes anomaly scores.
- **Alerting Service:** severity classification (INFO/WARNING/CRITICAL), deduplication, and rate limiting.
- **Data Stores:** PostgreSQL for persistence, Redis for event streams and short-lived stream reads.

## 3) Security & Production

- JWT access tokens.
- RBAC roles: `admin`, `viewer`.
- Environment-based config (`pydantic-settings`).
- Structured JSON logging.
- Health endpoints (`/health`) for every service.
- Fully dockerized and orchestrated with `docker-compose`.

## 4) Database Schema

- `metrics`
  - `service`, `cpu`, `memory`, `latency_ms`, `transactions`
  - `z_score`, `anomaly_score`, `health_score`, `ts`
- `alerts`
  - `service`, `severity`, `message`, `dedupe_key`, `score`, `ts`

DDL is in `infra/sql/init.sql`.

## 5) Local Run

```bash
docker compose up --build
```

### Primary Endpoints

- API Gateway: `http://localhost:8000`
- Ingestion: `http://localhost:8001`
- ML service health/metrics: `http://localhost:8003/health`, `http://localhost:8003/model/metrics`
- Alerting: `http://localhost:8004/health`

### Auth quickstart

```bash
curl -X POST "http://localhost:8000/auth/token?username=admin&role=admin"
```

Use returned bearer token to call:
- `/dashboard/kpis`
- `/dashboard/timeseries`
- `/dashboard/alerts`
- `/stream/logs`

## 6) ML Design Notes

Feature vector: `[latency_ms, cpu, z_score, health_score]`.

- Statistical detector: Z-score over rolling service-specific latency windows.
- ML detector: Isolation Forest on stream features.
- Final anomaly evidence: `abs(z_score) + anomaly_score`.

`/model/metrics` exposes Precision/Recall based on proxy labels (high-latency/high-z events).
`/model/retrain` supports operational retraining.

## 7) 3-Minute Demo Script

1. **00:00-00:30** — Start stack with Docker Compose, show service health endpoints.
2. **00:30-01:00** — Generate token (admin/viewer), call KPI endpoint.
3. **01:00-01:40** — Open dashboard and show live time-series updating every 2s.
4. **01:40-02:10** — Explain anomaly pipeline: raw → z-score → ML score → alerts.
5. **02:10-02:40** — Trigger synthetic anomaly by posting high latency metric to ingestion.
6. **02:40-03:00** — Show alert panel update, dedup/rate-limiting behavior, and ML precision/recall endpoint.

## 8) Resume-Ready Summary

Built a **production-grade, microservices observability platform** with FastAPI, Redis Streams, PostgreSQL, and Isolation Forest-based anomaly detection. Implemented real-time metric ingestion (1s cadence), stream processing (Z-score + health scoring), enterprise alerting (severity, dedup, rate limiting), JWT/RBAC-secured API gateway, and a dark-theme operational dashboard with KPI cards, time-series analysis, anomaly heatmap, incident timeline, live logs, and service topology visualization.
