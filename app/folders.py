"""Personal Brain folders and optional schedule triggers. No filesystem writes."""

from typing import Literal

from fastapi import HTTPException
from pydantic import Field, StrictBool

from . import folder_io as disk, schedules
from .actions import Edit, Input, action
from .store import require, valid

MINUTE = 60_000


class Label(Input):
    name: str = Field(min_length=1, max_length=64)


class Selection(Input):
    rules: dict[str, StrictBool] = Field(min_length=1, max_length=disk.MAX_ITEMS + 1)


class Connect(Label, Selection):
    binding: str = Field(min_length=3, max_length=80)


class Choose(Edit, Selection):
    pass


class Control(Edit):
    mode: Literal["sync", "pause", "resume", "disconnect"]


class Trigger(Edit):
    schedule: str = Field("", max_length=64)
    scheduleVersion: int = Field(default=0, ge=0)


def check_rules(rules):
    valid(any(rules.values()), "Choose a file or folder.")
    for key in rules:
        if key == "/":
            continue
        parts = key.removesuffix("/").split("/")
        valid(len(key) <= 1000 and all(p and not disk.hidden(p) for p in parts), "Check the selected files.")


def connected(ctx, p):
    return ctx.get(p.id, "folder", own=True, version=p.version)


@action("folder.connect", Connect)
def connect(ctx, p):
    check_rules(p.rules)
    path = disk.location(ctx, p.name)
    require(disk.binding(path) == p.binding, disk.UNAVAILABLE, 409)
    valid(not any(f["name"] == p.name or f["binding"] == p.binding for f in ctx.all("folder")),
          "This folder is already connected.")
    return ctx.create("folder", dict(name=p.name, rules=p.rules, binding=p.binding,
                                     status="Syncing", next=0, paused=False, checked=0,
                                     manifest={}, skipped={}, omitted=0, issue="", initial=True,
                                     schedule="", triggerChoice={}, triggerDue=0, triggerAt=0,
                                     triggerStatus="", lastRun="", changes=0))


@action("folder.choose", Choose)
def choose(ctx, p):
    check_rules(p.rules)
    folder = connected(ctx, p)
    path = disk.location(ctx, folder["name"])
    require(disk.binding(path) == folder["binding"], disk.UNAVAILABLE, 409)
    folder.update(rules=p.rules, initial=True, triggerDue=0, control=folder.get("control", 0)+1)
    if not folder["paused"]:
        folder.update(status="Syncing", next=0)
    return ctx.save(folder)


def pause(folder):
    folder.update(paused=True, status="Paused", next=0, triggerDue=0, control=folder.get("control", 0)+1)


@action("folder.control", Control)
def control(ctx, p):
    folder = connected(ctx, p)
    if p.mode == "disconnect":
        for target in folder["manifest"].values():
            # Leave copies private. No future updates and no write permission.
            for kind in ("source", "artifact"):
                entry = ctx.get(target[kind], kind, own=True)
                entry.pop("folderId", None)
                ctx.save(entry)
        return ctx.remove(folder)
    if p.mode == "pause":
        pause(folder)
    else:
        disk.location(ctx, folder["name"])
        valid(p.mode == "resume" or not folder["paused"], "Resume this folder first.")
        folder.update(paused=False, status="Syncing", next=0, issue="")
    return ctx.save(folder)


def forget(ctx, source):
    """Deleting one Brain copy opts this file out of subsequent passes."""
    if not source.get("folderId"):
        return
    folder = ctx.get(source["folderId"], "folder", own=True)
    relative = source["relative"]
    entry = folder["manifest"].get(relative)
    valid(entry and entry["source"] == source["id"], "Open the latest version of this file.")
    folder["control"] = folder.get("control", 0) + 1
    folder["rules"][relative] = False
    del folder["manifest"][relative]
    ctx.save(folder)
    file = ctx.get(entry["artifact"], "artifact", own=True)
    file.pop("folderId", None)
    ctx.save(file)


def choice(schedule):
    valid(schedule["enabled"] and schedule["scope"] == "private" and not schedule["room"],
          "Choose one of your active private schedules.")
    return {key: schedule.get(key) for key in ("agent", "prompt", "thread", "ask")}


@action("folder.trigger", Trigger)
def trigger(ctx, p):
    folder = connected(ctx, p)
    details = {}
    if p.schedule:
        disk.location(ctx, folder["name"])
        schedule = ctx.get(p.schedule, "schedule", own=True, version=p.scheduleVersion)
        details = choice(schedule)
        schedules.check_target(ctx, schedule)
    folder.update(schedule=p.schedule, triggerChoice=details, triggerDue=0, triggerStatus="")
    return ctx.save(folder)


def run_if_due(ctx, folder, stamp):
    """One automatic run per minute, with no path, name or bytes attached."""
    if not folder["schedule"] or not folder["triggerDue"] or folder["triggerDue"] > stamp:
        return
    folder["triggerDue"] = 0
    ctx.db.execute("SAVEPOINT file_change")
    try:
        item = ctx.get(folder["schedule"], "schedule", own=True)
        valid(choice(item) == folder["triggerChoice"], "Review the updated schedule first.")
        schedules.check_target(ctx, item)
        if schedules.active(ctx, item):
            folder["triggerStatus"] = "Skipped while another run was active."
            return
        job = schedules.submit(ctx, schedules.Send(thread=item["thread"], prompt=item["prompt"],
                                                   delegate=item["agent"]), schedule=item["id"])
        job["folderEvent"] = True
        schedules.mark_job(ctx, item, job, stamp, "Folder change")
        ctx.save(item)
        folder.update(triggerAt=stamp, lastRun=job["id"], triggerStatus="Started after a change.")
    except HTTPException:
        ctx.db.execute("ROLLBACK TO file_change")
        folder.update(schedule="", triggerChoice={}, triggerStatus="Schedule changed or unavailable. Choose it again.")
    finally:
        ctx.db.execute("RELEASE file_change")


def present(folder):
    data = folder.copy()
    data["manifest"] = {path: {k: r[k] for k in ("artifact", "source", "knowledge")}
                        for path, r in folder["manifest"].items()}
    data["saved"] = [{k: r[k] for k in ("job", "path")} for r in folder.get("saved", [])]
    data.pop("triggerChoice", None)
    return data
