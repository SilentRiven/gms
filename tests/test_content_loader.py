from __future__ import annotations

import tempfile
import textwrap
import unittest
from pathlib import Path

from gms.content import ContentValidationError, EvilGod, Monster, Spell, Talent, load_content

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "content" / "manifest.yaml"


def write_manifest(tmp: Path, files: list[str]) -> Path:
    manifest = tmp / "manifest.yaml"
    lines = ["schema_version: 1", "content_version: 0.1.0", "status: draft", "files:"]
    lines.extend(f"  - {name}" for name in files)
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return manifest


class ContentLoaderTests(unittest.TestCase):
    def test_loads_sample_manifest_and_indexes_typed_documents(self) -> None:
        bundle = load_content(MANIFEST)

        self.assertGreaterEqual(len(bundle.documents), 26)
        god = bundle.require("god.nessera")
        self.assertIsInstance(god, EvilGod)
        self.assertEqual(god.true_name, "涅瑟拉")

        spell = bundle.require("spell.element.fire.fireball")
        self.assertIsInstance(spell, Spell)
        self.assertEqual(spell.tier, 1)

    def test_origins_define_ranges_resources_and_growth(self) -> None:
        bundle = load_content(MANIFEST)
        origins = bundle.by_kind("origin")

        self.assertGreaterEqual(len(origins), 2)
        for origin in origins:
            for attribute in ["intelligence", "spirit", "strength", "agility", "perception", "luck"]:
                attribute_range = getattr(origin.attribute_ranges, attribute)
                self.assertLessEqual(attribute_range.min, attribute_range.max)
            self.assertTrue(origin.starting_resources)
            self.assertTrue(origin.growth_modifiers)

    def test_original_constitution_talents_exist_and_stay_below_sss(self) -> None:
        bundle = load_content(MANIFEST)
        constitutions = [
            doc
            for doc in bundle.by_kind("talent")
            if isinstance(doc, Talent) and "constitution" in doc.tags
        ]

        self.assertGreaterEqual(len(constitutions), 8)
        self.assertTrue(all(talent.category.value == "initial" for talent in constitutions))
        self.assertTrue(all(talent.grade.value != "SSS" for talent in constitutions))

    def test_shop_items_exist_with_prices_and_effects(self) -> None:
        bundle = load_content(MANIFEST)
        items = bundle.by_kind("shop_item")

        self.assertGreaterEqual(len(items), 8)
        self.assertTrue(all(item.price > 0 for item in items))
        self.assertTrue(all(item.effects for item in items))

    def test_god_items_require_a_prerequisite_talent(self) -> None:
        bundle = load_content(MANIFEST)
        god_items = [
            item for item in bundle.by_kind("shop_item")
            if item.item_type == "artifact" and item.item_grade.value == "GOD"
        ]
        self.assertTrue(god_items)
        for item in god_items:
            self.assertIsNotNone(item.required_talent)
            self.assertIn(item.required_talent, bundle.documents)

    def test_artifacts_have_four_grades_and_potions_are_fixed(self) -> None:
        bundle = load_content(MANIFEST)
        artifacts = [item for item in bundle.by_kind("shop_item") if item.item_type == "artifact"]
        potions = [item for item in bundle.by_kind("shop_item") if item.item_type == "potion"]

        self.assertEqual(
            {item.item_grade.value for item in artifacts},
            {"IRON", "MITHRIL", "ASTRAL", "DRAGON", "DEMIGOD", "GOD"},
        )
        self.assertTrue(potions)
        self.assertTrue(all(item.item_grade is None for item in potions))

    def test_only_great_creation_talent_has_sss_grade(self) -> None:
        bundle = load_content(MANIFEST)
        talents = [doc for doc in bundle.by_kind("talent") if isinstance(doc, Talent)]
        sss = [talent for talent in talents if talent.grade.value == "SSS"]

        self.assertEqual(len(sss), 1)
        self.assertEqual(sss[0].name, "大创造术")
        self.assertTrue(all(talent.grade.value != "SSS" for talent in talents if talent.id != sss[0].id))

    def test_monster_pool_covers_nine_tiers_and_elemental_mastery_drops(self) -> None:
        bundle = load_content(MANIFEST)
        monsters = [doc for doc in bundle.by_kind("monster") if isinstance(doc, Monster)]

        self.assertEqual({monster.tier for monster in monsters}, set(range(1, 10)))
        self.assertTrue(all(monster.elements for monster in monsters))
        for monster in monsters:
            if monster.tier >= 4:
                self.assertGreaterEqual(monster.mastery_drop, 1)

    def test_rejects_duplicate_document_ids(self) -> None:
        with tempfile.TemporaryDirectory() as raw_tmp:
            tmp = Path(raw_tmp)
            (tmp / "spells.yaml").write_text(
                textwrap.dedent(
                    """\
                    schema_version: 1
                    kind: spell
                    id: spell.element.fire.fireball
                    name: 火球术
                    description: 第一个法术
                    tags: []
                    school: element
                    element: fire
                    tier: 1
                    rarity: common
                    lore: 同一条内容
                    acquisition:
                      weight: 100
                      sources: [study]
                    ---
                    schema_version: 1
                    kind: spell
                    id: spell.element.fire.fireball
                    name: 火球术副本
                    description: 重复 ID
                    tags: []
                    school: element
                    element: fire
                    tier: 1
                    rarity: common
                    lore: 重复内容
                    acquisition:
                      weight: 100
                      sources: [study]
                    """
                ),
                encoding="utf-8",
            )
            manifest = write_manifest(tmp, ["spells.yaml"])

            with self.assertRaises(ContentValidationError) as ctx:
                load_content(manifest)

            self.assertIn("duplicate id", str(ctx.exception).lower())

    def test_rejects_missing_cross_references(self) -> None:
        with tempfile.TemporaryDirectory() as raw_tmp:
            tmp = Path(raw_tmp)
            (tmp / "god.yaml").write_text(
                textwrap.dedent(
                    """\
                    schema_version: 1
                    kind: evil_god
                    id: god.missing_refs
                    name: 缺失引用之神
                    description: 用于校验引用
                    tags: []
                    true_name: 缺失
                    epithet: 引用之影
                    domains: [测试]
                    timeline:
                      omen_from_year: 1
                      projection_from_year: 2
                      deadline_year: 10
                    references:
                      omen_events: [event.missing.omen]
                      projection_event: event.missing.projection
                      resolution_events: [event.missing.resolution]
                    authority_talent: talent.missing.authority
                    special_talents: [talent.missing.special]
                    death_text:
                      unknown_name: ？？？？？降临
                      known_name: 缺失降临
                    deadline_check:
                      calamity_power: 1000
                      survival_stat: survival_power
                      failure_effect: kill_player
                      success_effect: lock_world_ending
                    """
                ),
                encoding="utf-8",
            )
            manifest = write_manifest(tmp, ["god.yaml"])

            with self.assertRaises(ContentValidationError) as ctx:
                load_content(manifest)

            message = str(ctx.exception)
            self.assertIn("missing reference", message.lower())
            self.assertIn("talent.missing.authority", message)

    def test_rejects_spell_tier_out_of_range(self) -> None:
        with tempfile.TemporaryDirectory() as raw_tmp:
            tmp = Path(raw_tmp)
            (tmp / "spells.yaml").write_text(
                textwrap.dedent(
                    """\
                    schema_version: 1
                    kind: spell
                    id: spell.element.fire.invalid_tier
                    name: 非法阶位法术
                    description: tier 超出范围
                    tags: []
                    school: element
                    element: fire
                    tier: 11
                    rarity: common
                    lore: 非法
                    acquisition:
                      weight: 100
                      sources: [study]
                    """
                ),
                encoding="utf-8",
            )
            manifest = write_manifest(tmp, ["spells.yaml"])

            with self.assertRaises(ContentValidationError) as ctx:
                load_content(manifest)

            self.assertIn("tier", str(ctx.exception).lower())


if __name__ == "__main__":
    unittest.main()
