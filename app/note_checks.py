"""Compare account headlines with older notes, bounded per viewer and week.

The queue stores only identities and versions. Delivery and confirmation both
recompute from the current, visible records. No suggestion is agent knowledge.
"""

from typing import Literal

from . import headlines
from .actions import Target, action
from .brain import can_manage
from .store import require, uid, unpack, valid

WEEK = 7 * 86400_000
LIMIT = 3


def collect(entries):
    sources = {o["id"]: o for o in entries if o["kind"] == "source" and o["enabled"]}
    people, memory = {}, []
    for obj in entries:
        if obj["kind"] != "knowledge" or obj["state"] != "approved" or obj["room"]:
            continue
        src = sources.get(obj["source"])
        if not src or src["scope"] != obj["scope"] or src["agent"] != obj["agent"]:
            continue
        if obj["area"] == "Customers" and obj["slot"] == "Accounts":
            if obj["scope"] == "workspace" and not obj["agent"]:
                name = obj["title"].strip().casefold()
                people[name] = None if name in people else obj
        elif src["type"] in ("Memory", "Imported") and obj["area"] != "People":
            memory.append(obj)
    accounts, index = {}, {}
    for name, obj in people.items():
        if not obj or not name:
            continue
        fields = headlines.account_fields(obj["text"])
        if fields:
            accounts[obj["id"]] = obj
            index[name] = (obj["id"], fields)
    return memory, accounts, index


def compare(note, accounts, index):
    if not accounts:
        return None
    match = headlines.compare(note["text"], index)
    if match:
        account = accounts[match[0]]
        if account["updated"] > note["updated"]:
            return account, match[1]
    return None


def process(db, workspace, stamp):
    # Read only the record types used by this rule, once per changed workspace.
    entries = list(map(unpack, db.execute(
        "SELECT * FROM entries WHERE workspace=? AND kind IN ('source','knowledge') AND scope!='room' "
        "AND (kind='source' OR json_extract(data,'$.state')='approved') ORDER BY updated DESC", (workspace,))))
    memory, accounts, index = collect(entries)
    if not accounts or not memory:
        return
    roles = dict(db.execute("SELECT address,role FROM members WHERE workspace=?", (workspace,)))
    managers = [user for user, role in roles.items() if role in ("owner", "admin")]
    counts = {}
    for row in db.execute("SELECT actor,count(*) AS n,min(opened) AS first FROM note_checks "
                          "WHERE workspace=? AND opened>? GROUP BY actor", (workspace, stamp - WEEK)):
        counts[row["actor"]] = [row["n"], row["first"]]
    changed = False
    resume = None
    for note in memory:
        match = compare(note, accounts, index)
        if not match:
            continue
        account, _ = match
        users = managers if note["scope"] == "workspace" else [note["owner"]]
        for user in users:
            if user not in roles:
                continue
            parts = (workspace, user, note["id"], note["version"], account["id"], account["version"])
            if db.execute("SELECT 1 FROM note_checks WHERE workspace=? AND actor=? AND note=? "
                          "AND note_version=? AND account=? AND account_version=?", parts).fetchone():
                continue
            budget = counts.setdefault(user, [0, stamp])
            if budget[0] >= LIMIT:
                deadline = budget[1] + WEEK
                resume = deadline if resume is None else min(resume, deadline)
                continue
            db.execute("INSERT INTO note_checks(id,workspace,actor,note,note_version,account,account_version,opened) "
                       "VALUES(?,?,?,?,?,?,?,?)", (uid(), *parts, stamp))
            budget[0] += 1
            changed = True
    if resume is not None:
        db.execute("INSERT INTO comparison_queue VALUES(?,?)", (workspace, resume))
    if changed:
        db.execute("UPDATE workspaces SET revision=revision+1 WHERE id=?", (workspace,))


def tick(db, stamp):
    row = db.execute("SELECT workspace FROM comparison_queue WHERE deadline<=? ORDER BY deadline,rowid LIMIT 1",
                     (stamp,)).fetchone()
    if not row:
        return
    db.execute("DELETE FROM comparison_queue WHERE workspace=?", (row[0],))
    db.execute("DELETE FROM note_checks WHERE workspace=? AND opened<=? AND (note IS NULL OR account IS NULL)",
               (row[0], stamp - WEEK))
    process(db, row[0], stamp)


def notices(ctx, entries):
    rows = ctx.many("SELECT c.* FROM note_checks c JOIN entries n ON n.id=c.note AND n.version=c.note_version "
                    "JOIN entries a ON a.id=c.account AND a.version=c.account_version "
                    "WHERE c.workspace=? AND actor=? AND decision IS NULL ORDER BY c.opened DESC", ctx.wid, ctx.actor)
    if not rows:
        return []
    memory, accounts, index = collect(entries)
    notes = {k["id"]: k for k in memory}
    lead = next((a["id"] for a in entries if a["kind"] == "agent" and a["lead"] and a["owner"] == ctx.actor), "")
    suggestions = []
    for row in rows:
        note = notes.get(row["note"])
        if not note or not can_manage(ctx, note):
            continue
        pair = compare(note, accounts, index)
        if not pair or pair[0]["id"] != row["account"]:
            continue
        account, diff = pair
        suggestions.append(dict(id=row["id"], kind="noteCheck", owner=ctx.actor, workspace=ctx.wid,
                                created=row["opened"], updated=row["opened"], agent=note["agent"] or lead,
                                note=note["id"], account=account["id"], field=diff.field,
                                previous=diff.old, current=diff.new, sentence=diff.line,
                                corrected=diff.corrected if note["owner"] == ctx.actor else ""))
    return suggestions


class Decide(Target):
    choice: Literal["update", "discard"]


@action("note.decide", Decide)
def decide(ctx, p):
    record = ctx.one("SELECT * FROM note_checks WHERE id=? AND workspace=? AND actor=?", p.id, ctx.wid, ctx.actor)
    require(record, "This check is unavailable.", 404)
    require(not record["decision"], "This check has already been answered.", 409)
    item = ctx.get(record["note"], "knowledge", version=record["note_version"])
    require(can_manage(ctx, item))
    ctx.get(record["account"], "knowledge", version=record["account_version"])
    _, accounts, index = collect(ctx.all())
    match = compare(item, accounts, index)
    # A disabled source or a new duplicate account need not bump the note revision.
    require(match and match[0]["id"] == record["account"] and
            ctx.get(item["source"], "source")["enabled"], "The source changed. Reopen Needs you.", 409)
    if p.choice == "update":
        require(item["owner"] == ctx.actor, "Only the note creator can apply this suggestion.")
        before = item["text"]
        item["text"] = match[1].replace(before)
        valid(len(item["text"]) <= 250000, "This correction would exceed the note length limit.")
        if item["title"] == before.splitlines()[0][:90]:
            item["title"] = item["text"].splitlines()[0][:90]
        if item["inferred"]:
            item.update(state="pending", reviewed=0, reviewer="")
        ctx.save(item, history=True)
    db_choice = "updated" if p.choice == "update" else "discarded"
    ctx.db.execute("UPDATE note_checks SET decision=? WHERE id=?", (db_choice, p.id))
    ctx.touch()
    return item
