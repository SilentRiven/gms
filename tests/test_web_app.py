from __future__ import annotations

import unittest
from pathlib import Path

from gms.content import load_content
from gms.game import GameEngine
from gms.web import create_app

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "content" / "manifest.yaml"


class WebAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bundle = load_content(MANIFEST)

    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        self.app = create_app(self.bundle)
        self.client = TestClient(self.app)

    def test_index_lists_origins(self) -> None:
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("边境小镇", response.text)
        self.assertIn("王都学者", response.text)
        self.assertIn("创造属于自己的神话", response.text)
        self.assertNotIn("九位邪神", response.text)

    def test_new_game_shows_five_initial_talents(self) -> None:
        response = self.client.get("/new", params={"origin_id": "origin.starting_town"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("选择初始魔法天赋", response.text)
        self.assertEqual(response.text.count("选择这个天赋"), 5)
        self.assertIn("评级", response.text)

    def test_talent_selection_uses_grade_art_and_animated_cards(self) -> None:
        response = self.client.get("/new", params={"origin_id": "origin.starting_town"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("talent-card", response.text)
        self.assertIn("grade-", response.text)
        self.assertIn("talent-sigil", response.text)

    def test_arcane_sigil_asset_is_served(self) -> None:
        response = self.client.get("/static/arcane-sigil.svg")
        self.assertEqual(response.status_code, 200)
        self.assertIn("svg", response.headers["content-type"])

    def test_start_game_renders_play_page(self) -> None:
        response = self.client.post(
            "/new",
            params={"origin_id": "origin.starting_town", "talent_id": "talent.initial.element_seed"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.url.path, "/play")
        self.assertIn("第 1 年", response.text)
        self.assertIn("冥想", response.text)
        self.assertIn("法师等级", response.text)
        self.assertIn("初级法师", response.text)

    def test_certification_redirects_and_raises_mage_level(self) -> None:
        engine = GameEngine(self.bundle, seed=7)
        game = engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.attributes.intelligence = 60
        game.character.attributes.spirit = 50
        self.app.state.game = game

        response = self.client.post("/certify", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.url.path, "/play")
        self.assertGreater(self.app.state.game.character.mage_level, 1)

    def test_action_redirects_to_play_and_advances_game(self) -> None:
        self.client.post(
            "/new",
            params={"origin_id": "origin.starting_town", "talent_id": "talent.initial.element_seed"},
        )
        response = self.client.post(
            "/action",
            params={"action": "meditate", "months": 1},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.url.path, "/play")
        self.assertEqual(self.app.state.game.days_elapsed, 30)
        self.assertIn("第 1 年 2 月", response.text)

    def test_stale_get_action_redirects_without_advancing(self) -> None:
        self.client.post(
            "/new",
            params={"origin_id": "origin.starting_town", "talent_id": "talent.initial.element_seed"},
        )
        response = self.client.get(
            "/action",
            params={"action": "adventure", "months": 12},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/play")
        self.assertEqual(self.app.state.game.days_elapsed, 0)

    def test_refreshing_play_does_not_advance_time(self) -> None:
        self.client.post(
            "/new",
            params={"origin_id": "origin.starting_town", "talent_id": "talent.initial.element_seed"},
        )
        self.client.post(
            "/action",
            params={"action": "meditate", "months": 1},
            follow_redirects=True,
        )
        response = self.client.get("/play")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.app.state.game.days_elapsed, 30)

    def test_shop_is_available_after_settlement_and_can_buy_item(self) -> None:
        engine = GameEngine(self.bundle, seed=7)
        game = engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.resources["gold"] = 100
        game.days_elapsed = 30
        game.months_elapsed = 1
        self.app.state.game = game

        response = self.client.get("/play")
        self.assertEqual(response.status_code, 200)
        self.assertIn("系统商店", response.text)
        self.assertIn("明心魔药", response.text)

        response = self.client.post(
            "/buy",
            params={"item_id": "shop_item.mind_potion"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.url.path, "/play")
        self.assertEqual(self.app.state.game.character.resources["gold"], 70)

    def test_plunder_reward_options_are_shown_and_can_be_claimed(self) -> None:
        engine = GameEngine(self.bundle, seed=7)
        game = engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.character.talents.append("talent.level.20.baoquan_juequ")
        game.flags["plunder_ready"] = True
        self.app.state.game = game

        response = self.client.get("/play")
        self.assertEqual(response.status_code, 200)
        self.assertIn("暴权攫取", response.text)
        self.assertIn("随机属性", response.text)
        self.assertIn("元素专精", response.text)
        self.assertIn("奥术专精", response.text)

        response = self.client.post("/plunder", params={"choice": "attribute"}, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.url.path, "/play")
        self.assertFalse(self.app.state.game.flags.get("plunder_ready"))

    def test_resolution_requirements_are_shown_and_unmet_option_is_disabled(self) -> None:
        engine = GameEngine(self.bundle, seed=7)
        game = engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.flags["nessera_projection_seen"] = True
        self.app.state.game = game

        response = self.client.get("/play")
        self.assertEqual(response.status_code, 200)
        self.assertIn("精神 ≥ 25", response.text)
        self.assertIn("暂不可用", response.text)

    def test_end_screen_shows_life_and_world_endings(self) -> None:
        engine = GameEngine(self.bundle, seed=7)
        game = engine.new_game("origin.starting_town", "talent.initial.element_seed")
        game.days_elapsed = 108 * 30
        game.months_elapsed = 108
        engine._after_month(game)
        self.app.state.game = game
        response = self.client.get("/play")
        self.assertEqual(response.status_code, 200)
        self.assertIn("未知降临", response.text)
        self.assertIn("安静的法术师", response.text)


if __name__ == "__main__":
    unittest.main()
