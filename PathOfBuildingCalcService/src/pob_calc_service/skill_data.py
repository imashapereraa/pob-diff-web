from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Mapping

from .game_data import GameDataError
from .lua_data import JsonValue, LuaDataError, parse_return_table


SKILL_DATA_SCHEMA_VERSION = 5
_SKILL_ASSIGNMENT = re.compile(r'skills\["(?P<identifier>[^"]+)"\]\s*=\s*\{')
_SKILL_TYPE = re.compile(r'\[SkillType\.(?P<name>[A-Za-z_]\w*)\]\s*=\s*true')
_LITERAL_FIELDS = frozenset(
    {
        "name",
        "baseTypeName",
        "baseEffectiveness",
        "incrementalEffectiveness",
        "support",
        "baseMods",
        "skillTypes",
        "qualityStats",
        "stats",
        "levels",
    }
)


@dataclass(frozen=True, slots=True)
class SkillLevel:
    values: tuple[float | int, ...]
    mana_multiplier: int | None
    level_requirement: int | None
    cooldown: float | int | None
    duration: float | int | None
    damage_effectiveness: float | int | None
    stat_interpolation: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class SkillDefinition:
    identifier: str
    name: str
    base_type_name: str | None
    base_effectiveness: float | None
    incremental_effectiveness: float | None
    support: bool
    skill_types: frozenset[str]
    base_mods: tuple[object, ...]
    quality_stats: Mapping[str, tuple[tuple[object, ...], ...]]
    stats: tuple[str, ...]
    levels: Mapping[int, SkillLevel]

    def level(self, level: int) -> SkillLevel:
        try:
            return self.levels[level]
        except KeyError as exc:
            raise GameDataError(f"Skill {self.identifier!r} has no level {level}.") from exc

    def level_stats(self, level: int) -> Mapping[str, float | int]:
        values = self.level(level).values
        if len(values) > len(self.stats):
            raise GameDataError(
                f"Skill {self.identifier!r} level {level} has {len(values)} values for {len(self.stats)} stat names."
            )
        return dict(zip(self.stats, values))


@dataclass(frozen=True, slots=True)
class SkillCatalog:
    skills_by_version: Mapping[str, Mapping[str, SkillDefinition]]
    live_version: str
    source_hash: str

    @classmethod
    def load(cls, path: Path | None = None) -> "SkillCatalog":
        if path is None:
            resource = resources.files("pob_calc_service").joinpath("data/skills.json")
            with resource.open("r", encoding="utf-8") as artifact_file:
                payload = json.load(artifact_file)
        else:
            payload = json.loads(path.read_text(encoding="utf-8"))
        return cls.from_payload(payload)

    @classmethod
    def from_payload(cls, payload: object) -> "SkillCatalog":
        if not isinstance(payload, dict) or payload.get("schemaVersion") != SKILL_DATA_SCHEMA_VERSION:
            raise GameDataError("Unsupported skill-data artifact schema.")
        raw_versions = payload.get("skillsByVersion")
        live_version = payload.get("liveVersion")
        source_hash = payload.get("sourceHash")
        if not isinstance(raw_versions, dict) or not isinstance(live_version, str) or not isinstance(source_hash, str):
            raise GameDataError("The skill-data artifact is incomplete.")
        skills_by_version: dict[str, dict[str, SkillDefinition]] = {}
        for version, raw_skills in raw_versions.items():
            if not isinstance(version, str) or not isinstance(raw_skills, dict):
                raise GameDataError("Invalid versioned skill data.")
            skills_by_version[version] = {
                identifier: _skill_definition(identifier, raw_skill)
                for identifier, raw_skill in raw_skills.items()
            }
        if live_version not in skills_by_version:
            raise GameDataError("The live skill-data version is missing.")
        return cls(skills_by_version=skills_by_version, live_version=live_version, source_hash=source_hash)

    def skills_for_version(self, version: str | None) -> Mapping[str, SkillDefinition]:
        active_version = version or self.live_version
        try:
            return self.skills_by_version[active_version]
        except KeyError as exc:
            raise GameDataError(f"Unknown skill-data version {active_version!r}.") from exc

    def require(self, identifier: str, version: str | None = None) -> SkillDefinition:
        try:
            return self.skills_for_version(version)[identifier]
        except KeyError as exc:
            raise GameDataError(f"Unknown skill {identifier!r}.") from exc


