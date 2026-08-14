"""Connection ownership and default Windows data location."""

from __future__ import annotations

import os
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from .migrations import MIGRATIONS, migrate


def default_database_path() -> Path:
    root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    return root / "EQL Combat Journal" / "journal.sqlite3"


class Database:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_database_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.backup_path = self._backup_before_upgrade()
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.execute("PRAGMA journal_mode = WAL")
        self.connection.execute("PRAGMA synchronous = NORMAL")
        migrate(self.connection)

    def _backup_before_upgrade(self) -> Path | None:
        """Make a one-time safety copy before upgrading an existing schema."""

        if not self.path.is_file() or self.path.stat().st_size == 0:
            return None
        current_version = 0
        try:
            probe = sqlite3.connect(self.path)
            row = probe.execute("SELECT MAX(version) FROM schema_version").fetchone()
            current_version = int(row[0] or 0) if row else 0
            probe.close()
        except sqlite3.Error:
            current_version = 0
        if current_version >= len(MIGRATIONS):
            return None
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = self.path.with_name(
            f"{self.path.stem}.backup-before-schema-v{len(MIGRATIONS)}-{timestamp}{self.path.suffix}"
        )
        shutil.copy2(self.path, backup)
        return backup

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()
