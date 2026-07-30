import math
from typing import Any, Protocol

from .build_document import BuildDocument
from .build_modifiers import parse_equipped_items, parse_socketed_jewels
from .calculation_setup import build_static_player_modifiers
from .cluster_jewel_data import ClusterJewelCatalog
from .defences import calculate_block, calculate_defence_totals, calculate_elemental_and_chaos_taken_multipliers, calculate_energy_shield_recharge, calculate_physical_damage_reduction, calculate_recovery, calculate_resistances, calculate_resource_pools, calculate_spell_suppression
from .game_data import ItemBaseCatalog
from .item_defences import calculate_equipped_item_defences, equipped_shield_block_chance, total_item_defences
from .passive_data import PassiveTreeCatalog
from .passive_modifiers import parse_passive_modifiers
from .skill_data import SkillCatalog
from .skill_setup import select_active_skills


class CalculationEngine(Protocol):
    @property
    def ready(self) -> bool: ...

    async def start(self) -> None: ...

    async def stop(self) -> None: ...

    async def calculate(
        self,
        xml_text: str,
        *,
        request_id: str,
        physical_hit_damage: float | None = None,
    ) -> dict[str, Any]: ...


class PythonEngine:
    """Python-only engine for the statically supported calculation surface."""

    @property
    def ready(self) -> bool:
        return True

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    async def calculate(
        self,
        xml_text: str,
        *,
        request_id: str,
        physical_hit_damage: float | None = None,
    ) -> dict[str, Any]:
        document = BuildDocument.from_xml(xml_text)
        item_catalog = ItemBaseCatalog.load()
        passive_catalog = PassiveTreeCatalog.load()
        cluster_jewel_catalog = ClusterJewelCatalog.load()
        game_data_version = (
            document.passive_spec.tree_version
            if document.passive_spec is not None and document.passive_spec.tree_version is not None
            else item_catalog.live_version
        )
        modifiers = build_static_player_modifiers(
            document,
            item_catalog=item_catalog,
            passive_catalog=passive_catalog,
            cluster_jewel_catalog=cluster_jewel_catalog,
        )
        resources = calculate_resource_pools(modifiers)
        local_defences = total_item_defences(calculate_equipped_item_defences(document, item_catalog))
        defences = calculate_defence_totals(modifiers, local_defences)
        recovery = calculate_recovery(modifiers, resources, energy_shield=defences.energy_shield)
        energy_shield_recharge = calculate_energy_shield_recharge(
            modifiers,
            energy_shield=defences.energy_shield,
            life=resources.life,
        )
        resistances = calculate_resistances(modifiers, global_penalty=_resistance_penalty(document))
        taken_multipliers = calculate_elemental_and_chaos_taken_multipliers(modifiers, resistances)
        block = calculate_block(
            modifiers,
            shield_block_chance=equipped_shield_block_chance(document, item_catalog),
        )
        suppression = calculate_spell_suppression(modifiers)
        physical_reduction = (
            calculate_physical_damage_reduction(
                modifiers,
                armour=defences.armour,
                incoming_damage=physical_hit_damage,
            )
            if physical_hit_damage is not None
            else None
        )
        player = _json_safe(
            {
                "Life": resources.life,
                "Mana": resources.mana,
                "Armour": defences.armour,
                "Evasion": defences.evasion,
                "EnergyShield": defences.energy_shield,
                "Ward": defences.ward,
                "LifeRegen": recovery.life_regen,
                "ManaRegen": recovery.mana_regen,
                "EnergyShieldRegen": recovery.energy_shield_regen,
                "EnergyShieldRecharge": energy_shield_recharge.value,
                "EnergyShieldRechargeDelay": energy_shield_recharge.delay,
                **(
                    {"LifeRecharge": energy_shield_recharge.life_recharge}
                    if energy_shield_recharge.life_recharge is not None
                    else {}
                ),
                "BlockChance": block.attack.value,
                "BlockChanceOverCap": block.attack.over_cap,
                "SpellBlockChance": block.spell.value,
                "SpellBlockChanceOverCap": block.spell.over_cap,
                "SpellSuppressionChance": suppression.chance,
                "SpellSuppressionChanceOverCap": suppression.over_cap,
                "SpellSuppressionEffect": suppression.effect,
                **{
                    f"{damage_type}Resist": resistance.value
                    for damage_type, resistance in resistances.items()
                },
                **{
                    f"{damage_type}ResistTotal": resistance.total
                    for damage_type, resistance in resistances.items()
                },
                **{
                    f"{damage_type}TakenHitMult": multiplier
                    for damage_type, multiplier in taken_multipliers.items()
                },
                **(
                    {"PhysicalDamageReduction": physical_reduction.value}
                    if physical_reduction is not None
                    else {}
                ),
            }
        )
        active_skills = select_active_skills(document, SkillCatalog.load())
        selected_skills = tuple(
            skill
            for skill in active_skills
            if skill.socket_group_index == document.metadata.main_socket_group
        )
        warnings = [
            {
                "code": "partial_calculation",
                "message": "Only core player resources, defences, and resistances are currently calculated.",
            }
        ]
        warnings.extend(
            _unsupported_modifier_warnings(document, passive_catalog, cluster_jewel_catalog)
        )
        if not selected_skills:
            warnings.append(
                {
                    "code": "selected_skill_unavailable",
                    "message": "The configured main socket group has no supported active skill.",
                }
            )
        return {
            "schemaVersion": "v1",
            "calculationStatus": "partial",
            "gameDataVersion": game_data_version,
            "requestId": request_id,
            "skills": [
                {
                    "socketGroupIndex": skill.socket_group_index,
                    "label": skill.label,
                    "skillName": skill.skill.name,
                    "player": player,
                    "warnings": [
                        {
                            "code": "offence_not_calculated",
                            "message": "Skill offence, ailments, and full DPS are not yet supported.",
                        }
                    ],
                }
                for skill in selected_skills
            ],
            "warnings": warnings,
        }


