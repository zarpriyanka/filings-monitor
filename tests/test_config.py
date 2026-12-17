import boto3
import pytest
from moto import mock_aws

from shared.config import Settings, load_secrets


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_database_url_always_names_the_driver(scheme):
    settings = Settings(database_url=f"{scheme}://user:pw@host/db?sslmode=require")
    assert settings.database_url == "postgresql+psycopg://user:pw@host/db?sslmode=require"


def test_secrets_come_from_parameter_store_on_aws(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY_PARAM", "/filings-monitor/gemini-api-key")
    with mock_aws():
        boto3.client("ssm").put_parameter(
            Name="/filings-monitor/gemini-api-key", Value="from-aws", Type="SecureString"
        )
        assert load_secrets() == {"gemini_api_key": "from-aws"}


def test_no_aws_call_without_parameter_names():
    assert load_secrets() == {}
