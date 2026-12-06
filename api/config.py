"""Runtime configuration from FINANCEAI_* environment variables or FinanceAI/.env."""

from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.config import PROJECT_ROOT


DEFAULT_DATABASE_URL = f"sqlite:///{(PROJECT_ROOT / 'data' / 'app' / 'financeai.db').as_posix()}"


class ApiSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="FINANCEAI_", env_file=PROJECT_ROOT / ".env", extra="ignore",
    )

    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    cors_origin_regex: str | None = None
    database_url: str = DEFAULT_DATABASE_URL
    explain_llm_rate_limit: str = "10/minute"
    enable_plans: bool = True
    # Portfolio review. News is off unless a provider is named AND its credentials are set.
    news_provider: Literal["none", "alpaca"] = "none"
    alpaca_key_id: SecretStr | None = None
    alpaca_secret_key: SecretStr | None = None
    # Alpaca's API pages state no redistribution terms or confirmed delay. Keep these off
    # unless the operator has reviewed the provider's terms for summaries.
    news_summary_for_model: bool = False
    news_publish_summary: bool = False
    news_window_days: int = Field(default=7, ge=1, le=30)
    news_rate_limit: str = "10/minute"
    review_deadline_seconds: float = Field(default=60.0, gt=5, le=180)
    # FINANCEAI_DATASET_URL / _SHA256 / _TOKEN are read by api/bootstrap.py, not here.
