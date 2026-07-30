from pob_calc_service.item_parser import parse_item
from pob_calc_service.modifiers import ModifierDatabase, ModifierType


def test_parse_common_static_modifiers_from_occ_vortex_shield() -> None:
    raw_item = """Rarity: RARE
Loath Sanctuary
Vaal Spirit Shield
Item Level: 83
+54 to Intelligence
30% increased Energy Shield
+87 to maximum Life
+11% to all Elemental Resistances
+43% to Cold Resistance
Corrupted
"""

    item = parse_item(raw_item, source="Item: Weapon 2")
    modifiers = ModifierDatabase()
    modifiers.extend(item.modifiers)

    assert item.rarity == "RARE"
    assert item.name == "Loath Sanctuary"
    assert item.base_type == "Vaal Spirit Shield"
    assert modifiers.sum(ModifierType.BASE, "Int") == 54
    assert modifiers.sum(ModifierType.BASE, "Life") == 87
    assert modifiers.sum(ModifierType.INCREASED, "EnergyShield") == 30
    assert modifiers.sum(ModifierType.BASE, "ElementalResist") == 11
    assert modifiers.sum(ModifierType.BASE, "ColdResist") == 43


def test_parse_crafted_compound_resistance_line() -> None:
    item = parse_item("{crafted}+14% to Lightning and Chaos Resistances", source="Item: Belt")
    modifiers = ModifierDatabase()
    modifiers.extend(item.modifiers)

    assert modifiers.sum(ModifierType.BASE, "LightningResist") == 14
    assert modifiers.sum(ModifierType.BASE, "ChaosResist") == 14


def test_parse_cold_spell_gem_levels() -> None:
    item = parse_item("+1 to Level of all Cold Spell Skill Gems", source="Item: Weapon")
    modifiers = ModifierDatabase()
    modifiers.extend(item.modifiers)

    assert modifiers.sum(ModifierType.BASE, "GemLevelColdSpell") == 1


def test_parse_mana_regeneration_rate() -> None:
    item = parse_item("13% increased Mana Regeneration Rate", source="Jewel: 2")
    modifiers = ModifierDatabase()
    modifiers.extend(item.modifiers)

    assert modifiers.sum(ModifierType.INCREASED, "ManaRegen") == 13


def test_parse_combined_resource_recovery_rate() -> None:
    item = parse_item(
        "8% increased Recovery Rate of Life, Mana and Energy Shield",
        source="Item: Belt",
    )
    modifiers = ModifierDatabase()
    modifiers.extend(item.modifiers)

    assert modifiers.sum(ModifierType.INCREASED, "LifeRecoveryRate") == 8
    assert modifiers.sum(ModifierType.INCREASED, "ManaRecoveryRate") == 8
    assert modifiers.sum(ModifierType.INCREASED, "EnergyShieldRecoveryRate") == 8


def test_parse_energy_shield_recharge_to_life() -> None:
    item = parse_item("Energy Shield Recharge instead applies to Life", source="Item: Body Armour")
    modifiers = ModifierDatabase()
    modifiers.extend(item.modifiers)

    assert modifiers.flag("EnergyShieldRechargeAppliesToLife")


def test_preserves_unsupported_item_lines_for_future_parser_slices() -> None:
    item = parse_item("Adds 8 to 12 Fire Damage to Spells", source="Item: Weapon 1")

    assert item.modifiers == ()
    assert item.unsupported_lines == ("Adds 8 to 12 Fire Damage to Spells",)


def test_parse_cluster_jewel_structure_without_globalizing_small_passive_stats() -> None:
    item = parse_item(
        """Rarity: RARE
Cluster
Medium Cluster Jewel
Adds 5 Passive Skills
1 Added Passive Skill is a Jewel Socket
Added Small Passive Skills grant: 10% increased Damage
Added Small Passive Skills also grant: +4% to Chaos Resistance
Added Small Passive Skills have 25% increased Effect
1 Added Passive Skill is Endbringer
""",
        source="Jewel: 1",
    )

    assert item.cluster_jewel is not None
    assert item.cluster_jewel.node_count == 5
    assert item.cluster_jewel.socket_count == 1
    assert item.cluster_jewel.small_passive_stats == ("10% increased Damage",)
    assert item.cluster_jewel.added_small_passive_stats == ("+4% to Chaos Resistance",)
    assert item.cluster_jewel.notables == ("Endbringer",)
    assert item.cluster_jewel.increased_effect == 25
    assert item.modifiers == ()
    assert item.unsupported_lines == ()