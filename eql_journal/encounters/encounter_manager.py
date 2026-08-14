"""Multi-target encounter engine with conservative pet ownership."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from eql_journal.parser.common import actor_is_player
from eql_journal.parser.events import (
    DamageCategory,
    DamageDealtEvent,
    DamageTakenEvent,
    GameEvent,
    HealDoneEvent,
    HealReceivedEvent,
    KillEvent,
    MissEvent,
    PetConfidence,
    PetIdentifiedEvent,
    ZoneChangedEvent,
)

from .combat_statistics import CombatantStatistics, HealingStatistics

LEADING_ARTICLE = re.compile(r"^(?:a|an|the)\s+", re.IGNORECASE)


def normalize_creature_name(name: str) -> str:
    """Normalize obvious duplicates while keeping raw names elsewhere."""

    return " ".join(LEADING_ARTICLE.sub("", name.strip()).casefold().split())


@dataclass(frozen=True, slots=True)
class PetState:
    name: str
    confidence: PetConfidence
    charmed: bool


@dataclass(slots=True)
class EncounterSnapshot:
    creature: str
    normalized_creature: str
    zone: str
    started_at: datetime
    ended_at: datetime
    last_activity: datetime
    player: CombatantStatistics = field(default_factory=CombatantStatistics)
    pet: CombatantStatistics = field(default_factory=CombatantStatistics)
    incoming: CombatantStatistics = field(default_factory=CombatantStatistics)
    healing_done: dict[str, HealingStatistics] = field(default_factory=dict)
    healing_received: int = 0
    avoided_attacks: int = 0
    avoidance_outcomes: Counter[str] = field(default_factory=Counter)
    result: str = "incomplete"
    killer: str | None = None
    kill_type: str | None = None

    @property
    def duration_seconds(self) -> float:
        return max(0.0, (self.ended_at - self.started_at).total_seconds())

    @property
    def calculation_seconds(self) -> float:
        return max(1.0, self.duration_seconds)

    @property
    def player_dps(self) -> float:
        return self.player.total_damage / self.calculation_seconds

    @property
    def pet_dps(self) -> float:
        return self.pet.total_damage / self.calculation_seconds

    @property
    def combined_damage(self) -> int:
        return self.player.total_damage + self.pet.total_damage

    @property
    def combined_dps(self) -> float:
        return self.combined_damage / self.calculation_seconds

    @property
    def total_healing(self) -> int:
        return sum(value.actual for value in self.healing_done.values())

    @property
    def total_overheal(self) -> int:
        return sum(value.overheal for value in self.healing_done.values())

    @property
    def hps(self) -> float:
        return self.total_healing / self.calculation_seconds

    @property
    def dtps(self) -> float:
        return self.incoming.total_damage / self.calculation_seconds

    def touch(self, timestamp: datetime) -> None:
        self.last_activity = max(self.last_activity, timestamp)
        self.ended_at = max(self.ended_at, timestamp)


class EncounterManager:
    """Maintain one encounter per mob so overlapping fights remain separable."""

    def __init__(self, player_name: str, timeout_seconds: float = 10.0) -> None:
        self.player_name = player_name
        self.timeout = timedelta(seconds=timeout_seconds)
        self.current_zone = "Unknown Zone"
        self.active: dict[str, EncounterSnapshot] = {}
        self.active_pet: PetState | None = None
        self.pull_kills: Counter[str] = Counter()
        self.last_pull_activity: datetime | None = None

    def set_timeout(self, seconds: float) -> None:
        self.timeout = timedelta(seconds=max(1.0, seconds))

    def _encounter(self, creature: str, timestamp: datetime) -> EncounterSnapshot:
        if self.last_pull_activity and timestamp - self.last_pull_activity > self.timeout:
            self.pull_kills.clear()
        self.last_pull_activity = timestamp
        normalized = normalize_creature_name(creature)
        encounter = self.active.get(normalized)
        if encounter is None:
            encounter = EncounterSnapshot(
                creature=creature,
                normalized_creature=normalized,
                zone=self.current_zone,
                started_at=timestamp,
                ended_at=timestamp,
                last_activity=timestamp,
            )
            self.active[normalized] = encounter
        encounter.touch(timestamp)
        return encounter

    def _most_recent(self) -> EncounterSnapshot | None:
        return max(self.active.values(), key=lambda value: value.last_activity, default=None)

    def _is_active_pet(self, actor: str) -> bool:
        return bool(self.active_pet and normalize_creature_name(actor) == normalize_creature_name(self.active_pet.name))

    def _is_creditable_pet(self, actor: str) -> bool:
        return bool(
            self._is_active_pet(actor)
            and self.active_pet
            and self.active_pet.confidence == PetConfidence.CONFIRMED
        )

    def process(self, event: GameEvent) -> list[EncounterSnapshot]:
        """Apply one event and return any encounters completed by it or timeout."""

        completed = self.expire(event.timestamp)
        if isinstance(event, PetIdentifiedEvent):
            if event.active:
                self.active_pet = PetState(event.pet_name, event.confidence, event.charmed)
            elif self._is_active_pet(event.pet_name):
                self.active_pet = None
            return completed

        if isinstance(event, ZoneChangedEvent):
            completed.extend(self.close_all(event.timestamp, "zoned"))
            self.current_zone = event.raw_zone_name
            self.pull_kills.clear()
            self.last_pull_activity = None
            return completed

        if isinstance(event, DamageTakenEvent):
            if self._is_active_pet(event.actor):
                # A previously charmed creature attacking its owner has broken ownership.
                self.active_pet = None
            encounter = (
                self._most_recent()
                if event.actor.casefold() == "unknown" and self.active
                else self._encounter(event.actor, event.timestamp)
            )
            assert encounter is not None
            encounter.incoming.add_damage(event)
            encounter.touch(event.timestamp)
            return completed

        if isinstance(event, DamageDealtEvent):
            if actor_is_player(event.actor, self.player_name):
                self._encounter(event.target, event.timestamp).player.add_damage(event)
            elif self._is_creditable_pet(event.actor):
                pet_category = {
                    DamageCategory.MELEE: DamageCategory.PET_MELEE,
                    DamageCategory.SKILL: DamageCategory.PET_SKILL,
                    DamageCategory.SPELL: DamageCategory.PET_SPELL,
                    DamageCategory.DOT: DamageCategory.PET_SPELL,
                }.get(event.category, event.category)
                self._encounter(event.target, event.timestamp).pet.add_damage(event, category=pet_category)
            return completed

        if isinstance(event, MissEvent):
            if actor_is_player(event.actor, self.player_name):
                self._encounter(event.target, event.timestamp).player.misses += 1
            elif actor_is_player(event.target, self.player_name):
                encounter = self._encounter(event.actor, event.timestamp)
                encounter.incoming.misses += 1
                encounter.avoided_attacks += 1
                encounter.avoidance_outcomes[event.outcome] += 1
                encounter.touch(event.timestamp)
            elif self._is_creditable_pet(event.actor):
                self._encounter(event.target, event.timestamp).pet.misses += 1
            return completed

        if isinstance(event, HealDoneEvent):
            if encounter := self._most_recent():
                key = event.spell or "Unknown Heal"
                encounter.healing_done.setdefault(key, HealingStatistics(key)).add(event)
                encounter.touch(event.timestamp)
            return completed

        if isinstance(event, HealReceivedEvent):
            if encounter := self._most_recent():
                encounter.healing_received += event.actual_amount or 0
                encounter.touch(event.timestamp)
            return completed

        if isinstance(event, KillEvent):
            normalized = normalize_creature_name(event.creature)
            encounter = self.active.pop(normalized, None) or self._encounter(event.creature, event.timestamp)
            self.active.pop(normalized, None)
            encounter.touch(event.timestamp)
            encounter.result = "killed"
            encounter.killer = event.killer
            if event.killer and actor_is_player(event.killer, self.player_name):
                encounter.kill_type = "player"
            elif event.killer and self._is_creditable_pet(event.killer):
                encounter.kill_type = "pet"
            else:
                encounter.kill_type = "other_group"
            self.pull_kills[encounter.normalized_creature] += 1
            self.last_pull_activity = event.timestamp
            completed.append(encounter)
        return completed

    def expire(self, now: datetime) -> list[EncounterSnapshot]:
        expired: list[EncounterSnapshot] = []
        for key, encounter in list(self.active.items()):
            if now - encounter.last_activity > self.timeout:
                encounter.ended_at = encounter.last_activity
                encounter.result = "timed out"
                expired.append(encounter)
                del self.active[key]
        return expired

    def close_all(self, timestamp: datetime, result: str = "stopped") -> list[EncounterSnapshot]:
        completed = list(self.active.values())
        self.active.clear()
        for encounter in completed:
            encounter.ended_at = min(timestamp, encounter.last_activity)
            encounter.result = result
        return completed

    @property
    def live(self) -> EncounterSnapshot | None:
        return self._most_recent()

    @property
    def current_targets(self) -> list[str]:
        return [encounter.creature for encounter in self.active.values()]

    @property
    def kills_this_fight(self) -> int:
        return sum(self.pull_kills.values())
