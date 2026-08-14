from __future__ import annotations

import unittest

from eql_journal.parser.events import (
    CastProblemEvent, DamageCategory, DamageDealtEvent, DamageTakenEvent,
    KillEvent, MissEvent, SpellCastEvent, SpellResistEvent, UnknownMeaningfulEvent,
)
from eql_journal.parser.log_line_parser import LogLineParser

from .helpers import line


class CombatParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = LogLineParser("Aria")

    def test_melee_skill_critical_spell_dot_shield_and_incoming(self) -> None:
        melee = self.parser.parse_line(line("You slash a goblin for 123 points of damage."))
        self.assertIsInstance(melee, DamageDealtEvent)
        self.assertEqual(melee.amount, 123)
        self.assertEqual(melee.category, DamageCategory.MELEE)

        skill = self.parser.parse_line(line("You kick a goblin for 44 points of damage."))
        self.assertEqual(skill.category, DamageCategory.SKILL)

        spell = self.parser.parse_line(line("Your Ice Spear hits a goblin for 1,250 points of cold damage (Critical)."))
        self.assertEqual(spell.ability, "Ice Spear")
        self.assertEqual(spell.amount, 1250)
        self.assertTrue(spell.critical)

        dot = self.parser.parse_line(line("a goblin has taken 55 damage from your Burning Blood."))
        self.assertEqual(dot.category, DamageCategory.DOT)
        self.assertTrue(dot.is_dot)

        shield = self.parser.parse_line(line("a goblin is hit by YOUR Shield of Flame for 31 points of damage."))
        self.assertEqual(shield.category, DamageCategory.DAMAGE_SHIELD)

        incoming = self.parser.parse_line(line("a goblin hits You for 78 points of damage."))
        self.assertIsInstance(incoming, DamageTakenEvent)
        self.assertEqual(incoming.actor, "a goblin")

    def test_miss_kill_cast_resist_and_fail_safe_unknown(self) -> None:
        miss = self.parser.parse_line(line("You try to hit a goblin, but miss!"))
        self.assertIsInstance(miss, MissEvent)
        kill = self.parser.parse_line(line("You have slain a goblin!"))
        self.assertIsInstance(kill, KillEvent)
        self.assertEqual(kill.creature, "a goblin")
        self.assertIsInstance(self.parser.parse_line(line("You begin casting Ice Spear.")), SpellCastEvent)
        self.assertIsInstance(self.parser.parse_line(line("a goblin resisted your Ice Spear.")), SpellResistEvent)
        self.assertIsInstance(self.parser.parse_line(line("Your spell fizzles!")), CastProblemEvent)
        self.assertIsInstance(self.parser.parse_line(line("A strange combat hit happens.")), UnknownMeaningfulEvent)
        self.assertIsNone(self.parser.parse_line("not a timestamped log line"))


if __name__ == "__main__":
    unittest.main()

