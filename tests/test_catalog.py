"""Offline tests for catalog validation and generation."""

from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from catalog_lib import (  # noqa: E402
    build_catalog,
    render_json,
    schema_errors,
    schema_for,
    validate_generated_catalog,
    validate_repo,
)


def sample_mod() -> dict:
    return {
        "schemaVersion": 1,
        "id": "sample-mod",
        "version": "1.0.0",
        "name": {"zh-CN": "示例 Mod", "en": "Sample Mod"},
        "summary": {"zh-CN": "用于测试的示例。", "en": "An example used by tests."},
        "category": "gameplay",
        "authors": ["Example Author"],
        "license": {
            "name": "MIT",
            "url": "https://github.com/OldCat-CN/Tonga-Pilot-Mod/blob/main/LICENSE",
        },
        "source": {
            "url": "https://github.com/OldCat-CN/Tonga-Pilot-Mod",
        },
        "updatedAt": "2026-01-01T00:00:00Z",
        "artifacts": [
            {
                "id": "client-package",
                "kind": "fbmod",
                "target": "client",
                "fileName": "sample-mod-1.0.0.fbmod",
                "url": "https://github.com/OldCat-CN/Tonga-Pilot-Mod/releases/download/v1.0.0/sample-mod-1.0.0.fbmod",
                "size": 123,
                "sha256": "a" * 64,
                "install": {"strategy": "frosty-pack"},
            }
        ],
    }


class CatalogTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        shutil.copytree(ROOT / "schemas", self.root / "schemas")
        shutil.copytree(ROOT / "catalog", self.root / "catalog")
        (self.root / "mods").mkdir()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_mod(self, mod: dict, category: str = "gameplay", folder: str | None = None) -> Path:
        mod_id = folder or mod["id"]
        path = self.root / "mods" / category / mod_id / "mod.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_json(mod), encoding="utf-8")
        return path

    def test_repository_sources_are_valid(self) -> None:
        self.assertEqual(validate_repo(ROOT), [])
        catalog = build_catalog(ROOT)
        self.assertEqual(validate_generated_catalog(ROOT, catalog), [])
        self.assertEqual(
            render_json(catalog),
            (ROOT / "catalog" / "index.json").read_text(encoding="utf-8"),
        )

    def test_templates_and_fixture_match_mod_schema(self) -> None:
        schema = schema_for(ROOT, "mod.schema.json")
        for name in ("fbmod-mod.json", "tonga-plugin-mod.json"):
            value = json.loads((ROOT / "templates" / name).read_text(encoding="utf-8"))
            self.assertEqual(schema_errors(value, schema), [], name)
        self.assertEqual(schema_errors(sample_mod(), schema), [])

    def test_catalog_schema_mod_definition_matches_mod_schema(self) -> None:
        mod_schema = schema_for(ROOT, "mod.schema.json")
        catalog_schema = schema_for(ROOT, "catalog.schema.json")
        catalog_mod = catalog_schema["$defs"]["mod"]
        for name, definition in mod_schema["$defs"].items():
            self.assertEqual(definition, catalog_schema["$defs"][name], name)
        mod_properties = dict(mod_schema["properties"])
        mod_properties.pop("$schema")
        self.assertEqual(mod_properties, catalog_mod["properties"])
        self.assertEqual(mod_schema["required"], catalog_mod["required"])
        self.assertEqual(mod_schema["additionalProperties"], catalog_mod["additionalProperties"])

    def test_build_is_deterministic_and_revision_tracks_content(self) -> None:
        self.write_mod(sample_mod())
        first = build_catalog(self.root)
        second = build_catalog(self.root)
        self.assertEqual(first, second)
        self.assertEqual(first["mods"][0]["id"], "sample-mod")
        self.assertNotIn("$schema", first["mods"][0])

        changed = sample_mod()
        changed["version"] = "1.0.1"
        self.write_mod(changed)
        self.assertNotEqual(first["revision"], build_catalog(self.root)["revision"])

    def test_category_and_folder_must_match_manifest(self) -> None:
        mod = sample_mod()
        mod["category"] = "weapons"
        self.write_mod(mod, category="gameplay")
        errors = validate_repo(self.root)
        self.assertTrue(any("does not match folder category" in error for error in errors))

    def test_dependency_must_exist(self) -> None:
        mod = sample_mod()
        mod["dependencies"] = [{"id": "missing-mod"}]
        self.write_mod(mod)
        errors = validate_repo(self.root)
        self.assertTrue(any("dependency 'missing-mod'" in error for error in errors))

    def test_dependency_minimum_version_is_checked(self) -> None:
        dependency = sample_mod()
        dependency["id"] = "base-mod"
        self.write_mod(dependency)
        mod = sample_mod()
        mod["id"] = "dependent-mod"
        mod["dependencies"] = [{"id": "base-mod", "minVersion": "2.0.0"}]
        self.write_mod(mod)
        errors = validate_repo(self.root)
        self.assertTrue(any("requires >= 2.0.0" in error for error in errors))

    def test_dependency_and_conflict_cannot_name_the_same_mod(self) -> None:
        dependency = sample_mod()
        dependency["id"] = "base-mod"
        self.write_mod(dependency)
        mod = sample_mod()
        mod["id"] = "dependent-mod"
        mod["dependencies"] = [{"id": "base-mod"}]
        mod["conflicts"] = [{"id": "base-mod"}]
        self.write_mod(mod)
        errors = validate_repo(self.root)
        self.assertTrue(
            any("both a dependency and a conflict" in error for error in errors)
        )

    def test_unsafe_filename_is_rejected(self) -> None:
        mod = sample_mod()
        mod["artifacts"][0]["fileName"] = "CON.fbmod"
        self.write_mod(mod)
        errors = validate_repo(self.root)
        self.assertTrue(any("unsafe fileName" in error for error in errors))

    def test_placeholder_digest_is_rejected(self) -> None:
        mod = sample_mod()
        mod["artifacts"][0]["sha256"] = "0" * 64
        self.write_mod(mod)
        errors = validate_repo(self.root)
        self.assertTrue(any("placeholder SHA-256" in error for error in errors))

    def test_placeholder_domain_is_rejected(self) -> None:
        mod = sample_mod()
        mod["artifacts"][0]["url"] = "https://example.com/sample-mod.fbmod"
        self.write_mod(mod)
        errors = validate_repo(self.root)
        self.assertTrue(any("placeholder domain" in error for error in errors))

    def test_artifact_kind_and_install_strategy_must_agree(self) -> None:
        mod = sample_mod()
        mod["artifacts"][0]["install"] = {
            "strategy": "tonga-plugin",
            "pluginDirectory": "sample-mod",
            "registerInModList": True,
        }
        errors = schema_errors(mod, schema_for(self.root, "mod.schema.json"))
        self.assertTrue(errors)

    def test_generated_revision_must_match(self) -> None:
        catalog = build_catalog(self.root)
        validate_generated_catalog(self.root, catalog)
        broken = copy.deepcopy(catalog)
        broken["revision"] = "f" * 64
        errors = validate_generated_catalog(self.root, broken)
        self.assertTrue(any("revision does not match" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
