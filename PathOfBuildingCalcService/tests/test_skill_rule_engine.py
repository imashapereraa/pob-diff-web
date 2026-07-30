import pytest

from pob_calc_service.game_data import GameDataError
from pob_calc_service.modifiers import ModifierType
from pob_calc_service.skill_rule_engine import RuleValueSource, SkillRuleCatalog


def test_packaged_skill_rule_catalog_loads_typed_vortex_rules() -> None:
    catalog = SkillRuleCatalog.load()

    vortex_rule = catalog.active_skill_rules["FrostBoltNova"]
    controlled_destruction = catalog.support_rules["SupportControlledDestruction"]

    assert vortex_rule.modifiers[0].modifier_type == ModifierType.FLAG
    assert vortex_rule.modifiers[0].value_source == RuleValueSource.CONSTANT
    assert controlled_destruction.applies_to("FrostBoltNova")
    assert not controlled_destruction.applies_to("Fireball")


def test_skill_rule_catalog_rejects_unknown_value_sources() -> None:
    payload = {
        "schemaVersion": 1,
        "activeSkillRules": {
            "Example": {
                "source": "Example",
                "modifiers": [
                    {
                        "name": "Damage",
                        "modifierType": "MORE",
                        "valueSource": "lua_callback",
                    }
                ],
            }
        },
        "supportRules": {},
    }

    with pytest.raises(GameDataError, match="Unknown modifier type or value source"):
        SkillRuleCatalog.from_payload(payload)