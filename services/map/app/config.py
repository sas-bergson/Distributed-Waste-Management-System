from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Environment names match the repository .env.example."""

    redis_url: str = "redis://localhost:6379/0"
    map_cache_ttl_seconds: int = 15
    map_max_features_per_query: int = 2000
    locations_database_url: str = (
        "postgresql+asyncpg://dwms:change-me-local-dev-only@localhost:5432/dwms"
    )
    locations_db_schema: str = "locations"
    waste_locations_table: str = "waste_locations"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("locations_database_url")
    @classmethod
    def _use_async_driver(cls, value: str) -> str:
        if value.startswith("postgresql://"):
            return "postgresql+asyncpg://" + value.removeprefix("postgresql://")
        if value.startswith("postgres://"):
            return "postgresql+asyncpg://" + value.removeprefix("postgres://")
        return value

    @field_validator("map_cache_ttl_seconds")
    @classmethod
    def _ttl_non_negative(cls, value: int) -> int:
        if value < 0:
            raise ValueError("MAP_CACHE_TTL_SECONDS must be >= 0")
        return value

    @field_validator("map_max_features_per_query")
    @classmethod
    def _cap_positive(cls, value: int) -> int:
        if value < 1:
            raise ValueError("MAP_MAX_FEATURES_PER_QUERY must be >= 1")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
