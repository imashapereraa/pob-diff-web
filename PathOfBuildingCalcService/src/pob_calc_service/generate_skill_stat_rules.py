from __future__ import annotations

import argparse
from pathlib import Path

from .skill_stat_rules import generate_skill_stat_rule_artifact


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate declarative Python rules from PoB SkillStatMap.lua.")
    parser.add_argument("source", type=Path, help="Path to SkillStatMap.lua.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).with_name("data") / "skill_stat_rules.json",
        help="Destination for the generated skill-stat-rule artifact.",
    )
    arguments = parser.parse_args()
    generate_skill_stat_rule_artifact(arguments.source, arguments.output)


if __name__ == "__main__":
    main()