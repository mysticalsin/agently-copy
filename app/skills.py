"""Workspace skill switches, assignment, revision checks and simple local reports."""

import re

from . import revenue

from .actions import Input, action
from .catalog import SKILLS
from .store import require, stale, valid


def activation(ctx, key):
    return next((item for item in ctx.all("activation") if item["key"] == key), None)


def resolve(ctx, key):
    if key in SKILLS:
        return dict(name=key, instructions=SKILLS[key], scope="workspace", version=1)
    return ctx.get(key, "skill")


def check_active(ctx, key):
    spec = resolve(ctx, key)
    switch = activation(ctx, key)
    valid(switch and switch["enabled"], "Turn on this skill in Marketplace first.")
    return spec, switch


class Toggle(Input):
    key: str
    enabled: bool
    previous: bool


@action("skill.set", Toggle)
def toggle(ctx, p):
    spec = resolve(ctx, p.key)
    require(ctx.admin if spec["scope"] == "workspace" else spec["owner"] == ctx.actor)
    current = activation(ctx, p.key)
    if p.previous != bool(current and current["enabled"]):
        stale()
    if p.enabled == p.previous:
        return current
    if p.enabled:
        count = ctx.one("SELECT count(*) FROM entries WHERE workspace=? AND kind='activation' "
                        "AND json_extract(data,'$.enabled')=1", ctx.wid)[0]
        valid(count < 25, "Up to 25 skills can be on. Turn another skill off first.")
    if current:
        current["enabled"] = p.enabled
        return ctx.save(current)
    return ctx.create("activation", dict(key=p.key, enabled=p.enabled), spec["scope"])


def slug(name):
    return re.sub(r"[^\w]+", "-", name.lower()).strip("-")


def directed(prompt, agent):
    return re.sub("^@" + re.escape(agent["name"]) + r"[:,\s]*", "", prompt, flags=re.I).strip()


def select(ctx, agent, prompt, selected, model, *, room):
    """Route explicit choices and one documented read-only local question."""
    prompt = directed(prompt, agent)
    if not selected and prompt.startswith("/"):
        command = prompt.split()[0][1:].lower()
        # A same-named instruction skill must not send a local brief to a model.
        # An explicit choice in Use a skill still selects that skill.
        if command == "meeting-prep":
            # A worker rejection would be too late. The first prompt in a
            # room can become its goal when the job is saved.
            valid(not room, "Use a private chat with the Meeting prep specialist.")
            return "", {}
        matches = [key for key in agent["skills"] if slug(resolve(ctx, key)["name"]) == command]
        valid(len(matches) <= 1, "Choose one of the matching skills from the + menu.")
        selected = next(iter(matches), "")
    if (not selected and model == "Local tools" and "Revenue report" in agent["skills"]
            and revenue.QUESTION.fullmatch(prompt)):
        selected = "Revenue report"
    if not selected:
        return "", {}
    valid(selected in agent["skills"], "Turn on this skill for the agent before using it.")
    spec, switch = check_active(ctx, selected)
    return selected, dict(name=spec["name"], version=spec["version"], activation=switch["id"],
                          activationVersion=switch["version"])


def validate(ctx, job):
    key = job["skill"]
    if not key:
        return
    spec, switch = check_active(ctx, key)
    pinned = job.get("skillRevision", {})
    valid(pinned.get("activation") == switch["id"] and pinned.get("activationVersion") == switch["version"]
          and pinned.get("version") == spec["version"],
          "This skill changed. Review the instructions before trying again.")
