import json
from pathlib import Path

import pytest

from pob_calc_service.skill_data import (
    SkillCatalog,
    generate_skill_data_artifact,
    generate_versioned_skill_data_artifact,
)


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
POB_ROOT = REPOSITORY_ROOT / "PathOfBuilding"
SKILL_SOURCE = POB_ROOT / "src/Data/Skills"


def test_skill_artifact_is_deterministic_and_loadable(tmp_path: Path) -> None:
    first_artifact = tmp_path / "first.json"
    second_artifact = tmp_path / "second.json"

    generate_skill_data_artifact(SKILL_SOURCE, first_artifact)
    generate_skill_data_artifact(SKILL_SOURCE, second_artifact)

    assert first_artifact.read_bytes() == second_artifact.read_bytes()
    payload = json.loads(first_artifact.read_text(encoding="utf-8"))
    catalog = SkillCatalog.load(first_artifact)
    vortex = catalog.require("Vortex")
    controlled_destruction = catalog.require("SupportControlledDestruction")

    assert len(payload["sourceFiles"]) == len(list(SKILL_SOURCE.glob("*.lua")))
    assert vortex.name == "Vortex"
    assert not vortex.support
    assert {"Spell", "Cold", "Area", "DamageOverTime"} <= vortex.skill_types
    assert vortex.level(20).values
    assert vortex.level_stats(20)
    assert controlled_destruction.name == "Controlled Destruction"
    assert controlled_destruction.support
    assert controlled_destruction.level(20).mana_multiplier == 40


def test_versioned_skill_artifact_is_deterministic_and_loadable(tmp_path: Path) -> None:
    first_artifact = tmp_path / "first.json"
    second_artifact = tmp_path / "second.json"
    sources = {"3_13": SKILL_SOURCE, "3_29": SKILL_SOURCE}

    generate_versioned_skill_data_artifact(sources, first_artifact, live_version="3_29")
    generate_versioned_skill_data_artifact(sources, second_artifact, live_version="3_29")

    assert first_artifact.read_bytes() == second_artifact.read_bytes()
    catalog = SkillCatalog.load(first_artifact)
    assert set(catalog.skills_by_version) == {"3_13", "3_29"}
    assert catalog.live_version == "3_29"