# Mod directory

This directory stores real mod metadata, **not packages**.

Each mod has one directory:

```text
mods/<category>/<mod-id>/mod.json
```

- Directory names must match the manifest's `category` and `id`.
- The eight category directories use `.gitkeep` placeholders; remove the matching placeholder once the first mod is added.
- Start from [`templates/fbmod-mod.json`](../templates/fbmod-mod.json) or [`templates/tonga-plugin-mod.json`](../templates/tonga-plugin-mod.json).
- A manifest must provide both Simplified Chinese and English names and summaries. Compatibility and testing claims must match what was actually tested.
- Every `artifacts[]` entry must declare `requires`, `recommends`, `incompatible`, `loadAfter`, `loadBefore`, and `defaultOrder`; use empty arrays when there is no relationship.
- A relationship target is a `{ "mod", "artifact", "version" }` triple. The target must exist and use the same `target` and install strategy as the source. `version` uses the unified SemVer constraint syntax in architecture section 4.4.
- A `requires` constraint must be satisfied by the current catalog version; `incompatible` needs localized Chinese and English reasons and a `resolution`. Incompatibility, load order, and resource overlap are distinct concepts.
- `artifacts[].sha256` and `artifacts[].size` must describe the final published file; placeholders are rejected.
- Third-party mods must state their author, source, and license. The repository's GPLv3 does not automatically cover them.
- Host packages at immutable HTTPS URLs such as GitHub Releases or object storage. Do not commit them to `main`.

Category definitions live in [`catalog/categories.json`](../catalog/categories.json). Field rules live in [`schemas/mod.schema.json`](../schemas/mod.schema.json). The complete relationship and version semantics are in the [architecture document](../docs/ARCHITECTURE.en.md#44-artifact-relationships-and-order).

See the [mod author submission guide](../docs/MOD_AUTHOR_GUIDE.en.md) for the complete packaging, manifest, and pull request process. Run these commands from the repository root before publishing:

```powershell
python -m pip install -r requirements-dev.txt
python scripts/build_catalog.py
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package client-package=dist/my-mod-1.0.0.fbmod
python scripts/validate_catalog.py
python scripts/build_catalog.py --check
```

`check_mod_submission.py` accepts no `--package`, or repeated options for multiple artifacts. It neither uses the network nor executes packages.

Do not edit `catalog/index.json` directly. For the complete constraints, package formats, and launcher contract, read the [architecture document](../docs/ARCHITECTURE.en.md).
