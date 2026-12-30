from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # AI Providers (user supplies keys later in .env)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    openrouter_api_key: str = ""
    openrouter_model: str = "deepseek/deepseek-chat-v3-0324:free"

    # Optional Upstash Redis cache
    upstash_redis_rest_url: str = ""
    upstash_redis_rest_token: str = ""

    # Runtime settings
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_ai_retries: int = 2
    request_timeout_sec: int = 30
    total_ai_budget_sec: int = 45
    sqlite_cache_path: str = "./data/math_cache.db"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_cache_path(self) -> Path:
        p = Path(self.sqlite_cache_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def configured_providers(self) -> list[dict[str, object]]:
        return [
            {
                "id": "gemini",
                "name": "Google AI Studio (Gemini)",
                "model": self.gemini_model,
                "configured": bool(self.gemini_api_key.strip()),
                "supports_vision": True,
                "priority": 1,
            },
            {
                "id": "groq",
                "name": "Groq Cloud (Free Tier)",
                "model": self.groq_model,
                "configured": bool(self.groq_api_key.strip()),
                "supports_vision": False,
                "priority": 2,
            },
            {
                "id": "openrouter",
                "name": "OpenRouter (:free)",
                "model": self.openrouter_model,
                "configured": bool(self.openrouter_api_key.strip()),
                "supports_vision": False,
                "priority": 3,
            },
        ]

    @property
    def has_any_ai_provider(self) -> bool:
        return any(
            [
                self.gemini_api_key.strip(),
                self.groq_api_key.strip(),
                self.openrouter_api_key.strip(),
            ]
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
