from __future__ import annotations

from .build_document import BuildDocument
from .character_data import CharacterDataCatalog
from .game_data import GameDataError
from .modifiers import Modifier, ModifierDatabase, ModifierType


def build_character_base_modifiers(
    document: BuildDocument,
    catalog: CharacterDataCatalog,
) -> ModifierDatabase:
    class_name = document.metadata.class_name
    if class_name is None:
        raise GameDataError("The build has no character class.")
    tree_version = document.passive_spec.tree_version if document.passive_spec is not None else None
    class_base = catalog.require_class(tree_version, class_name)
    level = min(max(document.metadata.level, 1), 100)
    constants = catalog.constants

    modifiers = ModifierDatabase()
    modifiers.extend(
        (
            Modifier("Str", ModifierType.BASE, class_base.strength, source="Base"),
            Modifier("Dex", ModifierType.BASE, class_base.dexterity, source="Base"),
            Modifier("Int", ModifierType.BASE, class_base.intelligence, source="Base"),
            Modifier("Life", ModifierType.BASE, constants.life_per_level * level + 38, source="Base"),
            Modifier("Mana", ModifierType.BASE, constants.mana_per_level * level + 34, source="Base"),
            Modifier(
                "ManaRegenPerMana",
                ModifierType.BASE,
                constants.mana_regeneration_rate_per_minute_percent / 6_000,
                source="Base",
            ),
            Modifier("Evasion", ModifierType.BASE, constants.base_evasion, source="Base"),
            Modifier("Accuracy", ModifierType.BASE, constants.accuracy_per_level * level, source="Base"),
        )
    )
    return modifiers
