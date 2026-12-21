from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "dwms-geo-store"
    app_env: str = "development"
    port: int = 8001

    database_url: str = "postgresql+asyncpg://dwms:dwms_secret_change_me@localhost:5432/dwms_geo"
    redis_url: str = "redis://localhost:6379/0"
    cache_ttl_seconds: int = 300

    proximity_match_meters: float = 8.0
    stale_threshold_days: int = 7

    # Rate Limiting Rules
    rate_limit_reports_max: int = 10
    rate_limit_reports_window_seconds: int = 3600
    rate_limit_daily_discoveries_max: int = 2


settings = Settings()
