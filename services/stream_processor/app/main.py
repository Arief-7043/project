import asyncio
import statistics
from collections import defaultdict, deque

import redis.asyncio as redis
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from shared.config import get_settings
from shared.contracts import MetricEvent, ProcessedMetric
from shared.database import MetricRecord
from shared.logging import configure_logging

settings = get_settings()
configure_logging('stream-processor', settings.log_level)

WINDOW_SIZE = 50


class ZScoreProcessor:
    def __init__(self) -> None:
        self.latency_windows: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=WINDOW_SIZE))

    def transform(self, metric: MetricEvent) -> ProcessedMetric:
        window = self.latency_windows[metric.service]
        values = list(window) if window else [metric.latency_ms]
        mean = statistics.fmean(values)
        stdev = statistics.pstdev(values) if len(values) > 1 else 1.0
        z_score = (metric.latency_ms - mean) / (stdev or 1.0)
        window.append(metric.latency_ms)

        health_drop = min(max(abs(z_score) * 12, 0), 80)
        resource_penalty = ((metric.cpu + metric.memory) / 2) * 0.2
        health_score = max(settings.health_score_floor, 100 - health_drop - resource_penalty)

        return ProcessedMetric(metric=metric, z_score=z_score, health_score=round(health_score, 2))


async def run() -> None:
    redis_client = redis.from_url(settings.redis_url, decode_responses=True)
    engine = create_engine(settings.postgres_dsn)
    processor = ZScoreProcessor()
    last_id = '0-0'

    while True:
        result = await redis_client.xread({'metrics.raw': last_id}, block=1000, count=200)
        if not result:
            continue

        with Session(engine) as session:
            for _, stream_data in result:
                for message_id, message in stream_data:
                    last_id = message_id
                    metric = MetricEvent.model_validate_json(message['payload'])
                    processed = processor.transform(metric)
                    await redis_client.xadd('metrics.processed', {'payload': processed.model_dump_json()})
                    session.add(
                        MetricRecord(
                            service=metric.service,
                            cpu=metric.cpu,
                            memory=metric.memory,
                            latency_ms=metric.latency_ms,
                            transactions=metric.transactions,
                            z_score=processed.z_score,
                            anomaly_score=None,
                            health_score=processed.health_score,
                            ts=metric.ts,
                        )
                    )
            session.commit()


if __name__ == '__main__':
    asyncio.run(run())
