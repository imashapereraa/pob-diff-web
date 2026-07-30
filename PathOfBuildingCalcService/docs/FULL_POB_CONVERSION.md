# Full Path of Building Conversion Roadmap

This document tracks the work required for the Python service to calculate
**any valid build for an explicitly packaged Path of Building game-data
version**.

“Any build” does not mean silently accepting unknown future data. A complete
service must:

1. calculate every supported mechanic for declared versions;
2. reject unsupported versions or malformed structures explicitly;
3. preserve unknown mechanics as structured unsupported data;
4. never execute upstream Lua at runtime; and
5. prove numeric parity against authoritative PoB outputs.

Status markers:

- `[x]` implemented and tested
- `[~]` partially implemented
- `[ ]` pending

## Universal Definition of Done

- [ ] Supported PoB and tree versions are explicitly listed.
- [ ] Every valid build structure for those versions has a typed Python model.
- [ ] Every upstream modifier that can affect a declared output has typed
      semantics.
- [ ] Every active skill archetype has at least one authoritative parity
      fixture.
- [ ] Player, enemy, minion, proxy, and party scopes are represented.
- [ ] Offence, defence, recovery, costs, reservation, and Full DPS are covered.
- [ ] Random or stateful mechanics use explicit deterministic assumptions.
- [ ] Unknown mechanics cannot silently change a result.
- [ ] Every declared API field has an authoritative oracle mapping and
      tolerance.
- [ ] A build is marked `complete` only when no unsupported input can affect
      its declared outputs.
- [ ] Runtime remains Python-only and loads only reviewed packaged artifacts.

## 1. Version and Compatibility Contract

- [ ] Define the currently supported PoB application versions.
- [ ] Define supported passive-tree and game-data versions.
- [ ] Define legacy-build migration behavior.
- [ ] Reject newer unknown schemas with a stable error.
- [ ] Reject unavailable game-data versions with a stable error.
- [ ] Keep old packaged versions immutable and reproducible.
- [ ] Version every artifact schema independently.
- [ ] Version the calculation response contract.
- [ ] Record all upstream source files and hashes in artifact manifests.
- [ ] Add artifact migration or regeneration instructions for every schema.

## 2. Complete Build Document Model

### Root and character metadata

- [x] Root validation.
- [x] Character level, class, ascendancy, target version, and main socket group.
- [ ] Bandit choice.
- [ ] Pantheon major and minor gods.
- [ ] Character-level automatic mode.
- [ ] League-specific build metadata that affects calculation.

### Skill sets

- [x] Legacy direct `Skill` children.
- [x] Modern nested `SkillSet` children.
- [x] Active skill-set selection.
- [ ] Multiple skill sets with complete round-trip metadata.
- [ ] Full DPS inclusion and ordering.
- [ ] Skill source metadata from items and granted skills.
- [ ] Enabled/disabled gems and groups.
- [ ] Skill-part, stage, mine, minion, and count selections.

### Item sets

- [x] Active item-set selection.
- [x] Equipped slots.
- [x] Active flask slots.
- [x] Second weapon-set flag.
- [ ] Multiple item sets and exact active-set semantics.
- [ ] Weapon swap and alternate-set skill interactions.
- [ ] Socket groups granted by equipped items.

### Passive specifications

- [x] Static allocated nodes.
- [x] Socketed jewels.
- [x] Format-v2 cluster hash metadata.
- [x] Mastery selections.
- [x] Secondary ascendancy metadata.
- [x] Passive overrides preserved.
- [ ] Legacy cluster hash migration.
- [ ] Multiple passive specs and active-spec selection.
- [ ] Split-personality paths.
- [ ] Complete tattoo/runegraft override application.

### Configuration

- [x] Boolean, numeric, and string inputs.
- [ ] Typed schema for every supported configuration key.
- [ ] Validation of key/value combinations.
- [ ] Enemy, skill, flask, charge, buff, and recently-state inputs.
- [ ] Custom modifiers and custom configuration inputs.
- [ ] Build-level assumptions emitted in the response.

## 3. Packaged Game Data

### Existing foundation

