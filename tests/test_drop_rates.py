from __future__ import annotations

import unittest
from pathlib import Path

from eql_journal.database.connection import Database
from eql_journal.database.repositories import JournalRepository, sample_confidence, wilson_interval
from eql_journal.journal_engine import JournalEngine

from .helpers import line


class DropRateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.database_path = Path("tests/runtime/test-drop-rates.sqlite3").resolve()
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(str(self.database_path) + suffix)
            if candidate.exists():
                candidate.unlink()
        self.database = Database(self.database_path)
        self.repository = JournalRepository(self.database.connection, "Aria")
        self.engine = JournalEngine("Aria", self.repository)
        self.engine.process_line(line("You have entered Lower Guk.", 0))

    def tearDown(self) -> None:
        self.database.close()
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(str(self.database_path) + suffix)
            if candidate.exists():
                candidate.unlink()

    def test_kills_with_item_is_not_total_quantity(self) -> None:
        self.engine.process_line(line("You hit a goblin for 10 points of damage.", 1))
        self.engine.process_line(line("You have slain a goblin!", 2))
        self.engine.process_line(line("You have looted 3 x Bone Chips from the corpse of a goblin.", 3))
        self.engine.process_line(line("You hit a goblin for 10 points of damage.", 4))
        self.engine.process_line(line("You have slain a goblin!", 5))
        rows = self.repository.drop_statistics()
        self.assertEqual(len(rows), 1)
        result = rows[0]
        self.assertEqual(result["kills"], 2)
        self.assertEqual(result["kills_with_item"], 1)
        self.assertEqual(result["total_quantity"], 3)
        self.assertEqual(result["observed_rate"], 0.5)

    def test_wilson_and_confidence(self) -> None:
        low, high = wilson_interval(7, 143)
        self.assertLess(low, 7 / 143)
        self.assertGreater(high, 7 / 143)
        self.assertEqual(sample_confidence(143), "Good Sample")


if __name__ == "__main__":
    unittest.main()
