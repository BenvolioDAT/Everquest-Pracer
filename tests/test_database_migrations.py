from __future__ import annotations

import sqlite3
import unittest
from pathlib import Path

from eql_journal.database.connection import Database
from eql_journal.database.migrations import MIGRATIONS


class DatabaseMigrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.path = Path("tests/runtime/test-migration.sqlite3").resolve()
        self._clean()

    def tearDown(self) -> None:
        self._clean()

    def _clean(self) -> None:
        for candidate in self.path.parent.glob("test-migration*"):
            if candidate.is_file():
                candidate.unlink()

    def test_existing_version_one_data_is_preserved_and_backed_up(self) -> None:
        connection = sqlite3.connect(self.path)
        connection.executescript(MIGRATIONS[0])
        connection.execute("INSERT INTO schema_version(version) VALUES (1)")
        character_id = connection.execute(
            "INSERT INTO characters(name, selected_log) VALUES ('Aria', 'old-log.txt')"
        ).lastrowid
        session_id = connection.execute(
            "INSERT INTO sessions(character_id, started_at) VALUES (?, '2026-08-13T18:00:00')",
            (character_id,),
        ).lastrowid
        zone_id = connection.execute("INSERT INTO zones(raw_name) VALUES ('Befallen')").lastrowid
        kill_id = connection.execute(
            """INSERT INTO kills(session_id, zone_id, creature_normalized, creature_raw, killed_at, kill_type)
               VALUES (?, ?, 'skeleton', 'a skeleton', '2026-08-13T18:00:02', 'player')""",
            (session_id, zone_id),
        ).lastrowid
        connection.execute(
            """INSERT INTO loot_events(
                 session_id, kill_id, zone_id, looted_at, item_name, quantity,
                 source_normalized, source_raw, handling, raw_line
               ) VALUES (?, ?, ?, '2026-08-13T18:00:03', 'Bone Chip', 1,
                         'skeleton', 'a skeleton', 'normal', 'legacy raw line')""",
            (session_id, kill_id, zone_id),
        )
        connection.commit()
        connection.close()

        database = Database(self.path)
        try:
            row = database.connection.execute(
                "SELECT name, selected_log, server_name FROM characters WHERE name = 'Aria'"
            ).fetchone()
            self.assertEqual((row["name"], row["selected_log"], row["server_name"]), ("Aria", "old-log.txt", None))
            legacy_loot = database.connection.execute(
                "SELECT item_name, link_confidence FROM loot_events WHERE item_name = 'Bone Chip'"
            ).fetchone()
            self.assertEqual((legacy_loot["item_name"], legacy_loot["link_confidence"]), ("Bone Chip", "likely"))
            self.assertEqual(
                database.connection.execute("SELECT MAX(version) FROM schema_version").fetchone()[0],
                len(MIGRATIONS),
            )
            self.assertIsNotNone(database.backup_path)
            self.assertTrue(database.backup_path.is_file())
            columns = {row[1] for row in database.connection.execute("PRAGMA table_info(loot_events)")}
            self.assertTrue({"batch_id", "link_confidence", "sale_coin", "storage_destination", "resulting_item_name"} <= columns)
            encounter_columns = {row[1] for row in database.connection.execute("PRAGMA table_info(encounters)")}
            self.assertIn("avoided_attacks", encounter_columns)
        finally:
            database.close()


if __name__ == "__main__":
    unittest.main()
