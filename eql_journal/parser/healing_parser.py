"""Healing message patterns."""

from __future__ import annotations

import re
from datetime import datetime

from .common import actor_is_player, clean_name
from .events import HealDoneEvent, HealReceivedEvent, ParsedEvent

HEAL_PATTERNS: tuple[tuple[re.Pattern[str], bool], ...] = (
    (re.compile(
        r"^(?P<healer>You|[\w' `-]+?) healed (?P<target>.+?) over time for "
        r"(?P<actual>[\d,]+)(?: \((?P<attempted>[\d,]+)\))? hit points?"
        r"(?: by (?P<spell>.+?))?[.!]$", re.IGNORECASE), True),
    (re.compile(
        r"^(?P<healer>You|[\w' `-]+?) healed (?P<target>.+?) for "
        r"(?P<actual>[\d,]+)(?: \((?P<attempted>[\d,]+)\))? hit points?"
        r"(?: by (?P<spell>.+?))?(?: \((?P<attempted_legacy>[\d,]+) attempted\))?[.!]$",
        re.IGNORECASE), False),
    (re.compile(
        r"^(?P<target>You) have been healed for (?P<actual>[\d,]+) hit points?[.!]$",
        re.IGNORECASE), False),
    (re.compile(
        r"^(?P<owner>Your|[\w' `-]+?'s) (?P<spell>.+?) healed (?P<target>.+?) for "
        r"(?P<actual>[\d,]+) hit points?(?: \((?P<attempted>[\d,]+) attempted\))?[.!]$",
        re.IGNORECASE), False),
    (re.compile(
        r"^(?P<target>.+?) receives (?P<actual>[\d,]+) hit points? from "
        r"(?P<owner>your|[\w' `-]+?'s) (?P<spell>.+?)[.!]$",
        re.IGNORECASE), True),
)

LEGACY_HEAL_PATTERNS = (
    re.compile(
        r"^(?P<healer>You|[\w' `-]+?) healed (?P<target>.+?) for (?P<actual>[\d,]+) "
        r"hit points?(?: by (?P<spell>.+?))?(?: \((?P<attempted>[\d,]+) attempted\))?[.!]$",
        re.IGNORECASE,
    ),
)
NON_NUMERIC_TICK = re.compile(
    r"^(?P<target>.+?) (?:feels|is) (?:regenerated|renewed|rejuvenated) by "
    r"(?P<owner>your|[\w' `-]+?'s) (?P<spell>.+?)[.!]$",
    re.IGNORECASE,
)


class HealingParser:
    def parse(self, timestamp: datetime, message: str, raw_line: str, player_name: str) -> ParsedEvent | None:
        for pattern, is_hot in HEAL_PATTERNS:
            if not (match := pattern.match(message)):
                continue
            values = match.groupdict()
            owner = values.get("owner")
            healer = values.get("healer") or (
                "You" if owner and owner.casefold() == "your" else owner[:-2] if owner else "Unknown"
            )
            target = clean_name(values["target"])
            actual = int(values["actual"].replace(",", ""))
            attempted = values.get("attempted") or values.get("attempted_legacy")
            event_type = HealReceivedEvent if actor_is_player(target, player_name) and not actor_is_player(healer, player_name) else HealDoneEvent
            return event_type(
                timestamp, raw_line, clean_name(healer), target, actual,
                int(attempted.replace(",", "")) if attempted else None,
                clean_name(values["spell"]) if values.get("spell") else None,
                is_hot,
            )
        for pattern in LEGACY_HEAL_PATTERNS:
            if match := pattern.match(message):
                values = match.groupdict()
                attempted = values.get("attempted")
                return HealDoneEvent(
                    timestamp, raw_line, clean_name(values["healer"]), clean_name(values["target"]),
                    int(values["actual"].replace(",", "")),
                    int(attempted.replace(",", "")) if attempted else None,
                    clean_name(values["spell"]) if values.get("spell") else None,
                )
        if match := NON_NUMERIC_TICK.match(message):
            owner = match.group("owner")
            healer = "You" if owner.casefold() == "your" else owner[:-2]
            target = clean_name(match.group("target"))
            event_type = HealReceivedEvent if actor_is_player(target, player_name) and not actor_is_player(healer, player_name) else HealDoneEvent
            return event_type(timestamp, raw_line, healer, target, None, None, clean_name(match.group("spell")), True)
        return None
