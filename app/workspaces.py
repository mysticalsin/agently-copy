"""Account and membership changes. Identities are supplied by the trusted host."""

import json
import re
from typing import Literal

from pydantic import Field

from .actions import Input, Edit, action
from .store import Context, now, uid, require, valid, stale


def address(value):
    value = value.lower().strip()
    valid(re.fullmatch(r"[^\s@]{1,80}@[^\s@.]{1,80}(?:\.[^\s@.]{1,50})+", value),
          "Enter a valid email address.")
    return value


def introduce(db, actor):
    """No passwords, access codes, OAuth tokens or provider grants are minted here."""
    db.execute("INSERT OR IGNORE INTO accounts(address,name) VALUES(?,?)",
               (actor, "You" if actor == "local@example.invalid" else actor.split("@")[0]))


def session(db, actor):
    user = dict(db.execute("SELECT * FROM accounts WHERE address=?", (actor,)).fetchone())
    user["prefs"] = json.loads(user["prefs"])
    workspaces = db.execute(
        "SELECT w.id,w.name,m.role,w.revision FROM members m JOIN workspaces w ON m.workspace=w.id "
        "WHERE m.address=? ORDER BY w.created", (actor,))
    invites = db.execute(
        "SELECT w.id,w.name,i.role,i.created,i.inviter FROM invitations i JOIN workspaces w "
        "ON w.id=i.workspace WHERE i.address=?", (actor,))
    return dict(user=user, workspaces=list(map(dict, workspaces)), invitations=list(map(dict, invites)))


def create_workspace(db, actor, name):
    valid(1 <= len(name.strip()) <= 80, "Choose a workspace name of up to 80 characters.")
    key = uid()
    db.execute("INSERT INTO workspaces(id,name,created) VALUES(?,?,?)", (key, name.strip(), now()))
    db.execute("INSERT INTO members(workspace,address,role) VALUES(?,?,'owner')", (key, actor))
    from .agents import lead
    lead(Context(db, key, actor))
    return key


def answer_invite(db, actor, key, accept):
    row = db.execute("SELECT role FROM invitations WHERE workspace=? AND address=?", (key, actor)).fetchone()
    require(row, "No pending invitation for this account.", 404)
    db.execute("DELETE FROM invitations WHERE workspace=? AND address=?", (key, actor))
    db.execute("UPDATE workspaces SET revision=revision+1 WHERE id=?", (key,))
    if accept:
        db.execute("INSERT INTO members(workspace,address,role) VALUES(?,?,?)", (key, actor, row["role"]))
        from .agents import lead
        lead(Context(db, key, actor))


class Rename(Input):
    name: str = Field(min_length=1, max_length=80)
    previous: str


@action("workspace.rename", Rename)
def rename(ctx, p):
    require(ctx.admin)
    if p.previous != ctx.name:
        stale()
    ctx.db.execute("UPDATE workspaces SET name=? WHERE id=?", (p.name, ctx.wid))
    ctx.touch()


class Person(Input):
    address: str


class Invite(Person):
    role: Literal["member", "admin"] = "member"


@action("people.invite", Invite)
def invite(ctx, p):
    require(ctx.admin and (ctx.role == "owner" or p.role == "member"))
    dest = address(p.address)
    valid(not ctx.member(dest), "This person is already a member.")
    existing = ctx.one("SELECT * FROM invitations WHERE workspace=? AND address=?", ctx.wid, dest)
    require(not existing or ctx.role == "owner" or existing["role"] == "member")
    ctx.db.execute("INSERT OR REPLACE INTO invitations VALUES(?,?,?,?,?)",
                   (ctx.wid, dest, p.role, now(), ctx.actor))
    ctx.touch()


@action("people.revoke", Person)
def revoke(ctx, p):
    row = ctx.one("SELECT * FROM invitations WHERE workspace=? AND address=?", ctx.wid, p.address)
    require(row and ctx.admin and (ctx.role == "owner" or row["role"] == "member"))
    ctx.db.execute("DELETE FROM invitations WHERE workspace=? AND address=?", (ctx.wid, p.address))
    ctx.touch()


class Role(Person):
    role: Literal["member", "admin", "owner"]


@action("people.role", Role)
def change_role(ctx, p):
    require(ctx.role == "owner" and ctx.actor != p.address and ctx.member(p.address))
    if p.role == "member":
        from .updates import cancel_audits
        cancel_audits(ctx, p.address)
        from .sites import cancel
        for website in ctx.all("website"):
            if website["scope"] == "workspace" and website["owner"] == p.address:
                cancel(website, "The creator is no longer a workspace manager.")
                ctx.save(website)
    if p.role == "owner":
        ctx.db.execute("UPDATE members SET role='admin' WHERE workspace=? AND address=?", (ctx.wid, ctx.actor))
    ctx.db.execute("UPDATE members SET role=? WHERE workspace=? AND address=?", (p.role, ctx.wid, p.address))
    ctx.touch()


