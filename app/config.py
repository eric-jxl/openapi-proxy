from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False)

    app_name: str = "OpenAPI Proxy Tool"
    app_version: str = "1.0.0"

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/openapi_proxy"
    upstream_base_url: str = "https://api.openai.com"
    upstream_api_key: str | None = None
    upstream_timeout_seconds: int = 120


settings = Settings()
