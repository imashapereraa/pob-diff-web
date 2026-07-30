from pathlib import Path

import pytest

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.calculation_setup import build_static_player_modifiers
from pob_calc_service.defences import (
    calculate_block,
    calculate_elemental_and_chaos_taken_multipliers,
    calculate_energy_shield_recharge,
    calculate_physical_damage_reduction,
    calculate_resistances,
    calculate_recovery,
    calculate_resource_pools,
    calculate_spell_suppression,
)
from pob_calc_service.game_data import ItemBaseCatalog
from pob_calc_service.item_defences import equipped_shield_block_chance
from pob_calc_service.modifiers import Modifier, ModifierDatabase, ModifierType


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "PathOfBuilding/spec/TestBuilds/3.13/OccVortex.lua"


def test_calculate_resource_pools_matches_pob_base_increased_and_more_order() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        [
            Modifier("Life", ModifierType.BASE, 1_000),
            Modifier("Life", ModifierType.INCREASED, 20),
            Modifier("Life", ModifierType.MORE, 10),
            Modifier("Mana", ModifierType.BASE, 500),
            Modifier("Mana", ModifierType.INCREASED, 50),
        ]
    )

    pools = calculate_resource_pools(modifiers)

    assert pools.life == 1_320
    assert pools.mana == 750
    assert pools.lowest_of_life_and_mana == 750


def test_life_override_and_conversion_match_pob_precedence() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        [
            Modifier("Life", ModifierType.BASE, 1_000),
            Modifier("LifeConvertToEnergyShield", ModifierType.BASE, 50),
            Modifier("Life", ModifierType.OVERRIDE, 250),
        ]
    )

    assert calculate_resource_pools(modifiers).life == 250


def test_chaos_inoculation_forces_life_to_one() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        [
            Modifier("Life", ModifierType.BASE, 1_000),
            Modifier("ChaosInoculation", ModifierType.FLAG, True),
        ]
    )

    pools = calculate_resource_pools(modifiers)

    assert pools.chaos_inoculation is True
    assert pools.life == 1


def test_mana_conversion_to_armour_reduces_mana_pool() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        [
            Modifier("Mana", ModifierType.BASE, 1_000),
            Modifier("ManaConvertToArmour", ModifierType.BASE, 40),
        ]
    )

    assert calculate_resource_pools(modifiers).mana == 600


def test_resistances_match_pob_elemental_aggregation_penalty_and_caps() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        [
            Modifier("ElementalResist", ModifierType.BASE, 100),
            Modifier("ColdResist", ModifierType.BASE, 20),
            Modifier("FireResist", ModifierType.INCREASED, 50),
            Modifier("LightningResist", ModifierType.MORE, 10),
            Modifier("ChaosResist", ModifierType.BASE, 128),
        ]
    )

    resistances = calculate_resistances(modifiers, global_penalty=-60)

    assert resistances["Fire"].total == 60
    assert resistances["Cold"].value == 60
    assert resistances["Lightning"].total == 44
    assert resistances["Chaos"].value == 68


def test_resistance_override_floor_and_over_cap_match_pob_outputs() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        [
            Modifier("FireResist", ModifierType.BASE, 200),
            Modifier("ColdResist", ModifierType.OVERRIDE, -250),
            Modifier("LightningResistMax", ModifierType.BASE, 10),
        ]
    )

    resistances = calculate_resistances(modifiers)

    assert resistances["Fire"].value == 75
    assert resistances["Fire"].over_cap == 125
    assert resistances["Cold"].value == -200
    assert resistances["Lightning"].maximum == 85


def test_block_uses_shield_base_modifiers_and_caps() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        [
            Modifier("BlockChance", ModifierType.BASE, 20),
            Modifier("BlockChance", ModifierType.INCREASED, 50),
            Modifier("SpellBlockChance", ModifierType.BASE, 30),
        ]
    )

    block = calculate_block(modifiers, shield_block_chance=40)

    assert block.attack.total == 90
    assert block.attack.value == 75
    assert block.attack.over_cap == 15
    assert block.spell.value == 30


def test_occ_vortex_block_matches_authoritative_fixture_output() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    document = BuildDocument.from_xml(xml)
    item_catalog = ItemBaseCatalog.load()
    modifiers = build_static_player_modifiers(document, item_catalog=item_catalog)

    block = calculate_block(
        modifiers,
        shield_block_chance=equipped_shield_block_chance(document, item_catalog),
    )

    assert block.attack.value == 24
    assert block.spell.value == 0


def test_spell_suppression_applies_override_cap_and_effectiveness() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        [
            Modifier("SpellSuppressionChance", ModifierType.BASE, 120),
            Modifier("SpellSuppressionEffect", ModifierType.BASE, 15),
        ]
    )

    suppression = calculate_spell_suppression(modifiers)

    assert suppression.chance == 100
    assert suppression.total_chance == 120
    assert suppression.over_cap == 20
    assert suppression.effect == 65


def test_occ_vortex_spell_suppression_matches_authoritative_fixture_output() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    document = BuildDocument.from_xml(xml)
    modifiers = build_static_player_modifiers(document, item_catalog=ItemBaseCatalog.load())

    suppression = calculate_spell_suppression(modifiers)

    assert suppression.chance == 0
    assert suppression.over_cap == 0
    assert suppression.effect == 50


def test_physical_damage_reduction_rounds_armour_before_flat_reduction_and_caps() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        [
            Modifier("PhysicalDamageReduction", ModifierType.BASE, 12),
            Modifier("PhysicalDamageReduction", ModifierType.BASE, 10),
        ]
    )

    reduction = calculate_physical_damage_reduction(modifiers, armour=2_000, incoming_damage=1_000)

    assert reduction.armour == 29
    assert reduction.flat == 22
    assert reduction.value == 51


