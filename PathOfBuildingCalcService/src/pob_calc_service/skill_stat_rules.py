from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache
from importlib import resources
from math import floor
from pathlib import Path
from typing import Mapping

from .game_data import GameDataError
from .lua_data import JsonValue
from .modifiers import Modifier, ModifierGlobalEffect, ModifierType


SKILL_STAT_RULE_SCHEMA_VERSION = 3
_ENTRY_START = re.compile(r'\["(?P<stat>(?:\\.|[^"\\])+)"\]\s*=\s*\{')
_TRANSFORM = re.compile(r'^(?P<operation>div|mult)\s*=\s*(?P<value>[^,]+),?$')
_MAP_VALUE = re.compile(r'^(?P<field>value|base)\s*=\s*(?P<value>-?\d+(?:\.\d+)?),?$')
_SKILL_FLAG = re.compile(r'^skillFlag\s*=\s*(?P<flag>["\']?[A-Za-z_]\w*["\']?),?$')
_CALL = re.compile(r'^(?P<name>skill|mod|flag)\((?P<arguments>.*)\),?$')
_NUMBER = re.compile(r'-?\d+(?:\.\d+)?$')
_FLAG_CONSTANT = re.compile(
    r'(?P<namespace>ModFlag|KeywordFlag)\.(?P<name>[A-Za-z_]\w*)\s*=\s*(?P<value>0x[0-9A-Fa-f]+|\d+)'
)


class SkillStatTarget(StrEnum):
    SKILL = "skill"
    MODIFIER = "modifier"


class SkillStatValueSource(StrEnum):
    INPUT = "input"
    CONSTANT = "constant"


@dataclass(frozen=True, slots=True)
class SkillStatCondition:
    variable: str
    alternatives: tuple[str, ...] = ()
    negated: bool = False


@dataclass(frozen=True, slots=True)
class SkillStatActorCondition:
    actor: str
    variable: str
    negated: bool = False


@dataclass(frozen=True, slots=True)
class SkillStatPerStat:
    stat: str | None = None
    stat_list: tuple[str, ...] = ()  # For multiple stats
    divisor: float = 1.0
    limit: float | None = None  # Max value cap
    limit_total: bool = False  # Whether limit applies to total


@dataclass(frozen=True, slots=True)
class SkillStatPercentStat:
    stat: str
    percent: float = 1.0


@dataclass(frozen=True, slots=True)
class SkillStatListData:
    key: str
    keyword: str | None = None
    merge: str | None = None


@dataclass(frozen=True, slots=True)
class SkillStatSkillType:
    name: str
    alternatives: tuple[str, ...] = ()
    negated: bool = False


@dataclass(frozen=True, slots=True)
class SkillStatMultiplier:
    variable: str
    divisor: float = 1.0
    limit: float | None = None


@dataclass(frozen=True, slots=True)
class SkillStatThreshold:
    """Threshold condition: stat or multiplier must reach/exceed a threshold value."""
    threshold_type: str  # "StatThreshold" or "MultiplierThreshold"
    stat_or_var: str  # stat name or variable name
    threshold: float = 1.0


@dataclass(frozen=True, slots=True)
class SkillStatGlobalEffect:
    """Global buff/debuff effect condition."""
    effect_type: str  # "Buff" or "Debuff"
    effect_name: str | None = None  # Optional specific effect


@dataclass(frozen=True, slots=True)
class SkillStatDistanceRamp:
    """Distance-based modifier interpolation."""
    ramp: tuple[tuple[float, float], ...]  # (distance, value) pairs


@dataclass(frozen=True, slots=True)
class SkillStatModFlagOr:
    """Modifiers matching via OR semantics on flags."""
    flags: int  # Bitwise OR combination of flags


@dataclass(frozen=True, slots=True)
class SkillStatSkillFlag:
    """Active skill state flag."""
    flag: str  # "permanentMinion", "arrow", etc.


@dataclass(frozen=True, slots=True)
class SkillStatOutputRule:
    target: SkillStatTarget
    name: str
    value_source: SkillStatValueSource
    multiplier: float = 1.0
    constant: bool | float | int | None = None
    modifier_type: str | None = None
    conditions: tuple[SkillStatCondition, ...] = ()
    actor_conditions: tuple[SkillStatActorCondition, ...] = ()
    per_stat: SkillStatPerStat | None = None
    percent_stat: SkillStatPercentStat | None = None
    skill_types: tuple[SkillStatSkillType, ...] = ()
    multipliers: tuple[SkillStatMultiplier, ...] = ()
    thresholds: tuple[SkillStatThreshold, ...] = ()
    global_effects: tuple[SkillStatGlobalEffect, ...] = ()
    distance_ramps: tuple[SkillStatDistanceRamp, ...] = ()
    mod_flag_or: SkillStatModFlagOr | None = None
    skill_flags: tuple[SkillStatSkillFlag, ...] = ()
    flags: int = 0
    keyword_flags: int = 0
    base: float = 0.0
    list_modifier: SkillStatOutputRule | None = None
    list_data: SkillStatListData | None = None


@dataclass(frozen=True, slots=True)
class SkillStatRule:
    source_stat: str
    outputs: tuple[SkillStatOutputRule, ...]


@dataclass(frozen=True, slots=True)
class SkillStatRuleArtifact:
    source_hash: str
    global_hash: str
    rules: Mapping[str, SkillStatRule]
    unsupported_stats: tuple[str, ...]
    unsupported_shapes: Mapping[str, int]

    @classmethod
    def load(cls, path: Path | None = None) -> "SkillStatRuleArtifact":
        if path is None:
            resource = resources.files("pob_calc_service").joinpath("data/skill_stat_rules.json")
            with resource.open("r", encoding="utf-8") as artifact_file:
                payload = json.load(artifact_file)
        else:
            payload = json.loads(path.read_text(encoding="utf-8"))
        return cls.from_payload(payload)

    @classmethod
    def from_payload(cls, payload: object) -> "SkillStatRuleArtifact":
        if not isinstance(payload, dict) or payload.get("schemaVersion") != SKILL_STAT_RULE_SCHEMA_VERSION:
            raise GameDataError("Unsupported skill-stat-rule artifact schema.")
        source_hash = payload.get("sourceHash")
        global_hash = payload.get("globalHash")
        raw_rules = payload.get("rules")
        unsupported_stats = payload.get("unsupportedStats")
        unsupported_shapes = payload.get("unsupportedShapes")
        if (
            not isinstance(source_hash, str)
            or not isinstance(global_hash, str)
            or not isinstance(raw_rules, dict)
            or not isinstance(unsupported_stats, list)
            or not all(isinstance(stat, str) for stat in unsupported_stats)
            or not isinstance(unsupported_shapes, dict)
            or not all(isinstance(shape, str) and isinstance(count, int) for shape, count in unsupported_shapes.items())
        ):
            raise GameDataError("The skill-stat-rule artifact is incomplete.")
        return cls(
            source_hash=source_hash,
            global_hash=global_hash,
            rules={stat: _rule_from_payload(stat, raw_rule) for stat, raw_rule in raw_rules.items()},
            unsupported_stats=tuple(unsupported_stats),
            unsupported_shapes=unsupported_shapes,
        )


@lru_cache(maxsize=1)
def load_skill_stat_rule_artifact() -> SkillStatRuleArtifact:
    return SkillStatRuleArtifact.load()


