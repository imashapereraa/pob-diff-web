from pob_calc_service.character_data import CharacterDataCatalog


def test_packaged_character_catalog_is_available_without_pob_source() -> None:
    catalog = CharacterDataCatalog.load()

    assert catalog.live_version == "3_29"
    assert set(catalog.classes_by_version) == {"3_13", "3_29"}
    assert catalog.require_class("3_13", "Witch").ascendancies == (
        "Occultist",
        "Elementalist",
        "Necromancer",
    )
    assert len(catalog.source_hash) == 64
