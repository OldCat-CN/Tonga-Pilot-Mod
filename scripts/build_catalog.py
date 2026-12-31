#!/usr/bin/env python3
"""Build catalog/index.json, or check that the committed catalog is current."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from catalog_lib import (
    CatalogError,
    build_catalog,
    render_json,
    validate_generated_catalog,
    validate_repo,
    write_catalog,
)


ROOT = Path(__file__).resolve().parent.parent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail if catalog/index.json differs from generated output",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        errors = validate_repo(ROOT)
    except CatalogError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(
            f"\nRefusing to build: catalog has {len(errors)} validation error(s).",
            file=sys.stderr,
        )
        return 1

    try:
        catalog = build_catalog(ROOT)
    except CatalogError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    generated_errors = validate_generated_catalog(ROOT, catalog)
    if generated_errors:
        for error in generated_errors:
            print(f"ERROR: generated catalog: {error}", file=sys.stderr)
        return 1

    output = ROOT / "catalog" / "index.json"
    expected = render_json(catalog)
    if args.check:
        if not output.exists():
            print(
                "ERROR: catalog/index.json is missing; run "
                "python scripts/build_catalog.py",
                file=sys.stderr,
            )
            return 1
        actual = output.read_text(encoding="utf-8")
        if actual != expected:
            print(
                "ERROR: catalog/index.json is stale; run "
                "python scripts/build_catalog.py and commit the result",
                file=sys.stderr,
            )
            return 1
        print(
            f"catalog/index.json is current "
            f"({len(catalog['mods'])} mod(s), "
            f"{len(catalog['collections'])} collection(s), "
            f"revision {catalog['revision'][:12]})."
        )
        return 0

    write_catalog(ROOT, catalog)
    print(
        f"Wrote {output.relative_to(ROOT).as_posix()} "
        f"({len(catalog['mods'])} mod(s), "
        f"{len(catalog['collections'])} collection(s), "
        f"revision {catalog['revision'][:12]})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
