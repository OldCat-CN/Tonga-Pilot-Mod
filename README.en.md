<h1 align="center">
  <img src="assets/branding/launcher-icon.svg" alt="Tonga-Pilot icon" width="78" height="78"> <img src="assets/branding/tonga-pilot-mod-wordmark.svg" alt="TONGA PILOT MOD" height="78">
</h1>

<p align="center">A mod catalog and distribution specification for the Battlefield V TONGA ecosystem, giving the <a href="https://github.com/OldCat-CN/Tonga-Pilot">Tonga-Pilot</a> launcher a verifiable, categorized, extensible foundation for one-click acquisition.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue.svg" alt="GPL-3.0 license"></a>
  <img src="https://img.shields.io/badge/catalog%20schema-v1-22c55e.svg" alt="Catalog schema v1">
  <a href="https://github.com/OldCat-CN/Tonga-Pilot-Mod/actions/workflows/validate-catalog.yml"><img src="https://github.com/OldCat-CN/Tonga-Pilot-Mod/actions/workflows/validate-catalog.yml/badge.svg?branch=main" alt="Validate catalog"></a>
  <img src="https://img.shields.io/badge/for-Tonga--Pilot-f59e0b.svg" alt="For Tonga-Pilot">
</p>

<p align="center">
  <a href="README.md">简体中文</a> | <strong>English</strong>
</p>

> [!NOTE]
> **Status**: the repository now has categories, schemas for mods and collections, artifact-level dependency/incompatibility/order constraints, a catalog generator, CI validation, and publication rules, but does not yet list production mods or collections. The Tonga-Pilot Mod page and installer are still planned. This repository never installs mods or modifies game files.

## What this is

- **A machine-readable catalog**: the launcher reads one [`catalog/index.json`](catalog/index.json). It does not clone the repository or enumerate directories.
- **A validated data contract**: each mod keeps a manifest under `mods/<category>/<id>/`, and each curated selection keeps one under `collections/<id>/`; CI checks categories, versions, artifact-level dependencies, incompatibilities, order, filenames, download metadata, and whether the generated index is current.
- **A clean distribution boundary**: metadata lives on `main`; packages live at immutable HTTPS URLs; the launcher checks size and SHA-256 after downloading.
- **Rollback-aware semantics**: “downloaded,” “installed,” “enabled,” and “applied” are separate states; failures restore old files and configuration.
- **Bilingual community metadata**: categories, names, summaries, and compatibility notes can provide Chinese and English together.

This repository does not contain launcher source, a Frosty runtime, TONGA binaries, or the game itself.

## Categories

Categories are for browsing. Installation mechanics are described separately. A mod has one primary category; cross-cutting aspects use tags.

| Category | What belongs here |
| --- | --- |
| **Weapons & Infantry** | Infantry weapons, attachments, gadgets, ammunition, class equipment |
| **Vehicles** | New vehicles, weapons, crews and slots, handling, equipment, capacity |
| **Maps & Modes** | Map variants, weather and time, objectives and spawns, mode rules |
| **Characters & Cosmetics** | Factions, characters, uniforms, skins, flags, visual replacements |
| **Gameplay & Bots** | Bots, balance, respawning, progression, economy, broader mechanics |
| **Visuals & Audio** | Lighting, textures, model replacements, effects, sound, voice |
| **UI & Quality of Life** | HUD, menus, input, interface, usability |
| **Server & Tools** | Server plugins, administration tools, installers, utilities |

