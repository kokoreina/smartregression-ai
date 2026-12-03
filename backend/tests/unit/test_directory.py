"""Large directories remain usable without the canvas node limit."""

import pytest

from smartregression.contracts.repository import RepositoryTree
from smartregression.core.directory import directory_page


def fixture_tree():
    return RepositoryTree(
        repository_url="https://github.com/example/large",
        commit="a" * 40,
        tree_sha="b" * 40,
        entries=[
            {"path": "src", "kind": "directory"},
            {"path": "src/app.py", "kind": "file", "size": 10},
            {"path": ".agents", "kind": "directory"},
            *[{"path": f"file{i:03}.js", "kind": "file", "size": 12} for i in range(200)],
        ],
    )


def test_paginated_directory_beyond_150_nodes_and_hidden_search():
    tree = fixture_tree()
    first = directory_page(tree)
    assert len(first.entries) == 48 and first.total == 201 and first.next_cursor == "48"
    assert first.entries[0].name == "src" and first.entries[0].files_inside == 1
    assert first.hidden_count == 1
    assert directory_page(tree, search="agents").entries[0].name == ".agents"
    second = directory_page(tree, cursor=48)
    assert not {e.path for e in first.entries} & {e.path for e in second.entries}
    assert directory_page(tree, path="src").entries[0].name == "app.py"


def test_partial_inventory_never_claims_complete_counts_or_follows_file_as_folder():
    tree = fixture_tree()
    assert directory_page(tree, complete=False).entries[0].files_inside is None
    with pytest.raises(ValueError):
        directory_page(tree, path="src/app.py")
    with pytest.raises(ValueError):
        directory_page(tree, path="../outside")
