"""Combat-specific message patterns."""

from __future__ import annotations

import re
from datetime import datetime

from .common import actor_is_player, clean_name
from .events import (
    CastProblemEvent,
    DamageCategory,
    DamageDealtEvent,
    DamageTakenEvent,
    KillEvent,
    MissEvent,
    ParsedEvent,
    SpellCastEvent,
    SpellResistEvent,
)

MELEE_VERBS = "hit|hits|slash|slashes|crush|crushes|pierce|pierces|maul|mauls|claw|claws|bite|bites"
SKILL_VERBS = "kick|kicks|bash|bashes|backstab|backstabs|frenzy|frenzies|strike|strikes"

MELEE = re.compile(
    rf"^(?P<actor>You|[\w' `-]+?) (?P<verb>{MELEE_VERBS}|{SKILL_VERBS}) "
    r"(?P<target>.+?) for (?P<amount>[\d,]+) points? of damage(?:\s*\((?P<crit>Critical)[^)]*\))?[.!]?$",
    re.IGNORECASE,
)
PLAYER_MELEE_CLASSIC = re.compile(
    rf"^You (?P<verb>{MELEE_VERBS}|{SKILL_VERBS}) (?P<target>.+?) for "
    r"(?P<amount>[\d,]+) points? of damage[.!]?(?P<crit>.*critical.*)?$",
    re.IGNORECASE,
)
SPELL = re.compile(
    r"^(?P<owner>Your|[\w' `-]+?'s) (?P<spell>.+?) "
    r"(?:hits?|strikes?|burns?|freezes?) (?P<target>.+?) for (?P<amount>[\d,]+) "
    r"points? of(?: (?P<school>\w+))? damage(?:\s*\((?P<crit>Critical)[^)]*\))?[.!]?$",
    re.IGNORECASE,
)
DOT = re.compile(
    r"^(?P<target>.+?) has taken (?P<amount>[\d,]+) damage from "
    r"(?P<owner>your|[\w' `-]+?'s) (?P<spell>.+?)[.!]?$",
    re.IGNORECASE,
)
DAMAGE_SHIELD = re.compile(
    r"^(?P<target>.+?) (?:is|was) hit by (?P<actor>YOUR|[\w' `-]+?'s) "
    r"(?P<spell>.+?) for (?P<amount>[\d,]+) points? of damage[.!]?$",
    re.IGNORECASE,
)
MISS = re.compile(
    r"^(?P<actor>You|[\w' `-]+?) (?:try|tries) to (?:hit|slash|crush|pierce) "
    r"(?P<target>.+?), but (?P<result>miss|misses|are dodged|is dodged|are parried|is parried)[.!]$",
    re.IGNORECASE,
)
MISS_SHORT = re.compile(
    r"^(?P<actor>You|[\w' `-]+?) misses (?P<target>.+?)[.!]$", re.IGNORECASE
)
KILL = re.compile(r"^(?P<killer>You|[\w' `-]+?) (?:have|has) slain (?P<mob>.+?)[!]$", re.IGNORECASE)
KILL_REVERSE = re.compile(r"^(?P<mob>.+?) has been slain by (?P<killer>.+?)[!.]$", re.IGNORECASE)
CAST = re.compile(r"^You begin casting (?P<spell>.+?)[.]$", re.IGNORECASE)
RESIST = re.compile(
    r"^(?:(?P<target>.+?) resisted (?:(?P<owner>your|.+?'s) )?(?P<spell>.+?)|Your target resisted the spell)[.!]$",
    re.IGNORECASE,
)


class CombatParser:
    """Convert combat messages to typed events for one selected player."""

    def parse(self, timestamp: datetime, message: str, raw_line: str, player_name: str) -> ParsedEvent | None:
        # Check damage shields before generic melee: "is hit by" contains a
        # melee verb but describes reflected damage, not the target attacking.
        if match := DAMAGE_SHIELD.match(message):
            owner = match.group("actor")
            actor = "You" if owner.casefold() == "your" else owner[:-2]
            target = clean_name(match.group("target"))
            return DamageDealtEvent(
                timestamp, raw_line, actor, target, int(match.group("amount").replace(",", "")),
                DamageCategory.DAMAGE_SHIELD, clean_name(match.group("spell")), False, False,
            )

        match = MELEE.match(message) or PLAYER_MELEE_CLASSIC.match(message)
        if match:
            actor = clean_name(match.group("actor") if "actor" in match.groupdict() else "You")
            target = clean_name(match.group("target"))
            verb = match.group("verb").casefold()
            category = DamageCategory.SKILL if verb in SKILL_VERBS.split("|") else DamageCategory.MELEE
            event_type = DamageTakenEvent if actor_is_player(target, player_name) else DamageDealtEvent
            return event_type(
                timestamp, raw_line, actor, target, int(match.group("amount").replace(",", "")),
                category, verb.title(), bool(match.groupdict().get("crit")), False,
            )

        if match := SPELL.match(message):
            owner = match.group("owner")
            actor = "You" if owner.casefold() == "your" else owner[:-2]
            target = clean_name(match.group("target"))
            event_type = DamageTakenEvent if actor_is_player(target, player_name) else DamageDealtEvent
            return event_type(
                timestamp, raw_line, actor, target, int(match.group("amount").replace(",", "")),
                DamageCategory.SPELL, clean_name(match.group("spell")), bool(match.group("crit")), False,
            )

        if match := DOT.match(message):
            owner = match.group("owner")
            actor = "You" if owner.casefold() == "your" else owner[:-2]
            target = clean_name(match.group("target"))
            event_type = DamageTakenEvent if actor_is_player(target, player_name) else DamageDealtEvent
            return event_type(
                timestamp, raw_line, actor, target, int(match.group("amount").replace(",", "")),
                DamageCategory.DOT, clean_name(match.group("spell")), False, True,
            )

        for pattern in (MISS, MISS_SHORT):
            if match := pattern.match(message):
                result = match.groupdict().get("result", "miss")
                return MissEvent(
                    timestamp, raw_line, clean_name(match.group("actor")), clean_name(match.group("target")),
                    "dodg" in result.casefold() or "parr" in result.casefold(),
                )

        for pattern in (KILL, KILL_REVERSE):
            if match := pattern.match(message):
                return KillEvent(timestamp, raw_line, clean_name(match.group("mob")), clean_name(match.group("killer")))

        if match := CAST.match(message):
            return SpellCastEvent(timestamp, raw_line, "You", clean_name(match.group("spell")))
        if message.casefold() == "your spell fizzles!":
            return CastProblemEvent(timestamp, raw_line, "fizzle")
        if "spell is interrupted" in message.casefold():
            return CastProblemEvent(timestamp, raw_line, "interrupted")
        if match := RESIST.match(message):
            owner = match.groupdict().get("owner")
            caster = "You" if owner and owner.casefold() == "your" else None
            return SpellResistEvent(
                timestamp, raw_line, caster, match.groupdict().get("target"), match.groupdict().get("spell")
            )
        return None
