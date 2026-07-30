import math
from dataclasses import dataclass

from .item_defences import ItemDefences
from .modifiers import ModifierDatabase, ModifierType


@dataclass(frozen=True, slots=True)
class ResourcePools:
    life: int
    mana: int
    lowest_of_life_and_mana: int
    chaos_inoculation: bool


@dataclass(frozen=True, slots=True)
class DefenceTotals:
    armour: int
    evasion: int
    energy_shield: int
    ward: int


@dataclass(frozen=True, slots=True)
class Resistance:
    value: float
    total: float
    maximum: int
    over_cap: float
    missing: float


@dataclass(frozen=True, slots=True)
class Chance:
    value: float
    total: float
    maximum: float
    over_cap: float


@dataclass(frozen=True, slots=True)
class BlockTotals:
    attack: Chance
    spell: Chance


@dataclass(frozen=True, slots=True)
class SpellSuppression:
    chance: float
    total_chance: float
    over_cap: float
    effect: float


@dataclass(frozen=True, slots=True)
class PhysicalDamageReduction:
    armour: float
    flat: float
    value: float


@dataclass(frozen=True, slots=True)
class RecoveryTotals:
    life_regen: float
    mana_regen: float
    energy_shield_regen: float


@dataclass(frozen=True, slots=True)
class EnergyShieldRecharge:
    value: int
    life_recharge: int | None
    delay: float | None


def calculate_resource_pools(modifiers: ModifierDatabase) -> ResourcePools:
    chaos_inoculation = modifiers.flag("ChaosInoculation")
    life = _calculate_life(modifiers, chaos_inoculation)
    mana = _calculate_mana(modifiers)
    return ResourcePools(
        life=life,
        mana=mana,
        lowest_of_life_and_mana=min(life, mana),
        chaos_inoculation=chaos_inoculation,
    )


def calculate_defence_totals(
    modifiers: ModifierDatabase,
    item_defences: ItemDefences,
) -> DefenceTotals:
    armour_base = item_defences.armour + modifiers.sum(
        ModifierType.BASE,
        "Armour",
        "ArmourAndEvasion",
    )
    evasion_base = item_defences.evasion + modifiers.sum(
        ModifierType.BASE,
        "Evasion",
        "ArmourAndEvasion",
    )
    energy_shield_base = item_defences.energy_shield + modifiers.sum(
        ModifierType.BASE,
        "EnergyShield",
    )
    ward_base = item_defences.ward + modifiers.sum(ModifierType.BASE, "Ward")
    return DefenceTotals(
        armour=_modified_defence(armour_base, modifiers, "Armour", "ArmourAndEvasion", "Defences"),
        evasion=_modified_defence(evasion_base, modifiers, "Evasion", "ArmourAndEvasion", "Defences"),
        energy_shield=_modified_defence(energy_shield_base, modifiers, "EnergyShield", "Defences"),
        ward=_modified_defence(ward_base, modifiers, "Ward", "Defences"),
    )


def calculate_block(
    modifiers: ModifierDatabase,
    *,
    shield_block_chance: float = 0,
    base_maximum: float = 75,
    maximum_cap: float = 90,
) -> BlockTotals:
    attack_maximum = _chance_maximum(modifiers, "BlockChanceMax", base_maximum, maximum_cap)
    spell_maximum = (
        attack_maximum
        if modifiers.flag("SpellBlockChanceMaxIsBlockChanceMax")
        else _chance_maximum(modifiers, "SpellBlockChanceMax", base_maximum, maximum_cap)
    )
    attack = _capped_chance(
        shield_block_chance + modifiers.sum(ModifierType.BASE, "BlockChance"),
        modifiers,
        "BlockChance",
        attack_maximum,
    )
    if modifiers.flag("SpellBlockChanceIsBlockChance"):
        spell = Chance(
            value=min(attack.total, spell_maximum),
            total=attack.total,
            maximum=spell_maximum,
            over_cap=max(attack.total - spell_maximum, 0),
        )
    else:
        spell = _capped_chance(
            modifiers.sum(ModifierType.BASE, "SpellBlockChance"),
            modifiers,
            "SpellBlockChance",
            spell_maximum,
        )
    return BlockTotals(attack=attack, spell=spell)


