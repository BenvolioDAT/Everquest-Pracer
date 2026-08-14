from __future__ import annotations

import unittest

from eql_journal.encounters.encounter_manager import EncounterManager
from eql_journal.parser.log_line_parser import LogLineParser

from .helpers import line


class EncounterTests(unittest.TestCase):
    def test_overlapping_mobs_player_pet_healing_and_kill(self) -> None:
        parser = LogLineParser("Aria")
        manager = EncounterManager("Aria", timeout_seconds=10)
        messages = [
            ("You have entered Lower Guk.", 0),
            ("Fluffy tells you, 'At your service, Master!'", 1),
            ("You slash a goblin for 100 points of damage.", 2),
            ("You slash an orc for 80 points of damage.", 3),
            ("Fluffy hits a goblin for 40 points of damage.", 4),
            ("a goblin hits You for 25 points of damage.", 5),
            ("You healed You for 20 hit points by Minor Healing (30 attempted).", 6),
            ("You have slain a goblin!", 7),
        ]
        completed = []
        for message, second in messages:
            completed.extend(manager.process(parser.parse_line(line(message, second))))
        self.assertEqual(len(manager.active), 1)
        self.assertEqual(manager.live.normalized_creature, "orc")
        goblin = next(value for value in completed if value.normalized_creature == "goblin")
        self.assertEqual(goblin.player.total_damage, 100)
        self.assertEqual(goblin.pet.total_damage, 40)
        self.assertEqual(goblin.incoming.total_damage, 25)
        self.assertEqual(goblin.total_healing, 20)
        self.assertEqual(goblin.total_overheal, 10)
        self.assertEqual(goblin.result, "killed")

    def test_timeout_excludes_downtime(self) -> None:
        parser = LogLineParser("Aria")
        manager = EncounterManager("Aria", timeout_seconds=10)
        manager.process(parser.parse_line(line("You hit a goblin for 10 points of damage.", 0)))
        completed = manager.process(parser.parse_line(line("You hit an orc for 10 points of damage.", 20)))
        self.assertEqual(len(completed), 1)
        self.assertEqual(completed[0].duration_seconds, 0)
        self.assertEqual(completed[0].result, "timed out")

    def test_confirmed_pet_receives_melee_and_dot_credit(self) -> None:
        parser = LogLineParser("Aria")
        manager = EncounterManager("Aria")
        lines = [
            "Jibekn told you, 'Attacking orc centurion Master.'",
            "Jibekn hits orc centurion for 11 points of damage.",
            "orc centurion has taken 1 damage from Disease Cloud by Jibekn.",
        ]
        for second, message in enumerate(lines):
            manager.process(parser.parse_line(line(message, second)))
        encounter = manager.live
        self.assertEqual(encounter.pet.total_damage, 12)
        self.assertEqual(encounter.player.total_damage, 0)
        categories = {ability.category.value for ability in encounter.pet.abilities.values()}
        self.assertEqual(categories, {"Pet Melee", "Pet Spell"})

    def test_provisional_pet_does_not_receive_dps_credit(self) -> None:
        parser = LogLineParser("Aria")
        manager = EncounterManager("Aria")
        manager.process(parser.parse_line(line("a greater skeleton has been charmed.", 1)))
        manager.process(parser.parse_line(line("a greater skeleton hits an orc for 12 points of damage.", 2)))
        self.assertIsNone(manager.live)


if __name__ == "__main__":
    unittest.main()
