from __future__ import annotations

import unittest

from eql_journal.parser.events import ZoneChangedEvent
from eql_journal.parser.log_line_parser import LogLineParser

from .helpers import line


class ZoneParserTests(unittest.TestCase):
    def test_exact_zone_preserved_and_tier_is_conservative(self) -> None:
        parser = LogLineParser("Aria")
        event = parser.parse_line(line("You have entered Lower Guk [Challenge III]."))
        self.assertIsInstance(event, ZoneChangedEvent)
        self.assertEqual(event.raw_zone_name, "Lower Guk [Challenge III]")
        self.assertEqual(event.base_zone_name, "Lower Guk")
        self.assertEqual(event.difficulty_label, "Challenge III")
        plain = parser.parse_line(line("You have entered North Freeport."))
        self.assertEqual(plain.raw_zone_name, "North Freeport")
        self.assertIsNone(plain.difficulty_label)


if __name__ == "__main__":
    unittest.main()

