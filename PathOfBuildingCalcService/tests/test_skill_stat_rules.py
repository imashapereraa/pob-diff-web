from pathlib import Path

import pytest  # pyright: ignore[reportMissingImports]

from pob_calc_service.skill_stat_rules import (
    SkillStatRuleArtifact,
    SkillStatTarget,
    SkillStatValueSource,
    evaluate_skill_stat_flags,
    evaluate_skill_stat_modifiers,
    evaluate_skill_stat_properties,
    generate_skill_stat_rule_payload,
)
from pob_calc_service.modifiers import Modifier, ModifierGlobalEffect


SKILL_STAT_MAP = Path(__file__).resolve().parents[2] / "PathOfBuilding/src/Data/SkillStatMap.lua"
GLOBAL_DATA = Path(__file__).resolve().parents[2] / "PathOfBuilding/src/Data/Global.lua"


def test_generator_converts_complete_declarative_entries_and_rejects_tagged_entries() -> None:
    source = '''
return {
["base_duration"] = {
    skill("duration", nil),
    div = 1000,
},
["cannot_repeat"] = {
    flag("CannotRepeat"),
},
["stack_limit"] = {
    mod("StackLimit", "MIN", 1),
},
["tagged_damage"] = {
    mod("Damage", "INC", nil, 0, 0, { type = "Condition", var = "Active" }),
},
["not_dual_wielding_area"] = {
    mod("AreaOfEffect", "INC", nil, 0, 0, { type = "Condition", var = "DualWielding", neg = true }),
},
["complex_tagged_damage"] = {
    mod("Damage", "INC", nil, 0, 0, { type = "Condition", varList = { "One", "Two" } }),
},
["cold_per_int"] = {
    skill("ColdMin", nil, { type = "PerStat", stat = "Int", div = 10 }),
},
["limited_ward"] = {
    mod("CooldownRecovery", "INC", nil, 0, 0, { type = "PerStat", stat = "Ward", div = 100, limit = 400 }),
},
["triggerable_spell"] = {
    skill("triggered", true, { type = "SkillType", skillType = SkillType.Triggerable }),
},
["spell_damage"] = {
    mod("Damage", "INC", nil, 0, 0, { type = "SkillType", skillType = SkillType.Spell }),
},
["composed_spell_scaling"] = {
    mod("Damage", "INC", nil, 0, 0, { type = "Condition", var = "Active" }, { type = "SkillType", skillType = SkillType.Spell }, { type = "PerStat", stat = "Int", div = 10 }),
},
["power_charge_damage"] = {
    mod("Damage", "INC", nil, 0, 0, { type = "Multiplier", var = "PowerCharge", limit = 3 }),
},
["critical_against_shocked_enemy"] = {
    mod("CritChance", "INC", nil, 0, 0, { type = "ActorCondition", actor = "enemy", var = "Shocked" }),
},
["non_curse_aura"] = {
    mod("AuraEffect", "INC", nil, 0, 0, { type = "SkillType", skillType = SkillType.AppliesCurse, neg = true }),
},
["spell_or_ranged"] = {
    skill("triggered", true, { type = "SkillType", skillTypeList = {SkillType.Spell, SkillType.RangedAttack} }),
},
["claw_or_dagger"] = {
    mod("Damage", "INC", nil, 0, 0, { type = "Condition", varList = { "UsingClaw", "UsingDagger" } }),
},
}
'''

    payload = generate_skill_stat_rule_payload(source)
    artifact = SkillStatRuleArtifact.from_payload(payload)

    duration = artifact.rules["base_duration"].outputs[0]
    assert duration.target == SkillStatTarget.SKILL
    assert duration.value_source == SkillStatValueSource.INPUT
    assert duration.multiplier == pytest.approx(0.001)
    assert artifact.rules["cannot_repeat"].outputs[0].modifier_type == "FLAG"
    assert artifact.rules["stack_limit"].outputs[0].constant == 1
    assert artifact.rules["tagged_damage"].outputs[0].conditions[0].variable == "Active"
    assert artifact.rules["not_dual_wielding_area"].outputs[0].conditions[0].negated
    assert artifact.rules["cold_per_int"].outputs[0].per_stat.stat == "Int"
    assert artifact.rules["triggerable_spell"].outputs[0].skill_types[0].name == "Triggerable"
    composed = artifact.rules["composed_spell_scaling"].outputs[0]
    assert composed.conditions[0].variable == "Active"
    assert composed.skill_types[0].name == "Spell"
    assert composed.per_stat is not None and composed.per_stat.stat == "Int"
    power_charge = artifact.rules["power_charge_damage"].outputs[0]
    assert power_charge.multipliers[0].variable == "PowerCharge"
    assert power_charge.multipliers[0].limit == 3
    actor_condition = artifact.rules["critical_against_shocked_enemy"].outputs[0].actor_conditions[0]
    assert (actor_condition.actor, actor_condition.variable) == ("enemy", "Shocked")
    non_curse = artifact.rules["non_curse_aura"].outputs[0].skill_types[0]
    assert non_curse.name == "AppliesCurse" and non_curse.negated
    assert artifact.rules["spell_or_ranged"].outputs[0].skill_types[0].alternatives == ("RangedAttack",)
    assert artifact.rules["claw_or_dagger"].outputs[0].conditions[0].alternatives == ("UsingDagger",)
    # limited_ward is now supported (PerStat with limit)
    limited_ward = artifact.rules["limited_ward"].outputs[0]
    assert limited_ward.per_stat is not None and limited_ward.per_stat.stat == "Ward"
    assert limited_ward.per_stat.limit == 400
    # All entries are now supported
    assert artifact.unsupported_stats == ()
    assert artifact.unsupported_shapes == {}