- [x] Character/class data.
- [x] Item bases.
- [x] Passive trees and mastery effects.
- [x] Cluster-jewel placement and notable ordering.
- [x] Skill definitions.
- [x] Complete 713-entry SkillStatMap conversion.

### Required catalogs

- [ ] Support-gem definitions and applicability.
- [ ] Complete item modifier definitions and tiers.
- [ ] Unique items.
- [ ] Flasks and flask buffs.
- [ ] Tinctures.
- [ ] Granted item skills.
- [ ] Active skill base data beyond the current skill slice.
- [ ] Minion and spectre definitions.
- [ ] Monster and boss defensive profiles.
- [ ] Ailment constants and thresholds.
- [ ] Charges and global combat constants.
- [ ] Pantheon powers.
- [ ] Bandit rewards.
- [ ] Tattoos/runegrafts.
- [ ] Timeless-jewel transformation data.
- [ ] Threshold and radius-jewel data.
- [ ] Alternate passive trees and league-specific trees.
- [ ] Ascendancy and secondary-ascendancy definitions.
- [ ] Weapon, armour, shield, and flask local-calculation metadata.
- [ ] Cost, reservation, cooldown, and trigger constants.

### Generator requirements

- [ ] Parse only restricted source data; never execute Lua.
- [ ] Fail generation on unknown source shapes.
- [ ] Produce deterministic byte-for-byte output.
- [ ] Include complete source-file manifests and hashes.
- [ ] Compare regenerated output with packaged artifacts in CI.
- [ ] Validate cross-catalog references.
- [ ] Validate unique identifiers and names.
- [ ] Track generated, unsupported, and intentionally ignored source entries.

## 4. Universal Modifier Parser

The target is semantic conversion, not a growing list of unrelated regular
expressions.

### Modifier types

- [x] Base.
- [x] Increased/reduced.
- [x] More/less.
- [x] Flags.
- [~] List modifiers.
- [ ] Override.
- [ ] Minimum and maximum.
- [ ] Chance.
- [ ] Multipliers and caps.

### Sources and locality

- [x] Character, passive, item, jewel, flask, configuration, and skill layers.
- [x] Parent-chain composition.
- [~] Local item defence modifiers.
- [ ] Local weapon damage, speed, critical chance, and range.
- [ ] Socketed-gem-only modifiers.
- [ ] Slot-specific modifiers.
- [ ] Main-hand/off-hand modifiers.
- [ ] Weapon-type restrictions.
- [ ] Item quality, catalyst, enchant, implicit, explicit, crafted, fractured,
      corrupted, and influence sources.

### Applicability tags

- [x] Modifier flags and keyword flags.
- [x] Skill-type gates.
- [x] Conditions and actor conditions.
- [x] Per-stat and percent-stat scaling.
- [x] Thresholds and distance ramps.
- [x] Global-effect routing metadata.
- [ ] Skill, slot, item, weapon, damage-type, and source restrictions.
- [ ] Hit, ailment, DoT, projectile, area, melee, spell, attack, and minion
      applicability.
- [ ] Main skill versus support or triggered-skill applicability.
- [ ] Enemy and party-member applicability.

### Dynamic semantics

- [ ] Per-charge scaling.
- [ ] Per-aura, per-herald, per-curse, and per-minion scaling.
- [ ] Per-nearby-enemy and per-distance scaling in live calculation contexts.
- [ ] Recently, on-hit, on-kill, on-crit, and while-active conditions.
- [ ] Reservation-dependent effects.
- [ ] Resource-threshold states such as Low Life and Low Mana.
- [ ] Equipped-item and socket-state predicates.
- [ ] Conversion, gain-as-extra, and added-as semantics.
- [ ] Damage-taken and enemy-debuff semantics.
- [ ] Recovery, leech, recoup, and gain-on-event semantics.
- [ ] Random-choice and probabilistic expected-value semantics.

### Parser completeness gate

- [ ] Convert the full upstream modifier grammar into typed rules.
- [ ] Inventory every source modifier that remains unsupported.
- [ ] Distinguish display metadata from calculation modifiers.
- [ ] Add source-backed parser tests for every semantic family.
- [ ] Ensure unknown lines remain attached to their source.

