import os
from pathlib import Path

# Set before any app code reads its settings. Fake keys: moto never calls AWS.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://filings:filings@localhost:5433/filings_test"
)
os.environ.update(
    AWS_ACCESS_KEY_ID="test", AWS_SECRET_ACCESS_KEY="test", AWS_DEFAULT_REGION="us-east-1"
)
os.environ.pop("AWS_ENDPOINT_URL", None)

import boto3  # noqa: E402
import pytest  # noqa: E402
from moto import mock_aws  # noqa: E402
from sqlalchemy import create_engine, make_url, text  # noqa: E402

from shared.db import get_engine  # noqa: E402
from shared.storage import RawPageStore  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
SCHEMA = Path(__file__).parents[1] / "shared" / "schema.sql"


@pytest.fixture(scope="session")
def _database():
    url = make_url(os.environ["DATABASE_URL"])
    # Tests empty the table, so refuse to touch anything but a test database.
    assert url.database.endswith("_test")
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        found = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
        )
        if not found:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    with get_engine().begin() as conn:
        conn.execute(text(SCHEMA.read_text()))


@pytest.fixture
def db(_database):
    with get_engine().begin() as conn:
        conn.execute(text("TRUNCATE releases RESTART IDENTITY CASCADE"))


@pytest.fixture
def store():
    with mock_aws():
        boto3.client("s3").create_bucket(Bucket="test-bucket")
        yield RawPageStore("test-bucket")


@pytest.fixture
def release_html():
    return (FIXTURES / "release.html").read_text()


@pytest.fixture
def metadata():
    return {
        "release-number": "2026-903",
        "published-on": "2026-12-03",
        "source-url": "https://www.sec.gov/newsroom/press-releases/2026-903-sample-c",
    }
