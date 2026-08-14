"""Reliable incremental tailing for a log that may vanish, truncate, or rotate."""

from __future__ import annotations

import os
import re
from pathlib import Path

LOG_FILENAME = re.compile(r"^eqlog_(?P<character>.+?)_(?P<server>.+)\.txt$", re.IGNORECASE)


def infer_log_identity(path: str | Path) -> tuple[str | None, str | None]:
    """Infer character and server only from the conventional eqlog filename."""

    match = LOG_FILENAME.match(Path(path).name)
    if not match:
        return None, None
    return match.group("character"), match.group("server")


class IncrementalLogReader:
    """Poll newly appended complete lines without rereading old content."""

    def __init__(self, encoding: str = "utf-8") -> None:
        self.encoding = encoding
        self.path: Path | None = None
        self.position = 0
        self.file_identity: tuple[int, int] | None = None
        self.partial = b""
        self.anchor = b""
        self.running = False

    def select(self, path: str | Path, *, start_at_end: bool = True) -> None:
        selected = Path(path)
        if not selected.is_file():
            raise FileNotFoundError(selected)
        stat = selected.stat()
        self.path = selected
        self.file_identity = self._identity(stat)
        self.position = stat.st_size if start_at_end else 0
        self.partial = b""
        self.anchor = b""
        if self.position:
            with selected.open("rb") as log_file:
                log_file.seek(max(0, self.position - 64))
                self.anchor = log_file.read(self.position - log_file.tell())

    @staticmethod
    def _identity(stat: os.stat_result) -> tuple[int, int]:
        return int(stat.st_dev), int(stat.st_ino)

    def start(self) -> None:
        if self.path is None:
            raise RuntimeError("Select a log before starting monitoring")
        self.running = True

    def stop(self) -> None:
        self.running = False

    @property
    def file_size(self) -> int | None:
        if self.path is None:
            return None
        try:
            return self.path.stat().st_size
        except (FileNotFoundError, PermissionError, OSError):
            return None

    def poll(self) -> list[str]:
        if not self.running or self.path is None:
            return []
        try:
            stat = self.path.stat()
        except (FileNotFoundError, PermissionError, OSError):
            return []

        identity = self._identity(stat)
        replaced = self.file_identity is not None and identity != self.file_identity
        truncated = stat.st_size < self.position
        rewritten = False
        if not replaced and not truncated and self.position and self.anchor:
            try:
                with self.path.open("rb") as log_file:
                    log_file.seek(self.position - len(self.anchor))
                    rewritten = log_file.read(len(self.anchor)) != self.anchor
            except (FileNotFoundError, PermissionError, OSError):
                return []
        if replaced or truncated or rewritten:
            self.position = 0
            self.partial = b""
            self.anchor = b""
            self.file_identity = identity
        if stat.st_size <= self.position:
            return []

        try:
            with self.path.open("rb") as log_file:
                log_file.seek(self.position)
                chunk = log_file.read()
                self.position = log_file.tell()
        except (FileNotFoundError, PermissionError, OSError):
            return []
        if not chunk:
            return []

        self.anchor = (self.anchor + chunk)[-64:]

        pieces = (self.partial + chunk).splitlines(keepends=True)
        self.partial = b""
        if pieces and not pieces[-1].endswith((b"\n", b"\r")):
            self.partial = pieces.pop()
        return [piece.rstrip(b"\r\n").decode(self.encoding, errors="replace") for piece in pieces]


def find_common_log_files() -> list[Path]:
    """Search common Windows EQ installations without scanning whole drives."""

    home = Path.home()
    candidates = (
        Path("C:/Users/Public/Daybreak Game Company/Installed Games/EverQuest Legends/Logs"),
        Path("C:/Users/Public/Daybreak Game Company/Installed Games/EverQuest/Logs"),
        home / "Documents" / "EverQuest" / "Logs",
        home / "Documents" / "EverQuest Legends" / "Logs",
        home / "EverQuest" / "Logs",
        Path("C:/EverQuest/Logs"),
        Path("C:/Program Files (x86)/EverQuest/Logs"),
        Path("C:/Program Files/EverQuest/Logs"),
        Path("C:/Program Files (x86)/Steam/steamapps/common/EverQuest Legends/Logs"),
        Path("C:/Program Files/Steam/steamapps/common/EverQuest Legends/Logs"),
        Path("C:/Program Files (x86)/Steam/steamapps/common/EverQuest/Logs"),
    )
    results: list[Path] = []
    for directory in candidates:
        try:
            results.extend(path for path in directory.glob("eqlog_*_*.txt") if path.is_file())
        except (PermissionError, OSError):
            continue
    return sorted(set(results), key=lambda path: path.stat().st_mtime if path.exists() else 0, reverse=True)
