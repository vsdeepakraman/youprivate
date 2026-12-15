from dataclasses import dataclass
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_env: str
    mock_mode: bool
    database_path: str
    secret_key: str
    cors_origin: str
    seed_parent_pin: str
    play_token_ttl_seconds: int
    youtube_cache_ttl_seconds: int
    llm_confidence_threshold: float
    llm_timeout_seconds: float
    youtube_api_key: str
    youtube_backup_api_key: str
    llm_provider: str
    llm_api_key: str
    llm_model: str


def get_settings() -> Settings:
    default_db = str(ROOT_DIR / "backend" / "aegis.db")
    raw_db = os.getenv("DATABASE_PATH", default_db)
    db_path = raw_db if os.path.isabs(raw_db) else str(ROOT_DIR / raw_db)
    return Settings(
        app_env=os.getenv("APP_ENV", "development"),
        mock_mode=_parse_bool(os.getenv("MOCK_MODE"), default=True),
        database_path=db_path,
        secret_key=os.getenv("SECRET_KEY", "dev-insecure-secret-change-in-env"),
        cors_origin=os.getenv("CORS_ORIGIN", "http://localhost:5173"),
        seed_parent_pin=os.getenv("SEED_PARENT_PIN", "1234"),
        play_token_ttl_seconds=int(os.getenv("PLAY_TOKEN_TTL_SECONDS", "300")),
        youtube_cache_ttl_seconds=int(os.getenv("YOUTUBE_CACHE_TTL_SECONDS", "3600")),
        llm_confidence_threshold=float(os.getenv("LLM_CONFIDENCE_THRESHOLD", "0.70")),
        llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "10")),
        youtube_api_key=os.getenv("YOUTUBE_API_KEY", ""),
        youtube_backup_api_key=os.getenv("YOUTUBE_BACKUP_API_KEY", ""),
        llm_provider=os.getenv("LLM_PROVIDER", "openai"),
        llm_api_key=os.getenv("LLM_API_KEY", ""),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
    )
