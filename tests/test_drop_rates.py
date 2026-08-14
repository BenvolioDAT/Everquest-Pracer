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

    def _kill(self, creature: str, second: int) -> None:
        self.engine.process_line(line(f"You hit {creature} for 10 points of damage.", second))
        self.engine.process_line(line(f"You have slain {creature}!", second + 1))

    def test_multiple_items_from_one_corpse_share_one_loot_batch(self) -> None:
        self._kill("a decaying skeleton", 1)
        self.engine.process_line(line("--You have looted a Bone Chip from a decaying skeleton's corpse.--", 3))
        self.engine.process_line(line("--You have looted a Cloth Cap from a decaying skeleton's corpse.--", 3))
        rows = self.repository.loot_history()
        self.assertEqual(rows[0]["batch_id"], rows[1]["batch_id"])
        self.assertEqual(rows[0]["kill_id"], rows[1]["kill_id"])
        self.assertEqual(rows[0]["link_confidence"], "likely")

    def test_multiple_same_name_kills_use_queue_and_mark_ambiguity(self) -> None:
        self._kill("a decaying skeleton", 1)
        self._kill("a decaying skeleton", 4)
        self._kill("a decaying skeleton", 7)
        self.assertEqual(self.database.connection.execute("SELECT COUNT(*) FROM kills").fetchone()[0], 3)
        for second in (10, 13, 16):
            self.engine.process_line(line("--You have looted a Bone Chip from a decaying skeleton's corpse.--", second))
        rows = list(reversed(self.repository.loot_history()))
        self.assertEqual(len({row["kill_id"] for row in rows}), 3)
        self.assertEqual([row["link_confidence"] for row in rows], ["ambiguous", "ambiguous", "likely"])
        self.assertEqual(len({row["batch_id"] for row in rows}), 3)
        drop = self.repository.drop_statistics()[0]
        self.assertEqual((drop["kills"], drop["kills_with_item"], drop["total_quantity"]), (3, 3, 3))
        summary = self.repository.loot_link_summary()
        self.assertEqual(summary["ambiguous_loot_links"], 2)
        self.assertEqual(summary["loot_linked_kills"], 3)

    def test_unlinked_loot_does_not_create_observed_rate(self) -> None:
        self.engine.process_line(line("--You have looted a Snake Egg from an asp's corpse.--", 1))
        self.assertEqual(self.repository.loot_history()[0]["link_confidence"], "unlinked")
        self.assertEqual(self.repository.drop_statistics(), [])
        self.assertEqual(self.repository.loot_link_summary()["unlinked_loot_events"], 1)


if __name__ == "__main__":
    unittest.main()
