import os
import logging
from urllib.parse import urlparse
from typing import List, Dict, Any, Optional, Tuple
from njm_blob_cron.blob_storage.base import BlobStorage
from njm_blob_cron.processing.base import FileProcessor
from njm_blob_cron.config import get_root_scan_folder

logger = logging.getLogger(__name__)


class DirectoryScanner:
    """
    Coordinates transcript-to-markdown note generation.

    When a database pool is supplied, `media_items` in Cloudflare D1 is the
    source of truth: every row with `transcript_url` and missing `notes_url`
    (or all transcribed rows in `reprocess_all` mode) is either backfilled
    from an existing `.md` blob or transformed via `file_processor`. Any
    remaining un-transformed `.txt` files in blob storage are also processed.
    """

    def __init__(
        self,
        blob_storage: BlobStorage,
        file_processor: FileProcessor,
        reprocess_all: bool = False,
        db: Any = None,
    ):
        self.blob_storage = blob_storage
        self.file_processor = file_processor
        self.reprocess_all = reprocess_all
        self.db = db

    async def scan_and_process(self) -> Dict[str, Any]:
        """
        Scans D1 (when configured) and blob storage, transforming transcripts
        into Markdown notes and syncing `notes_url` back to D1.
        """
        root_folder = get_root_scan_folder()
        print(f"Starting scan in root folder: '{root_folder}'")
        directories = await self.blob_storage.list(folder=root_folder)
        print(f"Found {len(directories)} directories to evaluate.")

        blob_by_txt: Dict[str, Dict[str, Any]] = {}
        blob_by_path: Dict[str, Dict[str, Any]] = {}
        for dir_record in directories:
            pathname = dir_record.get("pathname")
            txt_url = dir_record.get("txt_url")
            if pathname:
                blob_by_path[pathname] = dir_record
            if txt_url:
                blob_by_txt[txt_url] = dir_record

        stats: Dict[str, Any] = {
            "processed": 0,
            "backfilled": 0,
            "failed": 0,
            "errors": [],
        }
        handled_dirs = set()

        if self.db is not None:
            await self._process_db_items(
                root_folder=root_folder,
                blob_by_txt=blob_by_txt,
                blob_by_path=blob_by_path,
                handled_dirs=handled_dirs,
                stats=stats,
            )

        files_to_process: List[Dict[str, Any]] = []
        for dir_record in directories:
            directory = dir_record.get("pathname")
            if directory and directory in handled_dirs:
                continue
            qualifying_file = self._get_qualifying_file(dir_record)
            if qualifying_file:
                files_to_process.append(qualifying_file)

        if not files_to_process:
            if stats["processed"] == 0 and stats["backfilled"] == 0 and stats["failed"] == 0:
                print("No files to process.")
        else:
            print(f"Found {len(files_to_process)} additional blob file(s) to process sequentially.")
            for file_record in files_to_process:
                await self._process_blob_file(file_record, stats)

        print(
            f"Scan finished. processed={stats['processed']}, "
            f"backfilled={stats['backfilled']}, failed={stats['failed']}"
        )
        return stats

    async def _fetch_pending_db_items(self) -> List[Dict[str, Any]]:
        if self.reprocess_all:
            query = """
                SELECT id, platform, video_id, transcript_url, notes_url
                FROM media_items
                WHERE deleted_at IS NULL AND transcript_url IS NOT NULL
                ORDER BY created_at ASC;
            """
        else:
            query = """
                SELECT id, platform, video_id, transcript_url, notes_url
                FROM media_items
                WHERE deleted_at IS NULL AND transcript_url IS NOT NULL AND notes_url IS NULL
                ORDER BY created_at ASC;
            """
        return await self.db.fetch(query)

    def _resolve_item_blob_target(
        self,
        item: Dict[str, Any],
        root_folder: str,
        blob_by_txt: Dict[str, Dict[str, Any]],
        blob_by_path: Dict[str, Dict[str, Any]],
    ) -> Tuple[str, Optional[Dict[str, Any]]]:
        transcript_url = item["transcript_url"]
        platform = item.get("platform") or "other"
        video_id = item.get("video_id") or item["id"]
        root_clean = root_folder.rstrip("/")
        expected_dir = f"{root_clean}/yt-transcribe/{platform}/{video_id}"

        group = blob_by_txt.get(transcript_url) or blob_by_path.get(expected_dir)
        directory = group["pathname"] if group and group.get("pathname") else expected_dir

        parsed_path = urlparse(transcript_url).path
        filename = os.path.basename(parsed_path) or f"yt-transcribe_{platform}_{video_id}.txt"
        return f"{directory}/{filename}", group

    async def _update_db_notes_url(self, item_id: str, transcript_url: str, notes_url: str) -> None:
        if self.reprocess_all:
            query = """
                UPDATE media_items
                SET notes_url = ?
                WHERE id = ? OR transcript_url = ?;
            """
        else:
            query = """
                UPDATE media_items
                SET notes_url = ?
                WHERE id = ? OR (transcript_url = ? AND notes_url IS NULL);
            """
        changes = await self.db.execute(query, notes_url, item_id, transcript_url)
        print(f"  [DB_UPDATE] Updated {changes} row(s) with notes_url: {notes_url}")

    async def _process_db_items(
        self,
        root_folder: str,
        blob_by_txt: Dict[str, Dict[str, Any]],
        blob_by_path: Dict[str, Dict[str, Any]],
        handled_dirs: set,
        stats: Dict[str, Any],
    ) -> None:
        items = await self._fetch_pending_db_items()
        print(f"Found {len(items)} pending D1 media_items row(s).")

        for item in items:
            item_id = item["id"]
            transcript_url = item["transcript_url"]
            source_pathname, group = self._resolve_item_blob_target(
                item, root_folder, blob_by_txt, blob_by_path
            )
            if group and group.get("pathname"):
                handled_dirs.add(group["pathname"])

            existing_md_url = group.get("md_url") if group else None
            if existing_md_url and not self.reprocess_all:
                try:
                    print(f"  [BACKFILL] Existing .md found for item {item_id}; syncing notes_url.")
                    await self._update_db_notes_url(item_id, transcript_url, existing_md_url)
                    stats["backfilled"] += 1
                except Exception as e:
                    msg = f"Failed to backfill notes_url for item {item_id}: {e}"
                    print(f"  [ERROR] {msg}")
                    stats["failed"] += 1
                    stats["errors"].append(msg)
                continue

            try:
                print(f"  [PROCESS] Generating notes for item {item_id} ({source_pathname})")
                file_content_bytes = await self.blob_storage.download(source_pathname, url=transcript_url)
                file_content = file_content_bytes.decode("utf-8")
                notes_url = await self.file_processor.process(file_content, source_pathname)
                if not notes_url:
                    raise RuntimeError(f"Processor returned empty notes_url for '{source_pathname}'")

                await self._update_db_notes_url(item_id, transcript_url, notes_url)
                stats["processed"] += 1
            except Exception as e:
                msg = f"Failed to process item {item_id} ({source_pathname}): {e}"
                print(f"  [ERROR] {msg}")
                stats["failed"] += 1
                stats["errors"].append(msg)

    def _get_qualifying_file(self, dir_record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Applies file evaluation rules to a directory record.
        """
        directory = dir_record.get("pathname", "Unknown")
        print(f"Evaluating directory: '{directory}'")

        txt_url = dir_record.get("txt_url")
        md_url = dir_record.get("md_url")

        if md_url and not self.reprocess_all:
            print("  [SKIP] Directory already contains a processed file (.md).")
            return None

        if txt_url:
            filename = os.path.basename(urlparse(txt_url).path) or "transcript.txt"
            source_pathname = f"{directory}/{filename}"
            mode = "REPROCESS" if self.reprocess_all else "QUALIFIES"
            print(f"  [{mode}] Found transcript file: {source_pathname}")
            return {
                "pathname": source_pathname,
                "url": txt_url,
            }

        print("  [SKIP] Directory does not contain any transcript files (.txt).")
        return None

    async def _process_blob_file(self, file_to_process: Dict[str, Any], stats: Dict[str, Any]) -> None:
        """
        Downloads, processes, and handles errors for a single blob file.
        """
        pathname = file_to_process["pathname"]
        url = file_to_process.get("url")
        try:
            print(f"  [PROCESS] Starting processing for: {pathname}")
            file_content_bytes = await self.blob_storage.download(pathname, url=url)
            file_content = file_content_bytes.decode("utf-8")

            notes_url = await self.file_processor.process(file_content, pathname)

            if notes_url and self.db is not None:
                print(f"  [DB_UPDATE] Updating database for: {pathname}")
                if self.reprocess_all:
                    query = """
                        UPDATE media_items
                        SET notes_url = ?
                        WHERE transcript_url = ?;
                    """
                else:
                    query = """
                        UPDATE media_items
                        SET notes_url = ?
                        WHERE transcript_url = ? AND notes_url IS NULL;
                    """
                changes = await self.db.execute(query, notes_url, url)
                print(f"  [SUCCESS] Database updated ({changes} row(s)) with notes_url: {notes_url}")

            stats["processed"] += 1
        except Exception as e:
            msg = f"Failed to process file {pathname}: {e}"
            print(f"  [ERROR] {msg}")
            stats["failed"] += 1
            stats["errors"].append(msg)