## 5. Modifier Database and Calculation Context

- [x] Immutable typed modifiers.
- [x] Parent modifier databases.
- [x] Numeric aggregation for base/increased/more.
- [x] Flag and override queries.
- [ ] Full PoB modifier ordering and precedence.
- [ ] Min/max and cap behavior.
- [ ] Local versus global query contexts.
- [ ] Skill, actor, enemy, item, slot, and weapon query contexts.
- [ ] Condition and multiplier state stores.
- [ ] Source-sensitive deduplication.
- [ ] Conversion-chain queries.
- [ ] Dynamic modifier evaluators represented as safe typed expressions.
- [ ] Dependency-cycle detection.
- [ ] Explainability: report which modifiers contributed to a value.

## 6. Character and Equipment Setup

### Character

- [x] Base attributes by class and level.
- [x] Attribute-derived Life, Mana, Evasion, and Energy Shield.
- [ ] Bandit rewards.
- [ ] Pantheon powers.
- [ ] Ascendancy and secondary ascendancy.
- [ ] Character-specific resource overrides.

### Equipment

- [x] Active slots and static global modifiers.
- [x] Displayed armour, evasion, Energy Shield, and Ward.
- [~] Local defence calculations.
- [ ] Local weapon physical/elemental/Chaos damage.
- [ ] Weapon attack speed, critical chance, and range.
- [ ] Quality and catalyst transformations.
- [ ] Socket counts, colours, links, and socketed gem relationships.
- [ ] Unique-item special behavior.
- [ ] Dual wielding, shields, quivers, and unarmed state.
- [ ] Requirements and requirement failures.
- [ ] Alternate weapon sets.

### Jewels and passive transformations

- [x] Static socketed-jewel modifiers.
- [x] Cluster-jewel graphs and nested clusters.
- [ ] Radius and threshold jewels.
- [ ] Timeless jewels.
- [ ] Thread of Hope.
- [ ] Impossible Escape.
- [ ] Split Personality.
- [ ] Forbidden Flame/Flesh and similar ascendancy grants.
- [ ] Tattoo/runegraft replacements.

### Flasks and tinctures

- [~] Active flask slots and static buffs.
- [ ] Flask quality, duration, charges, use, uptime, and effect.
- [ ] Recovery flasks.
- [ ] Utility flask buffs.
- [ ] Unique flask behavior.
- [ ] Cross-flask interactions.
- [ ] Tincture effect and Mana burn.

## 7. Passive Tree Calculation

- [x] Static allocated node stats.
- [x] Item-granted allocated passives.
- [x] Selected mastery effects.
- [x] Generated cluster nodes.
- [ ] Class-start and path validation.
- [ ] Secondary ascendancy passives.
- [ ] Passive overrides.
- [ ] Radius-jewel node selection.
- [ ] Timeless-jewel transformations.
- [ ] Conditional passive stats.
- [ ] Keystones with routing or formula behavior.
- [ ] Node effect scaling.
- [ ] Party and minion passive effects.
- [ ] Complete unsupported-stat elimination for supported versions.

## 8. Skill Setup and Support Applicability

### Gem resolution

- [x] Active skill selection.
- [x] Basic gem level and quality.
- [x] Generated SkillStatMap rules.
- [ ] All interpolation modes.
- [ ] Alternate quality.
- [ ] Transfigured gems.
- [ ] Vaal and non-Vaal skill pairing.
- [ ] Granted skills without socketed gems.
- [ ] Item and support gem-level modifiers.
- [ ] Awakened and exceptional supports.

### Supports

- [ ] Support type and skill type compatibility.
- [ ] Conditional support applicability.
- [ ] Support level and quality.
- [ ] Support-added stats and modifiers.
- [ ] Support costs and reservation multipliers.
- [ ] Trigger support ownership.
- [ ] Multiple supports modifying one skill part.
- [ ] Inapplicable support reporting.

### Skill configuration

- [ ] Skill parts.
- [ ] Stages and stacks.
- [ ] Projectile counts.
- [ ] Mine, trap, totem, brand, and minion counts.
- [ ] Repeat and unleash counts.
- [ ] Channelling duration.
- [ ] Full DPS inclusion and count.
- [ ] Skill-specific configuration inputs.

