# Modern Ethereal Knives Full Conversion

This is the conversion checklist for the sanitized build derived from
`https://pobb.in/_XyZhTK81T2A`, audited on 2026-07-30.

The target is numeric Path of Building parity for the selected
**Ethereal Knives of the Massacre** setup, not merely successful XML loading.
The version-wide roadmap for calculating any supported build is
[`FULL_POB_CONVERSION.md`](FULL_POB_CONVERSION.md).

Status markers:

- `[x]` implemented and tested
- `[~]` partially implemented
- `[ ]` pending

## Completion Definition

The build is fully converted when all of the following are true:

- [ ] A literal PoB `output` table for this exact build is committed as the numeric oracle.
- [ ] Every declared response field matches the oracle within a documented tolerance.
- [ ] The selected skill exposes hit, rate, critical-strike, and Full DPS outputs.
- [ ] Active item, jewel, passive, mastery, configuration, support, and enemy modifiers are either calculated or explicitly declared outside the parity contract.
- [ ] No input that affects a declared output is silently ignored.
- [ ] `unsupported_item_modifiers`, `unsupported_passive_modifiers`,
      `unsupported_passive_overrides`, and `unsupported_secondary_ascendancy`
      are absent.
- [ ] The response can use `calculationStatus: "complete"` under a versioned,
      documented contract.
- [ ] Legacy `OccVortex` parity and the complete service test suite still pass.

## Phase 0: Modern Build Structure

- [x] Fetch pobb.in with certificate and hostname verification.
- [x] Decode the build code without executing Lua.
- [x] Select the active nested `SkillSet`.
- [x] Select socket group 4 and Ethereal Knives of the Massacre.
- [x] Parse format-v2 passive metadata.
- [x] Parse mastery selections.
- [x] Parse secondary ascendancy metadata.
- [x] Preserve passive overrides/tattoos.
- [x] Rebuild large, medium, and small cluster-jewel graphs.
- [x] Rebuild nested cluster-jewel graphs.
- [x] Resolve all 27 formerly missing allocated passive IDs.
- [x] Apply generated small-passive and notable stats.
- [x] Apply increased effect of cluster-jewel small passives.
- [x] Return HTTP 200 with game-data version `3_29`.

## Phase 1: Authoritative Oracle and Contract

- [ ] Export a literal PoB `output` table from the same build revision.
- [ ] Record PoB version, tree version, build-code hash, and capture date.
- [ ] Commit the output table as inert fixture data.
- [ ] Define the first complete offence response model.
- [ ] Define the complete player-defence/recovery response model.
- [ ] Map every response field to its PoB oracle key.
- [ ] Define exact or tolerance-based comparison rules per field.
- [ ] Add a fixture freshness check so XML and output data cannot drift.

## Phase 2: Input Normalization

- [ ] Separate display metadata from calculation modifiers.
- [ ] Treat catalyst name and quality as typed item metadata.
- [ ] Treat influence, corruption, socket count, radius, limits, and flavour
      text as typed metadata rather than unsupported modifiers.
- [ ] Preserve local versus global item-modifier scope.
- [ ] Preserve weapon-set and active-flask state.
- [ ] Normalize capitalization and `during Effect` wording without changing
      semantics.
- [ ] Attach source item, slot, jewel socket, and passive node identifiers to
      every parsed modifier.
- [ ] Replace aggregate warning counts with stable per-mechanic diagnostics.

## Phase 3: Item and Jewel Modifier Grammar

### Core offence

- [ ] Local weapon physical damage and attack speed.
- [ ] Global physical, spell, projectile, and generic damage.
- [ ] Spell and global critical-strike chance/multiplier.
- [ ] Projectile speed and additional chains.
- [ ] Socketed projectile gem levels and socketed gem quality.
- [ ] Physical-to-Cold conversion.
- [ ] Physical/elemental damage gained as extra Chaos damage.
- [ ] Damage with hits against Rare monsters.
- [ ] Faster damaging ailments.
- [ ] Chaos damage leech.
- [ ] Culling strike and on-hit Despair.
- [ ] Wither application and conditional recent-cast requirements.

### Charges, reservations, and attributes

- [ ] Maximum Mana per Intelligence.
- [ ] Reservation efficiency.
- [ ] Maximum flask charges, charge recovery, charges per use, and recharge
      triggers.
- [ ] Attribute requirements remain requirements, not player attributes.

### Buffs and conditionals