def calculate_spell_suppression(
    modifiers: ModifierDatabase,
    *,
    chance_cap: float = 100,
    base_effect: float = 50,
) -> SpellSuppression:
    base_chance = modifiers.sum(ModifierType.BASE, "SpellSuppressionChance")
    override = modifiers.override("SpellSuppressionChance")
    total_chance = float(override) if override is not None else base_chance
    return SpellSuppression(
        chance=min(max(total_chance, 0), chance_cap),
        total_chance=total_chance,
        over_cap=max(total_chance - chance_cap, 0),
        effect=max(base_effect + modifiers.sum(ModifierType.BASE, "SpellSuppressionEffect"), 0),
    )


def calculate_physical_damage_reduction(
    modifiers: ModifierDatabase,
    *,
    armour: float,
    incoming_damage: float,
    maximum: float = 90,
) -> PhysicalDamageReduction:
    if armour < 0 or incoming_damage < 0:
        raise ValueError("Armour and incoming physical damage must not be negative.")
    armour_reduction = _round(100 * armour / (armour + 5 * incoming_damage)) if armour or incoming_damage else 0
    flat_reduction = modifiers.sum(
        ModifierType.BASE,
        "PhysicalDamageReduction",
        "PhysicalDamageReductionWhenHit",
    )
    reduction_cap = modifiers.override("DamageReductionMax")
    active_maximum = float(reduction_cap) if reduction_cap is not None else maximum
    return PhysicalDamageReduction(
        armour=min(armour_reduction, active_maximum),
        flat=flat_reduction,
        value=min(max(armour_reduction + flat_reduction, 0), active_maximum),
    )


def calculate_recovery(
    modifiers: ModifierDatabase,
    pools: ResourcePools,
    *,
    energy_shield: float = 0,
) -> RecoveryTotals:
    return RecoveryTotals(
        life_regen=_resource_regeneration(modifiers, "Life", pools.life),
        mana_regen=_resource_regeneration(modifiers, "Mana", pools.mana),
        energy_shield_regen=_resource_regeneration(modifiers, "EnergyShield", energy_shield),
    )


def calculate_energy_shield_recharge(
    modifiers: ModifierDatabase,
    *,
    energy_shield: float,
    life: float = 0,
    base_rate: float = 0.33,
    base_delay: float = 2,
) -> EnergyShieldRecharge:
    applies_to_life = modifiers.flag("EnergyShieldRechargeAppliesToLife") and not modifiers.flag(
        "CannotRecoverLifeOutsideLeech"
    )
    applies_to_energy_shield = not modifiers.flag("NoEnergyShieldRecharge", "CannotGainEnergyShield") and not applies_to_life
    if not applies_to_life and not applies_to_energy_shield:
        return EnergyShieldRecharge(value=0, life_recharge=None, delay=None)
    recharge = (life if applies_to_life else energy_shield) * base_rate
    recharge *= (1 + modifiers.sum(ModifierType.INCREASED, "EnergyShieldRecharge") / 100)
    recharge *= modifiers.more("EnergyShieldRecharge")
    recovery_resource = "Life" if applies_to_life else "EnergyShield"
    recharge *= (1 + modifiers.sum(ModifierType.INCREASED, f"{recovery_resource}RecoveryRate") / 100)
    recharge *= modifiers.more(f"{recovery_resource}RecoveryRate")
    delay = base_delay / (1 + modifiers.sum(ModifierType.INCREASED, "EnergyShieldRechargeFaster") / 100)
    return EnergyShieldRecharge(
        value=0 if applies_to_life else _round(recharge),
        life_recharge=_round(recharge) if applies_to_life else None,
        delay=delay,
    )


def _resource_regeneration(modifiers: ModifierDatabase, resource: str, pool: float) -> float:
    if modifiers.flag(f"No{resource}Regen", f"CannotGain{resource}"):
        return 0
    base = modifiers.sum(ModifierType.BASE, f"{resource}Regen")
    if resource == "Mana":
        base += pool * modifiers.sum(ModifierType.BASE, "ManaRegenPerMana")
    base += pool * modifiers.sum(ModifierType.BASE, f"{resource}RegenPercent") / 100
    value = base * (1 + modifiers.sum(ModifierType.INCREASED, f"{resource}Regen") / 100) * modifiers.more(
        f"{resource}Regen"
    )
    value *= (1 + modifiers.sum(ModifierType.INCREASED, f"{resource}RecoveryRate") / 100) * modifiers.more(
        f"{resource}RecoveryRate"
    )
    return round(value, 1) if resource == "Mana" else value


