"""Application core joining parser, encounters, and persistence."""

from __future__ import annotations

from collections import Counter, deque
from datetime import datetime, timedelta

from eql_journal.database.repositories import JournalRepository
from eql_journal.encounters.encounter_manager import EncounterManager, EncounterSnapshot
from eql_journal.parser.events import (
    CastProblemEvent,
    DamageDealtEvent,
    DamageTakenEvent,
    HealDoneEvent,
    HealReceivedEvent,
    KillEvent,
    LootEvent,
    LootMergeEvent,
    MissEvent,
    ParsedEvent,
    PetIdentifiedEvent,
    SpellCastEvent,
    SpellResistEvent,
    UnknownMeaningfulEvent,
    ZoneChangedEvent,
)
from eql_journal.parser.log_line_parser import LogLineParser


class JournalEngine:
    """Synchronous core safe to call from live polling or historical imports."""

    def __init__(self, player_name: str, repository: JournalRepository, timeout_seconds: float = 10.0) -> None:
        self.parser = LogLineParser(player_name)
        self.encounters = EncounterManager(player_name, timeout_seconds)
        self.repository = repository
        self.counters: Counter[str] = Counter()
        self.last_timestamp: datetime | None = None
        self.last_event: ParsedEvent | None = None
        self.last_loot_record_id: int | None = None
        self.recent_raw_lines: deque[str] = deque(maxlen=500)

    def process_line(self, raw_line: str) -> ParsedEvent | None:
        self.counters["total_lines"] += 1
        self.recent_raw_lines.append(raw_line)
        from eql_journal.parser.common import split_timestamp

        timestamp, _message = split_timestamp(raw_line)
        if timestamp is not None:
            self.last_timestamp = timestamp
        event = self.parser.parse_line(raw_line)
        if event is None:
            return None
        self.last_event = event
        self.last_timestamp = event.timestamp

        if isinstance(event, (
            DamageDealtEvent, DamageTakenEvent, MissEvent, KillEvent,
            SpellCastEvent, SpellResistEvent, CastProblemEvent,
        )):
            self.counters["recognized_combat_events"] += 1
        elif isinstance(event, (HealDoneEvent, HealReceivedEvent)):
            self.counters["recognized_healing_events"] += 1
        elif isinstance(event, (LootEvent, LootMergeEvent)):
            self.counters["recognized_loot_events"] += 1
        elif isinstance(event, PetIdentifiedEvent):
            self.counters["recognized_pet_events"] += 1
        elif isinstance(event, ZoneChangedEvent):
            self.counters["recognized_zone_events"] += 1
        elif isinstance(event, UnknownMeaningfulEvent):
            self.counters["unknown_meaningful_events"] += 1

        if isinstance(event, ZoneChangedEvent):
            self.repository.record_zone(event)
        elif isinstance(event, PetIdentifiedEvent):
            self.repository.record_pet(event)
        elif isinstance(event, UnknownMeaningfulEvent):
            self.repository.record_unknown(event.timestamp, event.raw_line)
        elif isinstance(event, LootEvent):
            self.last_loot_record_id = self.repository.record_loot(event, self.encounters.current_zone)
        elif isinstance(event, LootMergeEvent):
            self.repository.record_loot_merge(event)
        elif isinstance(event, SpellResistEvent):
            self.counters["resists"] += 1
        elif isinstance(event, CastProblemEvent):
            self.counters[event.kind] += 1

        for completed in self.encounters.process(event):
            self.repository.record_encounter(completed)
        return event

    def flush(self) -> list[EncounterSnapshot]:
        timestamp = (self.last_timestamp or datetime.now()) + self.encounters.timeout + timedelta(seconds=1)
        completed = self.encounters.expire(timestamp)
        for encounter in completed:
            self.repository.record_encounter(encounter)
        return completed

    def stop(self) -> list[EncounterSnapshot]:
        completed = self.encounters.close_all(datetime.now(), "stopped")
        for encounter in completed:
            self.repository.record_encounter(encounter)
        return completed
