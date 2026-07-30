from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Mapping

from .game_data import GameDataError
from .lua_data import parse_return_table


CLUSTER_JEWEL_SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class ClusterJewelTemplate:
    size: str
    size_index: int
    minimum_nodes: int
    maximum_nodes: int
    small_indices: tuple[int, ...]
    notable_indices: tuple[int, ...]
    socket_indices: tuple[int, ...]
    total_indices: int


@dataclass(frozen=True, slots=True)
class ClusterJewelCatalog:
    templates: Mapping[str, ClusterJewelTemplate]
    notable_sort_order: Mapping[str, int]
    source_hash: str

    @classmethod
    def load(cls, path: Path | None = None) -> "ClusterJewelCatalog":
        if path is None:
            resource = resources.files("pob_calc_service").joinpath("data/cluster_jewels.json")
            with resource.open("r", encoding="utf-8") as artifact_file:
                payload = json.load(artifact_file)
        else:
            payload = json.loads(path.read_text(encoding="utf-8"))
        return cls.from_payload(payload)

    @classmethod
    def from_payload(cls, payload: object) -> "ClusterJewelCatalog":
        if not isinstance(payload, dict) or payload.get("schemaVersion") != CLUSTER_JEWEL_SCHEMA_VERSION:
            raise GameDataError("Unsupported cluster-jewel artifact schema.")
        raw_templates = payload.get("templates")
        raw_sort_order = payload.get("notableSortOrder")
        source_hash = payload.get("sourceHash")
        if not isinstance(raw_templates, dict) or not isinstance(raw_sort_order, dict):
            raise GameDataError("The cluster-jewel artifact is missing data.")
        if not isinstance(source_hash, str):
            raise GameDataError("The cluster-jewel artifact has invalid metadata.")
        templates = {
            base_type: _template(base_type, raw_template)
            for base_type, raw_template in raw_templates.items()
        }
        notable_sort_order = {
            name: _required_int(order, "cluster-jewel notable sort order")
            for name, order in raw_sort_order.items()
            if isinstance(name, str)
        }
        if len(notable_sort_order) != len(raw_sort_order):
            raise GameDataError("Invalid cluster-jewel notable name.")
        return cls(templates, notable_sort_order, source_hash)

    def require_template(self, base_type: str | None) -> ClusterJewelTemplate:
        try:
            return self.templates[base_type or ""]
        except KeyError as exc:
            raise GameDataError(f"Unknown cluster-jewel base type {base_type!r}.") from exc

    def notable_order(self, name: str) -> int:
        try:
            return self.notable_sort_order[name]
        except KeyError as exc:
            raise GameDataError(f"Unknown cluster-jewel notable {name!r}.") from exc


def generate_cluster_jewel_artifact(pob_source: Path, destination: Path) -> None:
    source_path = pob_source / "src/Data/ClusterJewels.lua"
    source_bytes = source_path.read_bytes()
    raw = parse_return_table(source_bytes.decode("utf-8"))
    if not isinstance(raw, dict):
        raise GameDataError("ClusterJewels.lua did not return a table.")
    raw_jewels = raw.get("jewels")
    raw_sort_order = raw.get("notableSortOrder")
    if not isinstance(raw_jewels, dict) or not isinstance(raw_sort_order, dict):
        raise GameDataError("ClusterJewels.lua is missing templates or notable ordering.")
    templates = {
        base_type: _template_payload(_template(base_type, raw_template))
        for base_type, raw_template in raw_jewels.items()
    }
    sort_order = {
        name: _required_int(order, "cluster-jewel notable sort order")
        for name, order in raw_sort_order.items()
        if isinstance(name, str)
    }
    if len(sort_order) != len(raw_sort_order):
        raise GameDataError("Invalid cluster-jewel notable name.")
    payload = {
        "schemaVersion": CLUSTER_JEWEL_SCHEMA_VERSION,
        "sourceHash": hashlib.sha256(source_bytes).hexdigest(),
        "sourceFile": "src/Data/ClusterJewels.lua",
        "templates": templates,
        "notableSortOrder": sort_order,
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _template(base_type: object, value: object) -> ClusterJewelTemplate:
    if not isinstance(base_type, str) or not isinstance(value, dict):
        raise GameDataError("Invalid cluster-jewel template.")
    size = value.get("size")
    if not isinstance(size, str):
        raise GameDataError(f"Cluster-jewel template {base_type!r} has no size.")
    return ClusterJewelTemplate(
        size=size,
        size_index=_required_int(value.get("sizeIndex"), "cluster-jewel size index"),
        minimum_nodes=_required_int(value.get("minNodes"), "cluster-jewel minimum nodes"),
        maximum_nodes=_required_int(value.get("maxNodes"), "cluster-jewel maximum nodes"),
        small_indices=_integer_tuple(
            value.get("smallIndices", value.get("smallIndicies")),
            "cluster-jewel small indices",
        ),
        notable_indices=_integer_tuple(
            value.get("notableIndices", value.get("notableIndicies")),
            "cluster-jewel notable indices",
        ),
        socket_indices=_integer_tuple(
            value.get("socketIndices", value.get("socketIndicies")),
            "cluster-jewel socket indices",
        ),
        total_indices=_required_int(
            value.get("totalIndices", value.get("totalIndicies")),
            "cluster-jewel total indices",
        ),
    )


def _template_payload(template: ClusterJewelTemplate) -> dict[str, object]:
    return {
        "size": template.size,
        "sizeIndex": template.size_index,
        "minNodes": template.minimum_nodes,
        "maxNodes": template.maximum_nodes,
        "smallIndices": list(template.small_indices),
        "notableIndices": list(template.notable_indices),
        "socketIndices": list(template.socket_indices),
        "totalIndices": template.total_indices,
    }


def _integer_tuple(value: object, description: str) -> tuple[int, ...]:
    if not isinstance(value, list):
        raise GameDataError(f"Expected a list of {description}.")
    return tuple(_required_int(item, description) for item in value)


def _required_int(value: object, description: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise GameDataError(f"Expected an integer {description}.")
    return value
