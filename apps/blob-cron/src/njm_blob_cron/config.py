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


def get_cloudflare_ai_model():
    return os.getenv("CLOUDFLARE_AI_MODEL") or "@cf/meta/llama-3.3-70b-instruct-fp8-fast"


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
