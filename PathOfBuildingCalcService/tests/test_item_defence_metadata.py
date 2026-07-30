from pob_calc_service.game_data import ItemBaseCatalog
from pob_calc_service.item_defences import calculate_item_defences
from pob_calc_service.item_parser import parse_item


def test_parses_quality_displayed_defences_and_explicit_percentiles() -> None:
    item = parse_item(
        """Rarity: RARE
Name
Plate Vest
Quality: +12% (augmented)
Armour: 25 (augmented)
Evasion Rating: 35
Energy Shield: 15
Ward: 180
ArmourBasePercentile: 0.5
EvasionBasePercentile: 0.6
EnergyShieldBasePercentile: 0.7
WardBasePercentile: 0.8
""",
        source="Item: Body Armour",
    )

    assert item.quality == 12
    assert item.defences.armour == 25
    assert item.defences.evasion == 35
    assert item.defences.energy_shield == 15
    assert item.defences.ward == 180
    assert item.defences.armour_base_percentile == 0.5
    assert item.defences.evasion_base_percentile == 0.6
    assert item.defences.energy_shield_base_percentile == 0.7
    assert item.defences.ward_base_percentile == 0.8
    assert item.unsupported_lines == ()


def test_explicit_base_percentile_controls_local_defence_roll() -> None:
    item = parse_item(
        """Rarity: RARE
Name
Plate Vest
Quality: 10
ArmourBasePercentile: 0.5
""",
        source="Item: Body Armour",
    )

    result = calculate_item_defences(item, ItemBaseCatalog.load().require("Plate Vest"))

    assert result.armour == 25


def test_displayed_defence_infers_and_reuses_base_percentile() -> None:
    item = parse_item(
        """Rarity: RARE
Name
Plate Vest
Quality: 10
Armour: 27 (augmented)
""",
        source="Item: Body Armour",
    )

    result = calculate_item_defences(item, ItemBaseCatalog.load().require("Plate Vest"))

    assert result.armour == 27
