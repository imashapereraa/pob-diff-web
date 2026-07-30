from pathlib import Path

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.build_modifiers import build_static_item_modifiers
from pob_calc_service.modifiers import ModifierType


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "PathOfBuilding/spec/TestBuilds/3.13/OccVortex.lua"


def _fixture_xml() -> str:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    return fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]


def test_occ_vortex_armour_local_modifiers_do_not_leak_into_global_modifiers() -> None:
    modifiers = build_static_item_modifiers(BuildDocument.from_xml(_fixture_xml()))

    assert modifiers.sum(ModifierType.BASE, "Armour") == 317
    assert modifiers.sum(ModifierType.BASE, "Evasion") == 68
    assert modifiers.sum(ModifierType.BASE, "EnergyShield") == 128
    assert modifiers.sum(ModifierType.INCREASED, "EnergyShield") == 0
    assert modifiers.sum(ModifierType.INCREASED, "ArmourAndEvasion") == 0
    assert modifiers.sum(ModifierType.INCREASED, "EvasionAndEnergyShield") == 0
