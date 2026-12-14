import logging
import os
from infisical_sdk import InfisicalSDKClient

logger = logging.getLogger(__name__)
_initialized = False


def _is_infisical_disabled() -> bool:
    return os.getenv("INFISICAL_ENABLED", "").strip().lower() in {"false", "0", "no"}


def _is_infisical_explicitly_enabled() -> bool:
    return os.getenv("INFISICAL_ENABLED", "").strip().lower() == "true"


def load_secrets(force: bool = False):
    """
    Fetches secrets from Infisical and injects them into os.environ.

    Supported env vars (bootstrap):
      INFISICAL_CLIENT_ID / INFISICAL_UNIVERSAL_AUTH_CLIENT_ID
      INFISICAL_CLIENT_SECRET / INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET
      INFISICAL_PROJECT_ID

    Optional:
      INFISICAL_ENABLED        — "true" | "false"
      INFISICAL_ENVIRONMENT    — dev | staging | prod (default: "dev")
      INFISICAL_SITE_URL       — self-hosted instance URL (default: https://app.infisical.com)
    """
    global _initialized
    if _initialized and not force:
        return
    _initialized = True

    if _is_infisical_disabled():
        return

    client_id = os.getenv("INFISICAL_UNIVERSAL_AUTH_CLIENT_ID") or os.getenv("INFISICAL_CLIENT_ID")
    client_secret = os.getenv("INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET") or os.getenv("INFISICAL_CLIENT_SECRET")
    project_id = os.getenv("INFISICAL_PROJECT_ID")

    if not all([client_id, client_secret, project_id]):
        if _is_infisical_explicitly_enabled():
            raise ValueError(
                "INFISICAL_ENABLED=true but Infisical bootstrap credentials "
                "(INFISICAL_CLIENT_ID/INFISICAL_UNIVERSAL_AUTH_CLIENT_ID, "
                "INFISICAL_CLIENT_SECRET/INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET, "
                "INFISICAL_PROJECT_ID) are missing."
            )
        # No Infisical configuration found, skip secret loading (local dev / direct env)
        return

    environment = os.getenv("INFISICAL_ENVIRONMENT") or "dev"
    site_url = os.getenv("INFISICAL_SITE_URL") or "https://app.infisical.com"

    try:
        client = InfisicalSDKClient(host=site_url)
        client.auth.universal_auth.login(client_id=client_id, client_secret=client_secret)

        secrets = client.secrets.list_secrets(
            project_id=project_id,
            environment_slug=environment,
            secret_path="/",
            expand_secret_references=True,
        )

        loaded_count = 0
        for secret in secrets.secrets:
            # Only set if not already overridden locally (non-empty)
            if not os.environ.get(secret.secretKey):
                os.environ[secret.secretKey] = secret.secretValue
                loaded_count += 1

        logger.info("[infisical] Loaded %d secret(s) from '%s' environment", loaded_count, environment)
    except Exception as e:
        logger.error("[infisical] Failed to load secrets: %s", e)
        if _is_infisical_explicitly_enabled():
            raise RuntimeError(f"Infisical secret loading failed: {e}") from e
