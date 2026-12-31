# Mod author submission guide

This guide is for authors submitting a mod to the Tonga-Pilot Mod catalog. A standalone mod with one artifact usually does not need dependencies, incompatibilities, load-order constraints, or a Collection; the quick path below is enough.

Simplified Chinese: [模组作者提交指南](模组作者提交指南.md)

Field definitions and advanced relationship rules come from [`schemas/mod.schema.json`](../schemas/mod.schema.json) and the [architecture document](ARCHITECTURE.en.md). Passing validation only means the data is internally consistent; it does not mean a security audit or in-game verification.

## 1. Quick submission path

This path is for a normal mod with one artifact and no dependencies or incompatibilities.

1. Upload the final package to a fixed HTTPS URL. Do not commit it to Git, and do not overwrite older version files.
2. Copy [`templates/fbmod-mod.json`](../templates/fbmod-mod.json) or [`templates/tonga-plugin-mod.json`](../templates/tonga-plugin-mod.json) to `mods/<category>/<id>/mod.json`.
3. Fill in the mod identity, author, license, source, and the artifact's `id`, `kind`, `fileName`, `url`, and `install`. With no relationships, omit `requires`, `recommends`, `incompatible`, `loadAfter`, `loadBefore`, and `defaultOrder`.
4. Fill in the package size and SHA-256, rebuild the index, and check:

```powershell
python -m pip install -r requirements-dev.txt
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package dist/my-mod-1.0.0.fbmod --update-package-metadata
python scripts/build_catalog.py
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package dist/my-mod-1.0.0.fbmod
```

5. Commit the manifest and regenerated `catalog/index.json`, then open a pull request.

When the package file name equals the manifest's `fileName`, `--package` only needs the path. Otherwise add the artifact id, for example `--package client-package=dist/build-output.fbmod`. `--update-package-metadata` writes only the measured size and SHA-256; it does not upload a file or rebuild the index.

## 2. Required and optional content

Schema-required fields:

- `schemaVersion`, `id`, `version`, and `category`;
- Chinese and English `name` and `summary`;
- `authors`, `license`, `source`, and `updatedAt`;
- at least one `artifacts` entry.

Constants already present in the template do not need redesigning. `id` uses lowercase English letters, digits, and hyphens; its directory must match both `id` and `category`, and it must never be reused. `version` uses SemVer. Categories and their scope are listed in [`catalog/categories.json`](../catalog/categories.json).

These fields are optional or should be filled only when applicable:

- `description`, `tags`, and `homepage` make the listing more complete, but are not prerequisites;
- `publishedAt` is optional;
- `channel` and `maturity` should be truthful; conservative values are fine before verification;
- `compatibility` should contain only actually tested data heads, Frosty versions, and launcher ranges. Omit it or describe unknown scope instead of inventing results.

Do not invent tested versions or compatibility claims to make a manifest look complete. Chinese and English names and summaries cannot be blank or left as placeholder text.

## 3. Packages and artifacts

| `kind` | Target and strategy | What the author provides |
| --- | --- | --- |
| `fbmod` | `client` / `frosty-pack` | A `.fbmod` file; only claim activation after the real Frosty create, compile, and apply flow |
| `tonga-plugin` | `server` / `tonga-plugin` | A `.zip` file, `pluginDirectory`, and `registerInModList` |
| `external-tool` | `none` / `manual` | Chinese and English instructions; the launcher never runs it automatically |
| `manual-archive` | `none` / `manual` | Chinese and English instructions; use this when automatic installation is unreliable |

Every artifact requires `id`, `kind`, `target`, `fileName`, `url`, `size`, `sha256`, and `install`. When package bytes change, publish a new `version` at a new fixed URL; do not overwrite the old file.

A server-plugin ZIP must also:

- contain exactly one top-level directory whose name equals `install.pluginDirectory`;
- keep every file inside that directory and use `/` in paths, with no absolute path, drive letter, `..`, `.`, or empty path segment;
- contain no symbolic links, device files, or other special entries;
- exclude player runtime data, local configuration, logs, and secrets.

