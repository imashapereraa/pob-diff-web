# Calculation Roadmap

Status markers: `[x]` complete, `[~]` in progress, `[ ]` pending.

The version-wide path to calculating any supported build is tracked in
`docs/FULL_POB_CONVERSION.md`. The sample-specific path to complete modern
Ethereal Knives parity is tracked in `docs/MODERN_EK_FULL_CONVERSION.md`.

Last audited against `spec/TestBuilds/3.13/OccVortex.lua`: 2026-07-30.

## Validated Progress

- [x] Oracle-driven regression compares every player field currently returned by the service with the literal Lua `output` table without executing Lua.
- [x] Service parity is 30 of 30 exposed player fields for `OccVortex`, including `ManaRegen = 85.7`.
- [x] All exposed fields match within `1e-9`: resources, item defences, Ward, regeneration, block, suppression, resistances, and elemental/Chaos hit multipliers.
- [~] The fixture oracle contains 474 outputs. The remaining 444 are outside the current service response surface; this is a scope count, not a claim that every one requires a separate implementation.
- [x] Internal fixture tests additionally match Strength, Dexterity, Intelligence, explicit-hit Physical Damage Reduction, effective Vortex gem level, and interpolated Vortex base damage.
- [x] Generated SkillStatMap Vortex `ColdMin` and `ColdMax` properties match the fixture's literal `ColdMinBase` and `ColdMaxBase` Lua outputs.

## Current Foundation

- [x] Pure-Python API, safe fetch/decode/validation, packaged versioned data.
- [x] Modern nested skill sets, format-v2 cluster-jewel passive graphs (including nested medium clusters), mastery selections, and visible passive overrides.
- [x] Core resource, item-defence, resistance, attack-block, spell-block, and Mana regeneration outputs for the validated compatibility slice.
- [x] Partial calculation responses, structured warnings, non-finite sanitization, and API coverage.
- [~] `OccVortex` parity: all 30 exposed service fields match; core attributes, explicit-hit Physical Damage Reduction, effective Cold Spell gem levels, and code-3 interpolation also match in focused tests but are not all exposed by the API.

## Immediate Defence Work

- [x] Spell suppression chance, over-cap, and effectiveness.
- [~] Physical Damage Reduction is available through explicit `physicalHitDamage` and matches `41.8525%` for the fixture's `1230` hit; package enemy hit profiles for automatic/default output.
- [~] Baseline elemental and Chaos hit multipliers match `0.2/0.2/0.2/0.256`; conditional damage-taken modifiers remain.
- [ ] Avoidance and dodge-style mechanics.
- [ ] Guard skills and aegis pools.
- [ ] Maximum hit by Physical, Fire, Cold, Lightning, and Chaos.
- [ ] Effective hit pool by damage type.
- [ ] Sustainable and burst defensive summaries.

## Recovery

- [x] Flat and percentage Life regeneration.
- [~] Flat, percentage, and recovery-rate-modified Energy Shield regeneration using the calculated Energy Shield pool; standard recharge and recharge-to-Life routing are implemented, while other conditional recharge mechanics remain.
- [x] Mana regeneration for the validated compatibility slice: base Mana regeneration, Clarity, Arcane Surge, Non-Curse Aura effect, static item/passive rates, and Lua-compatible display precision.
- [~] General Mana reservation, recovery-rate modifiers, conditionals, and other aura/buff effects remain.
- [ ] Life, Mana, and Energy Shield leech, including rates and caps.
- [~] Recovery-rate modifiers for Life, Mana, and Energy Shield regeneration; recoup and recovery on hit/kill/block remain.
- [ ] Flask recovery.

## Vortex Offence