def _chance_maximum(
    modifiers: ModifierDatabase,
    name: str,
    base_maximum: float,
    maximum_cap: float,
) -> float:
    override = modifiers.override(name)
    if override is not None:
        return float(override)
    return min(base_maximum + modifiers.sum(ModifierType.BASE, name), maximum_cap)


def _capped_chance(
    base: float,
    modifiers: ModifierDatabase,
    name: str,
    maximum: float,
) -> Chance:
    total = base * (1 + modifiers.sum(ModifierType.INCREASED, name) / 100) * modifiers.more(name)
    return Chance(
        value=min(max(total, 0), maximum),
        total=total,
        maximum=maximum,
        over_cap=max(total - maximum, 0),
    )


def _round(value: float) -> int:
    return math.floor(value + 0.5)


def _calculate_life(modifiers: ModifierDatabase, chaos_inoculation: bool) -> int:
    if chaos_inoculation:
        return 1
    base = modifiers.sum(ModifierType.BASE, "Life")
    increased = modifiers.sum(ModifierType.INCREASED, "Life")
    more = modifiers.more("Life")
    override = modifiers.override("Life")
    conversion = modifiers.sum(ModifierType.BASE, "LifeConvertToEnergyShield")
    if override is not None:
        return int(override)
    return max(round(base * (1 + increased / 100) * more * (1 - conversion / 100)), 1)


def _calculate_mana(modifiers: ModifierDatabase) -> int:
    base = modifiers.sum(ModifierType.BASE, "Mana")
    increased = modifiers.sum(ModifierType.INCREASED, "Mana")
    more = modifiers.more("Mana")
    conversion = modifiers.sum(ModifierType.BASE, "ManaConvertToArmour")
    return round(base * (1 + increased / 100) * more * (1 - conversion / 100))


def _modified_defence(
    base: float,
    modifiers: ModifierDatabase,
    *names: str,
) -> int:
    increased = modifiers.sum(ModifierType.INCREASED, *names)
    value = base * (1 + increased / 100) * modifiers.more(*names)
    return max(math.floor(value + 0.5), 0)


def calculate_resistances(
    modifiers: ModifierDatabase,
    *,
    base_maximum: int = 75,
    maximum_cap: int = 90,
    resistance_floor: int = -200,
    global_penalty: float = 0,
) -> dict[str, Resistance]:
    elemental_types = ("Fire", "Cold", "Lightning")
    resistance_types = (*elemental_types, "Chaos")
    results: dict[str, Resistance] = {}
    for resistance_type in resistance_types:
        names = (
            (f"{resistance_type}Resist", "ElementalResist")
            if resistance_type in elemental_types
            else (f"{resistance_type}Resist",)
        )
        maximum_names = (
            (f"{resistance_type}ResistMax", "ElementalResistMax")
            if resistance_type in elemental_types
            else (f"{resistance_type}ResistMax",)
        )
        maximum_override = modifiers.override(*maximum_names)
        maximum = int(maximum_override) if maximum_override is not None else min(
            maximum_cap,
            int(base_maximum + modifiers.sum(ModifierType.BASE, *maximum_names)),
        )
        total_override = modifiers.override(*names)
        if total_override is None:
            base = modifiers.sum(ModifierType.BASE, *names) + global_penalty
            multiplier = max(
                0.0,
                (1.0 + modifiers.sum(ModifierType.INCREASED, *names) / 100.0) * modifiers.more(*names),
            )
            total = base * multiplier
        else:
            total = float(total_override)
        value = max(min(total, maximum), resistance_floor)
        results[resistance_type] = Resistance(
            value=value,
            total=total,
            maximum=maximum,
            over_cap=max(0, total - maximum),
            missing=max(0, maximum - value),
        )
    return results


def calculate_elemental_and_chaos_taken_multipliers(
    modifiers: ModifierDatabase,
    resistances: dict[str, Resistance],
) -> dict[str, float]:
    return {
        damage_type: (1 - resistances[damage_type].value / 100)
        * max(
            0,
            1
            + modifiers.sum(ModifierType.INCREASED, "DamageTaken", f"{damage_type}DamageTaken") / 100,
        )
        * modifiers.more("DamageTaken", f"{damage_type}DamageTaken", "DamageTakenWhenHit", f"{damage_type}DamageTakenWhenHit")
        for damage_type in ("Fire", "Cold", "Lightning", "Chaos")
    }
