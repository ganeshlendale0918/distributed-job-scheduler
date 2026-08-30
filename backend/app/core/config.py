from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    app_name: str = "Distributed Job Scheduler"
    app_env: str = "development"
    app_debug: bool = True

    database_url: str

    redis_url: str = (
        "redis://localhost:6379/0"
    )

    worker_id: str = "worker-local-1"

    # ==================================================
    # WORKER CONFIGURATION
    # ==================================================

    worker_poll_interval_seconds: int = Field(
        default=2,
        ge=1,
    )

    worker_concurrency: int = Field(
        default=3,
        ge=1,
    )

    # ==================================================
    # BACKPRESSURE
    # ==================================================

    max_queue_size: int = Field(
        default=10,
        ge=1,
    )

    # ==================================================
    # JOB LEASE / HEARTBEAT
    # ==================================================

    job_lease_duration_seconds: int = Field(
        default=30,
        ge=1,
    )

    job_heartbeat_interval_seconds: int = Field(
        default=10,
        ge=1,
    )

    # ==================================================
    # RETRY
    # ==================================================

    retry_base_delay_seconds: int = Field(
        default=2,
        ge=1,
    )

    retry_max_delay_seconds: int = Field(
        default=60,
        ge=1,
    )

    # ==================================================
    # PYDANTIC SETTINGS
    # ==================================================

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()