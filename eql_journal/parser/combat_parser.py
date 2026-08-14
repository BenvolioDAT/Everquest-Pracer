"""Combat and spell-casting patterns for real EverQuest Legends messages."""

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

# Phrases are longest-first so "frenzy on" is not partially consumed.
VERBS = (
    "frenzies on", "frenzy on", "backstabs", "backstab", "pierces", "pierce",
    "slashes", "slash", "crushes", "crush", "punches", "punch", "cleaves",
    "cleave", "smashes", "smash", "strikes", "strike", "frenzies", "frenzy",
    "shoots", "shoot", "slices", "slice", "rends", "rend", "slams", "slam",
    "reaves", "reave", "smites", "smite", "kicks", "kick", "bashes", "bash",
    "bites", "bite", "claws", "claw", "mauls", "maul", "gores", "gore",
    "stings", "sting", "hits", "hit",
)
VERB_PATTERN = "|".join(re.escape(value) for value in VERBS)
SKILL_VERBS = {
    "kick", "kicks", "bash", "bashes", "backstab", "backstabs", "frenzy",
    "frenzies", "frenzy on", "frenzies on", "strike", "strikes", "slam",
    "slams", "shoot", "shoots",
}

ANNOTATION = r"(?:[.!]\s*)?(?:\((?P<annotation>[^)]+)\))?[.!]?$"

# Damage shields must precede generic verb parsing because "is hit by" contains
# a melee verb but describes reflected damage.
LEGACY_DAMAGE_SHIELD = re.compile(
    r"^(?P<target>.+?) (?:is|was) hit by (?P<owner>YOUR|[\w' `-]+?'s) "
    r"(?P<effect>.+?) for (?P<amount>[\d,]+) points? of damage[.!]?$",
    re.IGNORECASE,
)
LEGENDS_DAMAGE_SHIELD = re.compile(
    r"^(?P<target>.+?) is burned by (?P<owner>YOUR|[\w' `-]+?'s) "
    r"(?P<effect>.+?) for (?P<amount>[\d,]+) points? of non-melee damage[.!]?$",
    re.IGNORECASE,
)
INCOMING_BURN = re.compile(
    r"^(?P<target>YOU|You|you) (?:is|are) burned by (?P<effect>.+?) for "
    r"(?P<amount>[\d,]+) points? of non-melee damage[.!]$",
    re.IGNORECASE,
)

LEGACY_NAMED_SPELL = re.compile(
    r"^(?P<owner>Your|[\w' `-]+?'s) (?P<spell>.+?) "
    r"(?:hits?|strikes?|burns?|freezes?) (?P<target>.+?) for (?P<amount>[\d,]+) "
    r"points? of(?: (?P<school>\w+))? damage(?:\s*\((?P<annotation>[^)]*)\))?[.!]?$",
    re.IGNORECASE,
)
SCHOOL_DAMAGE = re.compile(
    rf"^(?P<actor>.+?) (?P<verb>{VERB_PATTERN}) (?P<target>.+?) for "
    r"(?P<amount>[\d,]+) points? of (?P<school>.+?) damage"
    r"(?: by (?P<spell>.+?))?" + ANNOTATION,
    re.IGNORECASE,
)
MELEE = re.compile(
    rf"^(?P<actor>.+?) (?P<verb>{VERB_PATTERN}) (?P<target>.+?) for "
    r"(?P<amount>[\d,]+) points? of damage" + ANNOTATION,
    re.IGNORECASE,
)

PLAYER_DOT = re.compile(
    r"^(?P<target>.+?) has taken (?P<amount>[\d,]+) damage from "
    r"(?P<owner>your|[\w' `-]+?'s) (?P<spell>.+?)[.!]?$",
    re.IGNORECASE,
)
ACTOR_DOT = re.compile(
    r"^(?P<target>.+?) has taken (?P<amount>[\d,]+) damage from "
    r"(?P<spell>.+?) by (?P<actor>.+?)[.!]?$",
    re.IGNORECASE,
)
INCOMING_DOT = re.compile(
    r"^(?P<target>You|YOU|you) have taken (?P<amount>[\d,]+) damage from "
    r"(?P<spell>.+?) by (?P<actor>.+?)[.!]?$",
    re.IGNORECASE,
)

