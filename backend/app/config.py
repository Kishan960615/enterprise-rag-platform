from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ATLASRAG_", env_file=".env", extra="ignore", case_sensitive=False
    )

    app_name: str = "AtlasRAG"
    env: str = "development"
    api_prefix: str = "/api/v1"
    database_url: str = "postgresql+asyncpg://atlasrag:atlasrag@localhost:5432/atlasrag"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = "development-only-secret-key-change-me"
    jwt_issuer: str = "atlasrag"
    jwt_audience: str = "atlasrag-web"
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    cors_origins: list[str] = ["http://localhost:5173"]
    storage_path: Path = Path("./data/uploads")
    max_upload_bytes: int = 25 * 1024 * 1024
    embedding_provider: str = "deterministic"
    embedding_dimensions: int = 384
    llm_provider: str = "deterministic"
    openai_api_key: str | None = None
    openai_chat_model: str = "gpt-4.1-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    chunk_target_words: int = 320
    chunk_overlap_words: int = 60
    retrieval_limit: int = Field(default=8, ge=1, le=30)

    @field_validator("secret_key")
    @classmethod
    def validate_secret(cls, value: str, info: object) -> str:
        if len(value) < 32:
            raise ValueError("secret_key must contain at least 32 characters")
        return value

    def validate_production(self) -> None:
        if self.env == "production":
            if "development" in self.secret_key or "change-me" in self.secret_key:
                raise ValueError("Production cannot use a placeholder secret")
            if "*" in self.cors_origins:
                raise ValueError("Production cannot use wildcard CORS")
            if self.llm_provider == "openai" and not self.openai_api_key:
                raise ValueError("OpenAI provider requires ATLASRAG_OPENAI_API_KEY")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_production()
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    return settings