- [ ] Phasing and Phasing-dependent chain/damage-taken effects.
- [ ] Shrine buffs, shrine duration, and shrine effect.
- [ ] Granted Herald of the Hive skill.
- [ ] Consecrated Ground.
- [ ] Adrenaline on kill.
- [ ] Kill and Rare-monster conditions.
- [ ] Corrupted Blood immunity.
- [ ] Blind chance.
- [ ] Reflected damage.

### Complex and intentionally gated mechanics

- [ ] Historic-radius jewel conquest and transformed passives.
- [ ] Divination flask random buffs.
- [ ] Rare-monster modifier stealing.
- [ ] Random Shrine selection.
- [ ] Random-element gain after Elemental Weakness.
- [ ] Triggered socketed bow skill.
- [ ] Lesser Shrine trigger.
- [ ] Overflowing Chalice cross-flask behavior.
- [ ] Malediction from ignited enemies.

## Phase 4: Passive Modifier Grammar

### Generic numeric modifiers

- [ ] Projectile damage and chaining range.
- [ ] Spell critical-strike chance and multiplier.
- [ ] Global critical-strike multiplier.
- [ ] Power-charge minimum/maximum values.
- [ ] Damage, critical chance, critical multiplier, Mana regeneration, and
      Spell Damage per Power Charge.
- [ ] Damage per Endurance, Frenzy, or Power Charge.
- [ ] Damage per active Aura or Herald.
- [ ] Life-on-kill recovery.
- [ ] Conditional maximum Life from body-armour modifier absence.

### Herald mechanics

- [ ] Herald skill damage.
- [ ] Herald buff effect.
- [ ] Damage while affected by a Herald.
- [ ] Damage for each Herald affecting the player.
- [ ] Herald Mana reservation efficiency.
- [ ] More Herald buff effect per reserved Mana.
- [ ] More Herald/minion damage per reserved Life.
- [ ] Minion damage while affected by a Herald.

### Conversion, penetration, and ailments

- [ ] Fire-to-Chaos conversion.
- [ ] Cold-to-Chaos conversion.
- [ ] Lightning-to-Chaos conversion.
- [ ] Chaos resistance penetration.
- [ ] All Damage can Shock.
- [ ] Hits always Shock.
- [ ] Minimum Shock magnitude.
- [ ] Non-damaging ailment effect from critical strikes.
- [ ] Lightning ailment effect.

### Dynamic passive behaviors

- [ ] Low-Life more Spell Damage.
- [ ] Power Charge on kill.
- [ ] Projectile damage per chain.
- [ ] Enemy explosion on kill.
- [ ] Light Radius based on Energy Shield.
- [ ] Ghost Shroud state, cap, loss, and Energy Shield recovery.
- [ ] Eldritch Battery routing and Energy Shield recharge penalty.

## Phase 5: Passive Overrides and Secondary Ascendancy

- [ ] Package tattoo/runegraft definitions as generated typed data.
- [ ] Apply `Runegraft of the Spellbound` to passive node `857`.
- [ ] Preserve the original node for audit and replacement semantics.
- [ ] Package secondary ascendancy class definitions.
- [ ] Apply secondary ascendancy class `9`.
- [ ] Add explicit tests for unsupported or stale override identifiers.
- [ ] Remove the two structured warnings only after their modifiers enter the
      calculation chain.

## Phase 6: Skill and Support Setup

- [ ] Load alternate skill identity `EtherealKnivesAltY`.
- [ ] Select the correct skill part and stage.
- [ ] Apply gem level and quality.
- [ ] Support interpolation code 2 where used.
- [ ] Apply alternate-quality data.
- [ ] Determine support applicability from skill/support types.
- [ ] Apply Greater Spell Echo.
- [ ] Apply Greater Chain.
- [ ] Apply Hypothermia.
- [ ] Apply Increased Critical Damage.
- [ ] Apply Faster Projectiles.
- [ ] Preserve support ordering without making it semantically significant.
- [ ] Report rejected/inapplicable supports explicitly.

## Phase 7: Ethereal Knives Hit Pipeline

- [ ] Calculate base Physical spell damage.
- [ ] Apply flat added damage.
- [ ] Apply increased and more damage by applicable flags.
- [ ] Apply Physical-to-Cold conversion.
- [ ] Apply elemental-to-Chaos conversion.
- [ ] Apply Physical/elemental gained-as-extra Chaos.
- [ ] Enforce conversion caps and source-type accounting.
- [ ] Calculate cast time and cast rate.
- [ ] Calculate Greater Spell Echo repeats and repeat modifiers.
- [ ] Calculate base and effective critical-strike chance.
- [ ] Calculate critical-strike multiplier.
- [ ] Calculate non-critical and critical average hit.
- [ ] Calculate projectile count, projectile speed, and chain count.
- [ ] Apply damage-per-chain behavior to the correct hit.
- [ ] Calculate hit rate and combined hit DPS.
- [ ] Calculate damaging ailments if they enter the declared contract.
- [ ] Calculate per-part and combined Full DPS.

