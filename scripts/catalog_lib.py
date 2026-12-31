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
from urllib.parse import unquote, urlparse

from jsonschema import Draft202012Validator, FormatChecker


SCHEMA_VERSION = 1
PROJECT_ID = "tonga-pilot-mod"
MAX_ICON_EDGE = 128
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
RELATION_FIELDS = (
    "requires",
    "recommends",
    "incompatible",
    "loadAfter",
    "loadBefore",
)
DEFAULT_ARTIFACT_ORDER = 100
ArtifactKey = tuple[str, str]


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


def _release_download_parts(value: str) -> tuple[str, str] | None:
    """Return the release tag and file name from a GitHub/CNB asset URL."""

    try:
        parsed = urlparse(value)
        _ = parsed.port
    except ValueError:
        return None
    if (
        parsed.scheme != "https"
        or parsed.username is not None
        or parsed.password is not None
    ):
        return None
    hostname = (parsed.hostname or "").lower()
    parts = [unquote(part) for part in parsed.path.split("/") if part]
    if hostname == "github.com":
        if (
            len(parts) < 6
            or parts[2:4] != ["releases", "download"]
            or not all(parts)
        ):
            return None
        return "/".join(parts[4:-1]), parts[-1]
    if hostname == "cnb.cool":
        if (
            len(parts) < 7
            or parts[2:5] != ["-", "releases", "download"]
            or not all(parts)
        ):
            return None
        return "/".join(parts[5:-1]), parts[-1]
    return None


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


def parse_version_constraint(value: str) -> list[tuple[str, str]]:
    """Parse the supported SemVer constraint syntax.

    ``*`` matches any version. Otherwise a constraint is either one exact
    version (optionally prefixed with ``=``) or whitespace-separated
    comparators, each prefixed with one of ``>=``, ``<=``, ``>``, ``<``, ``=``.
    All comparators must match. Chained OR, caret, tilde and hyphen ranges are
    intentionally not accepted.
    """

    if not isinstance(value, str) or not value:
        raise CatalogError("invalid version constraint: expected a non-empty string")
    if value != value.strip():
        raise CatalogError(f"invalid version constraint: {value!r}")
    if value == "*":
        return []

    tokens = value.split()
    if not tokens:
        raise CatalogError(f"invalid version constraint: {value!r}")
    if len(tokens) > 1:
        for token in tokens:
            if not token.startswith((">=", "<=", ">", "<", "=")):
                raise CatalogError(
                    f"invalid version constraint {value!r}: every comparator "
                    "must have an explicit operator"
                )

    comparators: list[tuple[str, str]] = []
    for token in tokens:
        operator = "="
        version = token
        for candidate in (">=", "<=", ">", "<", "="):
            if token.startswith(candidate):
                operator = candidate
                version = token[len(candidate):]
                break
        if not version:
            raise CatalogError(f"invalid version constraint: {value!r}")
        try:
            _parse_semver(version)
        except CatalogError:
            raise CatalogError(
                f"invalid version constraint {value!r}: {version!r} is not SemVer"
            ) from None
        comparators.append((operator, version))
    return comparators


def _version_constraint_matches(
    version: str,
    comparators: list[tuple[str, str]],
) -> bool:
    _parse_semver(version)
    for operator, expected in comparators:
        comparison = compare_semver(version, expected)
        if operator == "=" and comparison != 0:
            return False
        if operator == ">" and comparison <= 0:
            return False
        if operator == ">=" and comparison < 0:
            return False
        if operator == "<" and comparison >= 0:
            return False
        if operator == "<=" and comparison > 0:
            return False
    return True


def version_constraint_satisfied(version: str, constraint: str) -> bool:
    """Return whether ``version`` satisfies the supported constraint syntax."""

    return _version_constraint_matches(version, parse_version_constraint(constraint))


