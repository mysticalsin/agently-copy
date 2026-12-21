"""Retire a trusted local identity without expanding any shared audience.

The review is an optimistic concurrency check. Authorization always comes from
the local host. No email or billing service is involved.
"""

import json
from collections import Counter

from pydantic import Field

from . import agents, schedules, workspaces
from .actions import Input
from .store import Context, now, payload, require, unpack, valid

# Invalid as a host address or invitation. Retained work can have an author
# without leaving an email or giving a new person rights to that work.
DELETED = "Deleted user"
REASON = "The creator deleted their account. Check the schedule before resuming."


class Confirmation(Input):
    email: str = Field(min_length=1)
    review: dict


def preview(db, actor):
    user = db.execute("SELECT revision,instance FROM accounts WHERE address=?", (actor,)).fetchone()
    rows = list(db.execute(
        "SELECT w.id,w.name,w.revision,m.role,(SELECT COUNT(*) FROM members WHERE workspace=w.id) AS people "
        "FROM workspaces w JOIN members m ON m.workspace=w.id AND m.address=? ORDER BY w.id", (actor,)))
    spaces, blocked = [], False
    for row in rows:
        action = "leave"
        if row["role"] == "owner":
            action = "delete" if row["people"] == 1 else "blocked"
            blocked |= action == "blocked"
        spaces.append(dict(**row, action=action))
    # A room is a private container even when shared. Count its contents
    # separately. Do not disclose names from a workspace the person already left.
    counts = Counter()
    for row in db.execute(
        "SELECT e.kind,e.scope,COUNT(*) AS total FROM entries e WHERE e.owner=? "
        "AND NOT EXISTS(SELECT 1 FROM members m WHERE m.address=e.owner AND m.workspace=e.workspace "
        "AND m.role='owner') GROUP BY e.kind,e.scope", (actor,)):
        key = ("schedules" if row["kind"] == "schedule" and row["scope"] != "private" else
               "rooms" if row["kind"] == "room" else row["scope"])
        counts[key] += row["total"]
    invitations = db.execute("SELECT COUNT(*) FROM invitations WHERE address=? OR inviter=?",
                             (actor, actor)).fetchone()[0]
    return dict(email=actor, revision=user["revision"], instance=user["instance"],
                spaces=spaces, blocked=blocked, counts=dict(counts), invitations=invitations)


def pass_rooms(ctx, owner):
    """Only a current participant may take over a room after the owner leaves."""
    for room in ctx.all("room"):
        if room["owner"] != ctx.actor:
            continue
        agents.stop_dependent(ctx, room["id"], "The room owner left the workspace.", True)
        from .room_tasks import retire
        retire(ctx, room, {ctx.actor})
        candidates = [a for a in room["members"] if ctx.member(a)]
        if not candidates:
            continue
        successor = owner if owner in candidates else candidates[0]
        room["members"] = [a for a in candidates if a != successor]
        ctx.db.execute("UPDATE entries SET owner=?, data=?, version=version+1, updated=? WHERE id=?",
                       (successor, payload(room), now(), room["id"]))


def pass_schedules(db, actor):
    """Move only already-shared schedules. Never pass on private run history."""
    items = list(db.execute("SELECT * FROM entries WHERE owner=? AND kind='schedule' AND scope!='private'",
                            (actor,)))
    for item in map(unpack, items):
        wid = item["workspace"]
        owner = db.execute("SELECT address FROM members WHERE workspace=? AND role='owner'", (wid,)).fetchone()[0]
        if item["scope"] == "room":
            room = db.execute("SELECT owner FROM entries WHERE id=? AND workspace=? AND kind='room'",
                              (item["room"], wid)).fetchone()
            if not room or room[0] == actor:
                continue  # This room is private and is being removed.
            # A workspace owner outside the room must not learn its schedule.
            owner = room[0]
        ctx = Context(db, wid, owner)
        if item["scope"] == "workspace":
            # A shared summary never includes the original private agent,
            # thread, rules or history. Rebind the summary to the new lead.
            fields = schedules.present(ctx, item)
            original = schedules.Schedule.model_fields
            safe = {k: v for k, v in fields.items() if k in original and k not in ("id", "version")}
            lead = agents.lead(ctx)
            safe.update(agent=lead["id"], room="", notify=False, ask=True, enabled=False)
            data = schedules.Schedule(**safe).model_dump(exclude={"id", "version", "roomVersion"})
            data.update(thread=agents.main(ctx, lead)["id"], next=fields.get("next", 0))
        else:
            data = item
        data.update(enabled=False, notify=False, ask=True, reason=REASON, last="", skipped=0)
        db.execute("DELETE FROM schedule_gaps WHERE schedule=?", (item["id"],))
        db.execute("DELETE FROM revisions WHERE entry=?", (item["id"],))
        db.execute("UPDATE entries SET owner=?,data=?,version=version+1,updated=? WHERE id=?",
                   (owner, payload(data), now(), item["id"]))
        ctx.touch()


