from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Mapping

from .build_document import PassiveSpec
from .game_data import GameDataError
from .lua_data import parse_return_table


PASSIVE_TREE_SCHEMA_VERSION = 2


@dataclass(frozen=True, slots=True)
class MasteryEffect:
    identifier: int
    stats: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ExpansionJewel:
    size: int
    index: int
    proxy: int
    parent: int | None


@dataclass(frozen=True, slots=True)
class PassiveNode:
    identifier: int
    name: str
    stats: tuple[str, ...]
    ascendancy_name: str | None
    is_mastery: bool
    is_jewel_socket: bool
    class_start_index: int | None
    mastery_effects: tuple[MasteryEffect, ...]
    expansion_jewel: ExpansionJewel | None
    passive_skill_effect: float = 0


@dataclass(frozen=True, slots=True)
class PassiveTreeCatalog:
    nodes_by_version: Mapping[str, Mapping[int, PassiveNode]]
    live_version: str
    source_hash: str

    @classmethod
    def load(cls, path: Path | None = None) -> "PassiveTreeCatalog":
        if path is None:
            resource = resources.files("pob_calc_service").joinpath("data/passive_tree.json")
            with resource.open("r", encoding="utf-8") as artifact_file:
                payload = json.load(artifact_file)
        else:
            payload = json.loads(path.read_text(encoding="utf-8"))
        return cls.from_payload(payload)

    @classmethod
    def from_payload(cls, payload: object) -> "PassiveTreeCatalog":
        if not isinstance(payload, dict) or payload.get("schemaVersion") != PASSIVE_TREE_SCHEMA_VERSION:
            raise GameDataError("Unsupported passive-tree artifact schema.")
        raw_versions = payload.get("nodes")
        live_version = payload.get("liveVersion")
        source_hash = payload.get("sourceHash")
        if not isinstance(raw_versions, dict):
            raise GameDataError("The passive-tree artifact has no node data.")
        if not isinstance(live_version, str) or not isinstance(source_hash, str):
            raise GameDataError("The passive-tree artifact has invalid metadata.")

        nodes_by_version: dict[str, dict[int, PassiveNode]] = {}
        for version, raw_nodes in raw_versions.items():
            if not isinstance(version, str) or not isinstance(raw_nodes, dict):
                raise GameDataError("Invalid versioned passive-tree data.")
            nodes_by_version[version] = {
                _node_identifier(raw_identifier): _passive_node(raw_identifier, raw_node)
                for raw_identifier, raw_node in raw_nodes.items()
            }
        if live_version not in nodes_by_version:
            raise GameDataError("The live passive-tree version is missing.")
        return cls(
            nodes_by_version=nodes_by_version,
            live_version=live_version,
            source_hash=source_hash,
        )

    def require_node(self, version: str | None, identifier: int) -> PassiveNode:
        active_version = version or self.live_version
        try:
            return self.nodes_by_version[active_version][identifier]
        except KeyError as exc:
            raise GameDataError(
                f"Unknown passive node {identifier!r} for tree version {active_version!r}."
            ) from exc

    def require_unique_named_node(self, version: str | None, name: str) -> PassiveNode:
        active_version = version or self.live_version
        nodes = self.nodes_by_version.get(active_version)
        if nodes is None:
            raise GameDataError(f"Unknown passive tree version {active_version!r}.")
        matches = tuple(node for node in nodes.values() if node.name == name)
        if len(matches) != 1:
            raise GameDataError(
                f"Expected one passive named {name!r} for tree version {active_version!r}; "
                f"found {len(matches)}."
            )
        return matches[0]

    def allocated_nodes(
        self,
        spec: PassiveSpec,
        generated_nodes: Mapping[int, PassiveNode] | None = None,
    ) -> tuple[PassiveNode, ...]:
        active_version = spec.tree_version or self.live_version
        static_nodes = self.nodes_by_version.get(active_version)
        if static_nodes is None:
            raise GameDataError(f"Unknown passive tree version {active_version!r}.")
        generated = generated_nodes or {}
        nodes: list[PassiveNode] = []
        for identifier in spec.allocated_nodes:
            node = static_nodes.get(identifier) or generated.get(identifier)
            if node is None:
                raise GameDataError(
                    f"Unknown passive node {identifier!r} for tree version {active_version!r}."
                )
            nodes.append(node)
        return tuple(nodes)


