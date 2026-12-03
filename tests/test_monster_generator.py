from __future__ import annotations

import unittest
from pathlib import Path

from gms.content import load_content
from gms.content.monster_generator import MonsterGenerator

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "content" / "manifest.yaml"


class MonsterGeneratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bundle = load_content(MANIFEST)
        cls.monsters = MonsterGenerator(cls.bundle).generate()

    def test_generates_more_than_one_thousand_monsters(self) -> None:
        self.assertGreaterEqual(len(self.monsters), 1000)
        self.assertEqual(len({monster.id for monster in self.monsters}), len(self.monsters))

    def test_generated_monsters_cover_all_nine_tiers(self) -> None:
        self.assertEqual({monster.tier for monster in self.monsters}, set(range(1, 10)))

    def test_tier_seven_and_above_have_epithets(self) -> None:
        high_tier = [monster for monster in self.monsters if monster.tier >= 7]
        self.assertTrue(high_tier)
        self.assertTrue(all(monster.epithet for monster in high_tier))

    def test_some_monsters_have_multiple_elements(self) -> None:
        self.assertTrue(any(len(monster.elements) > 1 for monster in self.monsters))


if __name__ == "__main__":
    unittest.main()
