#!/usr/bin/env python3
"""Mirror published GitHub Releases and their assets to a CNB repository.

GitHub is the source of truth. Published GitHub releases (including
prereleases) are created or updated on CNB, draft GitHub releases are ignored,
and CNB releases that no longer correspond to a published GitHub release are
deleted. Release assets are mirrored by name and SHA-256. Assets are uploaded
with permanent retention (ttl=0).

The script uses only the Python standard library so it can run directly in a
GitHub Actions job without installing extra dependencies.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


GITHUB_API = "https://api.github.com"
CNB_API = "https://api.cnb.cool"
USER_AGENT = "tonga-pilot-mod-release-sync"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class SyncError(RuntimeError):
    """A release synchronization failure with a safe, readable message."""


class HttpFailure(SyncError):
    def __init__(self, method: str, url: str, status: int | None, detail: str):
        parts = urllib.parse.urlsplit(url)
        # Never include query strings: CNB presigned URLs and verify URLs carry
        # credentials in their query parameters.
        safe_url = urllib.parse.urlunsplit(
            (parts.scheme, parts.netloc, parts.path, "", "")
        )
        detail = detail.strip()
        if len(detail) > 1000:
            detail = detail[:1000] + "..."
        message = f"{method} {safe_url}"
        if status is not None:
            message += f" failed with HTTP {status}"
        else:
            message += " failed"
        if detail:
            message += f": {detail}"
        super().__init__(message)
        self.method = method
        self.url = safe_url
        self.status = status
        self.detail = detail


@dataclass(frozen=True)
class AssetRecord:
    name: str
    size: int
    sha256: str | None = None
    content_type: str | None = None
    browser_download_url: str | None = None
    api_url: str | None = None
    asset_id: str | None = None
    expired_at: str | None = None


@dataclass(frozen=True)
class ReleaseRecord:
    tag_name: str
    name: str
    body: str
    prerelease: bool
    draft: bool
    assets: dict[str, AssetRecord]
    target_commitish: str | None = None
    remote_id: str | None = None
    is_latest: bool | None = None


def normalize_sha256(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    digest = value.strip().lower()
    if digest.startswith("sha256:"):
        digest = digest[len("sha256:") :]
    return digest if SHA256_RE.fullmatch(digest) else None


def _request_headers(headers: dict[str, str] | None) -> dict[str, str]:
    result = {"User-Agent": USER_AGENT}
    if headers:
        result.update(headers)
    return result


def _http_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: int = 120,
) -> tuple[int, dict[str, str], bytes]:
    request = urllib.request.Request(
        url,
        data=body,
        headers=_request_headers(headers),
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response_headers = {key.lower(): value for key, value in response.headers.items()}
            return response.status, response_headers, response.read()
    except urllib.error.HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", "replace")
        except OSError:
            detail = ""
        raise HttpFailure(method, url, exc.code, detail) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HttpFailure(method, url, None, str(exc)) from exc


def _request_json(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    payload: object | None = None,
    timeout: int = 120,
) -> object | None:
    request_headers = dict(headers or {})
    body: bytes | None = None
    if payload is not None:
        request_headers.setdefault("Content-Type", "application/json")
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    _, _, response_body = _http_request(
        method,
        url,
        headers=request_headers,
        body=body,
        timeout=timeout,
    )
    if not response_body:
        return None
    try:
        return json.loads(response_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SyncError(f"{method} {url.split('?', 1)[0]}: invalid JSON response") from exc


def _download_to_path(
    url: str,
    destination: Path,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = 300,
) -> None:
    request = urllib.request.Request(
        url,
        headers=_request_headers(headers),
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            with destination.open("wb") as output:
                shutil.copyfileobj(response, output)
    except urllib.error.HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", "replace")
        except OSError:
            detail = ""
        raise HttpFailure("GET", url, exc.code, detail) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HttpFailure("GET", url, None, str(exc)) from exc


def _put_file(
    url: str,
    path: Path,
    *,
    content_type: str,
    timeout: int = 300,
) -> None:
    headers = {
        "Content-Type": content_type,
        "Content-Length": str(path.stat().st_size),
        "User-Agent": USER_AGENT,
    }
    try:
        with path.open("rb") as source:
            request = urllib.request.Request(
                url,
                data=source,
                headers=headers,
                method="PUT",
            )
            with urllib.request.urlopen(request, timeout=timeout) as response:
                response.read()
    except urllib.error.HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", "replace")
        except OSError:
            detail = ""
        raise HttpFailure("PUT", url, exc.code, detail) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HttpFailure("PUT", url, None, str(exc)) from exc


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _with_ttl_zero(url: str, api_base: str) -> str:
    absolute = urllib.parse.urljoin(api_base.rstrip("/") + "/", url)
    parts = urllib.parse.urlsplit(absolute)
    query = [
        (key, value)
        for key, value in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        if key != "ttl"
    ]
    query.append(("ttl", "0"))
    return urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(query), parts.fragment)
    )


def _normalize_body(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return value.replace("\r\n", "\n").replace("\r", "\n")


class GitHubClient:
    def __init__(
        self,
        repo: str,
        token: str | None = None,
        api_base: str = GITHUB_API,
    ) -> None:
        self.repo = repo
        self.token = token
        self.api_base = api_base.rstrip("/")

    def _headers(self, accept: str) -> dict[str, str]:
        headers = {
            "Accept": accept,
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _get_json(self, path: str) -> object:
        value = _request_json(
            "GET",
            f"{self.api_base}/repos/{self.repo}{path}",
            headers=self._headers("application/vnd.github+json"),
        )
        return value

    def _list_assets(self, release_id: int | str) -> list[AssetRecord]:
        assets: list[AssetRecord] = []
        page = 1
        while True:
            raw_assets = self._get_json(
                f"/releases/{release_id}/assets?per_page=100&page={page}"
            )
            if not isinstance(raw_assets, list):
                raise SyncError("GitHub returned an invalid release asset list")
            for raw in raw_assets:
                if not isinstance(raw, dict):
                    continue
                name = raw.get("name")
                size = raw.get("size")
                if not isinstance(name, str) or not isinstance(size, int):
                    raise SyncError("GitHub returned an invalid release asset entry")
                assets.append(
                    AssetRecord(
                        name=name,
                        size=size,
                        sha256=normalize_sha256(raw.get("digest")),
                        content_type=raw.get("content_type"),
                        browser_download_url=raw.get("browser_download_url"),
                        api_url=raw.get("url"),
                    )
                )
            if len(raw_assets) < 100:
                break
            page += 1
        names = [asset.name for asset in assets]
        if len(names) != len(set(names)):
            raise SyncError(f"GitHub release {release_id} contains duplicate asset names")
        return assets

    def list_published_releases(self) -> list[ReleaseRecord]:
        releases: list[ReleaseRecord] = []
        page = 1
        while True:
            raw_releases = self._get_json(f"/releases?per_page=100&page={page}")
            if not isinstance(raw_releases, list):
                raise SyncError("GitHub returned an invalid release list")
            for raw in raw_releases:
                if not isinstance(raw, dict) or raw.get("draft"):
                    continue
                tag_name = raw.get("tag_name")
                release_id = raw.get("id")
                if not isinstance(tag_name, str) or not tag_name:
                    raise SyncError("GitHub returned a release without a tag name")
                assets = self._list_assets(release_id)
                releases.append(
                    ReleaseRecord(
                        tag_name=tag_name,
                        name=raw.get("name") or tag_name,
                        body=_normalize_body(raw.get("body")),
                        prerelease=bool(raw.get("prerelease")),
                        draft=False,
                        assets={asset.name: asset for asset in assets},
                        target_commitish=raw.get("target_commitish") or tag_name,
                    )
                )
            if len(raw_releases) < 100:
                break
            page += 1
        tags = [release.tag_name for release in releases]
        if len(tags) != len(set(tags)):
            raise SyncError("GitHub returned duplicate release tag names")
        return releases

    def latest_release_tag(self) -> str | None:
        try:
            raw = self._get_json("/releases/latest")
        except HttpFailure as exc:
            if exc.status == 404:
                return None
            raise
        if not isinstance(raw, dict):
            raise SyncError("GitHub returned an invalid latest release")
        tag_name = raw.get("tag_name")
        return tag_name if isinstance(tag_name, str) and tag_name else None

    def download_asset(self, asset: AssetRecord, destination: Path) -> None:
        candidates: list[tuple[str, dict[str, str]]] = []
        if asset.browser_download_url:
            candidates.append((asset.browser_download_url, {}))
        if asset.api_url:
            headers = {
                "Accept": "application/octet-stream",
            }
            if self.token:
                headers["Authorization"] = f"Bearer {self.token}"
            candidates.append((asset.api_url, headers))
        if not candidates:
            raise SyncError(f"GitHub asset {asset.name!r} has no download URL")
        last_failure: HttpFailure | None = None
        for url, headers in candidates:
            try:
                _download_to_path(url, destination, headers=headers)
                return
            except HttpFailure as exc:
                last_failure = exc
                if exc.status not in (401, 403, 404):
                    raise
        assert last_failure is not None
        raise last_failure


class CnbClient:
    def __init__(
        self,
        repo: str,
        token: str,
        api_base: str = CNB_API,
    ) -> None:
        if not token:
            raise SyncError("CNB_TOKEN is required")
        self.repo = repo
        self.token = token
        self.api_base = api_base.rstrip("/")
        self.repo_base = (
            f"{self.api_base}/{urllib.parse.quote(repo, safe='/')}/-"
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Accept": "application/vnd.cnb.api+json",
            "Authorization": f"Bearer {self.token}",
        }

    def _url(self, path: str) -> str:
        if path.startswith("http://") or path.startswith("https://"):
            return path
        return f"{self.repo_base}/{path.lstrip('/')}"

    def _json(
        self,
        method: str,
        path: str,
        payload: object | None = None,
    ) -> object | None:
        try:
            return _request_json(
                method,
                self._url(path),
                headers=self._headers(),
                payload=payload,
            )
        except HttpFailure as exc:
            if exc.status in (401, 403):
                raise SyncError(
                    f"{exc}. Check that CNB_TOKEN is valid and has repo-release:rw "
                    "permission for the target CNB repository."
                ) from exc
            raise

    def list_releases(self) -> list[ReleaseRecord]:
        releases: list[ReleaseRecord] = []
        page = 1
        while True:
            raw_releases = self._json(
                "GET", f"releases?page={page}&page_size=100"
            )
            if not isinstance(raw_releases, list):
                raise SyncError("CNB returned an invalid release list")
            for raw in raw_releases:
                if not isinstance(raw, dict):
                    continue
                release_id = raw.get("id")
                tag_name = raw.get("tag_name")
                if not isinstance(release_id, str) or not isinstance(tag_name, str):
                    raise SyncError("CNB returned a release without an id or tag name")
                assets: dict[str, AssetRecord] = {}
                for raw_asset in raw.get("assets") or []:
                    if not isinstance(raw_asset, dict):
                        continue
                    name = raw_asset.get("name")
                    size = raw_asset.get("size")
                    asset_id = raw_asset.get("id")
                    if (
                        not isinstance(name, str)
                        or not isinstance(size, int)
                        or not isinstance(asset_id, str)
                    ):
                        raise SyncError("CNB returned an invalid release asset entry")
                    if name in assets:
                        raise SyncError(
                            f"CNB release {tag_name!r} contains duplicate asset name {name!r}"
                        )
                    hash_algo = str(raw_asset.get("hash_algo") or "").strip().lower()
                    hash_value = raw_asset.get("hash_value")
                    sha256 = (
                        normalize_sha256(hash_value)
                        if hash_algo in ("", "sha256", "sha-256")
                        else None
                    )
                    assets[name] = AssetRecord(
                        name=name,
                        size=size,
                        sha256=sha256,
                        content_type=raw_asset.get("content_type"),
                        browser_download_url=(
                            raw_asset.get("browser_download_url")
                            or raw_asset.get("brower_download_url")
                        ),
                        api_url=raw_asset.get("url"),
                        asset_id=asset_id,
                        expired_at=raw_asset.get("expired_at"),
                    )
                releases.append(
                    ReleaseRecord(
                        tag_name=tag_name,
                        name=raw.get("name") or tag_name,
                        body=_normalize_body(raw.get("body")),
                        prerelease=bool(raw.get("prerelease")),
                        draft=bool(raw.get("draft")),
                        assets=assets,
                        remote_id=release_id,
                        is_latest=bool(raw.get("is_latest")),
                    )
                )
            if len(raw_releases) < 100:
                break
            page += 1
        tags = [release.tag_name for release in releases]
        if len(tags) != len(set(tags)):
            raise SyncError("CNB returned duplicate release tag names")
        return releases

    def create_release(self, payload: dict[str, object]) -> dict[str, object]:
        value = self._json("POST", "releases", payload)
        if not isinstance(value, dict) or not value.get("id"):
            raise SyncError("CNB did not return the created release id")
        return value

    def patch_release(self, release_id: str, payload: dict[str, object]) -> None:
        if payload:
            self._json("PATCH", f"releases/{release_id}", payload)

    def delete_release(self, release_id: str) -> None:
        self._json("DELETE", f"releases/{release_id}")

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
        if ttl != 0:
            raise SyncError("Mirrored CNB release assets must use permanent retention (ttl=0)")
        upload_info = self._json(
            "POST",
            f"releases/{release_id}/asset-upload-url",
            {
                "asset_name": name,
                "size": size,
                "overwrite": True,
                "ttl": 0,
            },
        )
        if not isinstance(upload_info, dict):
            raise SyncError("CNB did not return an asset upload URL")
        upload_url = upload_info.get("upload_url")
        verify_url = upload_info.get("verify_url")
        if not isinstance(upload_url, str) or not isinstance(verify_url, str):
            raise SyncError("CNB returned an incomplete asset upload response")
        _put_file(
            upload_url,
            path,
            content_type=content_type or "application/octet-stream",
        )
        self._json("POST", _with_ttl_zero(verify_url, self.api_base))

    def delete_asset(self, release_id: str, asset_id: str) -> None:
        self._json("DELETE", f"releases/{release_id}/assets/{asset_id}")

    def patch_asset_ttl(self, release_id: str, asset_id: str, ttl: int) -> None:
        self._json("PATCH", f"releases/{release_id}/assets/{asset_id}", {"ttl": ttl})

    def download_asset(self, asset: AssetRecord, destination: Path) -> None:
        candidates: list[tuple[str, dict[str, str]]] = []
        if asset.browser_download_url:
            candidates.append((asset.browser_download_url, {}))
        if asset.api_url:
            candidates.append((asset.api_url, self._headers()))
        if not candidates:
            raise SyncError(f"CNB asset {asset.name!r} has no download URL")
        last_failure: HttpFailure | None = None
        for url, headers in candidates:
            try:
                _download_to_path(url, destination, headers=headers)
                return
            except HttpFailure as exc:
                last_failure = exc
                if exc.status not in (401, 403, 404):
                    raise
        assert last_failure is not None
        raise last_failure


def _asset_expires(asset: AssetRecord) -> bool:
    expired_at = (asset.expired_at or "").strip()
    return bool(expired_at and not expired_at.startswith("0001-01-01"))


class ReleaseSync:
    def __init__(
        self,
        github: GitHubClient,
        cnb: CnbClient,
        log: Callable[[str], None] = print,
    ) -> None:
        self.github = github
        self.cnb = cnb
        self.log = log
        self.stats: Counter[str] = Counter()

    @staticmethod
    def _new_temp(workdir: Path) -> Path:
        handle, name = tempfile.mkstemp(prefix="asset-", dir=workdir)
        os.close(handle)
        return Path(name)

    def _download_github_asset(self, asset: AssetRecord, destination: Path) -> str:
        self.github.download_asset(asset, destination)
        actual_size = destination.stat().st_size
        if actual_size != asset.size:
            raise SyncError(
                f"GitHub asset {asset.name!r} is {actual_size} bytes, expected {asset.size}"
            )
        digest = _sha256_file(destination)
        if asset.sha256 and digest != asset.sha256:
            raise SyncError(
                f"GitHub asset {asset.name!r} SHA-256 does not match its API digest"
            )
        return digest

    def _sync_assets(
        self,
        release: ReleaseRecord,
        release_id: str,
        existing_assets: dict[str, AssetRecord],
        workdir: Path,
    ) -> None:
        desired_assets = release.assets
        for name in sorted(desired_assets):
            wanted = desired_assets[name]
            current = existing_assets.get(name)
            temporary: Path | None = None
            wanted_sha = wanted.sha256
            current_sha = current.sha256 if current else None
            needs_upload = current is None or current.size != wanted.size

            if current is not None and not needs_upload:
                if wanted_sha is None:
                    temporary = self._new_temp(workdir)
                    wanted_sha = self._download_github_asset(wanted, temporary)
                if current_sha is None:
                    cnb_temporary = self._new_temp(workdir)
                    try:
                        self.cnb.download_asset(current, cnb_temporary)
                        current_sha = _sha256_file(cnb_temporary)
                    except SyncError as exc:
                        self.log(
                            f"  cannot read existing CNB asset {name!r} for comparison: {exc}"
                        )
                        current_sha = None
                needs_upload = wanted_sha != current_sha

            if needs_upload:
                if temporary is None:
                    temporary = self._new_temp(workdir)
                    wanted_sha = self._download_github_asset(wanted, temporary)
                elif wanted.sha256 and wanted_sha != wanted.sha256:
                    raise SyncError(
                        f"GitHub asset {name!r} SHA-256 does not match its API digest"
                    )
                action = "Replacing" if current is not None else "Uploading"
                self.log(
                    f"  {action} asset {name!r} ({wanted.size} bytes) for {release.tag_name}"
                )
                self.cnb.upload_asset(
                    release_id,
                    name,
                    temporary,
                    wanted.size,
                    wanted.content_type,
                    ttl=0,
                )
                self.stats["assets_uploaded"] += 1
            elif current is not None and _asset_expires(current):
                assert current.asset_id is not None
                self.log(f"  Making asset {name!r} permanent on {release.tag_name}")
                self.cnb.patch_asset_ttl(release_id, current.asset_id, 0)
                self.stats["assets_made_permanent"] += 1
            else:
                self.stats["assets_unchanged"] += 1

        stale_names = sorted(set(existing_assets) - set(desired_assets))
        for name in stale_names:
            stale = existing_assets[name]
            assert stale.asset_id is not None
            self.log(f"  Deleting stale asset {name!r} from {release.tag_name}")
            self.cnb.delete_asset(release_id, stale.asset_id)
            self.stats["assets_deleted"] += 1

    def _sync_release(
        self,
        wanted: ReleaseRecord,
        current: ReleaseRecord | None,
        latest_tag: str | None,
        workdir: Path,
    ) -> None:
        if current is None:
            created = self.cnb.create_release(
                {
                    "tag_name": wanted.tag_name,
                    "target_commitish": wanted.target_commitish or wanted.tag_name,
                    "name": wanted.name,
                    "body": wanted.body,
                    "draft": True,
                    "prerelease": wanted.prerelease,
                    "make_latest": "false",
                }
            )
            release_id = str(created["id"])
            existing_assets: dict[str, AssetRecord] = {}
            self.log(f"Created CNB draft release {wanted.tag_name}")
            self.stats["releases_created"] += 1
        else:
            assert current.remote_id is not None
            release_id = current.remote_id
            metadata_patch: dict[str, object] = {}
            if current.name != wanted.name:
                metadata_patch["name"] = wanted.name
            if current.body != wanted.body:
                metadata_patch["body"] = wanted.body
            if current.prerelease != wanted.prerelease:
                metadata_patch["prerelease"] = wanted.prerelease
            if metadata_patch:
                self.cnb.patch_release(release_id, metadata_patch)
                self.log(f"Updated CNB release metadata for {wanted.tag_name}")
                self.stats["releases_updated"] += 1
            existing_assets = current.assets

        self._sync_assets(wanted, release_id, existing_assets, workdir)

        publish_patch: dict[str, object] = {}
        if current is None or current.draft:
            publish_patch["draft"] = False
        want_latest = wanted.tag_name == latest_tag
        if current is None or bool(current.is_latest) != want_latest:
            publish_patch["make_latest"] = "true" if want_latest else "false"
        if publish_patch:
            self.cnb.patch_release(release_id, publish_patch)
            if current is None or current.draft:
                self.log(f"Published CNB release {wanted.tag_name}")
            else:
                self.log(
                    f"Updated latest flag for CNB release {wanted.tag_name}: {want_latest}"
                )
            self.stats["releases_flagged"] += 1

    def run(self) -> Counter[str]:
        github_releases = self.github.list_published_releases()
        latest_tag = self.github.latest_release_tag()
        cnb_releases = self.cnb.list_releases()

        desired = {release.tag_name: release for release in github_releases}
        if len(desired) != len(github_releases):
            raise SyncError("GitHub returned duplicate release tag names")
        existing = {release.tag_name: release for release in cnb_releases}
        if len(existing) != len(cnb_releases):
            raise SyncError("CNB returned duplicate release tag names")
        if latest_tag not in desired:
            latest_tag = None

        self.log(
            f"GitHub published releases: {len(desired)}; CNB releases: {len(existing)}"
        )

        for tag_name in sorted(set(existing) - set(desired)):
            release = existing[tag_name]
            assert release.remote_id is not None
            self.log(f"Deleting CNB release {tag_name} (not published on GitHub)")
            self.cnb.delete_release(release.remote_id)
            self.stats["releases_deleted"] += 1

        ordered = sorted(
            desired.values(),
            key=lambda release: (release.tag_name == latest_tag, release.tag_name),
        )
        with tempfile.TemporaryDirectory(prefix="cnb-release-sync-") as directory:
            workdir = Path(directory)
            for release in ordered:
                self._sync_release(
                    release,
                    existing.get(release.tag_name),
                    latest_tag,
                    workdir,
                )

        summary = ", ".join(f"{key}={value}" for key, value in sorted(self.stats.items()))
        self.log(f"CNB release sync complete: {summary or 'no changes'}")
        return self.stats


def main() -> int:
    github_repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not github_repo:
        print("GITHUB_REPOSITORY is required", file=sys.stderr)
        return 2
    cnb_repo = os.environ.get("CNB_REPO", "").strip() or github_repo
    github_token = os.environ.get("GITHUB_TOKEN", "").strip() or None
    cnb_token = os.environ.get("CNB_TOKEN", "").strip()
    if not cnb_token:
        print("CNB_TOKEN is required", file=sys.stderr)
        return 2
    try:
        sync = ReleaseSync(
            GitHubClient(github_repo, github_token),
            CnbClient(cnb_repo, cnb_token),
        )
        sync.run()
    except SyncError as exc:
        print(f"Release sync failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
