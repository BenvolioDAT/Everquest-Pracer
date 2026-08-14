"""Application core joining parser, encounters, and persistence."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta

from eql_journal.database.repositories import JournalRepository
from eql_journal.encounters.encounter_manager import EncounterManager, EncounterSnapshot
from eql_journal.parser.events import (
    CastProblemEvent,
    LootEvent,
    ParsedEvent,
    PetIdentifiedEvent,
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

    def process_line(self, raw_line: str) -> ParsedEvent | None:
        event = self.parser.parse_line(raw_line)
        if event is None:
            return None
        self.last_event = event
        self.last_timestamp = event.timestamp

        if isinstance(event, ZoneChangedEvent):
            self.repository.record_zone(event)
        elif isinstance(event, PetIdentifiedEvent):
            self.repository.record_pet(event)
        elif isinstance(event, UnknownMeaningfulEvent):
            self.repository.record_unknown(event.timestamp, event.raw_line)
        elif isinstance(event, LootEvent):
            self.repository.record_loot(event, self.encounters.current_zone)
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