def test_occ_vortex_physical_reduction_matches_authoritative_fixture_output() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    document = BuildDocument.from_xml(xml)
    modifiers = build_static_player_modifiers(document, item_catalog=ItemBaseCatalog.load())

    reduction = calculate_physical_damage_reduction(modifiers, armour=2_393, incoming_damage=1_230)

    assert reduction.armour == 28
    assert reduction.flat == 13.8525
    assert reduction.value == 41.8525


def test_occ_vortex_life_regeneration_matches_authoritative_fixture_output() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    document = BuildDocument.from_xml(xml)
    modifiers = build_static_player_modifiers(document, item_catalog=ItemBaseCatalog.load())
    pools = calculate_resource_pools(modifiers)

    recovery = calculate_recovery(modifiers, pools)

    assert recovery.life_regen == 329.616
    assert recovery.energy_shield_regen == 0


def test_regeneration_applies_resource_specific_recovery_rate_modifiers() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        (
            Modifier("LifeRegen", ModifierType.BASE, 10),
            Modifier("ManaRegen", ModifierType.BASE, 10),
            Modifier("EnergyShieldRegen", ModifierType.BASE, 10),
            Modifier("LifeRecoveryRate", ModifierType.INCREASED, 20),
            Modifier("ManaRecoveryRate", ModifierType.INCREASED, 25),
            Modifier("EnergyShieldRecoveryRate", ModifierType.MORE, 10),
        )
    )

    recovery = calculate_recovery(modifiers, calculate_resource_pools(modifiers))

    assert recovery.life_regen == 12
    assert recovery.mana_regen == 12.5
    assert recovery.energy_shield_regen == 11


def test_energy_shield_percent_regeneration_uses_calculated_energy_shield_pool() -> None:
    modifiers = ModifierDatabase()
    modifiers.add(Modifier("EnergyShieldRegenPercent", ModifierType.BASE, 4))

    recovery = calculate_recovery(
        modifiers,
        calculate_resource_pools(modifiers),
        energy_shield=1_500,
    )

    assert recovery.energy_shield_regen == 60


def test_energy_shield_recharge_applies_rate_recovery_and_faster_start_modifiers() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        (
            Modifier("EnergyShieldRecharge", ModifierType.INCREASED, 10),
            Modifier("EnergyShieldRecharge", ModifierType.MORE, 20),
            Modifier("EnergyShieldRecoveryRate", ModifierType.INCREASED, 25),
            Modifier("EnergyShieldRechargeFaster", ModifierType.INCREASED, 100),
        )
    )

    recharge = calculate_energy_shield_recharge(modifiers, energy_shield=1_000)

    assert recharge.value == 545
    assert recharge.delay == 1


def test_energy_shield_recharge_is_disabled_by_recharge_or_recovery_flags() -> None:
    modifiers = ModifierDatabase()
    modifiers.add(Modifier("NoEnergyShieldRecharge", ModifierType.FLAG, True))

    recharge = calculate_energy_shield_recharge(modifiers, energy_shield=1_000)

    assert recharge.value == 0
    assert recharge.life_recharge is None
    assert recharge.delay is None


def test_energy_shield_recharge_can_instead_apply_to_life() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        (
            Modifier("EnergyShieldRechargeAppliesToLife", ModifierType.FLAG, True),
            Modifier("EnergyShieldRecharge", ModifierType.INCREASED, 10),
            Modifier("LifeRecoveryRate", ModifierType.INCREASED, 25),
            Modifier("EnergyShieldRecoveryRate", ModifierType.INCREASED, 50),
        )
    )

    recharge = calculate_energy_shield_recharge(modifiers, energy_shield=1_000, life=2_000)

    assert recharge.value == 0
    assert recharge.life_recharge == 908
    assert recharge.delay == 2


def test_cannot_recover_life_outside_leech_keeps_recharge_on_energy_shield() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        (
            Modifier("EnergyShieldRechargeAppliesToLife", ModifierType.FLAG, True),
            Modifier("CannotRecoverLifeOutsideLeech", ModifierType.FLAG, True),
        )
    )

    recharge = calculate_energy_shield_recharge(modifiers, energy_shield=1_000, life=2_000)

    assert recharge.value == 330
    assert recharge.life_recharge is None


def test_elemental_and_chaos_taken_multipliers_use_effective_resistance() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        [
            Modifier("FireResist", ModifierType.BASE, 80),
            Modifier("ColdResist", ModifierType.BASE, 120),
            Modifier("ChaosResist", ModifierType.BASE, -50),
        ]
    )

    multipliers = calculate_elemental_and_chaos_taken_multipliers(modifiers, calculate_resistances(modifiers))

    assert multipliers["Fire"] == 0.25
    assert multipliers["Cold"] == 0.25
    assert multipliers["Chaos"] == 1.5


def test_occ_vortex_elemental_and_chaos_taken_multipliers_match_fixture_output() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    document = BuildDocument.from_xml(xml)
    modifiers = build_static_player_modifiers(document, item_catalog=ItemBaseCatalog.load())

    multipliers = calculate_elemental_and_chaos_taken_multipliers(
        modifiers,
        calculate_resistances(modifiers, global_penalty=-60),
    )

    assert multipliers["Fire"] == 0.2
    assert multipliers["Cold"] == 0.2
    assert multipliers["Lightning"] == 0.2
    assert multipliers["Chaos"] == pytest.approx(0.256)