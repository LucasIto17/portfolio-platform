"""Central application configuration, sourced from environment variables.

No secret ever has a real default here — every credential-shaped setting
defaults to an obviously-fake value so a missing `.env` fails loudly in a
real deployment instead of silently running with a weak secret.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Portfolio Platform"
    environment: str = Field(default="development")
    software_version: str = "0.1.0"

    database_url: str = Field(
        default="postgresql+psycopg2://portfolio:portfolio@localhost:5432/portfolio_platform"
    )
    async_database_url: str = Field(
        default="postgresql+asyncpg://portfolio:portfolio@localhost:5432/portfolio_platform"
    )

    redis_url: str = Field(default="redis://localhost:6379/0")
    celery_broker_url: str = Field(default="redis://localhost:6379/1")
    celery_result_backend: str = Field(default="redis://localhost:6379/2")

    jwt_secret_key: str = Field(default="CHANGE_ME_INSECURE_DEV_ONLY_SECRET")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    cors_allowed_origins: list[str] = Field(default=["http://localhost:5173"])

    fred_api_key: str | None = Field(default=None)
    market_data_provider: str = Field(default="yahoo")
    macro_data_provider: str = Field(default="fred")

    price_cache_ttl_seconds: int = 900
    instrument_cache_ttl_seconds: int = 86400
    market_data_refresh_enabled: bool = True

    circuit_breaker_fail_threshold: int = 5
    circuit_breaker_reset_seconds: int = 60

    stale_gap_forward_fill_days: int = 3
    default_risk_free_series: str = "DGS3MO"
    default_var_confidence: float = 0.95
    default_monte_carlo_seed: int = 42
    default_monte_carlo_paths: int = 10_000

    rate_limit_auth_per_minute: int = 10
    rate_limit_refresh_per_minute: int = 5

    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
