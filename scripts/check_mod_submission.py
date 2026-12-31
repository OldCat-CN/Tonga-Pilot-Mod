#!/usr/bin/env python3
"""Check one mod submission before opening a pull request.

The manifest must already be placed at ``mods/<category>/<id>/mod.json``.
Repository validation and the generated-index check are the same checks used by
CI. Supplying ``--package`` additionally verifies a local release file against
the manifest and validates the layout of a server-plugin ZIP. Package paths are
matched to artifacts by file name unless ``ARTIFACT_ID=PATH`` is supplied.
``--update-package-metadata`` writes only the measured size and SHA-256 values.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import stat
import sys
import zipfile
from pathlib import Path, PurePosixPath

from catalog_lib import (
    CatalogError,
    build_catalog,
    catalog_index_errors,
    load_json,
    render_json,
    validate_generated_catalog,
    validate_repo,
)


ROOT = Path(__file__).resolve().parent.parent
WINDOWS_DRIVE_PATTERN = re.compile(r"^[A-Za-z]:")
SHORT_SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "manifest",
        help="path to mods/<category>/<id>/mod.json",
    )
    parser.add_argument(
        "--package",
        action="append",
        default=[],
        metavar="[ARTIFACT_ID=]PATH",
        help=(
            "local release file for an artifact; repeat for multiple artifacts. "
            "The artifact id is optional when the file name uniquely matches "
            "the manifest's fileName. The file is never uploaded or committed."
        ),
    )
    parser.add_argument(
        "--update-package-metadata",
        action="store_true",
        help=(
            "write the measured size and SHA-256 into the manifest for the "
            "supplied --package files, then exit; this does not validate the "
            "whole submission or rebuild catalog/index.json"
        ),
    )
    return parser.parse_args(argv)


def _display_path(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def canonical_manifest_path(root: Path, supplied: str) -> Path | None:
    """Return the resolved manifest path only when it is in its catalog slot."""

    candidate = Path(supplied)
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate
    candidate = candidate.resolve()
    resolved_root = root.resolve()
    try:
        relative = candidate.relative_to(resolved_root)
    except ValueError:
        return None
    if (
        len(relative.parts) != 4
        or relative.parts[0] != "mods"
        or relative.parts[3] != "mod.json"
    ):
        return None
    return candidate


def parse_package_specs(
    specs: list[str],
    artifacts: dict[str, dict],
) -> tuple[dict[str, Path], list[str]]:
    """Parse package paths, matching omitted ids by exact manifest file name."""

    packages: dict[str, Path] = {}
    errors: list[str] = []
    for spec in specs:
        artifact_id: str | None = None
        raw_path = spec
        prefix, separator, remainder = spec.partition("=")
        if separator and SHORT_SLUG_PATTERN.fullmatch(prefix):
            if not remainder:
                errors.append(
                    f"invalid --package value {spec!r}: expected "
                    "ARTIFACT_ID=PATH or a file matching fileName"
                )
                continue
            if prefix not in artifacts:
                errors.append(
                    f"--package refers to unknown artifact {prefix!r} "
                    "in the selected mod"
                )
                continue
            artifact_id = prefix
            raw_path = remainder
        else:
            package_name = Path(spec).name
            matches = sorted(
                candidate_id
                for candidate_id, artifact in artifacts.items()
                if artifact.get("fileName") == package_name
            )
            if not matches:
                errors.append(
                    f"cannot match --package {spec!r} by file name; use "
                    "ARTIFACT_ID=PATH or set the manifest's fileName"
                )
                continue
            if len(matches) > 1:
                errors.append(
                    f"--package {spec!r} is ambiguous for artifacts "
                    f"{', '.join(repr(value) for value in matches)}; "
                    "use ARTIFACT_ID=PATH"
                )
                continue
            artifact_id = matches[0]

        if artifact_id in packages:
            errors.append(f"duplicate --package for artifact {artifact_id!r}")
            continue
        packages[artifact_id] = Path(raw_path)
    return packages, errors


def file_size_and_sha256(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def validate_plugin_archive(
    archive_path: Path,
    plugin_directory: str,
) -> list[str]:
    """Check the server-plugin ZIP contract without extracting the archive."""

    errors: list[str] = []
    label = archive_path.name
    try:
        with zipfile.ZipFile(archive_path) as archive:
            infos = archive.infolist()
            if not infos:
                return [f"{label}: archive is empty"]

            top_levels: set[str] = set()
            for info in infos:
                # ``filename`` is normalized to forward slashes on Windows;
                # inspect the raw central-directory name for separators.
                name = info.orig_filename
                location = f"{label}: entry {name!r}"
                if not name:
                    errors.append(
                        f"{label}: archive contains an entry with an empty name"
                    )
                    continue
                if "\\" in name:
                    errors.append(
                        f"{location}: use '/' as the path separator, not '\\'"
                    )
                    continue
                if name.startswith("/") or WINDOWS_DRIVE_PATTERN.match(name):
                    errors.append(f"{location}: absolute path is not allowed")
                    continue

                is_directory = name.endswith("/")
                path_part = name[:-1] if is_directory else name
                if not path_part:
                    errors.append(f"{location}: path is empty")
                    continue
                segments = path_part.split("/")
                if any(segment in {"", ".", ".."} for segment in segments):
                    errors.append(
                        f"{location}: path must not contain '.', '..', "
                        "or empty segments"
                    )
                    continue
                if PurePosixPath(path_part).is_absolute():
                    errors.append(f"{location}: absolute path is not allowed")
                    continue
                if len(segments) == 1 and not is_directory:
                    errors.append(
                        f"{location}: archive root must contain only "
                        "the plugin directory"
                    )
                    continue

                top_levels.add(segments[0])
                unix_mode = info.external_attr >> 16
                file_type = stat.S_IFMT(unix_mode)
                if file_type == stat.S_IFLNK:
                    errors.append(f"{location}: symbolic links are not allowed")
                elif file_type not in {
                    0,
                    stat.S_IFREG,
                    stat.S_IFDIR,
                }:
                    errors.append(
                        f"{location}: device files and other special entries "
                        "are not allowed"
                    )

            if top_levels != {plugin_directory}:
                found = ", ".join(sorted(repr(value) for value in top_levels)) or "none"
                errors.append(
                    f"{label}: archive must contain exactly one top-level directory "
                    f"named {plugin_directory!r}; found {found}"
                )
    except FileNotFoundError:
        errors.append(f"{label}: archive does not exist")
    except zipfile.BadZipFile:
        errors.append(f"{label}: not a valid ZIP archive")
    except OSError as exc:
        errors.append(f"{label}: cannot read archive: {exc}")
    return errors


def _artifact_map(manifest: dict) -> dict[str, dict]:
    artifacts = {
        artifact.get("id"): artifact
        for artifact in manifest.get("artifacts", [])
        if isinstance(artifact, dict) and isinstance(artifact.get("id"), str)
    }
    return artifacts


def inspect_packages(
    manifest: dict,
    package_specs: list[str],
) -> tuple[list[dict], list[str]]:
    """Read local package metadata and validate server-plugin ZIP layouts."""

    artifacts = _artifact_map(manifest)
    packages, errors = parse_package_specs(package_specs, artifacts)
    records: list[dict] = []
    for artifact_id, package_path in sorted(packages.items()):
        artifact = artifacts.get(artifact_id)
        if artifact is None:
            errors.append(
                f"--package refers to unknown artifact {artifact_id!r} "
                "in the selected mod"
            )
            continue
        location_path = package_path
        if not location_path.is_absolute():
            location_path = Path.cwd() / location_path
        location_path = location_path.resolve()
        label = f"artifact {artifact_id!r} package {location_path.name!r}"
        if not location_path.is_file():
            errors.append(f"{label}: file does not exist or is not a regular file")
            continue

        try:
            actual_size, actual_sha256 = file_size_and_sha256(location_path)
        except OSError as exc:
            errors.append(f"{label}: cannot read file: {exc}")
            continue
        if artifact.get("kind") == "tonga-plugin":
            install = artifact.get("install", {})
            plugin_directory = install.get("pluginDirectory")
            if isinstance(plugin_directory, str):
                for error in validate_plugin_archive(
                    location_path,
                    plugin_directory,
                ):
                    errors.append(f"{label}: {error}")
        records.append(
            {
                "artifact": artifact,
                "label": label,
                "size": actual_size,
                "sha256": actual_sha256,
            }
        )
    return records, errors


def check_packages(
    manifest: dict,
    package_specs: list[str],
) -> list[str]:
    records, errors = inspect_packages(manifest, package_specs)
    for record in records:
        artifact = record["artifact"]
        label = record["label"]
        if artifact.get("size") != record["size"]:
            errors.append(
                f"{label}: size is {record['size']} bytes, "
                f"but the manifest declares {artifact.get('size')}"
            )
        if artifact.get("sha256") != record["sha256"]:
            errors.append(
                f"{label}: SHA-256 is {record['sha256']}, "
                f"but the manifest declares {artifact.get('sha256')!r}"
            )
    return errors


def update_package_metadata(
    root: Path,
    manifest_path: str,
    package_specs: list[str],
) -> tuple[list[str], int]:
    """Write measured size and SHA-256 values into the selected manifest."""

    manifest_file = canonical_manifest_path(root, manifest_path)
    if manifest_file is None:
        return [
            f"{manifest_path}: place the manifest at "
            "mods/<category>/<id>/mod.json inside this repository before checking"
        ], 0
    if not manifest_file.is_file():
        return [f"{_display_path(root, manifest_file)}: manifest does not exist"], 0
    if not package_specs:
        return ["--update-package-metadata requires at least one --package"], 0

    try:
        manifest = load_json(manifest_file)
    except CatalogError as exc:
        return [str(exc)], 0
    if not isinstance(manifest, dict):
        return [
            f"{_display_path(root, manifest_file)}: manifest must be a JSON object"
        ], 0

    records, errors = inspect_packages(manifest, package_specs)
    if errors:
        return errors, 0

    updated = 0
    for record in records:
        artifact = record["artifact"]
        if (
            artifact.get("size") != record["size"]
            or artifact.get("sha256") != record["sha256"]
        ):
            artifact["size"] = record["size"]
            artifact["sha256"] = record["sha256"]
            updated += 1
    if updated:
        manifest_file.write_text(
            render_json(manifest),
            encoding="utf-8",
            newline="\n",
        )
    return [], updated


def check_index(root: Path) -> list[str]:
    """Require catalog/index.json to match generated output byte for byte."""

    try:
        catalog = build_catalog(root)
    except CatalogError as exc:
        return [str(exc)]

    errors = [
        f"generated catalog: {error}"
        for error in validate_generated_catalog(root, catalog)
    ]
    errors.extend(catalog_index_errors(root, catalog))
    return errors


def validate_submission(
    root: Path,
    manifest_path: str,
    package_specs: list[str] | None = None,
) -> list[str]:
    """Return every error for one canonical mod manifest and optional packages."""

    package_specs = package_specs or []
    manifest = canonical_manifest_path(root, manifest_path)
    if manifest is None:
        return [
            f"{manifest_path}: place the manifest at "
            "mods/<category>/<id>/mod.json inside this repository before checking"
        ]
    if not manifest.is_file():
        return [f"{_display_path(root, manifest)}: manifest does not exist"]

    errors = validate_repo(root)
    if errors:
        return errors

    try:
        manifest_value = load_json(manifest)
    except CatalogError as exc:
        return [str(exc)]
    if not isinstance(manifest_value, dict):
        return [f"{_display_path(root, manifest)}: manifest must be a JSON object"]

    errors.extend(check_index(root))
    errors.extend(check_packages(manifest_value, package_specs))
    return errors


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    args = parse_args(argv)
    if args.update_package_metadata:
        try:
            errors, updated = update_package_metadata(
                root,
                args.manifest,
                args.package,
            )
        except CatalogError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            print(
                f"\nPackage metadata update failed with {len(errors)} error(s).",
                file=sys.stderr,
            )
            return 1

        manifest = canonical_manifest_path(root, args.manifest)
        if manifest is None:  # Defensive: update_package_metadata checked this.
            print(
                f"ERROR: {args.manifest}: manifest is outside the catalog layout",
                file=sys.stderr,
            )
            return 1
        relative = _display_path(root, manifest)
        if updated:
            print(
                f"Updated size and SHA-256 for {updated} artifact(s) in {relative}."
            )
        else:
            print(f"Package metadata already matched {relative}; no files changed.")
        print(
            "catalog/index.json was not changed. Run "
            "python scripts/build_catalog.py, then rerun this check without "
            "--update-package-metadata."
        )
        return 0

    try:
        errors = validate_submission(root, args.manifest, args.package)
    except CatalogError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(
            f"\nMod submission check failed with {len(errors)} error(s).",
            file=sys.stderr,
        )
        return 1

    manifest = canonical_manifest_path(root, args.manifest)
    if manifest is None:  # Defensive: validate_submission already rejected this.
        print(
            f"ERROR: {args.manifest}: manifest is outside the catalog layout",
            file=sys.stderr,
        )
        return 1
    relative = _display_path(root, manifest)
    print(
        f"Mod submission is valid: {relative} "
        f"({len(args.package)} package file(s) checked)."
    )
    print("Repository sources and catalog/index.json are current.")
    print(
        "This check does not verify remote URLs, security, rights, or in-game behavior."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
