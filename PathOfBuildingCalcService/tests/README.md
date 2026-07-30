# Test Map

Choose the narrowest test that owns the changed interface, then run the complete suite.

| Area | Primary tests |
| --- | --- |
| HTTP contract, errors, lifecycle | `test_api.py`, `test_settings.py`, `test_providers.py` |
| Build decoding and XML model | `test_build_code.py`, `test_build_document.py` |
| Item parsing and local defences | `test_item_parser.py`, `test_item_defences.py`, `test_item_defence_metadata.py` |
| Catalog generation/loading | `test_game_data.py`, `test_character_data.py`, `test_passive_data.py`, `test_skill_data.py`, `test_packaged_*.py` |
| Modifier model and collection | `test_modifiers.py`, `test_build_modifier_locality.py`, `test_*_modifiers.py` |
| Defence and recovery formulas | `test_defences.py`, `test_static_defence_totals.py`, `test_energy_shield_totals.py`, `test_resistance_totals.py` |
| Skill selection and values | `test_skill_setup.py`, `test_skill_values.py` |
| Skill compatibility rules | `test_skill_rule_engine.py`, `test_skill_modifier_rules.py` |
| Generated SkillStatMap rules | `test_skill_stat_rules.py` |
| End-to-end fixture parity | `test_occ_vortex_parity.py` |

Commands:

```sh
PYTHONPATH=src /usr/local/bin/python3 -m pytest -q tests/test_relevant_slice.py
PYTHONPATH=src /usr/local/bin/python3 -m pytest -q
```

Fixture rules:

- Compare against literal Lua `output` tables, not embedded XML `PlayerStat` values.
- Use exact equality for structural behavior and `pytest.approx` for source-backed numeric formulas.
- Every newly supported mechanic needs a focused test before it is included in broad parity.