def evaluate_skill_stat_properties(
    stats: Mapping[str, float | int],
    artifact: SkillStatRuleArtifact | None = None,
    *,
    conditions: Mapping[str, bool] | None = None,
    actor_conditions: Mapping[str, Mapping[str, bool]] | None = None,
    context_stats: Mapping[str, float | int] | None = None,
    skill_types: frozenset[str] | None = None,
    context_multipliers: Mapping[str, float | int] | None = None,
    query_flags: int = 0,
    skill_distance: float | int | None = None,
) -> dict[str, bool | float | int]:
    active_artifact = artifact or load_skill_stat_rule_artifact()
    properties: dict[str, bool | float | int] = {}
    for source_stat, input_value in stats.items():
        rule = active_artifact.rules.get(source_stat)
        if rule is None:
            continue
        for output in rule.outputs:
            if (
                output.target != SkillStatTarget.SKILL
                or output.skill_flags
                or not _conditions_match(output, conditions)
                or not _actor_conditions_match(output, actor_conditions)
                or not _skill_types_match(output, skill_types)
                or not _thresholds_match(output, context_stats, context_multipliers)
                or not _mod_flag_or_matches(output, query_flags)
            ):
                continue
            value = _evaluated_value(
                output,
                input_value,
                context_stats,
                context_multipliers,
                skill_distance,
            )
            if value is not None:
                properties[output.name] = value
    return properties


def evaluate_skill_stat_flags(
    stats: Mapping[str, float | int],
    artifact: SkillStatRuleArtifact | None = None,
) -> frozenset[str]:
    active_artifact = artifact or load_skill_stat_rule_artifact()
    return frozenset(
        skill_flag.flag
        for source_stat in stats
        if (rule := active_artifact.rules.get(source_stat)) is not None
        for output in rule.outputs
        for skill_flag in output.skill_flags
    )


def evaluate_skill_stat_modifiers(
    stats: Mapping[str, float | int],
    artifact: SkillStatRuleArtifact | None = None,
    *,
    conditions: Mapping[str, bool] | None = None,
    actor_conditions: Mapping[str, Mapping[str, bool]] | None = None,
    context_stats: Mapping[str, float | int] | None = None,
    skill_types: frozenset[str] | None = None,
    context_multipliers: Mapping[str, float | int] | None = None,
    query_flags: int = 0,
    skill_distance: float | int | None = None,
) -> tuple[Modifier, ...]:
    active_artifact = artifact or load_skill_stat_rule_artifact()
    modifiers: list[Modifier] = []
    for source_stat, input_value in stats.items():
        rule = active_artifact.rules.get(source_stat)
        if rule is None:
            continue
        for output in rule.outputs:
            if (
                output.target != SkillStatTarget.MODIFIER
                or output.modifier_type is None
                or not _conditions_match(output, conditions)
                or not _actor_conditions_match(output, actor_conditions)
                or not _skill_types_match(output, skill_types)
                or not _thresholds_match(output, context_stats, context_multipliers)
                or not _mod_flag_or_matches(output, query_flags)
            ):
                continue
            value = _evaluated_value(
                output,
                input_value,
                context_stats,
                context_multipliers,
                skill_distance,
            )
            if output.list_modifier is not None:
                value = _evaluated_list_modifier(
                    output,
                    input_value,
                    context_stats,
                    context_multipliers,
                    skill_distance,
                    source_stat,
                )
            elif output.list_data is not None:
                value = _evaluated_list_data(output, input_value)
            if value is None:
                continue
            modifiers.append(
                Modifier(
                    output.name,
                    ModifierType(output.modifier_type),
                    value,
                    source=f"SkillStatMap:{source_stat}",
                    flags=output.flags,
                    keyword_flags=output.keyword_flags,
                    global_effects=tuple(
                        ModifierGlobalEffect(effect.effect_type, effect.effect_name)
                        for effect in output.global_effects
                    ),
                )
            )
    return tuple(modifiers)


def _evaluated_value(
    output: SkillStatOutputRule,
    input_value: float | int,
    context_stats: Mapping[str, float | int] | None,
    context_multipliers: Mapping[str, float | int] | None,
    skill_distance: float | int | None,
) -> bool | float | int | None:
    value: bool | float | int | None
    if output.value_source == SkillStatValueSource.CONSTANT:
        value = output.constant
    else:
        value = input_value * output.multiplier + output.base
    if value is None:
        return value
    if isinstance(value, bool) and (
        output.per_stat is not None or output.percent_stat is not None or output.multipliers
    ):
        return None
    if output.per_stat is not None:
        active_stats = context_stats or {}
        stat_names = output.per_stat.stat_list or (
            (output.per_stat.stat,) if output.per_stat.stat is not None else ()
        )
        base = sum(active_stats.get(stat, 0) for stat in stat_names)
        count = floor(base / output.per_stat.divisor + 0.0001)
        if output.per_stat.limit is not None and not output.per_stat.limit_total:
            count = min(count, output.per_stat.limit)
        value *= count
        if output.per_stat.limit is not None and output.per_stat.limit_total:
            value = min(value, output.per_stat.limit)
    if output.percent_stat is not None:
        active_stats = context_stats or {}
        base = active_stats.get(output.percent_stat.stat, 0)
        value *= base * output.percent_stat.percent / 100
    active_multipliers = context_multipliers or {}
    for multiplier in output.multipliers:
        base = active_multipliers.get(multiplier.variable, 0)
        count = floor(base / multiplier.divisor + 0.0001)
        if multiplier.limit is not None:
            count = min(count, multiplier.limit)
        value *= count
    for distance_ramp in output.distance_ramps:
        if skill_distance is None:
            return None
        value *= _distance_ramp_multiplier(distance_ramp, float(skill_distance))
    return value


def _distance_ramp_multiplier(distance_ramp: SkillStatDistanceRamp, distance: float) -> float:
    ramp = distance_ramp.ramp
    if distance <= ramp[0][0]:
        return ramp[0][1]
    if distance >= ramp[-1][0]:
        return ramp[-1][1]
    for (start_distance, start_value), (end_distance, end_value) in zip(ramp, ramp[1:]):
        if distance <= end_distance:
            return start_value + (end_value - start_value) * (
                (distance - start_distance) / (end_distance - start_distance)
            )
    raise AssertionError("Distance ramp interpolation did not find a segment.")


def _evaluated_list_modifier(
    output: SkillStatOutputRule,
    input_value: float | int,
    context_stats: Mapping[str, float | int] | None,
    context_multipliers: Mapping[str, float | int] | None,
    skill_distance: float | int | None,
    source_stat: str,
) -> Modifier | None:
    nested_output = output.list_modifier
    if nested_output is None or nested_output.modifier_type is None:
        return None
    nested_input: float | int
    if output.value_source == SkillStatValueSource.CONSTANT and output.constant is not True:
        if not isinstance(output.constant, (float, int)) or isinstance(output.constant, bool):
            return None
        nested_input = output.constant
    else:
        nested_input = input_value * output.multiplier + output.base
    nested_value = _evaluated_value(
        nested_output,
        nested_input,
        context_stats,
        context_multipliers,
        skill_distance,
    )
    if nested_value is None:
        return None
    return Modifier(
        nested_output.name,
        ModifierType(nested_output.modifier_type),
        nested_value,
        source=f"SkillStatMap:{source_stat}",
        flags=nested_output.flags,
        keyword_flags=nested_output.keyword_flags,
        global_effects=tuple(
            ModifierGlobalEffect(effect.effect_type, effect.effect_name)
            for effect in nested_output.global_effects
        ),
    )


def _evaluated_list_data(
    output: SkillStatOutputRule,
    input_value: float | int,
) -> dict[str, object] | None:
    list_data = output.list_data
    if list_data is None:
        return None
    value: float | int
    if output.value_source == SkillStatValueSource.CONSTANT and output.constant is not True:
        if not isinstance(output.constant, (float, int)) or isinstance(output.constant, bool):
            return None
        value = output.constant
    else:
        value = input_value * output.multiplier + output.base
    result: dict[str, object] = {"key": list_data.key, "value": value}
    if list_data.keyword is not None:
        result["keyword"] = list_data.keyword
    if list_data.merge is not None:
        result["merge"] = list_data.merge
    return result


def _conditions_match(
    output: SkillStatOutputRule,
    conditions: Mapping[str, bool] | None,
) -> bool:
    active_conditions = conditions or {}
    return all(
        any(name in active_conditions and bool(active_conditions[name]) for name in (condition.variable, *condition.alternatives))
        != condition.negated
        for condition in output.conditions
    )


