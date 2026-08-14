"""Pure helpers for classifying unknown lines in the diagnostics screen."""

from __future__ import annotations

import re

FILTERS = ("All Unknown", "Combat-like", "Healing-like", "Loot-like", "Pet-like", "Zone-like")

PATTERNS = {
    "Combat-like": re.compile(
        r"\b(?:damage|non-melee|hit|slash|crush|pierce|kick|bash|backstab|miss|dodge|parry|riposte|spell|resist|slain)\b",
        re.IGNORECASE,
    ),
    "Healing-like": re.compile(r"\b(?:heal|healed|healing|hit points|regenerat|rejuvenat)\b", re.IGNORECASE),
    "Loot-like": re.compile(r"\b(?:looted|loot|corpse|sold it|stored it|merged|to create)\b", re.IGNORECASE),
    "Pet-like": re.compile(r"\b(?:pet|charm|leader|master|told you|blinks|moans)\b", re.IGNORECASE),
    "Zone-like": re.compile(r"\b(?:entered|zone|zoning|now in)\b", re.IGNORECASE),
}


def matches_filter(raw_line: str, selected_filter: str) -> bool:
    if selected_filter == "All Unknown":
        return True
    pattern = PATTERNS.get(selected_filter)
    return bool(pattern and pattern.search(raw_line))

