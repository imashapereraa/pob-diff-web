from __future__ import annotations

import argparse
from pathlib import Path

from .character_data import generate_character_data_artifact


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate versioned character calculation data.")
    parser.add_argument("--pob-source", type=Path, required=True, help="Path to a PathOfBuilding source tree.")
    parser.add_argument("--tree-version", action="append", required=True, dest="versions")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).with_name("data") / "character_data.json",
        help="Destination for the generated character artifact.",
    )
    arguments = parser.parse_args()
    generate_character_data_artifact(arguments.pob_source, tuple(arguments.versions), arguments.output)


if __name__ == "__main__":
    main()