def test_generator_extracts_known_rules_from_upstream_skill_stat_map() -> None:
    payload = generate_skill_stat_rule_payload(
        SKILL_STAT_MAP.read_text(encoding="utf-8"),
        global_source=GLOBAL_DATA.read_text(encoding="utf-8"),
    )
    artifact = SkillStatRuleArtifact.from_payload(payload)
    packaged_artifact = SkillStatRuleArtifact.load()

    cold_dot = artifact.rules["base_cold_damage_to_deal_per_minute"].outputs[0]
    assert cold_dot.name == "ColdDot"
    assert cold_dot.multiplier == pytest.approx(1 / 60)
    assert artifact.rules["spell_damage_modifiers_apply_to_skill_dot"].outputs[0].constant is True
    assert artifact.rules["critical_ailment_dot_multiplier_+"].outputs[0].conditions[0].variable == "CriticalStrike"
    assert len(artifact.rules) == 713
    # 100% coverage achieved
    assert artifact.unsupported_stats == ()
    assert artifact.unsupported_shapes == {}
    assert packaged_artifact.source_hash == artifact.source_hash
    assert packaged_artifact.rules == artifact.rules
    assert packaged_artifact.unsupported_stats == artifact.unsupported_stats
    assert packaged_artifact.unsupported_shapes == artifact.unsupported_shapes


def test_packaged_rules_evaluate_direct_skill_properties() -> None:
    artifact = SkillStatRuleArtifact.load()

    properties = evaluate_skill_stat_properties(
        {
            "base_skill_effect_duration": 1800,
            "base_cold_damage_to_deal_per_minute": 120,
            "spell_damage_modifiers_apply_to_skill_dot": 1,
        },
        artifact,
    )

    assert properties["duration"] == pytest.approx(1.8)
    assert properties["ColdDot"] == pytest.approx(2)
    assert properties["dotIsSpell"] is True


def test_packaged_rules_evaluate_direct_modifiers_and_flags() -> None:
    artifact = SkillStatRuleArtifact.load()

    modifiers = evaluate_skill_stat_modifiers(
        {
            "skill_buff_effect_+%": 25,
            "base_skill_reserve_life_instead_of_mana": 1,
            "cannot_poison_poisoned_enemies": 1,
        },
        artifact,
    )

    assert [(modifier.name, modifier.modifier_type, modifier.value) for modifier in modifiers] == [
        ("BuffEffect", "INC", 25),
        ("BloodMagicReserved", "FLAG", True),
        ("Condition:NonPoisonedOnly", "FLAG", True),
        ("PoisonStackLimit", "MIN", 1),
    ]


