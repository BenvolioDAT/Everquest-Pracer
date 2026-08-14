"""Typed events emitted by the log parser.

The rest of the program deliberately consumes these values instead of parsing raw
text again.  Optional fields remain ``None`` when the log did not provide a
reliable value.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class DamageCategory(StrEnum):
    MELEE = "Melee"
    SKILL = "Skill"
    SPELL = "Spell"
    DOT = "DoT"
    DAMAGE_SHIELD = "Damage Shield"
    PET_MELEE = "Pet Melee"
    PET_SKILL = "Pet Skill"
    PET_SPELL = "Pet Spell"
    OTHER = "Other"


class LootHandling(StrEnum):
    NORMAL = "normal"
    AUTO_SOLD = "auto_sold"
    AUTO_STORED = "auto_stored"
    UPGRADE = "upgrade"
    UNKNOWN = "unknown"


class PetConfidence(StrEnum):
    CONFIRMED = "confirmed"
    PROVISIONAL = "provisional"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class GameEvent:
    timestamp: datetime
    raw_line: str


@dataclass(frozen=True, slots=True)
class DamageEvent(GameEvent):
    actor: str
    target: str
    amount: int
    category: DamageCategory
    ability: str | None = None
    critical: bool = False
    is_dot: bool = False
    school: str | None = None
    annotation: str | None = None


@dataclass(frozen=True, slots=True)
class DamageDealtEvent(DamageEvent):
    """Damage performed by the selected player or a possible pet."""


@dataclass(frozen=True, slots=True)
class DamageTakenEvent(DamageEvent):
    """Damage received by the selected player."""


@dataclass(frozen=True, slots=True)
class HealEvent(GameEvent):
    healer: str
    target: str
    actual_amount: int | None
    attempted_amount: int | None
    spell: str | None
    is_hot: bool = False

    @property
    def overheal(self) -> int | None:
        if self.actual_amount is None or self.attempted_amount is None:
            return None
        return max(0, self.attempted_amount - self.actual_amount)


@dataclass(frozen=True, slots=True)
class HealDoneEvent(HealEvent):
    pass


@dataclass(frozen=True, slots=True)
class HealReceivedEvent(HealEvent):
    pass


@dataclass(frozen=True, slots=True)
class MissEvent(GameEvent):
    actor: str
    target: str
    avoided: bool = False
    outcome: str = "miss"


@dataclass(frozen=True, slots=True)
class KillEvent(GameEvent):
    creature: str
    killer: str | None


@dataclass(frozen=True, slots=True)
class LootEvent(GameEvent):
    item: str
    quantity: int
    source_creature: str | None
    handling: LootHandling
    sale_coin: str | None = None
    storage_destination: str | None = None
    resulting_item: str | None = None


@dataclass(frozen=True, slots=True)
class LootMergeEvent(GameEvent):
    resulting_item: str


@dataclass(frozen=True, slots=True)
class ZoneChangedEvent(GameEvent):
    raw_zone_name: str
    base_zone_name: str | None = None
    difficulty_label: str | None = None


@dataclass(frozen=True, slots=True)
class PetIdentifiedEvent(GameEvent):
    pet_name: str
    confidence: PetConfidence
    charmed: bool = False
    active: bool = True


@dataclass(frozen=True, slots=True)
class SpellCastEvent(GameEvent):
    caster: str
    spell: str


@dataclass(frozen=True, slots=True)
class SpellResistEvent(GameEvent):
    caster: str | None
    target: str | None
    spell: str | None


@dataclass(frozen=True, slots=True)
class CastProblemEvent(GameEvent):
    kind: str  # fizzle or interrupted
    spell: str | None = None


@dataclass(frozen=True, slots=True)
class UnknownMeaningfulEvent(GameEvent):
    message: str


ParsedEvent = (
    DamageDealtEvent
    | DamageTakenEvent
    | HealDoneEvent
    | HealReceivedEvent
    | MissEvent
    | KillEvent
    | LootEvent
    | LootMergeEvent
    | ZoneChangedEvent
    | PetIdentifiedEvent
    | SpellCastEvent
    | SpellResistEvent
    | CastProblemEvent
    | UnknownMeaningfulEvent
)
