"""Bounded public GitHub acquisition; archives are read in memory, never extracted/executed."""

import hashlib
import io
import json
import re
import time
import zipfile
from pathlib import Path
from urllib.parse import quote

import httpx

from smartregression.adapters.github_errors import RepositoryRateLimit as RepositoryRateLimit
from smartregression.adapters.github_errors import response_error
from smartregression.contracts.models import ChangedComponent
from smartregression.contracts.repository import (
    RepositoryCommit,
    RepositoryLookup,
    RepositoryOverview,
    RepositoryTree,
)
from smartregression.core.git.snapshots import TreeEntry, validate_snapshot_paths


class GithubRepository:
    def __init__(
        self,
        url: str,
        workspace: Path,
        client: httpx.Client,
        *,
        token: str | None = None,
        gate=None,
    ) -> None:
        self.url = RepositoryLookup(repository_url=url).repository_url
        self.slug = self.url.removeprefix("https://github.com/")
        self.repository = workspace
        self.client = client
        if token is not None and (
            not token
            or token != token.strip()
            or len(token) > 2000
            or any(ord(c) < 32 for c in token)
        ):
            raise ValueError("invalid_github_credential")
        self._token = token
        self.gate = gate
        self.automatic = False
        self.metadata_heartbeat = None
        self.response_headers = {}
        self.deadline = time.monotonic() + 75
        self._entries: dict[str, tuple[TreeEntry, ...]] = {}
        self._prefetched_shas: set[str] = set()
        self._blobs: dict[str, bytes] = {}
        self._verified_public = False

    def _get(self, path: str, *, archive: bool = False, etag=None, allow_304=False):
        host = "codeload.github.com" if archive else "api.github.com"
        if time.monotonic() >= self.deadline:
            raise ValueError("github_timeout")
        if self.metadata_heartbeat:
            self.metadata_heartbeat()
        if self.gate and not archive:
            self.gate.reserve(automatic=self.automatic)
        try:
            with self.client.stream(
                "GET",
                f"https://{host}/{path}",
                headers={
                    "Accept": "application/vnd.github+json",
                    **({"If-None-Match": etag} if etag else {}),
                    "User-Agent": "SmartRegression-AI",
                    "Accept-Encoding": "identity",
                    **(
                        {"Authorization": f"Bearer {self._token}"}
                        if self._token and not archive
                        else {}
                    ),
                },
                timeout=min(20, self.deadline - time.monotonic()),
                follow_redirects=False,
            ) as response:
                self.response_headers = dict(response.headers)
                raw_error = bytearray()
                if response.status_code not in {200, 304}:
                    for chunk in response.iter_bytes(65536):
                        raw_error.extend(chunk[: 65536 - len(raw_error)])
                        if len(raw_error) >= 65536:
                            break
                failure = response_error(response.status_code, response.headers, bytes(raw_error))
                if self.gate and not archive:
                    self.gate.observe(response.headers, failure)
                if failure:
                    raise failure
                if response.status_code == 304:
                    if not allow_304:
                        raise ValueError("github_invalid_response")
                    return None
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise ValueError("github_unexpected_encoding")
                limit = 50_000_000 if archive else 2_000_000
                chunks, size = [], 0
                for chunk in response.iter_bytes(chunk_size=65536):
                    size += len(chunk)
                    if size > limit or time.monotonic() > self.deadline:
                        raise ValueError("repository_limit")
                    chunks.append(chunk)
                return b"".join(chunks)
        except httpx.TimeoutException:
            raise ValueError("github_timeout") from None
        except httpx.HTTPError:
            raise ValueError("github_unavailable") from None

    def _json(self, path: str):
        try:
            return json.loads(self._get(path))
        except json.JSONDecodeError, UnicodeError:
            raise ValueError("github_invalid_response") from None

    def _public(self) -> dict:
        value = self._json("repos/" + self.slug)
        if (
            value.get("private") is not False
            or value.get("full_name", "").lower() != self.slug.lower()
        ):
            raise ValueError("public_github_repository_required")
        self._verified_public = True
        return value

    def verify_public(self):
        if not self._verified_public:
            self._public()

    def _metadata_resource(self, path, etag, previous):
        try:
            raw = self._get(path, etag=etag if previous is not None else None, allow_304=True)
        except ValueError as error:
            if str(error) == "github_repository_empty" and "/commits?" in path:
                return [], None
            raise
        if raw is None:
            if previous is None:
                raw = self._get(path)
            else:
                return previous, self.response_headers.get("etag", etag)
        try:
            return json.loads(raw), self.response_headers.get("etag")
        except ValueError, UnicodeError:
            raise ValueError("github_invalid_response") from None

    def metadata(self, previous=None):
        # Metadata polling has its own smaller wall-clock budget than acquisition.
        self.deadline = min(self.deadline, time.monotonic() + 60)
        previous = previous or {}
        repository, repo_etag = self._metadata_resource(
            "repos/" + self.slug, previous.get("repo_etag"), previous.get("repository")
        )
        if (
            not isinstance(repository, dict)
            or repository.get("private") is not False
            or repository.get("full_name", "").lower() != self.slug.lower()
        ):
            raise ValueError("public_github_repository_required")
        self._verified_public = True
        branch = repository["default_branch"]
        if not isinstance(branch, str) or not branch or len(branch) > 200:
            raise ValueError("github_invalid_response")
        same_branch = previous.get("repository", {}).get("default_branch") == branch
        commits, commits_etag = self._metadata_resource(
            f"repos/{self.slug}/commits?sha={quote(branch, safe='')}&per_page=10",
            previous.get("commits_etag") if same_branch else None,
            previous.get("commits") if same_branch else None,
        )
        if not isinstance(commits, list):
            raise ValueError("github_invalid_response")
        pulls_raw: list = []
        pulls_etag = previous.get("pulls_etag")
        try:
            pulls_fetched, pulls_etag = self._metadata_resource(
                f"repos/{self.slug}/pulls?state=open&sort=updated&direction=desc&per_page=15",
                previous.get("pulls_etag"),
                previous.get("pulls"),
            )
            if isinstance(pulls_fetched, list):
                pulls_raw = pulls_fetched
        except ValueError as err:
            if str(err) in {"github_rate_limit", "github_authentication_failed"}:
                raise
            pulls_raw = previous.get("pulls") if isinstance(previous.get("pulls"), list) else []
        from smartregression.core.collaboration import safe_github_avatar_url

        items = [
            dict(
                sha=c["sha"],
                message=c["commit"]["message"].split("\n")[0][:300],
                date=(c["commit"].get("author") or c["commit"].get("committer") or {}).get(
                    "date", ""
                ),
                parents=[p["sha"] for p in c.get("parents", [])],
                author_name=(
                    ((c["commit"].get("author") or {}).get("name") or "").strip()[:120] or None
                ),
                author_login=(((c.get("author") or {}).get("login") or "").strip()[:80] or None),
                author_github_id=(
                    (c.get("author") or {}).get("id")
                    if isinstance((c.get("author") or {}).get("id"), int)
                    and (c.get("author") or {}).get("id", 0) > 0
                    else None
                ),
                author_avatar_url=safe_github_avatar_url((c.get("author") or {}).get("avatar_url")),
                committer_login=(
                    ((c.get("committer") or {}).get("login") or "").strip()[:80] or None
                ),
            )
            for c in commits[:10]
        ]
        pr_items = []
        seen_pr_heads: set[str] = set()
        for pr in pulls_raw[:15]:
            if not isinstance(pr, dict):
                continue
            number = pr.get("number")
            head = pr.get("head") if isinstance(pr.get("head"), dict) else {}
            base = pr.get("base") if isinstance(pr.get("base"), dict) else {}
            head_sha = head.get("sha")
            base_sha = base.get("sha")
            head_ref = (head.get("ref") or "").strip()[:200]
            base_ref = (base.get("ref") or "").strip()[:200]
            if (
                not isinstance(number, int)
                or isinstance(number, bool)
                or number < 1
                or not isinstance(head_sha, str)
                or not isinstance(base_sha, str)
                or not re.fullmatch("[0-9a-f]{40}", head_sha)
                or not re.fullmatch("[0-9a-f]{40}", base_sha)
                or head_sha == base_sha
                or head_sha in seen_pr_heads
                or not head_ref
                or not base_ref
            ):
                continue
            seen_pr_heads.add(head_sha)
            user = pr.get("user") if isinstance(pr.get("user"), dict) else {}
            raw_title = (pr.get("title") or "").strip()
            title = (raw_title.splitlines()[0] if raw_title else f"Pull Request #{number}")[:300]
            updated_at = pr.get("updated_at") or pr.get("created_at") or ""
            pr_items.append(
                dict(
                    number=number,
                    title=title,
                    head_sha=head_sha,
                    base_sha=base_sha,
                    head_ref=head_ref,
                    base_ref=base_ref,
                    updated_at=updated_at[:40] if isinstance(updated_at, str) else "",
                    draft=bool(pr.get("draft")),
                    author_login=((user.get("login") or "").strip()[:80] or None),
                    author_avatar_url=safe_github_avatar_url(user.get("avatar_url")),
                    html_url=f"{self.url}/pull/{number}",
                )
            )
        overview = RepositoryOverview(
            repository_url=self.url,
            full_name=repository["full_name"],
            default_branch=branch,
            commits=items,
            open_pull_requests=pr_items,
        )
        # Persist only the fields needed to reconstruct conditional responses.
        return {
            "repository": {k: repository[k] for k in ("private", "full_name", "default_branch")},
            "commits": [
                {
                    "sha": c["sha"],
                    "commit": {
                        "message": c["message"],
                        "author": {"date": c["date"], "name": c["author_name"]},
                    },
                    "author": {
                        "login": c["author_login"],
                        "id": c["author_github_id"],
                        "avatar_url": c["author_avatar_url"],
                    }
                    if c["author_login"] or c["author_github_id"]
                    else None,
                    "committer": {"login": c["committer_login"]} if c["committer_login"] else None,
                    "parents": [{"sha": p} for p in c["parents"]],
                }
                for c in items
            ],
            "pulls": [
                {
                    "number": pr["number"],
                    "title": pr["title"],
                    "head": {"sha": pr["head_sha"], "ref": pr["head_ref"]},
                    "base": {"sha": pr["base_sha"], "ref": pr["base_ref"]},
                    "updated_at": pr["updated_at"],
                    "draft": pr["draft"],
                    "user": {
                        "login": pr["author_login"],
                        "avatar_url": pr["author_avatar_url"],
                    }
                    if pr["author_login"] or pr["author_avatar_url"]
                    else None,
                }
                for pr in pr_items
            ],
            "repo_etag": repo_etag,
            "commits_etag": commits_etag,
            "pulls_etag": pulls_etag,
            "overview": overview.model_dump(mode="json"),
        }

    def inspect(self) -> RepositoryOverview:
        return RepositoryOverview.model_validate(self.metadata()["overview"])

    def commit_info(self, sha: str) -> RepositoryCommit:
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("invalid_commit")
        if not self._verified_public:
            self._public()
        item = self._json(f"repos/{self.slug}/git/commits/{sha}")
        if item["sha"] != sha:
            raise ValueError("snapshot_mismatch")
        return RepositoryCommit(
            sha=sha,
            message=item.get("message", "").split("\n")[0][:300],
            date=item.get("author", {}).get("date", ""),
            parents=[p["sha"] for p in item.get("parents", [])],
            author_name=((item.get("author") or {}).get("name") or "").strip()[:120] or None,
        )

    def web_manifest(self, sha: str):
        """Metadata first. Links/binaries are displayed, never materialized as source."""
        from smartregression.core.explorer.web_index import candidate_path

        return self._selected_manifest(sha, candidate_path)

    def architecture_manifest(self, sha: str, scope: str = ""):
        from smartregression.core.architecture_system import candidate_path

        if scope:
            validate_snapshot_paths([scope])
        try:
            tree = self.tree(sha)
            self.architecture_complete = True
        except ValueError as error:
            if str(error) not in {"repository_tree_limit", "repository_tree_incomplete"}:
                raise
            tree = self._architecture_tree(sha, scope)
        entries = [
            TreeEntry(e.path, e.git_mode or "100644", e.blob_sha, e.size)
            for e in tree.entries
            if e.kind == "file"
            and e.blob_sha
            and e.size is not None
            and e.size <= 1_000_000
            and (not scope or e.path.startswith(scope + "/"))
            and candidate_path(e.path)
        ]
        if scope and not any(e.path == scope and e.kind == "directory" for e in tree.entries):
            raise ValueError("unknown_focus_path")
        return tree, sorted(entries, key=lambda e: e.path)

    def _architecture_tree(self, sha, scope):
        """Bounded breadth-first metadata fallback, never an implicit complete tree."""
        from collections import deque

        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("invalid_commit")
        commit = self._json(f"repos/{self.slug}/git/commits/{sha}")
        root = commit.get("tree", {}).get("sha", "")
        if commit.get("sha") != sha or not re.fullmatch("[0-9a-f]{40}", root):
            raise ValueError("snapshot_mismatch")
        queue, entries, calls = deque([("", root)]), [], 0
        kinds = {
            ("tree", "040000"): "directory",
            ("blob", "100644"): "file",
            ("blob", "100755"): "file",
            ("blob", "120000"): "symlink",
            ("commit", "160000"): "submodule",
        }
        complete = True
        while queue and calls < 64 and len(entries) < 5000:
            prefix, oid = queue.popleft()
            cache_key = prefix + "|" + oid
            cached = getattr(self, "architecture_cached_trees", {}).get(cache_key)
            if cached and cached.get("root_sha") == root:
                value = cached["value"]
            else:
                value = self._json(f"repos/{self.slug}/git/trees/{oid}")
                calls += 1
            if value.get("sha") != oid or not isinstance(value.get("tree"), list):
                raise ValueError("snapshot_mismatch")
            checkpoint = getattr(self, "architecture_checkpoint", None)
            if checkpoint and not cached:
                bounded = {
                    **value,
                    "tree": value["tree"][:5000],
                    "truncated": value.get("truncated") is not False or len(value["tree"]) > 5000,
                }
                checkpoint(
                    cache_key,
                    {
                        "artifact_kind": "system_inventory_tree",
                        "scope": scope,
                        "root_sha": root,
                        "value": bounded,
                    },
                )
            complete &= value.get("truncated") is False
            for item in sorted(value["tree"], key=lambda e: e["path"]):
                path = prefix + item["path"]
                kind = kinds.get((item.get("type"), item.get("mode")))
                if not kind or not re.fullmatch("[0-9a-f]{40}", item.get("sha", "")):
                    raise ValueError("github_invalid_response")
                validate_snapshot_paths([path])
                wanted = (
                    not scope
                    or path == scope
                    or path.startswith(scope + "/")
                    or scope.startswith(path + "/")
                )
                if not wanted:
                    continue
                if len(entries) == 5000:
                    complete = False
                    break
                entries.append(
                    dict(
                        path=path,
                        kind=kind,
                        size=item.get("size"),
                        blob_sha=item["sha"],
                        git_mode=item["mode"],
                    )
                )
                if kind == "directory":
                    queue.append((path + "/", item["sha"]))
        self.architecture_complete = complete and not queue
        return RepositoryTree(repository_url=self.url, commit=sha, tree_sha=root, entries=entries)

    def _selected_manifest(self, sha, candidate_path):

        tree = self.tree(sha)
        value = self._json(f"repos/{self.slug}/git/trees/{tree.tree_sha}?recursive=1")
        if value.get("sha") != tree.tree_sha or value.get("truncated") is not False:
            raise ValueError("snapshot_mismatch")
        entries = []
        for item in value["tree"]:
            if item["type"] != "blob" or item["mode"] not in {"100644", "100755"}:
                continue
            if (
                candidate_path(item["path"])
                and type(item.get("size")) is int
                and 0 <= item["size"] <= 1_000_000
            ):
                entries.append(TreeEntry(item["path"], item["mode"], item["sha"], item["size"]))
        validate_snapshot_paths([e.path for e in entries])
        return tree, sorted(entries, key=lambda e: e.path)

    def web_blob(self, sha: str, entry: TreeEntry) -> bytes:
        """Read one verified public blob; no archive extraction or lazy Git execution."""
        if not self._verified_public:
            self._public()
        if not re.fullmatch("[0-9a-f]{40}", sha) or entry.mode not in {"100644", "100755"}:
            raise ValueError("invalid_commit")
        validate_snapshot_paths([entry.path])
        if not 0 <= entry.size <= 1_000_000:
            raise ValueError("snapshot_limit")
        if (sha in self._entries or sha in self._prefetched_shas) and entry.blob_id in self._blobs:
            raw = self._blobs[entry.blob_id]
            if len(raw) != entry.size:
                raise ValueError("snapshot_mismatch")
            return raw
        if self.gate:
            self.gate.validate(self.gate.state(), automatic=self.automatic)
        try:
            with self.client.stream(
                "GET",
                f"https://raw.githubusercontent.com/{self.slug}/{sha}/"
                f"{quote(entry.path, safe='/')}",
                headers={"Accept-Encoding": "identity", "User-Agent": "SmartRegression-AI"},
                timeout=20,
                follow_redirects=False,
            ) as response:
                failure = response_error(response.status_code, response.headers)
                if failure:
                    if self.gate:
                        self.gate.observe({}, failure)
                    raise failure
                content = bytearray()
                for part in response.iter_bytes(65536):
                    content.extend(part)
                    if len(content) > entry.size or len(content) > 1_000_000:
                        raise ValueError("snapshot_limit")
        except httpx.TimeoutException:
            raise ValueError("github_timeout") from None
        except httpx.HTTPError:
            raise ValueError("github_unavailable") from None
        raw = bytes(content)
        if (
            len(raw) != entry.size
            or hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            != entry.blob_id
        ):
            raise ValueError("snapshot_mismatch")
        return raw

    def prepare_web_batch(self, sha, tree):
        """Prefetch commit blobs from a single bounded GitHub ZIP archive in memory.

        Every extracted entry is strictly verified against the pinned Git tree size and
        SHA-1 blob OID; any unverified or oversized archive is discarded cleanly so
        `web_blob()` falls back to per-file hash-verified reads.
        """
        if sha in self._entries or sha in self._prefetched_shas:
            return
        if not re.fullmatch("[0-9a-f]{40}", sha):
            return
        regular = [
            e
            for e in tree.entries
            if e.kind == "file"
            and e.blob_sha
            and e.size is not None
            and 0 <= e.size <= 1_000_000
        ]
        if not regular or len(regular) > 3000 or sum(e.size for e in regular) > 45_000_000:
            return
        try:
            self.verify_public()
            raw = self._get(f"{self.slug}/zip/{sha}", archive=True)
            with zipfile.ZipFile(io.BytesIO(raw)) as zipped:
                if len(zipped.infolist()) > 6000:
                    raise ValueError("repository_limit")
                by_path: dict[str, zipfile.ZipInfo] = {}
                for member in zipped.infolist():
                    if member.is_dir():
                        continue
                    parts = member.filename.split("/", 1)
                    if len(parts) != 2 or parts[1] in by_path:
                        continue
                    by_path[parts[1]] = member
                verified: dict[str, bytes] = {}
                for entry in regular:
                    if time.monotonic() > self.deadline:
                        raise ValueError("github_timeout")
                    member = by_path.get(entry.path)
                    if member is None or member.file_size != entry.size:
                        continue
                    content = zipped.read(member)
                    digest = hashlib.sha1(
                        b"blob " + str(len(content)).encode() + b"\0" + content
                    ).hexdigest()
                    if digest == entry.blob_sha:
                        verified[entry.blob_sha] = content
            if verified:
                self._blobs.update(verified)
                self._prefetched_shas.add(sha)
        except (ValueError, zipfile.BadZipFile, RuntimeError):
            # Never keep unverified partial archive data; web_blob() will fetch individually.
            self._blobs.clear()
            self._prefetched_shas.discard(sha)

    def resolve_branch(self, branch: str) -> str:
        from smartregression.contracts.repo_assistant import WatchInput

        WatchInput(branch=branch)
        if not self._verified_public:
            self._public()
        result = self._json(f"repos/{self.slug}/git/ref/heads/{quote(branch, safe='')}")
        value = result.get("object", {})
        if value.get("type") != "commit" or not re.fullmatch("[0-9a-f]{40}", value.get("sha", "")):
            raise ValueError("github_invalid_response")
        return value["sha"]

    def tree(self, sha: str) -> RepositoryTree:
        """List the pinned Git tree without reading blobs, archives or submodules."""
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("invalid_commit")
        if not self._verified_public:
            self._public()
        commit = self._json(f"repos/{self.slug}/git/commits/{sha}")
        if commit["sha"] != sha or not re.fullmatch("[0-9a-f]{40}", commit["tree"]["sha"]):
            raise ValueError("snapshot_mismatch")
        value = self._json(f"repos/{self.slug}/git/trees/{commit['tree']['sha']}?recursive=1")
        if value.get("sha") != commit["tree"]["sha"]:
            raise ValueError("snapshot_mismatch")
        if value.get("truncated") is not False:
            raise ValueError("repository_tree_incomplete")
        items = value["tree"]
        if not isinstance(items, list):
            raise ValueError("github_invalid_response")
        if len(items) > 5000:
            raise ValueError("repository_tree_limit")
        kinds = {
            ("tree", "040000"): "directory",
            ("blob", "100644"): "file",
            ("blob", "100755"): "file",
            ("blob", "120000"): "symlink",
            ("commit", "160000"): "submodule",
        }
        entries = []
        for item in items:
            kind = kinds.get((item["type"], item["mode"]))
            if kind is None or not re.fullmatch("[0-9a-f]{40}", item["sha"]):
                raise ValueError("github_invalid_response")
            entries.append(
                dict(
                    path=item["path"],
                    kind=kind,
                    size=item.get("size"),
                    blob_sha=item["sha"],
                    git_mode=item["mode"],
                )
            )
        return RepositoryTree(
            repository_url=self.url, commit=sha, tree_sha=value["sha"], entries=entries
        )

    def snapshot_entries(self, sha: str) -> tuple[TreeEntry, ...]:
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("invalid_commit")
        if sha in self._entries:
            return self._entries[sha]
        if not self._verified_public:
            self._public()
        commit = self._json(f"repos/{self.slug}/git/commits/{sha}")
        if commit["sha"] != sha or not re.fullmatch("[0-9a-f]{40}", commit["tree"]["sha"]):
            raise ValueError("snapshot_mismatch")
        tree = self._json(f"repos/{self.slug}/git/trees/{commit['tree']['sha']}?recursive=1")
        if tree.get("truncated") is not False or tree.get("sha") != commit["tree"]["sha"]:
            raise ValueError("repository_limit")
        entries = []
        for item in tree["tree"]:
            if item["type"] == "tree":
                continue
            if item["type"] != "blob" or item["mode"] not in {"100644", "100755"}:
                raise ValueError("unsupported_snapshot_entry")
            if (
                type(item.get("size")) is not int
                or not 0 <= item["size"] <= 1_000_000
                or not re.fullmatch("[0-9a-f]{40}", item["sha"])
            ):
                raise ValueError("repository_limit")
            entries.append(TreeEntry(item["path"], item["mode"], item["sha"], item["size"]))
        validate_snapshot_paths([e.path for e in entries])
        if len(entries) > 1000 or sum(e.size for e in entries) > 16_000_000:
            raise ValueError("repository_limit")
        raw = self._get(f"{self.slug}/zip/{sha}", archive=True)
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as zipped:
                if len(zipped.infolist()) > 4000:
                    raise ValueError("repository_limit")
                members = [m for m in zipped.infolist() if not m.is_dir()]
                by_path = {}
                for member in members:
                    parts = member.filename.split("/", 1)
                    if len(parts) != 2 or parts[1] in by_path:
                        raise ValueError("snapshot_mismatch")
                    by_path[parts[1]] = member
                if set(by_path) != {e.path for e in entries}:
                    raise ValueError("snapshot_mismatch")
                for entry in entries:
                    if time.monotonic() > self.deadline:
                        raise ValueError("github_timeout")
                    member = by_path[entry.path]
                    if member.file_size != entry.size:
                        raise ValueError("snapshot_mismatch")
                    content = zipped.read(member)
                    digest = hashlib.sha1(
                        b"blob " + str(len(content)).encode() + b"\0" + content
                    ).hexdigest()
                    if digest != entry.blob_id:
                        raise ValueError("snapshot_mismatch")
                    self._blobs[entry.blob_id] = content
        except zipfile.BadZipFile, RuntimeError:
            raise ValueError("github_invalid_archive") from None
        self._entries[sha] = tuple(sorted(entries, key=lambda e: e.path))
        return self._entries[sha]

    def read_blob(self, oid: str, *, max_bytes: int) -> bytes:
        raw = self._blobs[oid]
        if len(raw) > max_bytes:
            raise ValueError("snapshot_limit")
        return raw

    def diff(self, base: str, target: str) -> list[ChangedComponent]:
        old = {e.path: e for e in self.snapshot_entries(base)}
        new = {e.path: e for e in self.snapshot_entries(target)}
        # No similarity guesses: rename is truthfully represented as delete+add.
        return [
            ChangedComponent(
                path=p,
                change="added" if p not in old else "deleted" if p not in new else "modified",
            )
            for p in sorted(old.keys() | new.keys())
            if p not in old or p not in new or old[p] != new[p]
        ]