def test_condition_rules_require_explicit_matching_context() -> None:
    artifact = SkillStatRuleArtifact.load()
    stats = {
        "critical_ailment_dot_multiplier_+": 50,
        "area_of_effect_+%_while_not_dual_wielding": 20,
    }

    without_conditions = evaluate_skill_stat_modifiers(stats, artifact)
    matching = evaluate_skill_stat_modifiers(
        stats,
        artifact,
        conditions={"CriticalStrike": True, "DualWielding": False},
    )
    dual_wielding = evaluate_skill_stat_modifiers(
        stats,
        artifact,
        conditions={"CriticalStrike": True, "DualWielding": True},
    )

    assert [(modifier.name, modifier.value) for modifier in without_conditions] == [("AreaOfEffect", 20)]
    assert [(modifier.name, modifier.value) for modifier in matching] == [
        ("DotMultiplier", 50),
        ("AreaOfEffect", 20),
    ]
    assert [(modifier.name, modifier.value) for modifier in dual_wielding] == [("DotMultiplier", 50)]


def test_per_stat_rules_use_upstream_floor_semantics() -> None:
    artifact = SkillStatRuleArtifact.load()
    stats = {
        "spell_minimum_base_cold_damage_+_per_10_intelligence": 3,
        "area_of_effect_+%_per_50_strength": 2,
    }

    properties = evaluate_skill_stat_properties(
        stats,
        artifact,
        context_stats={"Int": 29, "Str": 149},
    )

    assert properties["ColdMin"] == 6
    assert properties["AreaOfEffect"] == 4


def test_skill_type_rules_require_matching_active_skill_type() -> None:
    artifact = SkillStatRuleArtifact.load()
    stats = {"spell_uncastable_if_triggerable": 1}

    no_match = evaluate_skill_stat_properties(stats, artifact, skill_types=frozenset({"Spell"}))
    match = evaluate_skill_stat_properties(
        stats,
        artifact,
        skill_types=frozenset({"Spell", "Triggerable"}),
    )

    assert no_match == {}
    assert match == {"triggered": True}


def test_composed_tags_match_all_upstream_requirements() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["composed_spell_scaling"] = {
    mod("Damage", "INC", nil, 0, 0, { type = "Condition", var = "Active" }, { type = "SkillType", skillType = SkillType.Spell }, { type = "PerStat", stat = "Int", div = 10 }),
},
}
'''
        )
    )
    stats = {"composed_spell_scaling": 3}

    no_condition = evaluate_skill_stat_modifiers(
        stats,
        artifact,
        context_stats={"Int": 39},
        skill_types=frozenset({"Spell"}),
    )
    matching = evaluate_skill_stat_modifiers(
        stats,
        artifact,
        conditions={"Active": True},
        context_stats={"Int": 39},
        skill_types=frozenset({"Spell"}),
    )
    wrong_type = evaluate_skill_stat_modifiers(
        stats,
        artifact,
        conditions={"Active": True},
        context_stats={"Int": 39},
        skill_types=frozenset({"Attack"}),
    )

    assert no_condition == ()
    assert [(modifier.name, modifier.value) for modifier in matching] == [("Damage", 9)]
    assert wrong_type == ()


def test_upstream_composed_skill_type_rule_matches_cospris_requirements() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(SKILL_STAT_MAP.read_text(encoding="utf-8"))
    )
    rule = artifact.rules["unique_cospris_malice_cold_spells_triggered"]

    assert len(rule.outputs) == 2
    assert all(
        {skill_type.name for skill_type in output.skill_types} == {"Triggerable", "Spell", "Cold"}
        for output in rule.outputs
    )
    properties = evaluate_skill_stat_properties(
        {"unique_cospris_malice_cold_spells_triggered": 1},
        artifact,
        skill_types=frozenset({"Triggerable", "Spell", "Cold"}),
    )

    assert properties == {"triggeredByCospris": True, "triggerOnCrit": True}


def test_multiplier_rules_use_upstream_floor_and_limit_semantics() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["power_charge_damage"] = {
    mod("Damage", "INC", nil, 0, 0, { type = "Multiplier", var = "PowerCharge", div = 2, limit = 3 }),
},
}
'''
        )
    )

    modifiers = evaluate_skill_stat_modifiers(
        {"power_charge_damage": 5},
        artifact,
        context_multipliers={"PowerCharge": 7},
    )

    assert [(modifier.name, modifier.value) for modifier in modifiers] == [("Damage", 15)]


