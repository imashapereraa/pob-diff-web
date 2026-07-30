import asyncio
import math
from pathlib import Path

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.calculation_setup import build_static_player_modifiers
from pob_calc_service.engine import PythonEngine
from pob_calc_service.lua_data import JsonValue, parse_dotted_table_assignment
from pob_calc_service.skill_data import SkillCatalog
from pob_calc_service.skill_setup import select_active_skills
from pob_calc_service.skill_stat_rules import evaluate_skill_stat_properties
from pob_calc_service.skill_values import interpolate_skill_stats


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "PathOfBuilding/spec/TestBuilds/3.13/OccVortex.lua"


def _fixture_xml_and_output() -> tuple[str, dict[str, JsonValue]]:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    xml, output_source = fixture.split("xml = [[", maxsplit=1)[1].split(
        "]],\n    output",
        maxsplit=1,
    )
    output = parse_dotted_table_assignment(f"output{output_source}", "output")
    assert isinstance(output, dict)
    return xml, output


def _values_match(actual: object, expected: JsonValue) -> bool:
    if (
        isinstance(actual, (int, float))
        and not isinstance(actual, bool)
        and isinstance(expected, (int, float))
        and not isinstance(expected, bool)
    ):
        return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
    return actual == expected


def test_occ_vortex_service_fields_are_audited_against_lua_output() -> None:
    xml, oracle = _fixture_xml_and_output()
    result = asyncio.run(PythonEngine().calculate(xml, request_id="parity-audit"))
    player = result["skills"][0]["player"]

    assert player.keys() <= oracle.keys()
    mismatches = {
        key: (actual, oracle[key])
        for key, actual in player.items()
        if not _values_match(actual, oracle[key])
    }

    assert len(player) == 30
    assert mismatches == {}


def test_occ_vortex_generated_skill_stat_base_damage_matches_lua_output() -> None:
    xml, oracle = _fixture_xml_and_output()
    document = BuildDocument.from_xml(xml)
    vortex = next(
        skill
        for skill in select_active_skills(document, SkillCatalog.load())
        if skill.socket_group_index == document.metadata.main_socket_group
    )
    stats = interpolate_skill_stats(
        vortex,
        modifiers=build_static_player_modifiers(document),
    )

    properties = evaluate_skill_stat_properties(
        stats,
        skill_types=vortex.skill.skill_types,
    )

    assert properties["ColdMin"] == oracle["ColdMinBase"]
    assert properties["ColdMax"] == oracle["ColdMaxBase"]