def lookup_github_user(
    login: str, *, client: httpx.Client | None = None, token: str | None = None
) -> tuple[str, int | None, str | None]:
    """Resolve canonical GitHub login, numeric ID and avatar URL via api.github.com.

    Raises ValueError('github_user_not_found') on HTTP 404. On network timeout or rate limit,
    gracefully returns (login, None, None) so saving a profile link is not blocked offline.
    """
    from smartregression.core.collaboration import (
        parse_github_profile_input,
        safe_github_avatar_url,
    )

    canonical = parse_github_profile_input(login)
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "SmartRegression-AI",
        "Accept-Encoding": "identity",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    owned = client is None
    http = client or httpx.Client(trust_env=False, timeout=5.0, follow_redirects=False)
    try:
        resp = http.get(
            f"https://api.github.com/users/{quote(canonical, safe='')}", headers=headers
        )
        if resp.status_code == 404:
            raise ValueError("github_user_not_found")
        if resp.status_code != 200:
            return canonical, None, None
        data = resp.json()
        resolved_login = data.get("login")
        resolved_id = data.get("id")
        if (
            not isinstance(resolved_login, str)
            or not isinstance(resolved_id, int)
            or resolved_id <= 0
        ):
            return canonical, None, None
        return (
            parse_github_profile_input(resolved_login),
            resolved_id,
            safe_github_avatar_url(data.get("avatar_url")),
        )
    except httpx.HTTPError:
        return canonical, None, None
    except ValueError:
        raise
    finally:
        if owned:
            http.close()