def test_upstream_removable_charge_multiplier_rule_matches_skill_stat_map() -> None:
    artifact = SkillStatRuleArtifact.load()

    properties = evaluate_skill_stat_properties(
        {"spell_minimum_base_lightning_damage_per_removable_power_charge": 2},
        artifact,
        context_multipliers={"RemovablePowerCharge": 3},
    )

    assert properties == {"LightningMin": 6}


def test_actor_condition_rules_require_explicit_actor_context() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["critical_against_shocked_enemy"] = {
    mod("CritChance", "INC", nil, 0, 0, { type = "ActorCondition", actor = "enemy", var = "Shocked" }),
},
["cull_against_non_rare_enemy"] = {
    mod("CullPercent", "MAX", nil, 0, 0, { type = "ActorCondition", actor = "enemy", var = "RareOrUnique", neg = true }),
},
}
'''
        )
    )
    stats = {"critical_against_shocked_enemy": 20, "cull_against_non_rare_enemy": 10}

    no_actor = evaluate_skill_stat_modifiers(stats, artifact)
    matching = evaluate_skill_stat_modifiers(stats, artifact, actor_conditions={"enemy": {"Shocked": True}})
    rare_enemy = evaluate_skill_stat_modifiers(
        stats,
        artifact,
        actor_conditions={"enemy": {"Shocked": True, "RareOrUnique": True}},
    )

    assert [(modifier.name, modifier.value) for modifier in no_actor] == [("CullPercent", 10)]
    assert [(modifier.name, modifier.value) for modifier in matching] == [("CritChance", 20), ("CullPercent", 10)]
    assert [(modifier.name, modifier.value) for modifier in rare_enemy] == [("CritChance", 20)]


def test_upstream_shocked_enemy_actor_condition_matches_skill_stat_map() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(SKILL_STAT_MAP.read_text(encoding="utf-8"))
    )

    modifiers = evaluate_skill_stat_modifiers(
        {"critical_strike_chance_+%_vs_shocked_enemies": 25},
        artifact,
        actor_conditions={"enemy": {"Shocked": True}},
    )

    assert [(modifier.name, modifier.value) for modifier in modifiers] == [("CritChance", 25)]


def test_skill_type_negation_and_lists_match_upstream_semantics() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["non_curse_aura"] = {
    mod("AuraEffect", "INC", nil, 0, 0, { type = "SkillType", skillType = SkillType.AppliesCurse, neg = true }),
},
["spell_or_ranged"] = {
    skill("triggered", true, { type = "SkillType", skillTypeList = {SkillType.Spell, SkillType.RangedAttack} }),
},
}
'''
        )
    )

    non_curse = evaluate_skill_stat_modifiers(
        {"non_curse_aura": 15},
        artifact,
        skill_types=frozenset({"Aura"}),
    )
    curse = evaluate_skill_stat_modifiers(
        {"non_curse_aura": 15},
        artifact,
        skill_types=frozenset({"Aura", "AppliesCurse"}),
    )
    ranged = evaluate_skill_stat_properties(
        {"spell_or_ranged": 1},
        artifact,
        skill_types=frozenset({"RangedAttack"}),
    )

    assert [(modifier.name, modifier.value) for modifier in non_curse] == [("AuraEffect", 15)]
    assert curse == ()
    assert ranged == {"triggered": True}


def test_upstream_non_curse_aura_skill_type_rule_matches_skill_stat_map() -> None:
    artifact = SkillStatRuleArtifact.load()

    non_curse = evaluate_skill_stat_modifiers(
        {"non_curse_aura_effect_+%": 12},
        artifact,
        skill_types=frozenset({"Aura"}),
    )
    curse = evaluate_skill_stat_modifiers(
        {"non_curse_aura_effect_+%": 12},
        artifact,
        skill_types=frozenset({"Aura", "AppliesCurse"}),
    )

    assert [(modifier.name, modifier.value) for modifier in non_curse] == [("AuraEffect", 12)]
    assert curse == ()