## 9. Universal Offence Engine

### Base values

- [ ] Attack weapon damage.
- [ ] Spell base damage.
- [ ] Secondary and triggered damage.
- [ ] Added damage effectiveness.
- [ ] Level and quality scaling.

### Damage transformation

- [ ] Added damage by source type.
- [ ] Conversion ordering and caps.
- [ ] Gain-as-extra damage.
- [ ] Damage-type-specific increased/more modifiers.
- [ ] Hit-only, ailment-only, and DoT-only applicability.
- [ ] Minion and proxy modifier inheritance.

### Rates and timing

- [ ] Attack time and attack rate.
- [ ] Cast time and cast rate.
- [ ] Cooldown and cooldown recovery.
- [ ] Trigger rate and breakpoints.
- [ ] Repeats, multistrike, spell echo, and unleash.
- [ ] Duration, uptime, pulse, and tick rates.
- [ ] Channel stages.

### Hit mechanics

- [ ] Accuracy and chance to hit.
- [ ] Critical-strike chance.
- [ ] Critical-strike multiplier.
- [ ] Double/triple damage.
- [ ] Block and avoidance on the enemy.
- [ ] Average hit.
- [ ] Hit rate and hit DPS.

### Geometry and delivery

- [ ] Melee strike and weapon range.
- [ ] Area of effect and overlaps.
- [ ] Projectiles, forks, chains, splits, returns, and shotgunning rules.
- [ ] Travel distance and Point Blank-style effects.
- [ ] Ground effects.
- [ ] Brands and attachment.
- [ ] Totems, traps, and mines.

### Damage over time and ailments

- [ ] Generic damage over time.
- [ ] Ignite.
- [ ] Poison.
- [ ] Bleed and Crimson Dance.
- [ ] Cold and Chaos DoT skills.
- [ ] Impale.
- [ ] Shock, Chill, Freeze, Scorch, Brittle, and Sap.
- [ ] Ailment thresholds, caps, duration, and effect.
- [ ] Multiple concurrent DoTs and stacks.

### Full DPS

- [ ] Per-skill DPS.
- [ ] Per-part DPS.
- [ ] Trigger-chain DPS.
- [ ] Minion combined DPS.
- [ ] Full DPS group composition.
- [ ] Skill counts and uptime.
- [ ] Avoid double-counting shared or mutually exclusive effects.

## 10. Costs, Reservation, and Resource State

- [ ] Life, Mana, Energy Shield, Rage, and other costs.
- [ ] Cost multipliers and flat cost changes.
- [ ] Cost per second and trigger costs.
- [ ] Mana, Life, and hybrid reservation.
- [ ] Reservation efficiency and multipliers.
- [ ] Blessing and temporary reservation.
- [ ] Available/unreserved resources.
- [ ] Low Life, Low Mana, Full Life, and Full Energy Shield.
- [ ] Eldritch Battery and resource-routing keystones.
- [ ] Cost sustainability.

## 11. Buffs, Debuffs, and Stateful Effects

- [ ] Auras and aura effect.
- [ ] Heralds and Herald buff effect.
- [ ] Curses, marks, and curse limit.
- [ ] Exposure.
- [ ] Wither.
- [ ] Charges and charge limits.
- [ ] Onslaught, Phasing, Fortification, Adrenaline, and Arcane Surge.
- [ ] Shrines.
- [ ] Guard buffs.
- [ ] Warcry buffs and exerted attacks.
- [ ] Focus and temporary buffs.
- [ ] Recently/on-kill/on-hit/on-crit state.
- [ ] Nearby-enemy and stationary/moving state.
- [ ] Party and ally buffs.
- [ ] Buff expiry, uptime, and mutually exclusive state.

## 12. Enemy Model

