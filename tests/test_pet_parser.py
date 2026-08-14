from __future__ import annotations

import unittest

from eql_journal.encounters.encounter_manager import EncounterManager
from eql_journal.parser.events import DamageTakenEvent, PetConfidence, PetIdentifiedEvent
from eql_journal.parser.log_line_parser import LogLineParser

from .helpers import line


class PetParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = LogLineParser("Aria")

    def test_summoned_and_charmed_pet_states(self) -> None:
        summoned = self.parser.parse_line(line("Fluffy tells you, 'At your service, Master!'"))
        self.assertIsInstance(summoned, PetIdentifiedEvent)
        self.assertEqual(summoned.confidence, PetConfidence.CONFIRMED)
        charmed = self.parser.parse_line(line("You have charmed a forest wolf."))
        self.assertTrue(charmed.charmed)
        lost = self.parser.parse_line(line("a forest wolf is no longer charmed."))
        self.assertFalse(lost.active)

    def test_charmed_pet_attacking_player_ends_ownership(self) -> None:
        manager = EncounterManager("Aria")
        manager.process(self.parser.parse_line(line("You have charmed a forest wolf.", 1)))
        attack = self.parser.parse_line(line("a forest wolf hits You for 10 points of damage.", 2))
        self.assertIsInstance(attack, DamageTakenEvent)
        manager.process(attack)
        self.assertIsNone(manager.active_pet)


if __name__ == "__main__":
    unittest.main()

