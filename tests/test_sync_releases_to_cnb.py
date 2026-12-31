"""Offline tests for the GitHub Release to CNB mirror."""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from sync_releases_to_cnb import (  # noqa: E402
    AssetRecord,
    CnbClient,
    GitHubClient,
    ReleaseRecord,
    ReleaseSync,
    _normalize_body,
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def github_asset(
    name: str,
    data: bytes,
    *,
    with_digest: bool = True,
) -> AssetRecord:
    return AssetRecord(
        name=name,
        size=len(data),
        sha256=digest(data) if with_digest else None,
        content_type="application/octet-stream",
        browser_download_url=f"https://github.invalid/{name}",
        api_url=f"https://api.github.invalid/{name}",
    )


def cnb_asset(
    name: str,
    data: bytes,
    *,
    asset_id: str,
    with_digest: bool = True,
    expired_at: str = "",
) -> AssetRecord:
    return AssetRecord(
        name=name,
        size=len(data),
        sha256=digest(data) if with_digest else None,
        content_type="application/octet-stream",
        browser_download_url=f"https://cnb.invalid/{name}",
        api_url=f"https://api.cnb.invalid/{asset_id}",
        asset_id=asset_id,
        expired_at=expired_at,
    )


def release(
    tag: str,
    *,
    name: str | None = None,
    body: str = "",
    prerelease: bool = False,
    assets: dict[str, AssetRecord] | None = None,
) -> ReleaseRecord:
    return ReleaseRecord(
        tag_name=tag,
        name=name if name is not None else tag,
        body=body,
        prerelease=prerelease,
        draft=False,
        assets=assets or {},
        target_commitish="main",
    )


def cnb_release(
    tag: str,
    *,
    asset_id: str = "release-1",
    name: str | None = None,
    body: str = "",
    prerelease: bool = False,
    draft: bool = False,
    is_latest: bool = False,
    assets: dict[str, AssetRecord] | None = None,
) -> ReleaseRecord:
    return ReleaseRecord(
        tag_name=tag,
        name=name if name is not None else tag,
        body=body,
        prerelease=prerelease,
        draft=draft,
        assets=assets or {},
        remote_id=asset_id,
        is_latest=is_latest,
    )


class FakeGitHub:
    def __init__(
        self,
        releases: list[ReleaseRecord],
        latest_tag: str | None = None,
        contents: dict[str, bytes] | None = None,
    ) -> None:
        self.releases = releases
        self.latest_tag = latest_tag
        self.contents = contents or {}

    def list_published_releases(self) -> list[ReleaseRecord]:
        return list(self.releases)

    def latest_release_tag(self) -> str | None:
        return self.latest_tag

    def download_asset(self, asset: AssetRecord, destination: Path) -> None:
        destination.write_bytes(self.contents[asset.name])


class FakeCnb:
    def __init__(
        self,
        releases: list[ReleaseRecord] | None = None,
        contents: dict[str, bytes] | None = None,
    ) -> None:
        self.releases = releases or []
        self.contents = contents or {}
        self.calls: list[tuple] = []
        self._next_id = 1

    def list_releases(self) -> list[ReleaseRecord]:
        return list(self.releases)

    def create_release(self, payload: dict[str, object]) -> dict[str, object]:
        self.calls.append(("create", dict(payload)))
        release_id = f"created-{self._next_id}"
        self._next_id += 1
        return {"id": release_id}

    def patch_release(self, release_id: str, payload: dict[str, object]) -> None:
        self.calls.append(("patch", release_id, dict(payload)))

    def delete_release(self, release_id: str) -> None:
        self.calls.append(("delete", release_id))

    def upload_asset(
        self,
        release_id: str,
        name: str,
        path: Path,
        size: int,
        content_type: str | None = None,
        *,
        ttl: int = 0,
    ) -> None:
        self.calls.append(
            ("upload", release_id, name, size, ttl, Path(path).read_bytes())
        )

    def delete_asset(self, release_id: str, asset_id: str) -> None:
        self.calls.append(("delete_asset", release_id, asset_id))

    def patch_asset_ttl(self, release_id: str, asset_id: str, ttl: int) -> None:
        self.calls.append(("patch_asset_ttl", release_id, asset_id, ttl))

    def download_asset(self, asset: AssetRecord, destination: Path) -> None:
        assert asset.asset_id is not None
        destination.write_bytes(self.contents[asset.asset_id])


class ReleaseSyncTest(unittest.TestCase):
    def run_sync(
        self,
        github: FakeGitHub,
        cnb: FakeCnb,
    ) -> tuple[FakeCnb, object]:
        sync = ReleaseSync(github, cnb, log=lambda _: None)
        stats = sync.run()
        return cnb, stats

    def test_creates_draft_uploads_permanent_assets_and_publishes(self) -> None:
        data = b"fbmod bytes"
        asset = github_asset("01.fbmod", data)
        github = FakeGitHub(
            [
                release(
                    "uv-v3",
                    name="UV V3",
                    body="Release notes",
                    assets={asset.name: asset},
                )
            ],
            latest_tag="uv-v3",
            contents={asset.name: data},
        )
        cnb = FakeCnb()

        self.run_sync(github, cnb)

        self.assertEqual(cnb.calls[0][0], "create")
        created = cnb.calls[0][1]
        self.assertEqual(created["tag_name"], "uv-v3")
        self.assertEqual(created["target_commitish"], "main")
        self.assertEqual(created["name"], "UV V3")
        self.assertEqual(created["body"], "Release notes")
        self.assertTrue(created["draft"])
        self.assertEqual(created["make_latest"], "false")

        self.assertEqual(cnb.calls[1][0], "upload")
        upload = cnb.calls[1]
        self.assertEqual(upload[1], "created-1")
        self.assertEqual(upload[2], "01.fbmod")
        self.assertEqual(upload[3], len(data))
        self.assertEqual(upload[4], 0)
        self.assertEqual(upload[5], data)

        self.assertEqual(cnb.calls[2][0], "patch")
        self.assertEqual(
            cnb.calls[2][2],
            {"draft": False, "make_latest": "true"},
        )

    def test_updates_metadata_upload_additions_and_deletes_stale_assets(self) -> None:
        same_data = b"same"
        new_data = b"new"
        old_data = b"old"
        same = github_asset("same.bin", same_data)
        new = github_asset("new.bin", new_data)
        github = FakeGitHub(
            [
                release(
                    "v1",
                    name="New title",
                    body="New body",
                    prerelease=True,
                    assets={same.name: same, new.name: new},
                )
            ],
            contents={same.name: same_data, new.name: new_data},
        )
        existing_same = cnb_asset("same.bin", same_data, asset_id="same-id")
        existing_old = cnb_asset("old.bin", old_data, asset_id="old-id")
        cnb = FakeCnb(
            [
                cnb_release(
                    "v1",
                    name="Old title",
                    body="Old body",
                    assets={existing_same.name: existing_same, existing_old.name: existing_old},
                )
            ]
        )

        _, stats = self.run_sync(github, cnb)

        self.assertEqual(
            cnb.calls[0],
            ("patch", "release-1", {"name": "New title", "body": "New body", "prerelease": True}),
        )
        upload = next(call for call in cnb.calls if call[0] == "upload")
        self.assertEqual(upload[2], "new.bin")
        self.assertEqual(upload[4], 0)
        self.assertEqual(upload[5], new_data)
        self.assertIn(("delete_asset", "release-1", "old-id"), cnb.calls)
        self.assertEqual(sum(1 for call in cnb.calls if call[0] == "upload"), 1)
        self.assertEqual(stats["assets_uploaded"], 1)
        self.assertEqual(stats["assets_deleted"], 1)
        self.assertEqual(stats["assets_unchanged"], 1)

    def test_replaces_changed_asset_with_the_same_name_and_size(self) -> None:
        old_data = b"old!"
        new_data = b"new!"
        new = github_asset("same.bin", new_data)
        github = FakeGitHub(
            [release("v1", assets={new.name: new})],
            contents={new.name: new_data},
        )
        old = cnb_asset("same.bin", old_data, asset_id="asset-1")
        cnb = FakeCnb([cnb_release("v1", assets={old.name: old})])

        self.run_sync(github, cnb)

        uploads = [call for call in cnb.calls if call[0] == "upload"]
        self.assertEqual(len(uploads), 1)
        self.assertEqual(uploads[0][2], "same.bin")
        self.assertEqual(uploads[0][5], new_data)
        self.assertFalse(any(call[0] == "delete_asset" for call in cnb.calls))

    def test_compares_downloaded_content_when_digests_are_missing(self) -> None:
        data = b"same bytes"
        asset = github_asset("same.bin", data, with_digest=False)
        github = FakeGitHub(
            [release("v1", assets={asset.name: asset})],
            contents={asset.name: data},
        )
        existing = cnb_asset(
            "same.bin",
            data,
            asset_id="asset-1",
            with_digest=False,
        )
        cnb = FakeCnb(
            [cnb_release("v1", assets={existing.name: existing})],
            contents={"asset-1": data},
        )

        _, stats = self.run_sync(github, cnb)

        self.assertFalse(any(call[0] == "upload" for call in cnb.calls))
        self.assertEqual(stats["assets_unchanged"], 1)

    def test_deletes_cnb_release_when_github_release_is_missing(self) -> None:
        cnb = FakeCnb([cnb_release("old", asset_id="old-release")])

        _, stats = self.run_sync(FakeGitHub([]), cnb)

        self.assertEqual(cnb.calls, [("delete", "old-release")])
        self.assertEqual(stats["releases_deleted"], 1)

    def test_marks_the_github_latest_release(self) -> None:
        github = FakeGitHub(
            [release("v1"), release("v2")],
            latest_tag="v2",
        )
        cnb = FakeCnb(
            [
                cnb_release("v1", asset_id="one", is_latest=True),
                cnb_release("v2", asset_id="two", is_latest=False),
            ]
        )

        self.run_sync(github, cnb)

        self.assertEqual(
            cnb.calls,
            [
                ("patch", "one", {"make_latest": "false"}),
                ("patch", "two", {"make_latest": "true"}),
            ],
        )

    def test_publishes_existing_draft_after_asset_alignment(self) -> None:
        data = b"content"
        asset = github_asset("file.bin", data)
        github = FakeGitHub(
            [release("v1", assets={asset.name: asset})],
            contents={asset.name: data},
        )
        cnb = FakeCnb([cnb_release("v1", draft=True)])

        self.run_sync(github, cnb)

        self.assertEqual(cnb.calls[0][0], "upload")
        self.assertEqual(cnb.calls[1], ("patch", "release-1", {"draft": False}))

    def test_makes_unchanged_expiring_asset_permanent(self) -> None:
        data = b"content"
        asset = github_asset("file.bin", data)
        github = FakeGitHub(
            [release("v1", assets={asset.name: asset})],
            contents={asset.name: data},
        )
        existing = cnb_asset(
            "file.bin",
            data,
            asset_id="asset-1",
            expired_at="2027-01-01T00:00:00Z",
        )
        cnb = FakeCnb([cnb_release("v1", assets={existing.name: existing})])

        self.run_sync(github, cnb)

        self.assertEqual(
            cnb.calls,
            [("patch_asset_ttl", "release-1", "asset-1", 0)],
        )


class CnbUploadRequestTest(unittest.TestCase):
    def test_upload_requests_overwrite_and_permanent_retention(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "example.fbmod"
            path.write_bytes(b"abc")
            client = CnbClient("OldCat-CN/Tonga-Pilot-Mod", "token")
            upload_response = {
                "upload_url": "https://upload.invalid/presigned",
                "verify_url": (
                    "/OldCat-CN/Tonga-Pilot-Mod/-/releases/r1/"
                    "asset-upload-confirmation/token/example.fbmod?part=1"
                ),
            }
            with patch(
                "sync_releases_to_cnb._request_json",
                side_effect=[upload_response, None],
            ) as request_json, patch("sync_releases_to_cnb._put_file") as put_file:
                client.upload_asset(
                    "r1",
                    "example.fbmod",
                    path,
                    len(b"abc"),
                    "application/octet-stream",
                    ttl=0,
                )

            first_call = request_json.call_args_list[0]
            self.assertEqual(first_call.args[0], "POST")
            self.assertTrue(first_call.args[1].endswith("/releases/r1/asset-upload-url"))
            self.assertEqual(
                first_call.kwargs["payload"],
                {
                    "asset_name": "example.fbmod",
                    "size": 3,
                    "overwrite": True,
                    "ttl": 0,
                },
            )
            put_file.assert_called_once()
            self.assertEqual(put_file.call_args.args[0], upload_response["upload_url"])
            self.assertEqual(put_file.call_args.args[1], path)

            second_call = request_json.call_args_list[1]
            self.assertEqual(second_call.args[0], "POST")
            verify_url = second_call.args[1]
            self.assertIn("part=1", verify_url)
            self.assertIn("ttl=0", verify_url)


class ApiParsingTest(unittest.TestCase):
    def test_github_client_skips_drafts_and_fetches_release_assets(self) -> None:
        data = b"asset data"
        client = GitHubClient("OldCat-CN/Tonga-Pilot-Mod", "token")
        releases = [
            {"id": 1, "tag_name": "draft-only", "draft": True},
            {
                "id": 2,
                "tag_name": "uv-v3",
                "draft": False,
                "name": "UV V3",
                "body": "line one\r\nline two",
                "prerelease": True,
                "target_commitish": "main",
            },
        ]
        assets = [
            {
                "name": "01.fbmod",
                "size": len(data),
                "digest": f"sha256:{digest(data)}",
                "content_type": "application/octet-stream",
                "browser_download_url": "https://github.invalid/01.fbmod",
                "url": "https://api.github.invalid/assets/1",
            }
        ]
        with patch(
            "sync_releases_to_cnb._request_json",
            side_effect=[releases, assets],
        ) as request_json:
            parsed = client.list_published_releases()

        self.assertEqual(len(parsed), 1)
        release_value = parsed[0]
        self.assertEqual(release_value.tag_name, "uv-v3")
        self.assertEqual(release_value.body, "line one\nline two")
        self.assertTrue(release_value.prerelease)
        self.assertEqual(release_value.assets["01.fbmod"].sha256, digest(data))
        self.assertEqual(request_json.call_count, 2)

    def test_cnb_client_parses_release_assets_and_sha256(self) -> None:
        data = b"asset data"
        client = CnbClient("OldCat-CN/Tonga-Pilot-Mod", "token")
        raw_releases = [
            {
                "id": "release-1",
                "tag_name": "uv-v3",
                "name": "UV V3",
                "body": "notes",
                "draft": False,
                "prerelease": False,
                "is_latest": True,
                "assets": [
                    {
                        "id": "asset-1",
                        "name": "01.fbmod",
                        "size": len(data),
                        "hash_algo": "sha256",
                        "hash_value": digest(data),
                        "content_type": "application/octet-stream",
                        "browser_download_url": "https://cnb.invalid/01.fbmod",
                        "url": "https://api.cnb.invalid/asset-1",
                        "expired_at": "",
                    }
                ],
            }
        ]
        with patch(
            "sync_releases_to_cnb._request_json",
            return_value=raw_releases,
        ):
            parsed = client.list_releases()

        self.assertEqual(len(parsed), 1)
        release_value = parsed[0]
        self.assertEqual(release_value.remote_id, "release-1")
        self.assertTrue(release_value.is_latest)
        self.assertEqual(release_value.assets["01.fbmod"].sha256, digest(data))

    def test_normalizes_markdown_line_endings(self) -> None:
        self.assertEqual(_normalize_body("a\r\nb\rc"), "a\nb\nc")
        self.assertEqual(_normalize_body(None), "")


if __name__ == "__main__":
    unittest.main()
