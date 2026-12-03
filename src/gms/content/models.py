from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any, Literal, TypeAlias, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ContentModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    kind: str
    id: str
    name: str
    description: str
    tags: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)


class AttributeName(StrEnum):
    INTELLIGENCE = "intelligence"
    SPIRIT = "spirit"
    STRENGTH = "strength"
    AGILITY = "agility"
    PERCEPTION = "perception"
    LUCK = "luck"


class SpellSchool(StrEnum):
    ELEMENT = "element"
    ARCANE = "arcane"
    ENCHANTMENT = "enchantment"


class SpellElement(StrEnum):
    FIRE = "fire"
    ICE = "ice"
    THUNDER = "thunder"
    WIND = "wind"


class SpellRarity(StrEnum):
    COMMON = "common"
    RARE = "rare"
    EPIC = "epic"
    FORBIDDEN = "forbidden"


class TalentGrade(StrEnum):
    F = "F"
    E = "E"
    D = "D"
    C = "C"
    B = "B"
    A = "A"
    S = "S"
    SS = "SS"
    SSS = "SSS"


class TalentCategory(StrEnum):
    INITIAL = "initial"
    LEVEL_NODE = "level_node"
    GREAT_CREATION = "great_creation"
    EVIL_GOD_AUTHORITY = "evil_god_authority"
    EVIL_GOD_SPECIAL = "evil_god_special"
    MASTERY_ULTIMATE = "mastery_ultimate"
    UNIQUE_MONSTER = "unique_monster"
    SPECIAL = "special"


class EventType(StrEnum):
    OMEN = "omen"
    PROJECTION = "projection"
    ENCOUNTER = "encounter"
    RESOLUTION = "resolution"
    LIFE = "life"
    ENDING = "ending"


class DeathPath(StrEnum):
    GUARDIAN = "guardian"
    CREATION = "creation"
    DOMINATION = "domination"
    ANY = "any"


class EndingScope(StrEnum):
    WORLD = "world"
    LIFE = "life"


class EndingClass(StrEnum):
    HE = "he"
    DARK_HE = "dark_he"
    NORMAL = "normal"
    FAILURE = "failure"
    LIFE = "life"


