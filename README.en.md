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
> **Status**: the repository now has categories, schemas for mods and collections, artifact-level dependency/incompatibility/order constraints, a catalog generator, CI validation, and publication rules. It currently lists 15 client mods: three UV V3 entries, two Rzhev V1 entries, two Artillery Flare V1 entries, and eight entries from the BFV 3635338 collection. There are no collections yet. The Tonga-Pilot Mod page and installer are still planned. This repository never installs mods or modifies game files.

## What this is

- **A machine-readable catalog**: the launcher reads one [`catalog/index.json`](catalog/index.json). It does not clone the repository or enumerate directories.
- **A validated data contract**: each mod keeps a manifest under `mods/<category>/<id>/`, and each curated selection keeps one under `collections/<id>/`; CI checks categories, versions, artifact-level dependencies, incompatibilities, order, filenames, download metadata, and whether the generated index is current.
- **A clean distribution boundary**: metadata lives on `main` and packages are hosted at HTTPS URLs; a download URL may move with a new release, while the package bytes, size, and SHA-256 for one version stay fixed, and the launcher verifies them against its selected index snapshot.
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
│  ├─ icons/                   # optional square PNG thumbnails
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
│  ├─ build_catalog.py         # generate, or --check for staleness
│  ├─ check_mod_submission.py  # author preflight for one mod and local packages
│  └─ sync_releases_to_cnb.py  # mirror published GitHub Releases and assets to CNB
├─ templates/                  # mod, server-plugin, and collection templates
├─ tests/                      # offline validation and generation tests
├─ docs/                       # bilingual architecture and author guides
└─ .github/workflows/          # catalog validation and CNB mirror
```

## Publishing a mod

1. Upload the package to an HTTPS URL and keep the final local file for checking.
2. Copy [`templates/fbmod-mod.json`](templates/fbmod-mod.json) or [`templates/tonga-plugin-mod.json`](templates/tonga-plugin-mod.json) to `mods/<category>/<id>/mod.json`. The directory names must match the manifest's `category` and `id`.
3. Fill in bilingual names and summaries, author, source, license, package URLs, and install details. Add dependency, incompatibility, or order fields only when they apply. Replace every example domain and placeholder text. You may optionally add a square `catalog/icons/<id>.png` thumbnail and declare `icon`; author-provided guides, source kits, AI prompts, attribution, or checksum manifests may be published as separate HTTPS files and registered in the optional `attachments` array. See the [mod author submission guide](docs/MOD_AUTHOR_GUIDE.en.md). To provide a fixed recommendation, add a collection according to [`collections/README.en.md`](collections/README.en.md); do not use a category as a substitute.
4. Run from the repository root:

```powershell
python -m pip install -r requirements-dev.txt
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package dist/my-mod-1.0.0.fbmod --update-package-metadata
python scripts/build_catalog.py
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package dist/my-mod-1.0.0.fbmod
python scripts/validate_catalog.py
python scripts/build_catalog.py --check
python -m unittest discover -s tests -v
```

`--update-package-metadata` fills only the final file's size and SHA-256. The normal check also validates the index and server-plugin ZIP structure; `--package` can omit the artifact id when the file name uniquely matches. See the [mod author submission guide](docs/MOD_AUTHOR_GUIDE.en.md) for full usage.

5. Open a pull request. Do not hand-edit `catalog/index.json`; the build script owns it.

A server-plugin ZIP must have exactly one top-level directory whose name equals `install.pluginDirectory`. Paths use `/` and must not contain absolute paths, drive letters, `..`, `.`, empty segments, symlinks, or special files. See the install contract in the [architecture document](docs/ARCHITECTURE.en.md#7-install-and-rollback-contract).

## How the launcher reads it

Fetch `catalog/index.json` as a static file, cache it with `ETag` / `If-None-Match`, check `schemaVersion` and `revision`, then replace the local snapshot atomically. The list always comes from one complete snapshot. Downloads use the URL, size, and digest from that snapshot; do not reread `main` midway through an operation. A later snapshot may update the download URL, but it must not change the package contents and digest for the same version.

The CNB mirror exposes the static catalog at `https://cnb.cool/OldCat-CN/Tonga-Pilot-Mod/-/git/raw/main/catalog/index.json`. A failed primary request may fall back to that complete snapshot, but categories, mods, and package URLs from different sources must never be combined. Launchers should read categories and localized names from the index dynamically. New categories, unknown channels, and unknown artifact kinds must remain displayable; only explicitly supported install combinations may be handled automatically, and an unsupported future `schemaVersion` must still be rejected with an update prompt.

Each mod may carry an optional square `icon` thumbnail (96×96 PNG; at most 128×128 and 256 KiB). `icon.path` is resolved relative to the `catalog/index.json` URL, so the CNB mirror also serves its own thumbnails; the manifest records the actual file size and SHA-256. Launchers should load visible cards lazily, cache by digest, and keep the category placeholder when an image is missing or fails, instead of downloading the package or requesting the original icon.