- [x] Convert interpolated Cold DoT per minute to per second.
- [ ] Effective duration, cooldown, and use rate.
- [ ] Player Cold, elemental, area, spell, and DoT modifiers.
- [ ] Vortex support modifiers in the final formula, including Spell Damage to DoT.
- [ ] Generic and Cold DoT multipliers.
- [ ] Enemy Cold resistance, exposure, curses, curse effectiveness, and damage taken.
- [ ] Match `ColdDotEffMult`, `ColdDot`, `TotalDot`, and `TotalDotDPS` fixture outputs.

## Modifier Engine

- [~] Declarative skill-rule engine: typed JSON schemas and strict loaders are implemented; existing Vortex support rules use constant/level-stat/quality sources, and the restricted `SkillStatMap.lua` parser now converts all 713 complete entries. It composes safe conditions, actor conditions, stat and multiplier scaling, skill-type gates, thresholds, distance ramps, modifier-flag OR gates, global-effect routing metadata, active-skill flags, direct calls, literal transforms, and map-level metadata. Symbolic `ModFlag` and `KeywordFlag` values are resolved from `Global.lua`; nested `LIST` modifiers, structured LIST data, and deliberate no-op maps remain typed. Generated direct skill properties drive Vortex base values, while broader engine wiring for every generated modifier remains in progress.
- [ ] Remaining item and passive modifier grammar.
- [ ] General gem-level and socketed-gem modifiers.
- [~] Tagged and conditional applicability: safe `Condition`, `ActorCondition`, single- and multi-stat `PerStat` with both limit modes, `PercentStat`, `SkillType`, local `Multiplier`, thresholds, distance ramps, and `ModFlagOr` are generated and evaluated with explicit typed context. Global effects are preserved as typed modifier routing metadata and active-skill flags have a dedicated evaluator. Dynamic evaluators, slot/weapon/skill restrictions outside this map, and broader calculation-context wiring remain.
- [ ] Conversion, gain-as-extra, override, and minimum/maximum semantics.
- [ ] Replace narrow fixture rules with typed declarative rules where practical.
- [~] Structured unsupported item/jewel and passive-modifier warnings; cluster-jewel structure and generated node stats are calculated, while unsupported stat grammar, tattoos, and other dynamic/conditional modifiers remain visible.

## Skill Engine

- [ ] Interpolation code 2, quality/alternate-quality handling, and support applicability.
- [x] Safe typed `statMap`: all 713 complete `SkillStatMap.lua` entries are generated into the strict artifact with zero unsupported entries. Exact source coverage, every generated tag family, artifact freshness, and literal Lua-output parity for the generated Vortex base-damage properties are tested. Broader skill-engine consumption belongs to the remaining offence and calculation-context work.
- [ ] Costs, reservation, cast/attack/trigger/cooldown rates, hits, crits, and ailments.
- [ ] Generic DoT, conversion, skill parts/stages, trigger chains, minions, mirages/proxies, and Full DPS.

## Parity Corpus

- [~] Complete `OccVortex` outputs using fixture Lua output tables as the oracle; automated service-field coverage is 30 of 30, while offence and advanced defence/recovery remain.
- [ ] Add `Dual Savior`, `Generals Perforate Zerker`, `Dual Wield Cospris CoC`, and `Mirage Archer Toxic Rain`.
- [ ] Add modern, minion, ailment, and trigger fixtures.
- [~] Numeric service-field parity uses explicit `1e-9` relative/absolute tolerances, and all versioned artifact generators have deterministic regression coverage; per-domain tolerances remain.

## Service Hardening

- [ ] Stable typed offence and defence response models.
- [~] Calculation game-data version metadata and static unsupported-modifier count warnings; detailed dynamic/conditional-mechanics warnings remain.
- [x] Explicit partial-versus-complete guarantee through the required `calculationStatus` response field.
- [~] Malformed and unsupported build API tests with structured `422` errors; calculation complexity and runtime safeguards remain.
- [~] Packaged-data validation; container startup remains.
- [x] Provider TLS uses the operating system trust store with certificate and hostname verification enabled.
- [ ] Complete supported-mechanics documentation; remove `partial_calculation` only after declared parity.
