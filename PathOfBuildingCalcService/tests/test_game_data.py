import json
from pathlib import Path

import pytest

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.build_modifiers import parse_equipped_items
from pob_calc_service.game_data import (
    GameDataError,
    ItemBaseCatalog,
    generate_item_base_artifact,
    generate_versioned_item_base_artifact,
)
from pob_calc_service.lua_data import LuaDataError, parse_named_table_assignments


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
POB_ROOT = REPOSITORY_ROOT / "PathOfBuilding"
BASE_SOURCE = POB_ROOT / "src/Data/Bases"
FIXTURE_PATH = POB_ROOT / "spec/TestBuilds/3.13/OccVortex.lua"


def _fixture_xml() -> str:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    return fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]


def test_literal_parser_rejects_executable_values() -> None:
    with pytest.raises(LuaDataError):
        parse_named_table_assignments('itemBases["Unsafe"] = dangerous()', "itemBases")


def test_item_base_artifact_is_deterministic_and_loadable(tmp_path: Path) -> None:
    first_artifact = tmp_path / "first.json"
    second_artifact = tmp_path / "second.json"

    generate_item_base_artifact(BASE_SOURCE, first_artifact)
    generate_item_base_artifact(BASE_SOURCE, second_artifact)

    assert first_artifact.read_bytes() == second_artifact.read_bytes()
    payload = json.loads(first_artifact.read_text(encoding="utf-8"))
    catalog = ItemBaseCatalog.load(first_artifact)
    assert len(payload["sourceFiles"]) == len(list(BASE_SOURCE.glob("*.lua")))
    assert len(catalog.bases) > 1_000
    assert catalog.require("Vaal Spirit Shield").armour["EnergyShieldBaseMax"] > 0
    assert catalog.require("Imbued Wand").weapon["AttackRateBase"] == 1.6


def test_versioned_item_base_artifact_is_deterministic_and_loadable(tmp_path: Path) -> None:
    first_artifact = tmp_path / "first.json"
    second_artifact = tmp_path / "second.json"
    sources = {"3_13": BASE_SOURCE, "3_29": BASE_SOURCE}

    generate_versioned_item_base_artifact(sources, first_artifact, live_version="3_29")
    generate_versioned_item_base_artifact(sources, second_artifact, live_version="3_29")

    assert first_artifact.read_bytes() == second_artifact.read_bytes()
    catalog = ItemBaseCatalog.load(first_artifact)
    assert set(catalog.bases_by_version) == {"3_13", "3_29"}
    assert catalog.live_version == "3_29"


def test_occ_vortex_equipment_bases_exist_in_generated_catalog(tmp_path: Path) -> None:
    artifact = tmp_path / "item_bases.json"
    generate_item_base_artifact(BASE_SOURCE, artifact)
    catalog = ItemBaseCatalog.load(artifact)
    document = BuildDocument.from_xml(_fixture_xml())

    equipped_base_names = {
        item.base_type
        for item in parse_equipped_items(document).values()
        if item.base_type is not None and not item.base_type.startswith("Unique ID:")
    }

    assert equipped_base_names == {
        "Citrine Amulet",
        "Coral Ring",
        "Deicide Mask",
        "Fingerless Silk Gloves",
        "Hydrascale Boots",
        "Imbued Wand",
        "Paua Ring",
        "Quilted Jacket",
        "Studded Belt",
        "Vaal Spirit Shield",
    }
    assert {catalog.require(name).name for name in equipped_base_names} == equipped_base_names


def test_catalog_rejects_unknown_base(tmp_path: Path) -> None:
    artifact = tmp_path / "item_bases.json"
    generate_item_base_artifact(BASE_SOURCE, artifact)

    with pytest.raises(GameDataError, match="Unknown item base"):
        ItemBaseCatalog.load(artifact).require("Definitely Not A Real Base")
