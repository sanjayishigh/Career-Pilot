import json
from pathlib import Path
from typing import List, Literal, Union
from dotenv import dotenv_values
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent


def _load_frontend_fallback() -> dict[str, str]:
    env_local = ROOT_DIR / ".env.local"
    if env_local.exists():
        raw = dotenv_values(env_local)
        return {k: str(v) for k, v in raw.items() if v is not None}
    return {}


class Settings(BaseSettings):
    PROJECT_NAME: str = "CareerPilot AI API"
    VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"

    # Host & Port configuration
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # Local frontend origins for development
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://localhost:3000",
    ]
    FRONTEND_URL: str = "http://localhost:5173"

    # Supabase
    SUPABASE_URL: str = ""
    SUPABASE_PUBLISHABLE_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_JWT_SECRET: str = ""

    # Storage backend: auto | supabase | sqlite
    STORAGE_BACKEND: Literal["auto", "supabase", "sqlite"] = "auto"
    SQLITE_DB_PATH: str = str(BACKEND_DIR / "data" / "careerpilot.db")
    LOCAL_UPLOAD_DIR: str = str(BACKEND_DIR / "data" / "uploads")

    # LLM (server-side only)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    # Embeddings
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"

    # Resume constraints
    MAX_RESUME_BYTES: int = 10 * 1024 * 1024  # 10 MB

    # Job refresh TTL
    JOB_REFRESH_TTL_HOURS: int = 12

    # Gmail OAuth2 (optional read-only integration)
    GOOGLE_OAUTH_CLIENT_ID: str = ""
    GOOGLE_OAUTH_CLIENT_SECRET: str = ""
    GOOGLE_OAUTH_REDIRECT_URI: str = "http://127.0.0.1:8000/api/v1/emails/gmail/callback"
    OAUTH_STATE_SECRET: str = "dev-oauth-state-secret-change-in-production"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        return v

    def model_post_init(self, __context: object) -> None:
        fallback = _load_frontend_fallback()
        if not self.SUPABASE_URL and fallback.get("VITE_SUPABASE_URL"):
            self.SUPABASE_URL = fallback["VITE_SUPABASE_URL"]
        if not self.SUPABASE_PUBLISHABLE_KEY and fallback.get("VITE_SUPABASE_PUBLISHABLE_KEY"):
            self.SUPABASE_PUBLISHABLE_KEY = fallback["VITE_SUPABASE_PUBLISHABLE_KEY"]
        self.SUPABASE_URL = self.SUPABASE_URL.rstrip("/")

    @property
    def is_supabase_configured(self) -> bool:
        return bool(
            self.SUPABASE_URL
            and self.SUPABASE_SERVICE_ROLE_KEY
            and "your-project-ref" not in self.SUPABASE_URL
            and "your_supabase_service_role_key" not in self.SUPABASE_SERVICE_ROLE_KEY
        )

    @property
    def active_storage_backend(self) -> Literal["supabase", "sqlite"]:
        if self.STORAGE_BACKEND == "sqlite":
            return "sqlite"
        if self.STORAGE_BACKEND == "supabase":
            return "supabase"
        return "supabase" if self.is_supabase_configured else "sqlite"

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.GEMINI_API_KEY and "your_gemini_api_key" not in self.GEMINI_API_KEY)

    @property
    def is_gmail_oauth_configured(self) -> bool:
        return bool(self.GOOGLE_OAUTH_CLIENT_ID and self.GOOGLE_OAUTH_CLIENT_SECRET)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
