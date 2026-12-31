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
- Add relationship fields to the relevant `artifacts[]` entry only when dependencies, incompatibilities, or order constraints apply. With no relationships they may be omitted; the generator fills empty arrays and sets `defaultOrder` to `100`.
- A relationship target is a `{ "mod", "artifact", "version" }` triple. The target must exist and use the same `target` and install strategy as the source. `version` uses the unified SemVer constraint syntax in architecture section 4.4.
- A `requires` constraint must be satisfied by the current catalog version; `incompatible` needs localized Chinese and English reasons and a `resolution`. Incompatibility, load order, and resource overlap are distinct concepts.
- `artifacts[].sha256` and `artifacts[].size` must describe the final published file; placeholders are rejected.
- `artifacts[].releaseTag` records the Release tag that contains the package (for example `uv-v3`). A GitHub/CNB Release download URL must use a value matching the tag in the URL. Mods distributed in the same Release share the tag; the field does not change package URLs or digests; when moving a package to another Release, update `url` and `releaseTag` together.
- `attachments[]` registers non-installable author materials such as original guides, source archives, AI prompts, attribution, or checksum manifests. Each entry provides a stable `id`, `role`, localized `title`, `fileName`, an HTTPS `url`, exact `size`, and `sha256`; optional fields are `description`, `language`, and `contentType`. Attachments do not participate in installation, dependencies, incompatibilities, order, or collections and must not carry `install`/`target`. Host their files at HTTPS URLs, not in this directory. Moving an attachment URL keeps its contents, size, and digest unchanged and does not require a new mod version.
- Third-party mods must state their author, source, and license. The repository's GPLv3 does not automatically cover them.
- Host packages at HTTPS URLs such as GitHub Releases or object storage. Do not commit them to `main`. A download URL may move without requiring a new version; if only the address changes, keep the package contents, size, and SHA-256 unchanged, update `url`, any required `releaseTag`, and `updatedAt`, regenerate the index, and retain the old archive.

Category definitions live in [`catalog/categories.json`](../catalog/categories.json). Field rules live in [`schemas/mod.schema.json`](../schemas/mod.schema.json). The complete relationship and version semantics are in the [architecture document](../docs/ARCHITECTURE.en.md#44-artifact-relationships-and-order).

See the [mod author submission guide](../docs/MOD_AUTHOR_GUIDE.en.md) for the complete packaging, manifest, and pull request process. Run these commands from the repository root before publishing:

```powershell
python -m pip install -r requirements-dev.txt
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package dist/my-mod-1.0.0.fbmod --update-package-metadata
python scripts/build_catalog.py
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package dist/my-mod-1.0.0.fbmod
```

`--package` can omit the artifact id when the file name uniquely matches, or use `ARTIFACT_ID=PATH`; repeat it for multiple packages. `--update-package-metadata` fills only size and digest values. The script neither uses the network nor executes packages.

Do not edit `catalog/index.json` directly. For the complete constraints, package formats, and launcher contract, read the [architecture document](../docs/ARCHITECTURE.en.md).