class AttributeStats(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intelligence: float = 0
    spirit: float = 0
    strength: float = 0
    agility: float = 0
    perception: float = 0
    luck: float = 0


class AttributeRange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    min: int = Field(ge=0)
    max: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_range(self) -> "AttributeRange":
        if self.min > self.max:
            raise ValueError("attribute range min must not exceed max")
        return self


class AttributeRanges(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intelligence: AttributeRange
    spirit: AttributeRange
    strength: AttributeRange
    agility: AttributeRange
    perception: AttributeRange
    luck: AttributeRange


class SpellAcquisition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weight: float = 1.0
    sources: list[str] = Field(default_factory=list)


class TalentAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    affinity: list[str] = Field(default_factory=list)
    affects: list[str] = Field(default_factory=list)


class TalentSettlement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    layer: str
    description: str


class EvilGodTimeline(BaseModel):
    model_config = ConfigDict(extra="forbid")

    omen_from_year: int = Field(ge=1)
    projection_from_year: int = Field(ge=1)
    deadline_year: int = Field(ge=1)

    @model_validator(mode="after")
    def validate_order(self) -> "EvilGodTimeline":
        if not self.omen_from_year <= self.projection_from_year <= self.deadline_year:
            raise ValueError("timeline must satisfy omen <= projection <= deadline")
        return self


class EvilGodReferences(BaseModel):
    model_config = ConfigDict(extra="forbid")

    omen_events: list[str] = Field(default_factory=list)
    projection_event: str | None = None
    resolution_events: list[str] = Field(default_factory=list)


class EvilGodDeathText(BaseModel):
    model_config = ConfigDict(extra="forbid")

    unknown_name: str
    known_name: str


class EvilGodDeadlineCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    calamity_power: float = Field(gt=0)
    survival_stat: str = "survival_power"
    failure_effect: str = "kill_player"
    success_effect: str = "lock_world_ending"


class EventChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    text: str
    requirements: dict[str, Any] = Field(default_factory=dict)
    effects: list[dict[str, Any]] = Field(default_factory=list)
    result_text: str


class RelationshipStage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    min: int = Field(ge=0)


class RelationshipRules(BaseModel):
    model_config = ConfigDict(extra="forbid")

    initial: int = 0
    stages: list[RelationshipStage] = Field(default_factory=list)


class MasteryTrack(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    name: str
    max_level: int = Field(ge=1)


class MonsterElement(StrEnum):
    FIRE = "fire"
    ICE = "ice"
    THUNDER = "thunder"
    WIND = "wind"


class Monster(ContentModel):
    kind: Literal["monster"]
    species: str
    variant: str
    epithet: str | None = None
    tier: int = Field(ge=1, le=9)
    elements: list[MonsterElement] = Field(min_length=1, max_length=3)
    threat: float = Field(gt=0)
    mastery_drop: int = Field(default=0, ge=0, le=3)
    unique: bool = False
    reward_talent: str | None = None
    encounter_weight: float = Field(default=1.0, gt=0)
    lore: str = ""
    habitats: list[str] = Field(default_factory=list)
    encounter_texts: list[str] = Field(default_factory=list)
    victory_texts: list[str] = Field(default_factory=list)
    defeat_texts: list[str] = Field(default_factory=list)
    loot_texts: list[str] = Field(default_factory=list)

    @property
    def display_name(self) -> str:
        return f"「{self.epithet}」{self.name}" if self.epithet else self.name

    @model_validator(mode="after")
    def validate_tier_rules(self) -> "Monster":
        if self.tier >= 4 and self.mastery_drop < 1:
            raise ValueError("tier 4+ monsters must drop elemental mastery")
        if self.tier < 4 and self.mastery_drop != 0:
            raise ValueError("tier 1-3 monsters must not drop elemental mastery")
        if self.tier >= 7 and not self.epithet:
            raise ValueError("tier 7+ monsters require an epithet")
        if self.unique and not self.reward_talent:
            raise ValueError("unique monsters require reward_talent")
        return self


class ItemGrade(StrEnum):
    IRON = "IRON"
    MITHRIL = "MITHRIL"
    ASTRAL = "ASTRAL"
    DRAGON = "DRAGON"
    DEMIGOD = "DEMIGOD"
    GOD = "GOD"


class ShopItem(ContentModel):
    kind: Literal["shop_item"]
    item_type: Literal["artifact", "potion"]
    item_grade: ItemGrade | None = None
    required_talent: str | None = None
    price: int = Field(gt=0)
    effects: list[dict[str, Any]] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_item_grade(self) -> "ShopItem":
        if self.item_type == "artifact" and self.item_grade is None:
            raise ValueError("artifacts require item_grade")
        if self.item_type == "potion" and self.item_grade is not None:
            raise ValueError("potions are fixed and do not use item_grade")
        if self.item_grade is ItemGrade.GOD and not self.required_talent:
            raise ValueError("god items require a prerequisite talent")
        return self


class WanderStory(ContentModel):
    kind: Literal["wander_story"]
    perception_gain: float = 0.2
    luck_gain: float = 0.1


class MonsterArchetype(ContentModel):
    kind: Literal["monster_archetype"]
    species: str
    element_sets: list[list[MonsterElement]] = Field(min_length=1)
    variant_names: list[str] = Field(min_length=1)
    title_pool: list[str] = Field(min_length=1)
    base_threat: float = Field(gt=0)
    habitats: list[str] = Field(default_factory=list)
    encounter_texts: list[str] = Field(default_factory=list)
    victory_texts: list[str] = Field(default_factory=list)
    defeat_texts: list[str] = Field(default_factory=list)
    loot_texts: list[str] = Field(default_factory=list)


class Origin(ContentModel):
    kind: Literal["origin"]
    birthplace: str
    attribute_ranges: AttributeRanges
    starting_resources: dict[str, int] = Field(default_factory=dict)
    growth_modifiers: dict[str, float] = Field(default_factory=dict)
    initial_talent_choices: int = Field(default=1, ge=0)
    initial_talent_pool: str = "initial"
    starting_spells: list[str] = Field(default_factory=list)
    event_pool_tags: list[str] = Field(default_factory=list)
    effects: list[dict[str, Any]] = Field(default_factory=list)


class Spell(ContentModel):
    kind: Literal["spell"]
    school: SpellSchool
    element: SpellElement | None = None
    tier: int = Field(ge=1, le=10)
    rarity: SpellRarity
    lore: str
    acquisition: SpellAcquisition

    @model_validator(mode="after")
    def validate_element(self) -> "Spell":
        if self.school is SpellSchool.ELEMENT and self.element is None:
            raise ValueError("element school requires an element")
        if self.school is not SpellSchool.ELEMENT and self.element is not None:
            raise ValueError("only element spells may declare an element")
        return self


class Talent(ContentModel):
    kind: Literal["talent"]
    grade: TalentGrade
    category: TalentCategory
    pool: str | None = None
    node_level: int | None = Field(default=None, ge=1)
    progress_threshold: int | None = Field(default=None, ge=0, le=100)
    god: str | None = None
    monster: str | None = None
    school: str | None = None
    element: str | None = None
    unique_per_run: bool = False
    attributes: TalentAttributes = Field(default_factory=TalentAttributes)
    settlement: TalentSettlement
    effects: list[dict[str, Any]] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_category_fields(self) -> "Talent":
        if self.category is TalentCategory.LEVEL_NODE:
            if self.node_level is None or self.node_level % 10 != 0:
                raise ValueError("level_node talent requires a node_level divisible by 10")
        if self.category is TalentCategory.GREAT_CREATION:
            if self.progress_threshold is None or self.progress_threshold % 5 != 0:
                raise ValueError("great_creation talent requires progress_threshold divisible by 5")
        if self.category in {TalentCategory.EVIL_GOD_AUTHORITY, TalentCategory.EVIL_GOD_SPECIAL}:
            if not self.god:
                raise ValueError("evil god talent requires god")
        if self.category is TalentCategory.MASTERY_ULTIMATE:
            if not self.school:
                raise ValueError("mastery_ultimate talent requires school")
        if self.category is TalentCategory.UNIQUE_MONSTER and not self.monster:
            raise ValueError("unique_monster talent requires monster")
        if self.grade is TalentGrade.SSS and self.category is not TalentCategory.SPECIAL:
            raise ValueError("only the special Great Creation talent may use SSS grade")
        if self.category is TalentCategory.SPECIAL and self.grade is not TalentGrade.SSS:
            raise ValueError("special talents must use SSS grade")
        return self


class EvilGod(ContentModel):
    kind: Literal["evil_god"]
    true_name: str
    epithet: str
    domains: list[str] = Field(min_length=1)
    timeline: EvilGodTimeline
    references: EvilGodReferences = Field(default_factory=EvilGodReferences)
    authority_talent: str
    special_talents: list[str] = Field(min_length=1)
    death_text: EvilGodDeathText
    deadline_check: EvilGodDeadlineCheck


class Event(ContentModel):
    kind: Literal["event"]
    event_type: EventType
    god: str | None = None
    once: bool = True
    weight: float = Field(default=1.0, ge=0)
    cooldown_months: int = Field(default=0, ge=0)
    trigger: dict[str, Any] = Field(default_factory=dict)
    choices: list[EventChoice] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_choices(self) -> "Event":
        choice_ids = [choice.id for choice in self.choices]
        if len(choice_ids) != len(set(choice_ids)):
            raise ValueError("event choice ids must be unique")
        return self


class Npc(ContentModel):
    kind: Literal["npc"]
    role: str
    origin: str | None = None
    relationship: RelationshipRules = Field(default_factory=RelationshipRules)


class Ending(ContentModel):
    kind: Literal["ending"]
    ending_scope: EndingScope
    ending_class: EndingClass
    path: DeathPath | None = None
    priority: int = 0
    life_tags: list[str] = Field(default_factory=list)
    requirements: dict[str, Any] = Field(default_factory=dict)
    text: str

    @model_validator(mode="after")
    def validate_scope_class(self) -> "Ending":
        if self.ending_scope is EndingScope.LIFE and self.ending_class is not EndingClass.LIFE:
            raise ValueError("life endings require ending_class=life")
        if self.ending_scope is EndingScope.WORLD and self.ending_class is EndingClass.LIFE:
            raise ValueError("world endings cannot use ending_class=life")
        return self


class Mastery(ContentModel):
    kind: Literal["mastery"]
    school: SpellSchool
    element: SpellElement | None = None
    tracks: list[MasteryTrack] = Field(min_length=1)
    ultimate_talent: str


ContentDocument: TypeAlias = Annotated[
    Union[Origin, Spell, Talent, EvilGod, Event, Npc, Ending, Mastery, Monster, MonsterArchetype, WanderStory, ShopItem],
    Field(discriminator="kind"),
]


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    content_version: str
    status: str
    files: list[str] = Field(min_length=1)


DOCUMENT_MODELS: dict[str, type[ContentModel]] = {
    "origin": Origin,
    "spell": Spell,
    "talent": Talent,
    "evil_god": EvilGod,
    "event": Event,
    "npc": Npc,
    "ending": Ending,
    "mastery": Mastery,
    "monster": Monster,
    "monster_archetype": MonsterArchetype,
    "wander_story": WanderStory,
    "shop_item": ShopItem,
}


class ContentBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manifest: Manifest
    manifest_path: str
    documents: dict[str, ContentDocument]

    def require(self, document_id: str) -> ContentDocument:
        try:
            return self.documents[document_id]
        except KeyError as exc:
            raise KeyError(f"content document not found: {document_id}") from exc

    def by_kind(self, kind: str) -> list[ContentDocument]:
        return [doc for doc in self.documents.values() if doc.kind == kind]
