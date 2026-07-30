from __future__ import annotations

import argparse
from pathlib import Path

from .passive_data import generate_passive_tree_artifact


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate versioned passive-tree calculation data.")
    parser.add_argument("--pob-source", type=Path, required=True, help="Path to a Path of Building source tree.")
    parser.add_argument("--tree-version", action="append", required=True, dest="versions")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).with_name("data") / "passive_tree.json",
        help="Destination for the generated passive-tree artifact.",
    )
    arguments = parser.parse_args()
    generate_passive_tree_artifact(arguments.pob_source, tuple(arguments.versions), arguments.output)


if __name__ == "__main__":
    main()
