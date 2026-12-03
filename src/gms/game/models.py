from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from gms.content.models import AttributeStats


class GameStatus(StrEnum):
    PLAYING = "playing"
    AWAITING_CHOICE = "awaiting_choice"
    ENDED = "ended"


class CharacterState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    origin_id: str
    name: str
    attributes: AttributeStats
    known_spells: list[str] = Field(default_factory=list)
    talents: list[str] = Field(default_factory=list)
    level: int = 1
    xp: float = 0
    mage_level: int = 1
    lifespan_years: int = 80
    resources: dict[str, int] = Field(default_factory=dict)
    growth_modifiers: dict[str, float] = Field(default_factory=dict)
    combat_power_bonus: float = 0


class GameState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed: int
    character: CharacterState
    months_elapsed: int = 0
    days_elapsed: int = 0
    status: GameStatus = GameStatus.PLAYING
    pending_event_id: str | None = None
    world_ending_id: str | None = None
    life_ending_id: str | None = None
    flags: dict[str, Any] = Field(default_factory=dict)
    path_marks: dict[str, int] = Field(default_factory=dict)
    great_creation: float = 0
    authorities: list[str] = Field(default_factory=list)
    mastery_points: dict[str, int] = Field(default_factory=dict)
    resolved_gods: list[str] = Field(default_factory=list)
    action_counts: dict[str, int] = Field(default_factory=dict)
    life_tags: list[str] = Field(default_factory=list)
    shop_artifact_offers: list[str] = Field(default_factory=list)
    log: list[str] = Field(default_factory=list)
