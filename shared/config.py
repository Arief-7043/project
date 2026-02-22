from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment configuration shared by every microservice."""

    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

    service_name: str = Field(default='observability-service')
    environment: str = Field(default='development')
    log_level: str = Field(default='INFO')

    postgres_dsn: str = Field(default='postgresql+psycopg://obs_user:obs_pass@postgres:5432/observability')
    redis_url: str = Field(default='redis://redis:6379/0')

    jwt_secret: str = Field(default='change_me')
    jwt_algorithm: str = Field(default='HS256')
    access_token_expiry_minutes: int = Field(default=60)

    zscore_threshold: float = Field(default=2.5)
    warning_threshold: float = Field(default=2.5)
    critical_threshold: float = Field(default=3.5)
    health_score_floor: float = Field(default=20.0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
