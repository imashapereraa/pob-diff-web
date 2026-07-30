from pathlib import Path

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.build_modifiers import build_static_item_modifiers, parse_socketed_jewels
from pob_calc_service.calculation_setup import build_static_player_modifiers
from pob_calc_service.defences import calculate_resource_pools
from pob_calc_service.item_parser import parse_item
from pob_calc_service.modifiers import ModifierType
from pob_calc_service.passive_data import PassiveTreeCatalog
from pob_calc_service.passive_modifiers import build_static_passive_modifiers, parse_passive_modifiers


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "PathOfBuilding/spec/TestBuilds/3.13/OccVortex.lua"


def _fixture_document() -> BuildDocument:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    return BuildDocument.from_xml(xml)


def test_item_parser_preserves_granted_passive_names() -> None:
    item = parse_item(
        """Rarity: RARE
Name
Citrine Amulet
{crafted}Allocates Prodigal Perfection
""",
        source="Item: Amulet",
    )

    assert item.allocated_passives == ("Prodigal Perfection",)
    assert item.unsupported_lines == ()


def test_occ_vortex_socketed_jewels_contribute_static_modifiers() -> None:
    document = _fixture_document()

    jewels = parse_socketed_jewels(document)
    modifiers = build_static_item_modifiers(document, include_socketed_jewels=True)

    assert set(jewels) == {36634, 61419, 41263}
    assert modifiers.sum(ModifierType.INCREASED, "Life") == 18
    assert modifiers.sum(ModifierType.BASE, "ElementalResist") == 30


def test_occ_vortex_passive_modifiers_include_item_granted_notable() -> None:
    document = _fixture_document()
    parsed = parse_passive_modifiers(document, PassiveTreeCatalog.load())
    modifiers = build_static_passive_modifiers(document, PassiveTreeCatalog.load())

    assert modifiers.sum(ModifierType.BASE, "Str") == 120
    assert modifiers.sum(ModifierType.BASE, "Dex") == 80
    assert modifiers.sum(ModifierType.BASE, "Int") == 330
    assert modifiers.sum(ModifierType.INCREASED, "Life") == 201
    assert modifiers.sum(ModifierType.INCREASED, "Mana") == 43
    assert modifiers.sum(ModifierType.INCREASED, "EnergyShield") == 114
    assert modifiers.sum(ModifierType.BASE, "ElementalResist") == 21
    assert "2% increased Spell Damage per 100 Maximum Mana, up to 40%" in parsed.unsupported_stats


def test_occ_vortex_static_setup_matches_authoritative_resources_and_attributes() -> None:
    document = _fixture_document()

    modifiers = build_static_player_modifiers(document)
    resources = calculate_resource_pools(modifiers)

    assert modifiers.sum(ModifierType.BASE, "Str") == 207
    assert modifiers.sum(ModifierType.BASE, "Dex") == 135
    assert modifiers.sum(ModifierType.BASE, "Int") == 430
    assert modifiers.sum(ModifierType.BASE, "Armour") == 1_817
    assert resources.life == 6_728
    assert resources.mana == 1_391