class Reporting(Person):
    manager: str | None = None


@action("people.report", Reporting)
def report(ctx, p):
    require(ctx.admin and ctx.member(p.address))
    at, seen = p.manager, {p.address}
    while at:
        row = ctx.member(at)
        valid(row, "Choose a workspace member.")
        valid(at not in seen, "A reporting line can’t form a circle.")
        seen.add(at)
        at = row["manager"]
    ctx.db.execute("UPDATE members SET manager=? WHERE workspace=? AND address=?",
                   (p.manager or None, ctx.wid, p.address))
    ctx.touch()


@action("people.remove", Person)
def remove_member(ctx, p):
    row = ctx.member(p.address)
    require(row and row["role"] != "owner" and
            (ctx.role == "owner" or (ctx.admin and row["role"] == "member")))
    from .jobs import interrupt
    from .updates import cancel_audits
    cancel_audits(ctx, p.address)
    # Remove room access and pending decisions before removing membership. Also
    # covers rooms and private jobs the removing administrator cannot normally see.
    departing = Context(ctx.db, ctx.wid, p.address)
    for obj in departing.all():
        if obj["owner"] == p.address:
            if obj["kind"] in {"discovery", "welcome"}:
                departing.remove(obj)
            if obj["kind"] == "job":
                interrupt(departing, departing.get(obj["id"]), "Membership ended.")
            if obj["kind"] == "import" and obj["status"] in ("queued", "paused", "failed"):
                from .imports import control, Control
                control(departing, Control(id=obj["id"], operation="cancel"))
            if obj["kind"] == "folder":
                from .folders import pause
                pause(obj)
                obj.update(schedule="", triggerChoice={})
                departing.save(obj)
            if obj["kind"] == "website":
                from .sites import cancel
                cancel(obj, "Membership ended.")
                departing.save(obj)
            if obj["kind"] == "source" and obj.get("webDue"):
                obj.update(cadence="By hand", webDue=0)
                departing.save(obj)
            if obj["kind"] == "schedule":
                obj["enabled"] = False
                departing.save(obj)
    from .agents import stop_dependent
    from .room_tasks import retire
    for room in departing.all("room"):
        if p.address in room["members"]:
            stop_dependent(departing, room["id"], "A member left the workspace.", True)
            retire(departing, room, {p.address})
            room["members"].remove(p.address)
            departing.save(room)
        elif room["owner"] == p.address:
            retire(departing, room, {p.address, *room["members"]})
            if not room["shared"]:
                continue
            stop_dependent(departing, room["id"], "The owner left the workspace.", True)
            room["members"] = []
            room["shared"] = False
            departing.save(room)
    for item in ctx.all("group"):
        if p.address in item["people"]:
            item["people"].remove(p.address)
            ctx.save(item)
    ctx.db.execute("UPDATE entries SET data=json_remove(data,'$.reports'), version=version+1 "
                   "WHERE kind='agent' AND workspace=? AND json_extract(data,'$.reports')=?",
                   (ctx.wid, p.address))
    ctx.db.execute("UPDATE members SET manager=? WHERE workspace=? AND manager=?",
                   (row["manager"], ctx.wid, p.address))
    ctx.db.execute("DELETE FROM members WHERE workspace=? AND address=?", (ctx.wid, p.address))
    ctx.touch()


class Group(Input):
    id: str | None = None
    version: int = 0
    name: str = Field(min_length=1, max_length=80)
    people: list[str] = Field(default_factory=list, max_length=500)


@action("group.save", Group)
def save_group(ctx, p):
    require(ctx.admin)
    valid(all(ctx.member(x) for x in p.people), "Select members of this workspace.")
    data = dict(name=p.name, people=list(dict.fromkeys(p.people)))
    if p.id:
        group = ctx.get(p.id, "group", version=p.version)
        group.update(data)
        ctx.save(group)
        return group
    return ctx.create("group", data, "workspace")


@action("group.delete", Edit)
def delete_group(ctx, p):
    require(ctx.admin)
    ctx.remove(ctx.get(p.id, "group", version=p.version))


class Delete(Input):
    name: str
    revision: int


@action("workspace.delete", Delete)
def delete(ctx, p):
    require(ctx.role == "owner")
    valid(ctx.name == p.name, "Enter the full workspace name to confirm.")
    if ctx.revision != p.revision:
        stale()
    ctx.db.execute("DELETE FROM workspaces WHERE id=?", (ctx.wid,))