def _actor_conditions_match(
    output: SkillStatOutputRule,
    actor_conditions: Mapping[str, Mapping[str, bool]] | None,
) -> bool:
    active_actor_conditions = actor_conditions or {}
    return all(
        bool(active_actor_conditions.get(condition.actor, {}).get(condition.variable, False)) != condition.negated
        for condition in output.actor_conditions
    )


def _skill_types_match(output: SkillStatOutputRule, skill_types: frozenset[str] | None) -> bool:
    active_skill_types = skill_types or frozenset()
    return all(
        any(name in active_skill_types for name in (skill_type.name, *skill_type.alternatives))
        != skill_type.negated
        for skill_type in output.skill_types
    )


def _thresholds_match(
    output: SkillStatOutputRule,
    context_stats: Mapping[str, float | int] | None,
    context_multipliers: Mapping[str, float | int] | None,
) -> bool:
    active_stats = context_stats or {}
    active_multipliers = context_multipliers or {}
    return all(
        (
            active_stats.get(threshold.stat_or_var, 0)
            if threshold.threshold_type == "StatThreshold"
            else active_multipliers.get(threshold.stat_or_var, 0)
        )
        >= threshold.threshold
        for threshold in output.thresholds
    )


def _mod_flag_or_matches(output: SkillStatOutputRule, query_flags: int) -> bool:
    return output.mod_flag_or is None or query_flags & output.mod_flag_or.flags != 0


def generate_skill_stat_rule_payload(source: str, *, global_source: str = "") -> dict[str, JsonValue]:
    modifier_flag_values, keyword_flag_values = _flag_constant_values(global_source)
    rules: dict[str, JsonValue] = {}
    unsupported_stats: list[str] = []
    unsupported_shapes: Counter[str] = Counter()
    for source_stat, body in _entries(source):
        rule = _parse_entry(source_stat, body, modifier_flag_values, keyword_flag_values)
        if rule is None:
            unsupported_stats.append(source_stat)
            unsupported_shapes[_unsupported_shape(body)] += 1
        else:
            rules[source_stat] = {
                "outputs": [_output_payload(output) for output in rule.outputs],
            }
    return {
        "schemaVersion": SKILL_STAT_RULE_SCHEMA_VERSION,
        "sourceHash": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "globalHash": hashlib.sha256(global_source.encode("utf-8")).hexdigest(),
        "generatedRuleCount": len(rules),
        "unsupportedRuleCount": len(unsupported_stats),
        "rules": rules,
        "unsupportedStats": unsupported_stats,
        "unsupportedShapes": dict(sorted(unsupported_shapes.items())),
    }


