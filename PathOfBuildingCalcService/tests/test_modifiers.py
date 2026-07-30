import pytest

from pob_calc_service.modifiers import Modifier, ModifierDatabase, ModifierQuery, ModifierType


def test_sum_collects_matching_local_and_parent_modifiers() -> None:
    parent = ModifierDatabase()
    parent.add(Modifier("Life", ModifierType.BASE, 30, source="tree"))
    modifiers = ModifierDatabase(parent)
    modifiers.extend(
        [
            Modifier("Life", ModifierType.BASE, 70, source="item"),
            Modifier("Life", ModifierType.INCREASED, 20, source="item"),
        ]
    )

    assert modifiers.sum(ModifierType.BASE, "Life") == 100
    assert modifiers.sum(ModifierType.INCREASED, "Life") == 20


def test_more_matches_pob_per_name_rounding() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        [
            Modifier("Damage", ModifierType.MORE, 20),
            Modifier("Damage", ModifierType.MORE, 30),
            Modifier("SpellDamage", ModifierType.MORE, 50),
        ]
    )

    assert modifiers.more("Damage", "SpellDamage") == pytest.approx(2.34)


def test_flag_and_override_follow_local_before_parent_order() -> None:
    parent = ModifierDatabase()
    parent.extend(
        [
            Modifier("Fortified", ModifierType.FLAG, True),
            Modifier("MaximumFortification", ModifierType.OVERRIDE, 20),
        ]
    )
    modifiers = ModifierDatabase(parent)
    modifiers.add(Modifier("MaximumFortification", ModifierType.OVERRIDE, 30))

    assert modifiers.flag("Fortified") is True
    assert modifiers.override("MaximumFortification") == 30


def test_query_requires_modifier_flags_and_matches_source_prefix() -> None:
    modifiers = ModifierDatabase()
    modifiers.extend(
        [
            Modifier("Damage", ModifierType.INCREASED, 25, source="Item: Weapon", flags=0b001),
            Modifier("Damage", ModifierType.INCREASED, 50, source="Tree", flags=0b010),
        ]
    )

    query = ModifierQuery(flags=0b011, source="Item")

    assert modifiers.sum(ModifierType.INCREASED, "Damage", query=query) == 25


def test_numeric_aggregation_rejects_non_numeric_modifiers() -> None:
    modifiers = ModifierDatabase()
    modifiers.add(Modifier("Life", ModifierType.BASE, "not-a-number"))

    with pytest.raises(TypeError, match="requires a numeric value"):
        modifiers.sum(ModifierType.BASE, "Life")