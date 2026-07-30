from __future__ import annotations

import argparse
from pathlib import Path

from .generate_game_data import _parse_version_sources
from .skill_data import generate_versioned_skill_data_artifact


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate versioned Python calculator skill data.")
    parser.add_argument(
        "--version-source",
        action="append",
        default=[],
        metavar="VERSION=PATH",
        help="Skill-data source directory for a tree version; may be repeated.",
    )
    parser.add_argument("--live-version", default="3_29")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).with_name("data") / "skills.json",
        help="Destination for the generated skill artifact.",
    )
    arguments = parser.parse_args()
    generate_versioned_skill_data_artifact(
        _parse_version_sources(arguments.version_source),
        arguments.output,
        live_version=arguments.live_version,
    )


if __name__ == "__main__":
    main()