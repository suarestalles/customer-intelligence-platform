from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Setting(BaseSettings):
    app_name: str = Field(
        default="Customer Intelligence Platform",
        validation_alias="APP_NAME",
    )
    version: str = Field(
        default="0.1.0",
        validation_alias="APP_VERSION",
    )
    environment: str = Field(
        default="development",
        validation_alias="APP_ENV",
    )
    log_level: str = Field(
        default="INFO",
        validation_alias="LOG_LEVEL",
    )
    database_path: Path = Field(
        default=Path("data/warehouse/customer_intelligence.duckdb"),
        validation_alias="DATABASE_PATH",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Setting()
