from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import patch

from gms.content import Spell, load_content
from gms.game import GameEngine, GameRuleError, GameStatus

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "content" / "manifest.yaml"


class GameEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bundle = load_content(MANIFEST)

    def setUp(self) -> None:
        self.engine = GameEngine(self.bundle, seed=7)

    def test_new_game_initializes_from_origin(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")

        self.assertEqual(game.status, GameStatus.PLAYING)
        self.assertEqual(game.character.origin_id, "origin.starting_town")
        origin = self.bundle.require("origin.starting_town")
        for attribute in ["intelligence", "spirit", "strength", "agility", "perception", "luck"]:
            value = getattr(game.character.attributes, attribute)
            attribute_range = getattr(origin.attribute_ranges, attribute)
            self.assertGreaterEqual(value, attribute_range.min)
            self.assertLessEqual(value, attribute_range.max)
        self.assertEqual(game.days_elapsed, 0)
        self.assertEqual(self.engine.year(game), 1)
        self.assertEqual(self.engine.month(game), 1)
        self.assertEqual(game.character.known_spells, ["spell.element.fire.fireball"])

    def test_meditation_advances_time_and_increases_spirit(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        before_spirit = game.character.attributes.spirit
        before_intelligence = game.character.attributes.intelligence
        game = self.engine.act(game, "meditate", months=1)

        self.assertEqual(game.days_elapsed, 30)
        self.assertEqual(game.months_elapsed, 1)
        self.assertEqual(self.engine.year(game), 1)
        self.assertEqual(self.engine.month(game), 2)
        self.assertAlmostEqual(game.character.attributes.spirit, before_spirit + 30)
        self.assertAlmostEqual(game.character.attributes.intelligence, before_intelligence + 30)
        self.assertTrue(any("精神 +30" in line and "智力 +30" in line for line in game.log))

    def test_draws_five_unique_initial_talent_candidates(self) -> None:
        talents = self.engine.draw_initial_talents("origin.starting_town", count=5, seed=11)

        self.assertEqual(len(talents), 5)
        self.assertEqual(len({talent.id for talent in talents}), 5)
        self.assertTrue(all(talent.category.value == "initial" for talent in talents))
        self.assertTrue(all(talent.grade for talent in talents))

    def test_meditation_gain_scales_with_mage_stage(self) -> None:
        expected = {
            1: 1,
            31: 2,
            51: 5,
            61: 7,
            71: 10,
            81: 30,
        }
        for mage_level, gain in expected.items():
            with self.subTest(mage_level=mage_level):
                game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
                game.character.mage_level = mage_level
                before_int = game.character.attributes.intelligence
                before_spirit = game.character.attributes.spirit
                game = self.engine.act(game, "meditate", months=1)
                self.assertAlmostEqual(game.character.attributes.intelligence, before_int + gain * 30)
                self.assertAlmostEqual(game.character.attributes.spirit, before_spirit + gain * 30)

    def test_annual_certification_raises_mage_level_from_stats(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.attributes.intelligence = 60
        game.character.attributes.spirit = 50

        game = self.engine.certify_mage(game)

        self.assertEqual(game.character.mage_level, 38)
        self.assertEqual(self.engine.mage_stage(game.character.mage_level), "中级法师")
        with self.assertRaises(GameRuleError):
            self.engine.certify_mage(game)

    def test_primary_mage_certification_requires_balanced_stats_above_100(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.attributes.intelligence = 50
        game.character.attributes.spirit = 50
        self.assertFalse(self.engine.can_certify(game))
        with self.assertRaises(GameRuleError):
            self.engine.certify_mage(game)

        game.character.attributes.intelligence = 80
        game.character.attributes.spirit = 21
        self.assertFalse(self.engine.can_certify(game))
        with self.assertRaises(GameRuleError):
            self.engine.certify_mage(game)

        game.character.attributes.intelligence = 60
        game.character.attributes.spirit = 50
        self.assertTrue(self.engine.can_certify(game))

    def test_initial_talent_applies_attributes_spells_and_talent_id(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        origin = self.bundle.require("origin.starting_town")
        minimum = origin.attribute_ranges.intelligence.min + 2

        self.assertIn("talent.initial.element_seed", game.character.talents)
        self.assertIn("spell.element.fire.fireball", game.character.known_spells)
        self.assertGreaterEqual(game.character.attributes.intelligence, minimum)

    def test_each_new_life_gets_a_different_seed(self) -> None:
        first = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        second = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")

        self.assertNotEqual(first.seed, second.seed)

    def test_study_learns_two_spells_per_month_and_sets_life_tag(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        before_count = len(game.character.known_spells)
        game = self.engine.act(game, "study", months=1)

        self.assertEqual(len(game.character.known_spells), before_count + 2)
        self.assertEqual(len(game.character.known_spells), len(set(game.character.known_spells)))
        self.assertTrue(game.flags.get("studied_magic"))
        self.assertIn("research", game.life_tags)
        self.assertTrue(any("研习 30 天" in line and "结算 2 次" in line for line in game.log))

    def test_missed_deadline_triggers_calamity_and_double_ending(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.days_elapsed = 108 * 30
        game.months_elapsed = 108
        self.engine._after_month(game)

        self.assertEqual(game.status, GameStatus.ENDED)
        self.assertEqual(game.world_ending_id, "ending.failure.unknown_arrival")
        self.assertIsNotNone(game.life_ending_id)
        self.assertTrue(game.flags.get("world_ending_unknown_god"))

    def test_meditation_can_discover_omen_and_projection(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.attributes.perception = 20
        for _ in range(90):
            if game.status is not GameStatus.PLAYING:
                break
            game = self.engine.act(game, "meditate", months=1)

        self.assertEqual(game.status, GameStatus.AWAITING_CHOICE)
        self.assertEqual(game.pending_event_id, "event.god.nessera.omen.starless_night")

        game = self.engine.choose(game, "record")
        self.assertTrue(game.flags.get("nessera_starless_night"))

        for _ in range(48):
            if game.status is not GameStatus.PLAYING:
                break
            game = self.engine.act(game, "meditate", months=1)

        self.assertEqual(game.status, GameStatus.AWAITING_CHOICE)
        self.assertEqual(game.pending_event_id, "event.god.nessera.projection.history")

    def test_adventure_logs_monster_encounter_and_result(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game = self.engine.act(game, "adventure", months=1)
        joined = '\n'.join(game.log)

        self.assertIn("冒险委托", joined)
        self.assertIn("遭遇", joined)
        self.assertIn("战斗", joined)
        monster_names = [
            monster.display_name
            for monster in [*self.bundle.by_kind("monster"), *self.engine.generated_monsters]
        ]
        self.assertTrue(any(name in joined for name in monster_names))
        self.assertTrue("收获" in joined or "撤退" in joined)

    def test_artifact_grade_odds_improve_with_mage_level(self) -> None:
        low = self.engine.artifact_grade_weights(1)
        high = self.engine.artifact_grade_weights(100)

        self.assertGreater(low["IRON"], low["DRAGON"])
        self.assertGreater(high["DRAGON"], high["IRON"])
        self.assertAlmostEqual(sum(low.values()), 100.0)
        self.assertEqual(low["DEMIGOD"], 0)
        self.assertEqual(low["GOD"], 0)
        self.assertGreater(self.engine.artifact_grade_weights(60)["DEMIGOD"], 0)
        self.assertGreater(self.engine.artifact_grade_weights(60)["GOD"], 0)
        self.assertLessEqual(self.engine.artifact_grade_weights(100)["DEMIGOD"], 10.0)
        self.assertLessEqual(self.engine.artifact_grade_weights(100)["GOD"], 2.0)

    def test_special_opportunity_grants_divine_insight(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.flags["nessera_projection_seen"] = True

        game = self.engine.act(game, "meditate", months=1)

        self.assertEqual(game.status, GameStatus.AWAITING_CHOICE)
        self.assertEqual(game.pending_event_id, "event.system.special.divine_insight")
        game = self.engine.choose(game, "accept")
        self.assertIn("talent.initial.divine_insight", game.character.talents)

    def test_god_item_requires_prerequisite_talent(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.resources["gold"] = 1000
        game.shop_artifact_offers = ["shop_item.creation_shard"]

        with self.assertRaises(GameRuleError):
            self.engine.buy_item(game, "shop_item.creation_shard")

        game.character.talents.append("talent.initial.divine_insight")
        game = self.engine.buy_item(game, "shop_item.creation_shard")
        self.assertIn("你购买了【创世碎片】", game.log[-1])

    def test_shop_never_refreshes_demigod_or_god_items_before_level_60(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.mage_level = 59
        for month in range(1, 13):
            game.days_elapsed = month * 30
            game.months_elapsed = month
            game = self.engine.refresh_shop(game)
            grades = {self.bundle.require(item_id).item_grade.value for item_id in game.shop_artifact_offers}
            self.assertNotIn("DEMIGOD", grades)
            self.assertNotIn("GOD", grades)

    def test_shop_refresh_creates_five_unique_artifact_offers(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.days_elapsed = 30
        game.months_elapsed = 1
        game = self.engine.refresh_shop(game)

        self.assertEqual(len(game.shop_artifact_offers), 5)
        self.assertEqual(len(set(game.shop_artifact_offers)), 5)
        for item_id in game.shop_artifact_offers:
            item = self.bundle.require(item_id)
            self.assertEqual(item.item_type, "artifact")
            self.assertIsNotNone(item.item_grade)

    def test_shop_potion_permanently_increases_attribute_and_spends_gold(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.resources["gold"] = 100
        before_intelligence = game.character.attributes.intelligence

        game = self.engine.buy_item(game, "shop_item.mind_potion")

        self.assertAlmostEqual(game.character.attributes.intelligence, before_intelligence + 1)
        self.assertEqual(game.character.resources["gold"], 70)

    def test_shop_artifact_increases_final_combat_power(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.resources["gold"] = 100
        game.shop_artifact_offers = ["shop_item.apprentice_focus"]
        before_power = self.engine.final_magic_power(game)

        game = self.engine.buy_item(game, "shop_item.apprentice_focus")

        self.assertGreater(self.engine.final_magic_power(game), before_power)
        self.assertEqual(game.character.resources["gold"], 80)

    def test_shop_purchase_rejects_insufficient_gold(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.resources["gold"] = 0

        with self.assertRaises(GameRuleError):
            self.engine.buy_item(game, "shop_item.mind_potion")

    def test_plunder_element_mastery_uses_last_monster_element(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.talents.append("talent.level.20.baoquan_juequ")
        game.flags["plunder_ready"] = True
        game.flags["last_monster_elements"] = ["fire"]

        game = self.engine.claim_plunder(game, "element_mastery")

        self.assertEqual(game.mastery_points.get("fire"), 1)

    def test_plunder_talent_creates_reward_and_claim_resets_it(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.talents.append("talent.level.20.baoquan_juequ")
        game.character.attributes.intelligence = 500
        game.character.attributes.spirit = 500
        game.character.attributes.strength = 500
        game.character.level = 100
        game.character.known_spells = [doc.id for doc in self.bundle.by_kind("spell") if isinstance(doc, Spell)]
        game.flags["plunder_progress"] = 2

        class FixedRng:
            def random(self):
                return 0.0

            def choice(self, sequence):
                return sequence[0]

            def choices(self, sequence, weights=None, k=1):
                return [sequence[0]]

        with patch.object(self.engine, "_rng", return_value=FixedRng()):
            game = self.engine.act(game, "adventure", months=1)

        self.assertTrue(game.flags.get("plunder_ready"))
        before = sum(game.character.attributes.model_dump().values())
        game = self.engine.claim_plunder(game, "attribute")
        self.assertFalse(game.flags.get("plunder_ready"))
        self.assertGreater(sum(game.character.attributes.model_dump().values()), before)

    def test_resolution_choice_availability_checks_requirements(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.flags["nessera_projection_seen"] = True
        report = self.bundle.require("event.god.nessera.resolution.report")
        choice = report.choices[0]

        self.assertFalse(self.engine.choice_available(game, choice))
        self.assertIn("精神", self.engine.requirements_text(choice.requirements))
        self.assertIn("25", self.engine.requirements_text(choice.requirements))

        game.character.attributes.spirit = 25
        self.assertTrue(self.engine.choice_available(game, choice))

    def test_resolution_with_enough_stats_ends_with_world_and_life_endings(self) -> None:
        game = self.engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.attributes.spirit = 50
        game.great_creation = 30
        game.flags["nessera_projection_seen"] = True

        game = self.engine.begin_resolution(game, "event.god.nessera.resolution.report")
        game = self.engine.choose(game, "report")

        self.assertEqual(game.status, GameStatus.ENDED)
        self.assertEqual(game.world_ending_id, "ending.normal.first_god_contained")
        self.assertIsNotNone(game.life_ending_id)


if __name__ == "__main__":
    unittest.main()
