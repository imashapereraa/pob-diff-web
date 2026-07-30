from __future__ import annotations

import argparse
from pathlib import Path

from .game_data import generate_versioned_item_base_artifact


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate versioned Python calculator item-base data.")
    parser.add_argument(
        "--version-source",
        action="append",
        default=[],
        metavar="VERSION=PATH",
        help="Item-base source directory for a tree version; may be repeated.",
    )
    parser.add_argument("--live-version", default="3_29")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).with_name("data") / "item_bases.json",
        help="Destination for the generated item-base artifact.",
    )
    arguments = parser.parse_args()
    sources = _parse_version_sources(arguments.version_source)
    generate_versioned_item_base_artifact(
        sources,
        arguments.output,
        live_version=arguments.live_version,
    )


def _parse_version_sources(values: list[str]) -> dict[str, Path]:
    sources: dict[str, Path] = {}
    for value in values:
        version, separator, raw_path = value.partition("=")
        if not separator or not version or not raw_path:
            raise SystemExit(f"Invalid --version-source {value!r}; expected VERSION=PATH.")
        if version in sources:
            raise SystemExit(f"Duplicate --version-source for {version!r}.")
        sources[version] = Path(raw_path)
    if not sources:
        raise SystemExit("At least one --version-source is required.")
    return sources


if __name__ == "__main__":
    main()
