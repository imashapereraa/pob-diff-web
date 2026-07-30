from __future__ import annotations

import re
from dataclasses import dataclass, replace

from .build_document import BuildDocument
from .build_modifiers import parse_equipped_items, parse_socketed_jewels
from .cluster_jewel_data import ClusterJewelCatalog
from .cluster_jewel_nodes import generate_cluster_jewel_nodes
from .game_data import GameDataError
from .modifiers import Modifier, ModifierDatabase, ModifierType
from .passive_data import PassiveNode, PassiveTreeCatalog


_ADDED_STAT = re.compile(r"^\+(?P<value>\d+(?:\.\d+)?) to (?P<stat>.+)$", re.IGNORECASE)
_ADDED_PERCENT_STAT = re.compile(r"^\+(?P<value>\d+(?:\.\d+)?)% to (?P<stat>.+)$", re.IGNORECASE)
_INCREASED_STAT = re.compile(r"^(?P<value>\d+(?:\.\d+)?)% increased (?P<stat>.+)$", re.IGNORECASE)
_MORE_STAT = re.compile(r"^(?P<value>\d+(?:\.\d+)?)% more (?P<stat>.+)$", re.IGNORECASE)
_REGENERATE_PERCENT = re.compile(
    r"^Regenerate (?P<value>\d+(?:\.\d+)?)% of (?P<resource>Life|Mana|Energy Shield) per second$",
    re.IGNORECASE,
)

_BASE_STAT_NAMES: dict[str, tuple[str, ...]] = {
    "strength": ("Str",),
    "dexterity": ("Dex",),
    "intelligence": ("Int",),
    "strength and dexterity": ("Str", "Dex"),
    "strength and intelligence": ("Str", "Int"),
    "dexterity and intelligence": ("Dex", "Int"),
    "all attributes": ("Str", "Dex", "Int"),
    "maximum life": ("Life",),
    "maximum mana": ("Mana",),
    "maximum energy shield": ("EnergyShield",),
    "armour": ("Armour",),
    "evasion rating": ("Evasion",),
    "fire resistance": ("FireResist",),
    "cold resistance": ("ColdResist",),
    "lightning resistance": ("LightningResist",),
    "chaos resistance": ("ChaosResist",),
    "all elemental resistances": ("ElementalResist",),
    "all resistances": ("ElementalResist", "ChaosResist"),
    "cold damage over time multiplier": ("ColdDotMultiplier",),
    "damage over time multiplier": ("DotMultiplier",),
}

_INCREASED_STAT_NAMES: dict[str, tuple[str, ...]] = {
    "maximum life": ("Life",),
    "maximum mana": ("Mana",),
    "maximum energy shield": ("EnergyShield",),
    "armour": ("Armour",),
    "evasion rating": ("Evasion",),
    "damage": ("Damage",),
    "elemental damage": ("ElementalDamage",),
    "cold damage": ("ColdDamage",),
    "chaos damage": ("ChaosDamage",),
    "physical damage": ("PhysicalDamage",),
    "spell damage": ("SpellDamage",),
    "area damage": ("AreaDamage",),
    "damage over time": ("DamageOverTime",),
    "area of effect": ("AreaOfEffect",),
    "skill effect duration": ("SkillDuration",),
    "mana regeneration rate": ("ManaRegen",),
    "life recovery rate": ("LifeRecoveryRate",),
    "mana recovery rate": ("ManaRecoveryRate",),
    "energy shield recovery rate": ("EnergyShieldRecoveryRate",),
    "recovery rate of life, mana and energy shield": (
        "LifeRecoveryRate",
        "ManaRecoveryRate",
        "EnergyShieldRecoveryRate",
    ),
    "effect of non-curse auras from your skills": ("NonCurseAuraEffect",),
    "energy shield recharge rate": ("EnergyShieldRecharge",),
    "effect of cold ailments": ("ColdAilmentEffect",),
    "effect of your curses": ("CurseEffect",),
}

_MORE_STAT_NAMES: dict[str, tuple[str, ...]] = {
    "cold damage": ("ColdDamage",),
    "elemental damage": ("ElementalDamage",),
    "damage": ("Damage",),
}

_FLAG_STATS: dict[str, str] = {
    "Maximum Life becomes 1, Immune to Chaos Damage": "ChaosInoculation",
    "Cannot be Chilled": "CannotBeChilled",
    "Cannot be Frozen": "CannotBeFrozen",
}


@dataclass(frozen=True, slots=True)
class ParsedPassiveModifiers:
    modifiers: tuple[Modifier, ...]
    unsupported_stats: tuple[str, ...]