def _validate_compatibility(
    compatibility: Any,
    location: str,
    errors: list[str],
) -> None:
    if not isinstance(compatibility, dict):
        return
    if "notes" in compatibility and not _non_blank_localized(
        compatibility["notes"]
    ):
        errors.append(f"{location}: compatibility.notes must not contain blank text")
    pilot = compatibility.get("pilot")
    if isinstance(pilot, str):
        try:
            parse_version_constraint(pilot)
        except CatalogError as exc:
            errors.append(f"{location}: compatibility.pilot has {exc}")


def _artifact_scope(artifact: dict[str, Any]) -> tuple[Any, Any]:
    install = artifact.get("install")
    strategy = install.get("strategy") if isinstance(install, dict) else None
    return artifact.get("target"), strategy


def _artifact_ref_key(reference: dict[str, Any]) -> ArtifactKey:
    return reference.get("mod"), reference.get("artifact")


def _format_artifact_key(key: ArtifactKey) -> str:
    return f"{key[0]}/{key[1]}"


def _find_cycle(graph: dict[ArtifactKey, set[ArtifactKey]]) -> list[ArtifactKey] | None:
    state: dict[ArtifactKey, int] = {}
    stack: list[ArtifactKey] = []

    def visit(node: ArtifactKey) -> list[ArtifactKey] | None:
        state[node] = 1
        stack.append(node)
        for neighbour in sorted(graph.get(node, set())):
            if state.get(neighbour, 0) == 0:
                cycle = visit(neighbour)
                if cycle:
                    return cycle
            elif state.get(neighbour) == 1:
                start = stack.index(neighbour)
                return stack[start:] + [neighbour]
        stack.pop()
        state[node] = 2
        return None

    nodes = set(graph)
    for edges in graph.values():
        nodes.update(edges)
    for node in sorted(nodes):
        if state.get(node, 0) == 0:
            cycle = visit(node)
            if cycle:
                return cycle
    return None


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