def generate_passive_tree_artifact(
    pob_source: Path,
    versions: tuple[str, ...],
    destination: Path,
) -> None:
    if not versions:
        raise GameDataError("At least one tree version is required.")
    source_hasher = hashlib.sha256()
    source_files: list[dict[str, str]] = []
    nodes_by_version: dict[str, dict[str, object]] = {}

    for version in versions:
        tree_path = pob_source / "src/TreeData" / version / "tree.lua"
        tree_bytes = tree_path.read_bytes()
        _add_source_hash(source_hasher, source_files, tree_path, tree_bytes, pob_source)
        tree = parse_return_table(tree_bytes.decode("utf-8"))
        raw_nodes = tree.get("nodes") if isinstance(tree, dict) else None
        if not isinstance(raw_nodes, dict):
            raise GameDataError(f"Tree version {version!r} has no passive node data.")
        version_nodes: dict[str, object] = {}
        for raw_identifier, raw_node in raw_nodes.items():
            if raw_identifier == "root":
                continue
            identifier = _node_identifier(raw_identifier)
            node = _passive_node(raw_identifier, raw_node)
            version_nodes[str(identifier)] = _node_payload(node)
        nodes_by_version[version] = version_nodes

    payload = {
        "schemaVersion": PASSIVE_TREE_SCHEMA_VERSION,
        "liveVersion": versions[-1],
        "sourceHash": source_hasher.hexdigest(),
        "sourceFiles": source_files,
        "nodes": nodes_by_version,
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _passive_node(raw_identifier: object, raw_node: object) -> PassiveNode:
    identifier = _node_identifier(raw_identifier)
    if not isinstance(raw_node, dict) or not isinstance(raw_node.get("name"), str):
        raise GameDataError(f"Invalid passive node {identifier!r}.")
    return PassiveNode(
        identifier=identifier,
        name=raw_node["name"],
        stats=_string_tuple(raw_node.get("stats", []), "passive node stats"),
        ascendancy_name=_optional_string(raw_node.get("ascendancyName")),
        is_mastery=_optional_bool(raw_node.get("isMastery")),
        is_jewel_socket=_optional_bool(raw_node.get("isJewelSocket")),
        class_start_index=_optional_int(raw_node.get("classStartIndex")),
        mastery_effects=_mastery_effects(raw_node.get("masteryEffects", [])),
        expansion_jewel=_expansion_jewel(raw_node.get("expansionJewel")),
    )


def _node_payload(node: PassiveNode) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": node.name,
        "stats": list(node.stats),
    }
    if node.ascendancy_name is not None:
        payload["ascendancyName"] = node.ascendancy_name
    if node.is_mastery:
        payload["isMastery"] = True
    if node.is_jewel_socket:
        payload["isJewelSocket"] = True
    if node.class_start_index is not None:
        payload["classStartIndex"] = node.class_start_index
    if node.mastery_effects:
        payload["masteryEffects"] = [
            {"effect": effect.identifier, "stats": list(effect.stats)}
            for effect in node.mastery_effects
        ]
    if node.expansion_jewel is not None:
        payload["expansionJewel"] = {
            "size": node.expansion_jewel.size,
            "index": node.expansion_jewel.index,
            "proxy": node.expansion_jewel.proxy,
            **(
                {"parent": node.expansion_jewel.parent}
                if node.expansion_jewel.parent is not None
                else {}
            ),
        }
    return payload


def _mastery_effects(value: object) -> tuple[MasteryEffect, ...]:
    if value == [] or value is None:
        return ()
    if not isinstance(value, list):
        raise GameDataError("Expected a passive mastery-effect list.")
    effects: list[MasteryEffect] = []
    for raw_effect in value:
        if not isinstance(raw_effect, dict):
            raise GameDataError("Invalid passive mastery effect.")
        identifier = raw_effect.get("effect")
        if not isinstance(identifier, int) or isinstance(identifier, bool):
            raise GameDataError("A passive mastery effect needs an integer identifier.")
        effects.append(
            MasteryEffect(
                identifier=identifier,
                stats=_string_tuple(raw_effect.get("stats", []), "mastery-effect stats"),
            )
        )
    return tuple(effects)


def _expansion_jewel(value: object) -> ExpansionJewel | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise GameDataError("Invalid passive expansion-jewel metadata.")
    size = _optional_int(value.get("size"))
    index = _optional_int(value.get("index"))
    proxy = _optional_identifier(value.get("proxy"))
    parent = _optional_identifier(value.get("parent"))
    if size is None or index is None or proxy is None:
        raise GameDataError("Passive expansion-jewel metadata is incomplete.")
    return ExpansionJewel(size=size, index=index, proxy=proxy, parent=parent)


def _node_identifier(value: object) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    raise GameDataError(f"Invalid passive node identifier {value!r}.")


def _string_tuple(value: object, description: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise GameDataError(f"Expected a list of {description}.")
    return tuple(value)


def _optional_string(value: object) -> str | None:
    if value is None or isinstance(value, str):
        return value
    raise GameDataError("Expected an optional passive-node string.")


def _optional_bool(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    raise GameDataError("Expected an optional passive-node boolean.")


def _optional_int(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    raise GameDataError("Expected an optional passive-node integer.")


def _optional_identifier(value: object) -> int | None:
    if value is None:
        return None
    return _node_identifier(value)


def _add_source_hash(
    hasher: object,
    source_files: list[dict[str, str]],
    path: Path,
    content: bytes,
    root: Path,
) -> None:
    relative_path = path.relative_to(root).as_posix()
    digest = hashlib.sha256(content).hexdigest()
    if not isinstance(hasher, type(hashlib.sha256())):
        raise TypeError("Expected a SHA-256 hasher.")
    hasher.update(relative_path.encode("utf-8"))
    hasher.update(b"\0")
    hasher.update(content)
    source_files.append({"path": relative_path, "sha256": digest})