def generate_skill_data_artifact(source_directory: Path, destination: Path, *, version: str = "3_29") -> None:
    generate_versioned_skill_data_artifact({version: source_directory}, destination, live_version=version)


def generate_versioned_skill_data_artifact(
    source_directories: Mapping[str, Path],
    destination: Path,
    *,
    live_version: str,
) -> None:
    if not source_directories:
        raise GameDataError("At least one skill-data version is required.")
    if live_version not in source_directories:
        raise GameDataError("The live skill-data version needs a source directory.")

    source_hasher = hashlib.sha256()
    source_files: list[dict[str, str]] = []
    skills_by_version: dict[str, dict[str, JsonValue]] = {}
    for version in sorted(source_directories):
        source_directory = source_directories[version]
        files = sorted(source_directory.glob("*.lua"), key=lambda path: path.name)
        if not files:
            raise GameDataError(f"No skill data files found in {source_directory}.")
        skills: dict[str, JsonValue] = {}
        for source_file in files:
            source_bytes = source_file.read_bytes()
            source_hasher.update(version.encode("utf-8"))
            source_hasher.update(b"\0")
            source_hasher.update(source_file.name.encode("utf-8"))
            source_hasher.update(b"\0")
            source_hasher.update(source_bytes)
            source_files.append(
                {"path": f"{version}/{source_file.name}", "sha256": hashlib.sha256(source_bytes).hexdigest()}
            )
            for identifier, fields in _extract_skill_literals(source_bytes.decode("utf-8")).items():
                if identifier in skills:
                    raise GameDataError(f"Duplicate skill {identifier!r} in {version!r}.")
                skills[identifier] = fields
        skills_by_version[version] = skills

    payload = {
        "schemaVersion": SKILL_DATA_SCHEMA_VERSION,
        "liveVersion": live_version,
        "sourceHash": source_hasher.hexdigest(),
        "sourceFiles": source_files,
        "skillsByVersion": skills_by_version,
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _extract_skill_literals(source: str) -> dict[str, JsonValue]:
    skills: dict[str, JsonValue] = {}
    for match in _SKILL_ASSIGNMENT.finditer(source):
        table_end = _matching_brace(source, match.end() - 1)
        table = source[match.end():table_end]
        fields: dict[str, JsonValue] = {}
        for name, expression in _top_level_fields(table).items():
            if name == "skillTypes":
                fields[name] = sorted(set(_SKILL_TYPE.findall(expression)))
                continue
            if name not in _LITERAL_FIELDS:
                continue
            try:
                fields[name] = parse_return_table(f"return {expression}")
            except LuaDataError:
                continue
        name = fields.get("name")
        if isinstance(name, str):
            skills[match["identifier"]] = fields
    return skills


def _matching_brace(source: str, start: int) -> int:
    depth = 0
    index = start
    while index < len(source):
        character = source[index]
        if character in "\"'":
            index = _skip_string(source, index)
            continue
        if source.startswith("--", index):
            newline = source.find("\n", index + 2)
            index = len(source) if newline < 0 else newline + 1
            continue
        if character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    raise GameDataError("Unterminated skill table.")


def _top_level_fields(table: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    index = 0
    while index < len(table):
        index = _skip_layout(table, index)
        field = re.match(r"([A-Za-z_]\w*)\s*=", table[index:])
        if field is None:
            index += 1
            continue
        name = field[1]
        value_start = index + field.end()
        value_end = _expression_end(table, value_start)
        fields[name] = table[value_start:value_end].strip()
        index = value_end + 1
    return fields


def _expression_end(source: str, start: int) -> int:
    depths = {"{": 0, "(": 0, "[": 0}
    closing = {"}": "{", ")": "(", "]": "["}
    index = start
    while index < len(source):
        character = source[index]
        if character in "\"'":
            index = _skip_string(source, index)
            continue
        if source.startswith("--", index):
            newline = source.find("\n", index + 2)
            index = len(source) if newline < 0 else newline + 1
            continue
        if character in depths:
            depths[character] += 1
        elif character in closing:
            depths[closing[character]] -= 1
        elif character == "," and not any(depths.values()):
            return index
        index += 1
    return len(source)


def _skip_layout(source: str, index: int) -> int:
    while index < len(source):
        if source[index].isspace() or source[index] in ",;":
            index += 1
        elif source.startswith("--", index):
            newline = source.find("\n", index + 2)
            index = len(source) if newline < 0 else newline + 1
        else:
            break
    return index


def _skip_string(source: str, start: int) -> int:
    quote = source[start]
    index = start + 1
    while index < len(source):
        if source[index] == "\\":
            index += 2
        elif source[index] == quote:
            return index + 1
        else:
            index += 1
    raise GameDataError("Unterminated string in skill table.")


def _skill_definition(identifier: str, raw_skill: object) -> SkillDefinition:
    if not isinstance(raw_skill, dict) or not isinstance(raw_skill.get("name"), str):
        raise GameDataError(f"Invalid definition for skill {identifier!r}.")
    raw_levels = raw_skill.get("levels", {})
    if not isinstance(raw_levels, dict):
        raise GameDataError(f"Invalid levels for skill {identifier!r}.")
    levels = {
        int(level): _skill_level(raw_level)
        for level, raw_level in raw_levels.items()
        if str(level).isdigit()
    }
    return SkillDefinition(
        identifier=identifier,
        name=raw_skill["name"],
        base_type_name=raw_skill.get("baseTypeName") if isinstance(raw_skill.get("baseTypeName"), str) else None,
        base_effectiveness=_optional_number(raw_skill.get("baseEffectiveness")),
        incremental_effectiveness=_optional_number(raw_skill.get("incrementalEffectiveness")),
        support=raw_skill.get("support") is True,
        skill_types=_skill_types(raw_skill.get("skillTypes")),
        base_mods=tuple(raw_skill.get("baseMods", ())) if isinstance(raw_skill.get("baseMods", ()), list) else (),
        quality_stats=_quality_stats(raw_skill.get("qualityStats")),
        stats=_stats(raw_skill.get("stats")),
        levels=levels,
    )


def _skill_level(raw_level: object) -> SkillLevel:
    if isinstance(raw_level, list):
        values = raw_level
        metadata: Mapping[str, object] = {}
    elif isinstance(raw_level, dict):
        numeric_keys = sorted((key for key in raw_level if str(key).isdigit()), key=lambda key: int(key))
        values = [raw_level[key] for key in numeric_keys]
        metadata = raw_level
    else:
        raise GameDataError("Invalid skill level definition.")
    if not all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in values):
        raise GameDataError("Skill level values must be numeric.")
    return SkillLevel(
        values=tuple(values),
        mana_multiplier=_optional_int(metadata.get("manaMultiplier")),
        level_requirement=_optional_int(metadata.get("levelRequirement")),
        cooldown=_optional_number(metadata.get("cooldown")),
        duration=_optional_number(metadata.get("duration")),
        damage_effectiveness=_optional_number(metadata.get("damageEffectiveness")),
        stat_interpolation=_integer_values(metadata.get("statInterpolation")),
    )


def _quality_stats(raw_quality_stats: object) -> Mapping[str, tuple[tuple[object, ...], ...]]:
    if not isinstance(raw_quality_stats, dict):
        return {}
    result: dict[str, tuple[tuple[object, ...], ...]] = {}
    for quality, raw_stats in raw_quality_stats.items():
        if not isinstance(quality, str) or not isinstance(raw_stats, list):
            continue
        result[quality] = tuple(tuple(stat) for stat in raw_stats if isinstance(stat, list))
    return result


def _stats(raw_stats: object) -> tuple[str, ...]:
    if not isinstance(raw_stats, list) or not all(isinstance(stat, str) for stat in raw_stats):
        return ()
    return tuple(raw_stats)


def _skill_types(raw_skill_types: object) -> frozenset[str]:
    if not isinstance(raw_skill_types, list) or not all(isinstance(skill_type, str) for skill_type in raw_skill_types):
        return frozenset()
    return frozenset(raw_skill_types)


def _optional_int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _optional_number(value: object) -> float | int | None:
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _integer_values(value: object) -> tuple[int, ...]:
    if isinstance(value, list):
        values = value
    elif isinstance(value, dict):
        numeric_keys = sorted((key for key in value if str(key).isdigit()), key=lambda key: int(key))
        values = [value[key] for key in numeric_keys]
    else:
        return ()
    if not all(isinstance(item, int) and not isinstance(item, bool) for item in values):
        return ()
    return tuple(values)