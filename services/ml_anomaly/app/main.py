import asyncio
from collections import deque

import numpy as np
import redis.asyncio as redis
from fastapi import FastAPI
from sklearn.ensemble import IsolationForest
from sklearn.metrics import precision_score, recall_score

from shared.config import get_settings
from shared.contracts import ProcessedMetric
from shared.logging import configure_logging

settings = get_settings()
configure_logging('ml-anomaly', settings.log_level)

app = FastAPI(title='ML Anomaly Service')

model = IsolationForest(contamination=0.08, random_state=42)
feature_buffer: deque[list[float]] = deque(maxlen=500)
trained = False
metrics_state = {'precision': 0.0, 'recall': 0.0}


@app.get('/health')
async def health() -> dict[str, str]:
    return {'status': 'ok', 'service': 'ml-anomaly'}


@app.get('/model/metrics')
async def model_metrics() -> dict[str, float | str]:
    return {
        'precision': metrics_state['precision'],
        'recall': metrics_state['recall'],
        'status': 'trained' if trained else 'cold-start',
        'explainability': 'Anomaly score combines isolation depth with stream z-score for final alerting.',
    }


@app.post('/model/retrain')
async def retrain() -> dict[str, str]:
    await train_model()
    return {'status': 'retrained'}


async def train_model() -> None:
    global trained
    if len(feature_buffer) < 32:
        return

    X = np.asarray(feature_buffer)
    model.fit(X)
    preds = (model.predict(X) == -1).astype(int)
    # Proxy labels: high latency and z-score are considered positive anomalies.
    labels = ((X[:, 0] > 350) | (X[:, 2] > settings.zscore_threshold)).astype(int)
    metrics_state['precision'] = float(precision_score(labels, preds, zero_division=0))
    metrics_state['recall'] = float(recall_score(labels, preds, zero_division=0))
    trained = True


async def consume_processed_stream() -> None:
    redis_client = redis.from_url(settings.redis_url, decode_responses=True)
    last_id = '0-0'

    while True:
        messages = await redis_client.xread({'metrics.processed': last_id}, block=1000, count=200)
        if not messages:
            continue

        for _, data in messages:
            for message_id, message in data:
                last_id = message_id
                processed = ProcessedMetric.model_validate_json(message['payload'])
                features = [processed.metric.latency_ms, processed.metric.cpu, processed.z_score, processed.health_score]
                feature_buffer.append(features)

                if len(feature_buffer) % 100 == 0:
                    await train_model()

                score = 0.0
                if trained:
                    score = float(-model.score_samples(np.asarray([features]))[0])

                processed.anomaly_score = score
                await redis_client.xadd('metrics.scored', {'payload': processed.model_dump_json()})


@app.on_event('startup')
async def startup() -> None:
    asyncio.create_task(consume_processed_stream())