- [ ] Normal, Magic, Rare, Unique, pinnacle, and Uber profiles.
- [ ] Enemy level.
- [ ] Armour, evasion, block, suppression, and avoidance.
- [ ] Elemental and Chaos resistances.
- [ ] Resistance caps and overrides.
- [ ] Curses, marks, exposure, penetration, and resistance reduction.
- [ ] Damage taken modifiers.
- [ ] Ailment thresholds and immunities.
- [ ] Boss-specific modifiers.
- [ ] User-defined enemy stats.
- [ ] Multiple enemies and nearby-enemy counts.

## 13. Minions, Proxies, and Secondary Actors

- [ ] Minion base stats by level.
- [ ] Minion skill definitions.
- [ ] Spectres and corpse level.
- [ ] Minion equipment.
- [ ] Player-to-minion modifier routing.
- [ ] Minion charges, auras, and conditions.
- [ ] Totem actors.
- [ ] Trap and mine actors.
- [ ] Mirage and clone actors.
- [ ] Triggered secondary skills.
- [ ] Enemy-owned and party-owned effects.
- [ ] Actor-specific offence, defence, and Full DPS.

## 14. Defence Engine

### Resources and mitigation

- [x] Core Life, Mana, Energy Shield, and Ward.
- [x] Armour, Evasion, resistances, block, and suppression.
- [~] Physical damage reduction for an explicit hit.
- [ ] Enemy hit profiles.
- [ ] Damage conversion taken as another type.
- [ ] Flat and percentage damage reduction.
- [ ] Damage taken modifiers.
- [ ] Armour against elemental damage.
- [ ] Resistance caps and maximum resistances.
- [ ] Chaos immunity.

### Avoidance and prevention

- [ ] Chance to evade.
- [ ] Dodge-style mechanics.
- [ ] Spell dodge.
- [ ] Avoidance by damage type.
- [ ] Elusive and blind.
- [ ] Block recovery and on-block effects.
- [ ] Aegis and guard skills.

### Effective durability

- [ ] Maximum hit by damage type.
- [ ] Effective hit pool by damage type.
- [ ] Average effective hit pool.
- [ ] Sustainable effective hit pool.
- [ ] Degeneration survivability.
- [ ] Stun, freeze, ailment, curse, bleed, poison, and Corrupted Blood
      immunities/avoidance.

## 15. Recovery Engine

- [x] Basic regeneration.
- [x] Standard Energy Shield recharge.
- [~] Recovery-rate modifiers.
- [ ] Life, Mana, and Energy Shield leech.
- [ ] Leech instances, rates, caps, and overleech.
- [ ] Recoup.
- [ ] Gain on hit, kill, block, and spell suppression.
- [ ] Flask recovery and uptime.
- [ ] Recharge interruption and delay modifiers.
- [ ] Ghost Shrouds and similar recovery stores.
- [ ] Recovery prevention.
- [ ] Net recovery after costs and degeneration.

## 16. Skill Archetype Parity Matrix

At least one authoritative fixture is required for every row. Complex skills
may cover multiple rows.

- [ ] Simple melee attack.
- [ ] Simple ranged attack.
- [ ] Simple self-cast hit spell.
- [ ] Physical-to-elemental conversion hit.
- [ ] Elemental-to-Chaos conversion hit.
- [ ] Projectile fork/chain/return skill.
- [ ] Area overlap skill.
- [ ] Channelling skill.
- [ ] Cooldown skill.
- [ ] Repeating/echoing attack or spell.
- [ ] Triggered attack.
- [ ] Triggered spell.
- [ ] Cast-on-critical chain.
- [ ] Trap.
- [ ] Mine.
- [ ] Totem.
- [ ] Brand.
- [ ] Warcry/exerted attack.
- [ ] Minion.
- [ ] Spectre.
- [ ] Mirage/clone/proxy.
- [ ] Ignite.
- [ ] Poison.
- [ ] Bleed.
- [ ] Impale.
- [ ] Cold DoT.
- [ ] Chaos DoT.
- [ ] Ground DoT.
- [ ] Vaal skill.
- [ ] Transfigured gem.
- [ ] Reservation-heavy aura/Herald build.
- [ ] Flask-dependent build.
- [ ] Ward build.
- [ ] Energy Shield/recharge build.
- [ ] Life/ES hybrid build.
- [ ] Timeless-jewel build.
- [ ] Cluster-jewel build.
- [ ] Tattoo/runegraft build.
- [ ] Multi-skill Full DPS build.

