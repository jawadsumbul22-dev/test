from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "GlobalCommerce Enterprise Platform"
    environment: str = "development"
    secret_key: str = "local-development-secret-change-before-sharing"
    database_url: str = "sqlite:///./globalcommerce.db"
    redis_url: str = "redis://localhost:6379/0"
    prometheus_url: str = "http://localhost:9090"
    frontend_origin: str = "http://localhost:3000"
    seed_demo_data: bool = True
    access_token_minutes: int = 60
    rate_limit_per_minute: int = 120

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
