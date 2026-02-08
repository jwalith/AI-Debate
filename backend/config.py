"""
Configuration management for AIDebate application.
Loads settings from environment variables.
"""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Concentrate API
    concentrate_api_key: str
    concentrate_base_url: str = "https://api.concentrate.ai"

    # Application
    debug: bool = True
    port: int = 8000

    # Database
    database_path: str = "./database/debuglens.db"

    # Model Configuration – use ONLY slugs from Create Response docs (body/model enum).
    # Invalid slugs cause 400 "body/model Invalid input". See API_AND_PRODUCT_CHANGELOG.txt ENTRY 9.
    pro_model: str = "llama-3.1-8b-instruct"
    con_model: str = "mistral-small"
    judge_model: str = "auto"
    moderator_model: str = "llama-3.2-3b-instruct"

    # Debate Settings
    max_tokens_per_round: int = 150
    debate_timeout_seconds: int = 30

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