MISS = re.compile(
    rf"^(?P<actor>.+?) (?:try|tries) to (?P<verb>{VERB_PATTERN}) "
    r"(?P<target>.+?), but (?P<result>.+?)[.!]$",
    re.IGNORECASE,
)
MISS_SHORT = re.compile(r"^(?P<actor>.+?) misses (?P<target>.+?)[.!]$", re.IGNORECASE)

KILL = re.compile(r"^(?P<killer>You|.+?) (?:have|has) slain (?P<mob>.+?)[!]$", re.IGNORECASE)
KILL_REVERSE = re.compile(r"^(?P<mob>.+?) has been slain by (?P<killer>.+?)[!.]$", re.IGNORECASE)
CAST = re.compile(
    r"^You (?:begin casting|begin to sing|begin singing) (?P<spell>.+?)[.]$",
    re.IGNORECASE,
)
INTERRUPTED = re.compile(r"^Your (?P<spell>.+?) spell is interrupted[.]$", re.IGNORECASE)
FIZZLE = re.compile(r"^Your (?P<spell>.+?) spell fizzles[!]$", re.IGNORECASE)
RESIST = re.compile(
    r"^(?:(?P<target>.+?) resisted (?:(?P<owner>your|.+?'s) )?(?P<spell>.+?)|Your target resisted the spell)[.!]$",
    re.IGNORECASE,
)


def _owner_actor(owner: str) -> str:
    return "You" if owner.casefold() in {"your", "your"} else owner[:-2]


def _annotation_values(match: re.Match[str]) -> tuple[str | None, bool]:
    annotation = match.groupdict().get("annotation")
    annotation = clean_name(annotation) if annotation else None
    return annotation, bool(annotation and annotation.casefold() == "critical")


def _miss_outcome(result: str) -> tuple[str, bool] | None:
    lowered = result.casefold()
    for outcome, tokens in (
        ("riposte", ("riposte",)),
        ("parry", ("parry", "parries")),
        ("dodge", ("dodge", "dodges")),
        ("absorbed", ("absorb", "rune", "magical skin")),
        ("miss", ("miss", "misses")),
    ):
        if any(token in lowered for token in tokens):
            return outcome, outcome != "miss"
    return None


