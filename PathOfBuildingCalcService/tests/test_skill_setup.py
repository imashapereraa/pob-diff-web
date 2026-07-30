from pathlib import Path

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.skill_data import SkillCatalog
from pob_calc_service.skill_setup import select_active_skills


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "PathOfBuilding/spec/TestBuilds/3.13/OccVortex.lua"


def _fixture_document() -> BuildDocument:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
    return BuildDocument.from_xml(xml)


def test_occ_vortex_enabled_groups_resolve_active_skills_and_supports() -> None:
    skills = select_active_skills(_fixture_document(), SkillCatalog.load())

    assert len(skills) == 6
    vortex = skills[4]
    assert vortex.socket_group_index == 5
    assert vortex.skill.identifier == "FrostBoltNova"
    assert vortex.skill.name == "Vortex"
    assert vortex.level == 21
    assert vortex.supports["SupportControlledDestruction"].level == 20