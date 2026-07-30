import pytest

from pob_calc_service.build_document import BuildDocument
from pob_calc_service.configuration_modifiers import build_configuration_modifiers
from pob_calc_service.modifiers import Modifier, ModifierDatabase, ModifierQuery, ModifierType
from pob_calc_service.passive_modifiers import parse_passive_stat
from pob_calc_service.skill_modifiers import build_global_skill_modifiers


def _document(*, support_enabled: bool = True) -> BuildDocument:
    return BuildDocument.from_xml(
        f"""
        <PathOfBuilding>
            <Build level="99" className="Witch" />
            <Config>
                <Input name="useEnduranceCharges" boolean="true" />
            </Config>
            <Skills>
                <Skill enabled="true" slot="Gloves">
                    <Gem level="20" quality="20" enabled="true" skillId="EnduringCry" nameSpec="Enduring Cry" />
                    <Gem level="20" quality="0" enabled="{str(support_enabled).lower()}" skillId="SupportAdditionalCooldown" nameSpec="Second Wind" />
                </Skill>
            </Skills>
        </PathOfBuilding>
        """
    )


def test_skill_effect_duration_passive_is_parsed() -> None:
    parsed = parse_passive_stat("10% increased Skill Effect Duration", source="Passive")

    assert parsed == (Modifier("SkillDuration", ModifierType.INCREASED, 10, source="Passive"),)


def test_enduring_cry_applies_average_charge_scaled_buff() -> None:
    passives = ModifierDatabase()
    passives.add(Modifier("SkillDuration", ModifierType.INCREASED, 10, source="Passive"))
    configuration = build_configuration_modifiers(_document(), parent=passives)

    modifiers = build_global_skill_modifiers(_document(), parent=configuration)
    enduring_cry = ModifierQuery(source="Enduring Cry")

    assert modifiers.sum(ModifierType.BASE, "ElementalResist", query=enduring_cry) == pytest.approx(1.8525)
    assert modifiers.sum(ModifierType.BASE, "PhysicalDamageReduction", query=enduring_cry) == pytest.approx(1.8525)
    assert modifiers.sum(ModifierType.BASE, "ElementalResist") == pytest.approx(13.8525)
    assert modifiers.sum(ModifierType.BASE, "PhysicalDamageReduction") == pytest.approx(13.8525)


def test_disabled_second_wind_does_not_modify_enduring_cry_cooldown() -> None:
    passives = ModifierDatabase()
    passives.add(Modifier("SkillDuration", ModifierType.INCREASED, 10, source="Passive"))
    configuration = build_configuration_modifiers(_document(support_enabled=False), parent=passives)

    modifiers = build_global_skill_modifiers(
        _document(support_enabled=False),
        parent=configuration,
    )
    enduring_cry = ModifierQuery(source="Enduring Cry")

    assert modifiers.sum(ModifierType.BASE, "ElementalResist", query=enduring_cry) == pytest.approx(1.95)