def generate_skill_stat_rule_artifact(
    source_path: Path,
    destination: Path,
    global_path: Path | None = None,
) -> None:
    resolved_global_path = global_path or source_path.with_name("Global.lua")
    payload = generate_skill_stat_rule_payload(
        source_path.read_text(encoding="utf-8"),
        global_source=resolved_global_path.read_text(encoding="utf-8"),
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _entries(source: str) -> tuple[tuple[str, str], ...]:
    entries: list[tuple[str, str]] = []
    for match in _ENTRY_START.finditer(source):
        end = _matching_brace(source, match.end() - 1)
        entries.append((match.group("stat"), source[match.end():end]))
    return tuple(entries)


def _unsupported_shape(body: str) -> str:
    tag_types = sorted(set(re.findall(r'type\s*=\s*"([^"]+)"', body)))
    return f"tags:{'+'.join(tag_types)}" if tag_types else "dynamic_or_non_declarative"


def _parse_entry(
    source_stat: str,
    body: str,
    modifier_flag_values: Mapping[str, int],
    keyword_flag_values: Mapping[str, int],
) -> SkillStatRule | None:
    outputs: list[SkillStatOutputRule] = []
    multiplier = 1.0
    map_value: float | None = None
    base = 0.0
    skill_flags: list[SkillStatSkillFlag] = []
    
    for raw_line in body.splitlines():
        line = raw_line.split("--", maxsplit=1)[0].strip()
        if not line:
            continue
        
        # Handle skillFlag = "value" entries
        skill_flag_match = _SKILL_FLAG.fullmatch(line)
        if skill_flag_match is not None:
            flag_value = skill_flag_match.group("flag").strip('\'"')
            skill_flags.append(SkillStatSkillFlag(flag=flag_value))
            continue
        
        transform_match = _TRANSFORM.fullmatch(line)
        if transform_match is not None:
            value = _numeric_expression(transform_match.group("value"))
            if value is None:
                return None
            if transform_match.group("operation") == "div":
                if value == 0:
                    return None
                multiplier /= value
            else:
                multiplier *= value
            continue
        map_value_match = _MAP_VALUE.fullmatch(line)
        if map_value_match is not None:
            value = float(map_value_match.group("value"))
            if map_value_match.group("field") == "value":
                if map_value is not None:
                    return None
                map_value = value
            else:
                base = value
            continue
        output = _parse_output(line, modifier_flag_values, keyword_flag_values)
        if output is None:
            return None
        outputs.append(output)
    
    # If we only have skillFlag entries, create a rule for them
    if not outputs and skill_flags:
        outputs = [
            SkillStatOutputRule(
                target=SkillStatTarget.SKILL,
                name="skillFlag",
                value_source=SkillStatValueSource.CONSTANT,
                constant=True,
                skill_flags=tuple(skill_flags),
            )
        ]
    
    return SkillStatRule(
        source_stat=source_stat,
        outputs=tuple(
            SkillStatOutputRule(
                target=output.target,
                name=output.name,
                value_source=(
                    SkillStatValueSource.CONSTANT
                    if map_value is not None
                    else output.value_source
                ),
                multiplier=(
                    output.multiplier * multiplier
                    if output.value_source == SkillStatValueSource.INPUT
                    else output.multiplier
                ),
                constant=map_value if map_value is not None else output.constant,
                modifier_type=output.modifier_type,
                conditions=output.conditions,
                actor_conditions=output.actor_conditions,
                per_stat=output.per_stat,
                percent_stat=output.percent_stat,
                skill_types=output.skill_types,
                multipliers=output.multipliers,
                thresholds=output.thresholds,
                global_effects=output.global_effects,
                distance_ramps=output.distance_ramps,
                mod_flag_or=output.mod_flag_or,
                skill_flags=output.skill_flags,
                flags=output.flags,
                keyword_flags=output.keyword_flags,
                base=base,
                list_modifier=output.list_modifier,
                list_data=output.list_data,
            )
            for output in outputs
        ),
    )


def _parse_output(
    line: str,
    modifier_flag_values: Mapping[str, int],
    keyword_flag_values: Mapping[str, int],
) -> SkillStatOutputRule | None:
    match = _CALL.fullmatch(line)
    if match is None:
        return None
    arguments = _split_top_level(match.group("arguments"))
    if arguments is None:
        return None
    if match.group("name") == "skill":
       return _skill_output(arguments, modifier_flag_values)
    if match.group("name") == "mod":
        return _modifier_output(arguments, modifier_flag_values, keyword_flag_values)
    return _flag_output(arguments, modifier_flag_values)


def _skill_output(arguments: tuple[str, ...], modifier_flag_values: Mapping[str, int] | None = None) -> SkillStatOutputRule | None:
    if len(arguments) < 2:
        return None
    name = _string(arguments[0])
    if name is None:
        return None
    value = _value(arguments[1])
    if value is None:
        return None
    value_source, constant = value
    
    tag_arguments = arguments[2:]
    flags = 0
    keyword_flags = 0
    
    # Extract ModFlag if present
    if tag_arguments:
        resolved_flags = _flag_value(tag_arguments[0], "ModFlag", modifier_flag_values)
        if resolved_flags is not None:
            flags = resolved_flags
            tag_arguments = tag_arguments[1:]
    
    # Extract KeywordFlag if present
    if tag_arguments:
        resolved_keyword_flags = _flag_value(tag_arguments[0], "KeywordFlag", {})
        if resolved_keyword_flags is not None:
            keyword_flags = resolved_keyword_flags
            tag_arguments = tag_arguments[1:]
    
    tags = _tags(tag_arguments, modifier_flag_values)
    if tags is None:
        return None
    return SkillStatOutputRule(
        SkillStatTarget.SKILL,
        name,
        value_source,
        constant=constant,
        conditions=tags[0],
        actor_conditions=tags[1],
        per_stat=tags[2],
        percent_stat=tags[3],
        skill_types=tags[4],
        multipliers=tags[5],
        thresholds=tags[6],
        global_effects=tags[7],
        distance_ramps=tags[8],
        mod_flag_or=tags[9],
        skill_flags=tags[10],
        flags=flags,
        keyword_flags=keyword_flags,
    )


def _modifier_output(
    arguments: tuple[str, ...],
    modifier_flag_values: Mapping[str, int],
    keyword_flag_values: Mapping[str, int],
) -> SkillStatOutputRule | None:
    if len(arguments) < 2:
        return None
    name = _string(arguments[0])
    modifier_type = _string(arguments[1])
    if name is None or modifier_type is None:
        return None
    list_modifier: SkillStatOutputRule | None = None
    list_data: SkillStatListData | None = None
    raw_value = arguments[2] if len(arguments) >= 3 else "nil"
    if modifier_type == "LIST":
        list_modifier = _list_modifier_value(raw_value, modifier_flag_values, keyword_flag_values)
        if list_modifier is None:
            list_data = _list_data_value(raw_value)
        if list_modifier is None and list_data is None:
            return None
        value_source, constant = SkillStatValueSource.CONSTANT, True
    else:
        value = _value(raw_value)
        if value is None:
            return None
        value_source, constant = value
    tag_arguments = arguments[3:]
    flags = 0
    keyword_flags = 0
    if tag_arguments:
        resolved_flags = _flag_value(tag_arguments[0], "ModFlag", modifier_flag_values)
        if resolved_flags is not None:
            flags = resolved_flags
            tag_arguments = tag_arguments[1:]
    if tag_arguments:
        resolved_keyword_flags = _flag_value(tag_arguments[0], "KeywordFlag", keyword_flag_values)
        if resolved_keyword_flags is not None:
            keyword_flags = resolved_keyword_flags
            tag_arguments = tag_arguments[1:]
    tags = _tags(tag_arguments, modifier_flag_values)
    if tags is None:
        return None
    return SkillStatOutputRule(
        SkillStatTarget.MODIFIER,
        name,
        value_source,
        constant=constant,
        modifier_type=modifier_type,
        conditions=tags[0],
        actor_conditions=tags[1],
        per_stat=tags[2],
        percent_stat=tags[3],
        skill_types=tags[4],
        multipliers=tags[5],
       thresholds=tags[6],
       global_effects=tags[7],
       distance_ramps=tags[8],
       mod_flag_or=tags[9],
       skill_flags=tags[10],
       flags=flags,
       keyword_flags=keyword_flags,
       list_modifier=list_modifier,
       list_data=list_data,
    )


def _flag_output(arguments: tuple[str, ...], modifier_flag_values: Mapping[str, int] | None = None) -> SkillStatOutputRule | None:
    if not arguments:
        return None
    name = _string(arguments[0])
    tags = _tags(arguments[1:], modifier_flag_values)
    if name is None or tags is None:
        return None
    return SkillStatOutputRule(
        SkillStatTarget.MODIFIER,
        name,
        SkillStatValueSource.CONSTANT,
        constant=True,
        modifier_type="FLAG",
        conditions=tags[0],
        actor_conditions=tags[1],
        per_stat=tags[2],
        percent_stat=tags[3],
        skill_types=tags[4],
        multipliers=tags[5],
        thresholds=tags[6],
        global_effects=tags[7],
        distance_ramps=tags[8],
        mod_flag_or=tags[9],
        skill_flags=tags[10],
    )


def _tags(
    raw_tags: tuple[str, ...],
    modifier_flag_values: Mapping[str, int] | None = None,
) -> tuple[
    tuple[SkillStatCondition, ...],
    tuple[SkillStatActorCondition, ...],
    SkillStatPerStat | None,
    SkillStatPercentStat | None,
    tuple[SkillStatSkillType, ...],
    tuple[SkillStatMultiplier, ...],
    tuple[SkillStatThreshold, ...],
    tuple[SkillStatGlobalEffect, ...],
    tuple[SkillStatDistanceRamp, ...],
    SkillStatModFlagOr | None,
    tuple[SkillStatSkillFlag, ...],
] | None:
    conditions: list[SkillStatCondition] = []
    actor_conditions: list[SkillStatActorCondition] = []
    per_stat: SkillStatPerStat | None = None
    percent_stat: SkillStatPercentStat | None = None
    skill_types: list[SkillStatSkillType] = []
    multipliers: list[SkillStatMultiplier] = []
    thresholds: list[SkillStatThreshold] = []
    global_effects: list[SkillStatGlobalEffect] = []
    distance_ramps: list[SkillStatDistanceRamp] = []
    mod_flag_or: SkillStatModFlagOr | None = None
    skill_flags: list[SkillStatSkillFlag] = []
    
    for raw_tag in raw_tags:
        tag = _tag(raw_tag, modifier_flag_values)
        if tag is None:
            return None
        tag_type, value = tag
        if tag_type == "condition":
            conditions.append(value)
        elif tag_type == "actor_condition":
            actor_conditions.append(value)
        elif tag_type == "per_stat":
            if per_stat is not None:
                return None
            per_stat = value
        elif tag_type == "percent_stat":
            if percent_stat is not None:
                return None
            percent_stat = value
        elif tag_type == "skill_type":
            skill_types.append(value)
        elif tag_type == "multiplier":
            multipliers.append(value)
        elif tag_type == "threshold":
            thresholds.append(value)
        elif tag_type == "global_effect":
            global_effects.append(value)
        elif tag_type == "distance_ramp":
            distance_ramps.append(value)
        elif tag_type == "mod_flag_or":
            if mod_flag_or is not None:
                return None
            mod_flag_or = value
        elif tag_type == "skill_flag":
            skill_flags.append(value)
    
    return (
        tuple(conditions),
        tuple(actor_conditions),
        per_stat,
        percent_stat,
        tuple(skill_types),
        tuple(multipliers),
        tuple(thresholds),
        tuple(global_effects),
        tuple(distance_ramps),
        mod_flag_or,
        tuple(skill_flags),
    )


def _tag(
    raw_tag: str,
    modifier_flag_values: Mapping[str, int] | None = None,
) -> tuple[
    str,
    SkillStatCondition
    | SkillStatActorCondition
    | SkillStatPerStat
    | SkillStatPercentStat
    | SkillStatSkillType
    | SkillStatMultiplier
    | SkillStatThreshold
    | SkillStatGlobalEffect
    | SkillStatDistanceRamp
    | SkillStatModFlagOr,
] | None:
    fields = _table_fields(raw_tag)
    if fields is None:
        return None
    tag_type = _string(fields.pop("type", ""))
    if tag_type == "Condition":
        raw_variable = fields.pop("var", None)
        raw_variable_list = fields.pop("varList", None)
        negated = fields.pop("neg", "false")
        if negated not in {"true", "false"} or fields or (raw_variable is None) == (raw_variable_list is None):
            return None
        if raw_variable is not None:
            variables = _condition_variables(raw_variable)
        else:
            variables = _condition_variables_from_list(raw_variable_list or "")
        if variables is None:
            return None
        return "condition", SkillStatCondition(
            variable=variables[0],
            alternatives=variables[1:],
            negated=negated == "true",
        )
    if tag_type == "ActorCondition":
        actor = _string(fields.pop("actor", ""))
        variable = _string(fields.pop("var", ""))
        negated = fields.pop("neg", "false")
        if actor is None or variable is None or negated not in {"true", "false"} or fields:
            return None
        return "actor_condition", SkillStatActorCondition(
            actor=actor,
            variable=variable,
            negated=negated == "true",
        )
    if tag_type == "PerStat":
        stat = _string(fields.pop("stat", ""))
        raw_stat_list = fields.pop("statList", None)
        raw_divisor = fields.pop("div", "1")
        raw_limit = fields.pop("limit", None)
        raw_limit_total = fields.pop("limitTotal", "false")
        
        # Either stat or statList must be present, but not both
        if (stat is None) == (raw_stat_list is None):
            return None
        
        if not _NUMBER.fullmatch(raw_divisor) or raw_limit_total not in {"true", "false"}:
            return None
        
        # Remaining fields should only be empty if we haven't extracted everything
        if fields:
            return None
        
        divisor = float(raw_divisor)
        if divisor == 0:
            return None
        
        stat_list: tuple[str, ...] = ()
        if raw_stat_list is not None:
            # Parse statList table
            list_items = _table_list(raw_stat_list)
            if list_items is None:
                return None
            stat_list = tuple(_string(item) for item in list_items)
            if not stat_list or any(s is None for s in stat_list):
                return None
        
        limit: float | None = None
        if raw_limit is not None:
            if not _NUMBER.fullmatch(raw_limit):
                return None
            limit = float(raw_limit)
        
        return "per_stat", SkillStatPerStat(
            stat=stat,
            stat_list=stat_list,
            divisor=divisor,
            limit=limit,
            limit_total=raw_limit_total == "true",
        )
    if tag_type == "PercentStat":
        stat = _string(fields.pop("stat", ""))
        raw_percent = fields.pop("percent", "1")
        if stat is None or not _NUMBER.fullmatch(raw_percent) or fields:
            return None
        return "percent_stat", SkillStatPercentStat(stat=stat, percent=float(raw_percent))
    if tag_type == "SkillType":
        raw_skill_type = fields.pop("skillType", None)
        raw_skill_type_list = fields.pop("skillTypeList", None)
        negated = fields.pop("neg", "false")
        if negated not in {"true", "false"} or fields or (raw_skill_type is None) == (raw_skill_type_list is None):
            return None
        if raw_skill_type is not None:
            names = _skill_type_names(raw_skill_type)
        else:
            names = _skill_type_names_from_list(raw_skill_type_list or "")
        if names is None:
            return None
        return "skill_type", SkillStatSkillType(
            name=names[0],
            alternatives=names[1:],
            negated=negated == "true",
        )
    if tag_type == "Multiplier":
        variable = _string(fields.pop("var", ""))
        raw_divisor = fields.pop("div", "1")
        raw_limit = fields.pop("limit", None)
        if variable is None or not _NUMBER.fullmatch(raw_divisor) or fields:
            return None
        divisor = float(raw_divisor)
        if divisor == 0:
            return None
        if raw_limit is not None and _NUMBER.fullmatch(raw_limit) is None:
            return None
        return "multiplier", SkillStatMultiplier(
            variable=variable,
            divisor=divisor,
            limit=float(raw_limit) if raw_limit is not None else None,
        )
    if tag_type == "MultiplierThreshold":
        variable = _string(fields.pop("var", ""))
        raw_threshold = fields.pop("threshold", "0")
        if variable is None or not _NUMBER.fullmatch(raw_threshold) or fields:
            return None
        return "threshold", SkillStatThreshold(
            threshold_type="MultiplierThreshold",
            stat_or_var=variable,
            threshold=float(raw_threshold),
        )
    if tag_type == "StatThreshold":
        stat = _string(fields.pop("stat", ""))
        raw_threshold = fields.pop("threshold", "0")
        if stat is None or not _NUMBER.fullmatch(raw_threshold) or fields:
            return None
        return "threshold", SkillStatThreshold(
            threshold_type="StatThreshold",
            stat_or_var=stat,
            threshold=float(raw_threshold),
        )
    if tag_type == "GlobalEffect":
        effect_type = _string(fields.pop("effectType", ""))
        effect_name = _string(fields.pop("effectName", None))
        if effect_type is None or effect_type not in {"Buff", "Debuff"} or fields:
            return None
        return "global_effect", SkillStatGlobalEffect(
            effect_type=effect_type,
            effect_name=effect_name,
        )
    if tag_type == "DistanceRamp":
        raw_ramp = fields.pop("ramp", None)
        if raw_ramp is None or fields:
            return None
        ramp_list = _table_list(raw_ramp)
        if ramp_list is None:
            return None
        ramp_pairs: list[tuple[float, float]] = []
        for item in ramp_list:
            pair = _table_list(item)
            if pair is None or len(pair) != 2:
                return None
            try:
                dist = float(pair[0])
                val = float(pair[1])
                ramp_pairs.append((dist, val))
            except (ValueError, TypeError):
                return None
        if not ramp_pairs:
            return None
        return "distance_ramp", SkillStatDistanceRamp(ramp=tuple(ramp_pairs))
    if tag_type == "ModFlagOr":
        raw_flags = fields.pop("modFlags", None)
        if raw_flags is None or fields:
            return None
        # Parse the bit.bor(...) expression or direct flag value
        flags_int = _flag_value_or_literal(raw_flags, "ModFlag", modifier_flag_values)
        if flags_int is None:
            return None
        return "mod_flag_or", SkillStatModFlagOr(flags=flags_int)
    return None


def _flag_constant_values(global_source: str) -> tuple[dict[str, int], dict[str, int]]:
    modifier_flags: dict[str, int] = {}
    keyword_flags: dict[str, int] = {}
    for match in _FLAG_CONSTANT.finditer(global_source):
        target = modifier_flags if match.group("namespace") == "ModFlag" else keyword_flags
        target[match.group("name")] = int(match.group("value"), 0)
    return modifier_flags, keyword_flags


def _list_modifier_value(
    raw_value: str,
    modifier_flag_values: Mapping[str, int],
    keyword_flag_values: Mapping[str, int],
) -> SkillStatOutputRule | None:
    fields = _table_fields(raw_value)
    if fields is None or set(fields) != {"mod"}:
        return None
    nested = _parse_output(fields["mod"], modifier_flag_values, keyword_flag_values)
    if (
        nested is None
        or nested.target != SkillStatTarget.MODIFIER
        or nested.modifier_type is None
        or nested.list_modifier is not None
    ):
        return None
    return nested


def _list_data_value(raw_value: str) -> SkillStatListData | None:
    fields = _table_fields(raw_value)
    if fields is None or set(fields) - {"key", "keyword", "merge", "value"}:
        return None
    key = _string(fields.pop("key", ""))
    keyword = _string(fields.pop("keyword")) if "keyword" in fields else None
    merge = _string(fields.pop("merge")) if "merge" in fields else None
    value = fields.pop("value", None)
    if key is None or value != "nil" or fields:
        return None
    return SkillStatListData(key=key, keyword=keyword, merge=merge)


def _numeric_expression(raw_value: str) -> float | None:
    value = raw_value.strip()
    if _NUMBER.fullmatch(value):
        return float(value)
    match = re.fullmatch(
        r'(?P<left>-?\d+(?:\.\d+)?)\s*(?P<operator>[*/])\s*(?P<right>-?\d+(?:\.\d+)?)',
        value,
    )
    if match is None:
        return None
    left = float(match.group("left"))
    right = float(match.group("right"))
    if match.group("operator") == "*":
        return left * right
    return None if right == 0 else left / right


def _flag_value(raw_value: str, namespace: str, constants: Mapping[str, int]) -> int | None:
    if raw_value == "0":
        return 0
    bit_or_match = re.fullmatch(r"bit\.bor\((?P<values>.+)\)", raw_value)
    if bit_or_match is not None:
        values = _split_top_level(bit_or_match.group("values"))
        if values is None or len(values) < 2:
            return None
        result = 0
        for value in values:
            resolved = _flag_value(value, namespace, constants)
            if resolved is None:
                return None
            result |= resolved
        return result
    match = re.fullmatch(rf"{namespace}\.([A-Za-z_]\w*)", raw_value)
    if match is None:
        return None
    return constants.get(match.group(1))


def _table_fields(raw_table: str) -> dict[str, str] | None:
    raw_table = raw_table.strip()
    if not raw_table.startswith("{") or not raw_table.endswith("}"):
        return None
    fields: dict[str, str] = {}
    table_body = raw_table[1:-1].strip()
    if table_body.endswith(","):
        table_body = table_body[:-1]
    split_fields = _split_top_level(table_body)
    if split_fields is None:
        return None
    for raw_field in split_fields:
        field = raw_field.split("=", maxsplit=1)
        if len(field) != 2:
            return None
        name, value = (part.strip() for part in field)
        if not re.fullmatch(r"[A-Za-z_]\w*", name) or name in fields:
            return None
        fields[name] = value
    return fields


def _table_list(raw_table: str) -> tuple[str, ...] | None:
    """Parse a Lua table as a list: {item1, item2, ...} -> (item1, item2, ...)"""
    raw_table = raw_table.strip()
    if not raw_table.startswith("{") or not raw_table.endswith("}"):
        return None
    items = _split_top_level(raw_table[1:-1])
    return items if items else None


def _flag_value_or_literal(raw_value: str, namespace: str = "ModFlag", constants: Mapping[str, int] | None = None) -> int | None:
    """Parse a flag value: either a direct number, hex, flag constant, or bit.bor(...) expression."""
    raw_value = raw_value.strip()
    # Try direct number
    if _NUMBER.fullmatch(raw_value):
        return int(float(raw_value))
    # Try hex number
    if raw_value.startswith("0x"):
        try:
            return int(raw_value, 16)
        except ValueError:
            return None
    # Try flag constant (e.g., ModFlag.Something)
    if constants is not None:
        match = re.fullmatch(rf"{namespace}\.([A-Za-z_]\w*)", raw_value)
        if match is not None:
            return constants.get(match.group(1))
    # Try bit.bor(...)
    if raw_value.startswith("bit.bor(") and raw_value.endswith(")"):
        args = _split_top_level(raw_value[8:-1])
        if args is None:
            return None
        result = 0
        for arg in args:
            value = _flag_value_or_literal(arg.strip(), namespace, constants)
            if value is None:
                return None
            result |= value
        return result
    return None


def _skill_type_names(raw_skill_type: str) -> tuple[str, ...] | None:
    match = re.fullmatch(r"SkillType\.([A-Za-z_]\w*)", raw_skill_type)
    return (match.group(1),) if match is not None else None


def _condition_variables(raw_variable: str) -> tuple[str, ...] | None:
    variable = _string(raw_variable)
    return (variable,) if variable is not None else None


def _condition_variables_from_list(raw_variables: str) -> tuple[str, ...] | None:
    raw_variables = raw_variables.strip()
    if not raw_variables.startswith("{") or not raw_variables.endswith("}"):
        return None
    values = _split_top_level(raw_variables[1:-1])
    if values is None or not values:
        return None
    variables = tuple(variable for value in values if (parsed := _condition_variables(value)) for variable in parsed)
    return variables if len(variables) == len(values) else None


def _skill_type_names_from_list(raw_skill_types: str) -> tuple[str, ...] | None:
    raw_skill_types = raw_skill_types.strip()
    if not raw_skill_types.startswith("{") or not raw_skill_types.endswith("}"):
        return None
    values = _split_top_level(raw_skill_types[1:-1])
    if values is None or not values:
        return None
    names = tuple(name for value in values if (parsed := _skill_type_names(value)) for name in parsed)
    return names if len(names) == len(values) else None


def _split_top_level(source: str) -> tuple[str, ...] | None:
    parts: list[str] = []
    start = 0
    depth = 0
    quote: str | None = None
    index = 0
    while index < len(source):
        character = source[index]
        if quote is not None:
            if character == "\\":
                index += 2
                continue
            if character == quote:
                quote = None
        elif character in "\"'":
            quote = character
        elif character in "{([":
            depth += 1
        elif character in "})]":
            depth -= 1
            if depth < 0:
                return None
        elif character == "," and depth == 0:
            part = source[start:index].strip()
            if not part:
                return None
            parts.append(part)
            start = index + 1
        index += 1
    if quote is not None or depth != 0:
        return None
    tail = source[start:].strip()
    if not tail:
        return () if not parts else None
    parts.append(tail)
    return tuple(parts)


def _string(value: str) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if len(value) < 2 or value[0] not in "\"'" or value[-1] != value[0]:
        return None
    return value[1:-1]


def _value(raw_value: str) -> tuple[SkillStatValueSource, bool | float | int | None] | None:
    if raw_value == "nil":
        return SkillStatValueSource.INPUT, None
    if raw_value in {"true", "false"}:
        return SkillStatValueSource.CONSTANT, raw_value == "true"
    if _NUMBER.fullmatch(raw_value) is None:
        return None
    number = float(raw_value) if "." in raw_value else int(raw_value)
    return SkillStatValueSource.CONSTANT, number


def _output_payload(output: SkillStatOutputRule) -> dict[str, JsonValue]:
    payload: dict[str, JsonValue] = {
        "target": output.target.value,
        "name": output.name,
        "valueSource": output.value_source.value,
    }
    if output.multiplier != 1:
        payload["multiplier"] = output.multiplier
    if output.value_source == SkillStatValueSource.CONSTANT:
        payload["constant"] = output.constant
    if output.base:
        payload["base"] = output.base
    if output.modifier_type is not None:
        payload["modifierType"] = output.modifier_type
    if output.conditions:
        payload["conditions"] = [
            (
                {"variable": condition.variable, "negated": condition.negated}
                if not condition.alternatives
                else {
                    "variables": [condition.variable, *condition.alternatives],
                    "negated": condition.negated,
                }
            )
            for condition in output.conditions
        ]
    if output.actor_conditions:
        payload["actorConditions"] = [
            {
                "actor": condition.actor,
                "variable": condition.variable,
                "negated": condition.negated,
            }
            for condition in output.actor_conditions
        ]
    if output.per_stat is not None:
        per_stat_payload: dict[str, JsonValue] = {
            "divisor": output.per_stat.divisor,
        }
        if output.per_stat.stat is not None:
            per_stat_payload["stat"] = output.per_stat.stat
        if output.per_stat.stat_list:
            per_stat_payload["statList"] = list(output.per_stat.stat_list)
        if output.per_stat.limit is not None:
            per_stat_payload["limit"] = output.per_stat.limit
        if output.per_stat.limit_total:
            per_stat_payload["limitTotal"] = True
        payload["perStat"] = per_stat_payload
    if output.percent_stat is not None:
        payload["percentStat"] = {
            "stat": output.percent_stat.stat,
            "percent": output.percent_stat.percent,
        }
    if output.skill_types:
        payload["skillTypes"] = [
            skill_type.name
            if not skill_type.alternatives and not skill_type.negated
            else {
                "names": [skill_type.name, *skill_type.alternatives],
                "negated": skill_type.negated,
            }
            for skill_type in output.skill_types
        ]
    if output.multipliers:
        payload["multipliers"] = [
            {
                "variable": multiplier.variable,
                "divisor": multiplier.divisor,
                **({"limit": multiplier.limit} if multiplier.limit is not None else {}),
            }
            for multiplier in output.multipliers
        ]
    if output.thresholds:
        payload["thresholds"] = [
            {
                "thresholdType": threshold.threshold_type,
                "statOrVar": threshold.stat_or_var,
                "threshold": threshold.threshold,
            }
            for threshold in output.thresholds
        ]
    if output.global_effects:
        payload["globalEffects"] = [
            {
                "effectType": effect.effect_type,
                **({"effectName": effect.effect_name} if effect.effect_name is not None else {}),
            }
            for effect in output.global_effects
        ]
    if output.distance_ramps:
        payload["distanceRamps"] = [
            {"ramp": list(ramp.ramp)}
            for ramp in output.distance_ramps
        ]
    if output.mod_flag_or is not None:
        payload["modFlagOr"] = output.mod_flag_or.flags
    if output.skill_flags:
        payload["skillFlags"] = [flag.flag for flag in output.skill_flags]
    if output.flags:
        payload["flags"] = output.flags
    if output.keyword_flags:
        payload["keywordFlags"] = output.keyword_flags
    if output.list_modifier is not None:
        payload["listModifier"] = _output_payload(output.list_modifier)
    if output.list_data is not None:
        payload["listData"] = {
            "key": output.list_data.key,
            **({"keyword": output.list_data.keyword} if output.list_data.keyword is not None else {}),
            **({"merge": output.list_data.merge} if output.list_data.merge is not None else {}),
        }
    return payload


def _rule_from_payload(source_stat: object, raw_rule: object) -> SkillStatRule:
    if not isinstance(source_stat, str) or not isinstance(raw_rule, dict) or not isinstance(raw_rule.get("outputs"), list):
        raise GameDataError("Invalid skill-stat rule.")
    return SkillStatRule(
        source_stat=source_stat,
        outputs=tuple(_output_from_payload(source_stat, output) for output in raw_rule["outputs"]),
    )


def _output_from_payload(source_stat: str, raw_output: object) -> SkillStatOutputRule:
    if not isinstance(raw_output, dict):
        raise GameDataError(f"Invalid output for skill stat {source_stat!r}.")
    name = raw_output.get("name")
    multiplier = raw_output.get("multiplier", 1)
    modifier_type = raw_output.get("modifierType")
    constant = raw_output.get("constant")
    base = raw_output.get("base", 0)
    raw_conditions = raw_output.get("conditions", [])
    raw_actor_conditions = raw_output.get("actorConditions", [])
    raw_per_stat = raw_output.get("perStat")
    raw_percent_stat = raw_output.get("percentStat")
    raw_skill_types = raw_output.get("skillTypes", [])
    raw_multipliers = raw_output.get("multipliers", [])
    raw_thresholds = raw_output.get("thresholds", [])
    raw_global_effects = raw_output.get("globalEffects", [])
    raw_distance_ramps = raw_output.get("distanceRamps", [])
    raw_mod_flag_or = raw_output.get("modFlagOr")
    raw_skill_flags = raw_output.get("skillFlags", [])
    raw_list_modifier = raw_output.get("listModifier")
    raw_list_data = raw_output.get("listData")
    flags = raw_output.get("flags", 0)
    keyword_flags = raw_output.get("keywordFlags", 0)
    if (
        not isinstance(name, str)
        or isinstance(multiplier, bool)
        or not isinstance(multiplier, (int, float))
        or (modifier_type is not None and not isinstance(modifier_type, str))
        or (constant is not None and not isinstance(constant, (bool, int, float)))
        or isinstance(base, bool)
        or not isinstance(base, (int, float))
        or not isinstance(raw_conditions, list)
        or not isinstance(raw_actor_conditions, list)
        or not isinstance(raw_skill_types, list)
        or not isinstance(raw_multipliers, list)
        or not isinstance(raw_thresholds, list)
        or not isinstance(raw_global_effects, list)
        or not isinstance(raw_distance_ramps, list)
        or not isinstance(raw_skill_flags, list)
        or isinstance(flags, bool)
        or not isinstance(flags, int)
        or flags < 0
        or isinstance(keyword_flags, bool)
        or not isinstance(keyword_flags, int)
        or keyword_flags < 0
    ):
        raise GameDataError(f"Invalid output fields for skill stat {source_stat!r}.")
    try:
        target = SkillStatTarget(raw_output.get("target"))
        value_source = SkillStatValueSource(raw_output.get("valueSource"))
    except ValueError as exc:
        raise GameDataError(f"Unknown output target or value source for skill stat {source_stat!r}.") from exc
    if target == SkillStatTarget.MODIFIER and modifier_type is None:
        raise GameDataError(f"Modifier output for skill stat {source_stat!r} has no modifier type.")
    return SkillStatOutputRule(
        target=target,
        name=name,
        value_source=value_source,
        multiplier=float(multiplier),
        constant=constant,
        modifier_type=modifier_type,
        conditions=tuple(_condition_from_payload(source_stat, condition) for condition in raw_conditions),
        actor_conditions=tuple(
            _actor_condition_from_payload(source_stat, condition) for condition in raw_actor_conditions
        ),
        per_stat=_per_stat_from_payload(source_stat, raw_per_stat),
        percent_stat=_percent_stat_from_payload(source_stat, raw_percent_stat),
        skill_types=tuple(_skill_type_from_payload(source_stat, skill_type) for skill_type in raw_skill_types),
        multipliers=tuple(_multiplier_from_payload(source_stat, raw_multiplier) for raw_multiplier in raw_multipliers),
        thresholds=tuple(_threshold_from_payload(source_stat, threshold) for threshold in raw_thresholds),
        global_effects=tuple(_global_effect_from_payload(source_stat, effect) for effect in raw_global_effects),
        distance_ramps=tuple(_distance_ramp_from_payload(source_stat, ramp) for ramp in raw_distance_ramps),
        mod_flag_or=_mod_flag_or_from_payload(source_stat, raw_mod_flag_or),
        skill_flags=tuple(_skill_flag_from_payload(source_stat, flag) for flag in raw_skill_flags),
        flags=flags,
        keyword_flags=keyword_flags,
        base=float(base),
        list_modifier=_list_modifier_from_payload(source_stat, raw_list_modifier),
        list_data=_list_data_from_payload(source_stat, raw_list_data),
    )


def _condition_from_payload(source_stat: str, raw_condition: object) -> SkillStatCondition:
    if not isinstance(raw_condition, dict):
        raise GameDataError(f"Invalid condition for skill stat {source_stat!r}.")
    variable = raw_condition.get("variable")
    raw_variables = raw_condition.get("variables")
    negated = raw_condition.get("negated", False)
    if (
        not isinstance(negated, bool)
        or (variable is None) == (raw_variables is None)
        or (variable is not None and not isinstance(variable, str))
        or (
            raw_variables is not None
            and (
                not isinstance(raw_variables, list)
                or not raw_variables
                or not all(isinstance(candidate, str) for candidate in raw_variables)
            )
        )
    ):
        raise GameDataError(f"Invalid condition fields for skill stat {source_stat!r}.")
    if variable is not None:
        return SkillStatCondition(variable=variable, negated=negated)
    return SkillStatCondition(
        variable=raw_variables[0],
        alternatives=tuple(raw_variables[1:]),
        negated=negated,
    )


def _actor_condition_from_payload(source_stat: str, raw_condition: object) -> SkillStatActorCondition:
    if not isinstance(raw_condition, dict):
        raise GameDataError(f"Invalid ActorCondition tag for skill stat {source_stat!r}.")
    actor = raw_condition.get("actor")
    variable = raw_condition.get("variable")
    negated = raw_condition.get("negated", False)
    if not isinstance(actor, str) or not isinstance(variable, str) or not isinstance(negated, bool):
        raise GameDataError(f"Invalid ActorCondition fields for skill stat {source_stat!r}.")
    return SkillStatActorCondition(actor=actor, variable=variable, negated=negated)


def _skill_type_from_payload(source_stat: str, raw_skill_type: object) -> SkillStatSkillType:
    if isinstance(raw_skill_type, str):
        return SkillStatSkillType(name=raw_skill_type)
    if not isinstance(raw_skill_type, dict):
        raise GameDataError(f"Invalid SkillType tag for skill stat {source_stat!r}.")
    raw_names = raw_skill_type.get("names")
    negated = raw_skill_type.get("negated", False)
    if (
        not isinstance(raw_names, list)
        or not raw_names
        or not all(isinstance(name, str) for name in raw_names)
        or not isinstance(negated, bool)
    ):
        raise GameDataError(f"Invalid SkillType fields for skill stat {source_stat!r}.")
    return SkillStatSkillType(name=raw_names[0], alternatives=tuple(raw_names[1:]), negated=negated)


def _per_stat_from_payload(source_stat: str, raw_per_stat: object) -> SkillStatPerStat | None:
    if raw_per_stat is None:
        return None
    if not isinstance(raw_per_stat, dict):
        raise GameDataError(f"Invalid PerStat tag for skill stat {source_stat!r}.")
    stat = raw_per_stat.get("stat")
    raw_stat_list = raw_per_stat.get("statList")
    divisor = raw_per_stat.get("divisor", 1)
    limit = raw_per_stat.get("limit")
    limit_total = raw_per_stat.get("limitTotal", False)
    
    # Either stat or statList must be present, but not both
    if (stat is None) == (raw_stat_list is None):
        raise GameDataError(f"Invalid PerStat tag for skill stat {source_stat!r}.")
    
    if (
        isinstance(divisor, bool)
        or not isinstance(divisor, (int, float))
        or divisor == 0
        or not isinstance(limit_total, bool)
    ):
        raise GameDataError(f"Invalid PerStat fields for skill stat {source_stat!r}.")
    
    if stat is not None and not isinstance(stat, str):
        raise GameDataError(f"Invalid PerStat stat for skill stat {source_stat!r}.")
    
    stat_list: tuple[str, ...] = ()
    if raw_stat_list is not None:
        if not isinstance(raw_stat_list, list) or not all(isinstance(s, str) for s in raw_stat_list):
            raise GameDataError(f"Invalid PerStat statList for skill stat {source_stat!r}.")
        stat_list = tuple(raw_stat_list)
    
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, (int, float))):
        raise GameDataError(f"Invalid PerStat limit for skill stat {source_stat!r}.")
    
    return SkillStatPerStat(
        stat=stat,
        stat_list=stat_list,
        divisor=float(divisor),
        limit=float(limit) if limit is not None else None,
        limit_total=limit_total,
    )


