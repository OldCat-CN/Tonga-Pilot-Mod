#!/usr/bin/env python3
"""Validate category, mod, and collection source files without changing the repository."""

from __future__ import annotations

import sys
from pathlib import Path

from catalog_lib import CatalogError, validate_repo


ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    try:
        errors = validate_repo(ROOT)
    except CatalogError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(
            f"\nCatalog validation failed with {len(errors)} error(s).",
            file=sys.stderr,
        )
        return 1
    mod_count = len(list((ROOT / "mods").glob("*/*/mod.json")))
    collection_count = len(list((ROOT / "collections").glob("*/collection.json")))
    print(
        f"Catalog sources are valid "
        f"({mod_count} mod(s), {collection_count} collection(s))."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
