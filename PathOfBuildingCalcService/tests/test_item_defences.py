from pathlib import Path

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.game_data import ItemBaseCatalog
from pob_calc_service.item_defences import calculate_equipped_item_defences, total_item_defences


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "PathOfBuilding/spec/TestBuilds/3.13/OccVortex.lua"


def _fixture_xml() -> str:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    return fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]


def test_occ_vortex_local_item_defences_use_base_rolls_modifiers_and_quality() -> None:
    document = BuildDocument.from_xml(_fixture_xml())

    by_slot = calculate_equipped_item_defences(document, ItemBaseCatalog.load())

    assert by_slot["Weapon 2"].energy_shield == 69
    assert by_slot["Helmet"].evasion == 437
    assert by_slot["Helmet"].energy_shield == 205
    assert by_slot["Boots"].armour == 177
    assert by_slot["Boots"].evasion == 177
    assert by_slot["Body Armour"].evasion == 265
    assert by_slot["Body Armour"].energy_shield == 53
    assert total_item_defences(by_slot).armour == 177
    assert total_item_defences(by_slot).evasion == 879
    assert total_item_defences(by_slot).energy_shield == 370
