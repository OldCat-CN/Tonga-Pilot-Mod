# Architecture

This document defines the data contract and publication model of the Tonga-Pilot Mod repository, and describes how the [Tonga-Pilot](https://github.com/OldCat-CN/Tonga-Pilot) launcher should consume it. It specifies the **protocol between this repository and the launcher**. Launcher UI and installer code live in the launcher repository.

## 1. Scope

This repository is a **mod catalog and distribution specification** for Battlefield V TONGA servers and authorized private-LAN environments. It is not a game runtime, not a replacement for Frosty, and does not modify game files itself.

| This repository owns | The launcher owns |
| --- | --- |
| Categories, mod metadata, compatibility declarations | Browsing, search, filtering, and display |
| Artifact types, URLs, byte sizes, SHA-256 digests | Downloading, verification, caching, installation, rollback |
| Dependency, incompatibility, compatibility, and load-order declarations | Resolving dependencies and executing an install plan |
| Schemas, generators, and CI validation | Presenting maturity and handling failures |
| Source and license metadata | Checking authorization and usage boundaries before applying |

The catalog protocol is currently `schemaVersion: 1` and includes artifact-level relationships, version constraints, and collections. The repository currently lists 15 client mods: the three UV V3 entries plus the eight entries from the BFV 3635338 collection, along with the two Rzhev V1 entries and two Artillery Flare V1 entries. There are no collections yet; the launcher's Mod page is still planned. Valid metadata does not mean that an archive has passed an in-game test.

## 2. Distribution: main, tags, and Releases

### 2.1 Read main by default

`main` is the default catalog endpoint. Maintainers should enable branch protection so the `validate` check is required before merge. The launcher reads `catalog/index.json` from `main`; it **does not clone the repository or walk directories**.

This keeps discovery immediate after a merge without a second release-publication step. The existing [CNB mirror workflow](../.github/workflows/sync-to-cnb.yml) mirrors branches and tags, so a catalog committed to Git can also be mirrored. A static index avoids GitHub Contents/Releases API enumeration and API rate limits.

### 2.2 Mutable index, immutable package contents

The index may advance with `main`. A referenced package version keeps its contents fixed:

- the bytes, size, and SHA-256 for one mod version never change;
- the download URL is a locator and may be updated when the package moves to another Release or hosting service; updating it does not require a new mod ID or version;
- when updating a URL, keep the package contents unchanged and update the manifest `url`; Release downloads must also update `releaseTag` so it matches the new URL;
- old version archives stay available long enough to keep cached indexes working and support rollback;
- a corrected build gets a new mod version and digest instead of replacing the old file contents.

Do not assume `main` is unchanged between two requests. Cache one complete index and use that snapshot for the operation. The package URL, size, and digest come from that snapshot, not from a fresh read of `main` during download. A later snapshot may update the download URL, but it must not change the package contents and digest recorded for that version.

### 2.3 Releases hold files and are mirrored to CNB

GitHub Releases are suitable for `.fbmod` files, plugin ZIPs, and version archives. They are not the catalog discovery mechanism. Tags mark reproducible catalog snapshots.

Besides branches and tags, the [CNB mirror workflow](../.github/workflows/sync-to-cnb.yml) mirrors published GitHub Releases (including prereleases) and their assets to the same-name CNB repository. Draft GitHub Releases are not mirrored. For a domestic mirror, a manifest may use the CNB Release URL format:

```text
https://cnb.cool/OldCat-CN/Tonga-Pilot-Mod/-/releases/download/<tag>/<fileName>
```

GitHub is the sole upstream. Manual Release or asset changes made on CNB are overwritten or deleted by the next sync. Deleting a GitHub Release or returning it to draft deletes the corresponding CNB Release. Deleting a Release does not separately delete its Git tag; the branch and tag mirror still maintains tags. The sync creates CNB releases as drafts, aligns assets, then publishes; assets use permanent retention (`ttl=0`), and unchanged assets are not uploaded again. GitHub Release asset uploads, replacements, and removals do not emit a separate `release` event, so the workflow also reconciles hourly and supports manual dispatch. The repository's `CNB_TOKEN` needs Git write access plus `repo-release:rw`.

Only treat the CNB URL as available after the sync actually succeeds. The manifest still relies on the URL, size, and SHA-256 from its selected index snapshot; do not assume a mirror has completed between two requests.

Base endpoints should be configurable in the launcher. A failed primary request may fall back to a still-valid local cache and then to a configured mirror. Never combine categories, mods, and package URLs from different snapshots into one catalog.

The mirror's static catalog URL is:

```text
https://cnb.cool/OldCat-CN/Tonga-Pilot-Mod/-/git/raw/main/catalog/index.json
```

Keep `ETag` and cache provenance per source; a fallback must return one complete validated index. Launchers should render categories and localized names dynamically and may keep a lightweight local category field for immediate display, updating it incrementally after a successful refresh. New categories, unknown channels, unknown maturity values, or unknown artifact kinds must not make the whole catalog unreadable. Only an explicitly recognized install combination with a matching target may enter an automatic download or install flow; unknown combinations remain display-only. Reject an unsupported future major `schemaVersion` and prompt for a launcher update.

### 2.4 Stable and beta content

Each mod declares its distribution channel with `channel: "stable" | "beta"` and its actual verification level with `maturity`. The two fields are independent and neither is derived from the other: `channel: "stable"` means distribution through the stable channel, while `maturity: "stable"` is a maturity assessment; setting either to `stable` never changes the other. The launcher may hide beta content by default, but existence on `main` never makes a mod “verified.”

Use one `main` entry initially. A trial channel can use a separate index or branch later. Do not maintain a manually synchronized `release` branch. Use tags for whole-catalog snapshots.

## 3. Repository layout and generated files

```text
.
├─ catalog/
│  ├─ categories.json        # hand-maintained category source
│  ├─ icons/                 # optional square PNG thumbnails
│  └─ index.json             # generated launcher entry point
├─ mods/
│  ├─ README.md
│  └─ <category>/<mod-id>/mod.json
├─ collections/
│  ├─ README.md
│  └─ <collection-id>/collection.json
├─ schemas/
│  ├─ categories.schema.json
│  ├─ mod.schema.json
│  ├─ collection.schema.json
│  └─ catalog.schema.json
├─ scripts/
│  ├─ catalog_lib.py
│  ├─ validate_catalog.py
│  ├─ build_catalog.py
│  ├─ check_mod_submission.py
│  └─ sync_releases_to_cnb.py
├─ templates/
├─ tests/
├─ docs/
└─ .github/workflows/
```

| File | Kind | Edited by |
| --- | --- | --- |
| `catalog/categories.json` | Category source | Maintainers |
| `mods/<category>/<id>/mod.json` | Mod metadata source | Contributors |
| `catalog/icons/<mod-id>.png` | Optional square thumbnails (≤128×128 PNG) | Contributors/maintainers |
| `collections/<id>/collection.json` | Curated selection metadata source | Contributors |
| `catalog/index.json` | Complete catalog | `build_catalog.py` only |
| `schemas/*.json` | Machine-readable contract | Maintainers |
| `assets/` | Icons and other small assets | Maintainers |

Category directories are for maintainers and reviewers. The launcher derives categories, ordering, and localized labels from the index, not from directory names.

Packages are not committed to `main`. Git and the CNB ref mirror handle text well; they are not a durable binary delivery layer. Release assets are mirrored by the separate Release sync task and do not enter Git history.

### 3.1 Index contents

The index contains `schemaVersion` (currently `1`), a deterministic `revision`, ordered `categories`, complete `mods`, and complete `collections`. The launcher does not need one request per `mod.json` or `collection.json`. A mod entry may include an optional `icon` object (`path`, `sha256`, `size`); `path` is relative to `catalog/`, for example `icons/uv-vehicles.png`. It may also include an optional `attachments` list of display and download resources.

`revision` is the SHA-256 of the UTF-8, key-sorted, compact JSON representation of the index without `revision`, including `collections`. It detects content changes; it is **not** a publisher signature.

## 4. Data model

The complete mod constraints live in [`schemas/mod.schema.json`](../schemas/mod.schema.json), and collection constraints live in [`schemas/collection.schema.json`](../schemas/collection.schema.json). A manifest may use `$schema` as an editor hint; that property is removed from the generated catalog.

### 4.1 Identity and display

- `id`: lowercase letters, digits, and hyphens; never reused;
- `version`: SemVer, such as `1.2.0` or `1.3.0-beta.1`;
- `name`, `summary`, and `description` must provide both `zh-CN` and `en`;
- `category` is one primary category;
- `tags` adds up to 12 cross-cutting slugs;
- `authors`, `license`, `source`, and `homepage` record provenance and rights;
- `icon` (optional): `path`, `sha256`, and `size` for a square PNG thumbnail of the mod icon (96×96 recommended; at most 128×128 and 256 KiB). It is not the original icon inside the package. `path` is relative to `catalog/` (the URL directory of `index.json`), and the launcher resolves it against the active catalog source.
- `attachments` (optional): a list of non-installable reference materials that do not participate in installation or dependency resolution; see 4.6.

The primary category answers “what is this mainly?” Tags answer “what else does it touch?” A bot mod can be in `gameplay` with `server` and `ai` tags while its artifact is still a server plugin.

### 4.2 Artifacts

A mod has at least one artifact. Kind and install strategy are paired so a launcher never treats a resource package as executable content:

| `kind` | `target` | `install.strategy` | Meaning |
| --- | --- | --- | --- |
| `fbmod` | `client` | `frosty-pack` | Client resources handled by a Frosty adapter |
| `tonga-plugin` | `server` | `tonga-plugin` | Server plugin ZIP, extracted and registered |
| `external-tool` | `none` | `manual` | Tool shown with instructions; never auto-installed |
| `manual-archive` | `none` | `manual` | Archive without a reliable automatic installer |

In the generated catalog, every artifact records an id unique within the mod, a basename-only `fileName`, an HTTPS `url` without embedded credentials, the exact byte `size`, and a non-placeholder `sha256`. It also contains `requires`, `recommends`, `incompatible`, `loadAfter`, `loadBefore`, and `defaultOrder`. An artifact may include an optional `releaseTag`: the GitHub/CNB Release tag that contains the package. It is required for a Release download URL and must match the tag in the URL. Multiple mods may share a tag when they are distributed in the same Release; the field is only for identification, grouping, and sorting, never for installation or dependency resolution.

A hand-written manifest only requires `id`, `kind`, `target`, `fileName`, `url`, `size`, `sha256`, and `install`. The five relationship arrays and `defaultOrder` may be omitted; the generator fills them with `[]` and `100` when building the catalog, so the structure read by the launcher does not change.

`releaseTag` is not a download or installation gate and does not prove in-game verification. Older indexes without it remain readable. Launchers may group by the tag and use the mod's `publishedAt` (falling back to `updatedAt`) for a “by release” order; within one group, honor `loadAfter`/`loadBefore` first, then ascending `defaultOrder`, and only then a stable title or id order. A Release tag identifies where the package is archived; it never replaces the version or SHA-256 verification.

A mod may contain both a client `.fbmod` and a server plugin. The launcher resolves targets, dependencies, and rollback separately; “enabled” must not collapse these distinct actions into one switch.

### 4.3 Compatibility and maturity

- `compatibility.bfvDataHeads`: tested Battlefield V data heads;
- `compatibility.frostyVersions`: tested Frosty versions;
- `compatibility.pilot`: a launcher version constraint using the same syntax as 4.4;
- `compatibility.notes`: known limits outside the tested range;
- `channel`: distribution channel, `stable` for the stable channel or `beta` for the trial channel;
- `maturity`: actual verification level, `experimental` for experimental, `tested` for tested, or `stable` for stable;
- `updatedAt` and `publishedAt`: RFC 3339 timestamps with a timezone.

These are author declarations and maintainer review records, not automatic runtime results. The launcher filters against the installed versions and surfaces risk. “The archive opens” is not “the mod works in game.”

An artifact may declare its own `compatibility`. The launcher overrides the corresponding mod-level property field by field: use the artifact value when present, otherwise fall back to the mod value; arrays replace the whole value and are never appended. This supports different tested client and server ranges.

### 4.4 Artifact relationships and order

Dependencies, incompatibilities, and order constraints belong to concrete artifacts. Targets use a `mod`, `artifact`, `version` triple, where `version` is a unified SemVer constraint:

- `*` matches any version;
- a single exact version (optionally written `=1.2.3`); or
- one or more space-separated comparators that must all match, such as `>=1.0.0 <2.0.0`;
- `||`, `^`, `~`, partial-version wildcards, and hyphen ranges are not supported. Prereleases participate using SemVer precedence.

Every generated artifact contains these fields. A hand-written manifest declares them only when needed; omitted relationship arrays become `[]` and omitted `defaultOrder` becomes `100` in the catalog:

- `requires`: a target that must exist and whose current catalog version satisfies the constraint; otherwise enabling is blocked;
- `recommends`: an optional suggestion that is neither installed by default nor blocking;
- `incompatible`: a hard incompatibility with localized Chinese and English `reason` and a `resolution` of `choose-one`, `compatibility-patch`, or `unknown`;
- `loadAfter` and `loadBefore`: an order constraint when both artifacts are enabled and the target's current version is in range; this does not imply installation;
- `defaultOrder`: a default order hint within the same scope; lower values go first. Ties use a stable mod-id, artifact-id order.

Targets must exist and use the same `target` and `install.strategy` as the source. Validation rejects self-references, duplicate targets, invalid version constraints, and a `requires` that the current catalog version does not satisfy. Dependency cycles are always rejected. Order constraints are evaluated within a scope; the current conservative rule rejects any order cycle rather than inferring that a declared incompatibility makes it harmless. The launcher still rechecks the actually enabled artifact set.

Required dependencies cannot force a set of artifacts whose current versions declare a hard incompatibility. Validation rejects the combination even when only the dependency target declares the incompatibility, because incompatibility is symmetric.

Incompatibility is symmetric and non-transitive: if A declares B incompatible, enabling A also prevents enabling B. A-B and B-C incompatibility does not imply A-C incompatibility. `recommends`, incompatibility, and order constraints apply in the current snapshot only when the target's current version matches the range; a non-matching declaration remains stored but does not affect this combination. `requires` must be satisfied by the current catalog version.

Default order is only a hint. It neither overrides explicit order constraints nor resolves a hard incompatibility. Modifying the same file or resource is only an overlap signal, not a hard incompatibility; whether sorting, merging, or a compatibility patch can resolve it requires evidence from the relevant loader. For `target: none` manual artifacts, the launcher cannot guarantee activation, so their relationships are informational only.

### 4.5 Collections

A collection source lives at `collections/<id>/collection.json`; its schema is [`schemas/collection.schema.json`](../schemas/collection.schema.json). The complete index exposes all valid collections in its `collections` array.

Every collection requires a unique `id`, localized Chinese and English name and summary, at least one maintainer, a `target`, at least one `members` entry, and a `compatibility` object. `target` is `client` or `server`, and every member must reference a concrete mod, artifact, and version constraint with the same target. `order` is optional; when present it must list every member exactly once. Compatibility must state the actually tested data heads and launcher range, and client collections must also state tested Frosty versions.

A collection is self-contained: required dependencies of every member must also be listed in `members`; no two included members may have an active hard incompatibility; and an explicit `order` must satisfy the members' `loadAfter` and `loadBefore` constraints. Every member version constraint must be satisfied by the current catalog.

A collection is not “all compatible combinations,” and does not replace the launcher's dependency, incompatibility, order, or local-environment checks. The catalog exposes only the current version of each mod, so collections provide neither historical version pinning nor automatic downgrade.

### 4.6 Display attachments

A mod may declare an optional top-level `attachments[]` array for non-installable author materials such as original guides, source archives, AI prompts, attribution files, or checksum manifests. Attachments are not `artifacts` and do not participate in installation, enabling, application, dependencies, incompatibilities, load order, or collections. They must not contain `install`/`target`, and materials must not be disguised as `manual-archive` or `external-tool` installation items.

Each attachment contains:

- `id`: a stable slug unique within the mod;
- `role`: `guide`, `source`, `prompt`, `attribution`, `checksum`, or `other`;
- `title`: a localized Chinese and English title;
- `fileName`: a basename with no path, following the existing safe-file-name rules;
- `url`: an HTTPS URL without embedded credentials; a later snapshot may update it while keeping the same package contents and digest;
- `size`: the exact byte count;
- `sha256`: a lowercase hex digest that must not be a placeholder.

Optional fields are `description` (localized Chinese and English text), `language` (a language tag such as `zh-CN`), and `contentType` (a MIME type such as `text/plain; charset=utf-8` or `application/zip`).

Attachment `id` values and `fileName` values must each be unique within a mod, and an attachment file name must not reuse an installation artifact's file name. Different mods may reference the same URL, such as a shared guide in one Release; every reference still records the real size and digest. Attachment files are hosted at HTTPS URLs such as Releases and are not committed to Git. Moving an attachment to another URL keeps its contents and digest unchanged and does not require a new mod version. If one Release needs multiple files with the same original name, publish them under distinct `fileName` values (for example with a prefix) while keeping content and digest unchanged; published attachments must not be overwritten.

Launchers must display attachments in a separate “Attachments/Documents” area of the mod detail view, showing title, role, file name, and size with an individual download action. Downloads use the URL, size, and SHA-256 from the selected index snapshot and save to a user-selected download location. Launchers must never open, execute, extract, or install attachments automatically and must not count attachment downloads as installation-artifact states such as downloaded, installed, enabled, or applied. Source and prompt materials must be marked as optional references. Launchers must not derive dependencies, incompatibilities, or installation rules from attachment content, and attachments are never collection members.

## 5. Validation and publication

Local validation needs Python 3.10+:

```powershell
python -m pip install -r requirements-dev.txt
python scripts/validate_catalog.py
python scripts/build_catalog.py
python scripts/build_catalog.py --check
python -m unittest discover -s tests -v
```

`validate_catalog.py` checks sources. `build_catalog.py` writes the index only after validation succeeds. `--check` requires the committed index to match regenerated output byte for byte. CI runs all of these checks and the unit tests.

`validate_catalog.py` also checks every `catalog/icons/*.png` referenced by an `icon` offline: the file exists, its size and SHA-256 match the manifest, and it is a square PNG no larger than 128×128 pixels.

`validate_catalog.py` also validates `attachments`: attachment IDs and file names must be unique within a mod; file names must not reuse an installation artifact name or contain paths or invalid Windows names; URLs must be valid, non-placeholder HTTPS URLs; digests must not be zero placeholders; and localized titles plus optional descriptions must not be blank. Attachment contents are neither fetched nor executed by validation.

Authors can use `scripts/check_mod_submission.py` as described in the [mod author submission guide](MOD_AUTHOR_GUIDE.en.md). The script requires the manifest at `mods/<category>/<id>/mod.json` and reuses the full repository validation and stale-index checks. `--package` can match an artifact by `fileName` or use `ARTIFACT_ID=PATH`; it also checks the final local file's size, SHA-256, and the server-plugin ZIP layout rules. `--update-package-metadata` fills only the measured size and digest and does not rebuild the index. The script does not use the network, run package contents, or extract package contents.

To publish:

1. Create or update `mods/<category>/<id>/mod.json`, or a recommendation at `collections/<id>/collection.json`; start from `templates/` when useful.
2. Upload the package to an HTTPS URL and obtain its real size and SHA-256. If author guides, source kits, prompts, or similar materials should be displayed, upload them as separate HTTPS attachments rather than committing them to Git. To migrate only a download URL later, keep the original contents and digest, update the manifest URL and any required `releaseTag`, and regenerate the index.
3. Fill in provenance, license, compatibility, maturity, optional `attachments`, and artifact-level dependencies, incompatibilities, order constraints, or collection members. Only claim tested versions.
4. Validate, regenerate, and check the index.
5. Merge through a pull request after validation. Validation runs on relevant pushes and pull requests; the CNB mirror runs independently on pushes, release events, its schedule, and manual dispatch. The mirror does not wait for validation. Configure branch protection to require `validate`.

CI does not download packages by default. A release step may later verify remote size and hash. A green check means the sources and references are self-consistent; it is not a security audit or an in-game acceptance test.

## 6. Launcher integration

The modules below belong in the Tonga-Pilot repository. Their names express responsibilities and do not have to match existing classes.

### 6.1 Layers

Suggested `TongaPilot.Core` responsibilities:

- `ModCatalogDocument`: strict initial model for the supported `schemaVersion`;
- `ModCatalogClient`: conditional requests, cache, mirrors, schema and revision checks;
- `ModPackageStore`: streamed download, exact size and digest checks, content-addressed cache;
- `ModResolver`: version constraints, artifact relationships, incompatibilities, order, compatibility, and profiles;
- `ModInstallPlan`: artifacts, target paths, strategy, ordering, and rollback points;
- `FrostyApplyAdapter`: the only path that applies client resources;
- `TongaPluginInstaller`: safe extraction, registration, updates, and preservation of data;
- `ModStateStore`: provenance, installed version, digest, file inventory, and enabled state.

`TongaPilot.Application` coordinates update checks, preparation, apply, pre-launch checks, and recovery. `TongaPilot.App` owns page state and prompts. The existing bot updater can remain a specialized adapter, but general mod management must not overwrite its data directories silently.

### 6.2 Fetch and cache

1. Request the static index with `If-None-Match`; handle `304` when a cache exists.
2. On `200`, parse JSON, check the schema and `revision`, then replace the cache atomically.
3. On primary failure, keep the valid cache and try a mirror. A mirror response must be complete and valid too.
4. The UI consumes only the committed local snapshot. A failed refresh never clears the current list.
5. Never clone or pull the whole repository, enumerate directories, or download every mod at startup.
6. Load thumbnails only when their card is visible: resolve `icon.path` against the active index URL (the GitHub primary and CNB mirror each use their own `catalog/icons/`), verify size and SHA-256, and cache by digest. On a missing image or a download/decode failure, fall back to the category placeholder without blocking browsing or downloads.

### 6.3 Download and state

Stream into a temporary file while counting bytes and computing SHA-256. Move it into the local package cache only when both match. Each installed record includes:

- mod id, version, and artifact id;
- catalog revision, package URL, size, and digest;
- download time, install location, strategy, and result;
- whether the launcher installed and enabled it, and whether it has been applied.

Keep these states distinct: available, downloaded, installed, enabled, applied, update available. A finished download is not an installation, and an installation is not proof that the game has loaded it.

Store launcher state under the launcher's own user-data directory, for example `%LOCALAPPDATA%\TongaPilot\mods\`. Do not write it into the catalog repository or the game directory by default.

## 7. Install and rollback contract

Before changing game files, confirm Battlefield V and related processes have exited. Prepare changes in a staging location. Commit only after the plan is valid, and restore old files, `modlist.txt`, and state if commit fails.

### 7.1 fbmod / frosty-pack

A `.fbmod` is a resource package. Caching it does not load it. Activation requires Frosty to create or update a pack, compile it, and apply it to game data, usually producing `ModData\<Pack>`.

The launcher should use a supported Frosty integration, pin a compatible tool version, and record the profile, pack name, enabled order, and result. It may call a stable command-line interface or integrate a compatible implementation, but must not guess paths by copying files. Without an adapter, show instructions and report “downloaded only,” not “applied.”

### 7.2 tonga-plugin / tonga-plugin

A server plugin ZIP must:

- open successfully and contain at least one entry;
- have exactly one top-level directory whose name equals `install.pluginDirectory`, containing every file;
- use `/` path separators, with no absolute path, drive letter, `..`, `.`, or empty path segment;
- contain the files the plugin needs under that directory;
- contain no symlinks, device files, or other special entries;
- not require overwriting player runtime data or author-local configuration.

Extract to staging, inspect it, then install under BFV `plugins\<pluginDirectory>`. When `registerInModList` is true, maintain `plugins\modlist.txt` using explicit artifact order constraints and `defaultOrder` hints while preserving existing entries. Updates preserve runtime data, user configuration, and manually installed copies unless the user explicitly replaces them. Only the server or host needs this artifact; clients do not install it automatically.

If an existing non-launcher directory occupies the target, show it as “user-managed” and never take it over silently.

### 7.3 external-tool and manual-archive

Show source, provenance, digest, and instructions. The user performs the installation. The launcher never runs bundled executables or scripts automatically and never labels these artifacts as verified or applied by the launcher.

Non-installable materials such as source code, guides, and prompts belong in the `attachments` array in 4.6, not in installation artifacts merely for display or download.

### 7.4 One-click flow

An explicit flow may be:

> choose mods or a collection → resolve dependencies, incompatibilities, and order → download and verify → build plan → confirm → close game → apply → launch game

Do not download and apply the entire catalog on every launcher start. Profiles freeze a selected, ordered set. Check dependencies, incompatibilities, and order before switching profiles or applying a collection, and retain the previous profile if apply fails.

## 8. Categories

These are catalog display categories, not an official Battlefield V taxonomy.

| slug | English label | Scope |
| --- | --- | --- |
| `weapons` | Weapons & Infantry | Weapons, attachments, gadgets, ammunition, class equipment |
| `vehicles` | Vehicles | Vehicles, weapons, crews, slots, handling, capacity |
| `maps-modes` | Maps & Modes | Variants, time and weather, objectives, spawns, mode rules |
| `characters-cosmetics` | Characters & Cosmetics | Factions, models, uniforms, skins, flags |
| `gameplay` | Gameplay & Bots | Bots, balance, respawning, progression, economy, mechanics |
| `visual-audio` | Visuals & Audio | Lighting, textures, model replacements, effects, sound, voice |
| `ui-qol` | UI & Quality of Life | HUD, menus, input, usability |
| `server-tools` | Server & Tools | Server plugins, administration tools, installers, utilities |

Rules:

- one primary category per mod; use tags for secondary aspects;
- localized labels are data, not UI source constants; renaming a label does not move files;
- launchers must render categories from the index and update them incrementally; adding a category must not require a launcher update;
- unknown future categories go into an `other` group while retaining their original slug;
- empty categories are allowed, but do not invent filler mods;
- an integration pack is a Collection, not a peer category that overlaps every other category.

There is intentionally no `other` source category. It is only a launcher fallback for unknown categories and must not be assigned to normal mods.

## 9. Security, rights, and usage

- SHA-256 and HTTPS detect corruption, replacement, and link issues. If the catalog itself is replaced, its digests change too. They do not prove publisher identity. Stronger assurance needs an independently hosted or offline-distributed signature.
- Never put tokens, cookies, account data, personal paths, or private contact information in a manifest.
- Never execute downloaded executables, scripts, or plugin fragments automatically. A server plugin executes code on the host; users must understand its source and privileges.
- Third-party mods keep their own licenses, attribution, and redistribution terms. The repository's GPLv3 does not automatically cover them, and listing an address is not a redistribution license.
- `icon` thumbnails come from mod icons and remain subject to the corresponding author's rights and license; they are display metadata only and do not grant redistribution rights for mod content or game assets.
- Tonga-Pilot and these mods are only for TONGA servers and authorized private-LAN environments. They must not be used on official or official-community servers. This repository provides no anti-cheat or access-control bypass.
- Remove local paths, IP addresses, accounts, and tokens from public logs and error reports.

## 10. Evolution

Increment `schemaVersion` only for incompatible changes. `schemaVersion: 1` has not been published yet; before the first public compatibility commitment, artifact relationships and collections may still be finalized within this version. Once consumers depend on it, changing field semantics, declaration scope, or safety constraints requires a new major version so older launchers cannot silently ignore the change. Launchers must reject unknown future major versions instead of guessing.

Suggested launcher milestones:

1. catalog fetch, cache, categories, details; download only, no game changes;
2. download verification, local package cache, separate installed/applied states;
3. server plugin install and rollback; Frosty adapter applies client resources;
4. profiles, dependency/incompatibility/order planning, collections, updates, and rollback;
5. signatures, scheduled remote-object checks, and larger screenshot/preview hosting when needed.

Stabilizing the catalog and validation before hard-coding mod URLs in the launcher is deliberate.
