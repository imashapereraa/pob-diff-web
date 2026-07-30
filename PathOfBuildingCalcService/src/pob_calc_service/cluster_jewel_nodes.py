from __future__ import annotations

from dataclasses import dataclass

from .build_document import BuildDocument
from .build_modifiers import parse_socketed_jewels
from .cluster_jewel_data import ClusterJewelCatalog, ClusterJewelTemplate
from .game_data import GameDataError
from .item_parser import ClusterJewelItemData, ParsedItem
from .passive_data import ExpansionJewel, PassiveNode, PassiveTreeCatalog


_CLUSTER_SIGNAL = 0x10000


@dataclass(frozen=True, slots=True)
class GeneratedClusterNodes:
    nodes: dict[int, PassiveNode]
    cluster_socket_ids: frozenset[int]


def generate_cluster_jewel_nodes(
    document: BuildDocument,
    passive_catalog: PassiveTreeCatalog,
    cluster_catalog: ClusterJewelCatalog,
) -> GeneratedClusterNodes:
    spec = document.passive_spec
    if spec is None:
        return GeneratedClusterNodes({}, frozenset())
    parsed_jewels = parse_socketed_jewels(document)
    cluster_jewels = {
        socket_id: item
        for socket_id, item in parsed_jewels.items()
        if item.cluster_jewel is not None
    }
    if not cluster_jewels:
        return GeneratedClusterNodes({}, frozenset())
    if spec.cluster_hash_format_version != 2:
        raise GameDataError(
            f"Unsupported cluster-jewel hash format {spec.cluster_hash_format_version!r}."
        )

    version = spec.tree_version
    children: dict[int, list[int]] = {}
    roots: list[int] = []
    for socket_id in cluster_jewels:
        socket = passive_catalog.require_node(version, socket_id)
        expansion = _require_expansion(socket)
        if expansion.parent is None:
            roots.append(socket_id)
        else:
            children.setdefault(expansion.parent, []).append(socket_id)

    generated: dict[int, PassiveNode] = {}
    visited: set[int] = set()

    def build(socket_id: int, parent_graph_id: int) -> None:
        socket = passive_catalog.require_node(version, socket_id)
        expansion = _require_expansion(socket)
        item = cluster_jewels[socket_id]
        item_data = item.cluster_jewel
        if item_data is None:
            raise GameDataError(f"Socket {socket_id} does not contain a cluster jewel.")
        template = cluster_catalog.require_template(item.base_type)
        if expansion.size != template.size_index:
            raise GameDataError(
                f"Cluster jewel {item.base_type!r} does not fit passive socket {socket_id}."
            )
        graph_id = _graph_id(parent_graph_id, expansion)
        graph_nodes, active_child_indices = _build_graph_nodes(
            graph_id,
            item,
            item_data,
            template,
            passive_catalog,
            cluster_catalog,
            version,
        )
        for node in graph_nodes:
            if node.identifier in generated:
                raise GameDataError(f"Duplicate generated cluster node {node.identifier}.")
            generated[node.identifier] = node
        visited.add(socket_id)
        for child_socket_id in children.get(socket_id, ()):
            child = passive_catalog.require_node(version, child_socket_id)
            child_expansion = _require_expansion(child)
            if child_expansion.index in active_child_indices:
                build(child_socket_id, graph_id)

    for root in roots:
        build(root, _CLUSTER_SIGNAL)
    unreachable = set(cluster_jewels) - visited
    if unreachable:
        identifiers = ", ".join(str(identifier) for identifier in sorted(unreachable))
        raise GameDataError(f"Cluster jewels are not connected to generated sockets: {identifiers}.")
    return GeneratedClusterNodes(generated, frozenset(cluster_jewels))


