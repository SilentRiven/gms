# Development Guide

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- Git

## Setup

```bash
uv sync --extra dev
```

## Run the Game

```bash
uv run gms-web
```

Open http://127.0.0.1:8000.

## Verify Changes

```bash
uv run --extra dev python -m unittest discover -s tests -v
uv run gms-validate-content content/
uv run python -m compileall -q src tests
```

## Project Layout

```text
content/
  README.md                 Content schema and authoring rules
  manifest.yaml             Content bundle manifest
  examples/                 YAML content examples and current game data

memory/
  design-god-of-magic-simulator.md   Approved game design
  development-roadmap.md             Prioritized development roadmap
  debug-*.md                         Debug reports

src/gms/
  content/                  Pydantic content models, loader and validators
  game/                     Pure Python game engine and state models
  web/                      FastAPI app, Jinja templates and static assets

tests/                      Unit and web integration tests
```

## Architecture

### Content Layer

- YAML files are the source of truth for spells, talents, events, gods, monsters, shop items and endings.
- Every content document has a stable `id` and `schema_version`.
- `gms.content.load_content()` loads and validates the manifest.
- Cross-references are checked before the content bundle is returned.

Schema details: `content/README.md`.

### Game Engine

- `GameEngine` is independent from FastAPI and HTTP.
- A game session is stored in `GameState`.
- Random behavior is derived from the run seed plus elapsed time, making tests reproducible.
- Monthly actions internally simulate multiple days or occurrences:
  - Meditation: 30 days
  - Study: two 15-day settlements
  - Adventure: four adventures
  - Shop: refreshes after each month

### Web Layer

- FastAPI handles routes.
- Jinja2 renders pages.
- Static SVG/CSS assets live under `src/gms/web/static/`.
- State-changing actions use POST + 303 redirect to `/play`.
- The current prototype keeps one in-memory game session; persistence is a planned feature.

## Current Limitations

- Single in-memory game session, not multi-user.
- No database save yet.
- Ten-level talent node selection is not yet implemented.
- Only the first evil god event arc is fully represented.
- Achievement system is deferred.
- Many content types currently have small sample pools.

## Collaboration Workflow

1. Create a focused branch.
2. Keep content and engine changes separated when possible.
3. Add or update tests for behavior changes.
4. Run the full verification commands.
5. If content is added or changed, run `gms-validate-content`.
6. Open a small PR with the motivation, screenshots for UI changes, and test evidence.

## Copyright and Originality

- Do not copy protected spell names, character names, settings, or text from existing works.
- Publicly accessible material may be used for taxonomy and naming-pattern research only.
- All shipped names and lore should be original or sufficiently transformed.