def _json_safe(value: Any) -> Any:
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _resistance_penalty(document: BuildDocument) -> float:
    configured = document.configuration_inputs.get("resistancePenalty")
    if isinstance(configured, (int, float)) and not isinstance(configured, bool):
        return float(configured)
    return -60


def _unsupported_modifier_warnings(
    document: BuildDocument,
    passive_catalog: PassiveTreeCatalog,
    cluster_jewel_catalog: ClusterJewelCatalog,
) -> list[dict[str, str]]:
    parsed_items = (*parse_equipped_items(document).values(), *parse_socketed_jewels(document).values())
    item_count = sum(len(item.unsupported_lines) for item in parsed_items)
    passive_count = len(
        parse_passive_modifiers(
            document,
            passive_catalog,
            cluster_jewel_catalog,
        ).unsupported_stats
    )
    warnings: list[dict[str, str]] = []
    if item_count:
        warnings.append(
            {
                "code": "unsupported_item_modifiers",
                "message": f"{item_count} active item or jewel modifiers are not yet calculated.",
            }
        )
    if passive_count:
        warnings.append(
            {
                "code": "unsupported_passive_modifiers",
                "message": f"{passive_count} allocated passive modifiers are not yet calculated.",
            }
        )
    override_count = len(document.passive_spec.overrides) if document.passive_spec is not None else 0
    if override_count:
        warnings.append(
            {
                "code": "unsupported_passive_overrides",
                "message": f"{override_count} passive tree overrides are preserved but not calculated.",
            }
        )
    secondary_ascendancy = (
        document.passive_spec.secondary_ascendancy_class_id
        if document.passive_spec is not None
        else None
    )
    if secondary_ascendancy:
        warnings.append(
            {
                "code": "unsupported_secondary_ascendancy",
                "message": (
                    f"Secondary ascendancy class {secondary_ascendancy} is preserved "
                    "but not calculated."
                ),
            }
        )
    return warnings