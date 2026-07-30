from pob_calc_service.game_data import ItemBaseCatalog


def test_packaged_item_base_catalog_is_available_without_pob_source() -> None:
    catalog = ItemBaseCatalog.load()

    assert len(catalog.bases) == 1_105
    assert catalog.live_version == "3_29"
    assert set(catalog.bases_by_version) == {"3_13", "3_29"}
    assert catalog.require("Vaal Spirit Shield").armour["EnergyShieldBaseMax"] == 64
    assert catalog.require("Vaal Spirit Shield", "3_13").armour["EnergyShieldBaseMax"] == 53
    assert catalog.require("Granite Flask", "3_13").flask_buffs == ("+1500 to Armour",)
    assert len(catalog.source_hash) == 64
