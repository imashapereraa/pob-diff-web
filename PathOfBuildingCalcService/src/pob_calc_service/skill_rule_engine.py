from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Mapping

from .build_document import Gem
from .game_data import GameDataError
from .modifiers import Modifier, ModifierType, ModifierValue
from .skill_data import SkillDefinition


SKILL_RULE_SCHEMA_VERSION = 1


class RuleValueSource(StrEnum):
    CONSTANT = "constant"
    LEVEL_STAT = "level_stat"
    QUALITY = "quality"


@dataclass(frozen=True, slots=True)
class ModifierRule:
    name: str
    modifier_type: ModifierType
    value_source: RuleValueSource
    source_stat: str | None = None
    constant: ModifierValue | None = None
    multiplier: float = 1.0
    quality_id: str | None = None


@dataclass(frozen=True, slots=True)
class SkillRuleSet:
    identifier: str
    source: str
    modifiers: tuple[ModifierRule, ...]
    compatible_skill_ids: frozenset[str] | None = None

    def applies_to(self, skill_identifier: str) -> bool:
        return self.compatible_skill_ids is None or skill_identifier in self.compatible_skill_ids


@dataclass(frozen=True, slots=True)
class SkillRuleCatalog:
    active_skill_rules: Mapping[str, SkillRuleSet]
    support_rules: Mapping[str, SkillRuleSet]

    @classmethod
    def load(cls, path: Path | None = None) -> "SkillRuleCatalog":
        if path is None:
            resource = resources.files("pob_calc_service").joinpath("data/skill_rules.json")
            with resource.open("r", encoding="utf-8") as artifact_file:
                payload = json.load(artifact_file)
        else:
            payload = json.loads(path.read_text(encoding="utf-8"))
        return cls.from_payload(payload)

    @classmethod
    def from_payload(cls, payload: object) -> "SkillRuleCatalog":
        if not isinstance(payload, dict) or payload.get("schemaVersion") != SKILL_RULE_SCHEMA_VERSION:
            raise GameDataError("Unsupported skill-rule artifact schema.")
        return cls(
            active_skill_rules=_parse_rule_sets(payload.get("activeSkillRules"), "active skill"),
            support_rules=_parse_rule_sets(payload.get("supportRules"), "support"),
        )


@lru_cache(maxsize=1)
def load_skill_rule_catalog() -> SkillRuleCatalog:
    return SkillRuleCatalog.load()


def evaluate_rule_set(
    rule_set: SkillRuleSet,
    gem: Gem,
    definition: SkillDefinition,
) -> tuple[Modifier, ...]:
    stats = definition.level_stats(gem.level or 1)
    modifiers: list[Modifier] = []
    for rule in rule_set.modifiers:
        value = _rule_value(rule, gem, stats)
        if value is None:
            continue
        modifiers.append(
            Modifier(
                rule.name,
                rule.modifier_type,
                value,
                source=rule_set.source,
            )
        )
    return tuple(modifiers)


def _rule_value(
    rule: ModifierRule,
    gem: Gem,
    stats: dict[str, float | int],
) -> ModifierValue | None:
    if rule.quality_id is not None and gem.quality_id != rule.quality_id:
        return None
    if rule.value_source == RuleValueSource.CONSTANT:
        return rule.constant
    if rule.value_source == RuleValueSource.LEVEL_STAT:
        value = stats.get(rule.source_stat or "")
    else:
        value = gem.quality or 0
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value * rule.multiplier


def _parse_rule_sets(raw_rule_sets: object, label: str) -> dict[str, SkillRuleSet]:
    if not isinstance(raw_rule_sets, dict):
        raise GameDataError(f"The skill-rule artifact has invalid {label} rules.")
    return {
        identifier: _parse_rule_set(identifier, raw_rule_set)
        for identifier, raw_rule_set in raw_rule_sets.items()
        if isinstance(identifier, str)
    }


def _parse_rule_set(identifier: str, raw_rule_set: object) -> SkillRuleSet:
    if not isinstance(raw_rule_set, dict):
        raise GameDataError(f"Invalid skill rule set {identifier!r}.")
    source = raw_rule_set.get("source")
    raw_modifiers = raw_rule_set.get("modifiers")
    raw_compatible_ids = raw_rule_set.get("compatibleSkillIds")
    if not isinstance(source, str) or not isinstance(raw_modifiers, list):
        raise GameDataError(f"Incomplete skill rule set {identifier!r}.")
    if raw_compatible_ids is not None and (
        not isinstance(raw_compatible_ids, list)
        or not all(isinstance(skill_id, str) for skill_id in raw_compatible_ids)
    ):
        raise GameDataError(f"Invalid compatible skill IDs for {identifier!r}.")
    return SkillRuleSet(
        identifier=identifier,
        source=source,
        modifiers=tuple(_parse_modifier_rule(identifier, raw_rule) for raw_rule in raw_modifiers),
        compatible_skill_ids=(frozenset(raw_compatible_ids) if raw_compatible_ids is not None else None),
    )


def _parse_modifier_rule(identifier: str, raw_rule: object) -> ModifierRule:
    if not isinstance(raw_rule, dict):
        raise GameDataError(f"Invalid modifier in skill rule set {identifier!r}.")
    name = raw_rule.get("name")
    source_stat = raw_rule.get("sourceStat")
    multiplier = raw_rule.get("multiplier", 1)
    quality_id = raw_rule.get("qualityId")
    if (
        not isinstance(name, str)
        or (source_stat is not None and not isinstance(source_stat, str))
        or isinstance(multiplier, bool)
        or not isinstance(multiplier, (int, float))
        or (quality_id is not None and not isinstance(quality_id, str))
    ):
        raise GameDataError(f"Invalid modifier fields in skill rule set {identifier!r}.")
    try:
        modifier_type = ModifierType(raw_rule.get("modifierType"))
        value_source = RuleValueSource(raw_rule.get("valueSource"))
    except ValueError as exc:
        raise GameDataError(f"Unknown modifier type or value source in skill rule set {identifier!r}.") from exc
    constant = raw_rule.get("constant")
    if constant is not None and not isinstance(constant, (bool, int, float, str)):
        raise GameDataError(f"Invalid constant in skill rule set {identifier!r}.")
    return ModifierRule(
        name=name,
        modifier_type=modifier_type,
        value_source=value_source,
        source_stat=source_stat,
        constant=constant,
        multiplier=float(multiplier),
        quality_id=quality_id,
    )