## Phase 8: Herald, Aura, Reservation, and Buff State

- [ ] Calculate active Herald reservations.
- [ ] Calculate Life-reserved and Mana-reserved percentages.
- [ ] Calculate Herald buff effect.
- [ ] Calculate damage per Herald affecting the player.
- [ ] Apply Purposeful Harbinger-style per-Herald effects.
- [ ] Apply active Aura/Herald count modifiers.
- [ ] Apply Herald minion effects only to minion actors.
- [ ] Evaluate Low Life from calculated reservation state.
- [ ] Apply shrine, Phasing, Adrenaline, and other active buff states.
- [ ] Keep on-kill and recently-killed states explicit calculation inputs.

## Phase 9: Enemy and Configuration Model

- [ ] Parse the build's configured enemy and boss state.
- [ ] Calculate enemy elemental and Chaos resistances.
- [ ] Apply Chaos penetration.
- [ ] Apply Despair.
- [ ] Apply Withered stacks and effect.
- [ ] Apply Malediction and increased damage taken.
- [ ] Apply Shock and minimum Shock effect.
- [ ] Apply Chill/Hypothermia conditions.
- [ ] Apply Rare/Unique enemy conditions.
- [ ] Keep kill-dependent effects disabled unless their conditions are set.
- [ ] Expose all non-default assumptions in the response.

## Phase 10: Defence and Recovery Completion

- [~] Life, Mana, Armour, Evasion, Energy Shield, Ward, resistances, block,
      suppression, regeneration, and recharge.
- [ ] Avoidance and dodge-style mechanics.
- [ ] Guard skills and aegis pools.
- [ ] Physical, Fire, Cold, Lightning, and Chaos maximum hit.
- [ ] Effective hit pool by damage type.
- [ ] Sustainable and burst defensive summaries.
- [ ] Life, Mana, and Energy Shield leech.
- [ ] Recovery on hit, kill, and block.
- [ ] Flask recovery and active-flask timing.
- [ ] Ghost Shroud recovery.
- [ ] Conditional damage taken.
- [ ] Automatic enemy hit profiles or explicit required hit assumptions.

## Phase 11: Response and Completion Gate

- [ ] Add typed offence fields to the external response model.
- [ ] Add stable warning details with mechanic/source identifiers.
- [ ] Return every field in finite JSON-safe form.
- [ ] Compare all declared fields against the modern oracle.
- [ ] Verify no declared output depends on an unsupported input.
- [ ] Verify the sanitized fixture returns no unsupported warnings.
- [ ] Keep random mechanics deterministic through explicit assumptions or
      exclude them from the complete contract.
- [ ] Run modern fixture parity, legacy fixture parity, artifact freshness,
      type diagnostics, and the complete test suite.
- [ ] Change `calculationStatus` to `complete` only when every gate above passes.

## Recommended Delivery Order

1. Oracle capture and typed offence contract.
2. Input metadata normalization.
3. High-yield static item/passive grammar.
4. Ethereal Knives and five-support hit pipeline.
5. Conversion, critical-strike, projectile, chain, and Herald mechanics.
6. Enemy/configuration effects.
7. Tattoos and secondary ascendancy.
8. Remaining dynamic/random mechanics.
9. Defence/recovery expansion.
10. Full parity and completion-status gate.

## Current Unsupported Input Inventory

This inventory is generated from the full supplied XML. Re-audit it whenever
parser behavior or the source build changes.

### Active item and jewel lines

Current count: **108 occurrences, 94 unique lines**.

