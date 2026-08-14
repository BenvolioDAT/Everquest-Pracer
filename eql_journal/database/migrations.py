"""Append-only SQLite schema migrations."""

from __future__ import annotations

import sqlite3

MIGRATIONS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS schema_version (
        version INTEGER PRIMARY KEY,
        applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE characters (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL COLLATE NOCASE UNIQUE,
        selected_log TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE sessions (
        id INTEGER PRIMARY KEY,
        character_id INTEGER NOT NULL REFERENCES characters(id),
        started_at TEXT NOT NULL,
        ended_at TEXT,
        reset_reason TEXT
    );
    CREATE TABLE zones (
        id INTEGER PRIMARY KEY,
        raw_name TEXT NOT NULL COLLATE NOCASE UNIQUE,
        base_name TEXT,
        difficulty_label TEXT
    );
    CREATE TABLE zone_history (
        id INTEGER PRIMARY KEY,
        session_id INTEGER NOT NULL REFERENCES sessions(id),
        zone_id INTEGER NOT NULL REFERENCES zones(id),
        entered_at TEXT NOT NULL
    );
    CREATE TABLE encounters (
        id INTEGER PRIMARY KEY,
        session_id INTEGER NOT NULL REFERENCES sessions(id),
        zone_id INTEGER REFERENCES zones(id),
        creature_normalized TEXT NOT NULL,
        creature_raw TEXT NOT NULL,
        started_at TEXT NOT NULL,
        ended_at TEXT NOT NULL,
        duration_seconds REAL NOT NULL,
        player_damage INTEGER NOT NULL,
        pet_damage INTEGER NOT NULL,
        incoming_damage INTEGER NOT NULL,
        healing_done INTEGER NOT NULL,
        healing_received INTEGER NOT NULL,
        result TEXT NOT NULL,
        killer TEXT
    );
    CREATE INDEX idx_encounters_time ON encounters(started_at DESC);
    CREATE INDEX idx_encounters_creature ON encounters(creature_normalized);
    CREATE INDEX idx_encounters_zone ON encounters(zone_id);
    CREATE TABLE ability_stats (
        id INTEGER PRIMARY KEY,
        encounter_id INTEGER NOT NULL REFERENCES encounters(id) ON DELETE CASCADE,
        owner_type TEXT NOT NULL,
        ability TEXT NOT NULL,
        category TEXT NOT NULL,
        damage INTEGER NOT NULL,
        hits INTEGER NOT NULL,
        critical_hits INTEGER NOT NULL,
        maximum INTEGER NOT NULL,
        minimum INTEGER
    );
    CREATE INDEX idx_ability_encounter ON ability_stats(encounter_id);
    CREATE TABLE healing_stats (
        id INTEGER PRIMARY KEY,
        encounter_id INTEGER NOT NULL REFERENCES encounters(id) ON DELETE CASCADE,
        spell TEXT NOT NULL,
        actual INTEGER NOT NULL,
        attempted INTEGER,
        overheal INTEGER,
        casts_ticks INTEGER NOT NULL,
        maximum INTEGER NOT NULL
    );
    CREATE TABLE kills (
        id INTEGER PRIMARY KEY,
        encounter_id INTEGER REFERENCES encounters(id),
        session_id INTEGER NOT NULL REFERENCES sessions(id),
        zone_id INTEGER REFERENCES zones(id),
        creature_normalized TEXT NOT NULL,
        creature_raw TEXT NOT NULL,
        killed_at TEXT NOT NULL,
        kill_type TEXT NOT NULL,
        killer TEXT
    );
    CREATE INDEX idx_kills_creature_zone ON kills(creature_normalized, zone_id);
    CREATE INDEX idx_kills_time ON kills(killed_at DESC);
    CREATE TABLE loot_events (
        id INTEGER PRIMARY KEY,
        session_id INTEGER NOT NULL REFERENCES sessions(id),
        kill_id INTEGER REFERENCES kills(id),
        zone_id INTEGER REFERENCES zones(id),
        looted_at TEXT NOT NULL,
        item_name TEXT NOT NULL COLLATE NOCASE,
        quantity INTEGER NOT NULL CHECK(quantity > 0),
        source_normalized TEXT,
        source_raw TEXT,
        handling TEXT NOT NULL,
        raw_line TEXT NOT NULL
    );
    CREATE INDEX idx_loot_item ON loot_events(item_name);
    CREATE INDEX idx_loot_source_zone ON loot_events(source_normalized, zone_id);
    CREATE INDEX idx_loot_time ON loot_events(looted_at DESC);
    CREATE TABLE pet_history (
        id INTEGER PRIMARY KEY,
        session_id INTEGER NOT NULL REFERENCES sessions(id),
        pet_name TEXT NOT NULL,
        confidence TEXT NOT NULL,
        charmed INTEGER NOT NULL,
        active INTEGER NOT NULL,
        observed_at TEXT NOT NULL
    );
    CREATE TABLE unknown_lines (
        id INTEGER PRIMARY KEY,
        session_id INTEGER REFERENCES sessions(id),
        observed_at TEXT NOT NULL,
        raw_line TEXT NOT NULL UNIQUE
    );
    CREATE INDEX idx_unknown_time ON unknown_lines(observed_at DESC);
    CREATE TABLE imports (
        id INTEGER PRIMARY KEY,
        fingerprint TEXT NOT NULL UNIQUE,
        source_path TEXT NOT NULL,
        imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        line_count INTEGER NOT NULL DEFAULT 0
    );
    """,
    """
    ALTER TABLE characters ADD COLUMN server_name TEXT;
    ALTER TABLE encounters ADD COLUMN avoided_attacks INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE loot_events ADD COLUMN batch_id INTEGER REFERENCES loot_batches(id);
    ALTER TABLE loot_events ADD COLUMN link_confidence TEXT NOT NULL DEFAULT 'unlinked';
    ALTER TABLE loot_events ADD COLUMN sale_coin TEXT;
    ALTER TABLE loot_events ADD COLUMN storage_destination TEXT;
    ALTER TABLE loot_events ADD COLUMN resulting_item_name TEXT;

    CREATE TABLE loot_batches (
        id INTEGER PRIMARY KEY,
        session_id INTEGER NOT NULL REFERENCES sessions(id),
        kill_id INTEGER REFERENCES kills(id),
        zone_id INTEGER REFERENCES zones(id),
        source_normalized TEXT,
        source_raw TEXT,
        started_at TEXT NOT NULL,
        last_loot_at TEXT NOT NULL,
        link_confidence TEXT NOT NULL CHECK(link_confidence IN ('exact', 'likely', 'ambiguous', 'unlinked'))
    );
    CREATE INDEX idx_loot_batches_source_zone ON loot_batches(source_normalized, zone_id, started_at);
    CREATE INDEX idx_loot_batches_kill ON loot_batches(kill_id);
    CREATE INDEX idx_loot_batch_id ON loot_events(batch_id);
    CREATE INDEX idx_loot_link_confidence ON loot_events(link_confidence);

    CREATE TABLE loot_merges (
        id INTEGER PRIMARY KEY,
        session_id INTEGER NOT NULL REFERENCES sessions(id),
        merged_at TEXT NOT NULL,
        resulting_item_name TEXT NOT NULL COLLATE NOCASE,
        raw_line TEXT NOT NULL
    );
    CREATE INDEX idx_loot_merges_time ON loot_merges(merged_at DESC);

    UPDATE loot_events
       SET link_confidence = CASE WHEN kill_id IS NULL THEN 'unlinked' ELSE 'likely' END;
    """,
)


def migrate(connection: sqlite3.Connection) -> None:
    connection.execute(
        "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    applied = {row[0] for row in connection.execute("SELECT version FROM schema_version")}
    for version, script in enumerate(MIGRATIONS, start=1):
        if version in applied:
            continue
        with connection:
            connection.executescript(script)
            connection.execute("INSERT INTO schema_version(version) VALUES (?)", (version,))
