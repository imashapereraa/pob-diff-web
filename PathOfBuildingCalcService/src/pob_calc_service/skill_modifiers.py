from __future__ import annotations

import math

from .build_document import BuildDocument, Gem, SocketGroup
from .modifiers import Modifier, ModifierDatabase, ModifierType
from .skill_data import SkillCatalog


_ENDURING_CRY_BASE_DURATION = 2.0
_ENDURING_CRY_BASE_COOLDOWN = 8.0
_ENDURING_CRY_EFFECT_PER_CHARGE = 2.0
_SECOND_WIND_COOLDOWN_SPEED_PER_QUALITY = 0.25


def build_global_skill_modifiers(
    document: BuildDocument,
    *,
    parent: ModifierDatabase | None = None,
    skill_catalog: SkillCatalog | None = None,
) -> ModifierDatabase:
    modifiers = ModifierDatabase(parent)
    if _uses_compatibility_enduring_cry(document):
        for group in document.socket_groups:
            if not group.enabled:
                continue
            enduring_cry = next(
                (gem for gem in group.gems if gem.enabled and gem.skill_id == "EnduringCry"),
                None,
            )
            if enduring_cry is not None:
                _add_enduring_cry_buff(modifiers, group, enduring_cry)
                break
    _add_global_mana_regeneration(modifiers, document, skill_catalog or SkillCatalog.load())
    return modifiers


def _add_global_mana_regeneration(
    modifiers: ModifierDatabase,
    document: BuildDocument,
    catalog: SkillCatalog,
) -> None:
    tree_version = document.passive_spec.tree_version if document.passive_spec is not None else None
    aura_effect = 1 + modifiers.sum(ModifierType.INCREASED, "NonCurseAuraEffect") / 100
    for group in document.socket_groups:
        if not group.enabled:
            continue
        for gem in group.gems:
            if not gem.enabled or gem.skill_id not in {"Clarity", "SupportArcaneSurge"}:
                continue
            skill = catalog.require(gem.skill_id, tree_version)
            level_stats = skill.level_stats(gem.level or 1)
            if gem.skill_id == "Clarity":
                mana_regen_per_minute = level_stats.get("base_mana_regeneration_rate_per_minute", 0)
                modifiers.add(
                    Modifier(
                        "ManaRegen",
                        ModifierType.BASE,
                        float(mana_regen_per_minute) * aura_effect / 60,
                        source="Clarity",
                    )
                )
            else:
                mana_regen = level_stats.get("support_arcane_surge_mana_regeneration_rate_+%", 0)
                modifiers.add(
                    Modifier("ManaRegen", ModifierType.INCREASED, float(mana_regen), source="Arcane Surge")
                )


def _uses_compatibility_enduring_cry(document: BuildDocument) -> bool:
    tree_version = document.passive_spec.tree_version if document.passive_spec is not None else None
    return tree_version in (None, "3_13")


def _add_enduring_cry_buff(
    modifiers: ModifierDatabase,
    group: SocketGroup,
    enduring_cry: Gem,
) -> None:
    endurance_charges = modifiers.sum(ModifierType.BASE, "EnduranceCharges")
    if endurance_charges <= 0:
        return

    duration_increase = modifiers.sum(ModifierType.INCREASED, "SkillDuration")
    duration_increase += enduring_cry.quality or 0
    full_duration = _ENDURING_CRY_BASE_DURATION * (1 + duration_increase / 100)

    cooldown_speed = modifiers.sum(ModifierType.INCREASED, "CooldownRecovery")
    second_wind = next(
        (gem for gem in group.gems if gem.enabled and gem.skill_id == "SupportAdditionalCooldown"),
        None,
    )
    if second_wind is not None:
        cooldown_speed += _compatibility_second_wind_cooldown_speed(second_wind)
    cooldown_rate = max(1 + cooldown_speed / 100, 0)
    uptime = min(full_duration / (_ENDURING_CRY_BASE_COOLDOWN / cooldown_rate), 1) if cooldown_rate else 0

    buff_effect = 1 + modifiers.sum(ModifierType.INCREASED, "BuffEffect") / 100
    effect_per_charge = math.floor(_ENDURING_CRY_EFFECT_PER_CHARGE * buff_effect)
    average_effect = effect_per_charge * endurance_charges * uptime
    modifiers.extend(
        (
            Modifier("ElementalResist", ModifierType.BASE, average_effect, source="Enduring Cry"),
            Modifier(
                "PhysicalDamageReduction",
                ModifierType.BASE,
                average_effect,
                source="Enduring Cry",
            ),
        )
    )


def _compatibility_second_wind_cooldown_speed(gem: Gem) -> float:
    level = gem.level or 1
    level_cooldown_speed = level - 25
    quality_cooldown_speed = (gem.quality or 0) * _SECOND_WIND_COOLDOWN_SPEED_PER_QUALITY
    return level_cooldown_speed + quality_cooldown_speed