def parse_passive_modifiers(
    document: BuildDocument,
    catalog: PassiveTreeCatalog,
    cluster_catalog: ClusterJewelCatalog | None = None,
) -> ParsedPassiveModifiers:
    if document.passive_spec is None:
        return ParsedPassiveModifiers((), ())
    tree_version = document.passive_spec.tree_version
    generated = generate_cluster_jewel_nodes(
        document,
        catalog,
        cluster_catalog or ClusterJewelCatalog.load(),
    )
    nodes = list(catalog.allocated_nodes(document.passive_spec, generated.nodes))
    for selection in document.passive_spec.mastery_selections:
        mastery = catalog.require_node(tree_version, selection.node_id)
        effect = next(
            (
                candidate
                for candidate in mastery.mastery_effects
                if candidate.identifier == selection.effect_id
            ),
            None,
        )
        if effect is None:
            raise GameDataError(
                f"Unknown mastery effect {selection.effect_id} for passive node {selection.node_id}."
            )
        nodes.append(replace(mastery, stats=effect.stats))
    active_items = (*parse_equipped_items(document).values(), *parse_socketed_jewels(document).values())
    for item in active_items:
        for passive_name in item.allocated_passives:
            nodes.append(catalog.require_unique_named_node(tree_version, passive_name))

    unique_nodes: dict[int, PassiveNode] = {node.identifier: node for node in nodes}
    modifiers: list[Modifier] = []
    unsupported_stats: list[str] = []
    for node in unique_nodes.values():
        source = f"Passive: {node.name}"
        for stat in node.stats:
            parsed = parse_passive_stat(stat, source=source)
            if parsed:
                modifiers.extend(_apply_passive_skill_effect(parsed, node.passive_skill_effect))
            else:
                unsupported_stats.append(stat)
    return ParsedPassiveModifiers(tuple(modifiers), tuple(unsupported_stats))


def build_static_passive_modifiers(
    document: BuildDocument,
    catalog: PassiveTreeCatalog | None = None,
    cluster_catalog: ClusterJewelCatalog | None = None,
    *,
    parent: ModifierDatabase | None = None,
) -> ModifierDatabase:
    active_catalog = catalog or PassiveTreeCatalog.load()
    parsed = parse_passive_modifiers(document, active_catalog, cluster_catalog)
    modifiers = ModifierDatabase(parent)
    modifiers.extend(parsed.modifiers)
    return modifiers


def _apply_passive_skill_effect(
    modifiers: tuple[Modifier, ...],
    increased_effect: float,
) -> tuple[Modifier, ...]:
    if not increased_effect:
        return modifiers
    multiplier = 1 + increased_effect / 100
    return tuple(
        replace(modifier, value=float(modifier.value) * multiplier)
        if isinstance(modifier.value, (int, float)) and not isinstance(modifier.value, bool)
        else modifier
        for modifier in modifiers
    )


def parse_passive_stat(stat: str, *, source: str) -> tuple[Modifier, ...]:
    flag_name = _FLAG_STATS.get(stat)
    if flag_name is not None:
        return (Modifier(flag_name, ModifierType.FLAG, True, source=source),)

    regenerate_percent = _REGENERATE_PERCENT.fullmatch(stat)
    if regenerate_percent:
        resource = regenerate_percent["resource"].title().replace(" ", "")
        return (
            Modifier(
                f"{resource}RegenPercent",
                ModifierType.BASE,
                float(regenerate_percent["value"]),
                source=source,
            ),
        )

    added = _ADDED_STAT.fullmatch(stat)
    if added:
        return _numeric_modifiers(added["value"], added["stat"], _BASE_STAT_NAMES, ModifierType.BASE, source)

    added_percent = _ADDED_PERCENT_STAT.fullmatch(stat)
    if added_percent:
        return _numeric_modifiers(
            added_percent["value"],
            added_percent["stat"],
            _BASE_STAT_NAMES,
            ModifierType.BASE,
            source,
        )

    increased = _INCREASED_STAT.fullmatch(stat)
    if increased:
        return _numeric_modifiers(
            increased["value"],
            increased["stat"],
            _INCREASED_STAT_NAMES,
            ModifierType.INCREASED,
            source,
        )

    more = _MORE_STAT.fullmatch(stat)
    if more:
        return _numeric_modifiers(more["value"], more["stat"], _MORE_STAT_NAMES, ModifierType.MORE, source)
    return ()


def _numeric_modifiers(
    value: str,
    stat: str,
    names: dict[str, tuple[str, ...]],
    modifier_type: ModifierType,
    source: str,
) -> tuple[Modifier, ...]:
    modifier_names = names.get(stat.lower())
    if modifier_names is None:
        return ()
    numeric_value = float(value)
    return tuple(
        Modifier(name, modifier_type, numeric_value, source=source)
        for name in modifier_names
    )
