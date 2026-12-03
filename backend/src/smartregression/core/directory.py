"""Directory projection does not inherit the diagram's 150-node limit."""

from smartregression.contracts.project_chat import DirectoryEntry, DirectoryPage
from smartregression.core.git.snapshots import validate_snapshot_paths


def directory_page(tree, path="", search="", cursor=0, limit=48, hidden=False, complete=True):
    if path:
        validate_snapshot_paths([path])
    entries = {e.path: e for e in tree.entries}
    if path and (path not in entries or entries[path].kind != "directory"):
        raise ValueError("unknown_focus_path")
    matches, hidden_count = [], 0
    for name, entry in entries.items():
        parent = name.rsplit("/", 1)[0] if "/" in name else ""
        if search:
            if search.casefold() not in name.casefold() or (
                path and not name.startswith(path + "/")
            ):
                continue
        elif parent != path:
            continue
        if not search and name.rsplit("/", 1)[-1].startswith("."):
            hidden_count += 1
            if not hidden:
                continue
        matches.append(entry)
    matches.sort(key=lambda e: (e.kind != "directory", e.path.casefold(), e.path))
    visible = matches[cursor : cursor + limit]
    return DirectoryPage(
        commit=tree.commit,
        path=path,
        total=len(matches),
        hidden_count=hidden_count,
        complete=complete,
        next_cursor=str(cursor + limit) if cursor + limit < len(matches) else None,
        entries=[
            DirectoryEntry(
                path=e.path,
                name=e.path.rsplit("/", 1)[-1],
                kind=e.kind,
                files_inside=sum(
                    p.startswith(e.path + "/") and item.kind == "file"
                    for p, item in entries.items()
                )
                if e.kind == "directory" and complete
                else None,
            )
            for e in visible
        ],
    )
