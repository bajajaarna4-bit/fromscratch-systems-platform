import os
from functools import lru_cache
from pathlib import Path
from typing import List, Literal
from pydantic import Field

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
    _HAS_PYDANTIC_SETTINGS = True
except ImportError:
    from pydantic import BaseModel as BaseSettings  # type: ignore
    SettingsConfigDict = None  # type: ignore
    _HAS_PYDANTIC_SETTINGS = False


def _load_env_file_if_present() -> None:
    """Load key-value pairs from .env or ../.env if python-dotenv is available or fallback."""
    for candidate in [Path(".env"), Path("../.env"), Path(__file__).resolve().parents[3] / ".env"]:
        if candidate.is_file():
            try:
                from dotenv import load_dotenv
                load_dotenv(candidate)
                return
            except ImportError:
                with open(candidate, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith("#") and "=" in line:
                            k, v = line.split("=", 1)
                            k, v = k.strip(), v.strip()
                            if k not in os.environ:
                                os.environ[k] = v.strip("\"'")


_load_env_file_if_present()


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and .env file."""

    if _HAS_PYDANTIC_SETTINGS:
        model_config = SettingsConfigDict(
            env_file=(".env", "../.env"),
            env_file_encoding="utf-8",
            extra="ignore",
        )

    # General Application
    APP_NAME: str = Field(default_factory=lambda: os.getenv("APP_NAME", "SelfLearner"))
    APP_VERSION: str = "0.1.0"
    APP_ENV: Literal["development", "testing", "production"] = Field(
        default_factory=lambda: os.getenv("APP_ENV", "development")  # type: ignore
    )
    DEBUG: bool = Field(
        default_factory=lambda: os.getenv("DEBUG", "true").lower() in ("true", "1", "yes")
    )

    # Server Configuration
    BACKEND_HOST: str = Field(default_factory=lambda: os.getenv("BACKEND_HOST", "0.0.0.0"))
    BACKEND_PORT: int = Field(default_factory=lambda: int(os.getenv("BACKEND_PORT", "8000")))
    BACKEND_WORKERS: int = Field(default_factory=lambda: int(os.getenv("BACKEND_WORKERS", "1")))
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Structured Logging
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO")  # type: ignore
    )
    LOG_FORMAT: Literal["json", "console"] = Field(
        default_factory=lambda: os.getenv("LOG_FORMAT", "json")  # type: ignore
    )

    # Sandbox Configuration
    SANDBOX_CONTAINER_IMAGE: str = Field(
        default_factory=lambda: os.getenv("SANDBOX_CONTAINER_IMAGE", "selflearner-sandbox:latest")
    )
    SANDBOX_EXECUTION_TIMEOUT_SECONDS: int = Field(
        default_factory=lambda: int(os.getenv("SANDBOX_EXECUTION_TIMEOUT_SECONDS", "30"))
    )
    SANDBOX_MEMORY_LIMIT: str = Field(
        default_factory=lambda: os.getenv("SANDBOX_MEMORY_LIMIT", "512m")
    )
    SANDBOX_CPU_QUOTA: float = Field(
        default_factory=lambda: float(os.getenv("SANDBOX_CPU_QUOTA", "1.0"))
    )
    SANDBOX_NETWORK_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("SANDBOX_NETWORK_ENABLED", "false").lower() in ("true", "1")
    )

    # Qdrant Vector Database
    QDRANT_HOST: str = Field(default_factory=lambda: os.getenv("QDRANT_HOST", "localhost"))
    QDRANT_PORT: int = Field(default_factory=lambda: int(os.getenv("QDRANT_PORT", "6333")))
    QDRANT_URL: str = Field(default_factory=lambda: os.getenv("QDRANT_URL", "http://localhost:6333"))
    QDRANT_COLLECTION: str = Field(default_factory=lambda: os.getenv("QDRANT_COLLECTION", "selflearner_memory"))

    # Data Persistence Paths
    DATA_DIR: Path = Path("./data")
    MEMORY_STORE_PATH: Path = Path("./data/memory")
    SKILLS_LIBRARY_PATH: Path = Path("./data/skills")
    VECTOR_DB_PATH: Path = Path("./data/vector_store")
    QDRANT_STORAGE_PATH: Path = Path("./data/qdrant_storage")

    # Optional LLM Provider Keys (scaffolding)
    OPENAI_API_KEY: str = Field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    ANTHROPIC_API_KEY: str = Field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    GEMINI_API_KEY: str = Field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    DEFAULT_LLM_MODEL: str = Field(
        default_factory=lambda: os.getenv("DEFAULT_LLM_MODEL", "gemini-2.5-flash")
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Singleton getter for application settings."""
    return Settings()
