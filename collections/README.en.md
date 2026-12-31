# Collection directory

This directory stores curated mod selections, **not packages**. 简体中文: [README.md](README.md)

Each collection has one directory:

```text
collections/<collection-id>/collection.json
```

- The directory name must match the manifest's `id`.
- Start from [`templates/collection.json`](../templates/collection.json); the template only shows the structure and every example must be replaced before publishing.
- `target` is either `client` or `server`, and every member artifact must have that target.
- `members` must name concrete mods, artifacts, and version constraints. A mod name alone is not enough.
- A mod's `attachments` are non-installable materials, cannot be collection members, and do not enter a collection automatically when their mod is selected.
- A collection is self-contained: required dependencies of its members must also be listed in `members`.
- If `order` is present, it must list every member exactly once and satisfy the members' declared `loadAfter` and `loadBefore` constraints.
- `compatibility` must state the actually tested game data heads, launcher range, and applicable tool versions. Client collections must include tested Frosty versions.
- Every member must satisfy its version constraint against the current catalog, and no two included members may declare each other incompatible.
- A collection is a curated recommendation, not a guarantee for other combinations, and does not replace the launcher's dependency, incompatibility, and order checks.

Field rules live in [`schemas/collection.schema.json`](../schemas/collection.schema.json). The complete contract is in the [architecture document](../docs/ARCHITECTURE.en.md).

Run from the repository root after editing:

```powershell
python -m pip install -r requirements-dev.txt
python scripts/validate_catalog.py
python scripts/build_catalog.py
python scripts/build_catalog.py --check
python -m unittest discover -s tests -v
```

Do not edit `catalog/index.json` directly.
