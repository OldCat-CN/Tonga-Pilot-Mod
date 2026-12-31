# Mod author submission guide

This guide is for authors preparing to submit a mod to the Tonga-Pilot Mod catalog. It covers package publication, completing `mod.json`, local checks, and the pull request process.

Simplified Chinese: [MOD_AUTHOR_GUIDE.md](MOD_AUTHOR_GUIDE.md)

The complete field and relationship definitions come from [`schemas/mod.schema.json`](../schemas/mod.schema.json), the [architecture document](ARCHITECTURE.en.md), and [`scripts/catalog_lib.py`](../scripts/catalog_lib.py). This guide explains how to satisfy those rules. It does not change the data format and does not mean maintainers have completed a security, rights, or in-game review of a mod.

## 1. Scope and prerequisites

This repository only accepts content for Battlefield V TONGA private servers and authorized private-LAN environments. Do not submit content for official or official-community servers, or tools that bypass anti-cheat, access controls, or terms of service.

This repository's GPLv3 does not automatically cover a mod you submit and does not grant redistribution rights to game assets; you must still establish and declare your own license and rights basis.

Before submitting, prepare:

- an attribution that identifies the author;
- a real project or source page, plus the license name and license URL;
- the basis for using or redistributing any third-party content. Do not submit without clear permission, and do not invent a license;
- the Battlefield V data heads, Frosty versions, launcher versions, and limitations actually tested;
- the package at a fixed HTTPS URL, with the real byte size and lowercase SHA-256 of the final file.

**Do not commit packages to `main`.** The repository stores metadata, fixed download URLs, byte sizes, and SHA-256 digests only. GitHub Releases can hold files, but the [CNB mirror](../.github/workflows/sync-to-cnb.yml) mirrors Git branches and tags only and does not mirror GitHub Release assets. If CNB users need direct downloads, provide a separate fixed file URL.

## 2. Choose artifact types

A mod may contain several artifacts, such as a client resource package and a server plugin. Every artifact must use one of the fixed kind, target, and install-strategy combinations below.

| `kind` | `target` | `install.strategy` | What to submit |
| --- | --- | --- | --- |
| `fbmod` | `client` | `frosty-pack` | Client `.fbmod` resource package handled by the launcher's Frosty adapter |
| `tonga-plugin` | `server` | `tonga-plugin` | Server plugin ZIP extracted under `plugins` and optionally registered |
| `external-tool` | `none` | `manual` | Tool the user must install or run manually |
| `manual-archive` | `none` | `manual` | Archive without a reliable automatic installer |

Do not label a `.fbmod` as a server plugin, or a regular archive as an automatically installable client package. Manual artifacts with `target: none` are informational; the launcher cannot guarantee or check their activation.

Caching an `fbmod` locally does not activate it. Actual use requires Frosty to create or update a Pack, compile it, and apply it to game data. Do not claim in-game verification merely because an archive opens.

## 3. Publish immutable packages first

1. Upload the final file to GitHub Releases, object storage, or another HTTPS file service you control.
2. Use one fixed download URL for one version. Do not overwrite a file for the same version when uploading new bytes, and do not delete older files still needed for rollback.
3. Record the size and SHA-256 of the **final uploaded bytes**, not a pre-build file, placeholder, or estimate.
4. Download the final file once and confirm that its URL, size, and digest did not change.

On Windows PowerShell:

```powershell
(Get-Item .\dist\my-mod-1.0.0.fbmod).Length
(Get-FileHash .\dist\my-mod-1.0.0.fbmod -Algorithm SHA256).Hash.ToLowerInvariant()
```

On Linux or another system with GNU coreutils:

```bash
stat --printf='%s\n' ./dist/my-mod-1.0.0.fbmod
sha256sum ./dist/my-mod-1.0.0.fbmod
```

When the package bytes change, publish a new mod version at a new URL with new size and digest values. `version` uses SemVer, for example `1.2.0` or `1.3.0-beta.1`.

## 4. Create the manifest

Create a candidate branch in your fork, for example `git switch -c mod/my-mod`, and put the manifest in the only accepted location:

```text
mods/<category>/<id>/mod.json
```

- The `<category>` directory must exactly match the manifest's `category`.
- The `<id>` directory must exactly match the manifest's `id`.
- `id` uses lowercase English letters, digits, and hyphens, matching `^[a-z0-9]+(?:-[a-z0-9]+)*$`, with length 2 through 64.
- `id` is a stable identity. Do not reuse it. If the primary category changes, move the directory and keep the original `id`.
- Choose one primary category per mod and express secondary aspects with `tags`.

