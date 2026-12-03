"""
Application configuration loaded from environment variables.
Uses pydantic-settings for strict validation at startup.
"""

from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # IBM watsonx.ai
    watsonx_api_key: str = Field(default="mock_key")
    watsonx_project_id: str = Field(default="mock_project")
    watsonx_url: str = Field(default="https://us-south.ml.cloud.ibm.com")

    # IBM watsonx Orchestrate
    orchestrate_api_key: str = Field(default="mock_orchestrate_key")
    orchestrate_env_url: str = Field(default="https://mock.orchestrate.ibm.com")

    # IBM Langflow
    langflow_api_url: str = Field(default="http://localhost:7860")
    langflow_api_key: str = Field(default="mock_langflow_key")

    # Model IDs
    model_instruct: str = Field(default="ibm/granite-3-8b-instruct")
    model_guardian: str = Field(default="ibm/granite-guardian-3-8b")
    model_embedding: str = Field(default="ibm/slate-125m-english-rtrvr-v2")

    # Provider mode
    watsonx_mode: str = Field(default="mock")

    # Vector store
    chroma_persist_dir: str = Field(default="./data/chroma_db")
    chroma_collection: str = Field(default="mental_health_kb")

    # Database
    database_url: str = Field(default="sqlite+aiosqlite:///./data/mha_local.db")

    # Backend
    backend_host: str = Field(default="0.0.0.0")
    backend_port: int = Field(default=8000)
    secret_key: str = Field(default="dev_secret_key_replace_in_prod")
    cors_origins: str = Field(default="http://localhost:3000")

    # Crisis thresholds
    crisis_guardian_threshold: float = Field(default=0.75)
    elevated_guardian_threshold: float = Field(default=0.45)

    # PII
    enable_pii_redaction: bool = Field(default=True)

    # Alerts
    alert_webhook_url: str = Field(default="")

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",")]


@lru_cache
def get_settings() -> Settings:
    return Settings()
