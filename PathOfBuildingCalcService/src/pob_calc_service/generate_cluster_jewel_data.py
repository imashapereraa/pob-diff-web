from __future__ import annotations

import argparse
from pathlib import Path

from .cluster_jewel_data import generate_cluster_jewel_artifact


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate cluster-jewel calculation data.")
    parser.add_argument("--pob-source", type=Path, required=True, help="Path to a Path of Building source tree.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).with_name("data") / "cluster_jewels.json",
        help="Destination for the generated cluster-jewel artifact.",
    )
    arguments = parser.parse_args()
    generate_cluster_jewel_artifact(arguments.pob_source, arguments.output)


if __name__ == "__main__":
    main()
