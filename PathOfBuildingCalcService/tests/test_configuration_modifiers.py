from pob_calc_service.build_document import BuildDocument
from pob_calc_service.configuration_modifiers import build_configuration_modifiers
from pob_calc_service.modifiers import ModifierType


def _document(*, use_endurance_charges: bool) -> BuildDocument:
    value = str(use_endurance_charges).lower()
    return BuildDocument.from_xml(
        f"""
        <PathOfBuilding>
            <Build level="1" className="Witch" />
            <Config>
                <Input name="useEnduranceCharges" boolean="{value}" />
            </Config>
        </PathOfBuilding>
        """
    )


def test_endurance_charge_configuration_adds_compatibility_base_effects() -> None:
    modifiers = build_configuration_modifiers(_document(use_endurance_charges=True))

    assert modifiers.sum(ModifierType.BASE, "EnduranceChargesMax") == 3
    assert modifiers.sum(ModifierType.BASE, "EnduranceCharges") == 3
    assert modifiers.sum(ModifierType.BASE, "ElementalResist") == 12
    assert modifiers.sum(ModifierType.BASE, "PhysicalDamageReduction") == 12


def test_endurance_charge_effects_require_configuration_toggle() -> None:
    modifiers = build_configuration_modifiers(_document(use_endurance_charges=False))

    assert modifiers.sum(ModifierType.BASE, "EnduranceChargesMax") == 3
    assert modifiers.sum(ModifierType.BASE, "EnduranceCharges") == 0
    assert modifiers.sum(ModifierType.BASE, "ElementalResist") == 0
    assert modifiers.sum(ModifierType.BASE, "PhysicalDamageReduction") == 0


def test_fortification_configuration_applies_less_damage_taken_from_hits() -> None:
    document = BuildDocument.from_xml(
        """
        <PathOfBuilding>
            <Build level="1" className="Witch" />
            <Config><Input name="buffFortification" boolean="true" /></Config>
        </PathOfBuilding>
        """
    )

    modifiers = build_configuration_modifiers(document)

    assert modifiers.more("DamageTakenWhenHit") == 0.8
