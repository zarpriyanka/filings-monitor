"""Settings, read from environment variables (like @ConfigurationProperties)."""

import os
from functools import lru_cache

import boto3
from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://filings:filings@localhost:5433/filings"
    s3_bucket: str = "filings-raw"
    contact_email: str = ""  # sent to the SEC in the User-Agent header
    max_releases: int = 10  # newest N releases per run
    request_delay_seconds: float = 1.0  # pause between page loads

    gemini_api_key: SecretStr = SecretStr("")  # SecretStr keeps it out of logs
    gemini_model: str = "gemini-3.1-flash-lite"
    max_analyses: int = 25  # most releases sent to Gemini per run
    analysis_delay_seconds: float = 5.0

    @field_validator("database_url")
    @classmethod
    def use_psycopg(cls, url: str) -> str:
        """Neon gives out postgresql://... but SQLAlchemy also needs the driver's name."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url.removeprefix(prefix)
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings(**load_secrets())


def load_secrets() -> dict[str, str]:
    """On AWS, secrets come from Parameter Store. Locally this does nothing.

    The Lambda is told only the parameter's name, e.g. DATABASE_URL_PARAM=/filings-monitor/...
    """
    names = {
        field: os.environ[f"{field.upper()}_PARAM"]
        for field in ("database_url", "gemini_api_key")
        if f"{field.upper()}_PARAM" in os.environ
    }
    if not names:
        return {}
    ssm = boto3.client("ssm")
    return {
        field: ssm.get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]
        for field, name in names.items()
    }
