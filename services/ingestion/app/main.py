import asyncio
import json
import random
from contextlib import asynccontextmanager

import redis.asyncio as redis
from fastapi import FastAPI

from shared.config import get_settings
from shared.contracts import MetricEvent
from shared.logging import configure_logging

settings = get_settings()
configure_logging('ingestion', settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = redis.from_url(settings.redis_url, decode_responses=True)
    app.state.sim_task = asyncio.create_task(simulate_metrics(app.state.redis))
    yield
    app.state.sim_task.cancel()
    await app.state.redis.aclose()


app = FastAPI(title='Ingestion Service', lifespan=lifespan)


@app.get('/health')
async def health() -> dict[str, str]:
    return {'status': 'ok', 'service': 'ingestion'}


@app.post('/ingest')
async def ingest_metric(event: MetricEvent) -> dict[str, str]:
    await app.state.redis.xadd('metrics.raw', {'payload': event.model_dump_json()})
    return {'status': 'queued'}


async def simulate_metrics(redis_client: redis.Redis) -> None:
    services = ['payments', 'checkout', 'search', 'auth']
    while True:
        for svc in services:
            payload = MetricEvent(
                service=svc,
                cpu=min(max(random.gauss(55, 18), 0), 100),
                memory=min(max(random.gauss(65, 15), 0), 100),
                latency_ms=max(random.gauss(180, 90), 10),
                transactions=max(int(random.gauss(120, 40)), 0),
            )
            if random.random() < 0.08:
                payload.latency_ms *= random.uniform(2.0, 4.5)
                payload.cpu = min(100, payload.cpu + random.uniform(20, 40))
            await redis_client.xadd('metrics.raw', {'payload': payload.model_dump_json()})
        await asyncio.sleep(1)
