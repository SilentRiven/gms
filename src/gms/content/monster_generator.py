from __future__ import annotations

from gms.content.models import Monster, MonsterArchetype, MonsterElement

ELEMENT_LABELS = {
    MonsterElement.FIRE: "火焰",
    MonsterElement.ICE: "冰霜",
    MonsterElement.THUNDER: "雷霆",
    MonsterElement.WIND: "疾风",
}


class MonsterGenerator:
    def __init__(self, bundle):
        self.bundle = bundle

    def generate(self) -> list[Monster]:
        generated: list[Monster] = []
        for archetype in self.bundle.by_kind("monster_archetype"):
            if not isinstance(archetype, MonsterArchetype):
                continue
            slug = archetype.id.rsplit(".", 1)[-1]
            for tier in range(1, 10):
                for variant_index, variant in enumerate(archetype.variant_names):
                    for element_index, elements in enumerate(archetype.element_sets):
                        epithet = (
                            archetype.title_pool[(tier + variant_index + element_index) % len(archetype.title_pool)]
                            if tier >= 7
                            else None
                        )
                        habitat = archetype.habitats[(tier + variant_index + element_index) % len(archetype.habitats)] if archetype.habitats else "未知荒野"
                        element_text = "与".join(ELEMENT_LABELS[element] for element in elements)
                        mastery_drop = 0 if tier < 4 else 1 if tier <= 6 else 2 if tier <= 8 else 3
                        generated.append(
                            Monster(
                                schema_version=1,
                                kind="monster",
                                id=f"monster.generated.{slug}.t{tier}.v{variant_index}.e{element_index}",
                                name=f"{variant}{archetype.species}",
                                description=f"{tier} 阶{variant}{archetype.species}，拥有{element_text}属性。",
                                tags=["monster", "generated", slug, f"tier-{tier}"],
                                species=archetype.species,
                                variant=variant,
                                epithet=epithet,
                                tier=tier,
                                elements=list(elements),
                                threat=round(archetype.base_threat * (1.55 ** (tier - 1)), 1),
                                mastery_drop=mastery_drop,
                                lore=archetype.description,
                                habitats=[habitat],
                                encounter_texts=[
                                    self._format(text, variant, archetype.species, habitat, element_text)
                                    for text in archetype.encounter_texts
                                ],
                                victory_texts=[
                                    self._format(text, variant, archetype.species, habitat, element_text)
                                    for text in archetype.victory_texts
                                ],
                                defeat_texts=[
                                    self._format(text, variant, archetype.species, habitat, element_text)
                                    for text in archetype.defeat_texts
                                ],
                                loot_texts=[
                                    self._format(text, variant, archetype.species, habitat, element_text)
                                    for text in archetype.loot_texts
                                ],
                            )
                        )
        return generated

    @staticmethod
    def _format(template: str, variant: str, species: str, habitat: str, elements: str) -> str:
        return template.format(
            variant=variant,
            species=species,
            habitat=habitat,
            elements=elements,
        )
