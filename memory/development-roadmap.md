# God of Magic Simulator Development Roadmap

Updated: 2026-12-03

## Current State

Already implemented:

- Content schema, loader, reference validator and CLI
- YAML sample content and separate unique-monster content file
- Character creation with origin selection
- Random draw of 5 initial talents from a 26-talent pool
- Talent grades F through SSS, with Great Creation as the only SSS
- Monthly actions: meditation, study, adventure, wander
- Mage stages and annual certification
- Spell learning, spell codex contribution, and automatic magic power calculation
- Adventure narrative with monster encounters, victory/defeat and loot
- 9 monster tiers with elemental/mastery drops
- 1,080 generated regular monsters
- 33 one-per-world unique monsters with unique talents
- 暴权攫取 reward flow
- First evil god: Nessera
- Defeat/catastrophe survival check
- Life ending + world ending presentation
- 41 automated tests passing
- 143 validated content documents

## Priority Order

### P0: Ten-Level Talent Nodes

Goal: make every 10 levels a meaningful build decision.

Scope:

- Level 10/20/30/40/50/60/70/80/90/100 nodes
- 3 fixed choices per node
- Pause time advancement when a node is reached
- Talent selection UI
- Apply talent effects immediately
- Persist chosen talents in game state
- Add all 30 level talents to content

Dependency:

- Content model already supports `level_node`
- Engine already tracks level and XP
- `暴权攫取` already implemented as a level-20 effect

Acceptance:

- Reaching level 10 pauses the game
- Player selects one of three level-10 talents
- Reaching level 20 allows choosing 暴权攫取
- All 10 nodes can be resolved in a single long-lived run

### P0: Mastery and Ultimate Talents

Goal: complete the element/arcane/enchantment mastery progression.

Scope:

- Range / efficiency / damage mastery tracks
- Mastery points from adventures, talents and events
- Element-specific ultimate talents
- Arcane ultimate: 奥术统御
- Enchantment ultimate: 赋能主宰
- Mastery display in character panel

Dependency:

- Element mastery point drops already exist
- Talent category `mastery_ultimate` already exists

Acceptance:

- Four elemental mastery tracks progress independently
- Completing all three tracks unlocks the matching ultimate
- Ultimate talents affect automatic resolution

### P1: Relationship and Life Simulation

Goal: make normal life endings emerge naturally from play.

Scope:

- NPC relationship values and stages
- Romance, marriage, family and loss flags
- Town festivals and social events
- Small-town reputation
- Life-ending selection based on relationships, career, wealth, exploration and death cause

Dependency:

- `npc` content kind already exists
- Double ending structure already exists

Acceptance:

- Player can meet the mayor's daughter, build a relationship and marry
- Happy family life can combine with world failure or world-saving endings
- Life ending changes based on actual relationship and career choices

### P1: Remaining Evil Gods and Timeline

Goal: connect all nine evil gods into one long life.

Scope:

- One-page implementations for gods 2 through 9
- Omen, projection, contact and resolution events
- Fixed deadlines and acceleration of later awakenings
- Multiple active countdowns
- Evil god talent acquisition
- World-ending and survival checks for each god

Dependency:

- Roster and first evil god already designed
- Event DSL and survival checks already exist

Acceptance:

- A long-lived run can progress through all nine gods
- Missing a deadline locks the matching world ending
- Resolving a god advances Great Creation progress

### P1: Great Creation Progression

Goal: make each 5% milestone a unique and visible power spike.

Scope:

- 20 Great Creation nodes
- Automatic milestone grants
- Great Creation progress from evil god resolution
- Attribute, rule, authority-slot and ending effects
- Milestone display in UI and log

Dependency:

- `great_creation` talent category exists
- Progress field exists on game state

Acceptance:

- Solving a god grants progress
- Every 5% triggers the correct reward
- 95%+ enables the new-god ending path

### P2: Meta Progression and Saves

Goal: make death meaningful across generations.

Scope:

- Persistent save database
- Permanent spell codex
- Permanent special-talent discovery
- Normal-talent inheritance candidates after death
- Player selects inheritance from random candidates
- Cross-run history and ending archive

Dependency:

- Sqlite planned in Architecture B
- `unique_defeated` and codex states already exist in-session

Acceptance:

- A new session restores codex and inheritance
- Death offers selectable inheritance
- Unique monster and evil god discoveries persist

### P2: Achievements

Status: deferred by design.

Foundation already present:

- Unique monster defeat state: `unique_defeated.<monster_id>`

Future scope:

- Achievement definitions and IDs
- Cross-run persistence
- Achievement rewards
- UI panel

### P3: Content Scale

Goal: reach the long-term content targets.

Scope:

- 1,000+ spells generated and reviewed
- 100+ normal talents
- 20 Great Creation milestones
- 9 evil gods with full event arcs
- 33 unique monsters with achievements and lore
- Additional regions, NPCs and life events

## Next Playable Milestone

> **Milestone 2: Level 20 Build Choice**

A player can:

1. Start a new life
2. Choose an initial talent
3. Reach level 10 and choose one of three level talents
4. Reach level 20 and choose 暴权攫取 or another node talent
5. See the chosen talent affect later adventures
