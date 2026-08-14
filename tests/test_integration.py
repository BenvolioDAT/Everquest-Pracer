from __future__ import annotations

import unittest
from pathlib import Path

from eql_journal.database.connection import Database
from eql_journal.database.repositories import JournalRepository
from eql_journal.journal_engine import JournalEngine
from eql_journal.services.import_service import DuplicateImportError, ImportService


class SanitizedLogIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.database_path = Path("tests/runtime/test-integration.sqlite3").resolve()
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(str(self.database_path) + suffix)
            if candidate.exists():
                candidate.unlink()
        self.database = Database(self.database_path)
        self.repository = JournalRepository(self.database.connection, "Aria")
        self.engine = JournalEngine("Aria", self.repository)

    def tearDown(self) -> None:
        self.database.close()
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(str(self.database_path) + suffix)
            if candidate.exists():
                candidate.unlink()

    def test_fixture_import_populates_fight_kill_pet_heal_and_drop(self) -> None:
        fixture = Path("tests/fixtures/sanitized_eql.log").resolve()
        importer = ImportService(self.engine)
        imported = importer.import_log(fixture)
        self.assertEqual(imported, 12)
        fights = self.repository.fight_history()
        self.assertEqual(len(fights), 1)
        self.assertEqual(fights[0]["player_damage"], 695)
        self.assertEqual(fights[0]["pet_damage"], 90)
        self.assertEqual(fights[0]["healing_done"], 60)
        drops = self.repository.drop_statistics()
        self.assertEqual(drops[0]["kills"], 1)
        self.assertEqual(drops[0]["kills_with_item"], 1)
        self.assertEqual(drops[0]["total_quantity"], 3)
        pet_count = self.database.connection.execute("SELECT COUNT(*) FROM pet_history").fetchone()[0]
        self.assertEqual(pet_count, 1)
        with self.assertRaises(DuplicateImportError):
            importer.import_log(fixture)


if __name__ == "__main__":
    unittest.main()
