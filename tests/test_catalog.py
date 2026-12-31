"""Offline tests for catalog validation and generation."""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from catalog_lib import (  # noqa: E402
    CatalogError,
    DEFAULT_ARTIFACT_ORDER,
    RELATION_FIELDS,
    build_catalog,
    parse_version_constraint,
    render_json,
    schema_errors,
    schema_for,
    validate_generated_catalog,
    validate_repo,
    version_constraint_satisfied,
)


def make_artifact(
    artifact_id: str = "client-package",
    kind: str = "fbmod",
) -> dict:
    if kind == "fbmod":
        suffix = "fbmod"
        target = "client"
        install = {"strategy": "frosty-pack"}
    elif kind == "tonga-plugin":
        suffix = "zip"
        target = "server"
        install = {
            "strategy": "tonga-plugin",
            "pluginDirectory": artifact_id,
            "registerInModList": True,
        }
    else:
        raise ValueError(kind)
    return {
        "id": artifact_id,
        "kind": kind,
        "target": target,
        "fileName": f"sample-1.0.0.{suffix}",
        "url": (
            "https://github.com/OldCat-CN/Tonga-Pilot-Mod/releases/download/"
            f"v1.0.0/sample-1.0.0.{suffix}"
        ),
        "releaseTag": "v1.0.0",
        "size": 123,
        "sha256": "a" * 64,
        "install": install,
        "requires": [],
        "recommends": [],
        "incompatible": [],
        "loadAfter": [],
        "loadBefore": [],
        "defaultOrder": 100,
    }


def artifact_ref(
    mod_id: str,
    artifact_id: str = "client-package",
    version: str = "*",
) -> dict:
    return {"mod": mod_id, "artifact": artifact_id, "version": version}


def incompatible_ref(
    mod_id: str,
    artifact_id: str = "client-package",
    version: str = "*",
) -> dict:
    return {
        **artifact_ref(mod_id, artifact_id, version),
        "reason": {
            "zh-CN": "测试用互斥原因。",
            "en": "Test incompatibility reason.",
        },
        "resolution": "choose-one",
    }


def sample_mod(
    mod_id: str = "sample-mod",
    version: str = "1.0.0",
    category: str = "gameplay",
    artifact: dict | None = None,
) -> dict:
    return {
        "schemaVersion": 1,
        "id": mod_id,
        "version": version,
        "name": {"zh-CN": "示例 Mod", "en": "Sample Mod"},
        "summary": {"zh-CN": "用于测试的示例。", "en": "An example used by tests."},
        "category": category,
        "authors": ["Example Author"],
        "license": {
            "name": "MIT",
            "url": "https://github.com/OldCat-CN/Tonga-Pilot-Mod/blob/main/LICENSE",
        },
        "source": {
            "url": "https://github.com/OldCat-CN/Tonga-Pilot-Mod",
        },
        "updatedAt": "2026-01-01T00:00:00Z",
        "compatibility": {
            "bfvDataHeads": ["3564730"],
            "frostyVersions": ["1.0.6.3"],
            "pilot": ">=1.0.0",
        },
        "artifacts": [artifact or make_artifact()],
    }


def sample_attachment(attachment_id: str = "usage-guide") -> dict:
    return {
        "id": attachment_id,
        "role": "guide",
        "title": {
            "zh-CN": "使用说明",
            "en": "Usage Guide",
        },
        "fileName": "sample-guide.txt",
        "url": (
            "https://github.com/OldCat-CN/Tonga-Pilot-Mod/releases/download/"
            "v1.0.0/sample-guide.txt"
        ),
        "size": 321,
        "sha256": "b" * 64,
        "description": {
            "zh-CN": "作者原始说明文件，仅供阅读。",
            "en": "Original author documentation for reading only.",
        },
        "language": "zh-CN",
        "contentType": "text/plain; charset=utf-8",
    }


