from pathlib import Path

import pytest

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.calculation_setup import build_static_player_modifiers
from pob_calc_service.skill_data import SkillCatalog
from pob_calc_service.skill_setup import select_active_skills
from pob_calc_service.skill_values import (
    effective_skill_level,
    extract_skill_base_values,
    interpolated_cold_dot_per_second,
    interpolate_skill_stats,
)


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "PathOfBuilding/spec/TestBuilds/3.13/OccVortex.lua"


def test_occ_vortex_level_21_vortex_exposes_raw_cold_and_duration_values() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    vortex = select_active_skills(BuildDocument.from_xml(xml), SkillCatalog.load())[4]

    values = extract_skill_base_values(vortex)

    assert values.base_effectiveness == pytest.approx(2.117399930954)
    assert values.incremental_effectiveness == pytest.approx(0.045499999076128)
    assert vortex.skill.level(21).stat_interpolation[:4] == (3, 3, 1, 3)
    assert vortex.skill.level(21).damage_effectiveness is None
    assert values.cold_minimum == pytest.approx(0.4)
    assert values.cold_maximum == pytest.approx(0.6)
    assert values.cold_damage_over_time_per_second == pytest.approx(1.1111111359463833)
    assert values.duration_seconds == 3
    assert values.cooldown_seconds == pytest.approx(1.8)


def test_occ_vortex_effectiveness_interpolation_uses_explicit_actor_level() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    vortex = select_active_skills(BuildDocument.from_xml(xml), SkillCatalog.load())[4]

    stats = interpolate_skill_stats(vortex, actor_level=76)

    assert stats["spell_minimum_base_cold_damage"] == 737
    assert stats["spell_maximum_base_cold_damage"] == 1105
    assert stats["base_skill_effect_duration"] == 3000


def test_occ_vortex_effective_gem_level_drives_automatic_interpolation() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    document = BuildDocument.from_xml(xml)
    vortex = select_active_skills(document, SkillCatalog.load())[4]
    modifiers = build_static_player_modifiers(document)

    assert effective_skill_level(vortex, modifiers) == 23

    stats = interpolate_skill_stats(vortex, modifiers=modifiers)

    assert stats["spell_minimum_base_cold_damage"] == 737
    assert stats["spell_maximum_base_cold_damage"] == 1105
    assert stats["base_cold_damage_to_deal_per_minute"] == 122751


def test_occ_vortex_interpolated_cold_dot_is_converted_from_per_minute_to_per_second() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    document = BuildDocument.from_xml(xml)
    vortex = select_active_skills(document, SkillCatalog.load())[4]

    cold_dot_per_second = interpolated_cold_dot_per_second(
        vortex,
        modifiers=build_static_player_modifiers(document),
    )

    assert cold_dot_per_second == pytest.approx(2_045.85)