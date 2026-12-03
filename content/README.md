# 法神模拟器内容数据模型 v1

本目录保存游戏内容与内容格式定义。首版采用 YAML，游戏引擎通过 ID 引用内容，不把规则写死在页面或剧情文本里。

## 目录规划

```text
content/
  README.md
  manifest.yaml
  examples/
    sample-content.yaml
  origins/
  spells/
    elements/
    arcane/
    enchantment/
  talents/
    level_nodes/
    great_creation/
    evil_gods/
  evil_gods/
  events/
  endings/
  masteries/
```

正式内容按类型拆分文件；样例统一放在 `examples/`。

## 公共信封

所有内容文档都包含：

```yaml
schema_version: 1
kind: spell
id: spell.element.fire.fireball
name: 火球术
description: 简短说明
tags: []
```

字段定义：

| 字段 | 必填 | 说明 |
|---|---|---|
| `schema_version` | 是 | 当前为 `1` |
| `kind` | 是 | `origin` / `spell` / `talent` / `evil_god` / `event` / `npc` / `ending` / `mastery` / `monster` / `monster_archetype` / `wander_story` / `shop_item` |
| `id` | 是 | 全局唯一、稳定、不可复用的英文标识 |
| `name` | 是 | 玩家可见名称 |
| `description` | 是 | 玩家可见说明 |
| `tags` | 否 | 用于筛选、UI 分类和条件判断 |

## ID 约定

```text
origin.<slug>
npc.<slug>
spell.<school>.<element_or_none>.<slug>
talent.level.<level>.<slug>
talent.great_creation.<progress>.<slug>
talent.god.<god_slug>.<slug>
god.<slug>
event.<god_slug_or_general>.<event_type>.<slug>
ending.<ending_class>.<slug>
mastery.<school>.<element_or_none>
```

ID 发布后不修改；重命名使用 `aliases` 字段兼容旧存档。

## 条件 DSL

条件使用可组合的 `all` / `any` / `not` 结构：

```yaml
requirements:
  all:
    - type: year_between
      min: 3
      max: 9
    - type: attribute_at_least
      attribute: perception
      value: 20
  any:
    - type: flag
      key: clue_starless_night
      value: true
```

首批条件类型：

| type | 字段 |
|---|---|
| `year_between` | `min`, `max` |
| `year_at_least` | `value` |
| `level_at_least` | `value` |
| `attribute_at_least` | `attribute`, `value` |
| `stat_at_least` | `stat`, `value` |
| `flag` | `key`, `value` |
| `has_flag` | `key`, `value` |
| `has_spell` | `spell` |
| `has_talent` | `talent` |
| `has_authority` | `god` |
| `relationship_at_least` | `npc`, `value` |
| `life_tag` | `tag` |
| `great_creation_at_least` | `value` |
| `mage_level_at_least` | `value` |
| `path_marks_at_least` | `path`, `value` |
| `chance` | `value` |
| `not` | `condition` |

## 效果 DSL

事件、天赋和结局统一使用效果列表：

```yaml
effects:
  - type: set_flag
    key: met_nessera
    value: true
  - type: add_path_marks
    path: guardian
    value: 2
  - type: add_great_creation
    value: 5
```

首批效果类型：

| type | 字段 |
|---|---|
| `set_flag` | `key`, `value` |
| `add_flag_value` | `key`, `value` |
| `add_attribute` | `attribute`, `value` |
| `level_up_attribute_points` | `value`, `retroactive` |
| `add_stat` | `stat`, `value` |
| `multiply_stat` | `stat`, `value` |
| `attribute_from_attributes` | `target`, `sources`, `ratio` |
| `add_path_marks` | `path`, `value` |
| `add_great_creation` | `value` |
| `add_world_integrity` | `value` |
| `kill_player` | `reason` |
| `lock_world_ending` | `ending` |
| `grant_spell` | `spell` |
| `learn_random_spell` | `school`, `element`, `count`, `tier_max` |
| `grant_talent` | `talent` |
| `grant_authority` | `god` |
| `add_relationship` | `npc`, `value` |
| `add_life_tag` | `tag` |
| `reveal_god` | `god` |
| `advance_god_clock` | `god`, `months` |
| `delay_god_clock` | `god`, `months` |
| `unlock_event` | `event` |
| `add_rule` | `key`, `value` |
| `immunity_once` | `key`, `value` |
| `reroll_last_failure` | 无 |
| `delay_fatal_result` | `months` |

