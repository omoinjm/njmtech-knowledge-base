import pytest
from njm_blob_cron import config
import os
import uuid

def test_validate_config_missing_vars(monkeypatch):
    """
    Tests that validate_config raises a ValueError if required
    environment variables are missing.
    """
    monkeypatch.delenv("UPLOAD_BLOB_API_URL", raising=False)
    monkeypatch.delenv("BLOB_API_URL", raising=False)
    monkeypatch.delenv("UPLOAD_BLOB_API_TOKEN", raising=False)
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "test_account")
    monkeypatch.setenv("CLOUDFLARE_D1_DATABASE_ID", "test_db_id")
    monkeypatch.setenv("CLOUDFLARE_D1_API_TOKEN", "test_token")
    monkeypatch.setenv("CLOUDFLARE_AI_API_TOKEN", "test_token")
    with pytest.raises(ValueError, match="Missing required environment variables: UPLOAD_BLOB_API_TOKEN"):
        config.validate_config()

def test_validate_config_all_vars_present(monkeypatch):
    """
    Tests that validate_config runs without error if all required
    environment variables are present.
    """
    monkeypatch.setenv("UPLOAD_BLOB_API_URL", "https://upload.example.com")
    monkeypatch.setenv("UPLOAD_BLOB_API_TOKEN", "test_token")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "test_account")
    monkeypatch.setenv("CLOUDFLARE_D1_DATABASE_ID", "test_db_id")
    monkeypatch.setenv("CLOUDFLARE_D1_API_TOKEN", "test_token")
    monkeypatch.setenv("CLOUDFLARE_AI_API_TOKEN", "test_token")
    try:
        config.validate_config()
    except ValueError:
        pytest.fail("validate_config() raised ValueError unexpectedly!")


def test_load_secrets_skips_when_disabled(monkeypatch):
    from njm_blob_cron import secrets

    monkeypatch.setenv("INFISICAL_ENABLED", "false")
    monkeypatch.setenv("INFISICAL_UNIVERSAL_AUTH_CLIENT_ID", "cid")
    monkeypatch.setenv("INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET", "csecret")
    monkeypatch.setenv("INFISICAL_PROJECT_ID", "proj")
    secrets.load_secrets(force=True)


def test_load_secrets_accepts_universal_auth_env_vars(monkeypatch):
    from types import SimpleNamespace
    from njm_blob_cron import secrets

    monkeypatch.delenv("INFISICAL_ENABLED", raising=False)
    monkeypatch.delenv("INFISICAL_CLIENT_ID", raising=False)
    monkeypatch.delenv("INFISICAL_CLIENT_SECRET", raising=False)
    monkeypatch.setenv("INFISICAL_UNIVERSAL_AUTH_CLIENT_ID", "ua-id")
    monkeypatch.setenv("INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET", "ua-secret")
    monkeypatch.setenv("INFISICAL_PROJECT_ID", "proj-1")
    monkeypatch.delenv("CLOUDFLARE_AI_API_TOKEN", raising=False)
    fixture_value = str(uuid.uuid4())

    captured = {}

    class FakeClient:
        def __init__(self, host):
            captured["host"] = host
            self.auth = SimpleNamespace(
                universal_auth=SimpleNamespace(
                    login=lambda client_id, client_secret: captured.update(
                        {"client_id": client_id, "client_secret": client_secret}
                    )
                )
            )
            self.secrets = SimpleNamespace(
                list_secrets=lambda **kwargs: SimpleNamespace(
                    secrets=[
                        SimpleNamespace(
                            secretKey="CLOUDFLARE_AI_API_TOKEN",
                            secretValue=fixture_value,
                        )
                    ]
                )
            )

    monkeypatch.setattr(secrets, "InfisicalSDKClient", FakeClient)
    secrets.load_secrets(force=True)

    assert captured["client_id"] == "ua-id"
    assert captured["client_secret"] == "ua-secret"
    assert os.environ["CLOUDFLARE_AI_API_TOKEN"] == fixture_value


def test_get_cloudflare_ai_model_ignores_whisper_and_prefers_blob_cron_var(monkeypatch):
    monkeypatch.setenv("BLOB_CRON_AI_MODEL", "@cf/openai/whisper-large-v3-turbo")
    monkeypatch.setenv("CLOUDFLARE_AI_MODEL", "@cf/openai/whisper-large-v3-turbo")
    assert config.get_cloudflare_ai_model() == "@cf/meta/llama-3.3-70b-instruct-fp8-fast"

    monkeypatch.setenv("BLOB_CRON_AI_MODEL", "@cf/meta/llama-3.1-8b-instruct")
    assert config.get_cloudflare_ai_model() == "@cf/meta/llama-3.1-8b-instruct"