Integration packs are represented by a Collection, not as a peer category. See [`catalog/categories.json`](catalog/categories.json) and the [architecture document](docs/ARCHITECTURE.en.md#8-categories) for stable category identifiers.

## Artifact types

| Type | Target | Launcher behavior |
| --- | --- | --- |
| `fbmod` → `frosty-pack` | Client | Create/update a pack, compile, and apply through a supported Frosty adapter; caching the file is not applying it |
| `tonga-plugin` → `tonga-plugin` | Server | Verify the ZIP, extract into `plugins`, and update `modlist.txt` when requested; players do not install it |
| `external-tool` → `manual` | None | Show provenance, instructions, and digests; the user installs and runs it |
| `manual-archive` → `manual` | None | An archive without a reliable automatic installer; never presented as auto-installed |

A mod can contain both a client resource package and a server plugin. The launcher resolves, installs, and rolls back each artifact separately.

## Repository layout

```text
.
├─ catalog/
│  ├─ categories.json          # category names, descriptions, ordering
│  └─ index.json               # generated launcher entry point
├─ mods/
│  └─ <category>/<mod-id>/
│     └─ mod.json              # contributor-authored manifest
├─ collections/
│  └─ <collection-id>/
│     └─ collection.json       # contributor-authored curated selection
├─ schemas/
│  ├─ categories.schema.json
│  ├─ mod.schema.json
│  ├─ collection.schema.json
│  └─ catalog.schema.json
├─ scripts/
│  ├─ validate_catalog.py      # validate source files
│  └─ build_catalog.py         # generate, or --check for staleness
├─ templates/                  # mod, server-plugin, and collection templates
├─ tests/                      # offline validation and generation tests
├─ docs/                       # bilingual architecture documents
└─ .github/workflows/          # catalog validation and CNB mirror
```

Packages are not committed to `main`. The repository records URLs, byte sizes, and SHA-256 digests only. GitHub Releases may hold packages, but the current CNB workflow mirrors Git branches and tags only; it **does not mirror Release assets**.

## Publishing a mod

1. Upload the package to a fixed HTTPS URL and record its exact size and SHA-256.
2. Copy [`templates/fbmod-mod.json`](templates/fbmod-mod.json) or [`templates/tonga-plugin-mod.json`](templates/tonga-plugin-mod.json) to `mods/<category>/<id>/mod.json`. The directory names must match the manifest's `category` and `id`.
3. Fill in bilingual names and summaries, author, source, license, tested compatibility, and artifact-level dependencies, incompatibilities, and order constraints. Replace every example domain, size, placeholder digest, and placeholder text. To provide a fixed recommendation, add a collection according to [`collections/README.en.md`](collections/README.en.md); do not use a category as a substitute.
4. Run from the repository root:

```powershell
python -m pip install -r requirements-dev.txt
python scripts/validate_catalog.py
python scripts/build_catalog.py
python scripts/build_catalog.py --check
python -m unittest discover -s tests -v
```

5. Open a pull request. Do not hand-edit `catalog/index.json`; the build script owns it.

A server-plugin ZIP must have exactly one top-level directory whose name equals `install.pluginDirectory`. It must not contain absolute paths, `..`, or symlinks. See the install contract in the [architecture document](docs/ARCHITECTURE.en.md#7-install-and-rollback-contract).

## How the launcher reads it

Fetch `catalog/index.json` as a static file, cache it with `ETag` / `If-None-Match`, check `schemaVersion` and `revision`, then replace the local snapshot atomically. The list always comes from one complete snapshot. Downloads use the fixed URL, size, and digest from that snapshot; do not reread `main` midway through an operation.

The launcher should not clone the catalog or download every mod at startup. The recommended flow is:

> browse categories → choose mods or a collection → resolve dependencies, incompatibilities, and order → download and verify → confirm apply → close the game → install through adapters → launch the game

For module boundaries, state, rollback, and security boundaries, read:

- [Architecture (English)](docs/ARCHITECTURE.en.md)
- [架构说明（简体中文）](docs/ARCHITECTURE.md)

## Documentation and collaboration

- [Architecture](docs/ARCHITECTURE.en.md): data model, `main` vs. Releases, launcher integration, installation and rollback contract
- [架构说明](docs/ARCHITECTURE.md): Chinese version
- [Mod directory notes](mods/README.en.md): checks before submitting
- [Collection directory notes](collections/README.en.md): members, order, and tested scope for a curated selection
- [Compatibility design](docs/Mod兼容性优化方案.md) and [launcher handoff](docs/启动器兼容性交接说明.md): design record and future launcher boundary (Chinese)
- [AGENTS.md](AGENTS.md): operating constraints for automated collaborators and maintainers
- [GitHub repository](https://github.com/OldCat-CN/Tonga-Pilot-Mod) · [CNB mirror](https://cnb.cool/OldCat-CN/Tonga-Pilot-Mod)

Before submitting, confirm that no package or runtime data is committed; no placeholder URL, placeholder digest, or invented test claim remains; third-party mods have explicit provenance and licensing; and both language variants are updated.

## Usage boundaries and licensing

This repository and its companion launcher are only for TONGA servers and authorized private-LAN environments. They must not be used on official Battlefield V servers or official community servers. The repository provides no way to bypass anti-cheat, access controls, or terms of service.

Original catalog specifications, schemas, scripts, and documentation in this repository are licensed under [GNU GPL v3.0](LICENSE). Battlefield V, Frosty, TONGA, Tonga-Pilot, and third-party mods retain their own rights and licenses. This repository's license does not automatically cover third-party mods or grant redistribution rights to game assets.
