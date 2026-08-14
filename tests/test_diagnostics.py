from __future__ import annotations

import unittest
from unittest.mock import Mock

from eql_journal.journal_engine import JournalEngine
from eql_journal.services.diagnostics import matches_filter

from .helpers import line


class DiagnosticFilterTests(unittest.TestCase):
    def test_loot_filter_uses_real_legends_words(self) -> None:
        for value in (
            "You have looted a Bone Chip.",
            "something from a skeleton's corpse",
            "and sold it for 4 copper",
            "and stored it in your currency",
        ):
            self.assertTrue(matches_filter(value, "Loot-like"), value)
        self.assertFalse(matches_filter("You slash an orc.", "Loot-like"))

    def test_other_diagnostic_categories(self) -> None:
        self.assertTrue(matches_filter("You hit an orc for damage.", "Combat-like"))
        self.assertTrue(matches_filter("Aamilea healed you.", "Healing-like"))
        self.assertTrue(matches_filter("My leader is Vataro.", "Pet-like"))
        self.assertTrue(matches_filter("You have entered Befallen.", "Zone-like"))

    def test_engine_retains_bounded_recent_lines_and_event_counters(self) -> None:
        repository = Mock()
        repository.record_loot.return_value = 1
        engine = JournalEngine("Aria", repository)
        for index in range(510):
            engine.process_line(line(f"Ordinary chat line {index}."))
        engine.process_line(line("You hit an orc for 10 points of damage.", 1))
        engine.process_line(line("You healed Aria for 5 hit points by Lifespike.", 2))
        engine.process_line(line("--You have looted a Bone Chip from an orc's corpse.--", 3))
        engine.process_line(line("Fluffy tells you, 'At your service, Master!'", 4))
        engine.process_line(line("You have entered Befallen.", 5))
        engine.process_line(line("A strange combat hit phenomenon happens.", 6))
        self.assertEqual(len(engine.recent_raw_lines), 500)
        self.assertEqual(engine.counters["total_lines"], 516)
        self.assertEqual(engine.counters["recognized_combat_events"], 1)
        self.assertEqual(engine.counters["recognized_healing_events"], 1)
        self.assertEqual(engine.counters["recognized_loot_events"], 1)
        self.assertEqual(engine.counters["recognized_pet_events"], 1)
        self.assertEqual(engine.counters["recognized_zone_events"], 1)
        self.assertEqual(engine.counters["unknown_meaningful_events"], 1)


if __name__ == "__main__":
    unittest.main()
