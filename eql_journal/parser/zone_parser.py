"""Zone transition parsing while preserving the game's untouched name."""

from __future__ import annotations

import re
from datetime import datetime

from .events import ParsedEvent, ZoneChangedEvent

ZONE = re.compile(r"^(?:You have entered|You are now in) (?P<zone>.+?)[.]$", re.IGNORECASE)
TIER = re.compile(
    r"^(?P<base>.+?)\s*(?:\[(?P<label>(?:Tier|Difficulty|Challenge|Legends?)[^]]*)\]|\((?P<label2>(?:Tier|Difficulty|Challenge|Legends?)\s*[^)]+)\))$",
    re.IGNORECASE,
)


class ZoneParser:
    def parse(self, timestamp: datetime, message: str, raw_line: str, _player_name: str) -> ParsedEvent | None:
        if not (match := ZONE.match(message)):
            return None
        raw_zone = match.group("zone").strip()
        if tier := TIER.match(raw_zone):
            return ZoneChangedEvent(
                timestamp, raw_line, raw_zone, tier.group("base").strip(),
                (tier.group("label") or tier.group("label2")).strip(),
            )
        return ZoneChangedEvent(timestamp, raw_line, raw_zone)
