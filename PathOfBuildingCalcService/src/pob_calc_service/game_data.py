from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Mapping

from .lua_data import JsonValue, parse_named_table_assignments


ITEM_BASE_SCHEMA_VERSION = 2


class GameDataError(ValueError):
    """Raised when generated game data is missing or malformed."""


@dataclass(frozen=True, slots=True)
class ItemBase:
    name: str
    item_type: str
    sub_type: str | None
    socket_limit: int | None
    tags: frozenset[str]
    implicit: str | None
    flask_buffs: tuple[str, ...]
    armour: Mapping[str, float]
    weapon: Mapping[str, float]
    requirements: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class ItemBaseCatalog:
    bases_by_version: Mapping[str, Mapping[str, ItemBase]]
    live_version: str
    source_hash: str

    @property
    def bases(self) -> Mapping[str, ItemBase]:
        return self.bases_by_version[self.live_version]

    @classmethod
    def load(cls, path: Path | None = None) -> "ItemBaseCatalog":
        if path is None:
            resource = resources.files("pob_calc_service").joinpath("data/item_bases.json")
            with resource.open("r", encoding="utf-8") as artifact_file:
                payload = json.load(artifact_file)
        else:
            payload = json.loads(path.read_text(encoding="utf-8"))
        return cls.from_payload(payload)

    @classmethod
    def from_payload(cls, payload: object) -> "ItemBaseCatalog":
        if not isinstance(payload, dict) or payload.get("schemaVersion") != ITEM_BASE_SCHEMA_VERSION:
            raise GameDataError("Unsupported item-base artifact schema.")
        raw_versions = payload.get("itemBasesByVersion")
        live_version = payload.get("liveVersion")
        source_hash = payload.get("sourceHash")
        if not isinstance(raw_versions, dict):
            raise GameDataError("The item-base artifact is incomplete.")
        if not isinstance(live_version, str) or not isinstance(source_hash, str):
            raise GameDataError("The item-base artifact has invalid metadata.")

        bases_by_version: dict[str, dict[str, ItemBase]] = {}
        for version, raw_bases in raw_versions.items():
            if not isinstance(version, str) or not isinstance(raw_bases, dict):
                raise GameDataError("Invalid versioned item-base data.")
            bases_by_version[version] = {
                name: _item_base(name, definition)
                for name, definition in raw_bases.items()
            }
        if live_version not in bases_by_version:
            raise GameDataError("The live item-base version is missing.")
        return cls(
            bases_by_version=bases_by_version,
            live_version=live_version,
            source_hash=source_hash,
        )

    def bases_for_version(self, version: str | None) -> Mapping[str, ItemBase]:
        active_version = version or self.live_version
        try:
            return self.bases_by_version[active_version]
        except KeyError as exc:
            raise GameDataError(f"Unknown item-base version {active_version!r}.") from exc

    def require(self, name: str, version: str | None = None) -> ItemBase:
        try:
            return self.bases_for_version(version)[name]
        except KeyError as exc:
            raise GameDataError(f"Unknown item base {name!r}.") from exc


def generate_item_base_artifact(
    source_directory: Path,
    destination: Path,
    *,
    version: str = "3_29",
) -> None:
    generate_versioned_item_base_artifact(
        {version: source_directory},
        destination,
        live_version=version,
    )


