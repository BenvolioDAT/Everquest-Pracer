"""Shared parsing helpers."""

from __future__ import annotations

import re
from datetime import datetime

TIMESTAMP_PATTERN = re.compile(r"^\[(?P<stamp>[^]]+)]\s*(?P<message>.*)$")


def split_timestamp(raw_line: str) -> tuple[datetime | None, str]:
    """Return an EQL timestamp and message without ever raising.

    EverQuest traditionally uses an English, non-zero-padded day such as
    ``[Thu Aug  7 21:05:09 2026]``.  Some tools normalize it to one space, so
    both forms are accepted.
    """

    line = raw_line.rstrip("\r\n")
    match = TIMESTAMP_PATTERN.match(line)
    if not match:
        return None, line
    stamp = " ".join(match.group("stamp").split())
    for date_format in ("%a %b %d %H:%M:%S %Y", "%a %b %d %H:%M:%S"):
        try:
            parsed = datetime.strptime(stamp, date_format)
            if date_format.endswith("%S"):
                parsed = parsed.replace(year=datetime.now().year)
            return parsed, match.group("message").strip()
        except ValueError:
            continue
    return None, match.group("message").strip()


def clean_name(value: str) -> str:
    return value.strip().rstrip(".! ").strip('"')


def actor_is_player(actor: str, player_name: str) -> bool:
    return actor.casefold() in {"you", "your", player_name.casefold()}


MEANINGFUL_WORDS = re.compile(
    r"\b(?:damage|non-melee|hit|slash|crush|pierce|kick|bash|backstab|heal|healed|"
    r"loot|looted|corpse|sold|stored|merged|slain|killed|spell|cast|sing|resist|"
    r"miss|dodge|parry|riposte|rune|absorb|charm|pet|leader|entered|zone)\b",
    re.IGNORECASE,
)
