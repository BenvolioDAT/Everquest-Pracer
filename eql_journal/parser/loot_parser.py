"""Loot and automatic loot-handling parser."""

from __future__ import annotations

import re
from datetime import datetime

from .common import clean_name
from .events import LootEvent, LootHandling, ParsedEvent

PATTERNS: tuple[tuple[re.Pattern[str], LootHandling], ...] = (
    (re.compile(
        r"^You (?:have )?looted (?:(?P<quantity>[\d,]+) x )?(?:an? |the )?(?P<item>.+?) "
        r"from (?:the )?corpse of (?P<source>.+?)[.!]$", re.IGNORECASE), LootHandling.NORMAL),
    (re.compile(
        r"^You receive (?:(?P<quantity>[\d,]+) )?(?P<item>.+?) from (?:the corpse of )?(?P<source>.+?)[.!]$",
        re.IGNORECASE), LootHandling.NORMAL),
    (re.compile(
        r"^(?:Looted item|You loot): (?P<item>.+?)(?: \((?P<quantity>[\d,]+)\))? from (?P<source>.+?)[.]?$",
        re.IGNORECASE), LootHandling.NORMAL),
    (re.compile(
        r"^(?P<item>.+?)(?: x(?P<quantity>[\d,]+))? (?:was|were|is|are) automatically sold(?: for .+?)?(?: from (?P<source>.+?))?[.!]$",
        re.IGNORECASE), LootHandling.AUTO_SOLD),
    (re.compile(
        r"^(?P<item>.+?)(?: x(?P<quantity>[\d,]+))? (?:was|were|is|are) automatically stored(?: from (?P<source>.+?))?[.!]$",
        re.IGNORECASE), LootHandling.AUTO_STORED),
    (re.compile(
        r"^(?P<item>.+?) (?:was|is) upgraded (?:to|into) (?P<upgrade>.+?)(?: from (?P<source>.+?))?[.!]$",
        re.IGNORECASE), LootHandling.UPGRADE),
)


class LootParser:
    def parse(self, timestamp: datetime, message: str, raw_line: str, _player_name: str) -> ParsedEvent | None:
        for pattern, handling in PATTERNS:
            if not (match := pattern.match(message)):
                continue
            values = match.groupdict()
            quantity = int((values.get("quantity") or "1").replace(",", ""))
            item = values.get("upgrade") or values["item"]
            source = values.get("source")
            return LootEvent(
                timestamp, raw_line, clean_name(item), quantity,
                clean_name(source) if source else None, handling,
            )
        return None
