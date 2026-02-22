from datetime import datetime, timedelta

import redis.asyncio as redis
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import create_engine, text

from shared.config import Settings, get_settings
from shared.logging import configure_logging
from shared.security import create_access_token, decode_access_token

settings = get_settings()
configure_logging('api-gateway', settings.log_level)
engine = create_engine(settings.postgres_dsn)
security = HTTPBearer()

app = FastAPI(title='Observability API Gateway')
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['*'], allow_headers=['*'])


def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(security),
    cfg: Settings = Depends(get_settings),
) -> dict[str, str]:
    try:
        return decode_access_token(creds.credentials, cfg)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid token') from exc


def require_role(role: str):
    def _role_guard(user: dict[str, str] = Depends(get_current_user)) -> dict[str, str]:
        if user.get('role') not in [role, 'admin']:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='Forbidden')
        return user

    return _role_guard


@app.get('/health')
async def health() -> dict[str, str]:
    return {'status': 'ok', 'service': 'api-gateway'}


@app.post('/auth/token')
async def token(username: str, role: str = 'viewer') -> dict[str, str]:
    normalized_role = role.lower()
    if normalized_role not in {'admin', 'viewer'}:
        raise HTTPException(status_code=400, detail='Role must be admin or viewer')
    return {'access_token': create_access_token(username, normalized_role, settings)}


@app.get('/dashboard/kpis')
async def kpis(_: dict[str, str] = Depends(require_role('viewer'))) -> dict:
    with engine.connect() as conn:
        metrics = conn.execute(
            text(
                """
                SELECT COUNT(*) AS total_points,
                       ROUND(AVG(latency_ms)::numeric, 2) AS avg_latency,
                       ROUND(AVG(cpu)::numeric, 2) AS avg_cpu,
                       ROUND(AVG(health_score)::numeric, 2) AS avg_health
                FROM metrics
                WHERE ts > :since
                """
            ),
            {'since': datetime.utcnow() - timedelta(minutes=15)},
        ).mappings().one()
        alerts = conn.execute(
            text('SELECT severity, COUNT(*) AS count FROM alerts WHERE ts > :since GROUP BY severity'),
            {'since': datetime.utcnow() - timedelta(minutes=15)},
        ).mappings().all()

    return {'metrics': dict(metrics), 'alerts': [dict(a) for a in alerts]}


@app.get('/dashboard/timeseries')
async def timeseries(service: str = 'payments', _: dict[str, str] = Depends(require_role('viewer'))) -> dict:
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT ts, latency_ms, cpu, memory, health_score
                FROM metrics WHERE service = :service
                ORDER BY ts DESC LIMIT 150
                """
            ),
            {'service': service},
        ).mappings().all()
    return {'service': service, 'points': [dict(r) for r in rows][::-1]}


@app.get('/dashboard/alerts')
async def active_alerts(_: dict[str, str] = Depends(require_role('viewer'))) -> dict:
    with engine.connect() as conn:
        rows = conn.execute(
            text('SELECT service, severity, message, score, ts FROM alerts ORDER BY ts DESC LIMIT 50')
        ).mappings().all()
    return {'alerts': [dict(r) for r in rows]}


@app.get('/stream/logs')
async def stream_logs(_: dict[str, str] = Depends(require_role('viewer'))) -> dict:
    redis_client = redis.from_url(settings.redis_url, decode_responses=True)
    entries = await redis_client.xrevrange('alerts.active', count=20)
    await redis_client.aclose()
    logs = [item[1]['payload'] for item in entries]
    return {'logs': logs}


@app.get('/')
async def dashboard() -> FileResponse:
    return FileResponse('/app/frontend/index.html')