def _percent_stat_from_payload(source_stat: str, raw_percent_stat: object) -> SkillStatPercentStat | None:
    if raw_percent_stat is None:
        return None
    if not isinstance(raw_percent_stat, dict):
        raise GameDataError(f"Invalid PercentStat tag for skill stat {source_stat!r}.")
    stat = raw_percent_stat.get("stat")
    percent = raw_percent_stat.get("percent", 1)
    if (
        not isinstance(stat, str)
        or isinstance(percent, bool)
        or not isinstance(percent, (int, float))
    ):
        raise GameDataError(f"Invalid PercentStat fields for skill stat {source_stat!r}.")
    return SkillStatPercentStat(stat=stat, percent=float(percent))


def _list_modifier_from_payload(source_stat: str, raw_list_modifier: object) -> SkillStatOutputRule | None:
    if raw_list_modifier is None:
        return None
    nested = _output_from_payload(source_stat, raw_list_modifier)
    if (
        nested.target != SkillStatTarget.MODIFIER
        or nested.modifier_type is None
        or nested.list_modifier is not None
    ):
        raise GameDataError(f"Invalid nested LIST modifier for skill stat {source_stat!r}.")
    return nested


def _list_data_from_payload(source_stat: str, raw_list_data: object) -> SkillStatListData | None:
    if raw_list_data is None:
        return None
    if not isinstance(raw_list_data, dict):
        raise GameDataError(f"Invalid LIST data for skill stat {source_stat!r}.")
    key = raw_list_data.get("key")
    keyword = raw_list_data.get("keyword")
    merge = raw_list_data.get("merge")
    if (
        not isinstance(key, str)
        or (keyword is not None and not isinstance(keyword, str))
        or (merge is not None and not isinstance(merge, str))
    ):
        raise GameDataError(f"Invalid LIST data fields for skill stat {source_stat!r}.")
    return SkillStatListData(key=key, keyword=keyword, merge=merge)


