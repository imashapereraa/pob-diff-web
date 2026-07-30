from __future__ import annotations

import math

from .build_document import BuildDocument
from .build_modifiers import build_active_flask_modifiers, build_static_item_modifiers
from .character_data import CharacterDataCatalog
from .character_setup import build_character_base_modifiers
from .cluster_jewel_data import ClusterJewelCatalog
from .configuration_modifiers import build_configuration_modifiers
from .game_data import ItemBaseCatalog
from .modifiers import Modifier, ModifierDatabase, ModifierType
from .passive_data import PassiveTreeCatalog
from .passive_modifiers import build_static_passive_modifiers
from .skill_modifiers import build_global_skill_modifiers


def build_static_player_modifiers(
    document: BuildDocument,
    *,
    character_catalog: CharacterDataCatalog | None = None,
    item_catalog: ItemBaseCatalog | None = None,
    passive_catalog: PassiveTreeCatalog | None = None,
    cluster_jewel_catalog: ClusterJewelCatalog | None = None,
) -> ModifierDatabase:
    active_item_catalog = item_catalog or ItemBaseCatalog.load()
    character_modifiers = build_character_base_modifiers(
        document,
        character_catalog or CharacterDataCatalog.load(),
    )
    passive_modifiers = build_static_passive_modifiers(
        document,
        passive_catalog or PassiveTreeCatalog.load(),
        cluster_jewel_catalog,
        parent=character_modifiers,
    )
    item_modifiers = build_static_item_modifiers(
        document,
        active_item_catalog,
        parent=passive_modifiers,
        include_socketed_jewels=True,
    )
    flask_modifiers = build_active_flask_modifiers(
        document,
        active_item_catalog,
        parent=item_modifiers,
    )
    configuration_modifiers = build_configuration_modifiers(
        document,
        parent=flask_modifiers,
    )
    modifiers = build_global_skill_modifiers(
        document,
        parent=configuration_modifiers,
    )
    _add_attribute_bonuses(document, modifiers)
    return modifiers


def _add_attribute_bonuses(document: BuildDocument, modifiers: ModifierDatabase) -> None:
    if modifiers.flag("NoAttributeBonuses"):
        return
    strength = modifiers.sum(ModifierType.BASE, "Str")
    dexterity = modifiers.sum(ModifierType.BASE, "Dex")
    intelligence = modifiers.sum(ModifierType.BASE, "Int")
    if not modifiers.flag("NoStrengthAttributeBonuses", "NoStrBonusToLife"):
        modifiers.add(Modifier("Life", ModifierType.BASE, math.floor(strength / 2), source="Strength"))
    if not modifiers.flag("NoDexterityAttributeBonuses", "NoDexBonusToEvasion"):
        modifiers.add(Modifier("Evasion", ModifierType.INCREASED, math.floor(dexterity / 5), source="Dexterity"))
    if not modifiers.flag("NoIntelligenceAttributeBonuses", "NoIntBonusToMana"):
        modifiers.add(Modifier("Mana", ModifierType.BASE, math.floor(intelligence / 2), source="Intelligence"))
    if not modifiers.flag("NoIntelligenceAttributeBonuses", "NoIntBonusToES"):
        modifiers.add(
            Modifier(
                "EnergyShield",
                ModifierType.INCREASED,
                _intelligence_energy_shield_bonus(document, intelligence),
                source="Intelligence",
            )
        )


def _intelligence_energy_shield_bonus(document: BuildDocument, intelligence: float) -> int:
    tree_version = document.passive_spec.tree_version if document.passive_spec is not None else None
    if tree_version == "3_13":
        return round(intelligence / 5)
    return math.floor(intelligence / 10)