## 17. API and Output Contract

- [x] Request IDs, structured errors, partial status, and game-data version.
- [x] Non-finite value sanitization.
- [ ] Typed offence model.
- [ ] Typed defence model.
- [ ] Typed recovery model.
- [ ] Typed cost/reservation model.
- [ ] Typed minion/proxy model.
- [ ] Full DPS model.
- [ ] Explicit assumptions and configuration echo.
- [ ] Per-value contribution/explanation data where requested.
- [ ] Stable unsupported-mechanic identifiers.
- [ ] Complete-versus-partial decision derived from dependencies, not hard-coded.
- [ ] Backward-compatible schema evolution.

## 18. Validation and Parity

- [x] Literal Lua output tables parsed as inert oracle data.
- [x] Legacy Occultist Vortex partial parity.
- [x] Modern nested-skill and cluster-graph structural fixture.
- [ ] Oracle output for the modern Ethereal Knives fixture.
- [ ] Fixture for every skill archetype.
- [ ] Fixture for every class and ascendancy.
- [ ] Fixture for every defence/recovery family.
- [ ] Legacy-version regression fixtures.
- [ ] Cross-version expected-difference tests.
- [ ] Property tests for aggregation, conversion, and caps.
- [ ] Metamorphic tests for level, quality, and modifier changes.
- [ ] Differential tests against reviewed PoB output snapshots.
- [ ] Coverage report mapping mechanics to fixtures.
- [ ] No unsupported warning may disappear without a focused semantic test.

## 19. Security, Reliability, and Performance

- [x] URL allow-listing, HTTPS-only providers, redirect blocking, and size limits.
- [x] Certificate and hostname verification through the OS trust store.
- [x] Bounded decompression.
- [x] Python-only runtime.
- [ ] XML complexity limits.
- [ ] Calculation complexity and recursion limits.
- [ ] Trigger-chain and minion-count bounds.
- [ ] Timeouts and cancellation inside calculation.
- [ ] Catalog startup validation.
- [ ] Deterministic calculation under identical inputs.
- [ ] Memory and CPU benchmarks for large builds.
- [ ] Structured observability without logging build XML or codes.
- [ ] Fuzz tests for build decoding, XML, item text, and generated artifacts.

## 20. Recommended Implementation Sequence

Avoid converting the entire parser before producing useful calculations. Use
vertical slices with authoritative fixtures.

1. [ ] Freeze the supported-version and API contracts.
2. [ ] Capture a simple hit-spell oracle and implement hit/cast/crit.
3. [ ] Add support applicability and one support-heavy spell.
4. [ ] Add attack weapon calculations and one melee/ranged attack.
5. [ ] Add conversion and gain-as-extra.
6. [ ] Add projectile, area, repeat, cooldown, and trigger timing.
7. [ ] Add Ignite, Poison, Bleed, Impale, and generic DoT.
8. [ ] Add reservation, auras, Heralds, charges, and buffs.
9. [ ] Add enemy debuffs and boss profiles.
10. [ ] Add minions and secondary actors.
11. [ ] Complete defence and recovery.
12. [ ] Complete jewels, tattoos, timeless transformations, flasks, and
        league-specific mechanics.
13. [ ] Eliminate modifier-parser inventory gaps for supported versions.
14. [ ] Complete the archetype parity matrix.
15. [ ] Derive `complete` status from zero unresolved dependencies.

## 21. Release Gate for “Any Build”

- [ ] Every checklist item required by the supported-version contract is done.
- [ ] Every archetype row has an oracle-backed passing fixture.
- [ ] Every packaged source entry is generated, intentionally excluded, or
      reported unsupported.
- [ ] Every build input affecting a declared output resolves to typed
      semantics.
- [ ] No supported fixture returns an unsupported warning.
- [ ] Full suite, artifact freshness, type diagnostics, fuzzing, and
      performance budgets pass.
- [ ] Documentation precisely states supported versions and mechanics.

Until this release gate passes, the service must continue to describe itself
as a partial calculator.