Host packages on GitHub Releases, object storage, or another HTTPS service you control. The [CNB mirror workflow](../.github/workflows/sync-to-cnb.yml) mirrors published GitHub Releases and their assets to CNB. If you do not use GitHub Releases, you must still provide a stable, publicly downloadable HTTPS URL. A mirrored CNB download URL has the form `https://cnb.cool/OldCat-CN/Tonga-Pilot-Mod/-/releases/download/<tag>/<fileName>`; only put it in a manifest after confirming the sync completed. Draft Releases are not mirrored, and published assets must not be replaced; SHA-256 verifies integrity, not publisher identity.

## 4. Add relationships only when needed

A standalone mod can skip this whole section. Add relationship fields to an artifact only when it truly needs dependencies, conflicts, or explicit order.

A relationship target is a triple:

```json
{
  "mod": "base-mod",
  "artifact": "client-package",
  "version": ">=1.0.0 <2.0.0"
}
```

- `requires`: a required dependency whose current catalog version must satisfy the constraint;
- `recommends`: an optional suggestion that is not installed automatically;
- `incompatible`: a hard conflict requiring localized Chinese and English `reason` and a `resolution`;
- `loadAfter` / `loadBefore`: order constraints only when both artifacts are enabled;
- `defaultOrder`: an order hint, defaulting to `100` when omitted, with lower values first.

Targets must exist in the catalog after submission and use the same `target` and install strategy as the source. When depending on another new mod, include both in the same pull request. `version` supports `*`, an exact version, or space-separated comparators; it does not support `^`, `~`, `||`, or hyphen ranges. See [the architecture reference](ARCHITECTURE.en.md#44-artifact-relationships-and-order) for complete semantics.

When the five relationship arrays and `defaultOrder` are omitted, the generator fills in `[]` and `100`; the generated `catalog/index.json` still contains all fields. Do not use `defaultOrder` to resolve a hard conflict, and do not treat resource overlap as a hard conflict without evidence.

## 5. What the checker does

```powershell
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package dist/my-mod-1.0.0.fbmod
```

A normal check validates the complete repository, manifest schema, directory and mod id, placeholders, dependencies, incompatibilities, order, and stale index. With `--package` it also verifies the local file's size and SHA-256, and checks the ZIP layout for a server plugin. Repeat `--package` for multiple artifacts; the artifact id can be omitted when the file name uniquely matches.

On the first pass, fill in the package values with:

```powershell
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package dist/my-mod-1.0.0.fbmod --update-package-metadata
```

This mode only updates `size` and `sha256`, leaves other fields unchanged, and does not check the index; it still needs a subsequent `build_catalog.py` and normal check. The checker never fetches the remote `url`, runs packages, or verifies in-game behavior, rights, or security.

A local `dist/` directory is only a build location. Confirm before submitting that no package is tracked by Git. To reproduce CI, also run:

```powershell
python scripts/validate_catalog.py
python scripts/build_catalog.py --check
python -m unittest discover -s tests -v
```

## 6. Pull request and updates

The pull request only needs information that is not already obvious from the manifest:

- what the mod changes and what was actually tested;
- untested environments or remaining risks;
- special dependencies, incompatibilities, or order constraints;
- package check results.

Author, source, license, version, package URL, size, and SHA-256 already live in the manifest and do not need to be repeated in the pull request. Do not commit packages, logs, caches, tokens, account data, or personal paths.

When published package bytes change, publish a new version at a new URL and update the manifest. For description-only or relationship-only changes, update `updatedAt` and regenerate the index. Retain older files for rollback.

Before submitting:

- [ ] The package is at a fixed HTTPS URL and is not committed to Git.
- [ ] Bilingual names, summaries, and required identity fields are complete.
- [ ] Author, source, and license are real and verifiable.
- [ ] Artifact fields are complete, with no placeholder URL, size, or digest.
- [ ] Any relationship targets exist and the current catalog satisfies their version ranges.
- [ ] `build_catalog.py` and `check_mod_submission.py` have been run.
- [ ] Passing validation is not described as in-game verification, a security audit, or official approval.
