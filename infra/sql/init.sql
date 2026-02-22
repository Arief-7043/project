CREATE TABLE IF NOT EXISTS metrics (
    id SERIAL PRIMARY KEY,
    service VARCHAR(120) NOT NULL,
    cpu DOUBLE PRECISION NOT NULL,
    memory DOUBLE PRECISION NOT NULL,
    latency_ms DOUBLE PRECISION NOT NULL,
    transactions INTEGER NOT NULL,
    z_score DOUBLE PRECISION NOT NULL,
    anomaly_score DOUBLE PRECISION NULL,
    health_score DOUBLE PRECISION NOT NULL,
    ts TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_metrics_service_ts ON metrics(service, ts DESC);

CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    service VARCHAR(120) NOT NULL,
    severity VARCHAR(16) NOT NULL,
    message TEXT NOT NULL,
    dedupe_key VARCHAR(200) NOT NULL,
    score DOUBLE PRECISION NOT NULL,
    ts TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_alerts_service_ts ON alerts(service, ts DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_dedupe ON alerts(dedupe_key);
