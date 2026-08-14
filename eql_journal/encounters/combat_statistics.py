"""Small, reusable statistics accumulators used by encounters."""

from __future__ import annotations

from dataclasses import dataclass, field

from eql_journal.parser.events import DamageCategory, DamageEvent, HealEvent


@dataclass(slots=True)
class AbilityStatistics:
    ability: str
    category: DamageCategory
    damage: int = 0
    hits: int = 0
    critical_hits: int = 0
    maximum: int = 0
    minimum: int | None = None

    def add(self, event: DamageEvent) -> None:
        self.damage += event.amount
        self.hits += 1
        self.critical_hits += int(event.critical)
        self.maximum = max(self.maximum, event.amount)
        self.minimum = event.amount if self.minimum is None else min(self.minimum, event.amount)

    @property
    def average(self) -> float:
        return self.damage / self.hits if self.hits else 0.0


@dataclass(slots=True)
class HealingStatistics:
    spell: str
    actual: int = 0
    attempted: int = 0
    known_attempts: int = 0
    overheal: int = 0
    ticks: int = 0
    maximum: int = 0

    def add(self, event: HealEvent) -> None:
        self.ticks += 1
        if event.actual_amount is not None:
            self.actual += event.actual_amount
            self.maximum = max(self.maximum, event.actual_amount)
        if event.attempted_amount is not None:
            self.attempted += event.attempted_amount
            self.known_attempts += 1
        if event.overheal is not None:
            self.overheal += event.overheal

    @property
    def average(self) -> float:
        return self.actual / self.ticks if self.ticks else 0.0


@dataclass(slots=True)
class CombatantStatistics:
    total_damage: int = 0
    hits: int = 0
    misses: int = 0
    critical_hits: int = 0
    maximum_hit: int = 0
    minimum_hit: int | None = None
    abilities: dict[tuple[str, DamageCategory], AbilityStatistics] = field(default_factory=dict)

    def add_damage(self, event: DamageEvent, *, category: DamageCategory | None = None) -> None:
        selected_category = category or event.category
        ability = event.ability or selected_category.value
        key = (ability, selected_category)
        statistic = self.abilities.setdefault(key, AbilityStatistics(ability, selected_category))
        statistic.add(event)
        self.total_damage += event.amount
        self.hits += 1
        self.critical_hits += int(event.critical)
        self.maximum_hit = max(self.maximum_hit, event.amount)
        self.minimum_hit = event.amount if self.minimum_hit is None else min(self.minimum_hit, event.amount)

    @property
    def accuracy(self) -> float:
        attempts = self.hits + self.misses
        return self.hits / attempts if attempts else 0.0

    @property
    def critical_rate(self) -> float:
        return self.critical_hits / self.hits if self.hits else 0.0

    @property
    def average_hit(self) -> float:
        return self.total_damage / self.hits if self.hits else 0.0

