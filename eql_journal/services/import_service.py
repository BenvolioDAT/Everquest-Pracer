"""Historical log importing with duplicate-file protection."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

from eql_journal.journal_engine import JournalEngine

ProgressCallback = Callable[[int, int], None]


def file_fingerprint(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class DuplicateImportError(ValueError):
    pass


class ImportService:
    def __init__(self, engine: JournalEngine) -> None:
        self.engine = engine

    def import_log(self, path: str | Path, progress: ProgressCallback | None = None) -> int:
        source_path = Path(path)
        fingerprint = file_fingerprint(source_path)
        if self.engine.repository.import_exists(fingerprint):
            raise DuplicateImportError("This exact log file has already been imported.")
        total_bytes = source_path.stat().st_size
        processed_bytes = 0
        line_count = 0
        with source_path.open("rb") as source:
            for raw_line in source:
                processed_bytes += len(raw_line)
                decoded_line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
                if decoded_line:
                    line_count += 1
                    self.engine.process_line(decoded_line)
                if progress and (line_count % 1000 == 0 or processed_bytes == total_bytes):
                    progress(processed_bytes, total_bytes)
        self.engine.flush()
        self.engine.repository.record_import(fingerprint, str(source_path.resolve()), line_count)
        return line_count
