from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

import yaml
from pydantic import ValidationError

from .models import (
    ContentBundle,
    ContentDocument,
    ContentModel,
    DOCUMENT_MODELS,
    Ending,
    EvilGod,
    Event,
    Manifest,
    Mastery,
    Monster,
    ShopItem,
    Npc,
    Origin,
    Talent,
)


class ContentValidationError(ValueError):
    def __init__(self, errors: Iterable[str]):
        self.errors = list(errors)
        super().__init__("\n".join(self.errors))


def _format_location(path: Path, index: int, document_id: str | None = None) -> str:
    location = f"{path}:{index}"
    if document_id:
        location += f" ({document_id})"
    return location


def _parse_document(raw: Any, path: Path, index: int) -> ContentModel:
    if not isinstance(raw, dict):
        raise ContentValidationError([f"{_format_location(path, index)}: document must be a mapping"])
    kind = raw.get("kind")
    model_cls = DOCUMENT_MODELS.get(kind)
    if model_cls is None:
        raise ContentValidationError(
            [f"{_format_location(path, index, raw.get('id'))}: unknown kind: {kind!r}"]
        )
    try:
        return model_cls.model_validate(raw)
    except ValidationError as exc:
        details = []
        for error in exc.errors():
            loc = ".".join(str(part) for part in error["loc"])
            details.append(f"{loc}: {error['msg']}")
        raise ContentValidationError(
            [f"{_format_location(path, index, raw.get('id'))}: invalid {kind}: " + "; ".join(details)]
        ) from exc


def _load_manifest(manifest_path: Path) -> Manifest:
    if not manifest_path.exists():
        raise ContentValidationError([f"manifest not found: {manifest_path}"])
    if not manifest_path.is_file():
        raise ContentValidationError([f"manifest is not a file: {manifest_path}"])
    try:
        raw = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ContentValidationError([f"{manifest_path}: invalid YAML: {exc}"]) from exc
    try:
        return Manifest.model_validate(raw)
    except ValidationError as exc:
        details = []
        for error in exc.errors():
            loc = ".".join(str(part) for part in error["loc"])
            details.append(f"{loc}: {error['msg']}")
        raise ContentValidationError([f"{manifest_path}: invalid manifest: " + "; ".join(details)]) from exc


def _document_references(doc: ContentModel) -> list[tuple[str, str]]:
    refs: list[tuple[str, str]] = []

    def add(kind: str, value: str | None) -> None:
        if value:
            refs.append((kind, value))

    if isinstance(doc, Origin):
        for spell_id in doc.starting_spells:
            add("spell", spell_id)
    elif isinstance(doc, EvilGod):
        for event_id in doc.references.omen_events:
            add("event", event_id)
        add("event", doc.references.projection_event)
        for event_id in doc.references.resolution_events:
            add("event", event_id)
        add("talent", doc.authority_talent)
        for talent_id in doc.special_talents:
            add("talent", talent_id)
    elif isinstance(doc, Event):
        add("god", doc.god)
    elif isinstance(doc, Npc):
        add("origin", doc.origin)
    elif isinstance(doc, Mastery):
        add("talent", doc.ultimate_talent)
    elif isinstance(doc, Talent):
        add("god", doc.god)
        add("monster", doc.monster)
    elif isinstance(doc, Monster):
        add("talent", doc.reward_talent)
    elif isinstance(doc, ShopItem):
        add("talent", doc.required_talent)

    ref_keys = {
        "spell": "spell",
        "talent": "talent",
        "god": "god",
        "event": "event",
        "npc": "npc",
        "origin": "origin",
        "ultimate_talent": "talent",
        "authority_talent": "talent",
        "reward_talent": "talent",
        "monster": "monster",
        "required_talent": "talent",
    }

    def walk(value: Any, key: str | None = None) -> None:
        if isinstance(value, dict):
            for child_key, child_value in value.items():
                walk(child_value, child_key)
        elif isinstance(value, list):
            for child in value:
                walk(child, key)
        elif isinstance(value, str) and key in ref_keys:
            refs.append((ref_keys[key], value))

    if isinstance(doc, (Event, Ending, Talent, Origin)):
        walk(doc.model_dump(exclude={"kind", "id", "schema_version"}))
    return refs


def _validate_references(documents: dict[str, ContentDocument]) -> list[str]:
    errors: list[str] = []
    kind_lookup: dict[str, set[str]] = {
        "spell": set(),
        "talent": set(),
        "god": set(),
        "event": set(),
        "npc": set(),
        "origin": set(),
    }
    for doc in documents.values():
        if doc.kind == "evil_god":
            kind_lookup["god"].add(doc.id)
        else:
            kind_lookup.setdefault(doc.kind, set()).add(doc.id)

    for doc in documents.values():
        for ref_kind, ref_id in _document_references(doc):
            allowed = kind_lookup.get(ref_kind, set())
            if ref_id not in allowed:
                errors.append(f"{doc.id}: missing reference {ref_kind}={ref_id}")
    return errors


def load_content(path: str | Path) -> ContentBundle:
    source = Path(path)
    manifest_path = source / "manifest.yaml" if source.is_dir() else source
    manifest = _load_manifest(manifest_path)

    documents: dict[str, ContentDocument] = {}
    errors: list[str] = []

    for relative_name in manifest.files:
        content_path = (manifest_path.parent / relative_name).resolve()
        if not content_path.exists():
            errors.append(f"content file not found: {content_path}")
            continue
        try:
            raw_documents = list(yaml.safe_load_all(content_path.read_text(encoding="utf-8")))
        except yaml.YAMLError as exc:
            errors.append(f"{content_path}: invalid YAML: {exc}")
            continue

        for index, raw in enumerate(raw_documents, start=1):
            if raw is None:
                continue
            try:
                doc = _parse_document(raw, content_path, index)
            except ContentValidationError as exc:
                errors.extend(exc.errors)
                continue
            if doc.id in documents:
                errors.append(f"{content_path}:{index} ({doc.id}): duplicate id")
                continue
            documents[doc.id] = doc

    if not errors:
        errors.extend(_validate_references(documents))

    if errors:
        raise ContentValidationError(errors)

    return ContentBundle(
        manifest=manifest,
        manifest_path=str(manifest_path),
        documents=documents,
    )