def generate_versioned_item_base_artifact(
    source_directories: Mapping[str, Path],
    destination: Path,
    *,
    live_version: str,
) -> None:
    if not source_directories:
        raise GameDataError("At least one item-base version is required.")
    if live_version not in source_directories:
        raise GameDataError("The live item-base version needs a source directory.")

    item_bases_by_version: dict[str, dict[str, JsonValue]] = {}
    source_digests: list[dict[str, str]] = []
    source_hasher = hashlib.sha256()
    for version in sorted(source_directories):
        source_directory = source_directories[version]
        source_files = sorted(source_directory.glob("*.lua"), key=lambda path: path.name)
        if not source_files:
            raise GameDataError(f"No item-base data files found in {source_directory}.")

        item_bases: dict[str, JsonValue] = {}
        for source_file in source_files:
            source_bytes = source_file.read_bytes()
            source_digest = hashlib.sha256(source_bytes).hexdigest()
            source_hasher.update(version.encode("utf-8"))
            source_hasher.update(b"\0")
            source_hasher.update(source_file.name.encode("utf-8"))
            source_hasher.update(b"\0")
            source_hasher.update(source_bytes)
            source_digests.append(
                {"path": f"{version}/{source_file.name}", "sha256": source_digest}
            )

            parsed = parse_named_table_assignments(source_bytes.decode("utf-8"), "itemBases")
            duplicates = item_bases.keys() & parsed.keys()
            if duplicates:
                duplicate = sorted(duplicates)[0]
                raise GameDataError(
                    f"Duplicate item base {duplicate!r} across {version!r} source files."
                )
            item_bases.update(parsed)
        item_bases_by_version[version] = item_bases

    payload = {
        "schemaVersion": ITEM_BASE_SCHEMA_VERSION,
        "liveVersion": live_version,
        "sourceHash": source_hasher.hexdigest(),
        "sourceFiles": source_digests,
        "itemBasesByVersion": item_bases_by_version,
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _item_base(name: str, raw_definition: object) -> ItemBase:
    if not isinstance(raw_definition, dict) or not isinstance(raw_definition.get("type"), str):
        raise GameDataError(f"Invalid item-base definition for {name!r}.")
    return ItemBase(
        name=name,
        item_type=raw_definition["type"],
        sub_type=_optional_string(raw_definition.get("subType")),
        socket_limit=_optional_int(raw_definition.get("socketLimit")),
        tags=frozenset(_truthy_keys(raw_definition.get("tags"))),
        implicit=_optional_string(raw_definition.get("implicit")),
        flask_buffs=_flask_buffs(raw_definition.get("flask")),
        armour=_armour_mapping(raw_definition.get("armour")),
        weapon=_number_mapping(raw_definition.get("weapon")),
        requirements=_int_mapping(raw_definition.get("req")),
    )


def _truthy_keys(value: object) -> tuple[str, ...]:
    if value is None or value == []:
        return ()
    if not isinstance(value, dict):
        raise GameDataError("Expected a keyed data table.")
    return tuple(key for key, enabled in value.items() if enabled is True)


def _armour_mapping(value: object) -> dict[str, float]:
    armour = _number_mapping(value)
    for defence_name in ("Armour", "Evasion", "EnergyShield", "Ward"):
        legacy_key = f"{defence_name}Base"
        legacy_value = armour.pop(legacy_key, None)
        if legacy_value is not None:
            armour.setdefault(f"{defence_name}BaseMin", legacy_value)
            armour.setdefault(f"{defence_name}BaseMax", legacy_value)
    return armour


def _flask_buffs(value: object) -> tuple[str, ...]:
    if value is None or value == []:
        return ()
    if not isinstance(value, dict):
        raise GameDataError("Expected flask data to be a keyed table.")
    buffs = value.get("buff", [])
    if buffs == []:
        return ()
    if not isinstance(buffs, list) or not all(isinstance(buff, str) for buff in buffs):
        raise GameDataError("Expected flask buffs to be a string list.")
    return tuple(buffs)


def _number_mapping(value: object) -> dict[str, float]:
    if value is None or value == []:
        return {}
    if not isinstance(value, dict):
        raise GameDataError("Expected a numeric data table.")
    if not all(isinstance(number, (int, float)) and not isinstance(number, bool) for number in value.values()):
        raise GameDataError("Expected numeric data-table values.")
    return {key: float(number) for key, number in value.items()}


def _int_mapping(value: object) -> dict[str, int]:
    return {key: int(number) for key, number in _number_mapping(value).items()}


def _optional_string(value: object) -> str | None:
    if value is None or isinstance(value, str):
        return value
    raise GameDataError("Expected an optional string value.")


def _optional_int(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    raise GameDataError("Expected an optional integer value.")
