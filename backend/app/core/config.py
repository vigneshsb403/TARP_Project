from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Staffing Scheduler API"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # Database
    database_url: str = "postgresql+asyncpg://staffing_user:staffing_password@localhost:5432/staffing_scheduler"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Security
    secret_key: str = "your-secret-key-change-in-production"
    session_expire_minutes: int = 60 * 24 * 7  # 7 days

    # CORS
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]

    # Firebase (optional)
    firebase_project_id: str | None = None
    firebase_private_key_id: str | None = None
    firebase_private_key: str | None = None
    firebase_client_email: str | None = None
    firebase_client_id: str | None = None

    # TimescaleDB
    timescale_retention_days: int = 90
    timescale_compression_after_days: int = 7

    # ML Model paths
    ml_models_dir: str = "ml_models"
    demand_model_path: str = "ml_models/demand_predictor.pt"

    # Simulation
    default_scenario_duration_hours: int = 24
    vitals_update_interval_seconds: int = 60


settings = Settings()