def _validate_icon(
    root: Path,
    relative: str,
    icon: dict[str, Any],
    errors: list[str],
) -> None:
    path_value = icon.get("path")
    if not isinstance(path_value, str):
        return
    catalog_root = (root / "catalog").resolve()
    icon_file = (catalog_root / path_value).resolve()
    try:
        icon_file.relative_to(catalog_root)
    except ValueError:
        errors.append(f"{relative}: icon.path must stay inside the catalog directory")
        return
    if not icon_file.is_file():
        errors.append(f"{relative}: icon file not found: catalog/{path_value}")
        return
    try:
        data = icon_file.read_bytes()
    except OSError as exc:
        errors.append(f"{relative}: icon file could not be read: {exc}")
        return
    digest = icon.get("sha256")
    if digest == "0" * 64:
        errors.append(f"{relative}: icon still has the placeholder SHA-256")
    elif isinstance(digest, str) and hashlib.sha256(data).hexdigest() != digest:
        errors.append(f"{relative}: icon.sha256 does not match catalog/{path_value}")
    size = icon.get("size")
    if isinstance(size, int) and len(data) != size:
        errors.append(f"{relative}: icon.size does not match catalog/{path_value}")
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 33 or data[12:16] != b"IHDR":
        errors.append(f"{relative}: icon must be a PNG image")
        return
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    if width != height or not 1 <= width <= MAX_ICON_EDGE:
        errors.append(
            f"{relative}: icon must be square and at most "
            f"{MAX_ICON_EDGE}x{MAX_ICON_EDGE} pixels"
        )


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

        if "compatibility" in value:
            _validate_compatibility(
                value["compatibility"],
                f"{relative}",
                errors,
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

        icon_value = value.get("icon")
        if isinstance(icon_value, dict):
            _validate_icon(root, relative, icon_value, errors)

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
                elif isinstance(url, str):
                    release_download = _release_download_parts(url)
                    if release_download is not None:
                        release_tag, release_file_name = release_download
                        declared_tag = artifact.get("releaseTag")
                        if not isinstance(declared_tag, str) or not declared_tag:
                            errors.append(
                                f"{relative}: artifact {artifact_id!r} releaseTag is "
                                "required for a release download URL"
                            )
                        elif declared_tag != release_tag:
                            errors.append(
                                f"{relative}: artifact {artifact_id!r} releaseTag "
                                f"{declared_tag!r} does not match release tag "
                                f"{release_tag!r} in url"
                            )
                        if file_name != release_file_name:
                            errors.append(
                                f"{relative}: artifact {artifact_id!r} fileName does "
                                f"not match release download URL file name "
                                f"{release_file_name!r}"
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

                if isinstance(artifact.get("compatibility"), dict):
                    _validate_compatibility(
                        artifact["compatibility"],
                        f"{relative}: artifact {artifact_id!r}",
                        errors,
                    )

        attachments = value.get("attachments")
        if isinstance(attachments, list):
            seen_attachment_ids: set[str] = set()
            seen_attachment_file_names: set[str] = set()
            artifact_file_names = {
                artifact["fileName"]
                for artifact in (value.get("artifacts") or [])
                if isinstance(artifact, dict)
                and isinstance(artifact.get("fileName"), str)
            }
            for attachment_index, attachment in enumerate(attachments):
                if not isinstance(attachment, dict):
                    continue
                attachment_id = attachment.get("id")
                location = f"{relative}: attachment {attachment_id!r}"
                if attachment_id in seen_attachment_ids:
                    errors.append(
                        f"{relative}: duplicate attachment id at index "
                        f"{attachment_index}: {attachment_id}"
                    )
                elif isinstance(attachment_id, str):
                    seen_attachment_ids.add(attachment_id)

                file_name = attachment.get("fileName")
                if isinstance(file_name, str):
                    if not valid_safe_filename(file_name):
                        errors.append(f"{location} has an unsafe fileName")
                    if file_name in seen_attachment_file_names:
                        errors.append(
                            f"{location} duplicates attachment fileName {file_name!r}"
                        )
                    elif file_name in artifact_file_names:
                        errors.append(
                            f"{location} reuses artifact fileName {file_name!r}"
                        )
                    seen_attachment_file_names.add(file_name)

                url = attachment.get("url")
                if isinstance(url, str) and not valid_https_url(url):
                    errors.append(f"{location} url must be a valid HTTPS URL")
                elif isinstance(url, str) and placeholder_url(url):
                    errors.append(f"{location} still uses a placeholder domain")

                digest = attachment.get("sha256")
                if digest == "0" * 64:
                    errors.append(f"{location} still has the placeholder SHA-256")

                for field in ("title", "description"):
                    if field in attachment and not _non_blank_localized(
                        attachment[field]
                    ):
                        errors.append(
                            f"{location} {field} must not contain blank localized text"
                        )

        mods.append((path, value))
    return mods


def _load_collections(
    root: Path,
    errors: list[str],
) -> list[tuple[Path, dict[str, Any]]]:
    collections: list[tuple[Path, dict[str, Any]]] = []
    collections_root = root / "collections"
    if not collections_root.exists():
        return collections

    schema = schema_for(root, "collection.schema.json")
    for path in sorted(collections_root.glob("*/collection.json")):
        relative = path.relative_to(root).as_posix()
        try:
            value = load_json(path)
        except CatalogError as exc:
            errors.append(str(exc))
            continue
        if not isinstance(value, dict):
            errors.append(f"{relative}: collection must be a JSON object")
            continue

        for message in schema_errors(value, schema):
            errors.append(f"{relative}: {message}")

        folder_id = path.parent.name
        if value.get("id") != folder_id:
            errors.append(
                f"{relative}: id {value.get('id')!r} does not match folder name {folder_id!r}"
            )
        for field in ("name", "summary", "description"):
            if field in value and not _non_blank_localized(value[field]):
                errors.append(
                    f"{relative}: {field} must not contain blank localized text"
                )
        if "compatibility" in value:
            _validate_compatibility(
                value["compatibility"],
                relative,
                errors,
            )
        collections.append((path, value))
    return collections


def _build_artifact_index(
    mods: list[tuple[Path, dict[str, Any]]],
) -> tuple[
    dict[ArtifactKey, tuple[Path, dict[str, Any], dict[str, Any]]],
    dict[str, tuple[Path, dict[str, Any]]],
]:
    by_mod_id: dict[str, tuple[Path, dict[str, Any]]] = {}
    artifacts: dict[ArtifactKey, tuple[Path, dict[str, Any], dict[str, Any]]] = {}
    for path, mod in mods:
        mod_id = mod.get("id")
        if not isinstance(mod_id, str):
            continue
        if mod_id not in by_mod_id:
            by_mod_id[mod_id] = (path, mod)
        for artifact in mod.get("artifacts", []) or []:
            if not isinstance(artifact, dict):
                continue
            artifact_id = artifact.get("id")
            if isinstance(artifact_id, str):
                artifacts.setdefault(
                    (mod_id, artifact_id),
                    (path, mod, artifact),
                )
    return artifacts, by_mod_id


def _validate_mod_relations(
    root: Path,
    mods: list[tuple[Path, dict[str, Any]]],
    artifact_index: dict[
        ArtifactKey,
        tuple[Path, dict[str, Any], dict[str, Any]],
    ],
    errors: list[str],
) -> None:
    dependency_graph: dict[ArtifactKey, set[ArtifactKey]] = {}
    order_graph: dict[ArtifactKey, set[ArtifactKey]] = {}
    conflict_pairs: set[tuple[ArtifactKey, ArtifactKey]] = set()

    for path, mod in mods:
        relative = path.relative_to(root).as_posix()
        mod_id = mod.get("id")
        artifacts = mod.get("artifacts", []) or []
        for artifact in artifacts:
            if not isinstance(artifact, dict):
                continue
            artifact_id = artifact.get("id")
            if not isinstance(mod_id, str) or not isinstance(artifact_id, str):
                continue
            source_key = (mod_id, artifact_id)
            source_scope = _artifact_scope(artifact)

            for relation in RELATION_FIELDS:
                references = artifact.get(relation, [])
                if not isinstance(references, list):
                    continue
                seen_targets: set[ArtifactKey] = set()
                for reference_index, reference in enumerate(references):
                    if not isinstance(reference, dict):
                        continue
                    target_key = _artifact_ref_key(reference)
                    location = (
                        f"{relative}: artifact {artifact_id!r} "
                        f"{relation}[{reference_index}]"
                    )
                    if target_key in seen_targets:
                        errors.append(
                            f"{location}: duplicate target {_format_artifact_key(target_key)!r}"
                        )
                        continue
                    seen_targets.add(target_key)
                    if target_key == source_key:
                        errors.append(
                            f"{location}: an artifact cannot reference itself"
                        )
                        continue

                    constraint = reference.get("version")
                    try:
                        comparators = parse_version_constraint(constraint)
                    except CatalogError as exc:
                        errors.append(f"{location}: {exc}")
                        continue

                    target_entry = artifact_index.get(target_key)
                    if target_entry is None:
                        errors.append(
                            f"{location}: target artifact {_format_artifact_key(target_key)!r} "
                            "is not present in the catalog"
                        )
                        continue
                    _, target_mod, target_artifact = target_entry
                    if _artifact_scope(target_artifact) != source_scope:
                        errors.append(
                            f"{location}: target {_format_artifact_key(target_key)!r} "
                            "must use the same target and install strategy"
                        )
                        continue

                    target_version = target_mod.get("version")
                    if not isinstance(target_version, str):
                        continue
                    try:
                        matches = _version_constraint_matches(
                            target_version,
                            comparators,
                        )
                    except CatalogError as exc:
                        errors.append(
                            f"{location}: cannot evaluate catalog version "
                            f"{target_version!r}: {exc}"
                        )
                        continue

                    if relation == "requires":
                        if not matches:
                            errors.append(
                                f"{location}: requires {_format_artifact_key(target_key)!r} "
                                f"at {constraint!r}, but the catalog contains {target_version}"
                            )
                        else:
                            dependency_graph.setdefault(source_key, set()).add(target_key)
                    elif relation == "incompatible":
                        if matches:
                            conflict_pairs.add(tuple(sorted((source_key, target_key))))
                    elif relation in ("loadAfter", "loadBefore") and matches:
                        if relation == "loadAfter":
                            order_graph.setdefault(target_key, set()).add(source_key)
                        else:
                            order_graph.setdefault(source_key, set()).add(target_key)

    required_pairs: set[tuple[ArtifactKey, ArtifactKey]] = set()
    for source_key, targets in dependency_graph.items():
        for target_key in targets:
            required_pairs.add(tuple(sorted((source_key, target_key))))
    for pair in sorted(required_pairs & conflict_pairs):
        first, second = pair
        errors.append(
            f"required artifacts {_format_artifact_key(first)!r} and "
            f"{_format_artifact_key(second)!r} are declared incompatible "
            "in the current catalog"
        )

    dependency_cycle = _find_cycle(dependency_graph)
    if dependency_cycle:
        chain = " -> ".join(_format_artifact_key(key) for key in dependency_cycle)
        errors.append(f"dependency cycle: {chain}")
    order_cycle = _find_cycle(order_graph)
    if order_cycle:
        chain = " -> ".join(_format_artifact_key(key) for key in order_cycle)
        errors.append(f"load-order cycle: {chain}")


def _validate_collections(
    root: Path,
    collections: list[tuple[Path, dict[str, Any]]],
    artifact_index: dict[
        ArtifactKey,
        tuple[Path, dict[str, Any], dict[str, Any]],
    ],
    errors: list[str],
) -> None:
    seen_collection_ids: set[str] = set()
    for path, collection in collections:
        relative = path.relative_to(root).as_posix()
        collection_id = collection.get("id")
        if isinstance(collection_id, str):
            if collection_id in seen_collection_ids:
                errors.append(f"{relative}: duplicate collection id: {collection_id!r}")
            else:
                seen_collection_ids.add(collection_id)

        target = collection.get("target")
        members: dict[ArtifactKey, dict[str, Any]] = {}
        member_artifacts: dict[ArtifactKey, dict[str, Any]] = {}
        for reference_index, reference in enumerate(collection.get("members", []) or []):
            if not isinstance(reference, dict):
                continue
            key = _artifact_ref_key(reference)
            location = f"{relative}: members[{reference_index}]"
            if key in members:
                errors.append(
                    f"{location}: duplicate member {_format_artifact_key(key)!r}"
                )
                continue
            members[key] = reference
            constraint = reference.get("version")
            try:
                comparators = parse_version_constraint(constraint)
            except CatalogError as exc:
                errors.append(f"{location}: {exc}")
                continue
            target_entry = artifact_index.get(key)
            if target_entry is None:
                errors.append(
                    f"{location}: target artifact {_format_artifact_key(key)!r} "
                    "is not present in the catalog"
                )
                continue
            _, target_mod, target_artifact = target_entry
            member_artifacts[key] = target_artifact
            if target_artifact.get("target") != target:
                errors.append(
                    f"{location}: member target {target_artifact.get('target')!r} "
                    f"does not match collection target {target!r}"
                )
            target_version = target_mod.get("version")
            if isinstance(target_version, str):
                try:
                    matches = _version_constraint_matches(target_version, comparators)
                except CatalogError as exc:
                    errors.append(
                        f"{location}: cannot evaluate catalog version "
                        f"{target_version!r}: {exc}"
                    )
                    continue
                if not matches:
                    errors.append(
                        f"{location}: requires version {constraint!r}, "
                        f"but the catalog contains {target_version}"
                    )

        # A curated collection is self-contained: every required dependency of
        # an included artifact must also be a member.
        for source_key, artifact in sorted(member_artifacts.items()):
            for reference_index, reference in enumerate(artifact.get("requires", []) or []):
                if not isinstance(reference, dict):
                    continue
                target_key = _artifact_ref_key(reference)
                constraint = reference.get("version")
                try:
                    comparators = parse_version_constraint(constraint)
                except CatalogError:
                    continue
                target_entry = artifact_index.get(target_key)
                if target_entry is None:
                    continue
                _, target_mod, target_artifact = target_entry
                if _artifact_scope(target_artifact) != _artifact_scope(artifact):
                    continue
                target_version = target_mod.get("version")
                if not isinstance(target_version, str):
                    continue
                try:
                    matches = _version_constraint_matches(
                        target_version,
                        comparators,
                    )
                except CatalogError:
                    continue
                if matches and target_key not in members:
                    errors.append(
                        f"{relative}: {source_key[0]}/{source_key[1]} requires "
                        f"{_format_artifact_key(target_key)!r}, which is not a member"
                    )

        for source_key, artifact in sorted(member_artifacts.items()):
            for reference in artifact.get("incompatible", []) or []:
                if not isinstance(reference, dict):
                    continue
                target_key = _artifact_ref_key(reference)
                if target_key not in members:
                    continue
                target_entry = artifact_index.get(target_key)
                if target_entry is None:
                    continue
                _, target_mod, _ = target_entry
                target_version = target_mod.get("version")
                constraint = reference.get("version")
                try:
                    if isinstance(target_version, str) and version_constraint_satisfied(
                        target_version, constraint
                    ):
                        errors.append(
                            f"{relative}: members {source_key[0]}/{source_key[1]} and "
                            f"{_format_artifact_key(target_key)!r} are incompatible"
                        )
                except CatalogError:
                    continue

        order = collection.get("order")
        if isinstance(order, list):
            ordered_keys: list[ArtifactKey] = []
            seen_order_targets: set[ArtifactKey] = set()
            for reference_index, reference in enumerate(order):
                if not isinstance(reference, dict):
                    continue
                key = _artifact_ref_key(reference)
                if key in seen_order_targets:
                    errors.append(
                        f"{relative}: duplicate order entry "
                        f"{_format_artifact_key(key)!r} at index {reference_index}"
                    )
                    continue
                seen_order_targets.add(key)
                if key not in members:
                    errors.append(
                        f"{relative}: order entry {_format_artifact_key(key)!r} "
                        "is not a member"
                    )
                    continue
                ordered_keys.append(key)

            missing = set(members) - set(ordered_keys)
            for missing_key in sorted(missing):
                errors.append(
                    f"{relative}: order is missing member "
                    f"{_format_artifact_key(missing_key)!r}"
                )
            if not missing and len(ordered_keys) == len(members):
                position = {key: index for index, key in enumerate(ordered_keys)}
                for source_key, artifact in sorted(member_artifacts.items()):
                    for relation in ("loadAfter", "loadBefore"):
                        for reference in artifact.get(relation, []) or []:
                            if not isinstance(reference, dict):
                                continue
                            target_key = _artifact_ref_key(reference)
                            if target_key not in members:
                                continue
                            target_entry = artifact_index.get(target_key)
                            if target_entry is None:
                                continue
                            _, target_mod, _ = target_entry
                            target_version = target_mod.get("version")
                            try:
                                active = (
                                    isinstance(target_version, str)
                                    and version_constraint_satisfied(
                                        target_version,
                                        reference.get("version"),
                                    )
                                )
                            except CatalogError:
                                active = False
                            if not active:
                                continue
                            if relation == "loadAfter":
                                satisfied = position[target_key] < position[source_key]
                            else:
                                satisfied = position[source_key] < position[target_key]
                            if not satisfied:
                                errors.append(
                                    f"{relative}: order violates {relation} for "
                                    f"{source_key[0]}/{source_key[1]} and "
                                    f"{_format_artifact_key(target_key)!r}"
                                )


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
    collections = _load_collections(root, errors)

    artifact_index, mods_by_id = _build_artifact_index(mods)
    for path, mod in mods:
        mod_id = mod.get("id")
        if not isinstance(mod_id, str):
            continue
        if mod_id in mods_by_id and mods_by_id[mod_id][0] != path:
            other_path, _ = mods_by_id[mod_id]
            errors.append(
                f"duplicate mod id {mod_id!r}: "
                f"{other_path.relative_to(root).as_posix()} and "
                f"{path.relative_to(root).as_posix()}"
            )

    _validate_mod_relations(root, mods, artifact_index, errors)
    _validate_collections(root, collections, artifact_index, errors)
    return errors


def _source_mods(root: Path) -> list[dict[str, Any]]:
    mods: list[dict[str, Any]] = []
    mods_root = root / "mods"
    if not mods_root.exists():
        return mods
    for path in sorted(mods_root.glob("*/*/mod.json")):
        manifest = load_json(path)
        if not isinstance(manifest, dict):
            raise CatalogError(f"{path}: manifest must be a JSON object")
        normalized = {
            key: value for key, value in manifest.items() if key != "$schema"
        }
        artifacts = normalized.get("artifacts")
        if isinstance(artifacts, list):
            normalized["artifacts"] = [
                _normalize_artifact(artifact)
                if isinstance(artifact, dict)
                else artifact
                for artifact in artifacts
            ]
        mods.append(normalized)
    return mods


def _normalize_artifact(artifact: dict[str, Any]) -> dict[str, Any]:
    """Fill authoring defaults that are always explicit in the catalog."""

    normalized = dict(artifact)
    for field in RELATION_FIELDS:
        normalized.setdefault(field, [])
    normalized.setdefault("defaultOrder", DEFAULT_ARTIFACT_ORDER)
    return normalized


def _source_collections(root: Path) -> list[dict[str, Any]]:
    collections: list[dict[str, Any]] = []
    collections_root = root / "collections"
    if not collections_root.exists():
        return collections
    for path in sorted(collections_root.glob("*/collection.json")):
        manifest = load_json(path)
        if not isinstance(manifest, dict):
            raise CatalogError(f"{path}: collection must be a JSON object")
        collections.append(
            {key: value for key, value in manifest.items() if key != "$schema"}
        )
    return collections


def build_catalog(root: Path) -> dict[str, Any]:
    """Build the deterministic catalog object from the current sources."""

    categories = load_json(root / "catalog" / "categories.json")["categories"]
    sorted_categories = sorted(categories, key=lambda item: (item["order"], item["id"]))
    category_order = {
        category["id"]: category["order"] for category in sorted_categories
    }

    mods = _source_mods(root)
    sorted_mods = sorted(
        mods,
        key=lambda item: (category_order.get(item.get("category"), 1_000_000), item["id"]),
    )
    sorted_collections = sorted(_source_collections(root), key=lambda item: item["id"])

    body = {
        "schemaVersion": SCHEMA_VERSION,
        "categories": sorted_categories,
        "mods": sorted_mods,
        "collections": sorted_collections,
    }
    revision = hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()
    return {
        "schemaVersion": SCHEMA_VERSION,
        "revision": revision,
        "categories": sorted_categories,
        "mods": sorted_mods,
        "collections": sorted_collections,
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
            for key in ("schemaVersion", "categories", "mods", "collections")
            if key in catalog
        }
        expected = hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()
        if catalog.get("revision") != expected:
            errors.append(
                "$.revision: catalog revision does not match its canonical content"
            )
    return errors


def catalog_index_errors(root: Path, catalog: dict[str, Any]) -> list[str]:
    """Check that the committed index is present and current byte for byte."""

    output = root / "catalog" / "index.json"
    if not output.exists():
        return [
            "catalog/index.json is missing; run python scripts/build_catalog.py"
        ]
    try:
        actual = output.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return [f"cannot read catalog/index.json: {exc}"]
    if actual != render_json(catalog):
        return [
            "catalog/index.json is stale; run python scripts/build_catalog.py "
            "and commit the result"
        ]
    return []
