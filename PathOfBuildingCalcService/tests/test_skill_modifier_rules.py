from pathlib import Path

import pytest

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.modifiers import ModifierType
from pob_calc_service.skill_data import SkillCatalog
from pob_calc_service.skill_modifier_rules import build_skill_modifiers
from pob_calc_service.skill_setup import select_active_skills


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "PathOfBuilding/spec/TestBuilds/3.13/OccVortex.lua"


def test_occ_vortex_controlled_destruction_applies_spell_damage_rules() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    vortex = select_active_skills(BuildDocument.from_xml(xml), SkillCatalog.load())[4]

    modifiers = build_skill_modifiers(vortex)

    assert modifiers.flag("DotIsSpell")
    assert modifiers.sum(ModifierType.INCREASED, "SpellDamage") == pytest.approx(10)
    assert modifiers.more("Damage") == pytest.approx(1.39)


def test_occ_vortex_remaining_supports_preserve_damage_and_duration_scopes() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    vortex = select_active_skills(BuildDocument.from_xml(xml), SkillCatalog.load())[4]

    modifiers = build_skill_modifiers(vortex)

    assert modifiers.sum(ModifierType.INCREASED, "DamageOverTime") == pytest.approx(10)
    assert modifiers.sum(ModifierType.INCREASED, "SkillDuration") == pytest.approx(-1)
    assert modifiers.more("DamageOverTime") == pytest.approx(1.72)
    assert modifiers.more("ColdDamageOverTime") == pytest.approx(1.29)
    assert modifiers.more("AreaDamage") == pytest.approx(1.4)
    assert modifiers.more("AreaOfEffect") == pytest.approx(0.7)
    assert modifiers.more("DamageAgainstChilled") == pytest.approx(1.29)