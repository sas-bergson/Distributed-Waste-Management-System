from functools import lru_cache

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables (names are case-insensitive)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Set by docker-compose (Feature 1). LOCATIONS_* are the names in .env.example.
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/dwms",
        validation_alias=AliasChoices("DATABASE_URL", "LOCATIONS_DATABASE_URL"),
    )
    # .env.example: services own a schema each and never query each other's
    db_schema: str = Field(
        default="locations",
        validation_alias=AliasChoices("DB_SCHEMA", "LOCATIONS_DB_SCHEMA"),
    )

    # Token verification, ADR-0001. Set AUTH_JWKS_URL in the cluster,
    # AUTH_PUBLIC_KEY (PEM) for local development and tests.
    auth_jwks_url: str | None = None
    auth_public_key: str | None = None
    jwks_cache_seconds: int = 3600
    jwt_issuer: str = "dwms-auth-service"
    jwt_audience: str = "dwms-microservices"
    jwt_leeway_seconds: int = 30

    # Feature 20 (Idempotency-Key on POST /reports)
    idempotency_ttl_seconds: int = Field(default=86_400, ge=60, le=2_592_000)
    # Offline-sync clients must send a key; refuse keyless creates when this is on
    idempotency_required: bool = False
    # How long a retry waits for the first attempt to finish before answering 409
    idempotency_lock_timeout_ms: int = Field(default=5_000, ge=100, le=60_000)

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        """.env.example and the compose file write postgresql+asyncpg://; this service is sync."""
        scheme, separator, rest = url.partition("://")
        if separator and scheme.split("+")[0] in ("postgresql", "postgres"):
            return f"postgresql+psycopg://{rest}"
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
