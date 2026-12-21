"""Occurrence history. A gap can span many restarts, and unrelated causes stay separate."""

from .store import require


def skipped(ctx, item, cause, instants):
    if not instants:
        return
    recent = ctx.one("SELECT * FROM schedule_gaps WHERE schedule=? ORDER BY id DESC LIMIT 1", item["id"])
    # A job between two gaps breaks the group even when the same reason recurs.
    if recent and (recent["reason"], recent["preceding"]) == (cause, item["last"]):
        key = recent["id"]
        ctx.db.execute("UPDATE schedule_gaps SET last=?, count=count+? WHERE id=?",
                       (instants[-1], len(instants), key))
    else:
        cursor = ctx.db.execute(
            "INSERT INTO schedule_gaps(schedule,preceding,reason,first,last,count) VALUES(?,?,?,?,?,?)",
            (item["id"], item["last"], cause, instants[0], instants[-1], len(instants)))
        key = cursor.lastrowid
    ctx.db.executemany("INSERT INTO skipped_times VALUES(?,?)", ((key, stamp) for stamp in instants))
    item.update(reason=cause, skipped=item["skipped"] + len(instants))


def recent(ctx, item):
    return ctx.many("SELECT * FROM schedule_gaps WHERE schedule=? ORDER BY id DESC LIMIT 30", item["id"])


def page(ctx, schedule, key, before):
    item = ctx.get(schedule, "schedule")
    require(item["owner"] == ctx.actor or item["scope"] == "room")
    gap = ctx.one("SELECT * FROM schedule_gaps WHERE id=? AND schedule=?", key, schedule)
    require(gap, "This group isn’t available.", 404)
    rows = ctx.many("SELECT instant FROM skipped_times WHERE gap=? AND instant<? ORDER BY instant DESC LIMIT 101",
                    key, before or gap["last"] + 1)
    values = [row["instant"] for row in rows[:100]]
    return {"times": values, "before": values[-1] if len(rows) > 100 else 0}


def exported(ctx, item):
    groups = ctx.many("SELECT * FROM schedule_gaps WHERE schedule=? ORDER BY id", item["id"])
    for group in groups:
        group["times"] = [row["instant"] for row in ctx.many(
            "SELECT instant FROM skipped_times WHERE gap=? ORDER BY instant", group["id"])]
    return groups
