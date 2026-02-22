from shared.config import Settings
from shared.contracts import MetricEvent, ProcessedMetric
from shared.security import create_access_token, decode_access_token
from services.alerting.app.main import classify_severity


def test_jwt_roundtrip() -> None:
    settings = Settings(jwt_secret='secret')
    token = create_access_token('alice', 'admin', settings)
    payload = decode_access_token(token, settings)
    assert payload['sub'] == 'alice'
    assert payload['role'] == 'admin'


def test_severity_classification() -> None:
    metric = MetricEvent(service='payments', cpu=90, memory=80, latency_ms=800, transactions=10)
    processed = ProcessedMetric(metric=metric, z_score=4.0, anomaly_score=0.5, health_score=40)
    assert classify_severity(processed).value == 'CRITICAL'
