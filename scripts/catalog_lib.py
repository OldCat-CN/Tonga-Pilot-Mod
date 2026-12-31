"""Shared catalog validation and generation logic.

Only Python's standard library is needed at runtime beyond ``jsonschema``.
The functions accept an explicit repository root so they can be tested against
temporary copies without touching the real catalog.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlparse

from jsonschema import Draft202012Validator, FormatChecker


SCHEMA_VERSION = 1
PROJECT_ID = "tonga-pilot-mod"
SEMVER_PATTERN = re.compile(
    r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)
WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    "COM1",
    "COM2",
    "COM3",
    "COM4",
    "COM5",
    "COM6",
    "COM7",
    "COM8",
    "COM9",
    "LPT1",
    "LPT2",
    "LPT3",
    "LPT4",
    "LPT5",
    "LPT6",
    "LPT7",
    "LPT8",
    "LPT9",
}
WINDOWS_FORBIDDEN_FILENAME_CHARS = set('<>:"/\\|?*')


class CatalogError(Exception):
    """An invalid catalog source or generated file."""


def load_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        raise CatalogError(f"missing file: {path}") from None
    except json.JSONDecodeError as exc:
        raise CatalogError(
            f"{path}:{exc.lineno}:{exc.colno}: invalid JSON: {exc.msg}"
        ) from None


def canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def render_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def schema_for(root: Path, name: str) -> dict[str, Any]:
    schema_path = root / "schemas" / name
    value = load_json(schema_path)
    if not isinstance(value, dict):
        raise CatalogError(f"{schema_path}: schema must be a JSON object")
    return value


def _json_path(parts: Any) -> str:
    result = "$"
    for part in parts:
        if isinstance(part, int):
            result += f"[{part}]"
        else:
            result += f".{part}"
    return result


def schema_errors(instance: Any, schema: dict[str, Any]) -> list[str]:
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(
        validator.iter_errors(instance),
        key=lambda item: (tuple(str(part) for part in item.path), item.message),
    )
    return [f"{_json_path(error.path)}: {error.message}" for error in errors]


def valid_https_url(value: str) -> bool:
    try:
        parsed = urlparse(value)
        _ = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and bool(parsed.hostname)
        and parsed.username is None
        and parsed.password is None
    )


def placeholder_url(value: str) -> bool:
    hostname = (urlparse(value).hostname or "").lower()
    return (
        hostname in {"example.com", "example.org", "example.net"}
        or hostname.endswith(".example")
        or hostname.endswith(".invalid")
    )


def valid_datetime(value: str) -> bool:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None


def valid_safe_filename(value: str) -> bool:
    if not value or value in {".", ".."}:
        return False
    if any(ord(character) < 32 for character in value):
        return False
    if any(character in WINDOWS_FORBIDDEN_FILENAME_CHARS for character in value):
        return False
    if value.endswith((" ", ".")):
        return False
    if value.split(".", 1)[0].upper() in WINDOWS_RESERVED_NAMES:
        return False
    return True


def _non_blank_localized(value: Any) -> bool:
    if not isinstance(value, dict):
        return True
    for locale in ("zh-CN", "en"):
        text = value.get(locale)
        if not isinstance(text, str) or not text.strip():
            return False
    return True


def _parse_semver(
    value: str,
) -> tuple[tuple[int, int, int], list[tuple[int, int | str]] | None]:
    match = SEMVER_PATTERN.fullmatch(value)
    if not match:
        raise CatalogError(f"invalid semantic version: {value!r}")
    core = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    prerelease = match.group(4)
    identifiers: list[tuple[int, int | str]] | None = None
    if prerelease is not None:
        identifiers = []
        for identifier in prerelease.split("."):
            if identifier.isdigit():
                identifiers.append((0, int(identifier)))
            else:
                identifiers.append((1, identifier))
    return core, identifiers


def compare_semver(left: str, right: str) -> int:
    """Return -1, 0, or 1 using SemVer precedence (build metadata ignored)."""

    left_core, left_pre = _parse_semver(left)
    right_core, right_pre = _parse_semver(right)
    if left_core != right_core:
        return -1 if left_core < right_core else 1
    if left_pre is None and right_pre is None:
        return 0
    if left_pre is None:
        return 1
    if right_pre is None:
        return -1
    if left_pre == right_pre:
        return 0
    return -1 if left_pre < right_pre else 1


def _load_categories(root: Path, errors: list[str]) -> list[dict[str, Any]]:
    path = root / "catalog" / "categories.json"
    try:
        value = load_json(path)
    except CatalogError as exc:
        errors.append(str(exc))
        return []

    for message in schema_errors(value, schema_for(root, "categories.schema.json")):
        errors.append(f"catalog/categories.json: {message}")

    categories = value.get("categories", []) if isinstance(value, dict) else []
    if not isinstance(categories, list):
        return []

    seen_ids: set[str] = set()
    seen_orders: set[int] = set()
    for index, category in enumerate(categories):
        if not isinstance(category, dict):
            continue
        category_id = category.get("id")
        if category_id in seen_ids:
            errors.append(
                f"catalog/categories.json: duplicate category id at index {index}: {category_id}"
            )
        elif isinstance(category_id, str):
            seen_ids.add(category_id)
        order = category.get("order")
        if isinstance(order, int):
            if order in seen_orders:
                errors.append(
                    f"catalog/categories.json: duplicate category order at index {index}: {order}"
                )
            seen_orders.add(order)
        if not _non_blank_localized(category.get("name")):
            errors.append(
                f"catalog/categories.json: category name at index {index} must not be blank"
            )
        if not _non_blank_localized(category.get("description")):
            errors.append(
                f"catalog/categories.json: category description at index {index} must not be blank"
            )
    return categories


def _load_mods(
    root: Path,
    category_ids: set[str],
    errors: list[str],
) -> list[tuple[Path, dict[str, Any]]]:
    mods: list[tuple[Path, dict[str, Any]]] = []
    mods_root = root / "mods"
    if not mods_root.exists():
        return mods

    schema = schema_for(root, "mod.schema.json")
    for path in sorted(mods_root.glob("*/*/mod.json")):
        relative = path.relative_to(root).as_posix()
        try:
            value = load_json(path)
        except CatalogError as exc:
            errors.append(str(exc))
            continue
        if not isinstance(value, dict):
            errors.append(f"{relative}: manifest must be a JSON object")
            continue

        for message in schema_errors(value, schema):
            errors.append(f"{relative}: {message}")

        folder_category = path.parent.parent.name
        folder_id = path.parent.name
        if value.get("category") != folder_category:
            errors.append(
                f"{relative}: category {value.get('category')!r} does not match folder "
                f"category {folder_category!r}"
            )
        if value.get("id") != folder_id:
            errors.append(
                f"{relative}: id {value.get('id')!r} does not match folder name {folder_id!r}"
            )
        category = value.get("category")
        if isinstance(category, str) and category not in category_ids:
            errors.append(f"{relative}: unknown category: {category!r}")

        if isinstance(value.get("version"), str):
            try:
                _parse_semver(value["version"])
            except CatalogError:
                # The JSON Schema already reports malformed versions.
                pass

        for field in ("updatedAt", "publishedAt"):
            timestamp = value.get(field)
            if isinstance(timestamp, str) and not valid_datetime(timestamp):
                errors.append(
                    f"{relative}: {field} must be an RFC 3339 date-time with a timezone"
                )

        for field in ("name", "summary", "description"):
            if field in value and not _non_blank_localized(value[field]):
                errors.append(f"{relative}: {field} must not contain blank localized text")

        compatibility = value.get("compatibility")
        if isinstance(compatibility, dict):
            if "notes" in compatibility and not _non_blank_localized(
                compatibility["notes"]
            ):
                errors.append(
                    f"{relative}: compatibility.notes must not contain blank localized text"
                )

        source = value.get("source")
        if isinstance(source, dict) and isinstance(source.get("url"), str):
            if not valid_https_url(source["url"]):
                errors.append(f"{relative}: source.url must be a valid HTTPS URL")
            elif placeholder_url(source["url"]):
                errors.append(f"{relative}: source.url still uses a placeholder domain")
        homepage = value.get("homepage")
        if isinstance(homepage, str) and not valid_https_url(homepage):
            errors.append(f"{relative}: homepage must be a valid HTTPS URL")
        elif isinstance(homepage, str) and placeholder_url(homepage):
            errors.append(f"{relative}: homepage still uses a placeholder domain")
        license_value = value.get("license")
        if isinstance(license_value, dict) and isinstance(license_value.get("url"), str):
            if not valid_https_url(license_value["url"]):
                errors.append(f"{relative}: license.url must be a valid HTTPS URL")
            elif placeholder_url(license_value["url"]):
                errors.append(f"{relative}: license.url still uses a placeholder domain")

        artifacts = value.get("artifacts")
        if isinstance(artifacts, list):
            seen_artifact_ids: set[str] = set()
            for artifact_index, artifact in enumerate(artifacts):
                if not isinstance(artifact, dict):
                    continue
                artifact_id = artifact.get("id")
                if artifact_id in seen_artifact_ids:
                    errors.append(
                        f"{relative}: duplicate artifact id at index {artifact_index}: {artifact_id}"
                    )
                elif isinstance(artifact_id, str):
                    seen_artifact_ids.add(artifact_id)

                file_name = artifact.get("fileName")
                if isinstance(file_name, str) and not valid_safe_filename(file_name):
                    errors.append(
                        f"{relative}: artifact {artifact_id!r} has an unsafe fileName"
                    )

                url = artifact.get("url")
                if isinstance(url, str) and not valid_https_url(url):
                    errors.append(
                        f"{relative}: artifact {artifact_id!r} url must be a valid HTTPS URL"
                    )
                elif isinstance(url, str) and placeholder_url(url):
                    errors.append(
                        f"{relative}: artifact {artifact_id!r} still uses a placeholder domain"
                    )

                digest = artifact.get("sha256")
                if digest == "0" * 64:
                    errors.append(
                        f"{relative}: artifact {artifact_id!r} still has the placeholder SHA-256"
                    )

                kind = artifact.get("kind")
                if isinstance(file_name, str):
                    suffix = PurePosixPath(file_name).suffix.lower()
                    if kind == "fbmod" and suffix != ".fbmod":
                        errors.append(
                            f"{relative}: artifact {artifact_id!r} must use a .fbmod file"
                        )
                    if kind == "tonga-plugin" and suffix != ".zip":
                        errors.append(
                            f"{relative}: artifact {artifact_id!r} must use a .zip file"
                        )

        dependencies = value.get("dependencies", [])
        conflicts = value.get("conflicts", [])
        if isinstance(dependencies, list):
            seen_dependencies: set[str] = set()
            for dependency in dependencies:
                if not isinstance(dependency, dict):
                    continue
                dependency_id = dependency.get("id")
                if dependency_id in seen_dependencies:
                    errors.append(f"{relative}: duplicate dependency: {dependency_id}")
                elif isinstance(dependency_id, str):
                    seen_dependencies.add(dependency_id)
                if dependency_id == value.get("id"):
                    errors.append(f"{relative}: a mod cannot depend on itself")
        if isinstance(conflicts, list):
            seen_conflicts: set[str] = set()
            for conflict in conflicts:
                if not isinstance(conflict, dict):
                    continue
                conflict_id = conflict.get("id")
                if conflict_id in seen_conflicts:
                    errors.append(f"{relative}: duplicate conflict: {conflict_id}")
                elif isinstance(conflict_id, str):
                    seen_conflicts.add(conflict_id)
                if conflict_id == value.get("id"):
                    errors.append(f"{relative}: a mod cannot conflict with itself")
        if isinstance(dependencies, list) and isinstance(conflicts, list):
            dependency_ids = {
                dependency.get("id")
                for dependency in dependencies
                if isinstance(dependency, dict) and isinstance(dependency.get("id"), str)
            }
            conflict_ids = {
                conflict.get("id")
                for conflict in conflicts
                if isinstance(conflict, dict) and isinstance(conflict.get("id"), str)
            }
            for both_id in sorted(dependency_ids & conflict_ids):
                errors.append(
                    f"{relative}: {both_id!r} cannot be both a dependency and a conflict"
                )

        mods.append((path, value))
    return mods


def validate_repo(root: Path) -> list[str]:
    """Return every validation error in the repository, without writing files."""

    errors: list[str] = []
    categories = _load_categories(root, errors)
    category_ids = {
        category["id"]
        for category in categories
        if isinstance(category, dict) and isinstance(category.get("id"), str)
    }
    mods = _load_mods(root, category_ids, errors)

    by_id: dict[str, tuple[Path, dict[str, Any]]] = {}
    for path, mod in mods:
        mod_id = mod.get("id")
        if not isinstance(mod_id, str):
            continue
        if mod_id in by_id:
            other_path, _ = by_id[mod_id]
            errors.append(
                f"duplicate mod id {mod_id!r}: "
                f"{other_path.relative_to(root).as_posix()} and "
                f"{path.relative_to(root).as_posix()}"
            )
        else:
            by_id[mod_id] = (path, mod)

    for path, mod in mods:
        relative = path.relative_to(root).as_posix()
        for dependency in mod.get("dependencies", []) or []:
            if not isinstance(dependency, dict):
                continue
            dependency_id = dependency.get("id")
            if dependency_id not in by_id:
                errors.append(
                    f"{relative}: dependency {dependency_id!r} is not present in the catalog"
                )
                continue
            target_mod = by_id[dependency_id][1]
            minimum = dependency.get("minVersion")
            target_version = target_mod.get("version")
            if isinstance(minimum, str) and isinstance(target_version, str):
                try:
                    if compare_semver(target_version, minimum) < 0:
                        errors.append(
                            f"{relative}: dependency {dependency_id!r} requires "
                            f">= {minimum}, but the catalog contains {target_version}"
                        )
                except CatalogError:
                    pass
        for conflict in mod.get("conflicts", []) or []:
            if not isinstance(conflict, dict):
                continue
            conflict_id = conflict.get("id")
            if conflict_id not in by_id:
                errors.append(
                    f"{relative}: conflict {conflict_id!r} is not present in the catalog"
                )
            if "reason" in conflict and not _non_blank_localized(conflict["reason"]):
                errors.append(
                    f"{relative}: conflict {conflict_id!r} reason must not contain blank text"
                )
    return errors


def build_catalog(root: Path) -> dict[str, Any]:
    """Build the deterministic catalog object from the current sources."""

    categories = load_json(root / "catalog" / "categories.json")["categories"]
    sorted_categories = sorted(categories, key=lambda item: (item["order"], item["id"]))
    category_order = {
        category["id"]: category["order"] for category in sorted_categories
    }

    mods: list[dict[str, Any]] = []
    for path in sorted((root / "mods").glob("*/*/mod.json")):
        manifest = load_json(path)
        if not isinstance(manifest, dict):
            raise CatalogError(f"{path}: manifest must be a JSON object")
        public_mod = {key: value for key, value in manifest.items() if key != "$schema"}
        mods.append(public_mod)
    sorted_mods = sorted(
        mods,
        key=lambda item: (category_order.get(item.get("category"), 1_000_000), item["id"]),
    )

    body = {
        "schemaVersion": SCHEMA_VERSION,
        "categories": sorted_categories,
        "mods": sorted_mods,
    }
    revision = hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()
    return {
        "schemaVersion": SCHEMA_VERSION,
        "revision": revision,
        "categories": sorted_categories,
        "mods": sorted_mods,
    }


def write_catalog(root: Path, catalog: dict[str, Any]) -> Path:
    output = root / "catalog" / "index.json"
    output.write_text(render_json(catalog), encoding="utf-8", newline="\n")
    return output


def validate_generated_catalog(root: Path, catalog: dict[str, Any]) -> list[str]:
    errors = schema_errors(catalog, schema_for(root, "catalog.schema.json"))
    if isinstance(catalog, dict):
        body = {
            key: catalog[key]
            for key in ("schemaVersion", "categories", "mods")
            if key in catalog
        }
        expected = hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()
        if catalog.get("revision") != expected:
            errors.append(
                "$.revision: catalog revision does not match its canonical content"
            )
    return errors