- [ ] `8% increased Projectile Speed` (6)
- [ ] `{crafted}Used when Charges reach full` (5)
- [ ] `+13% to Critical Strike Multiplier for Spell Damage` (3)
- [ ] `+12% to Global Critical Strike Multiplier` (2)
- [ ] `16% increased Damage with Swords` (2)
- [ ] `CatalystQuality: 20` (2)
- [ ] `+1 to maximum Mana per 2 Intelligence`
- [ ] `+105 to Accuracy Rating`
- [ ] `+11% to Global Critical Strike Multiplier`
- [ ] `+12% to Critical Strike Multiplier for Spell Damage`
- [ ] `+14 to Maximum Charges`
- [ ] `+15% to Critical Strike Multiplier for Spell Damage`
- [ ] `+2 to Level of Socketed Projectile Gems`
- [ ] `+200 Intelligence Requirement`
- [ ] `+283% to Global Critical Strike Multiplier`
- [ ] `+3% Chance to Block Spell Damage while Dual Wielding`
- [ ] `+60 to Maximum Charges`
- [ ] `+649 Strength Requirement`
- [ ] `+9% to Global Critical Strike Multiplier`
- [ ] `10% increased Damage taken while Phasing`
- [ ] `100% increased Charges gained by Other Flasks during Effect`
- [ ] `100% of Physical Damage Converted to Cold Damage`
- [ ] `12% increased Attack Speed`
- [ ] `14% increased Global Physical Damage`
- [ ] `14% increased Movement Speed during Effect`
- [ ] `15% increased Attack Speed`
- [ ] `15% increased Global Physical Damage`
- [ ] `15% increased Light Radius`
- [ ] `16% increased Global Physical Damage`
- [ ] `16% increased Spell Damage while Dual Wielding`
- [ ] `164% increased Critical Strike Chance`
- [ ] `2% increased Mana Reservation Efficiency of Skills`
- [ ] `2% of Chaos Damage Leeched as Life during Effect`
- [ ] `20% reduced Bleed Duration on you`
- [ ] `23% reduced Duration`
- [ ] `24% increased Damage with Hits against Rare monsters`
- [ ] `25% increased effect`
- [ ] `293% increased Physical Damage`
- [ ] `30% increased Movement Speed`
- [ ] `4% increased Attack Speed with One Handed Melee Weapons`
- [ ] `4% increased Damage`
- [ ] `41% increased Charges per use`
- [ ] `47% increased Charge Recovery`
- [ ] `48% increased Duration of Shrine Effects on you`
- [ ] `48% less Critical Strike Chance`
- [ ] `5% chance to Blind Enemies on Hit with Attacks`
- [ ] `5% increased Attack Speed while Dual Wielding`
- [ ] `5% increased Cast Speed with Lightning Skills`
- [ ] `50% increased Effect of Shrine Buffs on you`
- [ ] `7% increased Global Defences`
- [ ] `75% increased Effect of Shrine Buffs on you`
- [ ] `8% increased Attack Speed with Wands`
- [ ] `8% increased Totem Life`
- [ ] `Catalyst: Prismatic`
- [ ] `Catalyst: Unstable`
- [ ] `Celestial Footprints`
- [ ] `Commissioned 29120 coins to commemorate Caspiro`
- [ ] `Corrupted Blood cannot be inflicted on you`
- [ ] `Creates Consecrated Ground on Use`
- [ ] `Critical Strikes have Culling Strike`
- [ ] `Critical Strikes with this Weapon do not deal extra Damage`
- [ ] `Curse Enemies with Despair on Hit`
- [ ] `Damaging Ailments deal damage 5% faster`
- [ ] `Damaging Ailments deal damage 6% faster`
- [ ] `Enemies Ignited by you during Effect have Malediction`
- [ ] `Enemies Ignited by you during Effect take 10% increased Damage`
- [ ] `Gain 36% of Physical Damage as a Random Element if you've cast Elemental Weakness in the past 10 seconds`
- [ ] `Gain 8% of Elemental Damage as Extra Chaos Damage during effect`
- [ ] `Gain 8% of Physical Damage as Extra Chaos Damage during effect`
- [ ] `Gain a random Shrine Buff for 30 seconds when you Kill a Rare or Unique Enemy`
- [ ] `Gain Adrenaline for 3 seconds on Kill`
- [ ] `Gains no Charges during Effect of any Overflowing Chalice Flask`
- [ ] `Grants a random Divination Buff for 20 seconds when Used`
- [ ] `Grants Level 30 Herald of the Hive Skill`
- [ ] `Has 1 Socket`
- [ ] `Has 2 Sockets`
- [ ] `Historic`
- [ ] `Inflict Withered for 2 seconds on Hit if you've cast Despair in the past 10 seconds`
- [ ] `Limited to: 1`
- [ ] `Passives in radius are Conquered by the Eternal Empire`
- [ ] `Projectiles Chain +1 times while you have Phasing`
- [ ] `Radius: Large`
- [ ] `Recharges 5 Charges when you Consume an Ignited corpse`
- [ ] `Recover 3% of Energy Shield when you Kill an Enemy during Effect`
- [ ] `Recover 4% of Life on Kill`
- [ ] `Reflects 100 Cold Damage to Melee Attackers`
- [ ] `Shaper Item`
- [ ] `Trigger a Socketed Bow Skill when you Attack with a Bow, with a 1 second Cooldown`
- [ ] `Trigger Level 1 Create Lesser Shrine when you Kill an Enemy`
- [ ] `When you Kill a Rare monster, you gain its Modifiers for 60 seconds`
- [ ] `You have Lesser Brutal Shrine Buff`
- [ ] `You have Lesser Massive Shrine Buff`
- [ ] `You have Phasing if you've Killed Recently`
- [ ] `{crafted}+8% to Quality of Socketed Gems`

