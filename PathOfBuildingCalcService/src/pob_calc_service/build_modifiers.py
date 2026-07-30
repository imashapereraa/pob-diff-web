from typing import Mapping

from .build_document import BuildDocument
from .game_data import ItemBase, ItemBaseCatalog
from .item_parser import ParsedItem, parse_item, parse_modifier_line
from .modifiers import Modifier, ModifierDatabase, ModifierType


_LOCAL_DEFENCE_NAMES = frozenset(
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


def parse_equipped_items(document: BuildDocument) -> dict[str, ParsedItem]:
    if document.active_item_set is None:
        return {}
    parsed_items: dict[str, ParsedItem] = {}
    for slot, item_id in document.active_item_set.slots.items():
        if item_id <= 0:
            continue
        raw_item = document.items.get(item_id)
        if raw_item is None:
            continue
        parsed_items[slot] = parse_item(raw_item, source=f"Item: {slot}")
    return parsed_items


def parse_socketed_jewels(document: BuildDocument) -> dict[int, ParsedItem]:
    if document.passive_spec is None:
        return {}
    parsed_jewels: dict[int, ParsedItem] = {}
    for node_id, item_id in document.passive_spec.jewels.items():
        if item_id <= 0:
            continue
        raw_item = document.items.get(item_id)
        if raw_item is None:
            continue
        parsed_jewels[node_id] = parse_item(raw_item, source=f"Jewel: {node_id}")
    return parsed_jewels


def build_static_item_modifiers(
    document: BuildDocument,
    catalog: ItemBaseCatalog | None = None,
    *,
    parent: ModifierDatabase | None = None,
    include_socketed_jewels: bool = False,
) -> ModifierDatabase:
    active_catalog = catalog or ItemBaseCatalog.load()
    modifiers = ModifierDatabase(parent)
    tree_version = document.passive_spec.tree_version if document.passive_spec is not None else None
    item_bases = active_catalog.bases_for_version(tree_version)
    active_items = tuple(parse_equipped_items(document).values())
    if include_socketed_jewels:
        active_items += tuple(parse_socketed_jewels(document).values())
    for item in active_items:
        item_base = _resolve_item_base(item, item_bases)
        modifiers.extend(
            modifier
            for modifier in item.modifiers
            if item_base is None or not is_local_defence_modifier(modifier, item_base)
        )
    return modifiers


def build_active_flask_modifiers(
    document: BuildDocument,
    catalog: ItemBaseCatalog | None = None,
    *,
    parent: ModifierDatabase | None = None,
) -> ModifierDatabase:
    modifiers = ModifierDatabase(parent)
    if document.active_item_set is None:
        return modifiers
    active_catalog = catalog or ItemBaseCatalog.load()
    tree_version = document.passive_spec.tree_version if document.passive_spec is not None else None
    item_bases = active_catalog.bases_for_version(tree_version)
    parsed_items = parse_equipped_items(document)
    for slot in document.active_item_set.active_flasks:
        item = parsed_items.get(slot)
        if item is None:
            continue
        item_base = _resolve_item_base(item, item_bases)
        if item_base is None:
            continue
        for buff in item_base.flask_buffs:
            modifiers.extend(parse_modifier_line(buff, source=f"Flask: {item_base.name}"))
    return modifiers


def _resolve_item_base(item: ParsedItem, item_bases: Mapping[str, ItemBase]) -> ItemBase | None:
    direct_match = item_bases.get(item.base_type or "")
    if direct_match is not None or item.name is None:
        return direct_match
    name_matches = tuple(
        item_base
        for base_name, item_base in item_bases.items()
        if base_name in item.name
    )
    if not name_matches:
        return None
    return max(name_matches, key=lambda item_base: len(item_base.name))


def is_local_defence_modifier(modifier: Modifier, item_base: ItemBase) -> bool:
    return bool(item_base.armour) and modifier.name in _LOCAL_DEFENCE_NAMES and modifier.modifier_type in {
        ModifierType.BASE,
        ModifierType.INCREASED,
    }
