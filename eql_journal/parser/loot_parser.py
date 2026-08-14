"""Loot and automatic loot-handling parser."""

from __future__ import annotations

import re
from datetime import datetime

from .common import clean_name
from .events import LootEvent, LootHandling, LootMergeEvent, ParsedEvent

LOOTED_ITEM = r"(?:(?P<quantity>[\d,]+)(?:\s+x)?\s+|(?:(?:an?|the)\s+))?(?P<item>.+?)"
CORPSE_SOURCE = r"(?P<source>.+?)'s corpse"

REAL_PATTERNS: tuple[tuple[re.Pattern[str], LootHandling], ...] = (
    (re.compile(
        rf"^You have looted {LOOTED_ITEM} from {CORPSE_SOURCE}[.]?$", re.IGNORECASE),
     LootHandling.NORMAL),
    (re.compile(
        rf"^You looted {LOOTED_ITEM} from {CORPSE_SOURCE} and sold it for (?P<sale_coin>.+?)[.]?$",
        re.IGNORECASE), LootHandling.AUTO_SOLD),
    (re.compile(
        rf"^You looted {LOOTED_ITEM} from {CORPSE_SOURCE} and stored it in your (?P<destination>.+?)[.]?$",
        re.IGNORECASE), LootHandling.AUTO_STORED),
    (re.compile(
        rf"^You looted {LOOTED_ITEM} from {CORPSE_SOURCE} to create (?:an? |the )?(?P<resulting_item>.+?)[.]?$",
        re.IGNORECASE), LootHandling.UPGRADE),
)

LEGACY_PATTERNS: tuple[tuple[re.Pattern[str], LootHandling], ...] = (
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
        unwrapped = message[2:-2].strip() if message.startswith("--") and message.endswith("--") else message
        merge = re.match(
            r"^You have successfully merged two items together to create a new item: (?P<item>.+?)[.]?$",
            unwrapped,
            re.IGNORECASE,
        )
        if merge:
            return LootMergeEvent(timestamp, raw_line, clean_name(merge.group("item")))

        for pattern, handling in REAL_PATTERNS:
            if not (match := pattern.match(unwrapped)):
                continue
            values = match.groupdict()
            return LootEvent(
                timestamp=timestamp,
                raw_line=raw_line,
                item=clean_name(values["item"]),
                quantity=int((values.get("quantity") or "1").replace(",", "")),
                source_creature=clean_name(values["source"]),
                handling=handling,
                sale_coin=clean_name(values["sale_coin"]) if values.get("sale_coin") else None,
                storage_destination=clean_name(values["destination"]) if values.get("destination") else None,
                resulting_item=clean_name(values["resulting_item"]) if values.get("resulting_item") else None,
            )

        for pattern, handling in LEGACY_PATTERNS:
            if not (match := pattern.match(unwrapped)):
                continue
            values = match.groupdict()
            quantity = int((values.get("quantity") or "1").replace(",", ""))
            item = values.get("upgrade") or values["item"]
            source = values.get("source")
            # Preserve the first release's legacy upgrade interpretation while
            # real Legends "to create" messages keep the original corpse drop.
            return LootEvent(timestamp, raw_line, clean_name(item), quantity,
                             clean_name(source) if source else None, handling,
                             resulting_item=clean_name(values["upgrade"]) if values.get("upgrade") else None)
        return None
