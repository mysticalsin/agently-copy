"""Per-member Needs you order. Positions last a day. Relative source preference lasts until reset."""

import json

from pydantic import Field

from . import note_checks, room_tasks, todos
from .actions import Input, action
from .store import now, stale, valid

DAY = 86_400_000


def decisions(ctx, entries):
    owned = {i["id"] for i in entries if i["kind"] == "room" and i["owner"] == ctx.actor}
    for item in entries:
        if item["kind"] == "roomTask" and room_tasks.pending(item, ctx.actor):
            yield item
        if item["kind"] == "todo" and todos.ready(ctx, item):
            yield item
        if item["kind"] == "noteCheck" and item["owner"] == ctx.actor:
            yield item
        if item["kind"] == "workflowProposal" and item["room"] in owned and item["state"] == "pending":
            yield item
        if item["kind"] == "job" and item["status"] == "waiting" and not item.get("parentJob"):
            who = item.get("roomApprover") if item["wait"] == "room" else item["owner"]
            if who == ctx.actor:
                yield item


def source(item):
    return item.get("agent") or item.get("lead") or item["kind"]


def state(ctx):
    row = ctx.one("SELECT * FROM attention_order WHERE workspace=? AND actor=?", ctx.wid, ctx.actor)
    if not row:
        return dict(version=0, positions=[], weights={}, expires=0)
    return dict(version=row["version"], positions=json.loads(row["positions"]),
                weights=json.loads(row["weights"]), expires=row["expires"])


def order(ctx, entries, settings, stamp):
    weights = settings["weights"]
    positions = settings["positions"] if settings["expires"] > stamp else []
    rank = {key: n for n, key in enumerate(positions)}

    def priority(item):
        direct = item["kind"] != "todo" and not item.get("schedule") and item["created"] >= stamp - DAY
        return (rank.get(item["id"], len(rank)), not direct,
                -weights.get(source(item), 0), -item["updated"])

    return sorted(decisions(ctx, entries), key=priority)


def summary(ctx, entries):
    policy, stamp = state(ctx), now()
    pending = order(ctx, entries, policy, stamp)
    return dict(ids=[item["id"] for item in pending], version=policy["version"],
                expires=policy["expires"] if policy["expires"] > stamp else 0,
                learned=bool(policy["weights"]))


class View(Input):
    version: int = Field(ge=0)


class Move(View):
    id: str
    position: int = Field(ge=0)
    previous: list[str]


def save(ctx, policy):
    ctx.db.execute("INSERT INTO attention_order VALUES(?,?,?,?,?,?) "
                   "ON CONFLICT(workspace,actor) DO UPDATE SET version=excluded.version,"
                   "positions=excluded.positions,weights=excluded.weights,expires=excluded.expires",
                   (ctx.wid, ctx.actor, policy["version"] + 1, json.dumps(policy["positions"]),
                    json.dumps(policy["weights"]), policy["expires"]))
    ctx.touch()


@action("attention.move", Move)
def move(ctx, p):
    policy, stamp = state(ctx), now()
    entries = ctx.all()
    entries.extend(note_checks.notices(ctx, entries))
    ranked = order(ctx, entries, policy, stamp)
    ids = [item["id"] for item in ranked]
    if p.version != policy["version"] or p.previous != ids:
        stale()
    valid(p.id in ids and p.position < len(ids), "Choose a current decision and position.")
    index = ids.index(p.id)
    if index == p.position:
        return
    ids.insert(p.position, ids.pop(index))
    key = source(ranked[index])
    scores = policy["weights"]
    weight = scores.pop(key, 0) + (1 if p.position < index else -1)
    if weight:
        scores[key] = max(-3, min(3, weight))
    policy.update(positions=ids, weights=dict(list(scores.items())[-100:]), expires=stamp + DAY)
    save(ctx, policy)


@action("attention.reset", View)
def reset(ctx, p):
    policy = state(ctx)
    if p.version != policy["version"]:
        stale()
    policy.update(positions=[], weights={}, expires=0)
    save(ctx, policy)


def expire(db, stamp):
    todos.wake(db, stamp)
    room_tasks.due(db, stamp)
    rows = db.execute("SELECT workspace,actor FROM attention_order WHERE expires>0 AND expires<=?",
                      (stamp,)).fetchall()
    for wid, actor in rows:
        db.execute("UPDATE attention_order SET positions='[]', expires=0, version=version+1 "
                   "WHERE workspace=? AND actor=?", (wid, actor))
        db.execute("UPDATE workspaces SET revision=revision+1 WHERE id=?", (wid,))


def brief(ctx, job):
    """Summarize the current member's queue without copying other chat bodies."""
    entries = ctx.all()
    entries.extend(note_checks.notices(ctx, entries))
    pending = order(ctx, entries, state(ctx), now())
    job["inboxReport"] = True
    if not pending:
        return "Nothing needs you yet."
    labels = {
        "draft": "Email draft", "room": "Room access", "approval": "Approval", "question": "Question",
        "browser": "Browser",
    }
    lines = []
    for item in pending[:20]:
        if item["kind"] == "todo":
            label = "To-do" if item["type"] == "todo" else "A promise is past due"
            lines.append(label + " · " + item["title"])
        elif item["kind"] == "roomTask":
            lines.append("Room task · " + item["title"])
        elif item["kind"] == "job":
            lines.append(labels.get(item["wait"], "Review") + " · " + item["agentName"])
        else:
            lines.append("Check a note" if item["kind"] == "noteCheck" else "Review a workflow")
    return f"{len(pending)} waiting on you\n\n" + "\n".join(f"{n}. {label}" for n, label in enumerate(lines, 1))
