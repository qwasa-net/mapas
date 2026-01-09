from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    debug: bool = False
    debug_sql: bool = False
    api_prefix: str = "/api"
    media_base: str = "media/"
    serve_static: str | None = None
    database_url: str = "sqlite+aiosqlite:///./mapas.sqlite"

    listen_host: str = "127.0.0.1"
    listen_port: int = 8000
    workers: int = 1

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="MAPAS_",
        extra="ignore",
        case_sensitive=False,
    )


settings = Settings()


def get(key: str, default: Any = None) -> Any:  # noqa
    return getattr(settings, key, default)
