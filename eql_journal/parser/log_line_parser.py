"""Top-level fail-safe parser pipeline."""

from __future__ import annotations

from collections.abc import Iterable

from .combat_parser import CombatParser
from .common import MEANINGFUL_WORDS, split_timestamp
from .events import ParsedEvent, UnknownMeaningfulEvent
from .healing_parser import HealingParser
from .loot_parser import LootParser
from .pet_parser import PetParser
from .zone_parser import ZoneParser


class LogLineParser:
    """Parse one raw line without allowing a malformed line to escape as an error."""

    def __init__(self, player_name: str) -> None:
        self.player_name = player_name.strip() or "You"
        self.parsers: Iterable[object] = (
            ZoneParser(), PetParser(), LootParser(), HealingParser(), CombatParser()
        )

    def parse_line(self, raw_line: str) -> ParsedEvent | None:
        timestamp, message = split_timestamp(raw_line)
        if timestamp is None or not message:
            return None
        for parser in self.parsers:
            try:
                event = parser.parse(timestamp, message, raw_line.rstrip("\r\n"), self.player_name)  # type: ignore[attr-defined]
            except (ValueError, IndexError, AttributeError, OverflowError):
                # A single odd line or parser regression must never stop live tailing.
                continue
            if event is not None:
                return event
        if MEANINGFUL_WORDS.search(message):
            return UnknownMeaningfulEvent(timestamp, raw_line.rstrip("\r\n"), message)
        return None