def test_condition_lists_and_negation_match_upstream_semantics() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["claw_or_dagger"] = {
    mod("Damage", "INC", nil, 0, 0, { type = "Condition", varList = { "UsingClaw", "UsingDagger" } }),
},
["not_sword_or_axe"] = {
    mod("Damage", "INC", nil, 0, 0, { type = "Condition", varList = { "UsingSword", "UsingAxe" }, neg = true }),
},
}
'''
        )
    )
    stats = {"claw_or_dagger": 10, "not_sword_or_axe": 20}

    claw = evaluate_skill_stat_modifiers(stats, artifact, conditions={"UsingClaw": True})
    sword = evaluate_skill_stat_modifiers(stats, artifact, conditions={"UsingSword": True})

    assert [(modifier.name, modifier.value) for modifier in claw] == [("Damage", 10), ("Damage", 20)]
    assert [(modifier.name, modifier.value) for modifier in sword] == []


def test_upstream_nightblade_condition_lists_match_skill_stat_map() -> None:
    artifact = SkillStatRuleArtifact.load()
    stats = {"nightblade_elusive_grants_critical_strike_multiplier_+_to_supported_skills": 18}

    claw = evaluate_skill_stat_modifiers(stats, artifact, conditions={"UsingClaw": True})
    sword = evaluate_skill_stat_modifiers(stats, artifact, conditions={"UsingSword": True})

    assert [(modifier.name, modifier.value) for modifier in claw] == [("NightbladeElusiveCritMultiplier", 18)]
    assert sword == ()


def test_generator_resolves_symbolic_modifier_and_keyword_flags() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["spell_damage"] = {
    mod("Damage", "INC", nil, ModFlag.Spell, KeywordFlag.Cold),
},
}
''',
            global_source="""
ModFlag = { }
ModFlag.Spell = 0x00000002
KeywordFlag = { }
KeywordFlag.Cold = 0x00000040
""",
        )
    )

    modifiers = evaluate_skill_stat_modifiers({"spell_damage": 15}, artifact)

    assert [(modifier.name, modifier.value, modifier.flags, modifier.keyword_flags) for modifier in modifiers] == [
        ("Damage", 15, 0x00000002, 0x00000040),
    ]


def test_generator_resolves_literal_keyword_flag_unions() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["damage_with_hits_and_ailments"] = {
    mod("Damage", "INC", nil, 0, bit.bor(KeywordFlag.Hit, KeywordFlag.Ailment)),
},
}
''',
            global_source="""
KeywordFlag = { }
KeywordFlag.Hit = 0x00040000
KeywordFlag.Ailment = 0x00080000
""",
        )
    )

    modifiers = evaluate_skill_stat_modifiers({"damage_with_hits_and_ailments": 12}, artifact)

    assert [(modifier.name, modifier.keyword_flags) for modifier in modifiers] == [
        ("Damage", 0x000C0000),
    ]


def test_modifier_call_without_value_uses_input_stat() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["split_count"] = {
    mod("SplitCount", "BASE"),
},
}
'''
        )
    )

    modifiers = evaluate_skill_stat_modifiers({"split_count": 4}, artifact)

    assert [(modifier.name, modifier.value) for modifier in modifiers] == [("SplitCount", 4)]


def test_percent_stat_rules_use_upstream_percentage_semantics() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["added_damage_from_ward"] = {
    skill("PhysicalMin", nil, { type = "PercentStat", stat = "Ward", percent = 25 }),
},
}
'''
        )
    )

    properties = evaluate_skill_stat_properties(
        {"added_damage_from_ward": 4},
        artifact,
        context_stats={"Ward": 320},
    )

    assert properties == {"PhysicalMin": 320}


def test_map_value_base_and_literal_arithmetic_match_upstream_merge_semantics() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["fixed_cost"] = {
    mod("ManaCost", "MORE", nil),
    value = -100,
},
["additional_projectiles"] = {
    mod("ProjectileCount", "BASE", nil),
    base = -1,
},
["two_additional_traps"] = {
    mod("TrapThrowCount", "BASE", nil),
    div = 100 / 2,
},
}
'''
        )
    )

    modifiers = evaluate_skill_stat_modifiers(
        {"fixed_cost": 17, "additional_projectiles": 4, "two_additional_traps": 75},
        artifact,
    )

    assert [(modifier.name, modifier.value) for modifier in modifiers] == [
        ("ManaCost", -100),
        ("ProjectileCount", 3),
        ("TrapThrowCount", 1.5),
    ]