def _multiplier_from_payload(source_stat: str, raw_multiplier: object) -> SkillStatMultiplier:
    if not isinstance(raw_multiplier, dict):
        raise GameDataError(f"Invalid Multiplier tag for skill stat {source_stat!r}.")
    variable = raw_multiplier.get("variable")
    divisor = raw_multiplier.get("divisor", 1)
    limit = raw_multiplier.get("limit")
    if (
        not isinstance(variable, str)
        or isinstance(divisor, bool)
        or not isinstance(divisor, (int, float))
        or divisor == 0
        or (limit is not None and (isinstance(limit, bool) or not isinstance(limit, (int, float))))
    ):
        raise GameDataError(f"Invalid Multiplier fields for skill stat {source_stat!r}.")
    return SkillStatMultiplier(variable=variable, divisor=float(divisor), limit=float(limit) if limit is not None else None)


def _threshold_from_payload(source_stat: str, raw_threshold: object) -> SkillStatThreshold:
    if not isinstance(raw_threshold, dict):
        raise GameDataError(f"Invalid Threshold tag for skill stat {source_stat!r}.")
    threshold_type = raw_threshold.get("thresholdType")
    stat_or_var = raw_threshold.get("statOrVar")
    threshold = raw_threshold.get("threshold", 1)
    if (
        not isinstance(threshold_type, str)
        or not isinstance(stat_or_var, str)
        or isinstance(threshold, bool)
        or not isinstance(threshold, (int, float))
    ):
        raise GameDataError(f"Invalid Threshold fields for skill stat {source_stat!r}.")
    return SkillStatThreshold(threshold_type=threshold_type, stat_or_var=stat_or_var, threshold=float(threshold))