## 内容类型

### origin

出生地/出身。

```yaml
kind: origin
birthplace: 王都
attribute_ranges:
  intelligence: {min: 12, max: 16}
  spirit: {min: 10, max: 14}
  strength: {min: 7, max: 10}
  agility: {min: 8, max: 11}
  perception: {min: 10, max: 13}
  luck: {min: 8, max: 12}
starting_resources:
  gold: 50
  reputation: 8
  knowledge: 20
growth_modifiers:
  research: 0.20
  adventure: -0.05
initial_talent_choices: 1
initial_talent_pool: initial
starting_spells: []
event_pool_tags: []
effects: []
```

### spell

法术只记录图鉴与数值来源，不记录释放动画或战斗特效。

```yaml
kind: spell
school: element
element: fire
tier: 1
rarity: common
lore: 图鉴文本
acquisition:
  weight: 100
  sources: [study, adventure, event]
```

- `school`: `element` / `arcane` / `enchantment`
- `tier`: 1～10
- `rarity`: `common` / `rare` / `epic` / `forbidden`
- 法术分值由引擎计算：`tier × rarity_multiplier`
- 本局学会的全部法术自动参与结算，不设法术位。

### talent

所有天赋统一为 `talent`，用 `category` 区分来源。

```yaml
kind: talent
grade: C
category: level_node
node_level: 10
attributes:
  affinity: [intelligence, spirit]
  affects: [strength, agility, hp]
settlement:
  layer: scaling
  description: 将智力和精神的一部分转化为身体属性
effects: []
```

- `grade`: `F` / `E` / `D` / `C` / `B` / `A` / `S` / `SS` / `SSS`
- `category`: `initial` / `level_node` / `great_creation` / `evil_god_authority` / `evil_god_special` / `mastery_ultimate` / `unique_monster` / `special`
- `initial` 天赋需要 `pool` 字段与出生地的 `initial_talent_pool` 匹配
- `level_node` 需要 `node_level`
- `great_creation` 需要 `progress_threshold`
- `evil_god_*` 需要 `god`
- `mastery_ultimate` 需要 `school` 和 `element`

### evil_god

```yaml
kind: evil_god
true_name: 涅瑟拉
epithet: 无星之喉
domains: [星海, 失名, 记忆, 寂静]
timeline:
  omen_from_year: 3
  projection_from_year: 6
  deadline_year: 10
references:
  omen_events: []
  projection_event: event.god.nessera.projection.history
  resolution_events: []
authority_talent: talent.god.nessera.authority.nameless_throat
special_talents:
  - talent.god.nessera.special.name_lost
  - talent.god.nessera.special.star_devouring_echo
death_text:
  unknown_name: ？？？？？降临，你没能守护这个世界。
  known_name: 无星之喉·涅瑟拉吞下了王都之名，你没能守护这个世界。
deadline_check:
  calamity_power: 350
  survival_stat: survival_power
  failure_effect: kill_player
  success_effect: lock_world_ending
```

`survival_power` 由生命、精神、感知、敏捷、已掌握法术数量和已掌握法术总阶位共同计算。

### event

```yaml
kind: event
event_type: omen
god: god.nessera
once: true
weight: 1
cooldown_months: 0
trigger:
  all: []
choices:
  - id: investigate
    text: 记下那片空白
    requirements: {}
    effects: []
    result_text: 你把缺失的星位记录在纸上。
```

- `event_type`: `omen` / `projection` / `encounter` / `resolution` / `life` / `ending`
- `trigger` 使用条件 DSL。
- 每个选择必须有稳定的 `id`，用于存档和遥测。

### monster

冒险中会实际遭遇的怪物。当前只参与自动结算与日志，不提供战斗操作。

```yaml
kind: monster
species: 史莱姆
variant: 灰烬
epithet: null
tier: 1
elements: [fire]
threat: 50
mastery_drop: 0
unique: false
reward_talent: null
encounter_weight: 1.0
lore: 荒野中常见的低级魔物
habitats: [废弃矿坑, 雾浸林地]
encounter_texts: []
victory_texts: []
defeat_texts: []
loot_texts: []
```

### monster_archetype