### Allocated passive lines

Current count: **85 occurrences, 54 unique lines**.

- [ ] `20% increased Effect of Herald Buffs on you` (7)
- [ ] `10% increased Damage while affected by a Herald` (6)
- [ ] `20% increased Damage while affected by a Herald` (6)
- [ ] `5% increased Damage for each Herald affecting you` (6)
- [ ] `Herald Skills deal 40% increased Damage` (6)
- [ ] `Enemies you Kill have a 10% chance to Explode, dealing a quarter of their maximum Life as Chaos Damage` (3)
- [ ] `+12% to Critical Strike Multiplier` (2)
- [ ] `10% increased Effect of Herald Buffs on you` (2)
- [ ] `4% increased Projectile Damage` (2)
- [ ] `+1 to Maximum Power Charges`
- [ ] `+1 to Minimum Power Charges`
- [ ] `+15% to Critical Strike Multiplier for Spell Damage`
- [ ] `+25% to Critical Strike Multiplier against Unique Enemies`
- [ ] `+30% to Critical Strike Multiplier`
- [ ] `+5% to Critical Strike Multiplier per Power Charge`
- [ ] `1% increased Attack and Cast Speed while affected by a Herald`
- [ ] `10% increased Effect of Lightning Ailments`
- [ ] `12% increased Projectile Damage`
- [ ] `15% increased Chaining range`
- [ ] `15% increased Damage for each Herald affecting you`
- [ ] `15% increased maximum Life if there are no Life Modifiers on Equipped Body Armour`
- [ ] `20% increased Spell Critical Strike Chance`
- [ ] `25% increased Spell Critical Strike Chance`
- [ ] `3% increased Damage per Endurance, Frenzy or Power Charge`
- [ ] `30% increased Chaining range`
- [ ] `30% increased Light Radius`
- [ ] `30% more Spell Damage when on Low Life`
- [ ] `4% increased Spell Damage per Power Charge`
- [ ] `50% increased Effect of non-Damaging Ailments you inflict with Critical Strikes`
- [ ] `60% increased Spell Critical Strike Chance`
- [ ] `66% increased Effect of Herald Buffs on you`
- [ ] `66% increased Mana Reservation Efficiency of Herald Skills`
- [ ] `67% of Cold Damage Converted to Chaos Damage`
- [ ] `67% of Fire Damage Converted to Chaos Damage`
- [ ] `67% of Lightning Damage Converted to Chaos Damage`
- [ ] `8% chance to gain a Power Charge on Kill`
- [ ] `8% increased Critical Strike Chance per Power Charge`
- [ ] `8% increased Damage for each of your Aura or Herald Skills affecting you`
- [ ] `8% increased Damage per Power Charge`
- [ ] `8% increased Mana Regeneration Rate per Power Charge`
- [ ] `All Damage can Shock`
- [ ] `Cannot Recover Energy Shield to above Evasion Rating / Every 2 seconds, gain a Ghost Shroud, up to a maximum of 3 / When Hit, lose a Ghost Shroud to Recover Energy Shield equal to 3% of your Evasion Rating`
- [ ] `Damage Penetrates 15% Chaos Resistance`
- [ ] `Damage Penetrates 7% Chaos Resistance`
- [ ] `Herald Skills and Minions from Herald Skills deal 1% more Damage for every 1% of Maximum Life those Skills Reserve`
- [ ] `Herald Skills deal 20% increased Damage`
- [ ] `Herald Skills have 2% more Buff Effect for every 1% of Maximum Mana they Reserve`
- [ ] `Hits always Shock`
- [ ] `Light Radius is based on Energy Shield instead of Life`
- [ ] `Minions deal 20% increased Damage while you are affected by a Herald`
- [ ] `Projectiles deal 20% increased Damage with Hits and Ailments for each time they have Chained`
- [ ] `Recover 2% of Life on Kill`
- [ ] `Shocks from your Hits always increase Damage taken by at least 25%`
- [ ] `Spend Energy Shield before Mana for Skill Mana Costs / Energy Shield protects Mana instead of Life / 50% less Energy Shield Recharge Rate`