def test_empty_stat_map_entries_are_explicit_noop_rules() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["display_only"] = {
    -- Lua intentionally maps this stat to no modifiers.
},
}
'''
        )
    )

    assert artifact.rules["display_only"].outputs == ()
    assert evaluate_skill_stat_properties({"display_only": 1}, artifact) == {}
    assert evaluate_skill_stat_modifiers({"display_only": 1}, artifact) == ()


def test_list_modifier_rules_preserve_nested_minion_modifier() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["minion_damage"] = {
    mod("MinionModifier", "LIST", { mod = mod("Damage", "INC", nil, ModFlag.Melee) }),
},
}
''',
            global_source="""
ModFlag = { }
ModFlag.Melee = 0x00000100
""",
        )
    )

    modifiers = evaluate_skill_stat_modifiers({"minion_damage": 25}, artifact)

    assert len(modifiers) == 1
    parent = modifiers[0]
    assert (parent.name, parent.modifier_type) == ("MinionModifier", "LIST")
    assert isinstance(parent.value, Modifier)
    assert (parent.value.name, parent.value.modifier_type, parent.value.value, parent.value.flags) == (
        "Damage",
        "INC",
        25,
        0x00000100,
    )


def test_list_data_rules_preserve_supported_gem_property() -> None:
    artifact = SkillStatRuleArtifact.from_payload(
        generate_skill_stat_rule_payload(
            '''
return {
["supported_fire_level"] = {
    mod("SupportedGemProperty", "LIST", { keyword = "grants_active_skill", key = "level", value = nil }),
},
}
'''
        )
    )

    modifiers = evaluate_skill_stat_modifiers({"supported_fire_level": 2}, artifact)

    assert [(modifier.name, modifier.modifier_type, modifier.value) for modifier in modifiers] == [
        (
            "SupportedGemProperty",
            "LIST",
            {"key": "level", "value": 2, "keyword": "grants_active_skill"},
        )
    ]


def test_upstream_minion_damage_rule_preserves_nested_modifier() -> None:
    artifact = SkillStatRuleArtifact.load()

    modifiers = evaluate_skill_stat_modifiers({"minion_damage_+%": 35}, artifact)

    assert len(modifiers) == 1
    parent = modifiers[0]
    assert (parent.name, parent.modifier_type) == ("MinionModifier", "LIST")
    assert isinstance(parent.value, Modifier)
    assert (parent.value.name, parent.value.modifier_type, parent.value.value) == ("Damage", "INC", 35)


def test_upstream_ward_percent_stat_rule_matches_skill_stat_map() -> None:
    artifact = SkillStatRuleArtifact.load()

    properties = evaluate_skill_stat_properties(
        {"spell_minimum_base_physical_damage_%_of_ward": 2},
        artifact,
        context_stats={"Ward": 150},
    )

    assert properties == {"PhysicalMin": 3}


def test_upstream_cast_flagged_repeat_count_matches_global_data() -> None:
    artifact = SkillStatRuleArtifact.load()

    modifiers = evaluate_skill_stat_modifiers({"base_spell_repeat_count": 2}, artifact)

    assert [(modifier.name, modifier.value, modifier.flags, modifier.keyword_flags) for modifier in modifiers] == [
        ("RepeatCount", 2, 0x00000010, 0),
    ]


def test_upstream_per_stat_list_and_total_limit_match_mod_store_semantics() -> None:
    artifact = SkillStatRuleArtifact.load()

    shield_modifiers = evaluate_skill_stat_modifiers(
        {"off_hand_minimum_added_physical_damage_per_15_shield_armour_and_evasion_rating": 2},
        artifact,
        conditions={"OffHandAttack": True},
        context_stats={"ArmourOnWeapon 2": 150, "EvasionOnWeapon 2": 75},
    )
    limited_modifiers = evaluate_skill_stat_modifiers(
        {"cooldown_recovery_rate_+%_per_100_ward": 100},
        artifact,
        context_stats={"Ward": 500},
    )

    assert [(modifier.name, modifier.value) for modifier in shield_modifiers] == [("PhysicalMin", 30)]
    assert [(modifier.name, modifier.value) for modifier in limited_modifiers] == [("CooldownRecovery", 400)]


