"""Per-member, monotonic read markers for replies in main conversations."""

from pydantic import Field

from . import settings
from .actions import Edit, Input, action
from .store import valid


class Seen(Input):
    replies: list[Edit] = Field(min_length=1, max_length=12)


@action("dock.read", Seen)
def seen(ctx, p):
    # A stale tab may mark its visible reply, never a newer version of it or
    # a different person's thread. Merge markers under the writer transaction.
    read = dict(ctx.prefs.get("read", {}))
    changed = False
    for entry in p.replies:
        job = ctx.get(entry.id, "job", own=True)
        thread = ctx.get(job["thread"], "thread", own=True)
        valid(thread["type"] == "main" and not thread["room"] and not job.get("parentJob"),
              "Open a personal main conversation.")
        if job["version"] != entry.version:
            continue
        valid(job["ended"] or job["status"] == "waiting", "There is no reply yet.")
        if read.get(thread["id"], 0) < job["updated"]:
            read[thread["id"]] = job["updated"]
            changed = True
    if changed:
        read = dict(sorted(read.items(), key=lambda pair: pair[1])[-1000:])
        settings.update(ctx, settings.Update(group="member", values={"read": read}))
    return dict(changed=changed)
