"""Queries and transactional writes for journal data."""

from __future__ import annotations

import math
import sqlite3
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from eql_journal.encounters.encounter_manager import EncounterSnapshot, normalize_creature_name
from eql_journal.parser.common import actor_is_player
from eql_journal.parser.events import LootEvent, LootMergeEvent, PetIdentifiedEvent, ZoneChangedEvent

LOOT_LINK_WINDOW = timedelta(minutes=5)
LOOT_BATCH_WINDOW = timedelta(seconds=2)


@dataclass(frozen=True, slots=True)
class RecentKill:
    kill_id: int
    timestamp: datetime


@dataclass(slots=True)
class ActiveLootBatch:
    batch_id: int
    source_normalized: str | None
    zone_id: int
    kill_id: int | None
    confidence: str
    last_timestamp: datetime


def wilson_interval(successes: int, trials: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Return a 95% Wilson binomial interval as proportions."""

    if trials <= 0:
        return 0.0, 0.0
    proportion = successes / trials
    denominator = 1 + z * z / trials
    center = (proportion + z * z / (2 * trials)) / denominator
    margin = z * math.sqrt(proportion * (1 - proportion) / trials + z * z / (4 * trials * trials)) / denominator
    return max(0.0, center - margin), min(1.0, center + margin)


def sample_confidence(kills: int) -> str:
    if kills < 10:
        return "Very Low Sample"
    if kills < 30:
        return "Low Sample"
    if kills < 100:
        return "Moderate Sample"
    return "Good Sample"


class JournalRepository:
    def __init__(self, connection: sqlite3.Connection, player_name: str) -> None:
        self.connection = connection
        self.player_name = player_name
        self.character_id = self._character(player_name)
        self.session_id = self.start_session()
        self.current_zone_id: int | None = None
        self.current_zone = "Unknown Zone"
        self.recent_kills: defaultdict[tuple[str, str], deque[RecentKill]] = defaultdict(deque)
        self.active_loot_batch: ActiveLootBatch | None = None
        self._load_recent_unlinked_kills()

    def _load_recent_unlinked_kills(self) -> None:
        cutoff = (datetime.now() - LOOT_LINK_WINDOW).isoformat()
        rows = self.connection.execute(
            """SELECT k.id, k.creature_normalized, k.killed_at, z.raw_name AS zone
               FROM kills k JOIN sessions s ON s.id = k.session_id
               LEFT JOIN zones z ON z.id = k.zone_id
               WHERE s.character_id = ? AND k.killed_at >= ?
                 AND NOT EXISTS (SELECT 1 FROM loot_events l WHERE l.kill_id = k.id)
                 AND NOT EXISTS (SELECT 1 FROM loot_batches b WHERE b.kill_id = k.id)
               ORDER BY k.killed_at""",
            (self.character_id, cutoff),
        )
        for row in rows:
            zone = row["zone"] or "Unknown Zone"
            self.recent_kills[(row["creature_normalized"], zone.casefold())].append(
                RecentKill(int(row["id"]), datetime.fromisoformat(row["killed_at"]))
            )

    def _character(self, name: str) -> int:
        with self.connection:
            self.connection.execute("INSERT OR IGNORE INTO characters(name) VALUES (?)", (name,))
            row = self.connection.execute("SELECT id FROM characters WHERE name = ?", (name,)).fetchone()
        assert row is not None
        return int(row[0])

    def set_selected_log(self, path: str | Path) -> None:
        with self.connection:
            self.connection.execute("UPDATE characters SET selected_log = ? WHERE id = ?", (str(path), self.character_id))

    def set_server_name(self, server_name: str | None) -> None:
        with self.connection:
            self.connection.execute(
                "UPDATE characters SET server_name = ? WHERE id = ?",
                (server_name or None, self.character_id),
            )

    def server_name(self) -> str | None:
        row = self.connection.execute(
            "SELECT server_name FROM characters WHERE id = ?", (self.character_id,)
        ).fetchone()
        return row[0] if row else None

    def selected_log(self) -> str | None:
        row = self.connection.execute("SELECT selected_log FROM characters WHERE id = ?", (self.character_id,)).fetchone()
        return row[0] if row else None

    def start_session(self) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO sessions(character_id, started_at) VALUES (?, ?)", (self.character_id, now)
            )
        return int(cursor.lastrowid)

    def reset_session(self, reason: str = "user reset") -> int:
        now = datetime.now().isoformat(timespec="seconds")
        with self.connection:
            self.connection.execute(
                "UPDATE sessions SET ended_at = ?, reset_reason = ? WHERE id = ?", (now, reason, self.session_id)
            )
        self.session_id = self.start_session()
        self.recent_kills.clear()
        self.active_loot_batch = None
        return self.session_id

    def close_session(self) -> None:
        with self.connection:
            self.connection.execute(
                "UPDATE sessions SET ended_at = COALESCE(ended_at, ?) WHERE id = ?",
                (datetime.now().isoformat(timespec="seconds"), self.session_id),
            )

    def record_zone(self, event: ZoneChangedEvent) -> int:
        with self.connection:
            self.connection.execute(
                "INSERT OR IGNORE INTO zones(raw_name, base_name, difficulty_label) VALUES (?, ?, ?)",
                (event.raw_zone_name, event.base_zone_name, event.difficulty_label),
            )
            row = self.connection.execute("SELECT id FROM zones WHERE raw_name = ?", (event.raw_zone_name,)).fetchone()
            assert row is not None
            zone_id = int(row[0])
            self.connection.execute(
                "INSERT INTO zone_history(session_id, zone_id, entered_at) VALUES (?, ?, ?)",
                (self.session_id, zone_id, event.timestamp.isoformat()),
            )
        self.current_zone_id = zone_id
        self.current_zone = event.raw_zone_name
        return zone_id

    def _zone_id(self, zone_name: str) -> int:
        with self.connection:
            self.connection.execute("INSERT OR IGNORE INTO zones(raw_name) VALUES (?)", (zone_name,))
            row = self.connection.execute("SELECT id FROM zones WHERE raw_name = ?", (zone_name,)).fetchone()
        assert row is not None
        return int(row[0])

    def record_pet(self, event: PetIdentifiedEvent) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT INTO pet_history(session_id, pet_name, confidence, charmed, active, observed_at) VALUES (?, ?, ?, ?, ?, ?)",
                (self.session_id, event.pet_name, event.confidence.value, event.charmed, event.active, event.timestamp.isoformat()),
            )

    def record_unknown(self, timestamp: datetime, raw_line: str) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT OR IGNORE INTO unknown_lines(session_id, observed_at, raw_line) VALUES (?, ?, ?)",
                (self.session_id, timestamp.isoformat(), raw_line),
            )

    def record_encounter(self, encounter: EncounterSnapshot) -> tuple[int, int | None]:
        zone_id = self._zone_id(encounter.zone)
        with self.connection:
            cursor = self.connection.execute(
                """INSERT INTO encounters(
                    session_id, zone_id, creature_normalized, creature_raw, started_at, ended_at,
                    duration_seconds, player_damage, pet_damage, incoming_damage, healing_done,
                    healing_received, result, killer, avoided_attacks
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    self.session_id, zone_id, encounter.normalized_creature, encounter.creature,
                    encounter.started_at.isoformat(), encounter.ended_at.isoformat(), encounter.duration_seconds,
                    encounter.player.total_damage, encounter.pet.total_damage, encounter.incoming.total_damage,
                    encounter.total_healing, encounter.healing_received, encounter.result, encounter.killer,
                    encounter.avoided_attacks,
                ),
            )
            encounter_id = int(cursor.lastrowid)
            for owner, combatant in (("player", encounter.player), ("pet", encounter.pet)):
                self.connection.executemany(
                    """INSERT INTO ability_stats(
                        encounter_id, owner_type, ability, category, damage, hits, critical_hits, maximum, minimum
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    [
                        (encounter_id, owner, ability.ability, ability.category.value, ability.damage,
                         ability.hits, ability.critical_hits, ability.maximum, ability.minimum)
                        for ability in combatant.abilities.values()
                    ],
                )
            self.connection.executemany(
                """INSERT INTO healing_stats(
                    encounter_id, spell, actual, attempted, overheal, casts_ticks, maximum
                ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                [
                    (encounter_id, value.spell, value.actual,
                     value.attempted if value.known_attempts else None,
                     value.overheal if value.known_attempts else None,
                     value.ticks, value.maximum)
                    for value in encounter.healing_done.values()
                ],
            )
            kill_id: int | None = None
            if encounter.result == "killed":
                killer = encounter.killer
                kill_type = encounter.kill_type or (
                    "player" if killer and actor_is_player(killer, self.player_name) else "other_group"
                )
                cursor = self.connection.execute(
                    """INSERT INTO kills(
                        encounter_id, session_id, zone_id, creature_normalized, creature_raw, killed_at, kill_type, killer
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (encounter_id, self.session_id, zone_id, encounter.normalized_creature, encounter.creature,
                     encounter.ended_at.isoformat(), kill_type, killer),
                )
                kill_id = int(cursor.lastrowid)
                self.recent_kills[(encounter.normalized_creature, encounter.zone.casefold())].append(
                    RecentKill(kill_id, encounter.ended_at)
                )
                # An intervening kill is strong evidence that the next loot line
                # begins a new corpse observation, even within two seconds.
                self.active_loot_batch = None
        return encounter_id, kill_id

    def record_loot(self, event: LootEvent, zone_name: str | None = None) -> int:
        zone = zone_name or self.current_zone
        zone_id = self._zone_id(zone)
        source_normalized = normalize_creature_name(event.source_creature) if event.source_creature else None
        batch = self._loot_batch(event, zone, zone_id, source_normalized)
        with self.connection:
            cursor = self.connection.execute(
                """INSERT INTO loot_events(
                    session_id, kill_id, zone_id, looted_at, item_name, quantity,
                    source_normalized, source_raw, handling, raw_line, batch_id,
                    link_confidence, sale_coin, storage_destination, resulting_item_name
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (self.session_id, batch.kill_id, zone_id, event.timestamp.isoformat(), event.item, event.quantity,
                 source_normalized, event.source_creature, event.handling.value, event.raw_line,
                 batch.batch_id, batch.confidence, event.sale_coin, event.storage_destination,
                 event.resulting_item),
            )
        return int(cursor.lastrowid)

    def _loot_batch(
        self, event: LootEvent, zone: str, zone_id: int, source_normalized: str | None
    ) -> ActiveLootBatch:
        current = self.active_loot_batch
        if (
            current is not None
            and current.source_normalized == source_normalized
            and current.zone_id == zone_id
            and timedelta(0) <= event.timestamp - current.last_timestamp <= LOOT_BATCH_WINDOW
        ):
            current.last_timestamp = event.timestamp
            with self.connection:
                self.connection.execute(
                    "UPDATE loot_batches SET last_loot_at = ? WHERE id = ?",
                    (event.timestamp.isoformat(), current.batch_id),
                )
            return current

        kill_id: int | None = None
        confidence = "unlinked"
        if source_normalized:
            queue = self.recent_kills[(source_normalized, zone.casefold())]
            while queue and (
                event.timestamp < queue[0].timestamp
                or event.timestamp - queue[0].timestamp > LOOT_LINK_WINDOW
            ):
                queue.popleft()
            candidate_count = len(queue)
            if candidate_count:
                kill_id = queue.popleft().kill_id
                confidence = "likely" if candidate_count == 1 else "ambiguous"

        with self.connection:
            cursor = self.connection.execute(
                """INSERT INTO loot_batches(
                    session_id, kill_id, zone_id, source_normalized, source_raw,
                    started_at, last_loot_at, link_confidence
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (self.session_id, kill_id, zone_id, source_normalized, event.source_creature,
                 event.timestamp.isoformat(), event.timestamp.isoformat(), confidence),
            )
        batch = ActiveLootBatch(
            int(cursor.lastrowid), source_normalized, zone_id, kill_id, confidence, event.timestamp
        )
        self.active_loot_batch = batch
        return batch

    def record_loot_merge(self, event: LootMergeEvent) -> int:
        with self.connection:
            cursor = self.connection.execute(
                """INSERT INTO loot_merges(session_id, merged_at, resulting_item_name, raw_line)
                   VALUES (?, ?, ?, ?)""",
                (self.session_id, event.timestamp.isoformat(), event.resulting_item, event.raw_line),
            )
        return int(cursor.lastrowid)

    def fight_history(
        self, search: str = "", zone: str = "", limit: int = 1000, days: int | None = None
    ) -> list[sqlite3.Row]:
        since = (datetime.now() - timedelta(days=days)).isoformat() if days is not None else "0001-01-01"
        return list(self.connection.execute(
            """SELECT e.*, z.raw_name AS zone,
                      (e.player_damage + e.pet_damage) / MAX(1.0, e.duration_seconds) AS dps,
                      e.healing_done / MAX(1.0, e.duration_seconds) AS hps
               FROM encounters e LEFT JOIN zones z ON z.id = e.zone_id
               WHERE e.creature_raw LIKE ? AND COALESCE(z.raw_name, '') LIKE ? AND e.started_at >= ?
               ORDER BY e.started_at DESC LIMIT ?""",
            (f"%{search}%", f"%{zone}%", since, limit),
        ))

    def encounter_detail(self, encounter_id: int) -> dict[str, list[sqlite3.Row]]:
        return {
            "abilities": list(self.connection.execute(
                "SELECT * FROM ability_stats WHERE encounter_id = ? ORDER BY damage DESC", (encounter_id,)
            )),
            "healing": list(self.connection.execute(
                "SELECT * FROM healing_stats WHERE encounter_id = ? ORDER BY actual DESC", (encounter_id,)
            )),
        }

    def drop_statistics(self, search: str = "") -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """WITH kill_totals AS (
                    SELECT creature_normalized, zone_id, COUNT(*) AS kills
                    FROM kills GROUP BY creature_normalized, zone_id
                ), loot_totals AS (
                    SELECT k.creature_normalized, k.zone_id, l.item_name,
                           COUNT(DISTINCT COALESCE('b:' || l.batch_id, 'k:' || l.kill_id)) AS kills_with_item,
                           SUM(l.quantity) AS total_quantity,
                           MIN(l.looted_at) AS first_seen, MAX(l.looted_at) AS last_seen,
                           MAX(k.creature_raw) AS creature,
                           GROUP_CONCAT(DISTINCT l.link_confidence) AS link_confidences
                    FROM loot_events l JOIN kills k ON k.id = l.kill_id
                    WHERE l.link_confidence <> 'unlinked'
                    GROUP BY k.creature_normalized, k.zone_id, l.item_name
                )
                SELECT l.*, k.kills, z.raw_name AS zone
                FROM loot_totals l JOIN kill_totals k
                  ON k.creature_normalized = l.creature_normalized AND k.zone_id = l.zone_id
                LEFT JOIN zones z ON z.id = l.zone_id
                WHERE l.creature LIKE ? OR l.item_name LIKE ? OR z.raw_name LIKE ?
                ORDER BY l.creature, z.raw_name, l.item_name""",
            (f"%{search}%", f"%{search}%", f"%{search}%"),
        ).fetchall()
        results: list[dict[str, Any]] = []
        for row in rows:
            value = dict(row)
            value["observed_rate"] = value["kills_with_item"] / value["kills"] if value["kills"] else 0.0
            value["confidence"] = sample_confidence(value["kills"])
            value["wilson_low"], value["wilson_high"] = wilson_interval(value["kills_with_item"], value["kills"])
            confidences = set((value.get("link_confidences") or "likely").split(","))
            value["link_quality"] = "ambiguous" if "ambiguous" in confidences else (
                "likely" if "likely" in confidences else "exact"
            )
            value["kills_per_observed_drop"] = (
                value["kills"] / value["kills_with_item"] if value["kills_with_item"] else None
            )
            results.append(value)
        return results

    def loot_link_summary(self) -> dict[str, int]:
        row = self.connection.execute(
            """SELECT
                 (SELECT COUNT(*) FROM kills) AS total_recorded_kills,
                 COUNT(DISTINCT CASE WHEN l.kill_id IS NOT NULL THEN l.kill_id END) AS loot_linked_kills,
                 COUNT(DISTINCT CASE WHEN l.link_confidence = 'ambiguous'
                     THEN COALESCE(l.batch_id, -l.id) END) AS ambiguous_loot_links,
                 SUM(CASE WHEN l.link_confidence = 'unlinked' THEN 1 ELSE 0 END) AS unlinked_loot_events
               FROM loot_events l"""
        ).fetchone()
        return {
            "total_recorded_kills": int(row["total_recorded_kills"] or 0),
            "loot_linked_kills": int(row["loot_linked_kills"] or 0),
            "ambiguous_loot_links": int(row["ambiguous_loot_links"] or 0),
            "unlinked_loot_events": int(row["unlinked_loot_events"] or 0),
        }

    def loot_event_observation(self, loot_event_id: int) -> dict[str, Any] | None:
        row = self.connection.execute(
            """SELECT l.*, z.raw_name AS zone,
                      (SELECT COUNT(*) FROM kills k
                        WHERE k.creature_normalized = l.source_normalized AND k.zone_id = l.zone_id) AS kills,
                      (SELECT COUNT(DISTINCT COALESCE('b:' || l2.batch_id, 'k:' || l2.kill_id))
                         FROM loot_events l2 JOIN kills k2 ON k2.id = l2.kill_id
                        WHERE k2.creature_normalized = l.source_normalized AND k2.zone_id = l.zone_id
                          AND l2.item_name = l.item_name AND l2.link_confidence <> 'unlinked') AS seen
               FROM loot_events l LEFT JOIN zones z ON z.id = l.zone_id WHERE l.id = ?""",
            (loot_event_id,),
        ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["observed_rate"] = result["seen"] / result["kills"] if result["kills"] else None
        return result

    def creature_statistics(self, search: str = "") -> list[sqlite3.Row]:
        return list(self.connection.execute(
            """SELECT k.creature_normalized, MAX(k.creature_raw) AS creature, z.raw_name AS zone,
                      COUNT(*) AS kills,
                      SUM(k.kill_type = 'player') AS player_kills,
                      SUM(k.kill_type = 'pet') AS pet_kills,
                      SUM(k.kill_type = 'other_group') AS other_group_kills,
                      MIN(k.killed_at) AS first_kill, MAX(k.killed_at) AS last_kill,
                      AVG(e.duration_seconds) AS average_duration,
                      MIN(e.duration_seconds) AS fastest_kill, MAX(e.duration_seconds) AS slowest_kill
               FROM kills k LEFT JOIN zones z ON z.id = k.zone_id
               LEFT JOIN encounters e ON e.id = k.encounter_id
               WHERE k.creature_raw LIKE ? OR z.raw_name LIKE ?
               GROUP BY k.creature_normalized, k.zone_id ORDER BY kills DESC, creature""",
            (f"%{search}%", f"%{search}%"),
        ))

    def loot_history(self, limit: int = 1000) -> list[sqlite3.Row]:
        return list(self.connection.execute(
            """SELECT l.*, z.raw_name AS zone FROM loot_events l
               LEFT JOIN zones z ON z.id = l.zone_id ORDER BY l.looted_at DESC LIMIT ?""", (limit,)
        ))

    def healing_overview(self, limit: int = 1000) -> list[sqlite3.Row]:
        return list(self.connection.execute(
            """SELECT h.*, e.started_at, e.creature_raw, z.raw_name AS zone,
                      h.actual / MAX(1.0, e.duration_seconds) AS hps
               FROM healing_stats h JOIN encounters e ON e.id = h.encounter_id
               LEFT JOIN zones z ON z.id = e.zone_id
               ORDER BY e.started_at DESC, h.actual DESC LIMIT ?""",
            (limit,),
        ))

    def session_history(self) -> list[sqlite3.Row]:
        return list(self.connection.execute(
            """SELECT s.*,
                      (SELECT COUNT(*) FROM encounters e WHERE e.session_id = s.id) AS fights,
                      (SELECT COUNT(*) FROM kills k WHERE k.session_id = s.id) AS kills,
                      (SELECT COALESCE(SUM(e.player_damage + e.pet_damage), 0)
                         FROM encounters e WHERE e.session_id = s.id) AS damage
               FROM sessions s WHERE s.character_id = ? ORDER BY s.started_at DESC""",
            (self.character_id,),
        ))

    def unknown_lines(self, limit: int = 1000) -> list[sqlite3.Row]:
        return list(self.connection.execute(
            "SELECT * FROM unknown_lines ORDER BY observed_at DESC LIMIT ?", (limit,)
        ))

    def import_exists(self, fingerprint: str) -> bool:
        return self.connection.execute("SELECT 1 FROM imports WHERE fingerprint = ?", (fingerprint,)).fetchone() is not None

    def record_import(self, fingerprint: str, source_path: str, line_count: int) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT INTO imports(fingerprint, source_path, line_count) VALUES (?, ?, ?)",
                (fingerprint, source_path, line_count),
            )
