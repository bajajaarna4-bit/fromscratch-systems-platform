import os
from typing import List, Optional

class Settings:
    PROJECT_NAME: str = "bezubanloll Orchestration Platform"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Security & Auth
    SECRET_KEY: str = os.getenv("SECRET_KEY", "nexus-super-secret-production-encryption-key-32chars")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 1 day
    
    # Database
    DATABASE_PATH: str = os.getenv("DATABASE_PATH", "./nexus_data.sqlite")
    
    # LLM Settings (Defaults to mock provider for 100% offline reliable runs)
    DEFAULT_LLM_PROVIDER: str = "mock"
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")
    OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY")
    ANTHROPIC_API_KEY: Optional[str] = os.getenv("ANTHROPIC_API_KEY")
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    
    # Desktop Agent Security
    DAEMON_SHARED_SECRET: str = os.getenv("DAEMON_SHARED_SECRET", "nexus-daemon-auth-token-9988")

settings = Settings()
