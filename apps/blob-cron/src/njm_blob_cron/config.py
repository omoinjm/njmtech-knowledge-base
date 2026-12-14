import os
from dotenv import load_dotenv
from .secrets import load_secrets

# Load environment variables from a .env file
load_dotenv()
load_secrets()

def get_upload_blob_api_url():
    return os.getenv("UPLOAD_BLOB_API_URL") or os.getenv("BLOB_API_URL") or "https://api.blob.njmtech.co.za"


def get_upload_blob_api_token():
    return os.getenv("UPLOAD_BLOB_API_TOKEN")


def get_cloudflare_account_id():
    return os.getenv("CLOUDFLARE_ACCOUNT_ID")


def get_cloudflare_d1_database_id():
    return os.getenv("CLOUDFLARE_D1_DATABASE_ID")


def get_cloudflare_d1_api_token():
    return os.getenv("CLOUDFLARE_D1_API_TOKEN")


def get_cloudflare_ai_api_token():
    return os.getenv("CLOUDFLARE_AI_API_TOKEN")


import logging

logger = logging.getLogger(__name__)

DEFAULT_TEXT_AI_MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
NON_TEXT_AI_MODEL_MARKERS = ("whisper", "deepgram", "melotts", "flux", "stable-diffusion")


def get_cloudflare_ai_model():
    dedicated = (os.getenv("BLOB_CRON_AI_MODEL") or "").strip()
    if dedicated and not any(marker in dedicated.lower() for marker in NON_TEXT_AI_MODEL_MARKERS):
        return dedicated
    if dedicated:
        logger.warning(
            "Ignoring non-text BLOB_CRON_AI_MODEL '%s'; using default text model '%s'.",
            dedicated,
            DEFAULT_TEXT_AI_MODEL,
        )

    shared = (os.getenv("CLOUDFLARE_AI_MODEL") or "").strip()
    if shared:
        lowered = shared.lower()
        if any(marker in lowered for marker in NON_TEXT_AI_MODEL_MARKERS):
            logger.warning(
                "Ignoring non-text CLOUDFLARE_AI_MODEL '%s'; using default text model '%s'. "
                "Set BLOB_CRON_AI_MODEL to override for blob-cron.",
                shared,
                DEFAULT_TEXT_AI_MODEL,
            )
            return DEFAULT_TEXT_AI_MODEL
        return shared

    return DEFAULT_TEXT_AI_MODEL


def get_root_scan_folder():
    return os.getenv("ROOT_SCAN_FOLDER") or "njmtech-blob-api"


# AI Model Configuration (Cloudflare Workers AI)
CLOUDFLARE_AI_MODEL = get_cloudflare_ai_model()
CLOUDFLARE_AI_API_TOKEN = get_cloudflare_ai_api_token()

# Scanner Configuration
ROOT_SCAN_FOLDER = get_root_scan_folder()

# Database Configuration (Cloudflare D1)
CLOUDFLARE_ACCOUNT_ID = get_cloudflare_account_id()
CLOUDFLARE_D1_DATABASE_ID = get_cloudflare_d1_database_id()
CLOUDFLARE_D1_API_TOKEN = get_cloudflare_d1_api_token()


def validate_config():
    """Validates that all required environment variables are set."""
    required_vars = {
        "UPLOAD_BLOB_API_TOKEN": get_upload_blob_api_token(),
        "UPLOAD_BLOB_API_URL": get_upload_blob_api_url(),
        "CLOUDFLARE_ACCOUNT_ID": get_cloudflare_account_id(),
        "CLOUDFLARE_D1_DATABASE_ID": get_cloudflare_d1_database_id(),
        "CLOUDFLARE_D1_API_TOKEN": get_cloudflare_d1_api_token(),
        "CLOUDFLARE_AI_API_TOKEN": get_cloudflare_ai_api_token(),
    }
    missing_vars = [var for var, value in required_vars.items() if not value]
    if missing_vars:
        raise ValueError(
            f"Missing required environment variables: {', '.join(missing_vars)}"
        )
