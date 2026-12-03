# Contributing

## Before You Start

- Read `DEVELOPMENT.md`.
- Read `content/README.md` if your change touches game content.
- Read `memory/design-god-of-magic-simulator.md` for the approved design direction.
- Check `memory/development-roadmap.md` for current priorities.

## Scope

Good first contributions:

- Add or improve spells, monsters, shop items or events.
- Fix text and UI clarity.
- Add tests around engine rules.
- Improve accessibility and responsive layout.
- Extend content validation.

Please avoid large architecture rewrites without an issue or design discussion.

## Content Contributions

Content files must:

- Use globally unique IDs.
- Include a stable `schema_version`.
- Follow the naming conventions in `content/README.md`.
- Pass `uv run gms-validate-content content/`.
- Use original names and lore.
- Avoid copying protected names or settings from existing novels and games.

When adding a new content type, update:

1. Pydantic models.
2. Content loader/indexing.
3. Reference validation.
4. `content/README.md`.
5. Example content.
6. Tests.

## Code Contributions

- Prefer small, focused commits.
- Keep the game engine independent from FastAPI.
- Use deterministic random seeds for tests.
- Add regression tests before or alongside fixes.
- Do not hard-code content inside the engine when it can live in YAML.

## Pull Request Checklist

- [ ] Tests pass.
- [ ] Content validation passes.
- [ ] No generated files or local IDE data included.
- [ ] New content is original.
- [ ] UI changes include a screenshot or short description.
- [ ] Documentation updated when behavior or content format changes.

## Commit Style

Suggested prefixes:

- `feat:` new behavior or content system
- `fix:` bug fix
- `test:` test-only change
- `docs:` documentation
- `refactor:` internal cleanup without behavior change
- `content:` content-only addition or balance change
