from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="INCIDENT_", env_file=".env", extra="ignore")

    db_url: str = "sqlite:///./incident.db"

    # Notification routing
    slack_webhook_url: str | None = None
    email_from: str = "incidents@example.com"
    email_smtp_url: str | None = None  # e.g. smtp://user:pass@host:587
    sms_provider_url: str | None = None  # demo placeholder

    # Workflow timings (seconds) for demo
    infra_escalate_after_s: int = 15
    worker_poll_interval_ms: int = 500


settings = Settings()

