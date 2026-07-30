from __future__ import annotations

import math
from dataclasses import dataclass

from .build_document import BuildDocument
from .build_modifiers import parse_equipped_items
from .game_data import ItemBase, ItemBaseCatalog
from .item_parser import ParsedItem
from .modifiers import Modifier, ModifierType


_DEFENCE_NAMES = frozenset(
    {
        "Armour",
        "Evasion",
        "EnergyShield",
        "Ward",
        "ArmourAndEvasion",
        "ArmourAndEnergyShield",
        "EvasionAndEnergyShield",
        "Defences",
    }
)


@dataclass(frozen=True, slots=True)
class ItemDefences:
    armour: int = 0
    evasion: int = 0
    energy_shield: int = 0
    ward: int = 0

    def __add__(self, other: "ItemDefences") -> "ItemDefences":
        return ItemDefences(
            armour=self.armour + other.armour,
            evasion=self.evasion + other.evasion,
            energy_shield=self.energy_shield + other.energy_shield,
            ward=self.ward + other.ward,
        )


def calculate_equipped_item_defences(
    document: BuildDocument,
    catalog: ItemBaseCatalog,
) -> dict[str, ItemDefences]:
    if document.active_item_set is None:
        return {}
    parsed_items = parse_equipped_items(document)
    tree_version = document.passive_spec.tree_version if document.passive_spec is not None else None
    item_bases = catalog.bases_for_version(tree_version)
    result: dict[str, ItemDefences] = {}
    for slot, item in parsed_items.items():
        if item.base_type is None:
            continue
        item_base = item_bases.get(item.base_type)
        if item_base is None or not item_base.armour:
            continue
        result[slot] = calculate_item_defences(item, item_base, tree_version=tree_version)
    return result


def calculate_item_defences(
    item: ParsedItem,
    item_base: ItemBase,
    *,
    tree_version: str | None = None,
) -> ItemDefences:
    quality_increased = item.quality if _uses_additive_quality(tree_version) else 0
    quality_multiplier = 1 if quality_increased else 1 + item.quality / 100
    return ItemDefences(
        armour=_calculate_defence(
            item,
            item_base,
            base_name="Armour",
            flat_names=("Armour", "ArmourAndEvasion", "ArmourAndEnergyShield"),
            increased_names=("Armour", "ArmourAndEvasion", "ArmourAndEnergyShield", "Defences"),
            quality_multiplier=quality_multiplier,
            quality_increased=quality_increased,
        ),
        evasion=_calculate_defence(
            item,
            item_base,
            base_name="Evasion",
            flat_names=("Evasion", "ArmourAndEvasion", "EvasionAndEnergyShield"),
            increased_names=("Evasion", "ArmourAndEvasion", "EvasionAndEnergyShield", "Defences"),
            quality_multiplier=quality_multiplier,
            quality_increased=quality_increased,
        ),
        energy_shield=_calculate_defence(
            item,
            item_base,
            base_name="EnergyShield",
            flat_names=("EnergyShield", "ArmourAndEnergyShield", "EvasionAndEnergyShield"),
            increased_names=("EnergyShield", "ArmourAndEnergyShield", "EvasionAndEnergyShield", "Defences"),
            quality_multiplier=quality_multiplier,
            quality_increased=quality_increased,
        ),
        ward=_calculate_defence(
            item,
            item_base,
            base_name="Ward",
            flat_names=("Ward",),
            increased_names=("Ward", "Defences"),
            quality_multiplier=quality_multiplier,
            quality_increased=quality_increased,
        ),
    )


def is_local_defence_modifier(modifier: Modifier, item_base: ItemBase) -> bool:
    return bool(item_base.armour) and modifier.name in _DEFENCE_NAMES and modifier.modifier_type in {
        ModifierType.BASE,
        ModifierType.INCREASED,
    }


def total_item_defences(defences_by_slot: dict[str, ItemDefences]) -> ItemDefences:
    total = ItemDefences()
    for defences in defences_by_slot.values():
        total += defences
    return total


def equipped_shield_block_chance(document: BuildDocument, catalog: ItemBaseCatalog) -> float:
    parsed_items = parse_equipped_items(document)
    tree_version = document.passive_spec.tree_version if document.passive_spec is not None else None
    item_bases = catalog.bases_for_version(tree_version)
    return sum(
        item_bases[item.base_type].armour.get("BlockChance", 0)
        for slot, item in parsed_items.items()
        if slot in {"Weapon 2", "Weapon 3"}
        and item.base_type is not None
        and item.base_type in item_bases
    )


def _calculate_defence(
    item: ParsedItem,
    item_base: ItemBase,
    *,
    base_name: str,
    flat_names: tuple[str, ...],
    increased_names: tuple[str, ...],
    quality_multiplier: float,
    quality_increased: float,
) -> int:
    base_minimum = item_base.armour.get(f"{base_name}BaseMin", 0)
    base_maximum = item_base.armour.get(f"{base_name}BaseMax", 0)
    base_value = base_minimum + _modifier_sum(item, ModifierType.BASE, (base_name,))
    cross_defence_flat = _modifier_sum(item, ModifierType.BASE, flat_names[1:])
    variance = base_maximum - base_minimum
    increased = _modifier_sum(item, ModifierType.INCREASED, increased_names) + quality_increased
    multiplier = (1 + increased / 100) * quality_multiplier
    percentile = item.defences.percentile(base_name)
    displayed = item.defences.displayed(base_name)
    if percentile is None and displayed is not None and displayed > 0 and variance > 0 and multiplier > 0:
        inferred = (displayed / multiplier - base_value) / variance
        percentile = _round_decimal(min(max(inferred, 0), 1), 4)
    if percentile is None:
        percentile = 1
    value = (base_value + cross_defence_flat + variance * percentile) * multiplier
    return math.floor(value + 0.5)


def _modifier_sum(item: ParsedItem, modifier_type: ModifierType, names: tuple[str, ...]) -> float:
    return sum(
        float(modifier.value)
        for modifier in item.modifiers
        if modifier.modifier_type == modifier_type
        and modifier.name in names
        and isinstance(modifier.value, (int, float))
        and not isinstance(modifier.value, bool)
    )


def _round_decimal(value: float, places: int) -> float:
    factor = 10 ** places
    return math.floor(value * factor + 0.5) / factor


def _uses_additive_quality(tree_version: str | None) -> bool:
    if tree_version is None:
        return False
    try:
        major, minor = (int(part) for part in tree_version.split("_", maxsplit=1))
    except ValueError:
        return False
    return (major, minor) < (3, 16)
