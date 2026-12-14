import pytest
from njm_blob_cron.scanner.directory_scanner import DirectoryScanner
from njm_blob_cron.blob_storage.base import BlobStorage
from njm_blob_cron.processing.base import FileProcessor

class MockFileProcessor(FileProcessor):
    async def process(self, file_content: str, source_pathname: str):
        pass

class MockBlobStorage(BlobStorage):
    def __init__(self, blobs):
        self._blobs = blobs

    async def list(self, folder: str):
        return self._blobs
    async def download(self, pathname: str, url: str = None):
        return b"test transcript content"
    async def upload(self, pathname: str, content: bytes):
        pass
    async def delete(self, pathname: str):
        pass

@pytest.mark.asyncio
async def test_scan_and_process_qualifying_file():
    """
    Tests that the scanner correctly identifies and processes a single .txt file
    in a directory.
    """
    # Scanner expects directory records with txt_url/md_url fields.
    blobs = [{
        'pathname': 'njmtech-blob-api/test_dir',
        'txt_url': 'https://s3.example.com/njmtech-blob-api/test_dir/test.txt',
        'md_url': None,
    }]
    blob_storage = MockBlobStorage(blobs)
    file_processor = MockFileProcessor()
    scanner = DirectoryScanner(blob_storage, file_processor)

    # To check if process method was called, we can monkeypatch it
    import asyncio
    processed_files = []
    async def mock_process(file_content, source_pathname):
        processed_files.append(source_pathname)
        await asyncio.sleep(0)

    file_processor.process = mock_process
    
    await scanner.scan_and_process()

    assert len(processed_files) == 1
    assert processed_files[0] == 'njmtech-blob-api/test_dir/test.txt'

@pytest.mark.asyncio
async def test_scan_and_process_non_qualifying_file_md():
    """
    Tests that the scanner skips directories containing .md files.
    """
    blobs = [{
        'pathname': 'njmtech-blob-api/test_dir',
        'txt_url': 'https://s3.example.com/njmtech-blob-api/test_dir/test.txt',
        'md_url': 'https://s3.example.com/njmtech-blob-api/test_dir/test.md',
    }]
    blob_storage = MockBlobStorage(blobs)
    file_processor = MockFileProcessor()
    scanner = DirectoryScanner(blob_storage, file_processor)

    processed_files = []
    async def mock_process(file_content, source_pathname):
        processed_files.append(source_pathname)
    file_processor.process = mock_process
    
    await scanner.scan_and_process()

    assert len(processed_files) == 0


class MockDb:
    def __init__(self, rows):
        self.rows = rows
        self.executed = []

    async def fetch(self, query, *args):
        return self.rows

    async def execute(self, query, *args):
        self.executed.append((query, args))
        return 1


@pytest.mark.asyncio
async def test_db_driven_backfills_existing_md_without_reprocessing():
    blobs = [{
        "pathname": "njmtech-blob-api/yt-transcribe/youtube/abc123",
        "txt_url": "https://s3.example.com/njmtech-blob-api/yt-transcribe/youtube/abc123/yt-transcribe_youtube_abc123.txt",
        "md_url": "https://s3.example.com/njmtech-blob-api/yt-transcribe/youtube/abc123/yt-transcribe_youtube_abc123.md",
    }]
    db = MockDb([{
        "id": "item-1",
        "platform": "youtube",
        "video_id": "abc123",
        "transcript_url": blobs[0]["txt_url"],
        "notes_url": None,
    }])
    blob_storage = MockBlobStorage(blobs)
    file_processor = MockFileProcessor()

    called = []

    async def mock_process(file_content, source_pathname):
        called.append(source_pathname)
        return "https://s3.example.com/new.md"

    file_processor.process = mock_process
    scanner = DirectoryScanner(blob_storage, file_processor, db=db)

    stats = await scanner.scan_and_process()

    assert stats["backfilled"] == 1
    assert stats["processed"] == 0
    assert stats["failed"] == 0
    assert called == []
    assert len(db.executed) == 1
    assert db.executed[0][1][0] == blobs[0]["md_url"]
    assert db.executed[0][1][1] == "item-1"


@pytest.mark.asyncio
async def test_db_driven_processes_missing_md_and_updates_d1():
    txt_url = "https://s3.example.com/njmtech-blob-api/yt-transcribe/youtube/xyz999/yt-transcribe_youtube_xyz999.txt"
    generated_md = "https://s3.example.com/njmtech-blob-api/yt-transcribe/youtube/xyz999/yt-transcribe_youtube_xyz999.md"
    db = MockDb([{
        "id": "item-2",
        "platform": "youtube",
        "video_id": "xyz999",
        "transcript_url": txt_url,
        "notes_url": None,
    }])
    blob_storage = MockBlobStorage([])
    file_processor = MockFileProcessor()

    async def mock_process(file_content, source_pathname):
        assert file_content == "test transcript content"
        assert source_pathname.endswith("yt-transcribe/youtube/xyz999/yt-transcribe_youtube_xyz999.txt")
        return generated_md

    file_processor.process = mock_process
    scanner = DirectoryScanner(blob_storage, file_processor, db=db)

    stats = await scanner.scan_and_process()

    assert stats["processed"] == 1
    assert stats["backfilled"] == 0
    assert stats["failed"] == 0
    assert len(db.executed) == 1
    assert db.executed[0][1][0] == generated_md
    assert db.executed[0][1][1] == "item-2"


