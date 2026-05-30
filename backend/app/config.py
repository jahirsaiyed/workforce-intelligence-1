"""Runtime configuration (configuration_system).

All settings come from environment variables / .env. SAMPLE_MODE lets the whole
platform run offline with deterministic stubs and no API key — essential for
reproducible evaluation and demos under shared model quotas.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    # --- Compass / models ---
    openai_api_key: str = ""
    openai_base_url: str = "https://compass.core42.ai/v1"
    model_fast: str = "gpt-4.1"
    model_reasoning: str = "gpt-4.1"
    embedding_model: str = "text-embedding-3-large"

    # --- Runtime ---
    sample_mode: bool = True
    log_level: str = "INFO"
    max_execution_seconds: int = 900
    app_port: int = 8000

    # --- Auth ---
    jwt_secret: str = "change-me"
    jwt_expire_minutes: int = 720
    admin_email: str = "admin@ascend.local"
    admin_password: str = "admin1234"

    # --- Persistence ---
    database_url: str = "sqlite:///./data/ascend.db"
    data_dir: str = "./data"
    logs_dir: str = "./logs"

    # --- Guardrails ---
    default_run_token_budget: int = 200_000
    cost_per_1k_input: float = 0.0
    cost_per_1k_output: float = 0.0

    # --- Connectors ---
    folder_watch_path: str = "./data/inbox"
    imap_host: str = ""
    imap_port: int = 993
    imap_user: str = ""
    imap_password: str = ""
    ms_tenant_id: str = ""
    ms_client_id: str = ""
    ms_client_secret: str = ""
    sharepoint_site_id: str = ""
    confluence_url: str = ""
    confluence_user: str = ""
    confluence_api_token: str = ""
    confluence_space: str = ""
    gdrive_credentials_json: str = ""
    gdrive_folder_id: str = ""

    # --- Channels ---
    slack_bot_token: str = ""
    slack_signing_secret: str = ""
    teams_app_id: str = ""
    teams_tenant_id: str = ""
    whatsapp_token: str = ""

    # --- Work-activity sources (FR-07..FR-10) ---
    jira_url: str = ""
    jira_user: str = ""
    jira_token: str = ""
    jira_jql: str = "assignee = currentUser() ORDER BY updated DESC"
    servicenow_instance: str = ""  # e.g. https://dev12345.service-now.com
    servicenow_user: str = ""
    servicenow_password: str = ""
    monday_token: str = ""
    monday_board_id: str = ""

    @property
    def has_compass(self) -> bool:
        """Live model calls are possible only with a key and sample mode off."""
        return bool(self.openai_api_key) and not self.sample_mode

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.logs_dir, self.folder_watch_path):
            Path(d).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()
    return s


settings = get_settings()