用于组合生成怪物变体。每种原型 × 9 阶 × 多个变体 × 多个元素组合，可扩展出上千种怪物。

```yaml
kind: monster_archetype
species: 史莱姆
element_sets:
  - [fire]
  - [ice]
  - [fire, wind]
variant_names: [灰烬, 霜蚀, 雷鸣, 狂风]
title_pool: [焚世黏形体, 霜墓吞噬者, 雷鸣腐潮]
base_threat: 40
```

7 阶及以上怪物必须有 `epithet`。独特怪物必须设置 `unique: true` 与 `reward_talent`。

天赋评级中 `SSS` 只允许用于唯一的大创造术天赋。

### wander_story

预留的外出剧情内容，当前版本暂未启用为月度行动。

```yaml
kind: wander_story
perception_gain: 0.2
luck_gain: 0.1
```

### shop_item

月度结算后商店出售的永久道具或永久属性魔药。

```yaml
kind: shop_item
item_type: potion
item_grade: null
price: 30
effects:
  - type: add_attribute
    attribute: intelligence
    value: 1
```

装备道具使用六个品级：`IRON`（铁铸）/ `MITHRIL`（秘银）/ `ASTRAL`（星辉）/ `DRAGON`（龙曜）/ `DEMIGOD`（半神）/ `GOD`（神级）。半神与神级在法师等级 60 前不会刷新；神级物品还需要 `required_talent` 指定的前置天赋才能购买；永久属性魔药固定出售。

### npc

用于轻量关系系统。NPC 不承载复杂对话树，只记录关系值和关键羁绊标记。

```yaml
kind: npc
role: 镇长女儿
origin: origin.starting_town
relationship:
  initial: 0
  stages:
    - key: acquaintance
      min: 10
    - key: friend
      min: 25
    - key: romance
      min: 50
    - key: marriage
      min: 70
```

### ending

结局分为世界结局和人生结局，最终组合展示。

```yaml
kind: ending
ending_scope: world
ending_class: he
path: guardian
priority: 100
requirements:
  checks:
    talent: true
    power: true
    evil_gods: true
  resolved_gods: 9
  world_integrity_min: 60
text: 结局正文
```

人生结局示例：

```yaml
kind: ending
ending_scope: life
ending_class: life
life_tags: [romance, family]
priority: 50
requirements:
  all:
    - type: flag
      key: married_mayor_daughter
      value: true
    - type: relationship_at_least
      npc: npc.starting_town.mayor_daughter
      value: 70
text: 你与镇长的女儿成婚，度过了平静的二十年。
```

- `ending_scope`: `world` / `life`
- 世界结局 `ending_class`: `he` / `dark_he` / `normal` / `failure`
- 人生结局 `ending_class`: `life`
- `path`: `guardian` / `creation` / `domination` / `any`
- 多个同类结局可同时满足时使用 `priority` 决胜。
- 最终界面分别结算一个世界结局和一个人生结局；特殊组合文本后续再增加。

### mastery

```yaml
kind: mastery
school: element
element: fire
tracks:
  - key: range
    name: 范围
    max_level: 3
  - key: efficiency
    name: 效率
    max_level: 3
  - key: damage
    name: 伤害
    max_level: 3
ultimate_talent: talent.god.element.fire.ultimate.aflame_world
```

## 后续扩展：成就系统

当前不实现成就数据。独特怪物击败状态会保留为 `unique_defeated.<monster_id>`，未来成就系统可以监听该状态生成对应成就。

## 校验规则

- 所有 `id` 全局唯一。
- 所有引用必须存在于同一内容版本中。
- `spell.tier` 必须在 1～10。
- `level_node.node_level` 必须为 10 的倍数。
- `great_creation.progress_threshold` 必须为 5 的倍数。
- 邪神必须包含真名、称号、领域、截止年份、权柄和至少一个特殊天赋。
- 结局必须引用有效判定条件。
- 同一邪神的权柄与特殊天赋不得进入普通死亡继承池。
- 同一局不会重复学习同一法术；该规则由引擎保证，不由内容文件重复声明。

## 内容原则

- 优先原创名称，不直接复制现有作品专名。
- 法术可以只有数值和图鉴文本；特殊效果必须明确标记结算层。
- 剧情文本与数值效果分离，便于社区翻译、改写和平衡。
- 新增内容先进入样例或草稿目录，通过校验后再进入正式目录。
