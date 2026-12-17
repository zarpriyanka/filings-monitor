"""Settings, read from environment variables (like @ConfigurationProperties)."""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://filings:filings@localhost:5433/filings"
    s3_bucket: str = "filings-raw"
    contact_email: str = ""  # sent to the SEC in the User-Agent header
    max_releases: int = 10  # newest N releases per run
    request_delay_seconds: float = 1.0  # pause between page loads


@lru_cache
def get_settings() -> Settings:
    return Settings()
