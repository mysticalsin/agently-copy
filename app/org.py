"""Monthly reporting lines. Historical reads respect both past and current access."""

import json
from datetime import datetime, timezone


def month_index():
    date = datetime.now(timezone.utc)
    return date.year * 12 + date.month - 1


def record(db):
    changes = list(db.execute("SELECT workspace FROM chart_changes"))
    if not changes:
        return
    db.execute("DELETE FROM chart_changes")
    period = month_index()
    for (wid,) in changes:
        members = [dict(row) for row in db.execute(
            "SELECT m.address,m.manager,m.role,a.name,json_extract(a.prefs,'$.title') AS title "
            "FROM members m JOIN accounts a ON m.address=a.address WHERE m.workspace=? ORDER BY m.rowid",
            (wid,))]
        if not members:
            continue
        agents = [dict(row) for row in db.execute(
            "SELECT id,owner,scope,kind,json_extract(data,'$.name') AS name,"
            "json_extract(data,'$.face') AS face,json_extract(data,'$.title') AS title,"
            "json_extract(data,'$.reports') AS reports FROM entries WHERE workspace=? "
            "AND kind IN ('agent','outside') AND COALESCE(json_extract(data,'$.archived'),0)=0 "
            "ORDER BY rowid", (wid,))]
        chart = json.dumps(dict(members=members, agents=agents))
        db.execute("INSERT OR REPLACE INTO organization VALUES(?,?,?)", (wid, period, chart))
        # Keep a carry-forward baseline if the team has not changed in a while.
        db.execute("DELETE FROM organization WHERE workspace=? AND month < "
                   "(SELECT MAX(month) FROM organization WHERE workspace=? AND month<=?)",
                   (wid, wid, period-11))
        db.execute("UPDATE workspaces SET revision=revision+1 WHERE id=?", (wid,))


def history(ctx):
    current = month_index()
    visible = {a["id"] for kind in ("agent", "outside") for a in ctx.all(kind)}
    changes = ctx.many("SELECT month,chart FROM organization WHERE workspace=? ORDER BY month", ctx.wid)
    timeline = []
    chart = None
    for month in range(current-11, current):
        while changes and changes[0]["month"] <= month:
            chart = json.loads(changes.pop(0)["chart"])
        if not chart or not any(m["address"] == ctx.actor for m in chart["members"]):
            continue
        allowed = [a for a in chart["agents"] if a["id"] in visible and
                   (a["scope"] == "workspace" or a["owner"] == ctx.actor)]
        timeline.append(dict(month=month, members=chart["members"], agents=allowed))
    return dict(month=current, past=timeline)