class CombatParser:
    """Convert combat messages to typed events for one selected player."""

    def parse(self, timestamp: datetime, message: str, raw_line: str, player_name: str) -> ParsedEvent | None:
        for pattern in (LEGENDS_DAMAGE_SHIELD, LEGACY_DAMAGE_SHIELD):
            if match := pattern.match(message):
                owner = match.group("owner")
                return DamageDealtEvent(
                    timestamp=timestamp, raw_line=raw_line, actor=_owner_actor(owner),
                    target=clean_name(match.group("target")),
                    amount=int(match.group("amount").replace(",", "")),
                    category=DamageCategory.DAMAGE_SHIELD,
                    ability=clean_name(match.group("effect")),
                )

        if match := INCOMING_BURN.match(message):
            return DamageTakenEvent(
                timestamp=timestamp, raw_line=raw_line, actor="Unknown",
                target=clean_name(match.group("target")), amount=int(match.group("amount").replace(",", "")),
                category=DamageCategory.SPELL, ability=clean_name(match.group("effect")), school="non-melee",
            )

        if match := LEGACY_NAMED_SPELL.match(message):
            owner = match.group("owner")
            actor = _owner_actor(owner)
            target = clean_name(match.group("target"))
            annotation, critical = _annotation_values(match)
            event_type = DamageTakenEvent if actor_is_player(target, player_name) else DamageDealtEvent
            return event_type(
                timestamp=timestamp, raw_line=raw_line, actor=actor, target=target,
                amount=int(match.group("amount").replace(",", "")), category=DamageCategory.SPELL,
                ability=clean_name(match.group("spell")), critical=critical,
                school=match.group("school").casefold() if match.group("school") else None,
                annotation=annotation,
            )

        if match := INCOMING_DOT.match(message):
            return DamageTakenEvent(
                timestamp=timestamp, raw_line=raw_line, actor=clean_name(match.group("actor")),
                target=clean_name(match.group("target")), amount=int(match.group("amount").replace(",", "")),
                category=DamageCategory.DOT, ability=clean_name(match.group("spell")), is_dot=True,
            )

        if match := PLAYER_DOT.match(message):
            owner = match.group("owner")
            actor = _owner_actor(owner)
            target = clean_name(match.group("target"))
            event_type = DamageTakenEvent if actor_is_player(target, player_name) else DamageDealtEvent
            return event_type(
                timestamp=timestamp, raw_line=raw_line, actor=actor, target=target,
                amount=int(match.group("amount").replace(",", "")), category=DamageCategory.DOT,
                ability=clean_name(match.group("spell")), is_dot=True,
            )

        if match := ACTOR_DOT.match(message):
            actor = clean_name(match.group("actor"))
            target = clean_name(match.group("target"))
            event_type = DamageTakenEvent if actor_is_player(target, player_name) else DamageDealtEvent
            return event_type(
                timestamp=timestamp, raw_line=raw_line, actor=actor, target=target,
                amount=int(match.group("amount").replace(",", "")), category=DamageCategory.DOT,
                ability=clean_name(match.group("spell")), is_dot=True,
            )

        if match := SCHOOL_DAMAGE.match(message):
            actor = clean_name(match.group("actor"))
            target = clean_name(match.group("target"))
            school = clean_name(match.group("school")).casefold()
            spell = match.group("spell")
            annotation, critical = _annotation_values(match)
            ability = clean_name(spell) if spell else (
                "Non-melee Damage" if school == "non-melee" else f"{school.title()} Damage"
            )
            event_type = DamageTakenEvent if actor_is_player(target, player_name) else DamageDealtEvent
            return event_type(
                timestamp=timestamp, raw_line=raw_line, actor=actor, target=target,
                amount=int(match.group("amount").replace(",", "")), category=DamageCategory.SPELL,
                ability=ability, critical=critical, school=school, annotation=annotation,
            )

        if match := MELEE.match(message):
            actor = clean_name(match.group("actor"))
            target = clean_name(match.group("target"))
            verb = match.group("verb").casefold()
            annotation, critical = _annotation_values(match)
            category = DamageCategory.SKILL if verb in SKILL_VERBS else DamageCategory.MELEE
            event_type = DamageTakenEvent if actor_is_player(target, player_name) else DamageDealtEvent
            return event_type(
                timestamp=timestamp, raw_line=raw_line, actor=actor, target=target,
                amount=int(match.group("amount").replace(",", "")), category=category,
                ability=verb.title(), critical=critical, annotation=annotation,
            )

        if match := MISS.match(message):
            if outcome := _miss_outcome(match.group("result")):
                return MissEvent(
                    timestamp, raw_line, clean_name(match.group("actor")), clean_name(match.group("target")),
                    outcome[1], outcome[0],
                )
        if match := MISS_SHORT.match(message):
            return MissEvent(timestamp, raw_line, clean_name(match.group("actor")), clean_name(match.group("target")))

        for pattern in (KILL, KILL_REVERSE):
            if match := pattern.match(message):
                return KillEvent(timestamp, raw_line, clean_name(match.group("mob")), clean_name(match.group("killer")))

        if match := CAST.match(message):
            return SpellCastEvent(timestamp, raw_line, "You", clean_name(match.group("spell")))
        if match := INTERRUPTED.match(message):
            return CastProblemEvent(timestamp, raw_line, "interrupted", clean_name(match.group("spell")))
        if match := FIZZLE.match(message):
            return CastProblemEvent(timestamp, raw_line, "fizzle", clean_name(match.group("spell")))
        if message.casefold() == "your spell fizzles!":
            return CastProblemEvent(timestamp, raw_line, "fizzle")
        if match := RESIST.match(message):
            owner = match.groupdict().get("owner")
            caster = "You" if owner and owner.casefold() == "your" else None
            return SpellResistEvent(
                timestamp, raw_line, caster, match.groupdict().get("target"), match.groupdict().get("spell")
            )
        return None