def sample_collection(
    members: list[dict] | None = None,
    target: str = "client",
    order: list[dict] | None = None,
) -> dict:
    members = members or [artifact_ref("sample-mod", version=">=1.0.0")]
    compatibility = {
        "bfvDataHeads": ["3564730"],
        "pilot": ">=1.0.0",
    }
    if target == "client":
        compatibility["frostyVersions"] = ["1.0.6.3"]
    value = {
        "schemaVersion": 1,
        "id": "sample-collection",
        "name": {"zh-CN": "示例组合", "en": "Sample Collection"},
        "summary": {"zh-CN": "用于测试的示例组合。", "en": "A sample used by tests."},
        "maintainers": ["Example Maintainer"],
        "target": target,
        "members": members,
        "compatibility": compatibility,
    }
    if order is not None:
        value["order"] = order
    return value


class CatalogTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        shutil.copytree(ROOT / "schemas", self.root / "schemas")
        shutil.copytree(ROOT / "catalog", self.root / "catalog")
        (self.root / "mods").mkdir()
        (self.root / "collections").mkdir()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_mod(
        self,
        mod: dict,
        category: str = "gameplay",
        folder: str | None = None,
    ) -> Path:
        mod_id = folder or mod["id"]
        path = self.root / "mods" / category / mod_id / "mod.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_json(mod), encoding="utf-8")
        return path

    def write_collection(self, collection: dict, folder: str | None = None) -> Path:
        collection_id = folder or collection["id"]
        path = self.root / "collections" / collection_id / "collection.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_json(collection), encoding="utf-8")
        return path

    def assert_validation_error(self, text: str) -> None:
        errors = validate_repo(self.root)
        self.assertTrue(any(text in error for error in errors), errors)

    def test_repository_sources_are_valid(self) -> None:
        self.assertEqual(validate_repo(ROOT), [])
        catalog = build_catalog(ROOT)
        self.assertEqual(validate_generated_catalog(ROOT, catalog), [])
        self.assertEqual(
            render_json(catalog),
            (ROOT / "catalog" / "index.json").read_text(encoding="utf-8"),
        )

    def test_templates_and_fixtures_match_schemas(self) -> None:
        mod_schema = schema_for(ROOT, "mod.schema.json")
        for name in ("fbmod-mod.json", "tonga-plugin-mod.json"):
            value = json.loads((ROOT / "templates" / name).read_text(encoding="utf-8"))
            self.assertEqual(schema_errors(value, mod_schema), [], name)
        collection_schema = schema_for(ROOT, "collection.schema.json")
        value = json.loads(
            (ROOT / "templates" / "collection.json").read_text(encoding="utf-8")
        )
        self.assertEqual(schema_errors(value, collection_schema), [])
        self.assertEqual(schema_errors(sample_mod(), mod_schema), [])
        self.assertEqual(schema_errors(sample_collection(), collection_schema), [])

    def test_manifest_icon_must_match_catalog_thumbnail(self) -> None:
        index = json.loads((ROOT / "catalog" / "index.json").read_text(encoding="utf-8"))
        icon = copy.deepcopy(
            next(mod["icon"] for mod in index["mods"] if "icon" in mod)
        )
        mod = sample_mod()
        mod["icon"] = icon
        self.write_mod(mod)
        self.assertEqual(validate_repo(self.root), [])

        bad_size = copy.deepcopy(mod)
        bad_size["icon"]["size"] = icon["size"] + 1
        self.write_mod(bad_size)
        self.assert_validation_error("icon.size does not match")

        bad_hash = copy.deepcopy(mod)
        bad_hash["icon"]["sha256"] = "b" * 64
        self.write_mod(bad_hash)
        self.assert_validation_error("icon.sha256 does not match")

        missing = copy.deepcopy(mod)
        missing["icon"]["path"] = "icons/missing.png"
        self.write_mod(missing)
        self.assert_validation_error("icon file not found")

        header = (
            b"\x89PNG\r\n\x1a\n"
            + b"\x00\x00\x00\r"
            + b"IHDR"
            + struct.pack(">IIBBBBB", 256, 256, 8, 6, 0, 0, 0)
            + b"\x00" * 8
        )
        oversized_file = self.root / "catalog" / "icons" / "oversized.png"
        oversized_file.parent.mkdir(parents=True, exist_ok=True)
        oversized_file.write_bytes(header)
        oversized = copy.deepcopy(mod)
        oversized["icon"] = {
            "path": "icons/oversized.png",
            "sha256": hashlib.sha256(header).hexdigest(),
            "size": len(header),
        }
        self.write_mod(oversized)
        self.assert_validation_error("icon must be square and at most 128x128 pixels")

    def test_build_preserves_display_attachments(self) -> None:
        mod = sample_mod()
        mod["attachments"] = [sample_attachment()]
        self.write_mod(mod)
        self.assertEqual(validate_repo(self.root), [])

        catalog = build_catalog(self.root)
        self.assertEqual(catalog["mods"][0]["attachments"], [sample_attachment()])
        self.assertEqual(len(catalog["mods"][0]["artifacts"]), 1)
        self.assertEqual(validate_generated_catalog(self.root, catalog), [])

    def test_artifact_release_tag_matches_release_download_url(self) -> None:
        mod = sample_mod()
        self.write_mod(mod)
        catalog = build_catalog(self.root)
        self.assertEqual(catalog["mods"][0]["artifacts"][0]["releaseTag"], "v1.0.0")

        mod["artifacts"][0]["releaseTag"] = "v2.0.0"
        self.write_mod(mod)
        self.assert_validation_error(
            "releaseTag 'v2.0.0' does not match release tag 'v1.0.0' in url"
        )

        mod = sample_mod()
        del mod["artifacts"][0]["releaseTag"]
        self.write_mod(mod)
        self.assert_validation_error("releaseTag is required for a release download URL")

        mod["artifacts"][0]["url"] = "https://files.tonga-pilot.test/sample-mod.fbmod"
        self.write_mod(mod)
        self.assertEqual(validate_repo(self.root), [])

    def test_attachment_ids_and_file_names_must_be_unique(self) -> None:
        mod = sample_mod()
        mod["attachments"] = [sample_attachment(), sample_attachment()]
        self.write_mod(mod)
        self.assert_validation_error("duplicate attachment id at index 1")

        mod["attachments"][1]["id"] = "second-guide"
        self.write_mod(mod)
        self.assert_validation_error("duplicates attachment fileName 'sample-guide.txt'")

        mod["attachments"][1]["fileName"] = mod["artifacts"][0]["fileName"]
        self.write_mod(mod)
        self.assert_validation_error("reuses artifact fileName 'sample-1.0.0.fbmod'")

    def test_attachment_metadata_is_validated(self) -> None:
        mod = sample_mod()
        mod["attachments"] = [sample_attachment()]

        mod["attachments"][0]["fileName"] = "CON.txt"
        self.write_mod(mod)
        self.assert_validation_error("has an unsafe fileName")

        mod["attachments"] = [sample_attachment()]
        mod["attachments"][0]["url"] = (
            "https://example.com/files/sample-guide.txt"
        )
        self.write_mod(mod)
        self.assert_validation_error("still uses a placeholder domain")

        mod["attachments"] = [sample_attachment()]
        mod["attachments"][0]["sha256"] = "0" * 64
        self.write_mod(mod)
        self.assert_validation_error("still has the placeholder SHA-256")

        mod["attachments"] = [sample_attachment()]
        mod["attachments"][0]["title"]["zh-CN"] = "   "
        self.write_mod(mod)
        self.assert_validation_error(
            "title must not contain blank localized text"
        )

        mod["attachments"] = [sample_attachment()]
        mod["attachments"][0]["role"] = "installer"
        self.write_mod(mod)
        self.assert_validation_error("'installer' is not one of")

        mod["attachments"] = [sample_attachment()]
        mod["attachments"][0]["install"] = {"strategy": "frosty-pack"}
        self.write_mod(mod)
        self.assert_validation_error("Additional properties are not allowed")

    def test_catalog_schema_embeds_source_definitions(self) -> None:
        mod_schema = schema_for(ROOT, "mod.schema.json")
        collection_schema = schema_for(ROOT, "collection.schema.json")
        catalog_schema = schema_for(ROOT, "catalog.schema.json")
        for source in (mod_schema, collection_schema):
            for name, definition in source["$defs"].items():
                if source is mod_schema and name == "artifact":
                    continue
                self.assertEqual(definition, catalog_schema["$defs"][name], name)
        source_artifact = mod_schema["$defs"]["artifact"]
        generated_artifact = catalog_schema["$defs"]["artifact"]
        self.assertEqual(
            source_artifact["properties"],
            generated_artifact["properties"],
        )
        defaulted_fields = set(RELATION_FIELDS) | {"defaultOrder"}
        self.assertEqual(
            set(generated_artifact["required"]) - set(source_artifact["required"]),
            defaulted_fields,
        )
        self.assertEqual(
            source_artifact["required"],
            [
                field
                for field in generated_artifact["required"]
                if field not in defaulted_fields
            ],
        )
        for kind, source in (("mod", mod_schema), ("collection", collection_schema)):
            properties = dict(source["properties"])
            properties.pop("$schema")
            embedded = catalog_schema["$defs"][kind]
            self.assertEqual(properties, embedded["properties"])
            self.assertEqual(source["required"], embedded["required"])
            self.assertEqual(
                source["additionalProperties"],
                embedded["additionalProperties"],
            )

    def test_build_applies_artifact_relationship_defaults(self) -> None:
        mod = sample_mod()
        for field in (*RELATION_FIELDS, "defaultOrder"):
            del mod["artifacts"][0][field]
        self.write_mod(mod)
        self.assertEqual(validate_repo(self.root), [])

        catalog = build_catalog(self.root)
        artifact = catalog["mods"][0]["artifacts"][0]
        for field in RELATION_FIELDS:
            self.assertEqual(artifact[field], [], field)
        self.assertEqual(artifact["defaultOrder"], DEFAULT_ARTIFACT_ORDER)
        self.assertEqual(validate_generated_catalog(self.root, catalog), [])

    def test_build_is_deterministic_and_revision_tracks_content(self) -> None:
        self.write_mod(sample_mod())
        first = build_catalog(self.root)
        second = build_catalog(self.root)
        self.assertEqual(first, second)
        self.assertEqual(first["mods"][0]["id"], "sample-mod")
        self.assertNotIn("$schema", first["mods"][0])
        self.assertEqual(first["collections"], [])

        changed = sample_mod()
        changed["version"] = "1.0.1"
        self.write_mod(changed)
        self.assertNotEqual(first["revision"], build_catalog(self.root)["revision"])

    def test_build_includes_and_versions_collections(self) -> None:
        self.write_mod(sample_mod())
        collection = sample_collection()
        self.write_collection(collection)
        first = build_catalog(self.root)
        self.assertEqual([item["id"] for item in first["collections"]], ["sample-collection"])
        self.assertNotIn("$schema", first["collections"][0])
        self.assertEqual(validate_generated_catalog(self.root, first), [])

        changed = copy.deepcopy(collection)
        changed["summary"]["en"] = "A changed summary."
        self.write_collection(changed)
        self.assertNotEqual(first["revision"], build_catalog(self.root)["revision"])

    def test_category_and_folder_must_match_manifest(self) -> None:
        mod = sample_mod()
        mod["category"] = "weapons"
        self.write_mod(mod, category="gameplay")
        self.assert_validation_error("does not match folder category")

    def test_dependency_must_exist(self) -> None:
        mod = sample_mod()
        mod["artifacts"][0]["requires"] = [artifact_ref("missing-mod")]
        self.write_mod(mod)
        self.assert_validation_error("is not present in the catalog")

    def test_dependency_minimum_and_maximum_versions_are_checked(self) -> None:
        self.write_mod(sample_mod("base-mod", version="2.0.0"))
        mod = sample_mod("dependent-mod")
        mod["artifacts"][0]["requires"] = [artifact_ref("base-mod", version=">=3.0.0")]
        self.write_mod(mod)
        self.assert_validation_error("requires 'base-mod/client-package' at '>=3.0.0'")

        mod["artifacts"][0]["requires"] = [
            artifact_ref("base-mod", version=">=1.0.0 <2.0.0")
        ]
        self.write_mod(mod)
        self.assert_validation_error("the catalog contains 2.0.0")

        mod["artifacts"][0]["requires"] = [
            artifact_ref("base-mod", version="2.0.0")
        ]
        self.write_mod(mod)
        self.assertEqual(validate_repo(self.root), [])

    def test_dependency_cycle_is_rejected(self) -> None:
        one = sample_mod("one-mod")
        one["artifacts"][0]["requires"] = [
            artifact_ref("two-mod", version=">=1.0.0")
        ]
        two = sample_mod("two-mod")
        two["artifacts"][0]["requires"] = [
            artifact_ref("one-mod", version=">=1.0.0")
        ]
        self.write_mod(one)
        self.write_mod(two)
        self.assert_validation_error("dependency cycle:")

    def test_self_and_duplicate_references_are_rejected(self) -> None:
        mod = sample_mod()
        mod["artifacts"][0]["requires"] = [
            artifact_ref("sample-mod"),
            artifact_ref("sample-mod"),
        ]
        self.write_mod(mod)
        self.assert_validation_error("cannot reference itself")
        self.assert_validation_error("duplicate target")

    def test_relationships_require_the_same_target_and_strategy(self) -> None:
        self.write_mod(
            sample_mod(
                "server-base",
                artifact=make_artifact("server-package", kind="tonga-plugin"),
            )
        )
        mod = sample_mod("client-mod")
        mod["artifacts"][0]["requires"] = [
            artifact_ref("server-base", "server-package", version=">=1.0.0")
        ]
        self.write_mod(mod)
        self.assert_validation_error("must use the same target and install strategy")

    def test_incompatible_versions_are_range_scoped(self) -> None:
        self.write_mod(sample_mod("base-mod", version="2.0.0"))
        mod = sample_mod("other-mod")
        mod["artifacts"][0]["incompatible"] = [
            incompatible_ref("base-mod", version="<2.0.0")
        ]
        self.write_mod(mod)
        self.assertEqual(validate_repo(self.root), [])

        mod["artifacts"][0]["incompatible"] = [
            incompatible_ref("base-mod", version=">=2.0.0")
        ]
        self.write_mod(mod)
        self.assertEqual(validate_repo(self.root), [])

    def test_required_and_incompatible_ranges_can_be_disjoint(self) -> None:
        self.write_mod(sample_mod("base-mod", version="2.0.0"))
        mod = sample_mod("dependent-mod")
        artifact = mod["artifacts"][0]
        artifact["requires"] = [
            artifact_ref("base-mod", version=">=2.0.0")
        ]
        artifact["incompatible"] = [
            incompatible_ref("base-mod", version="<2.0.0")
        ]
        self.write_mod(mod)
        self.assertEqual(validate_repo(self.root), [])

        artifact["incompatible"] = [
            incompatible_ref("base-mod", version=">=1.0.0")
        ]
        self.write_mod(mod)
        self.assert_validation_error("are declared incompatible")

    def test_dependency_rejects_incompatibility_declared_by_target(self) -> None:
        self.write_mod(sample_mod("base-mod"))
        dependent = sample_mod("dependent-mod")
        dependent["artifacts"][0]["requires"] = [
            artifact_ref("base-mod", version=">=1.0.0")
        ]
        base = sample_mod("base-mod")
        base["artifacts"][0]["incompatible"] = [
            incompatible_ref("dependent-mod", version=">=1.0.0")
        ]
        self.write_mod(base)
        self.write_mod(dependent)
        self.assert_validation_error("are declared incompatible")

    def test_incompatible_requires_reason_and_resolution(self) -> None:
        mod = sample_mod()
        mod["artifacts"][0]["incompatible"] = [
            {
                **artifact_ref("other-mod"),
                "reason": {
                    "zh-CN": "测试用互斥原因。",
                    "en": "Test incompatibility reason.",
                },
            }
        ]
        errors = schema_errors(mod, schema_for(self.root, "mod.schema.json"))
        self.assertTrue(any("'resolution' is a required property" in error for error in errors))

    def test_load_order_cycle_is_rejected(self) -> None:
        one = sample_mod("one-mod")
        one["artifacts"][0]["loadAfter"] = [
            artifact_ref("two-mod", version=">=1.0.0")
        ]
        two = sample_mod("two-mod")
        two["artifacts"][0]["loadAfter"] = [
            artifact_ref("one-mod", version=">=1.0.0")
        ]
        self.write_mod(one)
        self.write_mod(two)
        self.assert_validation_error("load-order cycle:")

    def test_load_order_before_and_after_are_equivalent_edges(self) -> None:
        one = sample_mod("one-mod")
        one["artifacts"][0]["loadBefore"] = [
            artifact_ref("two-mod", version=">=1.0.0")
        ]
        two = sample_mod("two-mod")
        two["artifacts"][0]["loadAfter"] = [
            artifact_ref("one-mod", version=">=1.0.0")
        ]
        self.write_mod(one)
        self.write_mod(two)
        self.assertEqual(validate_repo(self.root), [])

    def test_collection_must_include_required_dependencies(self) -> None:
        self.write_mod(sample_mod("base-mod"))
        dependent = sample_mod("dependent-mod")
        dependent["artifacts"][0]["requires"] = [
            artifact_ref("base-mod", version=">=1.0.0")
        ]
        self.write_mod(dependent)
        self.write_collection(
            sample_collection(
                members=[artifact_ref("dependent-mod", version=">=1.0.0")]
            )
        )
        self.assert_validation_error("which is not a member")

        self.write_collection(
            sample_collection(
                members=[
                    artifact_ref("dependent-mod", version=">=1.0.0"),
                    artifact_ref("base-mod", version=">=1.0.0"),
                ],
                order=[
                    {"mod": "base-mod", "artifact": "client-package"},
                    {"mod": "dependent-mod", "artifact": "client-package"},
                ],
            )
        )
        self.assertEqual(validate_repo(self.root), [])

    def test_collection_rejects_incompatible_members(self) -> None:
        self.write_mod(sample_mod("base-mod"))
        other = sample_mod("other-mod")
        other["artifacts"][0]["incompatible"] = [
            incompatible_ref("base-mod", version=">=1.0.0")
        ]
        self.write_mod(other)
        self.write_collection(
            sample_collection(
                members=[
                    artifact_ref("base-mod", version=">=1.0.0"),
                    artifact_ref("other-mod", version=">=1.0.0"),
                ]
            )
        )
        self.assert_validation_error("are incompatible")

    def test_collection_version_and_target_must_match(self) -> None:
        self.write_mod(sample_mod("base-mod", version="2.0.0"))
        self.write_collection(
            sample_collection(
                members=[artifact_ref("base-mod", version="<2.0.0")]
            )
        )
        self.assert_validation_error("requires version '<2.0.0'")

        self.write_mod(
            sample_mod(
                "server-base",
                artifact=make_artifact("server-package", kind="tonga-plugin"),
            )
        )
        self.write_collection(
            sample_collection(
                members=[artifact_ref("server-base", "server-package", version="*")]
            )
        )
        self.assert_validation_error("does not match collection target")

    def test_collection_order_must_include_all_members_and_honor_constraints(self) -> None:
        base = sample_mod("base-mod")
        dependent = sample_mod("dependent-mod")
        dependent["artifacts"][0]["loadAfter"] = [
            artifact_ref("base-mod", version=">=1.0.0")
        ]
        self.write_mod(base)
        self.write_mod(dependent)
        self.write_collection(
            sample_collection(
                members=[
                    artifact_ref("dependent-mod", version=">=1.0.0"),
                    artifact_ref("base-mod", version=">=1.0.0"),
                ],
                order=[{"mod": "base-mod", "artifact": "client-package"}],
            )
        )
        self.assert_validation_error("order is missing member")

        self.write_collection(
            sample_collection(
                members=[
                    artifact_ref("dependent-mod", version=">=1.0.0"),
                    artifact_ref("base-mod", version=">=1.0.0"),
                ],
                order=[
                    {"mod": "dependent-mod", "artifact": "client-package"},
                    {"mod": "base-mod", "artifact": "client-package"},
                ],
            )
        )
        self.assert_validation_error("order violates loadAfter")

    def test_collection_client_needs_tested_frosty_range(self) -> None:
        collection = sample_collection()
        del collection["compatibility"]["frostyVersions"]
        errors = schema_errors(collection, schema_for(self.root, "collection.schema.json"))
        self.assertTrue(
            any("'frostyVersions' is a required property" in error for error in errors)
        )

    def test_unsafe_filename_is_rejected(self) -> None:
        mod = sample_mod()
        mod["artifacts"][0]["fileName"] = "CON.fbmod"
        self.write_mod(mod)
        self.assert_validation_error("unsafe fileName")

    def test_placeholder_digest_is_rejected(self) -> None:
        mod = sample_mod()
        mod["artifacts"][0]["sha256"] = "0" * 64
        self.write_mod(mod)
        self.assert_validation_error("placeholder SHA-256")

    def test_placeholder_domain_is_rejected(self) -> None:
        mod = sample_mod()
        mod["artifacts"][0]["url"] = "https://example.com/sample-mod.fbmod"
        self.write_mod(mod)
        self.assert_validation_error("placeholder domain")

    def test_artifact_kind_and_install_strategy_must_agree(self) -> None:
        mod = sample_mod()
        mod["artifacts"][0]["install"] = {
            "strategy": "tonga-plugin",
            "pluginDirectory": "sample-mod",
            "registerInModList": True,
        }
        errors = schema_errors(mod, schema_for(self.root, "mod.schema.json"))
        self.assertTrue(errors)

    def test_duplicate_mod_id_is_rejected(self) -> None:
        self.write_mod(sample_mod(), folder="sample-mod")
        self.write_mod(sample_mod(), folder="other-folder")
        self.assert_validation_error("duplicate mod id")

    def test_version_constraint_parser(self) -> None:
        self.assertTrue(version_constraint_satisfied("1.5.0", ">=1.0.0 <2.0.0"))
        self.assertTrue(version_constraint_satisfied("1.0.0", "1.0.0"))
        self.assertTrue(version_constraint_satisfied("2.0.0", "*"))
        self.assertFalse(version_constraint_satisfied("2.0.0", ">=1.0.0 <2.0.0"))
        self.assertTrue(
            version_constraint_satisfied("1.0.0-rc.1", ">=1.0.0-rc.1 <1.0.0")
        )
        self.assertFalse(
            version_constraint_satisfied("1.0.0-beta.1", ">=1.0.0")
        )
        for invalid in ("^1.0.0", "~1.0.0", "1.0.x", ">=1.0.0 || <2.0.0", "1.2.3 >=1.0.0"):
            with self.subTest(constraint=invalid):
                with self.assertRaises(CatalogError):
                    parse_version_constraint(invalid)

    def test_compatibility_pilot_uses_version_constraint_syntax(self) -> None:
        mod = sample_mod()
        mod["compatibility"]["pilot"] = "^1.0.0"
        errors = schema_errors(mod, schema_for(self.root, "mod.schema.json"))
        self.assertTrue(errors)

        mod["compatibility"]["pilot"] = "1.0.0 >=1.0.0"
        self.write_mod(mod)
        self.assert_validation_error("compatibility.pilot has")

    def test_generated_revision_must_match(self) -> None:
        catalog = build_catalog(self.root)
        validate_generated_catalog(self.root, catalog)
        broken = copy.deepcopy(catalog)
        broken["revision"] = "f" * 64
        errors = validate_generated_catalog(self.root, broken)
        self.assertTrue(any("revision does not match" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
