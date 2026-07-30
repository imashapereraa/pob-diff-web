from pob_calc_service.passive_data import PassiveTreeCatalog
from pob_calc_service.cluster_jewel_data import ClusterJewelCatalog


def test_packaged_passive_catalog_is_available_without_pob_source() -> None:
    catalog = PassiveTreeCatalog.load()

    assert catalog.live_version == "3_29"
    assert set(catalog.nodes_by_version) == {"3_13", "3_29"}
    assert catalog.require_node("3_13", 7388).stats == ("+10 to Intelligence",)
    assert catalog.require_node("3_29", 44298).is_mastery
    assert len(catalog.require_node("3_29", 44298).mastery_effects) > 0
    assert len(catalog.source_hash) == 64


def test_packaged_cluster_jewel_catalog_is_available_without_pob_source() -> None:
    catalog = ClusterJewelCatalog.load()

    assert set(catalog.templates) == {
        "Small Cluster Jewel",
        "Medium Cluster Jewel",
        "Large Cluster Jewel",
    }
    assert catalog.notable_order("Endbringer") < catalog.notable_order("Empowered Envoy")
    assert len(catalog.source_hash) == 64