Each mod may also declare an optional top-level `attachments[]` array for author-provided guides, source archives, AI prompts, attribution files, or checksum manifests that users download directly. Each entry has a stable `id`, `role` (`guide`, `source`, `prompt`, `attribution`, `checksum`, or `other`), localized `title`, `fileName`, an HTTPS `url`, exact `size` and `sha256`, plus optional `description`, `language`, and `contentType`. Launchers must show these in a separate attachments/documents area, verify downloads, never open or execute them automatically, and never treat them as install artifacts, enabled components, dependencies, or Collection members. Attachment files stay at external or Release HTTPS URLs and are not committed to Git; moving an attachment URL leaves its contents and digest unchanged.

Artifacts may declare an optional `releaseTag` naming the Release that contains the package, such as `uv-v3`. A GitHub/CNB Release download URL must use a `releaseTag` that matches the tag in the URL; mods distributed in the same Release share the tag. The field only identifies the published package for grouping and sorting. It does not change the package URL, size, digest, or installation rules; when moving a package to another Release, update `url` and `releaseTag` together. Older launchers ignore it and older catalogs without it remain readable.

The launcher should not clone the catalog or download every mod at startup. The recommended flow is:

> browse categories → choose mods or a collection → resolve dependencies, incompatibilities, and order → download and verify → confirm apply → close the game → install through adapters → launch the game

## Documentation and collaboration

- [Mod author submission guide](docs/MOD_AUTHOR_GUIDE.en.md): packaging, manifest fields, local checks, and the pull request process
- [Mod directory notes](mods/README.en.md): checks before submitting
- [Collection directory notes](collections/README.en.md): members, order, and tested scope for a curated selection
- [Compatibility design](docs/Mod兼容性优化方案.md) and [launcher handoff](docs/启动器兼容性交接说明.md): design record and future launcher boundary (Chinese)
- [AGENTS.md](AGENTS.md): operating constraints for automated collaborators and maintainers
- [GitHub repository](https://github.com/OldCat-CN/Tonga-Pilot-Mod) · [CNB mirror](https://cnb.cool/OldCat-CN/Tonga-Pilot-Mod)

Before submitting, confirm that no package or runtime data is committed; no placeholder URL, placeholder digest, or invented test claim remains; third-party mods have explicit provenance and licensing; and both language variants are updated.

## Usage boundaries and licensing

### Unofficial project

Tonga-Pilot-Mod is a mod catalog and distribution specification project for the Tonga-Pilot launcher. It is not an official Electronic Arts Inc., DICE, Frosty, or TONGA project, and does not represent their positions or carry their endorsement. Names, logos, and related materials such as Battlefield V, Frosty, TONGA, and Tonga-Pilot remain the property of their respective rights holders.

This repository maintains catalog specifications, schemas, scripts, documentation, and mod/collection metadata. It does not contain the game itself. Passing repository validation only means that the data and references are internally consistent; it does not mean official approval, a security audit, or in-game verification.

This repository and its companion launcher are only for TONGA servers and authorized private-LAN environments. They must not be used on official Battlefield V servers or official community servers. The repository provides no way to bypass anti-cheat, access controls, or terms of service.

### Third-party content and licensing

Original catalog specifications, schemas, scripts, and documentation in this repository are licensed under [GNU GPL v3.0](LICENSE). Third-party mods, plugins, tools, and the game assets, models, textures, audio, screenshots, and trademarks they contain remain the property of their respective authors or rights holders. This repository's license does not automatically cover third-party mods or grant redistribution rights to game assets.

Catalog `icon` thumbnails are derived from the corresponding mod icons, while `attachments` point to original author-published materials. Both remain subject to the corresponding authors' rights and licenses; the repository's GPLv3 does not relicense them.

Maintainers require contributors to provide author, source, and license information. Automated validation is not a substitute for verifying rights, security, compatibility, or fitness for a particular purpose. Listing or displaying content is not an endorsement, authorization, or guarantee of continued availability.

### Use at your own risk

This repository is provided “as is”. No warranty is made that its catalog, scripts, links, or third-party content are accurate, complete, continuously available, compatible, secure, or fit for a particular purpose. To the extent permitted by applicable law, the maintainers are not liable for losses arising from the use of, or inability to use, this repository or third-party content. Nothing in this notice excludes or limits liability that cannot lawfully be excluded or limited, or changes the terms of GPLv3 in [LICENSE](LICENSE).

### Rights notices

If you believe content in this repository infringes your copyright, trademark, or other rights, please contact us through [GitHub Issues](https://github.com/OldCat-CN/Tonga-Pilot-Mod/issues) and mark your request “Rights Notice”. Please provide:

- the exact repository path, filename, catalog entry, or link;
- the right you claim and its basis, or enough information to identify the work and authorization;
- a description of the allegedly unauthorized use;
- a contact method for our reply.

Do not post sensitive information in a public issue. If supporting materials are needed, please explain this first so the maintainers can provide a private channel.

We will review notices as soon as reasonably possible. For entries with clear evidence or an obvious risk in continued display, we will remove or stop displaying the relevant manifests, links, and content hosted by this project, and regenerate `catalog/index.json` where necessary. We may request more information, and you may submit a basis for restoration if you believe content was removed in error. Acting on a notice is not an admission that infringement occurred. For files hosted independently by third parties and outside this project's control, we can remove or stop displaying only the links and metadata in this repository.