def charts(db, actor):
    for row in db.execute("SELECT workspace,month,chart FROM organization").fetchall():
        chart = json.loads(row["chart"])
        members = chart["members"]
        people = [m for m in members if m["address"] != actor]
        for member in people:
            if member.get("manager") == actor:
                member["manager"] = None
        retained = []
        for agent in chart["agents"]:
            if agent["owner"] == actor:
                if agent["scope"] != "workspace":
                    continue
                agent["owner"] = DELETED
            if agent.get("reports") == actor:
                agent["reports"] = None
            retained.append(agent)
        updated = json.dumps(dict(members=people, agents=retained))
        if updated != row["chart"]:
            db.execute("UPDATE organization SET chart=? WHERE workspace=? AND month=?",
                       (updated, row["workspace"], row["month"]))
            db.execute("UPDATE workspaces SET revision=revision+1 WHERE id=?", (row["workspace"],))


def clean(data, actor):
    """Redact structured attribution only. A person's authored text stays intact."""
    for key in ("reviewer", "roomApprover", "pausedBy", "transcriber", "assignee"):
        if data.get(key) == actor:
            data[key] = DELETED
    if "assignee" in data and "events" in data:
        data["events"] = [{key: DELETED if key in ("by", "assignee") and value == actor else value
                           for key, value in event.items()} for event in data["events"]]
    if data.get("reports") == actor:
        data["reports"] = ""
    for key in ("people", "members"):
        if isinstance(data.get(key), list):
            data[key] = [a for a in data[key] if a != actor]
    return data


def anonymize(db, actor):
    # Shared versions may predate sharing. Retain only the current shared
    # version of a departing person's own work.
    db.execute("DELETE FROM revisions WHERE entry IN (SELECT id FROM entries WHERE owner=?)", (actor,))
    db.execute("UPDATE revisions SET actor=? WHERE actor=?", (DELETED, actor))
    needle = json.dumps(actor, ensure_ascii=False)[1:-1]
    for row in db.execute("SELECT entry,version,data FROM revisions WHERE instr(data,?)", (needle,)).fetchall():
        edited = clean(json.loads(row["data"]), actor)
        db.execute("UPDATE revisions SET data=? WHERE entry=? AND version=?",
                   (json.dumps(edited, ensure_ascii=False), row["entry"], row["version"]))
    db.execute("INSERT OR IGNORE INTO accounts(address,name) VALUES(?,?)", (DELETED, DELETED))
    changed = set()
    for row in db.execute("SELECT * FROM entries WHERE owner=? OR instr(data,?)", (actor, needle)).fetchall():
        data = json.loads(row["data"])
        owner = DELETED if row["owner"] == actor else row["owner"]
        new = clean(data.copy(), actor)
        if owner == row["owner"] and data == new:
            continue
        if owner == DELETED and row["kind"] == "artifact":
            if row["scope"] == "workspace":
                new.pop("lastEdit", None)
                new.pop("sharingChanged", None)
                for key in ("job", "thread", "maker", "agent"):
                    if new.get(key) and not db.execute(
                        "SELECT 1 FROM entries WHERE id=? AND scope='workspace'", (new[key],)
                    ).fetchone():
                        new[key] = ""
        db.execute("UPDATE entries SET owner=?,data=?,version=version+1 WHERE id=?",
                   (owner, json.dumps(new, ensure_ascii=False), row["id"]))
        changed.add(row["workspace"])
    db.executemany("UPDATE workspaces SET revision=revision+1 WHERE id=?", [(wid,) for wid in changed])


def remove(db, actor, p):
    valid(p.email == actor, "Type your local account email exactly.")
    current = preview(db, actor)
    require(current == p.review, "The account changed. Review deletion again.", 409)
    require(not current["blocked"], "Transfer ownership or delete the listed workspaces first.", 409)
    for space in current["spaces"]:
        wid = space["id"]
        if space["action"] == "delete":
            db.execute("DELETE FROM workspaces WHERE id=?", (wid,))
            continue
        owner = db.execute("SELECT address FROM members WHERE workspace=? AND role='owner'", (wid,)).fetchone()[0]
        pass_rooms(Context(db, wid, actor), owner)
        workspaces.remove_member(Context(db, wid, owner), workspaces.Person(address=actor))
    db.execute("UPDATE workspaces SET revision=revision+1 WHERE id IN "
               "(SELECT workspace FROM invitations WHERE address=? OR inviter=?)", (actor, actor))
    db.execute("DELETE FROM invitations WHERE address=? OR inviter=?", (actor, actor))
    db.execute("DELETE FROM submissions WHERE actor=?", (actor,))
    db.execute("DELETE FROM entries WHERE scope='room' AND json_extract(data,'$.room') IN "
               "(SELECT id FROM entries WHERE owner=? AND kind='room')", (actor,))
    db.execute("DELETE FROM entries WHERE owner=? AND scope='private'", (actor,))
    pass_schedules(db, actor)
    charts(db, actor)
    anonymize(db, actor)
    db.execute("DELETE FROM accounts WHERE address=?", (actor,))
    return dict(deleted=True)
