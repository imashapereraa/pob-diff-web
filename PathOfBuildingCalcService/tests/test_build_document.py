from pathlib import Path

import pytest

from pob_calc_service.build_modifiers import build_static_item_modifiers, parse_equipped_items
from pob_calc_service.build_document import BuildDocument
from pob_calc_service.defences import calculate_resistances
from pob_calc_service.errors import BuildValidationError
from pob_calc_service.modifiers import ModifierType


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "PathOfBuilding/spec/TestBuilds/3.13/OccVortex.lua"
MODERN_FIXTURE_PATH = Path(__file__).with_name("fixtures") / "modern_cluster_build.xml"


def _fixture_xml() -> str:
    fixture = FIXTURE_PATH.read_text()
    return fixture.split('xml = [[', maxsplit=1)[1].split(']],\n    output', maxsplit=1)[0]


def test_occ_vortex_document_matches_pob_build_structure() -> None:
    document = BuildDocument.from_xml(_fixture_xml())

    assert document.metadata.level == 99
    assert document.metadata.class_name == "Witch"
    assert document.metadata.ascendancy_name == "Occultist"
    assert document.metadata.main_socket_group == 5
    assert document.calculation_inputs["skill_number"] == 5.0
    assert document.configuration_inputs["enemyIsBoss"] == "Shaper"
    assert len(document.socket_groups) == 6
    assert document.socket_groups[4].slot == "Body Armour"
    assert document.socket_groups[4].gems[-1].skill_id == "FrostBoltNova"
    assert document.passive_spec is not None
    assert document.passive_spec.tree_version == "3_13"
    assert 7388 in document.passive_spec.allocated_nodes
    assert document.items
    assert document.active_item_set is not None
    assert document.active_item_set.identifier == 1
    assert document.active_item_set.slots["Body Armour"] == 10
    assert document.active_item_set.slots["Weapon 2"] == 1
    assert "Flask 1" in document.active_item_set.active_flasks


def test_modern_document_selects_nested_active_skill_set_and_passive_metadata() -> None:
    document = BuildDocument.from_xml(MODERN_FIXTURE_PATH.read_text(encoding="utf-8"))

    assert len(document.socket_groups) == 13
    assert document.socket_groups[3].gems[0].skill_id == "EtherealKnivesAltY"
    assert document.passive_spec is not None
    assert document.passive_spec.cluster_hash_format_version == 2
    assert document.passive_spec.secondary_ascendancy_class_id == 9
    assert len(document.passive_spec.mastery_selections) == 7
    assert document.passive_spec.mastery_selections[0].node_id == 39836
    assert document.passive_spec.jewels[7960] == 5
    assert document.passive_spec.overrides[0].name == "Runegraft of the Spellbound"


@pytest.mark.parametrize(
    "skills",
    [
        '<Skills><SkillSet id="1"/></Skills>',
        '<Skills activeSkillSet="2"><SkillSet id="1"/></Skills>',
        '<Skills activeSkillSet="1"><SkillSet id="1"/><SkillSet id="1"/></Skills>',
    ],
)
def test_modern_document_rejects_invalid_active_skill_sets(skills: str) -> None:
    xml = f'<PathOfBuilding><Build/>{skills}</PathOfBuilding>'

    with pytest.raises(BuildValidationError):
        BuildDocument.from_xml(xml)


def test_occ_vortex_equipped_items_contribute_static_modifiers() -> None:
    document = BuildDocument.from_xml(_fixture_xml())

    equipped_items = parse_equipped_items(document)
    modifiers = build_static_item_modifiers(document)

    assert equipped_items["Weapon 2"].name == "Loath Sanctuary"
    assert modifiers.sum(ModifierType.BASE, "Life") == 715
    assert modifiers.sum(ModifierType.BASE, "ElementalResist") == 20
    assert modifiers.sum(ModifierType.BASE, "ChaosResist") == 128


def test_occ_vortex_static_chaos_resistance_matches_pob_output() -> None:
    document = BuildDocument.from_xml(_fixture_xml())
    modifiers = build_static_item_modifiers(document)

    resistance = calculate_resistances(modifiers, global_penalty=-60)["Chaos"]

    assert resistance.total == 68
    assert resistance.value == 68


@pytest.mark.parametrize("xml", ["<Other/>", "<PathOfBuilding/>", "<PathOfBuilding><Build level=\"not-a-number\"/></PathOfBuilding>"])
def test_build_document_rejects_invalid_calculation_documents(xml: str) -> None:
    with pytest.raises(BuildValidationError):
        BuildDocument.from_xml(xml)