def _global_effect_from_payload(source_stat: str, raw_effect: object) -> SkillStatGlobalEffect:
    if not isinstance(raw_effect, dict):
        raise GameDataError(f"Invalid GlobalEffect tag for skill stat {source_stat!r}.")
    effect_type = raw_effect.get("effectType")
    effect_name = raw_effect.get("effectName")
    if not isinstance(effect_type, str) or (effect_name is not None and not isinstance(effect_name, str)):
        raise GameDataError(f"Invalid GlobalEffect fields for skill stat {source_stat!r}.")
    return SkillStatGlobalEffect(effect_type=effect_type, effect_name=effect_name)


def _distance_ramp_from_payload(source_stat: str, raw_ramp: object) -> SkillStatDistanceRamp:
    if not isinstance(raw_ramp, dict):
        raise GameDataError(f"Invalid DistanceRamp tag for skill stat {source_stat!r}.")
    raw_ramp_list = raw_ramp.get("ramp")
    if not isinstance(raw_ramp_list, list) or not raw_ramp_list:
        raise GameDataError(f"Invalid DistanceRamp ramp for skill stat {source_stat!r}.")
    ramp_pairs: list[tuple[float, float]] = []
    for pair in raw_ramp_list:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise GameDataError(f"Invalid DistanceRamp pair for skill stat {source_stat!r}.")
        try:
            dist = float(pair[0])
            val = float(pair[1])
            ramp_pairs.append((dist, val))
        except (TypeError, ValueError):
            raise GameDataError(f"Invalid DistanceRamp value for skill stat {source_stat!r}.")
    return SkillStatDistanceRamp(ramp=tuple(ramp_pairs))


def _mod_flag_or_from_payload(source_stat: str, raw_mod_flag_or: object) -> SkillStatModFlagOr | None:
    if raw_mod_flag_or is None:
        return None
    if isinstance(raw_mod_flag_or, bool) or not isinstance(raw_mod_flag_or, int) or raw_mod_flag_or < 0:
        raise GameDataError(f"Invalid ModFlagOr value for skill stat {source_stat!r}.")
    return SkillStatModFlagOr(flags=raw_mod_flag_or)


def _skill_flag_from_payload(source_stat: str, raw_flag: object) -> SkillStatSkillFlag:
    if not isinstance(raw_flag, str):
        raise GameDataError(f"Invalid skill flag for skill stat {source_stat!r}.")
    return SkillStatSkillFlag(flag=raw_flag)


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
    raise GameDataError("Unterminated SkillStatMap entry.")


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
    raise GameDataError("Unterminated string in SkillStatMap entry.")