@pytest.mark.asyncio
async def test_db_driven_records_failures_instead_of_silent_success():
    txt_url = "https://s3.example.com/njmtech-blob-api/yt-transcribe/youtube/fail1/yt-transcribe_youtube_fail1.txt"
    db = MockDb([{
        "id": "item-3",
        "platform": "youtube",
        "video_id": "fail1",
        "transcript_url": txt_url,
        "notes_url": None,
    }])
    blob_storage = MockBlobStorage([])
    file_processor = MockFileProcessor()

    async def failing_process(file_content, source_pathname):
        raise RuntimeError("Workers AI 500")

    file_processor.process = failing_process
    scanner = DirectoryScanner(blob_storage, file_processor, db=db)

    stats = await scanner.scan_and_process()

    assert stats["processed"] == 0
    assert stats["failed"] == 1
    assert "Workers AI 500" in stats["errors"][0]
    assert db.executed == []

@pytest.mark.asyncio
async def test_scan_and_process_skip_no_transcript():
    """
    Tests that the scanner skips directories without any transcript files.
    """
    blobs = [{
        'pathname': 'njmtech-blob-api/test_dir',
        'txt_url': None,
        'md_url': 'https://s3.example.com/njmtech-blob-api/test_dir/orphaned.md',
    }]
    blob_storage = MockBlobStorage(blobs)
    file_processor = MockFileProcessor()
    scanner = DirectoryScanner(blob_storage, file_processor)

    processed_files = []
    async def mock_process(file_content, source_pathname):
        processed_files.append(source_pathname)
    file_processor.process = mock_process
    
    await scanner.scan_and_process()

    assert len(processed_files) == 0


class MockDb:
    def __init__(self, rows):
        self.rows = rows
        self.executed = []

    async def fetch(self, query, *args):
        return self.rows

    async def execute(self, query, *args):
        self.executed.append((query, args))
        return 1


@pytest.mark.asyncio
async def test_db_driven_backfills_existing_md_without_reprocessing():
    blobs = [{
        "pathname": "njmtech-blob-api/yt-transcribe/youtube/abc123",
        "txt_url": "https://s3.example.com/njmtech-blob-api/yt-transcribe/youtube/abc123/yt-transcribe_youtube_abc123.txt",
        "md_url": "https://s3.example.com/njmtech-blob-api/yt-transcribe/youtube/abc123/yt-transcribe_youtube_abc123.md",
    }]
    db = MockDb([{
        "id": "item-1",
        "platform": "youtube",
        "video_id": "abc123",
        "transcript_url": blobs[0]["txt_url"],
        "notes_url": None,
    }])
    blob_storage = MockBlobStorage(blobs)
    file_processor = MockFileProcessor()

    called = []

    async def mock_process(file_content, source_pathname):
        called.append(source_pathname)
        return "https://s3.example.com/new.md"

    file_processor.process = mock_process
    scanner = DirectoryScanner(blob_storage, file_processor, db=db)

    stats = await scanner.scan_and_process()

    assert stats["backfilled"] == 1
    assert stats["processed"] == 0
    assert stats["failed"] == 0
    assert called == []
    assert len(db.executed) == 1
    assert db.executed[0][1][0] == blobs[0]["md_url"]
    assert db.executed[0][1][1] == "item-1"


@pytest.mark.asyncio
async def test_db_driven_processes_missing_md_and_updates_d1():
    txt_url = "https://s3.example.com/njmtech-blob-api/yt-transcribe/youtube/xyz999/yt-transcribe_youtube_xyz999.txt"
    generated_md = "https://s3.example.com/njmtech-blob-api/yt-transcribe/youtube/xyz999/yt-transcribe_youtube_xyz999.md"
    db = MockDb([{
        "id": "item-2",
        "platform": "youtube",
        "video_id": "xyz999",
        "transcript_url": txt_url,
        "notes_url": None,
    }])
    blob_storage = MockBlobStorage([])
    file_processor = MockFileProcessor()

    async def mock_process(file_content, source_pathname):
        assert file_content == "test transcript content"
        assert source_pathname.endswith("yt-transcribe/youtube/xyz999/yt-transcribe_youtube_xyz999.txt")
        return generated_md

    file_processor.process = mock_process
    scanner = DirectoryScanner(blob_storage, file_processor, db=db)

    stats = await scanner.scan_and_process()

    assert stats["processed"] == 1
    assert stats["backfilled"] == 0
    assert stats["failed"] == 0
    assert len(db.executed) == 1
    assert db.executed[0][1][0] == generated_md
    assert db.executed[0][1][1] == "item-2"


@pytest.mark.asyncio
async def test_db_driven_records_failures_instead_of_silent_success():
    txt_url = "https://s3.example.com/njmtech-blob-api/yt-transcribe/youtube/fail1/yt-transcribe_youtube_fail1.txt"
    db = MockDb([{
        "id": "item-3",
        "platform": "youtube",
        "video_id": "fail1",
        "transcript_url": txt_url,
        "notes_url": None,
    }])
    blob_storage = MockBlobStorage([])
    file_processor = MockFileProcessor()

    async def failing_process(file_content, source_pathname):
        raise RuntimeError("Workers AI 500")

    file_processor.process = failing_process
    scanner = DirectoryScanner(blob_storage, file_processor, db=db)

    stats = await scanner.scan_and_process()

    assert stats["processed"] == 0
    assert stats["failed"] == 1
    assert "Workers AI 500" in stats["errors"][0]
    assert db.executed == []
