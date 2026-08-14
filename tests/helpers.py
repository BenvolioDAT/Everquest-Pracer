from __future__ import annotations

from datetime import datetime


def line(message: str, second: int = 0) -> str:
    return f"[Thu Aug 13 18:00:{second:02d} 2026] {message}"

