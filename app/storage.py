"""On-demand disk usage for the requesting member's visible records.

This counts payloads, not SQLite page overhead, logs or other people's records.
Membership and room scope apply even to work the requester originally authored.
"""

from shutil import disk_usage

from .store import now

GROUPS = {
    "chats": {"thread", "job"},
    "library": {"artifact", "draft"},
    "brain": {"source", "knowledge", "folder", "import", "site"},
}


def measure(ctx, path):
    sizes = dict.fromkeys((*GROUPS, "other", "uploads", "revisions", "imports"), 0)
    count = 0
    # Only the room ID is required from each payload to check visibility.
    # length(BLOB) lets SQLite count an upload without reading it into Python.
    for row in ctx.db.execute("""
        SELECT e.workspace,e.owner,e.scope,e.kind,json_extract(e.data,'$.room') AS room,
               length(CAST(e.data AS BLOB)) AS size,coalesce(length(b.content),0) AS uploaded,
               coalesce((SELECT sum(length(CAST(data AS BLOB))) FROM revisions WHERE entry=e.id),0) AS history,
               coalesce((SELECT sum(length(CAST(lines AS BLOB))) FROM import_chunks WHERE entry=e.id),0) AS pending
        FROM entries e LEFT JOIN binaries b ON b.entry=e.id
        WHERE e.workspace=? AND e.owner=?
    """, (ctx.wid, ctx.actor)):
        if not ctx.visible(row):
            continue
        name = next((k for k, kinds in GROUPS.items() if row["kind"] in kinds), "other")
        sizes[name] += row["size"]
        sizes["uploads"] += row["uploaded"]
        sizes["revisions"] += row["history"]
        sizes["imports"] += row["pending"]
        count += 1
    try:
        free = disk_usage(path.parent).free
    except OSError:
        free = None
    return dict(sizes=sizes, count=count, total=sum(sizes.values()), free=free,
                revision=ctx.revision, measured=now())