Start from one of these templates rather than editing the template file itself:

- [`templates/fbmod-mod.json`](../templates/fbmod-mod.json)
- [`templates/tonga-plugin-mod.json`](../templates/tonga-plugin-mod.json)
- For both client and server artifacts, start from either template and add entries to `artifacts[]`.

Replace every example domain, `size: 1`, all-zero SHA-256, sample text, and sample compatibility range. `$schema` is an editor hint and is removed when the index is generated.

Valid primary categories and their scope are listed in [`catalog/categories.json`](../catalog/categories.json) and [the category section](ARCHITECTURE.en.md#8-categories). `other` is only the launcher's fallback display group for an unknown future category and must not be used in a normal manifest.

## 5. Fill in mod-level metadata

The schema requires `schemaVersion`, `id`, `version`, `name`, `summary`, `category`, `authors`, `license`, `source`, `updatedAt`, and `artifacts`. For a usable submission, also fill in `description`, `tags`, `channel`, `maturity`, and `compatibility`. Do not leave optional fields filled with meaningless placeholder content.

### 5.1 Identity, display, and category

| Field | Requirement |
| --- | --- |
| `schemaVersion` | Currently fixed at `1` |
| `id` | Stable slug matching the directory name; never reused |
| `version` | SemVer |
| `name` | Non-empty `zh-CN` and `en`, each at most 100 characters |
| `summary` | Non-empty `zh-CN` and `en`, each at most 500 characters |
| `description` | Changes, installation, limitations, and test scope; optional, with `zh-CN` and `en` up to 10000 characters each |
| `category` | One of the eight official categories, matching the directory category |
| `tags` | At most 12 unique lowercase slugs, each at most 32 characters |

Chinese text cannot merely point to the English version, and English text cannot be blank or copied placeholder text. Explain what the mod actually changes and what users need to know about its limits.

### 5.2 Authors, rights, and version history

- `authors`: at least one unique, non-empty attribution, up to 100 characters each. Do not use an unrecognizable placeholder.
- `license`: requires `name` and an HTTPS `url`; add `spdx` when a matching SPDX identifier exists. `url` must not use a placeholder domain.
- `source`: requires a real HTTPS source URL. Add `source.revision` to identify a specific commit or version when useful.
- `homepage`: optional, but it must be a real HTTPS URL when present.
- `updatedAt`: required RFC 3339 timestamp with a timezone, such as `2026-08-01T12:00:00Z`.
- `publishedAt`: optional first-publication timestamp in the same format.
- `channel`: recommended, either `stable` or `beta`.
- `maturity`: recommended, `experimental`, `tested`, or `stable` according to actual verification.

The `stable` channel or `stable` maturity is not an automatic verification result. Do not describe untested content as stable merely because it is being submitted to `main`.

### 5.3 Compatibility and test claims

`compatibility` records what the author actually tested:

- `bfvDataHeads`: tested Battlefield V data heads as numeric strings;
- `frostyVersions`: tested Frosty versions such as `1.0.6.3`; client resource packages should state these explicitly;
- `pilot`: a launcher version constraint using the same SemVer constraint syntax as artifact relationships;
- `notes`: known risks, untested combinations, and environmental limits, in both Chinese and English.

State only versions actually tested. Do not claim guarantees for untested combinations or invent data, Frosty, or launcher versions. An artifact may declare its own `compatibility`; the launcher overrides the mod-level field when the artifact supplies it. Arrays replace the entire value and are not appended. When client and server need different ranges, declare them on the corresponding artifacts.

## 6. Complete artifacts and packages

Every `artifacts[]` entry describes one downloadable file and how to install it.

### 6.1 Required artifact fields

- `id`: a lowercase slug unique within the mod, up to 32 characters;
- `kind`, `target`, and `install`: one of the fixed combinations in section 2;
- `fileName`: a basename only, with no `/`, `\`, or path, and no Windows reserved name, control character, or trailing space or dot;
- `url`: a fixed absolute HTTPS URL for the final file, with no embedded username or password;
- `size`: the exact byte size of the final file;
- `sha256`: the 64-character lowercase hexadecimal digest of the final file, not an all-zero placeholder;
- `requires`, `recommends`, `incompatible`, `loadAfter`, `loadBefore`: required on every artifact; use `[]` when there is no relationship;
- `defaultOrder`: a default-order hint in the same scope, from 0 through 10000.

An `fbmod` must use a `fileName` ending in `.fbmod`; a `tonga-plugin` must use a `fileName` ending in `.zip`.

### 6.2 Client `.fbmod`

```json
{
  "id": "client-package",
  "kind": "fbmod",
  "target": "client",
  "install": {
    "strategy": "frosty-pack"
  }
}
```

Complete the real Frosty flow in an authorized test environment before submitting, and record the tested Frosty and data versions. Repository checks cannot replace Frosty compilation, application, or in-game testing, and must not claim that “copying an `.fbmod` loads it.”

### 6.3 Server plugin ZIP

```json
{
  "id": "server-package",
  "kind": "tonga-plugin",
  "target": "server",
  "install": {
    "strategy": "tonga-plugin",
    "pluginDirectory": "my-plugin",
    "registerInModList": true
  }
}
```

A server plugin ZIP must:

- be a ZIP file that can be opened and contains at least one entry;
- contain exactly one top-level directory whose name exactly matches `install.pluginDirectory`;
- keep every file and directory inside that top-level directory;
- use `/` in paths, with no absolute path, drive letter, `..`, `.`, or empty path segment;
- contain no symbolic links, device files, or other special entries;
- exclude player runtime data, the author's local configuration, logs, and secrets, and avoid targeting those files for overwrite.

`pluginDirectory` follows the same lowercase slug rules as mod `id`. With `registerInModList: true`, the launcher maintains `plugins\modlist.txt` using explicit artifact order constraints while preserving the user's existing entries. It does not mean another mod may overwrite that plugin's data or configuration.

### 6.4 Manual content

`external-tool` and `manual-archive` require localized Chinese and English `install.instructions`. The launcher displays provenance, verification details, and steps; it never automatically runs scripts or executables inside them. Explain the actions and risks the user must handle, and do not describe the content as automatically verified.

## 7. Declare dependencies, incompatibilities, and load order

Relationships belong to specific artifacts and use a `{ "mod", "artifact", "version" }` triple:

```json
{
  "mod": "base-mod",
  "artifact": "client-package",
  "version": ">=1.0.0 <2.0.0"
}
```

A target must:

- already exist in the catalog after the submission; if it depends on another new mod, add both in the same candidate branch and pull request;
- use the same `target` and `install.strategy` as the source;
- not be the source itself;
- not repeat within the same relationship array;
- exist at a version in the current catalog. The repository exposes only each mod's current version, so dependencies cannot require historical versions or automatic downgrades.

`version` supports `*`, one exact version (optionally written `=1.0.0`), or space-separated comparators that must all match, such as `>=1.0.0 <2.0.0`. It does not support `||`, `^`, `~`, partial-version wildcards, or hyphen ranges. Prereleases compare using SemVer precedence.

Semantics:

- `requires`: blocks activation when the target is missing or the current version does not match; the current catalog version must already satisfy the constraint;
- `recommends`: optional suggestions that are neither installed automatically nor blocking;
- `incompatible`: symmetric, non-transitive hard conflicts. Each entry also requires localized Chinese and English `reason` and a `resolution` of `choose-one`, `compatibility-patch`, or `unknown`;
- `loadAfter` / `loadBefore`: apply only when both artifacts are enabled and the target version is in the declared range; they do not imply installation;
- `defaultOrder`: only a default-order hint in the same scope, with lower values first; ties use a stable launcher order by mod id and artifact id.

Validation rejects dependency cycles and order cycles, and rejects combinations where a required dependency is also a hard incompatibility. Default order cannot override explicit ordering or resolve a hard conflict. Changing the same file or resource is only an overlap signal, not a hard incompatibility; do not treat ordering as a compatibility guarantee.

## 8. Run the local check

The manifest must first be placed at `mods/<category>/<id>/mod.json` for the check script to accept it. Run from the repository root:

```powershell
python -m pip install -r requirements-dev.txt
python scripts/build_catalog.py
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package client-package=dist/my-mod-1.0.0.fbmod
```

The example `dist/` directory is only a local build location. `--package` reads the specified file and does not add it to Git; still confirm before opening the pull request that no package is tracked.

Server plugin example:

```powershell
python scripts/check_mod_submission.py mods/server-tools/my-plugin/mod.json --package server-package=dist/my-plugin-1.0.0.zip
```

Repeat `--package` when a mod has several artifacts. In PowerShell, the line-continuation character is a backtick `` ` ``:

```powershell
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json `
  --package client-package=dist/my-mod-1.0.0.fbmod `
  --package server-package=dist/my-mod-1.0.0.zip
```

Omit `--package` to check only metadata, the index, and relationships. This does not compare local package files:

```powershell
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json
```

The script performs these checks and returns a non-zero exit code on failure:

1. Confirm the manifest is in the required layout and is valid JSON.
2. Reuse the repository's full validation rules for the schema, categories, directory names, ids, placeholders, relationships, version constraints, incompatibilities, order, collections, and cross-file references.
3. Confirm `catalog/index.json` matches freshly generated output byte for byte.
4. For each `--package ARTIFACT_ID=PATH`, confirm the artifact exists, the local file exists and is a regular file, and the actual file size and SHA-256 match the manifest.
5. For `tonga-plugin`, check the ZIP top-level directory, `pluginDirectory`, path rules, and special-file contract.

Run `python scripts/build_catalog.py` before the check script. After changing any source file, the index may be stale and must be regenerated and checked again.

The script does not fetch the remote `url`, run or extract package contents, or verify Frosty results, rights, security, or in-game behavior. Those remain the responsibility of author claims, maintainer review, and actual test records.

To reproduce CI, also run from the repository root:

```powershell
python scripts/validate_catalog.py
python scripts/build_catalog.py --check
python -m unittest discover -s tests -v
```

## 9. Open a pull request

Confirm the working tree contains only intended changes:

- the added or updated `mods/<category>/<id>/mod.json`;
- the regenerated `catalog/index.json`;
- when needed, an added or updated `collections/<id>/collection.json`.

Do not commit packages, logs, caches, extracted plugin directories, tokens, cookies, accounts, personal paths, or private keys.

On a fork branch where you can commit, stage only the manifest and generated index; for example:

```powershell
git add mods/gameplay/my-mod/mod.json catalog/index.json
git commit -m "feat(mod): add my-mod 1.0.0"
git push -u origin mod/my-mod
```

If the pull request also adds a collection, stage the corresponding `collections/<id>/collection.json`. Then open a pull request on GitHub.

The pull request description should state at least:

- mod id, version, primary category, and artifact types;
- author, source, license, and redistribution basis;
- Battlefield V data heads, Frosty versions, launcher versions, and limitations actually tested;
- each package's fixed URL, size, SHA-256, and local check result;
- a short explanation of dependencies, incompatibilities, and load order, especially references to other mods in the same pull request;
- unresolved risks or details maintainers should confirm.

CI runs catalog validation, the stale-index check, and unit tests. Passing validation means the format, references, and declarations are internally consistent; it does not mean the package passed a security audit, rights review, or in-game acceptance. Maintainers may request more evidence or changes before merging.

## 10. Updates and rollback

- When published package bytes change, publish a new `version` at a new URL and update `size`, `sha256`, and any affected compatibility claims. Do not overwrite the old file.
- For description-only, link-only, or relationship-only changes, update `updatedAt`, regenerate the index, and explain the change in the pull request.
- When a mod is no longer maintained or should leave the catalog, keep old package files and confirm the catalog change with maintainers first. Do not rewrite an old digest to “fix” the catalog.
- In all cases, retain the historical files users need for rollback and keep manifests aligned with files that are actually downloadable.

## 11. Submission checklist

- [ ] Package is at a fixed HTTPS URL and is not committed to Git.
- [ ] `size` and `sha256` come from the final published file, with no placeholders.
- [ ] Chinese and English names, summaries, descriptions, and applicable scope are complete.
- [ ] Author, source, license, and redistribution basis are real and verifiable.
- [ ] `category` and `id` match directory names, and `id` has not been reused.
- [ ] Every artifact has all relationship fields and a unique `id`.
- [ ] Relationship targets exist in the same scope and current-catalog versions satisfy constraints.
- [ ] `incompatible` entries have localized reasons and `resolution`, without conflicting with required dependencies.
- [ ] The server ZIP has one top-level directory named `pluginDirectory` and safe paths.
- [ ] `python scripts/build_catalog.py` has been run and the index is current.
- [ ] `check_mod_submission.py` passes for the final manifest and local packages.
- [ ] Passing validation is not described as in-game verification, a security audit, or official approval.