def _build_graph_nodes(
    graph_id: int,
    item: ParsedItem,
    item_data: ClusterJewelItemData,
    template: ClusterJewelTemplate,
    passive_catalog: PassiveTreeCatalog,
    cluster_catalog: ClusterJewelCatalog,
    version: str | None,
) -> tuple[tuple[PassiveNode, ...], frozenset[int]]:
    node_base = graph_id + (template.size_index << 4)
    node_count = min(max(item_data.node_count, template.minimum_nodes), template.maximum_nodes)
    socket_indices, active_child_indices = _socket_indices(template, item_data.socket_count)
    occupied = set(socket_indices)

    notable_names = tuple(
        sorted(item_data.notables, key=cluster_catalog.notable_order)
    )
    notable_indices: list[int] = []
    for index in template.notable_indices:
        if len(notable_indices) == len(notable_names):
            break
        adjusted = (
            _adjust_medium_notable_index(
                index,
                node_count,
                item_data.socket_count,
                len(notable_names),
            )
            if template.size == "Medium"
            else index
        )
        if adjusted not in occupied:
            notable_indices.append(adjusted)
            occupied.add(adjusted)

    small_count = node_count - item_data.socket_count - len(notable_names)
    if small_count < 0:
        raise GameDataError(f"Cluster jewel {item.name!r} has more special nodes than total nodes.")
    small_indices: list[int] = []
    for index in template.small_indices:
        if len(small_indices) == small_count:
            break
        adjusted = (
            _adjust_medium_small_index(index, node_count)
            if template.size == "Medium"
            else index
        )
        if adjusted not in occupied:
            small_indices.append(adjusted)
            occupied.add(adjusted)
    if len(notable_indices) != len(notable_names) or len(small_indices) != small_count:
        raise GameDataError(f"Cluster jewel {item.name!r} cannot fit its declared passive nodes.")

    nodes: list[PassiveNode] = []
    for name, index in zip(notable_names, notable_indices, strict=True):
        base_node = passive_catalog.require_unique_named_node(version, name)
        nodes.append(
            PassiveNode(
                identifier=node_base + index,
                name=base_node.name,
                stats=base_node.stats,
                ascendancy_name=None,
                is_mastery=False,
                is_jewel_socket=False,
                class_start_index=None,
                mastery_effects=(),
                expansion_jewel=None,
            )
        )
    small_stats = (*item_data.small_passive_stats, *item_data.added_small_passive_stats)
    for index in small_indices:
        nodes.append(
            PassiveNode(
                identifier=node_base + index,
                name=f"{template.size} Cluster Jewel Small Passive",
                stats=small_stats,
                ascendancy_name=None,
                is_mastery=False,
                is_jewel_socket=False,
                class_start_index=None,
                mastery_effects=(),
                expansion_jewel=None,
                passive_skill_effect=item_data.increased_effect,
            )
        )
    return tuple(nodes), active_child_indices


def _socket_indices(
    template: ClusterJewelTemplate,
    socket_count: int,
) -> tuple[tuple[int, ...], frozenset[int]]:
    if socket_count < 0:
        raise GameDataError("Cluster-jewel socket count cannot be negative.")
    if template.size == "Large" and socket_count == 1:
        return (6,), frozenset({1})
    if socket_count > len(template.socket_indices):
        raise GameDataError(f"Too many sockets for a {template.size} Cluster Jewel.")
    child_indices = (0, 2, 1)
    return (
        template.socket_indices[:socket_count],
        frozenset(child_indices[:socket_count]),
    )


def _adjust_medium_notable_index(
    index: int,
    node_count: int,
    socket_count: int,
    notable_count: int,
) -> int:
    if socket_count == 0 and notable_count == 2:
        return {6: 4, 10: 8}.get(index, index)
    if node_count == 4:
        return {10: 9, 2: 3}.get(index, index)
    return index


def _adjust_medium_small_index(index: int, node_count: int) -> int:
    if node_count == 5 and index == 4:
        return 3
    if node_count == 4:
        return {8: 9, 4: 3}.get(index, index)
    return index


def _graph_id(parent_graph_id: int, expansion: ExpansionJewel) -> int:
    if expansion.size == 2:
        return parent_graph_id + (expansion.index << 6)
    if expansion.size == 1:
        return parent_graph_id + (expansion.index << 9)
    return parent_graph_id


def _require_expansion(node: PassiveNode) -> ExpansionJewel:
    if node.expansion_jewel is None:
        raise GameDataError(f"Passive socket {node.identifier} has no expansion-jewel metadata.")
    return node.expansion_jewel
