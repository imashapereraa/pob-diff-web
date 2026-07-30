from __future__ import annotations

from dataclasses import dataclass
from math import floor
from typing import Mapping

from .modifiers import ModifierDatabase, ModifierType
from .skill_setup import ActiveSkill
from .skill_stat_rules import evaluate_skill_stat_properties


@dataclass(frozen=True, slots=True)
class SkillBaseValues:
    base_effectiveness: float | None
    incremental_effectiveness: float | None
    cold_minimum: float | None
    cold_maximum: float | None
    cold_damage_over_time_per_second: float | None
    duration_seconds: float | None
    cooldown_seconds: float | None


def extract_skill_base_values(active_skill: ActiveSkill) -> SkillBaseValues:
    stats = active_skill.skill.level_stats(active_skill.level)
    properties = evaluate_skill_stat_properties(stats, skill_types=active_skill.skill.skill_types)
    return SkillBaseValues(
        base_effectiveness=active_skill.skill.base_effectiveness,
        incremental_effectiveness=active_skill.skill.incremental_effectiveness,
        cold_minimum=_number(properties.get("ColdMin")),
        cold_maximum=_number(properties.get("ColdMax")),
        cold_damage_over_time_per_second=_number(properties.get("ColdDot")),
        duration_seconds=_number(properties.get("duration")),
        cooldown_seconds=_number(active_skill.skill.level(active_skill.level).cooldown),
    )


def effective_skill_level(active_skill: ActiveSkill, modifiers: ModifierDatabase) -> int:
    level_bonus = modifiers.sum(ModifierType.BASE, "GemLevel")
    if active_skill.skill.identifier == "FrostBoltNova":
        level_bonus += modifiers.sum(ModifierType.BASE, "GemLevelColdSpell")
    requested_level = active_skill.level + round(level_bonus)
    available_levels = active_skill.skill.levels
    return min(max(requested_level, min(available_levels)), max(available_levels))


def interpolate_skill_stats(
    active_skill: ActiveSkill,
    *,
    modifiers: ModifierDatabase | None = None,
    actor_level: int | None = None,
) -> Mapping[str, int | float]:
    skill_level = effective_skill_level(active_skill, modifiers) if modifiers is not None else active_skill.level
    level = active_skill.skill.level(skill_level)
    resolved_actor_level = actor_level or level.level_requirement or 1
    if resolved_actor_level < 1:
        raise ValueError("Actor level must be positive.")

    effectiveness: float | None = None
    stats: dict[str, int | float] = {}
    for index, (stat, value) in enumerate(zip(active_skill.skill.stats, level.values)):
        interpolation = level.stat_interpolation[index] if index < len(level.stat_interpolation) else 1
        if interpolation == 3:
            if effectiveness is None:
                effectiveness = _available_effectiveness(active_skill, resolved_actor_level)
            stats[stat] = _round(effectiveness * value)
        else:
            stats[stat] = value
    return stats


def interpolated_cold_dot_per_second(
    active_skill: ActiveSkill,
    *,
    modifiers: ModifierDatabase | None = None,
    actor_level: int | None = None,
) -> float | None:
    """Return the interpolated Cold DoT base value expressed per second."""

    stats = interpolate_skill_stats(
        active_skill,
        modifiers=modifiers,
        actor_level=actor_level,
    )
    return _number(
        evaluate_skill_stat_properties(stats, skill_types=active_skill.skill.skill_types).get("ColdDot")
    )


def _available_effectiveness(active_skill: ActiveSkill, actor_level: int) -> float:
    base_effectiveness = active_skill.skill.base_effectiveness or 1
    incremental_effectiveness = active_skill.skill.incremental_effectiveness or 0
    return (
        (3.885209 + 0.360246 * (actor_level - 1))
        * base_effectiveness
        * (1 + incremental_effectiveness) ** (actor_level - 1)
    )


def _round(value: float) -> int:
    return floor(value + 0.5)


def _number(value: object) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None