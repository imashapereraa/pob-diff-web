# Agent Guide

This repository is a Python-only, partial Path of Building calculator. Read this file before changing code.

## Start Here

1. Read [CONTEXT.md](CONTEXT.md) for domain vocabulary.
2. Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for ownership and calculation flow.
3. Read [TODO.md](TODO.md) for implemented and unsupported mechanics.
4. For artifact work, read [docs/GENERATED_DATA.md](docs/GENERATED_DATA.md).
5. Use [tests/README.md](tests/README.md) to select the narrowest validation command.

## Non-Negotiable Invariants

- Production calculation is Python-only. Never execute Lua, launch Path of Building, or add a second calculator backend.
- The sibling `../PathOfBuilding` checkout is an upstream source and read-only oracle, not a runtime dependency.
- Packaged JSON is the runtime game-data source. Regenerate artifacts; do not hand-edit generated artifacts.
- `src/pob_calc_service/data/skill_rules.json` is currently a reviewed compatibility artifact, not generated output.
- Lua fixture `output` tables are authoritative parity oracles. Embedded XML `PlayerStat` values may be stale.
- Unsupported mechanics must remain visible through warnings or unsupported lists. Never silently approximate them.
- Armour Physical Damage Reduction requires an explicit incoming hit size.
- Keep `calculationStatus` as `partial` until the declared response surface has broad parity.
- Preserve the modifier parent chain assembled by `build_static_player_modifiers`.

## Task Routing

| Change | Start at | Then inspect |
| --- | --- | --- |
| HTTP contract or errors | `src/pob_calc_service/main.py` | `models.py`, `errors.py`, `test_api.py` |
| Build decoding or XML | `build_code.py`, `build_document.py` | `test_build_code.py`, `test_build_document.py` |
| Item text or local defences | `item_parser.py`, `item_defences.py` | item parser/defence tests |
| Modifier aggregation | `modifiers.py` | `calculation_setup.py`, `test_modifiers.py` |
| Modifier collection | `calculation_setup.py` | character, passive, item, config, and skill modifier modules |
| Player defence/recovery | `defences.py` | focused defence and recovery tests |
| Skill selection/values | `skill_setup.py`, `skill_values.py` | skill setup/value tests |
| SkillStatMap conversion | `skill_stat_rules.py` | `generate_skill_stat_rules.py`, `test_skill_stat_rules.py` |
| Packaged game data | relevant `*_data.py` | matching generator and packaged-data test |
| End-to-end parity | `engine.py` | `test_occ_vortex_parity.py` and fixture output table |

## Working Method

1. Identify one owning module and one focused test.
2. Add the smallest rule or formula that can be checked against upstream source or a fixture oracle.
3. Run the focused test immediately.
4. Regenerate affected artifacts and verify source hashes when data schemas change.
5. Run the complete suite before finishing.
6. Update `TODO.md` when supported or unsupported scope changes.

Use the project interpreter explicitly:

```sh
PYTHONPATH=src /usr/local/bin/python3 -m pytest -q tests/test_relevant_slice.py
PYTHONPATH=src /usr/local/bin/python3 -m pytest -q
```

The service directory is not currently a Git worktree. Do not assume `git diff` is available here.