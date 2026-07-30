from __future__ import annotations

from .modifiers import ModifierDatabase
from .skill_rule_engine import evaluate_rule_set, load_skill_rule_catalog
from .skill_setup import ActiveSkill


def build_skill_modifiers(active_skill: ActiveSkill) -> ModifierDatabase:
    """Build modifiers from the declarative subset of ported skill rules."""

    catalog = load_skill_rule_catalog()
    modifiers = ModifierDatabase()
    active_rule = catalog.active_skill_rules.get(active_skill.skill.identifier)
    if active_rule is not None:
        modifiers.extend(evaluate_rule_set(active_rule, active_skill.gem, active_skill.skill))

    for identifier, support_gem in active_skill.supports.items():
        support_rule = catalog.support_rules.get(identifier)
        if support_rule is None or not support_rule.applies_to(active_skill.skill.identifier):
            continue
        modifiers.extend(
            evaluate_rule_set(
                support_rule,
                support_gem,
                active_skill.support_definitions[identifier],
            )
        )
    return modifiers