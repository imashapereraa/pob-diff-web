import pytest

from pob_calc_service.skill_data import SkillCatalog


def test_packaged_skill_catalog_is_available_without_pob_source() -> None:
    catalog = SkillCatalog.load()

    assert catalog.live_version == "3_29"
    assert set(catalog.skills_by_version) == {"3_13", "3_29"}
    assert len(catalog.skills_for_version("3_13")) == 863
    vortex = catalog.require("FrostBoltNova", "3_13")
    assert vortex.name == "Vortex"
    assert {"Spell", "Area", "ColdSkill", "Hit", "Triggerable"} <= vortex.skill_types
    live_vortex = catalog.require("Vortex", "3_29")
    assert {"Spell", "Area", "Cold", "DamageOverTime", "Triggerable"} <= live_vortex.skill_types
    assert vortex.level_stats(21)["base_cold_damage_to_deal_per_minute"] == pytest.approx(66.666668156783)
    assert catalog.require("SupportControlledDestruction", "3_13").level(20).mana_multiplier == 40
    assert len(catalog.source_hash) == 64