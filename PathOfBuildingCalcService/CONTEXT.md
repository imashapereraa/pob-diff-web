# Domain Context

Use these terms consistently in code, tests, documentation, and agent discussions.

## Core Terms

**Build document**
: Parsed, immutable representation of Path of Building XML. It owns character metadata, items, socket groups, passive allocation, and configuration inputs.

**Game-data catalog**
: Version-aware, immutable view of a packaged JSON artifact. Catalogs are loaded at runtime without reading the upstream checkout.

**Modifier**
: Named value with a PoB modifier type, source, flags, and keyword flags. Modifiers are inputs to formulas, not calculated output fields.

**Modifier database**
: Queryable collection of modifiers. Parent links compose character, passive, item, flask, configuration, and skill contributions without copying them.

**Calculation context**
: Explicit assumptions needed to evaluate a rule, such as conditions, actor stats, game-data version, or incoming hit size.

**Skill definition**
: Packaged static gem data: levels, raw stats, interpolation codes, quality data, and support metadata.

**Active skill**
: A skill definition selected from one enabled socket group together with its build-specific gem level, quality, and supports.

**Skill-stat rule**
: Safe typed transformation from an upstream raw skill stat to a skill property or modifier. Rules may carry supported tags such as `Condition` or `PerStat`.

**Compatibility rule**
: Reviewed rule used to preserve fixture behavior that is not yet generated from the general upstream mapping.

**Packaged artifact**
: Deterministic JSON committed with the service and loaded at runtime. Its source hash records upstream provenance.

**Fixture oracle**
: Literal Lua `output` table from an upstream test build. The table is parsed as data and never executed.

**Parity surface**
: Set of fields the service intentionally exposes and compares against a fixture oracle. It is smaller than the complete oracle output table.

**Partial calculation**
: Valid response whose supported fields are calculated but whose warnings identify mechanics outside the current parity surface.

## Supported-Scope Language

- **Implemented** means exercised by a focused test and, where applicable, fixture parity.
- **Generated** means safely translated into packaged typed data; it does not necessarily mean consumed by every calculation path.
- **Unsupported** means preserved and reported, not ignored or approximated.
- **Parity** means numeric agreement with an authoritative oracle under explicit assumptions.