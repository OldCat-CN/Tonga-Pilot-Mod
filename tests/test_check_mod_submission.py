"""Offline tests for the mod-author submission preflight."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import stat
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from catalog_lib import build_catalog, render_json  # noqa: E402
from check_mod_submission import (  # noqa: E402
    canonical_manifest_path,
    main,
    parse_package_specs,
    update_package_metadata,
    validate_plugin_archive,
    validate_submission,
)
from test_catalog import make_artifact, sample_mod  # noqa: E402


class ModSubmissionCheckTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        shutil.copytree(ROOT / "schemas", self.root / "schemas")
        shutil.copytree(ROOT / "catalog", self.root / "catalog")
        (self.root / "catalog" / "index.json").unlink()
        (self.root / "mods").mkdir()
        (self.root / "collections").mkdir()
        self.mod = sample_mod()
        self.manifest = self.root / "mods" / "gameplay" / "sample-mod" / "mod.json"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_mod(self, mod: dict | None = None) -> Path:
        value = mod or self.mod
        self.manifest.parent.mkdir(parents=True, exist_ok=True)
        self.manifest.write_text(render_json(value), encoding="utf-8")
        self.manifest_path = (
            self.root / "mods" / value["category"] / value["id"] / "mod.json"
        )
        return self.manifest_path

    def write_index(self) -> None:
        catalog = build_catalog(self.root)
        (self.root / "catalog" / "index.json").write_text(
            render_json(catalog),
            encoding="utf-8",
        )

    def write_plugin_package(
        self,
        package_path: Path,
        entries: list[tuple[str, bytes | None, int]],
    ) -> dict:
        with zipfile.ZipFile(package_path, "w") as archive:
            for name, content, mode in entries:
                info = zipfile.ZipInfo(name)
                info.external_attr = mode << 16
                archive.writestr(info, content or b"")
        artifact = make_artifact("server-package", kind="tonga-plugin")
        artifact["size"] = package_path.stat().st_size
        artifact["sha256"] = hashlib.sha256(package_path.read_bytes()).hexdigest()
        self.mod["artifacts"] = [artifact]
        self.write_mod()
        self.write_index()
        return self.mod

    def test_canonical_manifest_must_use_catalog_layout(self) -> None:
        self.write_mod()
        self.assertIsNotNone(canonical_manifest_path(self.root, str(self.manifest)))
        self.assertIsNone(
            canonical_manifest_path(self.root, "mods/gameplay/sample-mod/metadata.json")
        )
        self.assertIsNone(canonical_manifest_path(self.root, "sample-mod.json"))

    def test_valid_mod_without_package_passes(self) -> None:
        for field in (
            "requires",
            "recommends",
            "incompatible",
            "loadAfter",
            "loadBefore",
            "defaultOrder",
        ):
            del self.mod["artifacts"][0][field]
        self.write_mod()
        self.write_index()
        self.assertEqual(validate_submission(self.root, str(self.manifest)), [])

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main([str(self.manifest)], root=self.root)
        self.assertEqual(code, 0)
        self.assertIn("Mod submission is valid", output.getvalue())
        self.assertIn("0 package file(s) checked", output.getvalue())

    def test_valid_plugin_package_passes(self) -> None:
        package = self.root / "sample-1.0.0.zip"
        self.write_plugin_package(
            package,
            [
                ("server-package/", None, stat.S_IFDIR),
                ("server-package/plugin.py", b"print('ok')\n", stat.S_IFREG),
                ("server-package/config/", None, stat.S_IFDIR),
                ("server-package/config/default.json", b"{}\n", stat.S_IFREG),
            ],
        )
        errors = validate_submission(
            self.root,
            str(self.manifest),
            [f"server-package={package}"],
        )
        self.assertEqual(errors, [])

    def test_package_path_is_auto_matched_by_file_name(self) -> None:
        package = self.root / "sample-1.0.0.zip"
        self.write_plugin_package(
            package,
            [("server-package/plugin.py", b"print('ok')\n", stat.S_IFREG)],
        )
        errors = validate_submission(
            self.root,
            str(self.manifest),
            [str(package)],
        )
        self.assertEqual(errors, [])

    def test_package_size_and_digest_are_checked(self) -> None:
        package = self.root / "sample-1.0.0.zip"
        self.write_plugin_package(
            package,
            [("server-package/plugin.py", b"print('ok')\n", stat.S_IFREG)],
        )
        self.mod["artifacts"][0]["size"] += 1
        self.mod["artifacts"][0]["sha256"] = "b" * 64
        self.write_mod()
        self.write_index()
        errors = validate_submission(
            self.root,
            str(self.manifest),
            [f"server-package={package}"],
        )
        self.assertTrue(any("size is" in error for error in errors), errors)
        self.assertTrue(any("SHA-256 is" in error for error in errors), errors)

    def test_package_must_target_a_declared_artifact_and_exist(self) -> None:
        self.write_mod()
        self.write_index()
        errors = validate_submission(
            self.root,
            str(self.manifest),
            ["missing-artifact=missing.zip"],
        )
        self.assertTrue(any("unknown artifact" in error for error in errors), errors)

        mod = self.write_plugin_package(
            self.root / "sample-1.0.0.zip",
            [("server-package/plugin.py", b"ok", stat.S_IFREG)],
        )
        errors = validate_submission(
            self.root,
            str(self.manifest),
            ["server-package=missing.zip"],
        )
        self.assertTrue(any("does not exist" in error for error in errors), errors)
        self.assertEqual(mod["artifacts"][0]["kind"], "tonga-plugin")

    def test_package_spec_parser_rejects_bad_and_duplicate_values(self) -> None:
        packages, errors = parse_package_specs(
            ["client-package=a.fbmod", "client-package=b.fbmod", "missing-equals"],
            {
                "client-package": {"fileName": "sample-1.0.0.fbmod"},
            },
        )
        self.assertEqual(packages, {"client-package": Path("a.fbmod")})
        self.assertEqual(len(errors), 2)

    def test_package_auto_match_rejects_ambiguous_file_names(self) -> None:
        artifacts = {
            "one-package": {"fileName": "shared.fbmod"},
            "two-package": {"fileName": "shared.fbmod"},
        }
        packages, errors = parse_package_specs(
            ["shared.fbmod"],
            artifacts,
        )
        self.assertEqual(packages, {})
        self.assertTrue(any("ambiguous" in error for error in errors), errors)

    def test_update_package_metadata_writes_measured_values(self) -> None:
        package = self.root / "sample-1.0.0.zip"
        self.mod = self.write_plugin_package(
            package,
            [("server-package/plugin.py", b"print('ok')\n", stat.S_IFREG)],
        )
        self.mod["$schema"] = "../../../schemas/mod.schema.json"
        self.mod["artifacts"][0]["size"] = 1
        self.mod["artifacts"][0]["sha256"] = "0" * 64
        self.write_mod()

        errors, updated = update_package_metadata(
            self.root,
            str(self.manifest),
            [str(package)],
        )
        self.assertEqual(errors, [])
        self.assertEqual(updated, 1)
        written = json.loads(self.manifest.read_text(encoding="utf-8"))
        self.assertEqual(written["artifacts"][0]["size"], package.stat().st_size)
        self.assertEqual(
            written["artifacts"][0]["sha256"],
            hashlib.sha256(package.read_bytes()).hexdigest(),
        )
        self.assertEqual(
            written["$schema"],
            "../../../schemas/mod.schema.json",
        )

        self.write_index()
        self.assertEqual(
            validate_submission(self.root, str(self.manifest), [str(package)]),
            [],
        )

    def test_update_package_metadata_does_not_write_on_invalid_archive(self) -> None:
        package = self.root / "sample-1.0.0.zip"
        self.write_plugin_package(
            package,
            [("server-package/plugin.py", b"print('ok')\n", stat.S_IFREG)],
        )
        self.mod["artifacts"][0]["size"] = 1
        self.mod["artifacts"][0]["sha256"] = "0" * 64
        self.write_mod()
        original = self.manifest.read_text(encoding="utf-8")
        package.write_bytes(b"not a zip")

        errors, updated = update_package_metadata(
            self.root,
            str(self.manifest),
            [str(package)],
        )
        self.assertTrue(any("not a valid ZIP" in error for error in errors), errors)
        self.assertEqual(updated, 0)
        self.assertEqual(self.manifest.read_text(encoding="utf-8"), original)

    def test_cli_update_mode_does_not_rebuild_the_index(self) -> None:
        package = self.root / "sample-1.0.0.zip"
        self.write_plugin_package(
            package,
            [("server-package/plugin.py", b"print('ok')\n", stat.S_IFREG)],
        )
        self.mod["artifacts"][0]["size"] = 1
        self.mod["artifacts"][0]["sha256"] = "0" * 64
        self.write_mod()
        index_path = self.root / "catalog" / "index.json"
        original_index = index_path.read_bytes()

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(
                [
                    str(self.manifest),
                    "--package",
                    str(package),
                    "--update-package-metadata",
                ],
                root=self.root,
            )
        self.assertEqual(code, 0)
        self.assertIn("Updated size and SHA-256 for 1 artifact(s)", output.getvalue())
        self.assertIn("catalog/index.json was not changed", output.getvalue())
        self.assertEqual(index_path.read_bytes(), original_index)

    def test_plugin_zip_must_have_one_matching_top_level_directory(self) -> None:
        package = self.root / "bad-layout.zip"
        with zipfile.ZipFile(package, "w") as archive:
            archive.writestr("server-package/a.txt", "a")
            archive.writestr("other/b.txt", "b")
        errors = validate_plugin_archive(package, "server-package")
        self.assertTrue(any("exactly one top-level directory" in e for e in errors))

        with zipfile.ZipFile(package, "w") as archive:
            archive.writestr("wrong-name/a.txt", "a")
        errors = validate_plugin_archive(package, "server-package")
        self.assertTrue(any("exactly one top-level directory" in e for e in errors))

        with zipfile.ZipFile(package, "w") as archive:
            archive.writestr("server-package", "not a directory")
        errors = validate_plugin_archive(package, "server-package")
        self.assertTrue(any("archive root must contain only" in e for e in errors))

    def test_plugin_zip_rejects_unsafe_paths(self) -> None:
        package = self.root / "unsafe-paths.zip"
        cases = {
            "../outside.txt": "must not contain",
            "/outside.txt": "absolute path",
            "C:/outside.txt": "absolute path",
            "server-package\\outside.txt": "use '/'",
            "server-package/./inside.txt": "must not contain",
            "server-package//inside.txt": "must not contain",
            "server-package//": "must not contain",
        }
        for entry, expected in cases.items():
            with self.subTest(entry=entry):
                with zipfile.ZipFile(package, "w") as archive:
                    info = zipfile.ZipInfo("placeholder")
                    info.filename = entry
                    archive.writestr(info, "content")
                errors = validate_plugin_archive(package, "server-package")
                self.assertTrue(any(expected in error for error in errors), errors)

    def test_plugin_zip_rejects_symlinks_and_special_files(self) -> None:
        package = self.root / "special-entries.zip"
        for mode, expected in (
            (stat.S_IFLNK | 0o777, "symbolic links"),
            (stat.S_IFCHR | 0o600, "special entries"),
        ):
            with self.subTest(mode=oct(mode)):
                with zipfile.ZipFile(package, "w") as archive:
                    info = zipfile.ZipInfo("server-package/entry")
                    info.external_attr = mode << 16
                    archive.writestr(info, "content")
                errors = validate_plugin_archive(package, "server-package")
                self.assertTrue(any(expected in error for error in errors), errors)

    def test_plugin_zip_must_be_a_readable_nonempty_archive(self) -> None:
        package = self.root / "bad.zip"
        package.write_bytes(b"not a zip")
        errors = validate_plugin_archive(package, "server-package")
        self.assertTrue(any("not a valid ZIP" in error for error in errors), errors)

        with zipfile.ZipFile(package, "w"):
            pass
        errors = validate_plugin_archive(package, "server-package")
        self.assertTrue(any("archive is empty" in error for error in errors), errors)

    def test_stale_or_missing_index_is_rejected(self) -> None:
        self.write_mod()
        errors = validate_submission(self.root, str(self.manifest))
        self.assertTrue(
            any("index.json is missing" in error for error in errors),
            errors,
        )

        (self.root / "catalog" / "index.json").write_text(
            render_json(build_catalog(self.root)),
            encoding="utf-8",
        )
        self.mod["summary"]["en"] = "Changed after the index was built."
        self.write_mod()
        errors = validate_submission(self.root, str(self.manifest))
        self.assertTrue(any("index.json is stale" in error for error in errors), errors)

    def test_manifest_outside_catalog_layout_is_rejected(self) -> None:
        outside = self.root / "sample-mod.json"
        outside.write_text(render_json(self.mod), encoding="utf-8")
        errors = validate_submission(self.root, str(outside))
        self.assertEqual(len(errors), 1)
        self.assertIn("mods/<category>/<id>/mod.json", errors[0])

    def test_repository_validation_errors_are_returned(self) -> None:
        self.mod["artifacts"][0]["requires"] = [
            {"mod": "sample-mod", "artifact": "client-package", "version": "*"}
        ]
        self.write_mod()
        self.write_index()
        errors = validate_submission(self.root, str(self.manifest))
        self.assertTrue(
            any("cannot reference itself" in error for error in errors),
            errors,
        )

    def test_failed_cli_check_returns_nonzero(self) -> None:
        self.write_mod()
        self.write_index()
        self.mod["artifacts"][0]["size"] = 999
        self.write_mod()
        package = self.root / "sample.fbmod"
        package.write_bytes(b"sample")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = main(
                [str(self.manifest), "--package", f"client-package={package}"],
                root=self.root,
            )
        self.assertEqual(code, 1)
        self.assertIn("Mod submission check failed", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
