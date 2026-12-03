from __future__ import annotations

import math
import random
from typing import Any

from gms.content import ContentBundle
from gms.content.monster_generator import MonsterGenerator
from gms.content.models import (
    AttributeStats,
    Ending,
    EndingScope,
    Event,
    EventChoice,
    EventType,
    EvilGod,
    Monster,
    Origin,
    ShopItem,
    Spell,
    Talent,
    WanderStory,
)

from .models import CharacterState, GameState, GameStatus


class GameRuleError(ValueError):
    pass


class GameEngine:
    ACTIONS = {"study", "meditate", "adventure"}

    def __init__(self, bundle: ContentBundle, seed: int = 0):
        self.bundle = bundle
        self.seed = seed
        self.generated_monsters = MonsterGenerator(bundle).generate()
        self._game_count = 0

    def new_game(self, origin_id: str, initial_talent_id: str | None = None) -> GameState:
        origin = self.bundle.require(origin_id)
        if not isinstance(origin, Origin):
            raise GameRuleError(f"not an origin: {origin_id}")
        game_seed = (self.seed + self._game_count * 1_000_003) & ((1 << 63) - 1)
        self._game_count += 1
        rng = random.Random(game_seed)
        attributes = AttributeStats(
            intelligence=rng.randint(origin.attribute_ranges.intelligence.min, origin.attribute_ranges.intelligence.max),
            spirit=rng.randint(origin.attribute_ranges.spirit.min, origin.attribute_ranges.spirit.max),
            strength=rng.randint(origin.attribute_ranges.strength.min, origin.attribute_ranges.strength.max),
            agility=rng.randint(origin.attribute_ranges.agility.min, origin.attribute_ranges.agility.max),
            perception=rng.randint(origin.attribute_ranges.perception.min, origin.attribute_ranges.perception.max),
            luck=rng.randint(origin.attribute_ranges.luck.min, origin.attribute_ranges.luck.max),
        )
        character = CharacterState(
            origin_id=origin.id,
            name="无名法师",
            attributes=attributes,
            known_spells=list(origin.starting_spells),
            resources=dict(origin.starting_resources),
            growth_modifiers=dict(origin.growth_modifiers),
        )
        game = GameState(seed=game_seed, character=character)
        game.log.append(f"你出生在{origin.birthplace}。")

        if initial_talent_id:
            talent = self.bundle.require(initial_talent_id)
            if not isinstance(talent, Talent) or talent.category.value != "initial":
                raise GameRuleError(f"not an initial talent: {initial_talent_id}")
            if talent.pool and talent.pool != origin.initial_talent_pool:
                raise GameRuleError("initial talent does not belong to this origin pool")
            character.talents.append(talent.id)
            self._apply_effects(game, talent.effects)
        return game

    @staticmethod
    def year(game: GameState) -> int:
        return 1 + game.days_elapsed // 360

    @staticmethod
    def month(game: GameState) -> int:
        return 1 + (game.days_elapsed % 360) // 30

    @staticmethod
    def day(game: GameState) -> int:
        return 1 + game.days_elapsed % 30

    def act(self, game: GameState, action: str, months: int = 1) -> GameState:
        if game.status is not GameStatus.PLAYING:
            raise GameRuleError("cannot act unless the game is playing")
        if action not in self.ACTIONS:
            raise GameRuleError(f"unknown action: {action}")
        if months < 1:
            raise GameRuleError("months must be positive")

        state = game.model_copy(deep=True)
        for _ in range(months):
            self._apply_action_month(state, action)
            state.days_elapsed += 30
            state.months_elapsed += 1
            self._refresh_shop_inplace(state)
            self._after_month(state)
            if state.status is not GameStatus.PLAYING:
                break
        return state

    def draw_initial_talents(self, origin_id: str, count: int = 5, seed: int | None = None) -> list[Talent]:
        origin = self.bundle.require(origin_id)
        if not isinstance(origin, Origin):
            raise GameRuleError(f"not an origin: {origin_id}")
        candidates = sorted(
            [
                doc
                for doc in self.bundle.by_kind("talent")
                if isinstance(doc, Talent)
                and doc.category.value == "initial"
                and doc.pool == origin.initial_talent_pool
            ],
            key=lambda talent: talent.id,
        )
        if len(candidates) < count:
            raise GameRuleError("not enough initial talents in pool")
        rng = random.Random(seed) if seed is not None else random.SystemRandom()
        return rng.sample(candidates, count)

    def _apply_action_month(self, state: GameState, action: str) -> None:
        attrs = state.character.attributes
        if action == "meditate":
            state.action_counts["meditate_days"] = state.action_counts.get("meditate_days", 0) + 30
            gain = self.meditation_gain(state.character.mage_level) * 30
            attrs.spirit += gain
            attrs.intelligence += gain
            state.log.append(f"本月冥想 30 天。精神 +{gain}，智力 +{gain}。")
        elif action == "study":
            state.action_counts["study_days"] = state.action_counts.get("study_days", 0) + 30
            state.flags["studied_magic"] = True
            self._add_life_tag(state, "research")
            int_gain = 0.3 * 30 * (1 + state.character.growth_modifiers.get("research", 0))
            attrs.intelligence += int_gain
            learned = []
            for _ in range(2):
                spell = self._learn_random_spell(state)
                if spell and spell.name not in learned:
                    learned.append(spell.name)
            state.log.append(f"本月研习 30 天，结算 2 次。智力 +{int_gain:.1f}。")
            if learned:
                state.log.append(f"本月新学会：{'、'.join(learned)}。")
        elif action == "adventure":
            state.action_counts["adventures"] = state.action_counts.get("adventures", 0) + 4
            state.flags["adventured"] = True
            self._add_life_tag(state, "adventure")
            state.log.append("本月冒险 4 次。")
            for _ in range(4):
                attrs.strength += 0.1
                attrs.agility += 0.1
                self._resolve_adventure(state)

    def _resolve_adventure(self, state: GameState) -> None:
        monsters = self.monster_pool(state)
        if not monsters:
            state.log.append("你没有找到合适的冒险目标。")
            return
        rng = self._rng(state, salt=5)
        total_weight = sum(monster.encounter_weight for monster in monsters)
        roll = rng.random() * total_weight
        monster = monsters[-1]
        cursor = 0.0
        for candidate in monsters:
            cursor += candidate.encounter_weight
            if roll <= cursor:
                monster = candidate
                break
        habitat = self._rng(state, salt=13).choice(monster.habitats or ["附近荒野"])
        encounter = self._rng(state, salt=17).choice(
            monster.encounter_texts or [monster.description]
        )
        state.log.append(f"冒险委托：你接下了前往{habitat}的委托。")
        state.log.append(f"遭遇：{encounter}")

        adventure_power = self.final_magic_power(state) + 0.25 * self.survival_power(state)
        win_chance = 0.5 + 0.4 * (adventure_power - monster.threat) / max(adventure_power, monster.threat)
        win_chance += 0.02 * (math.sqrt(1 + state.character.attributes.luck / 50) - 1)
        win_chance = max(0.05, min(0.95, win_chance))
        won = self._rng(state, salt=7).random() < win_chance
        if won:
            self._gain_xp(
                state,
                multiplier=0.1 * (1 + state.character.growth_modifiers.get("adventure", 0)),
            )
            victory = self._rng(state, salt=19).choice(
                monster.victory_texts or [f"你击败了{monster.name}。"]
            )
            loot = self._rng(state, salt=23).choice(
                monster.loot_texts or ["你没有找到值得带走的东西。"]
            )
            state.log.append(f"战斗：{victory}")
            state.log.append(f"收获：{loot}")
            self._apply_monster_victory_rewards_inplace(state, monster)
            self._record_plunder(state)
        else:
            self._gain_xp(state, multiplier=0.03)
            defeat = self._rng(state, salt=29).choice(
                monster.defeat_texts or [f"你不敌{monster.display_name}，只能撤退。"]
            )
            state.log.append(f"战斗：{defeat}")
            state.log.append("结果：你被迫撤退，冒险失败。")

    def monster_pool(self, state: GameState) -> list[Monster]:
        monsters = [
            *[doc for doc in self.bundle.by_kind("monster") if isinstance(doc, Monster)],
            *self.generated_monsters,
        ]
        max_tier = min(9, 1 + state.character.level // 10)
        min_tier = max(1, max_tier - 1)
        return [
            monster
            for monster in monsters
            if not (monster.unique and state.flags.get(f"unique_defeated.{monster.id}"))
            and (monster.unique or min_tier <= monster.tier <= max_tier)
        ]

    def apply_monster_victory_rewards(self, game: GameState, monster_id: str) -> GameState:
        state = game.model_copy(deep=True)
        monster = next(
            (
                candidate
                for candidate in [
                    *[doc for doc in self.bundle.by_kind("monster") if isinstance(doc, Monster)],
                    *self.generated_monsters,
                ]
                if candidate.id == monster_id
            ),
            None,
        )
        if monster is None:
            raise GameRuleError(f"not a monster: {monster_id}")
        self._apply_monster_victory_rewards_inplace(state, monster)
        return state

    def _apply_monster_victory_rewards_inplace(self, state: GameState, monster: Monster) -> None:
        state.flags["last_monster_elements"] = [element.value for element in monster.elements]
        labels = {
            "fire": "火焰", "ice": "冰霜", "thunder": "雷霆", "wind": "疾风",
        }
        if monster.mastery_drop:
            for index in range(monster.mastery_drop):
                element = monster.elements[index % len(monster.elements)]
                state.mastery_points[element.value] = (
                    state.mastery_points.get(element.value, 0) + 1
                )
                state.log.append(f"元素专精：{labels[element.value]}专精 +1。")

        if monster.reward_talent and monster.reward_talent not in state.character.talents:
            talent = self.bundle.require(monster.reward_talent)
            if isinstance(talent, Talent):
                state.character.talents.append(talent.id)
                self._apply_effects(state, talent.effects)
                state.log.append(f"独特天赋：你获得了【{talent.name}】。")

        if monster.unique:
            state.flags[f"unique_defeated.{monster.id}"] = True
            state.log.append(f"世界独特怪物「{monster.display_name}」已从这个世界消失。")

    def _record_plunder(self, state: GameState) -> None:
        if "talent.level.20.baoquan_juequ" not in state.character.talents:
            return
        progress = int(state.flags.get("plunder_progress", 0)) + 1
        if progress >= 3:
            state.flags["plunder_ready"] = True
            state.flags["plunder_progress"] = 0
            state.log.append("暴权印记已满。你可以攫取一次属性或专精奖励。")
        else:
            state.flags["plunder_progress"] = progress
            state.log.append(f"暴权印记 +1（{progress}/3）。")

    def claim_plunder(self, game: GameState, choice: str) -> GameState:
        if not game.flags.get("plunder_ready"):
            raise GameRuleError("no plunder reward is ready")
        if "talent.level.20.baoquan_juequ" not in game.character.talents:
            raise GameRuleError("character does not have plunder talent")
        state = game.model_copy(deep=True)
        if choice == "attribute":
            names = ["intelligence", "spirit", "strength", "agility", "perception", "luck"]
            attribute = self._rng(state, salt=29).choice(names)
            self._set_attribute(state, attribute, self._attribute(state, attribute) + 1)
            labels = {
                "intelligence": "智力", "spirit": "精神", "strength": "力量",
                "agility": "敏捷", "perception": "感知", "luck": "幸运",
            }
            state.log.append(f"暴权攫取：{labels[attribute]} +1。")
        elif choice in {"element_mastery", "arcane_mastery"}:
            if choice == "element_mastery":
                elements = state.flags.get("last_monster_elements") or [
                    "fire", "ice", "thunder", "wind"
                ]
                element = self._rng(state, salt=31).choice(elements)
                state.mastery_points[element] = state.mastery_points.get(element, 0) + 1
                labels = {
                    "fire": "火焰", "ice": "冰霜", "thunder": "雷霆", "wind": "疾风",
                }
                state.log.append(f"暴权攫取：{labels.get(element, element)}专精 +1。")
            else:
                state.mastery_points[choice] = state.mastery_points.get(choice, 0) + 1
                state.log.append("暴权攫取：奥术专精 +1。")
        else:
            raise GameRuleError(f"unknown plunder choice: {choice}")
        state.flags["plunder_ready"] = False
        state.flags["plunder_progress"] = 0
        return state

    def _gain_xp(self, state: GameState, multiplier: float = 0.1) -> None:
        requires = self.xp_next(state.character.level)
        state.character.xp += requires * multiplier
        while state.character.xp >= requires and state.character.level < 100:
            state.character.xp -= requires
            state.character.level += 1
            state.log.append(f"你升到了 {state.character.level} 级。")
            requires = self.xp_next(state.character.level)

    @staticmethod
    def xp_next(level: int) -> float:
        return 80 + 20 * level + 2 * level * level

    @staticmethod
    def meditation_gain(mage_level: int) -> int:
        if mage_level <= 30:
            return 1
        if mage_level <= 50:
            return 2
        if mage_level <= 60:
            return 5
        if mage_level <= 70:
            return 7
        if mage_level <= 80:
            return 10
        return 30

    @staticmethod
    def mage_stage(mage_level: int) -> str:
        if mage_level <= 30:
            return "初级法师"
        if mage_level <= 50:
            return "中级法师"
        if mage_level <= 60:
            return "领域·启迪"
        if mage_level <= 70:
            return "领域·升华"
        if mage_level <= 80:
            return "领域·圆融"
        return "高级法师"

    def certification_cap(self, game: GameState) -> int:
        total = game.character.attributes.intelligence + game.character.attributes.spirit
        return max(1, min(100, int((total - 15) / 2.5)))

    def certification_gate_error(self, game: GameState) -> str | None:
        if game.character.mage_level > 30:
            return None
        intelligence = game.character.attributes.intelligence
        spirit = game.character.attributes.spirit
        total = intelligence + spirit
        if total <= 100:
            return f"初级法师认证要求智力 + 精神严格大于 100（当前 {total:.1f}）"
        larger = max(intelligence, spirit)
        imbalance = abs(intelligence - spirit) / larger if larger else 1
        if imbalance > 0.25:
            return f"智力与精神的差值不能超过较大值的 25%（当前 {imbalance:.0%}）"
        return None

    def can_certify(self, game: GameState) -> bool:
        if game.flags.get("last_certification_year") == self.year(game):
            return False
        if self.certification_gate_error(game):
            return False
        return self.certification_cap(game) > game.character.mage_level

    def certify_mage(self, game: GameState) -> GameState:
        if game.status is not GameStatus.PLAYING:
            raise GameRuleError("cannot certify unless the game is playing")
        if game.flags.get("last_certification_year") == self.year(game):
            raise GameRuleError("本年度的职业认证已经完成")
        gate_error = self.certification_gate_error(game)
        if gate_error:
            raise GameRuleError(gate_error)
        target = self.certification_cap(game)
        if target <= game.character.mage_level:
            raise GameRuleError("当前属性不足以提升法师等级")
        state = game.model_copy(deep=True)
        old_level = state.character.mage_level
        state.character.mage_level = target
        state.flags["last_certification_year"] = self.year(state)
        state.log.append(
            f"职业认证成功：法师等级 {old_level} → {target}，进入{self.mage_stage(target)}。"
        )
        return state

    def _learn_random_spell(self, state: GameState) -> Spell | None:
        known = set(state.character.known_spells)
        candidates = [
            doc for doc in self.bundle.by_kind("spell") if isinstance(doc, Spell) and doc.id not in known
        ]
        if not candidates:
            return None
        rng = self._rng(state, salt=3)
        spell = rng.choice(candidates)
        state.character.known_spells.append(spell.id)
        state.log.append(f"你学会了 {spell.name}。")
        return spell

    def _after_month(self, state: GameState) -> None:
        if state.status is not GameStatus.PLAYING:
            return
        if self._try_trigger_special_opportunity(state):
            return
        if self._try_trigger_omen(state):
            return
        if self._try_trigger_projection(state):
            return
        god = self._primary_god()
        if god and not self._god_resolved(state, god) and self.year(state) >= god.timeline.deadline_year:
            self._resolve_calamity(state, god)

    def _try_trigger_special_opportunity(self, state: GameState) -> bool:
        for event in self.bundle.by_kind("event"):
            if not isinstance(event, Event) or "special_opportunity" not in event.tags:
                continue
            if state.flags.get(f"event_seen.{event.id}"):
                continue
            if self._event_triggered(state, event):
                self._open_event(state, event, "系统捕捉到一次特殊机遇。")
                return True
        return False

    def _try_trigger_omen(self, state: GameState) -> bool:
        god = self._primary_god()
        if god is None:
            return False
        if state.flags.get("nessera_starless_night"):
            return False
        for event_id in god.references.omen_events:
            event = self.bundle.require(event_id)
            if isinstance(event, Event) and self._event_triggered(state, event):
                self._open_event(state, event, "你察觉到了某种异常。")
                return True
        return False

    def _try_trigger_projection(self, state: GameState) -> bool:
        god = self._primary_god()
        if god is None or not god.references.projection_event:
            return False
        if state.flags.get("nessera_projection_seen"):
            return False
        if not state.flags.get("nessera_starless_night"):
            return False
        event = self.bundle.require(god.references.projection_event)
        if isinstance(event, Event) and self._event_triggered(state, event):
            self._open_event(state, event, "一段被抹去的历史在你面前展开。")
            return True
        return False

    def _open_event(self, state: GameState, event: Event, message: str) -> None:
        state.pending_event_id = event.id
        state.status = GameStatus.AWAITING_CHOICE
        state.flags["waived_name_notice"] = True
        state.log.append(message)

    def _event_triggered(self, state: GameState, event: Event) -> bool:
        return self._conditions_pass(state, event.trigger)

    def _conditions_pass(self, state: GameState, conditions: dict[str, Any] | None) -> bool:
        if not conditions:
            return True
        if "all" in conditions:
            if not all(self._conditions_pass(state, cond) for cond in conditions["all"]):
                return False
        if "any" in conditions:
            if not any(self._conditions_pass(state, cond) for cond in conditions["any"]):
                return False
        if "not" in conditions:
            if self._conditions_pass(state, conditions["not"]):
                return False
        if "chance" in conditions:
            chance = float(conditions["chance"])
            if self._rng(state, salt=11).random() >= chance:
                return False

        condition_type = conditions.get("type")
        if condition_type is None:
            return True
        if condition_type in {"flag", "has_flag"}:
            return bool(state.flags.get(conditions["key"])) == bool(conditions.get("value", True))
        if condition_type == "year_between":
            return int(conditions["min"]) <= self.year(state) <= int(conditions["max"])
        if condition_type == "year_at_least":
            return self.year(state) >= int(conditions["value"])
        if condition_type == "level_at_least":
            return state.character.level >= int(conditions["value"])
        if condition_type == "attribute_at_least":
            return self._attribute(state, conditions["attribute"]) >= float(conditions["value"])
        if condition_type == "great_creation_at_least":
            return state.great_creation >= float(conditions["value"])
        if condition_type == "relationship_at_least":
            return int(state.flags.get(f"relationship.{conditions['npc']}", 0)) >= int(conditions["value"])
        if condition_type == "has_talent":
            return conditions["talent"] in state.character.talents
        return False

    def choose(self, game: GameState, choice_id: str) -> GameState:
        if game.status is not GameStatus.AWAITING_CHOICE or not game.pending_event_id:
            raise GameRuleError("no pending event choice")
        event = self.bundle.require(game.pending_event_id)
        if not isinstance(event, Event):
            raise GameRuleError("pending document is not an event")
        choice = next((item for item in event.choices if item.id == choice_id), None)
        if choice is None:
            raise GameRuleError(f"unknown choice: {choice_id}")
        if not self.choice_available(game, choice):
            requirements = self.requirements_text(choice.requirements)
            raise GameRuleError(f"当前条件不足：{requirements}")

        state = game.model_copy(deep=True)
        self._apply_effects(state, choice.effects)
        state.log.append(choice.result_text)
        state.pending_event_id = None
        state.status = GameStatus.PLAYING
        state.flags[f"event_seen.{event.id}"] = True

        if state.flags.get("nessera_resolved"):
            self._finish_first_god(state, event)
        return state

    def begin_resolution(self, game: GameState, event_id: str) -> GameState:
        if game.status is not GameStatus.PLAYING:
            raise GameRuleError("cannot begin resolution now")
        if not game.flags.get("nessera_projection_seen"):
            raise GameRuleError("god has not been revealed")
        event = self.bundle.require(event_id)
        if not isinstance(event, Event) or event.event_type is not EventType.RESOLUTION:
            raise GameRuleError(f"not a resolution event: {event_id}")
        if not any(self.choice_available(game, choice) for choice in event.choices):
            requirements = "；".join(
                self.requirements_text(choice.requirements) for choice in event.choices
            )
            raise GameRuleError(f"当前条件不足：{requirements}")
        state = game.model_copy(deep=True)
        self._open_event(state, event, "你决定正面处理无星之喉。")
        return state

    def choice_available(self, game: GameState, choice: EventChoice) -> bool:
        return self._conditions_pass(game, choice.requirements)

    def requirements_text(self, conditions: dict[str, Any] | None) -> str:
        if not conditions:
            return "无"
        if "all" in conditions:
            parts = [self.requirements_text(cond) for cond in conditions["all"]]
            return " 且 ".join(part for part in parts if part != "无") or "无"
        if "any" in conditions:
            parts = [self.requirements_text(cond) for cond in conditions["any"]]
            return " 或 ".join(part for part in parts if part != "无") or "无"
        if "not" in conditions:
            return f"不满足：{self.requirements_text(conditions['not'])}"

        condition_type = conditions.get("type")
        attribute_names = {
            "intelligence": "智力",
            "spirit": "精神",
            "strength": "力量",
            "agility": "敏捷",
            "perception": "感知",
            "luck": "幸运",
        }
        if condition_type == "attribute_at_least":
            return f"{attribute_names.get(conditions['attribute'], conditions['attribute'])} ≥ {conditions['value']}"
        if condition_type == "great_creation_at_least":
            return f"大创造术 ≥ {conditions['value']}%"
        if condition_type == "level_at_least":
            return f"等级 ≥ {conditions['value']}"
        if condition_type == "year_at_least":
            return f"年份 ≥ {conditions['value']}"
        if condition_type == "year_between":
            return f"年份在 {conditions['min']}～{conditions['max']} 之间"
        if condition_type in {"flag", "has_flag"}:
            return "需要前置剧情"
        if condition_type == "relationship_at_least":
            return f"关系值 ≥ {conditions['value']}"
        return "需要特殊条件"

    def available_resolutions(self, game: GameState) -> list[Event]:
        if not game.flags.get("nessera_projection_seen"):
            return []
        god = self._primary_god()
        if god is None:
            return []
        events: list[Event] = []
        for event_id in god.references.resolution_events:
            event = self.bundle.require(event_id)
            if isinstance(event, Event):
                events.append(event)
        return events

    def current_event(self, game: GameState) -> Event | None:
        if not game.pending_event_id:
            return None
        event = self.bundle.require(game.pending_event_id)
        return event if isinstance(event, Event) else None

    def _apply_effects(self, state: GameState, effects: list[dict[str, Any]]) -> None:
        for effect in effects:
            effect_type = effect.get("type")
            if effect_type == "set_flag":
                state.flags[effect["key"]] = effect.get("value", True)
            elif effect_type == "add_flag_value":
                key = effect["key"]
                state.flags[key] = state.flags.get(key, 0) + effect.get("value", 0)
            elif effect_type == "add_attribute":
                self._set_attribute(
                    state,
                    effect["attribute"],
                    self._attribute(state, effect["attribute"]) + float(effect["value"]),
                )
            elif effect_type == "add_path_marks":
                path = effect["path"]
                state.path_marks[path] = state.path_marks.get(path, 0) + int(effect.get("value", 0))
            elif effect_type == "add_great_creation":
                state.great_creation = min(100, state.great_creation + float(effect.get("value", 0)))
            elif effect_type == "reveal_god":
                god_id = effect["god"]
                state.flags[f"revealed.{god_id}"] = True
                state.flags["truth_revealed"] = True
                state.flags["nessera_projection_seen"] = True
            elif effect_type == "grant_authority":
                god_id = effect["god"]
                if god_id not in state.authorities:
                    state.authorities.append(god_id)
            elif effect_type == "learn_random_spell":
                self._learn_random_spell(state)
            elif effect_type == "add_relationship":
                key = f"relationship.{effect['npc']}"
                state.flags[key] = state.flags.get(key, 0) + int(effect.get("value", 0))
            elif effect_type == "add_life_tag":
                self._add_life_tag(state, effect["tag"])
            elif effect_type == "add_combat_power":
                state.character.combat_power_bonus += float(effect.get("value", 0))
            elif effect_type == "grant_talent":
                talent_id = effect["talent"]
                if talent_id not in state.character.talents:
                    talent = self.bundle.require(talent_id)
                    if isinstance(talent, Talent):
                        state.character.talents.append(talent.id)
                        self._apply_effects(state, talent.effects)
                        state.log.append(f"你获得了天赋【{talent.name}】。")
            elif effect_type == "grant_spell":
                spell_id = effect["spell"]
                if spell_id not in state.character.known_spells:
                    spell = self.bundle.require(spell_id)
                    if isinstance(spell, Spell):
                        state.character.known_spells.append(spell.id)
                        state.log.append(f"你获得了初始法术：{spell.name}。")

    def _finish_first_god(self, state: GameState, event: Event) -> None:
        god = self._primary_god()
        if god and god.id not in state.resolved_gods:
            state.resolved_gods.append(god.id)
        state.world_ending_id = "ending.normal.first_god_contained"
        self._finish_life(state)
        state.status = GameStatus.ENDED
        state.log.append(f"你解决了 {event.name}。")

    def _resolve_calamity(self, state: GameState, god: EvilGod) -> None:
        survival = self.survival_power(state)
        calamity = god.deadline_check.calamity_power * 1.15
        revealed = bool(state.flags.get("nessera_projection_seen") or state.flags.get("truth_revealed"))
        if revealed:
            state.flags["world_ending_known_god"] = True
            state.world_ending_id = "ending.failure.known_arrival"
        else:
            state.flags["world_ending_unknown_god"] = True
            state.world_ending_id = "ending.failure.unknown_arrival"

        if survival < calamity:
            state.log.append(f"邪神降临。生存判定失败（{survival:.0f} < {calamity:.0f}）。")
        else:
            state.flags["calamity_survived"] = True
            state.log.append(f"邪神降临。你活了下来（{survival:.0f} ≥ {calamity:.0f}），但世界已无法恢复。")
        self._finish_life(state)
        state.status = GameStatus.ENDED

    def _finish_life(self, state: GameState) -> None:
        candidates: list[Ending] = []
        for doc in self.bundle.by_kind("ending"):
            if isinstance(doc, Ending) and doc.ending_scope is EndingScope.LIFE:
                if self._conditions_pass(state, doc.requirements):
                    candidates.append(doc)
        candidates.sort(key=lambda ending: ending.priority, reverse=True)
        if not candidates:
            raise GameRuleError("no life ending matched")
        state.life_ending_id = candidates[0].id
        if "life_tags" not in state.flags:
            state.flags["life_ending_tags"] = candidates[0].life_tags

    def survival_power(self, state: GameState) -> float:
        attrs = state.character.attributes
        spells = [
            doc
            for spell_id in state.character.known_spells
            if isinstance((doc := self.bundle.require(spell_id)), Spell)
        ]
        spell_count = len(spells)
        tier_total = sum(spell.tier for spell in spells)
        hp = 80 + 12 * state.character.level + 8 * attrs.strength + 2 * attrs.spirit
        return hp + 4 * attrs.spirit + 2 * attrs.perception + 3 * attrs.agility + 6 * spell_count + 4 * tier_total

    def final_magic_power(self, state: GameState) -> float:
        attrs = state.character.attributes
        spells = [
            doc
            for spell_id in state.character.known_spells
            if isinstance((doc := self.bundle.require(spell_id)), Spell)
        ]
        rarity = {"common": 1.0, "rare": 1.2, "epic": 1.5, "forbidden": 1.8}
        element_score = sum(
            spell.tier * rarity[spell.rarity.value] for spell in spells if spell.school.value == "element"
        )
        arcane_score = sum(
            spell.tier * rarity[spell.rarity.value] for spell in spells if spell.school.value == "arcane"
        )
        enchant_score = sum(
            spell.tier * rarity[spell.rarity.value] for spell in spells if spell.school.value == "enchantment"
        )
        f_int = math.sqrt(1 + attrs.intelligence / 50)
        f_spi = math.sqrt(1 + attrs.spirit / 50)
        f_per = math.sqrt(1 + attrs.perception / 50)
        element_power = element_score * (0.75 + 0.5 * f_int)
        arcane_power = arcane_score * (0.70 + 0.35 * f_int + 0.35 * f_per)
        enchant_multiplier = 1 + 0.25 * f_spi + enchant_score / 200
        return (element_power + arcane_power) * enchant_multiplier + state.character.combat_power_bonus

    @staticmethod
    def artifact_grade_weights(mage_level: int) -> dict[str, float]:
        if mage_level <= 20:
            return {"IRON": 70.0, "MITHRIL": 24.0, "ASTRAL": 5.5, "DRAGON": 0.5, "DEMIGOD": 0.0, "GOD": 0.0}
        if mage_level <= 40:
            return {"IRON": 45.0, "MITHRIL": 35.0, "ASTRAL": 16.0, "DRAGON": 4.0, "DEMIGOD": 0.0, "GOD": 0.0}
        if mage_level < 60:
            return {"IRON": 25.0, "MITHRIL": 35.0, "ASTRAL": 28.0, "DRAGON": 12.0, "DEMIGOD": 0.0, "GOD": 0.0}
        if mage_level <= 79:
            return {"IRON": 10.0, "MITHRIL": 25.0, "ASTRAL": 35.0, "DRAGON": 28.0, "DEMIGOD": 1.7, "GOD": 0.3}
        return {"IRON": 5.0, "MITHRIL": 15.0, "ASTRAL": 32.0, "DRAGON": 39.0, "DEMIGOD": 8.0, "GOD": 1.0}

    def refresh_shop(self, game: GameState) -> GameState:
        state = game.model_copy(deep=True)
        self._refresh_shop_inplace(state)
        return state

    def _refresh_shop_inplace(self, state: GameState) -> None:
        artifacts = [
            item
            for item in self.bundle.by_kind("shop_item")
            if isinstance(item, ShopItem) and item.item_type == "artifact" and item.item_grade is not None
        ]
        weights = dict(self.artifact_grade_weights(state.character.mage_level))
        rng = self._rng(state, salt=47)
        offers: list[str] = []
        while len(offers) < min(5, len(artifacts)):
            available_grades = {
                grade: weight for grade, weight in weights.items()
                if any(item.item_grade.value == grade and item.id not in offers for item in artifacts)
            }
            if not available_grades:
                break
            grade = rng.choices(
                list(available_grades.keys()),
                weights=list(available_grades.values()),
                k=1,
            )[0]
            candidates = [
                item.id for item in artifacts
                if item.item_grade.value == grade and item.id not in offers
            ]
            offers.append(rng.choice(candidates))
        state.shop_artifact_offers = offers

    def buy_item(self, game: GameState, item_id: str) -> GameState:
        if game.status is not GameStatus.PLAYING:
            raise GameRuleError("cannot shop unless the game is playing")
        item = self.bundle.require(item_id)
        if not isinstance(item, ShopItem):
            raise GameRuleError(f"not a shop item: {item_id}")
        if item.item_type == "artifact" and item_id not in game.shop_artifact_offers:
            raise GameRuleError("该道具本月未刷新")
        if item.required_talent and item.required_talent not in game.character.talents:
            raise GameRuleError("缺少购买该神级物品所需的前置天赋")
        gold = game.character.resources.get("gold", 0)
        if gold < item.price:
            raise GameRuleError(f"金币不足：需要 {item.price}，当前 {gold}")
        state = game.model_copy(deep=True)
        state.character.resources["gold"] = gold - item.price
        if item.item_type == "artifact" and item_id in state.shop_artifact_offers:
            state.shop_artifact_offers.remove(item_id)
        self._apply_effects(state, item.effects)
        state.log.append(f"你购买了【{item.name}】，花费 {item.price} 金币。")
        return state

    def _primary_god(self) -> EvilGod | None:
        gods = self.bundle.by_kind("evil_god")
        return gods[0] if gods and isinstance(gods[0], EvilGod) else None

    def _god_resolved(self, state: GameState, god: EvilGod) -> bool:
        return god.id in state.resolved_gods

    @staticmethod
    def _rng(state: GameState, salt: int = 0) -> random.Random:
        return random.Random(state.seed * 1_000_003 + state.days_elapsed * 97 + salt)

    @staticmethod
    def _add_life_tag(state: GameState, tag: str) -> None:
        if tag not in state.life_tags:
            state.life_tags.append(tag)

    @staticmethod
    def _attribute(state: GameState, name: str) -> float:
        attrs = state.character.attributes
        if not hasattr(attrs, name):
            raise GameRuleError(f"unknown attribute: {name}")
        return float(getattr(attrs, name))

    @staticmethod
    def _set_attribute(state: GameState, name: str, value: float) -> None:
        attrs = state.character.attributes
        if not hasattr(attrs, name):
            raise GameRuleError(f"unknown attribute: {name}")
        setattr(attrs, name, value)
