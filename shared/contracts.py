from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Severity(str, Enum):
    INFO = 'INFO'
    WARNING = 'WARNING'
    CRITICAL = 'CRITICAL'


class MetricEvent(BaseModel):
    service: str = Field(..., examples=['payments-service'])
    cpu: float = Field(..., ge=0, le=100)
    memory: float = Field(..., ge=0, le=100)
    latency_ms: float = Field(..., ge=0)
    transactions: int = Field(..., ge=0)
    ts: datetime = Field(default_factory=datetime.utcnow)


class ProcessedMetric(BaseModel):
    metric: MetricEvent
    z_score: float
    anomaly_score: Optional[float] = None
    health_score: float


class AlertEvent(BaseModel):
    service: str
    severity: Severity
    message: str
    dedupe_key: str
    score: float
    ts: datetime = Field(default_factory=datetime.utcnow)
