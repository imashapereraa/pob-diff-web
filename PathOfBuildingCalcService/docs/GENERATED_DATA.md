# Generated Data

Runtime calculation loads JSON from `src/pob_calc_service/data`. The sibling `../PathOfBuilding` checkout is needed only to regenerate artifacts and run oracle-backed tests.

## Artifact Map

| Artifact | Runtime loader | Generator | Upstream source |
| --- | --- | --- | --- |
| `item_bases.json` | `ItemBaseCatalog` | `generate_game_data.py` | versioned `src/Data/Bases` directories |
| `character_data.json` | `CharacterDataCatalog` | `generate_character_data.py` | classes and character data in the upstream tree |
| `passive_tree.json` | `PassiveTreeCatalog` | `generate_passive_data.py` | versioned upstream tree data |
| `cluster_jewels.json` | `ClusterJewelCatalog` | `generate_cluster_jewel_data.py` | `src/Data/ClusterJewels.lua` |
| `skills.json` | `SkillCatalog` | `generate_skill_data.py` | versioned `src/Data/Skills` directories |
| `skill_stat_rules.json` | `SkillStatRuleArtifact` | `generate_skill_stat_rules.py` | `src/Data/SkillStatMap.lua`, `src/Data/Global.lua` |
| `skill_rules.json` | `SkillRuleCatalog` | none yet | reviewed compatibility rules |

`skill_rules.json` is the exception: edit it only when adding a source-backed compatibility rule with focused tests. All other artifacts in the table are generated.

## Regeneration

Run commands from `PathOfBuildingCalcService` with `PYTHONPATH=src`. The complete legacy/live commands for bases, skills, character data, and passive trees are in the root README.

Regenerate the safe SkillStatMap subset with:

```sh
PYTHONPATH=src /usr/local/bin/python3 -m pob_calc_service.generate_skill_stat_rules \
    ../PathOfBuilding/src/Data/SkillStatMap.lua \
    --output src/pob_calc_service/data/skill_stat_rules.json
```

Regenerate cluster-jewel placement and notable ordering with:

```sh
PYTHONPATH=src /usr/local/bin/python3 -m pob_calc_service.generate_cluster_jewel_data \
    --pob-source ../PathOfBuilding
```

Then run:

```sh
PYTHONPATH=src /usr/local/bin/python3 -m pytest -q tests/test_skill_stat_rules.py
PYTHONPATH=src /usr/local/bin/python3 -m pytest -q
```

## Generator Contract

- Generation must be deterministic.
- Source hashes must change when consumed upstream content changes. `skill_stat_rules.json` carries independent hashes for `SkillStatMap.lua` and `Global.lua`, because modifier and keyword masks are resolved at generation time.
- Parsers accept only known-safe syntax; they never execute Lua.
- A `SkillStatMap` entry is generated completely or listed in `unsupportedStats`; partial entry conversion is forbidden. The restricted parser currently converts all 713 complete entries. Its typed forms cover direct calls, transforms, literal arithmetic, map-level `value`/`base` metadata, `Condition`, `ActorCondition`, single- and multi-stat `PerStat` with limits, `PercentStat`, `SkillType`, local `Multiplier`, threshold tags, `GlobalEffect`, `DistanceRamp`, `ModFlagOr`, and active-skill flags. It resolves `ModFlag` and `KeywordFlag` masks plus literal `bit.bor` unions from `Global.lua`. Declarative nested `LIST` modifiers and LIST data records remain typed rather than flattened.
- Runtime evaluation requires explicit context for conditional tags. Missing actor conditions, thresholds, distance, or `ModFlagOr` flags do not silently match. Per-stat and multiplier scaling use upstream floor and cap semantics, distance ramps interpolate linearly, active-skill flags have a dedicated typed output, and global effects remain typed routing metadata on generated modifiers.
- The artifact includes `unsupportedShapes`, a deterministic histogram used to choose the next highest-yield tag family. Treat it as a planning aid, not runtime behavior.
- Artifact freshness tests compare generated typed rules, unsupported entries, and the unsupported-shape histogram against the packaged artifact. New parsing must preserve all previous generated rules and have source-backed tests for newly supported forms.
- SkillStatMap conversion parity asserts the exact 713-entry source inventory and zero unsupported entries. The generated Vortex base Cold damage properties are also checked against the authoritative literal `ColdMinBase` and `ColdMaxBase` values in the `OccVortex` Lua fixture; broader offence outputs are tracked separately from artifact conversion.
- Schema changes require loader tests, regeneration, focused parity tests, and a full test run.
- Cluster-jewel node stats come from exported item text and passive-tree notable rows. The packaged cluster artifact supplies deterministic small/notable/socket placement and notable sorting; runtime never reads or executes upstream Lua.
- Generated coverage and unsupported counts belong in `TODO.md`.