"""Selected web acquisition does not inherit archive-wide research limits."""

import hashlib
from pathlib import Path

import httpx
import pytest

from smartregression.adapters.github_repository import GithubRepository

SHA = "a" * 40
TREE = "b" * 40
RAW = b"def calculate():\n    return 1\n"
BLOB = hashlib.sha1(b"blob " + str(len(RAW)).encode() + b"\0" + RAW).hexdigest()


def source():
    def respond(request):
        p = request.url.path
        if request.url.host == "raw.githubusercontent.com":
            return httpx.Response(200, content=RAW)
        if p.endswith("/git/commits/" + SHA):
            return httpx.Response(200, json={"sha": SHA, "tree": {"sha": TREE}, "parents": []})
        if p.endswith("/git/trees/" + TREE):
            return httpx.Response(
                200,
                json={
                    "sha": TREE,
                    "truncated": False,
                    "tree": [
                        {
                            "path": "code.py",
                            "type": "blob",
                            "mode": "100644",
                            "sha": BLOB,
                            "size": len(RAW),
                        },
                        {
                            "path": "alias",
                            "type": "blob",
                            "mode": "120000",
                            "sha": "c" * 40,
                            "size": 10,
                        },
                        {
                            "path": "image.png",
                            "type": "blob",
                            "mode": "100644",
                            "sha": "d" * 40,
                            "size": 8_000_000,
                        },
                    ],
                },
            )
        return httpx.Response(200, json={"private": False, "full_name": "owner/repo"})

    return GithubRepository(
        "https://github.com/owner/repo",
        Path("unused"),
        httpx.Client(transport=httpx.MockTransport(respond)),
    )


def test_metadata_and_selected_code_ignore_symlink_and_large_binary():
    repo = source()
    tree, manifest = repo.web_manifest(SHA)
    assert len(tree.entries) == 3
    assert [v.path for v in manifest] == ["code.py"]
    assert repo.web_blob(SHA, manifest[0]) == RAW
    assert repo.commit_info(SHA).parents == []


def test_raw_blob_requires_expected_git_hash():
    from smartregression.core.git.snapshots import TreeEntry

    with pytest.raises(ValueError, match="snapshot_mismatch"):
        source().web_blob(SHA, TreeEntry("code.py", "100644", "e" * 40, len(RAW)))
