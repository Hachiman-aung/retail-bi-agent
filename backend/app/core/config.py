"""Application settings, loaded from environment variables (or a local .env file)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "demo"

    # Read-only connection used by the API. SQLite is fine for a first local run.
    database_url: str = "sqlite:///./retail.db"
    # Owner connection used ONLY by the seed script (needs CREATE/INSERT rights).
    seed_database_url: str | None = None

    cors_origins: str = "http://localhost:5173,http://localhost:8080"

    # LLM: "mock" (no key needed), "openai" or "anthropic".
    llm_provider: str = "mock"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-5-5"
    llm_timeout_seconds: float = 20.0
    llm_max_tokens: int = 500

    # Business rules / limits
    inventory_window_days: int = 30
    max_date_range_days: int = 400
    assistant_rate_limit_per_minute: int = 20

    # Synthetic data
    seed_days: int = 150
    seed_random_seed: int = 42

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
