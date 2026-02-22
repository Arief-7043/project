import asyncio
from datetime import datetime, timedelta, timezone

import redis.asyncio as redis
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from shared.config import get_settings
from shared.contracts import AlertEvent, ProcessedMetric, Severity
from shared.database import AlertRecord
from shared.logging import configure_logging

settings = get_settings()
configure_logging('alerting', settings.log_level)

app = FastAPI(title='Alerting Service')

rate_limiter: dict[str, datetime] = {}


@app.get('/health')
async def health() -> dict[str, str]:
    return {'status': 'ok', 'service': 'alerting'}


def classify_severity(metric: ProcessedMetric) -> Severity:
    combined = abs(metric.z_score) + (metric.anomaly_score or 0)
    if combined >= settings.critical_threshold:
        return Severity.CRITICAL
    if combined >= settings.warning_threshold:
        return Severity.WARNING
    return Severity.INFO


async def consume_scored_stream() -> None:
    redis_client = redis.from_url(settings.redis_url, decode_responses=True)
    engine = create_engine(settings.postgres_dsn)
    last_id = '0-0'

    while True:
        messages = await redis_client.xread({'metrics.scored': last_id}, block=1000, count=200)
        if not messages:
            continue

        with Session(engine) as session:
            for _, data in messages:
                for message_id, message in data:
                    last_id = message_id
                    scored = ProcessedMetric.model_validate_json(message['payload'])
                    severity = classify_severity(scored)
                    if severity == Severity.INFO:
                        continue

                    dedupe_key = f"{scored.metric.service}:{severity.value}"
                    now = datetime.now(tz=timezone.utc)
                    if dedupe_key in rate_limiter and now - rate_limiter[dedupe_key] < timedelta(seconds=30):
                        continue
                    rate_limiter[dedupe_key] = now

                    alert = AlertEvent(
                        service=scored.metric.service,
                        severity=severity,
                        message=f"{severity.value}: latency={scored.metric.latency_ms:.2f}ms z={scored.z_score:.2f}",
                        dedupe_key=dedupe_key,
                        score=abs(scored.z_score) + (scored.anomaly_score or 0),
                    )
                    await redis_client.xadd('alerts.active', {'payload': alert.model_dump_json()})
                    session.add(
                        AlertRecord(
                            service=alert.service,
                            severity=alert.severity.value,
                            message=alert.message,
                            dedupe_key=alert.dedupe_key,
                            score=alert.score,
                            ts=alert.ts,
                        )
                    )
            session.commit()


@app.on_event('startup')
async def startup() -> None:
    asyncio.create_task(consume_scored_stream())
