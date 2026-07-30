from pathlib import Path

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.cluster_jewel_data import (
    ClusterJewelCatalog,
    generate_cluster_jewel_artifact,
)
from pob_calc_service.cluster_jewel_nodes import generate_cluster_jewel_nodes
from pob_calc_service.passive_data import PassiveTreeCatalog


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
POB_ROOT = REPOSITORY_ROOT / "PathOfBuilding"
FIXTURE_PATH = Path(__file__).with_name("fixtures") / "modern_cluster_build.xml"


def test_cluster_jewel_artifact_is_deterministic_and_source_backed(tmp_path: Path) -> None:
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"

    generate_cluster_jewel_artifact(POB_ROOT, first)
    generate_cluster_jewel_artifact(POB_ROOT, second)

    assert first.read_bytes() == second.read_bytes()
    catalog = ClusterJewelCatalog.load(first)
    assert catalog.require_template("Large Cluster Jewel").socket_indices == (4, 8, 6)
    assert catalog.notable_order("Endbringer") < catalog.notable_order("Empowered Envoy")
    assert len(catalog.source_hash) == 64


def test_modern_fixture_rebuilds_every_allocated_format_2_cluster_node() -> None:
    document = BuildDocument.from_xml(FIXTURE_PATH.read_text(encoding="utf-8"))
    passive_catalog = PassiveTreeCatalog.load()
    generated = generate_cluster_jewel_nodes(
        document,
        passive_catalog,
        ClusterJewelCatalog.load(),
    )
    assert document.passive_spec is not None
    static_ids = set(passive_catalog.nodes_by_version["3_29"])
    allocated_generated_ids = set(document.passive_spec.allocated_nodes) - static_ids

    assert len(allocated_generated_ids) == 27
    assert allocated_generated_ids <= generated.nodes.keys()
    assert generated.nodes[65875].name == "Empowered Envoy"
    assert generated.nodes[65552].stats == (
        "10% increased Damage while affected by a Herald",
        "+5 to Dexterity",
        "+3 to Strength",
    )
    assert generated.nodes[66832].stats[-1] == "Regenerate 0.15% of Life per Second"


def test_cluster_graph_recurses_from_large_through_medium_to_small() -> None:
    document = BuildDocument.from_xml(
        """<PathOfBuilding>
        <Build/>
        <Tree><Spec treeVersion="3_29" clusterHashFormatVersion="2">
          <Sockets>
            <Socket nodeId="7960" itemId="1"/>
            <Socket nodeId="9408" itemId="2"/>
            <Socket nodeId="2311" itemId="3"/>
          </Sockets>
        </Spec></Tree>
        <Items>
          <Item id="1">Rarity: RARE
Large
Large Cluster Jewel
Adds 8 Passive Skills
2 Added Passive Skills are Jewel Sockets
Added Small Passive Skills grant: 12% increased Chaos Damage</Item>
          <Item id="2">Rarity: RARE
Medium
Medium Cluster Jewel
Adds 4 Passive Skills
1 Added Passive Skill is a Jewel Socket
Added Small Passive Skills grant: 10% increased Damage</Item>
          <Item id="3">Rarity: RARE
Small
Small Cluster Jewel
Adds 2 Passive Skills
Added Small Passive Skills grant: 15% increased Armour</Item>
        </Items>
        </PathOfBuilding>"""
    )

    generated = generate_cluster_jewel_nodes(
        document,
        PassiveTreeCatalog.load(),
        ClusterJewelCatalog.load(),
    )

    assert generated.nodes[66560].stats == ("15% increased Armour",)
    assert generated.nodes[66564].stats == ("15% increased Armour",)
