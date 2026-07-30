from pathlib import Path

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.character_data import CharacterDataCatalog, generate_character_data_artifact
from pob_calc_service.character_setup import build_character_base_modifiers
from pob_calc_service.defences import calculate_resource_pools
from pob_calc_service.modifiers import ModifierType


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
POB_ROOT = REPOSITORY_ROOT / "PathOfBuilding"
FIXTURE_PATH = POB_ROOT / "spec/TestBuilds/3.13/OccVortex.lua"


def _fixture_xml() -> str:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    return fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]


def test_character_artifact_is_deterministic_and_versioned(tmp_path: Path) -> None:
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"

    generate_character_data_artifact(POB_ROOT, ("3_13", "3_29"), first)
    generate_character_data_artifact(POB_ROOT, ("3_13", "3_29"), second)

    assert first.read_bytes() == second.read_bytes()
    catalog = CharacterDataCatalog.load(first)
    assert catalog.live_version == "3_29"
    assert catalog.require_class("3_13", "Witch").intelligence == 32
    assert catalog.require_class("3_29", "Marauder").strength == 32
    assert catalog.constants.life_per_level == 12
    assert catalog.constants.mana_per_level == 6
    assert catalog.constants.mana_regeneration_rate_per_minute_percent == 105


def test_occ_vortex_level_and_class_base_modifiers_match_pob_setup(tmp_path: Path) -> None:
    artifact = tmp_path / "character_data.json"
    generate_character_data_artifact(POB_ROOT, ("3_13", "3_29"), artifact)
    document = BuildDocument.from_xml(_fixture_xml())

    modifiers = build_character_base_modifiers(document, CharacterDataCatalog.load(artifact))
    resources = calculate_resource_pools(modifiers)

    assert modifiers.sum(ModifierType.BASE, "Str") == 14
    assert modifiers.sum(ModifierType.BASE, "Dex") == 14
    assert modifiers.sum(ModifierType.BASE, "Int") == 32
    assert modifiers.sum(ModifierType.BASE, "Evasion") == 15
    assert modifiers.sum(ModifierType.BASE, "Accuracy") == 198
    assert resources.life == 1_226
    assert resources.mana == 628
