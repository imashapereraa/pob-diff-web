from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Mapping

from .game_data import GameDataError
from .lua_data import parse_dotted_table_assignment, parse_return_table


CHARACTER_DATA_SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class ClassBase:
    name: str
    strength: int
    dexterity: int
    intelligence: int
    ascendancies: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CharacterConstants:
    life_per_level: int
    mana_per_level: int
    mana_regeneration_rate_per_minute_percent: int
    base_evasion: int
    accuracy_per_level: int


@dataclass(frozen=True, slots=True)
class CharacterDataCatalog:
    classes_by_version: Mapping[str, Mapping[str, ClassBase]]
    constants: CharacterConstants
    live_version: str
    source_hash: str

    @classmethod
    def load(cls, path: Path | None = None) -> "CharacterDataCatalog":
        if path is None:
            resource = resources.files("pob_calc_service").joinpath("data/character_data.json")
            with resource.open("r", encoding="utf-8") as artifact_file:
                payload = json.load(artifact_file)
        else:
            payload = json.loads(path.read_text(encoding="utf-8"))
        return cls.from_payload(payload)

    @classmethod
    def from_payload(cls, payload: object) -> "CharacterDataCatalog":
        if not isinstance(payload, dict) or payload.get("schemaVersion") != CHARACTER_DATA_SCHEMA_VERSION:
            raise GameDataError("Unsupported character-data artifact schema.")
        raw_versions = payload.get("classes")
        raw_constants = payload.get("constants")
        live_version = payload.get("liveVersion")
        source_hash = payload.get("sourceHash")
        if not isinstance(raw_versions, dict) or not isinstance(raw_constants, dict):
            raise GameDataError("The character-data artifact is incomplete.")
        if not isinstance(live_version, str) or not isinstance(source_hash, str):
            raise GameDataError("The character-data artifact has invalid metadata.")

        classes_by_version: dict[str, dict[str, ClassBase]] = {}
        for version, raw_classes in raw_versions.items():
            if not isinstance(version, str) or not isinstance(raw_classes, list):
                raise GameDataError("Invalid versioned class data.")
            classes = [_class_base(raw_class) for raw_class in raw_classes]
            classes_by_version[version] = {class_base.name: class_base for class_base in classes}

        return cls(
            classes_by_version=classes_by_version,
            constants=CharacterConstants(
                life_per_level=_required_int(raw_constants, "life_per_level"),
                mana_per_level=_required_int(raw_constants, "mana_per_level"),
                mana_regeneration_rate_per_minute_percent=_required_int(
                    raw_constants,
                    "mana_regeneration_rate_per_minute_%",
                ),
                base_evasion=_required_int(raw_constants, "base_evasion_rating"),
                accuracy_per_level=_required_int(raw_constants, "accuracy_rating_per_level"),
            ),
            live_version=live_version,
            source_hash=source_hash,
        )

    def require_class(self, version: str | None, class_name: str) -> ClassBase:
        active_version = version or self.live_version
        try:
            return self.classes_by_version[active_version][class_name]
        except KeyError as exc:
            raise GameDataError(f"Unknown class {class_name!r} for tree version {active_version!r}.") from exc


def generate_character_data_artifact(
    pob_source: Path,
    versions: tuple[str, ...],
    destination: Path,
) -> None:
    if not versions:
        raise GameDataError("At least one tree version is required.")
    source_hasher = hashlib.sha256()
    source_files: list[dict[str, str]] = []
    classes_by_version: dict[str, object] = {}

    for version in versions:
        tree_path = pob_source / "src/TreeData" / version / "tree.lua"
        tree_bytes = tree_path.read_bytes()
        _add_source_hash(source_hasher, source_files, tree_path, tree_bytes, pob_source)
        tree = parse_return_table(tree_bytes.decode("utf-8"))
        if not isinstance(tree, dict) or not isinstance(tree.get("classes"), list):
            raise GameDataError(f"Tree version {version!r} has no class data.")
        classes_by_version[version] = tree["classes"]

    misc_path = pob_source / "src/Data/Misc.lua"
    misc_bytes = misc_path.read_bytes()
    _add_source_hash(source_hasher, source_files, misc_path, misc_bytes, pob_source)
    constants = parse_dotted_table_assignment(misc_bytes.decode("utf-8"), "data", "characterConstants")
    if not isinstance(constants, dict):
        raise GameDataError("Character constants must be a keyed table.")

    payload = {
        "schemaVersion": CHARACTER_DATA_SCHEMA_VERSION,
        "liveVersion": versions[-1],
        "sourceHash": source_hasher.hexdigest(),
        "sourceFiles": source_files,
        "constants": constants,
        "classes": classes_by_version,
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True) + "\n",
        encoding="utf-8",
    )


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


def _class_base(raw_class: object) -> ClassBase:
    if not isinstance(raw_class, dict) or not isinstance(raw_class.get("name"), str):
        raise GameDataError("Invalid class definition.")
    raw_ascendancies = raw_class.get("ascendancies", [])
    if not isinstance(raw_ascendancies, list):
        raise GameDataError("Invalid class ascendancy definitions.")
    ascendancies = tuple(
        ascendancy["id"]
        for ascendancy in raw_ascendancies
        if isinstance(ascendancy, dict) and isinstance(ascendancy.get("id"), str)
    )
    return ClassBase(
        name=raw_class["name"],
        strength=_required_int(raw_class, "base_str"),
        dexterity=_required_int(raw_class, "base_dex"),
        intelligence=_required_int(raw_class, "base_int"),
        ascendancies=ascendancies,
    )


def _required_int(values: Mapping[str, object], key: str) -> int:
    value = values.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise GameDataError(f"Expected integer character data for {key!r}.")
    return value
