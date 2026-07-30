# Path of Building Calc Service

An internal, single-process Python calculator service for Path of Building. Python owns the API, URL validation, download limits, decompression, build model, modifier engine, and calculation formulas. The service does not run LuaJIT, subprocess workers, or a second backend.

## Repository guide

- [AGENTS.md](AGENTS.md) is the starting point for coding agents and contributors.
- [CONTEXT.md](CONTEXT.md) defines the domain vocabulary used by the service.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) maps runtime flow and module ownership.
- [docs/GENERATED_DATA.md](docs/GENERATED_DATA.md) documents artifact provenance and regeneration.
- [docs/FULL_POB_CONVERSION.md](docs/FULL_POB_CONVERSION.md) tracks the version-bounded work required to calculate any supported build.
- [docs/MODERN_EK_FULL_CONVERSION.md](docs/MODERN_EK_FULL_CONVERSION.md) is the complete conversion checklist for the modern pobb.in Ethereal Knives sample.
- [tests/README.md](tests/README.md) maps changes to focused validation commands.

## Run locally

```sh
python -m pip install -e '.[dev]'
python -m uvicorn pob_calc_service.main:app --reload
```

`GET /healthz` reports process liveness. `GET /readyz` reports whether the Python calculation engine is ready. The generated API contract is available at `http://127.0.0.1:8000/docs`.

## Calculate a build

```sh
curl -X POST http://127.0.0.1:8000/v1/calculations \
	-H 'content-type: application/json' \
	-d '{"buildUrl":"https://pobb.in/example"}'
```

The service accepts only supported public HTTPS build URLs. Provider connections use the operating system trust store with certificate and hostname verification enabled. The service does not log downloaded build codes or XML.

Malformed Path of Building XML is rejected with `invalid_build_document`. Builds that reference unavailable packaged game data are rejected with `calculation_failed`; neither case produces a server error.

To calculate Physical Damage Reduction for a specific incoming physical hit, include
`physicalHitDamage`. Armour mitigation is hit-size dependent, so the service does not
return this value unless the caller makes that assumption explicit.

```json
{
	"buildUrl": "https://pobb.in/example",
	"physicalHitDamage": 1230
}
```

## Current calculation scope

The engine is ready and returns the configured main skill with calculated player Life, Mana, Armour, Evasion, Energy Shield, Ward, elemental/Chaos resistance values, and optionally Physical Damage Reduction for an explicit hit size. Legacy direct skills and modern active nested skill sets are supported. Format-v2 cluster-jewel graphs are rebuilt from socketed jewel data, including nested clusters, and selected mastery effects are applied. Passive overrides such as tattoos remain visible as unsupported warnings. Each response includes `calculationStatus: "partial"` and `gameDataVersion`, identifying the calculation contract and versioned packaged artifacts used. Responses include a `partial_calculation` warning and per-skill `offence_not_calculated` warning while hit damage, damage over time, ailments, enemy debuffs, automatic enemy-profile mitigation, recovery, maximum hit, and effective hit pool remain under development. The service also emits `unsupported_item_modifiers` and `unsupported_passive_modifiers` with counts when static active inputs are preserved but not yet calculated. Callers must treat warning-bearing responses as partial results, not full Path of Building parity.

## Game data

The service ships deterministic JSON artifacts for versioned item bases, skills, character data, and passive trees. Runtime calculation does not read or execute files from the sibling Path of Building checkout.

The `3_13` item-base compatibility snapshot is pinned to upstream commit `9a5a11e5d0fbc22a63c7cab55feebea0d4429af9`, the fixture-regeneration revision immediately before base defence variance was introduced. Regenerate all artifacts after updating upstream data:

```sh
legacy_snapshot="$(mktemp -d)"
git -C ../PathOfBuilding archive 9a5a11e5d0fbc22a63c7cab55feebea0d4429af9 src/Data/Bases src/Data/Skills | tar -x -C "$legacy_snapshot"

PYTHONPATH=src python -m pob_calc_service.generate_game_data \
	--version-source "3_13=$legacy_snapshot/src/Data/Bases" \
	--version-source "3_29=../PathOfBuilding/src/Data/Bases" \
	--live-version 3_29
PYTHONPATH=src python -m pob_calc_service.generate_skill_data \
	--version-source "3_13=$legacy_snapshot/src/Data/Skills" \
	--version-source "3_29=../PathOfBuilding/src/Data/Skills" \
	--live-version 3_29
PYTHONPATH=src python -m pob_calc_service.generate_character_data \
	--pob-source ../PathOfBuilding \
	--tree-version 3_13 \
	--tree-version 3_29
PYTHONPATH=src python -m pob_calc_service.generate_passive_data \
	--pob-source ../PathOfBuilding \
	--tree-version 3_13 \
	--tree-version 3_29
PYTHONPATH=src python -m pob_calc_service.generate_cluster_jewel_data \
	--pob-source ../PathOfBuilding
```

Artifact manifests include source-file SHA-256 hashes. Regeneration must produce a reviewed, deterministic diff.

## Test

```sh
python -m pytest
```
