from pathlib import Path

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.passive_data import PassiveTreeCatalog, generate_passive_tree_artifact


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
POB_ROOT = REPOSITORY_ROOT / "PathOfBuilding"
FIXTURE_PATH = POB_ROOT / "spec/TestBuilds/3.13/OccVortex.lua"


def _fixture_xml() -> str:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    return fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]


def test_passive_artifact_is_deterministic_and_versioned(tmp_path: Path) -> None:
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"

    generate_passive_tree_artifact(POB_ROOT, ("3_13", "3_29"), first)
    generate_passive_tree_artifact(POB_ROOT, ("3_13", "3_29"), second)

    assert first.read_bytes() == second.read_bytes()
    catalog = PassiveTreeCatalog.load(first)
    assert catalog.live_version == "3_29"
    assert len(catalog.nodes_by_version["3_13"]) == 2_706
    assert len(catalog.nodes_by_version["3_29"]) == 3_396
    assert catalog.require_node("3_13", 7388).stats == ("+10 to Intelligence",)
    assert len(catalog.source_hash) == 64


def test_occ_vortex_allocated_nodes_resolve_with_stats(tmp_path: Path) -> None:
    artifact = tmp_path / "passive_tree.json"
    generate_passive_tree_artifact(POB_ROOT, ("3_13", "3_29"), artifact)
    document = BuildDocument.from_xml(_fixture_xml())
    assert document.passive_spec is not None

    catalog = PassiveTreeCatalog.load(artifact)
    nodes = catalog.allocated_nodes(document.passive_spec)

    assert len(nodes) == 132
    assert nodes[0].identifier == 7388
    assert nodes[0].name == "Intelligence"
    statless_nodes = tuple(node for node in nodes if not node.stats)
    assert {node.identifier for node in statless_nodes} == {61419, 41263, 18378, 36634, 54447}
    assert all(
        node.is_jewel_socket or node.ascendancy_name is not None or node.class_start_index is not None
        for node in statless_nodes
    )
