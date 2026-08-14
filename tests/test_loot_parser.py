from __future__ import annotations

import unittest

from eql_journal.parser.events import LootEvent, LootHandling
from eql_journal.parser.log_line_parser import LogLineParser

from .helpers import line


class LootParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = LogLineParser("Aria")

    def test_normal_and_stacked_loot(self) -> None:
        normal = self.parser.parse_line(line("You have looted a Fine Steel Sword from the corpse of a goblin."))
        self.assertIsInstance(normal, LootEvent)
        self.assertEqual(normal.item, "Fine Steel Sword")
        self.assertEqual(normal.quantity, 1)
        stacked = self.parser.parse_line(line("You have looted 3 x Bone Chips from the corpse of a goblin."))
        self.assertEqual(stacked.quantity, 3)
        self.assertEqual(stacked.source_creature, "a goblin")

    def test_automatic_handling(self) -> None:
        sold = self.parser.parse_line(line("Rusty Sword was automatically sold from a goblin."))
        self.assertEqual(sold.handling, LootHandling.AUTO_SOLD)
        stored = self.parser.parse_line(line("Bone Chips x4 were automatically stored from a goblin."))
        self.assertEqual(stored.handling, LootHandling.AUTO_STORED)
        self.assertEqual(stored.quantity, 4)
        upgraded = self.parser.parse_line(line("Tarnished Blade was upgraded into Polished Blade from a goblin."))
        self.assertEqual(upgraded.handling, LootHandling.UPGRADE)
        self.assertEqual(upgraded.item, "Polished Blade")


if __name__ == "__main__":
    unittest.main()

