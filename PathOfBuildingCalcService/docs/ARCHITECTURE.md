# Architecture

The service is intentionally a single Python process. The source package remains flat while engine conversion is active; ownership groups below are the stable navigation structure. Avoid moving modules merely for taxonomy because that creates import churn without calculation leverage.

## Runtime Flow

```mermaid
flowchart LR
    HTTP[FastAPI request] --> Fetch[Resolve and fetch build]
    Fetch --> Decode[Decode build code]
    Decode --> Document[Build document]
    Document --> Catalogs[Packaged catalogs]
    Document --> Collect[Collect modifiers]
    Catalogs --> Collect
    Collect --> Calculate[Pure calculation functions]
    Catalogs --> Calculate
    Calculate --> Engine[Engine response assembly]
    Engine --> Contract[Pydantic response contract]
```

The concrete path is:

1. `main.py` validates the request, resolves the provider, downloads the build code, and decodes XML.
2. `PythonEngine.calculate` parses a `BuildDocument` and selects the game-data version.
3. `build_static_player_modifiers` assembles one modifier parent chain.
4. Calculation modules query that chain and immutable catalogs.
5. `engine.py` assembles the partial response and warnings.
6. `models.py` validates the external contract.

## Ownership Map

### Transport

Files: `main.py`, `models.py`, `providers.py`, `fetcher.py`, `settings.py`, `errors.py`.

Owns HTTP behavior, provider security, limits, lifecycle, request IDs, and external schemas. It must not own formulas.

### Build Input

Files: `build_code.py`, `build_document.py`, `item_parser.py`, `lua_data.py`.

Owns decoding and safe parsing. `lua_data.py` parses a restricted literal subset; it does not execute Lua.

### Packaged Data

Files: `game_data.py`, `character_data.py`, `passive_data.py`, `skill_data.py`, `skill_rule_engine.py`, `skill_stat_rules.py`, `generate_*.py`, and `data/`.

Owns deterministic conversion from upstream files into immutable runtime catalogs and typed rules. See [GENERATED_DATA.md](GENERATED_DATA.md).

### Modifier Model

Files: `modifiers.py`.

Owns modifier representation, filtering, and aggregation. This is the shared vocabulary between input collection and formulas.

### Modifier Collection

Files: `calculation_setup.py`, `build_modifiers.py`, `character_setup.py`, `passive_modifiers.py`, `configuration_modifiers.py`, `skill_modifiers.py`, `skill_modifier_rules.py`.

Owns translation from build inputs and catalogs into the modifier parent chain. Collection should not calculate final player output fields.

Parent order is:

```text
character -> passives -> items/jewels -> flasks -> configuration -> global skills
```

### Calculation

Files: `defences.py`, `item_defences.py`, `skill_setup.py`, `skill_values.py`.

Owns pure formulas and typed intermediate results. Functions should receive explicit assumptions rather than reading transport state.

### Orchestration

Files: `engine.py`.

Owns calculation order, version selection, response assembly, and partial-support warnings. Formula details belong in calculation modules.

## Dependency Direction

```text
transport -> orchestration -> calculation
                         \-> modifier collection -> modifier model
                         \-> packaged data
build input ----------------^ 
```

Rules:

- Calculation code must not import FastAPI or provider code.
- Runtime code must not import or execute the sibling Path of Building source tree.
- Generators may read the sibling tree, but generated artifacts must be sufficient at runtime.
- Unsupported upstream constructs must survive as metadata or warnings.

## Architectural Decisions

See [adr/0001-python-only-runtime.md](adr/0001-python-only-runtime.md) for the load-bearing runtime decision.