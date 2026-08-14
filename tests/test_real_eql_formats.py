from __future__ import annotations

import unittest
from pathlib import Path

from eql_journal.parser.events import (
    CastProblemEvent,
    DamageCategory,
    DamageDealtEvent,
    DamageTakenEvent,
    HealDoneEvent,
    HealReceivedEvent,
    LootHandling,
    LootMergeEvent,
    MissEvent,
    PetConfidence,
    PetIdentifiedEvent,
    SpellCastEvent,
)
from eql_journal.parser.log_line_parser import LogLineParser

from .helpers import line


class RealEqlLootFormatTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = LogLineParser("Vataro")

    def test_every_sanitized_real_loot_fixture_line_is_recognized(self) -> None:
        fixture = Path("tests/fixtures/eql_real_format_loot.txt")
        events = [
            self.parser.parse_line(value)
            for value in fixture.read_text(encoding="utf-8").splitlines()
            if value
        ]
        self.assertTrue(all(event is not None for event in events))
        self.assertIsInstance(events[-1], LootMergeEvent)

    def test_articles_numeric_quantity_and_possessive_corpse(self) -> None:
        singular = self.parser.parse_line(line("--You have looted a Bone Chip from a decaying skeleton's corpse.--"))
        self.assertEqual((singular.item, singular.quantity, singular.source_creature), ("Bone Chip", 1, "a decaying skeleton"))
        article_an = self.parser.parse_line(line("--You have looted an Item Name from named creature's corpse.--"))
        self.assertEqual(article_an.item, "Item Name")
        stacked = self.parser.parse_line(line("--You have looted 12 Spider Silks from a giant spider's corpse.--"))
        self.assertEqual((stacked.item, stacked.quantity, stacked.source_creature), ("Spider Silks", 12, "a giant spider"))

    def test_auto_sell_auto_store_and_open_ended_destination(self) -> None:
        sold = self.parser.parse_line(line("You looted 2 Spider Silk from a giant spider's corpse and sold it for 2 gold, 8 silver and 6 copper."))
        self.assertEqual(sold.handling, LootHandling.AUTO_SOLD)
        self.assertEqual(sold.item, "Spider Silk")
        self.assertEqual(sold.quantity, 2)
        self.assertEqual(sold.sale_coin, "2 gold, 8 silver and 6 copper")
        stored = self.parser.parse_line(line("You looted a Dragon's Scale from an ancient dragon's corpse and stored it in your dragon hoard"))
        self.assertEqual(stored.handling, LootHandling.AUTO_STORED)
        self.assertEqual(stored.item, "Dragon's Scale")
        self.assertEqual(stored.source_creature, "an ancient dragon")
        self.assertEqual(stored.storage_destination, "dragon hoard")

    def test_upgrade_preserves_original_and_result_and_merge_is_separate(self) -> None:
        upgraded = self.parser.parse_line(line("You looted a Crushbone Belt +2 from orc centurion's corpse to create a Crushbone Belt +5"))
        self.assertEqual(upgraded.handling, LootHandling.UPGRADE)
        self.assertEqual(upgraded.item, "Crushbone Belt +2")
        self.assertEqual(upgraded.resulting_item, "Crushbone Belt +5")
        merge = self.parser.parse_line(line("You have successfully merged two items together to create a new item: Crushbone Belt +5"))
        self.assertIsInstance(merge, LootMergeEvent)
        self.assertEqual(merge.resulting_item, "Crushbone Belt +5")


class RealEqlCombatFormatTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = LogLineParser("Vataro")

    def test_player_melee_critical_annotation_and_broad_verbs(self) -> None:
        critical = self.parser.parse_line(line("You slash orc pawn for 10 points of damage. (Critical)"))
        self.assertIsInstance(critical, DamageDealtEvent)
        self.assertTrue(critical.critical)
        self.assertEqual(critical.annotation, "Critical")
        bow = self.parser.parse_line(line("You shoot orc pawn for 12 points of damage. (Double Bow Shot)"))
        self.assertEqual(bow.amount, 12)
        self.assertFalse(bow.critical)
        self.assertEqual(bow.annotation, "Double Bow Shot")
        frenzy = self.parser.parse_line(line("You frenzy on orc pawn for 14 points of damage."))
        self.assertEqual(frenzy.category, DamageCategory.SKILL)

    def test_real_miss_and_avoid_shapes(self) -> None:
        miss = self.parser.parse_line(line("You try to slash orc pawn, but miss!"))
        self.assertIsInstance(miss, MissEvent)
        self.assertEqual(miss.outcome, "miss")
        dodge = self.parser.parse_line(line("You try to slash orc pawn, but orc pawn dodges!"))
        self.assertEqual(dodge.outcome, "dodge")
        incoming_miss = self.parser.parse_line(line("Orc centurion tries to hit YOU, but misses!"))
        self.assertEqual(incoming_miss.target, "YOU")
        incoming_dodge = self.parser.parse_line(line("Orc centurion tries to hit YOU, but YOU dodge!"))
        self.assertTrue(incoming_dodge.avoided)

    def test_non_melee_school_dot_shield_and_incoming_damage(self) -> None:
        unnamed = self.parser.parse_line(line("You hit orc pawn for 20 points of non-melee damage."))
        self.assertEqual(unnamed.category, DamageCategory.SPELL)
        self.assertEqual(unnamed.ability, "Non-melee Damage")
        named = self.parser.parse_line(line("You hit orc centurion for 13 points of fire damage by Burn."))
        self.assertEqual(named.ability, "Burn")
        self.assertEqual(named.school, "fire")
        dot = self.parser.parse_line(line("Orc centurion has taken 10 damage from your Poison Bolt."))
        self.assertEqual((dot.actor, dot.ability, dot.category), ("You", "Poison Bolt", DamageCategory.DOT))
        pet_dot = self.parser.parse_line(line("Orc centurion has taken 1 damage from Disease Cloud by Jibekn."))
        self.assertEqual((pet_dot.actor, pet_dot.ability), ("Jibekn", "Disease Cloud"))
        shield = self.parser.parse_line(line("Orc centurion is burned by YOUR flames for 5 points of non-melee damage."))
        self.assertEqual((shield.actor, shield.category), ("You", DamageCategory.DAMAGE_SHIELD))
        incoming_melee = self.parser.parse_line(line("Orc centurion hits YOU for 4 points of damage."))
        self.assertIsInstance(incoming_melee, DamageTakenEvent)
        incoming_spell = self.parser.parse_line(line("ice boned skeleton hit you for 20 points of cold damage by Ice Bone Frost Burst."))
        self.assertIsInstance(incoming_spell, DamageTakenEvent)
        self.assertEqual((incoming_spell.school, incoming_spell.ability), ("cold", "Ice Bone Frost Burst"))
        incoming_dot = self.parser.parse_line(line("You have taken 1 damage from Rabies by Gynok Moltor."))
        self.assertIsInstance(incoming_dot, DamageTakenEvent)
        self.assertTrue(incoming_dot.is_dot)
        incoming_burn = self.parser.parse_line(line("YOU are burned by searing flames for 6 points of non-melee damage!"))
        self.assertIsInstance(incoming_burn, DamageTakenEvent)

    def test_bard_cast_interrupted_and_named_fizzle(self) -> None:
        song = self.parser.parse_line(line("You begin to sing Solon's Song of the Sirens."))
        self.assertIsInstance(song, SpellCastEvent)
        self.assertEqual(song.spell, "Solon's Song of the Sirens")
        interrupted = self.parser.parse_line(line("Your Stinging Swarm spell is interrupted."))
        self.assertIsInstance(interrupted, CastProblemEvent)
        self.assertEqual((interrupted.kind, interrupted.spell), ("interrupted", "Stinging Swarm"))
        fizzle = self.parser.parse_line(line("Your Lifespike spell fizzles!"))
        self.assertEqual((fizzle.kind, fizzle.spell), ("fizzle", "Lifespike"))


class RealEqlHealingAndPetFormatTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = LogLineParser("Vataro")

    def test_direct_attempted_hot_and_incoming_heals(self) -> None:
        direct = self.parser.parse_line(line("You healed Kaybek for 10 hit points by Lifespike."))
        self.assertIsInstance(direct, HealDoneEvent)
        attempted = self.parser.parse_line(line("You healed Kaybek for 7 (10) hit points by Lifespike."))
        self.assertEqual((attempted.actual_amount, attempted.attempted_amount, attempted.overheal), (7, 10, 3))
        hot = self.parser.parse_line(line("You healed Kaybek over time for 11 hit points by Budding Heal."))
        self.assertTrue(hot.is_hot)
        anonymous = self.parser.parse_line(line("You have been healed for 30 hit points."))
        self.assertIsInstance(anonymous, HealReceivedEvent)
        self.assertIsNone(anonymous.attempted_amount)
        named = self.parser.parse_line(line("Aamilea healed you for 56 hit points by Light Healing."))
        self.assertIsInstance(named, HealReceivedEvent)
        incoming_hot = self.parser.parse_line(line("Aenari healed you over time for 8 hit points by Echoing Light."))
        self.assertIsInstance(incoming_hot, HealReceivedEvent)
        self.assertTrue(incoming_hot.is_hot)

    def test_pet_attack_tell_leader_claim_and_charm_evidence(self) -> None:
        attack = self.parser.parse_line(line("Jibekn told you, 'Attacking orc centurion Master.'"))
        self.assertIsInstance(attack, PetIdentifiedEvent)
        self.assertEqual(attack.confidence, PetConfidence.CONFIRMED)
        leader = self.parser.parse_line(line("Genektik says, 'My leader is Vataro.'"))
        self.assertIsInstance(leader, PetIdentifiedEvent)
        self.assertEqual(leader.pet_name, "Genektik")
        other_leader = self.parser.parse_line(line("NearbyPet says, 'My leader is SomebodyElse.'"))
        self.assertNotIsInstance(other_leader, PetIdentifiedEvent)
        charm = self.parser.parse_line(line("a greater skeleton has been charmed."))
        self.assertIsInstance(charm, PetIdentifiedEvent)
        self.assertTrue(charm.charmed)
        self.assertEqual(charm.confidence, PetConfidence.PROVISIONAL)

    def test_weak_charm_cue_requires_own_charm_cast(self) -> None:
        self.assertNotIsInstance(self.parser.parse_line(line("a puma blinks.", 1)), PetIdentifiedEvent)
        self.parser.parse_line(line("You begin casting Alluring Charm.", 2))
        cue = self.parser.parse_line(line("a puma blinks.", 3))
        self.assertIsInstance(cue, PetIdentifiedEvent)
        self.assertTrue(cue.charmed)
        self.assertEqual(cue.confidence, PetConfidence.PROVISIONAL)


if __name__ == "__main__":
    unittest.main()
