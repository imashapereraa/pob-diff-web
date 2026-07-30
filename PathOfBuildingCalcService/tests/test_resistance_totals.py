from pathlib import Path

import pytest

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.calculation_setup import build_static_player_modifiers
from pob_calc_service.defences import calculate_resistances


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "PathOfBuilding/spec/TestBuilds/3.13/OccVortex.lua"


def _fixture_document() -> BuildDocument:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    return BuildDocument.from_xml(xml)


def test_occ_vortex_resistances_match_authoritative_output() -> None:
    modifiers = build_static_player_modifiers(_fixture_document())

    resistances = calculate_resistances(modifiers, global_penalty=-60)

    assert resistances["Fire"].total == pytest.approx(97.8525)
    assert resistances["Cold"].total == pytest.approx(118.8525)
    assert resistances["Lightning"].total == pytest.approx(99.8525)
    assert resistances["Chaos"].total == 68
    assert all(resistances[element].value == 75 for element in ("Fire", "Cold", "Lightning"))
