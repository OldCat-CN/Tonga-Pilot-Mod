# Architecture

This document defines the data contract and publication model of the Tonga-Pilot Mod repository, and describes how the [Tonga-Pilot](https://github.com/OldCat-CN/Tonga-Pilot) launcher should consume it. It specifies the **protocol between this repository and the launcher**. Launcher UI and installer code live in the launcher repository.

## 1. Scope

This repository is a **mod catalog and distribution specification** for Battlefield V TONGA servers and authorized private-LAN environments. It is not a game runtime, not a replacement for Frosty, and does not modify game files itself.

| This repository owns | The launcher owns |
| --- | --- |
| Categories, mod metadata, compatibility declarations | Browsing, search, filtering, and display |
| Artifact types, URLs, byte sizes, SHA-256 digests | Downloading, verification, caching, installation, rollback |
| Dependency, conflict, and load-order declarations | Resolving dependencies and executing an install plan |
| Schemas, generators, and CI validation | Presenting maturity and handling failures |
| Source and license metadata | Checking authorization and usage boundaries before applying |

The repository currently contains schemas, validation, and an empty catalog. It does not yet list production mods, and the launcher's Mod page is still planned. Valid metadata does not mean that an archive has passed an in-game test.

## 2. Distribution: main, tags, and Releases

### 2.1 Read main by default

`main` is the default catalog endpoint. Maintainers should enable branch protection so the `validate` check is required before merge. The launcher reads `catalog/index.json` from `main`; it **does not clone the repository or walk directories**.

This keeps discovery immediate after a merge without a second release-publication step. The existing [CNB mirror workflow](../.github/workflows/sync-to-cnb.yml) mirrors branches and tags, so a catalog committed to Git can also be mirrored. A static index avoids GitHub Contents/Releases API enumeration and API rate limits.

### 2.2 Mutable index, immutable packages

The index may advance with `main`. Every package it references must remain fixed:

- one mod version maps to one HTTPS URL;
- that URL's bytes, size, and SHA-256 never change;
- old versions stay available long enough to support rollback;
- a corrected build gets a new mod version instead of replacing an old file.

Do not assume `main` is unchanged between two requests. Cache one complete index and use that snapshot for the operation. The package URL and digest come from that snapshot, not from a fresh read of `main` during download.

### 2.3 Releases hold files, not discovery

GitHub Releases are suitable for `.fbmod` files, plugin ZIPs, and version archives. They are not the catalog discovery mechanism. Tags mark reproducible catalog snapshots.

**The current CNB workflow mirrors Git refs only; it does not upload GitHub Release assets.** A release-only download URL would therefore be unavailable through CNB unless assets are mirrored separately or hosted elsewhere.

Base endpoints should be configurable in the launcher. A failed primary request may fall back to a still-valid local cache and then to a configured mirror. Never combine categories, mods, and package URLs from different snapshots into one catalog.

### 2.4 Stable and beta content

Each mod declares `channel: "stable" | "beta"` and `maturity`. The launcher may hide beta content by default, but existence on `main` never makes a mod “verified.”

Use one `main` entry initially. A trial channel can use a separate index or branch later. Do not maintain a manually synchronized `release` branch. Use tags for whole-catalog snapshots.

## 3. Repository layout and generated files

```text
.
├─ catalog/
│  ├─ categories.json        # hand-maintained category source
│  └─ index.json             # generated launcher entry point
├─ mods/
│  ├─ README.md
│  └─ <category>/<mod-id>/mod.json
├─ schemas/
│  ├─ categories.schema.json
│  ├─ mod.schema.json
│  └─ catalog.schema.json
├─ scripts/
│  ├─ catalog_lib.py
│  ├─ validate_catalog.py
│  └─ build_catalog.py
├─ templates/
├─ tests/
├─ docs/
└─ .github/workflows/
```

| File | Kind | Edited by |
| --- | --- | --- |
| `catalog/categories.json` | Category source | Maintainers |
| `mods/<category>/<id>/mod.json` | Mod metadata source | Contributors |
| `catalog/index.json` | Complete catalog | `build_catalog.py` only |
| `schemas/*.json` | Machine-readable contract | Maintainers |
| `assets/` | Icons and other small assets | Maintainers |

Category directories are for maintainers and reviewers. The launcher derives categories, ordering, and localized labels from the index, not from directory names.

Packages are not committed to `main`. Git and the CNB ref mirror handle text well; they are not a durable binary delivery layer, and they do not mirror Release attachments.

### 3.1 Index contents

The index contains `schemaVersion` (currently `1`), a deterministic `revision`, ordered `categories`, and complete `mods`. The launcher does not need one request per `mod.json`.

`revision` is the SHA-256 of the UTF-8, key-sorted, compact JSON representation of the index without `revision`. It detects content changes; it is **not** a publisher signature.

## 4. Data model

The complete constraints live in [`schemas/mod.schema.json`](../schemas/mod.schema.json). A manifest may use `$schema` as an editor hint; that property is removed from the generated catalog.

### 4.1 Identity and display

- `id`: lowercase letters, digits, and hyphens; never reused;
- `version`: SemVer, such as `1.2.0` or `1.3.0-beta.1`;
- `name`, `summary`, and `description` must provide both `zh-CN` and `en`;
- `category` is one primary category;
- `tags` adds up to 12 cross-cutting slugs;
- `authors`, `license`, `source`, and `homepage` record provenance and rights.

The primary category answers “what is this mainly?” Tags answer “what else does it touch?” A bot mod can be in `gameplay` with `server` and `ai` tags while its artifact is still a server plugin.

### 4.2 Artifacts

A mod has at least one artifact. Kind and install strategy are paired so a launcher never treats a resource package as executable content:

| `kind` | `target` | `install.strategy` | Meaning |
| --- | --- | --- | --- |
| `fbmod` | `client` | `frosty-pack` | Client resources handled by a Frosty adapter |
| `tonga-plugin` | `server` | `tonga-plugin` | Server plugin ZIP, extracted and registered |
| `external-tool` | `none` | `manual` | Tool shown with instructions; never auto-installed |
| `manual-archive` | `none` | `manual` | Archive without a reliable automatic installer |

Every artifact records an id unique within the mod, a basename-only `fileName`, an HTTPS `url` without embedded credentials, the exact byte `size`, and a non-placeholder `sha256`.

A mod may contain both a client `.fbmod` and a server plugin. The launcher resolves targets, dependencies, and rollback separately; “enabled” must not collapse these distinct actions into one switch.

### 4.3 Compatibility and maturity

- `compatibility.bfvDataHeads`: tested Battlefield V data heads;
- `compatibility.frostyVersions`: tested Frosty versions;
- `compatibility.pilot`: a SemVer range for the launcher;
- `compatibility.notes`: known limits outside the tested range;
- `channel`: `stable` or `beta`;
- `maturity`: `experimental`, `tested`, or `stable`;
- `updatedAt` and `publishedAt`: RFC 3339 timestamps with a timezone.

These are author declarations and maintainer review records, not automatic runtime results. The launcher filters against the installed versions and surfaces risk. “The archive opens” is not “the mod works in game.”

### 4.4 Dependencies, conflicts, and order

- `dependencies[].id` must exist in the catalog.
- `minVersion`, when present, is the minimum acceptable dependency version.
- `conflicts[].id` must exist so typos do not create silent no-op rules.
- `conflicts[].reason` should be localized.
- `loadOrder` defaults to 100; lower values apply first within the same loader.

Validation rejects unknown targets, self-dependencies, self-conflicts, duplicates, the same mod declared as both a dependency and a conflict, and dependencies that do not meet their minimum version. The launcher applies conflicts symmetrically: if A conflicts with B, selecting A prevents enabling B.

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

To publish:

1. Create or update `mods/<category>/<id>/mod.json`; start from `templates/` when useful.
2. Upload the package to an immutable HTTPS URL and obtain its real size and SHA-256.
3. Fill in provenance, license, compatibility, maturity, dependencies, and conflicts. Only claim tested versions.
4. Validate, regenerate, and check the index.
5. Merge through a pull request after validation. Validation and the CNB mirror run independently on push; the mirror does not wait for validation. Configure branch protection to require `validate`.

CI does not download packages by default. A release step may later verify remote size and hash. A green check means the sources and references are self-consistent; it is not a security audit or an in-game acceptance test.

## 6. Launcher integration

The modules below belong in the Tonga-Pilot repository. Their names express responsibilities and do not have to match existing classes.

### 6.1 Layers

Suggested `TongaPilot.Core` responsibilities:

- `ModCatalogDocument`: strict initial model for the supported `schemaVersion`;
- `ModCatalogClient`: conditional requests, cache, mirrors, schema and revision checks;
- `ModPackageStore`: streamed download, exact size and digest checks, content-addressed cache;
- `ModResolver`: SemVer ranges, dependencies, conflicts, compatibility, and profiles;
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

- have exactly one top-level directory whose name equals `install.pluginDirectory`;
- contain the files the plugin needs under that directory;
- contain no absolute paths, `..`, symlinks, or device files;
- not require overwriting player runtime data or author-local configuration.

Extract to staging, inspect it, then install under BFV `plugins\<pluginDirectory>`. When `registerInModList` is true, maintain `plugins\modlist.txt` in `loadOrder` while preserving existing entries. Updates preserve runtime data, user configuration, and manually installed copies unless the user explicitly replaces them. Only the server or host needs this artifact; clients do not install it automatically.

If an existing non-launcher directory occupies the target, show it as “user-managed” and never take it over silently.

### 7.3 external-tool and manual-archive

Show source, provenance, digest, and instructions. The user performs the installation. The launcher never runs bundled executables or scripts automatically and never labels these artifacts as verified or applied by the launcher.

### 7.4 One-click flow

An explicit flow may be:

> choose mods → resolve dependencies and conflicts → download and verify → build plan → confirm → close game → apply → launch game

Do not download and apply the entire catalog on every launcher start. Profiles freeze a selected, ordered set. Check dependencies and conflicts before switching profiles and retain the previous profile if apply fails.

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
- unknown future categories go into an `other` group while retaining their original slug;
- empty categories are allowed, but do not invent filler mods;
- an integration pack is a future Collection or Preset, not a peer category that overlaps every other category.

There is intentionally no `other` source category. It is only a launcher fallback for unknown categories and must not be assigned to normal mods.

## 9. Security, rights, and usage

- SHA-256 and HTTPS detect corruption, replacement, and link issues. If the catalog itself is replaced, its digests change too. They do not prove publisher identity. Stronger assurance needs an independently hosted or offline-distributed signature.
- Never put tokens, cookies, account data, personal paths, or private contact information in a manifest.
- Never execute downloaded executables, scripts, or plugin fragments automatically. A server plugin executes code on the host; users must understand its source and privileges.
- Third-party mods keep their own licenses, attribution, and redistribution terms. The repository's GPLv3 does not automatically cover them, and listing an address is not a redistribution license.
- Tonga-Pilot and these mods are only for TONGA servers and authorized private-LAN environments. They must not be used on official or official-community servers. This repository provides no anti-cheat or access-control bypass.
- Remove local paths, IP addresses, accounts, and tokens from public logs and error reports.

## 10. Evolution

Increment `schemaVersion` only for incompatible changes. Optional fields may be added while keeping the major version; launchers must reject unknown future major versions instead of guessing.

Suggested launcher milestones:

1. catalog fetch, cache, categories, details; download only, no game changes;
2. download verification, local package cache, separate installed/applied states;
3. server plugin install and rollback; Frosty adapter applies client resources;
4. profiles, dependency/conflict planning, updates, and rollback;
5. signatures, scheduled remote-object checks, screenshot hosting, and CNB asset mirroring when needed.

Stabilizing the catalog and validation before hard-coding mod URLs in the launcher is deliberate.
