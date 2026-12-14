import asyncio
import argparse
import json
import logging
import os
import sys
import urllib.request
from njm_blob_cron.config import validate_config
from njm_blob_cron.blob_storage.vercel_blob import BlobAPIStorage
from njm_blob_cron.processing.markdown_transformer import MarkdownTransformer
from njm_blob_cron.scanner.directory_scanner import DirectoryScanner
from njm_blob_cron.database import db_pool

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


def report_job_status(status: str, message: str = "") -> None:
    """Send job result to the Worker callback URL (stored in Durable Object storage)."""
    callback_url = os.environ.get("JOB_CALLBACK_URL")
    callback_token = os.environ.get("JOB_CALLBACK_TOKEN")
    if not callback_url or not callback_token:
        return
    try:
        payload = json.dumps({"status": status, "message": message}).encode()
        req = urllib.request.Request(
            callback_url,
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {callback_token}",
            },
        )
        with urllib.request.urlopen(req, timeout=5):
            pass
    except Exception as exc:
        logging.warning(f"Failed to report job status: {exc}")


async def main() -> int:
    """
    Main coroutine to run the blob cron job.

    Returns process exit code (0 on success/idle, 1 on fatal or item errors).
    """
    parser = argparse.ArgumentParser(description="NJMTech blob-cron batch processor")
    parser.add_argument(
        "-reprocess-all",
        "--reprocess-all",
        action="store_true",
        help="Reprocess all transcript items, including directories that already have markdown notes.",
    )
    args = parser.parse_args()

    logging.info("Starting NJMTech Blob Cron job...")
    if args.reprocess_all:
        logging.info("Running in reprocess-all mode (existing markdown and notes_url entries will be overwritten).")

    exit_code = 0
    try:
        # 1. Validate configuration
        validate_config()
        logging.info("Configuration validated successfully.")

        # 2. Instantiate components (Dependency Injection)
        blob_storage = BlobAPIStorage()
        markdown_processor = MarkdownTransformer(blob_storage=blob_storage)
        scanner = DirectoryScanner(
            blob_storage=blob_storage,
            file_processor=markdown_processor,
            reprocess_all=args.reprocess_all,
            db=db_pool,
        )

        # 3. Run the main async logic
        stats = await scanner.scan_and_process()
        summary = (
            f"processed={stats['processed']}, backfilled={stats['backfilled']}, "
            f"failed={stats['failed']}"
        )

        if stats["failed"] > 0:
            first_error = stats["errors"][0] if stats["errors"] else "unknown error"
            report_job_status("error", f"{summary}; first error: {first_error}")
            exit_code = 1
        elif stats["processed"] == 0 and stats["backfilled"] == 0:
            report_job_status("idle", "No pending items to process or backfill.")
        else:
            report_job_status("success", summary)

    except ValueError as e:
        logging.error(f"Configuration error: {e}")
        report_job_status("error", f"Configuration error: {e}")
        exit_code = 1
    except Exception as e:
        logging.error(f"An unexpected error occurred: {e}", exc_info=True)
        report_job_status("error", str(e))
        exit_code = 1
    finally:
        await db_pool.disconnect()

    logging.info("NJMTech Blob Cron job finished.")
    return exit_code


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
