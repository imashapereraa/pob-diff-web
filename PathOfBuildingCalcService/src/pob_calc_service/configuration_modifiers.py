from __future__ import annotations

from .build_document import BuildDocument
from .modifiers import Modifier, ModifierDatabase, ModifierType


_BASE_MAXIMUM_ENDURANCE_CHARGES = 3
_ELEMENTAL_RESISTANCE_PER_ENDURANCE_CHARGE = 4
_PHYSICAL_DAMAGE_REDUCTION_PER_ENDURANCE_CHARGE = 4
_FORTIFICATION_DAMAGE_TAKEN_LESS = -20


def build_configuration_modifiers(
    document: BuildDocument,
    *,
    parent: ModifierDatabase | None = None,
) -> ModifierDatabase:
    modifiers = ModifierDatabase(parent)
    modifiers.add(
        Modifier(
            "EnduranceChargesMax",
            ModifierType.BASE,
            _BASE_MAXIMUM_ENDURANCE_CHARGES,
            source="Base",
        )
    )
    if document.configuration_inputs.get("buffFortification") is True:
        modifiers.add(
            Modifier(
                "DamageTakenWhenHit",
                ModifierType.MORE,
                _FORTIFICATION_DAMAGE_TAKEN_LESS,
                source="Fortification",
            )
        )
    if document.configuration_inputs.get("useEnduranceCharges") is not True:
        return modifiers

    endurance_charges = modifiers.sum(ModifierType.BASE, "EnduranceChargesMax")
    modifiers.extend(
        (
            Modifier("EnduranceCharges", ModifierType.BASE, endurance_charges, source="Config"),
            Modifier(
                "ElementalResist",
                ModifierType.BASE,
                endurance_charges * _ELEMENTAL_RESISTANCE_PER_ENDURANCE_CHARGE,
                source="Endurance Charges",
            ),
            Modifier(
                "PhysicalDamageReduction",
                ModifierType.BASE,
                endurance_charges * _PHYSICAL_DAMAGE_REDUCTION_PER_ENDURANCE_CHARGE,
                source="Endurance Charges",
            ),
        )
    )
    return modifiers