def test_upstream_threshold_tags_require_reaching_the_source_threshold() -> None:
    artifact = SkillStatRuleArtifact.load()

    below_rage = evaluate_skill_stat_modifiers(
        {"attack_speed_+%_with_atleast_20_rage": 15},
        artifact,
        context_multipliers={"Rage": 19},
    )
    at_rage = evaluate_skill_stat_modifiers(
        {"attack_speed_+%_with_atleast_20_rage": 15},
        artifact,
        context_multipliers={"Rage": 20},
    )
    before_pierce = evaluate_skill_stat_modifiers(
        {"projectile_damage_+%_if_pierced_enemy": 25},
        artifact,
        context_stats={"PiercedCount": 0},
    )
    after_pierce = evaluate_skill_stat_modifiers(
        {"projectile_damage_+%_if_pierced_enemy": 25},
        artifact,
        context_stats={"PiercedCount": 1},
    )

    assert below_rage == ()
    assert [(modifier.name, modifier.value) for modifier in at_rage] == [("Speed", 15)]
    assert before_pierce == ()
    assert [(modifier.name, modifier.value) for modifier in after_pierce] == [("Damage", 25)]


def test_upstream_distance_ramp_interpolates_and_requires_distance_context() -> None:
    artifact = SkillStatRuleArtifact.load()
    stats = {"shield_charge_damage_+%_maximum": 100}

    without_distance = evaluate_skill_stat_modifiers(stats, artifact)
    halfway = evaluate_skill_stat_modifiers(stats, artifact, skill_distance=30)
    maximum = evaluate_skill_stat_modifiers(stats, artifact, skill_distance=60)

    assert without_distance == ()
    assert [(modifier.name, modifier.value) for modifier in halfway] == [("Damage", 50)]
    assert [(modifier.name, modifier.value) for modifier in maximum] == [("Damage", 100)]


def test_upstream_mod_flag_or_requires_any_matching_query_flag() -> None:
    artifact = SkillStatRuleArtifact.load()
    output = artifact.rules["base_melee_attack_repeat_count"].outputs[0]
    assert output.mod_flag_or is not None
    matching_flag = output.mod_flag_or.flags & -output.mod_flag_or.flags

    without_flags = evaluate_skill_stat_modifiers({"base_melee_attack_repeat_count": 2}, artifact)
    with_flag = evaluate_skill_stat_modifiers(
        {"base_melee_attack_repeat_count": 2},
        artifact,
        query_flags=matching_flag,
    )

    assert without_flags == ()
    assert [(modifier.name, modifier.value) for modifier in with_flag] == [("RepeatCount", 2)]


def test_upstream_skill_flags_have_a_dedicated_typed_output() -> None:
    artifact = SkillStatRuleArtifact.load()

    flags = evaluate_skill_stat_flags(
        {"infinite_minion_duration": 1, "skill_can_fire_arrows": 1},
        artifact,
    )
    properties = evaluate_skill_stat_properties(
        {"infinite_minion_duration": 1, "skill_can_fire_arrows": 1},
        artifact,
    )

    assert flags == frozenset({"permanentMinion", "arrow"})
    assert properties == {}


def test_upstream_global_effect_metadata_is_preserved_on_modifiers() -> None:
    artifact = SkillStatRuleArtifact.load()

    modifiers = evaluate_skill_stat_modifiers(
        {"blind_effect_+%": 30, "elusive_effect_+%": 20},
        artifact,
    )

    assert [(modifier.name, modifier.global_effects) for modifier in modifiers] == [
        ("BlindEffect", (ModifierGlobalEffect("Debuff", "Vaal Blade Flurry"),)),
        ("ElusiveEffect", (ModifierGlobalEffect("Buff"),)),
    ]