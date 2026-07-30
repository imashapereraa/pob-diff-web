from pathlib import Path

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.calculation_setup import build_static_player_modifiers
from pob_calc_service.defences import calculate_defence_totals
from pob_calc_service.game_data import ItemBaseCatalog
from pob_calc_service.item_defences import calculate_equipped_item_defences, total_item_defences
from pob_calc_service.modifiers import ModifierType


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "PathOfBuilding/spec/TestBuilds/3.13/OccVortex.lua"


def _fixture_document() -> BuildDocument:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    return BuildDocument.from_xml(xml)


def test_occ_vortex_defence_totals_match_authoritative_output() -> None:
    document = _fixture_document()
    item_catalog = ItemBaseCatalog.load()
    modifiers = build_static_player_modifiers(document, item_catalog=item_catalog)
    local_defences = total_item_defences(calculate_equipped_item_defences(document, item_catalog))

    totals = calculate_defence_totals(modifiers, local_defences)

    assert modifiers.sum(ModifierType.INCREASED, "Evasion") == 52
    assert totals.armour == 2_393
    assert totals.evasion == 1_462
    assert totals.energy_shield == 1_659
    assert totals.ward == 0
