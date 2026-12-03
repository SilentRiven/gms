from __future__ import annotations

import unittest
from pathlib import Path

from gms.content import Monster, Talent, load_content
from gms.game import GameEngine

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "content" / "manifest.yaml"


class UniqueMonsterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bundle = load_content(MANIFEST)
        cls.unique_monsters = [
            monster
            for monster in cls.bundle.by_kind("monster")
            if isinstance(monster, Monster) and monster.unique
        ]

    def test_exactly_thirty_three_unique_monsters_exist(self) -> None:
        self.assertEqual(len(self.unique_monsters), 33)

    def test_unique_monsters_reference_unique_talents(self) -> None:
        for monster in self.unique_monsters:
            self.assertIsNotNone(monster.epithet)
            self.assertIsNotNone(monster.reward_talent)
            talent = self.bundle.require(monster.reward_talent)
            self.assertIsInstance(talent, Talent)
            self.assertEqual(talent.category.value, "unique_monster")
            self.assertEqual(talent.monster, monster.id)

    def test_unique_monster_rewards_are_all_distinct(self) -> None:
        talents = [monster.reward_talent for monster in self.unique_monsters]
        self.assertEqual(len(set(talents)), 33)

    def test_defeated_unique_monster_leaves_the_world_pool(self) -> None:
        engine = GameEngine(self.bundle, seed=7)
        game = engine.new_game("origin.starting_town", "talent.initial.element_seed")
        monster = self.unique_monsters[0]

        game = engine.apply_monster_victory_rewards(game, monster.id)

        pool_ids = {candidate.id for candidate in engine.monster_pool(game)}
        self.assertNotIn(monster.id, pool_ids)

    def test_low_level_regular_monsters_are_tier_gated(self) -> None:
        engine = GameEngine(self.bundle, seed=7)
        game = engine.new_game("origin.starting_town", "talent.initial.element_seed")
        regular_tiers = {
            monster.tier for monster in engine.monster_pool(game) if not monster.unique
        }
        self.assertEqual(regular_tiers, {1})

    def test_defeating_unique_monster_grants_its_talent_once(self) -> None:
        engine = GameEngine(self.bundle, seed=7)
        game = engine.new_game("origin.starting_town", "talent.initial.element_seed")
        monster = self.unique_monsters[0]

        game = engine.apply_monster_victory_rewards(game, monster.id)
        self.assertIn(monster.reward_talent, game.character.talents)

        game = engine.apply_monster_victory_rewards(game, monster.id)
        self.assertEqual(game.character.talents.count(monster.reward_talent), 1)


if __name__ == "__main__":
    unittest.main()
