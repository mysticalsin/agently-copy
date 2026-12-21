"""Validated personal, member-specific and administrator preferences."""

import json
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field

from .actions import Input, action
from .store import require, valid, stale


class Personal(Input):
    nickname: str = Field("", max_length=60)
    title: str = Field("", max_length=80)
    photo: str = Field("", max_length=300000)
    zone: str = "Automatic"
    look: Literal["Graphite", "Harbor", "Umber", "Dusk", "Light"] = "Graphite"
    accent: Literal["Default", "Iris", "Sky", "Lagoon", "Orchid", "Rose", "Steel"] = "Default"
    icon: Literal["Graphite", "Paper", "Harbor", "Umber", "Dusk", "Sage"] = "Graphite"
    tinted: bool = False
    scale: Literal[90, 100, 110, 125] = 100
    send: Literal["Enter", "Mod+Enter"] = "Enter"
    steps: bool = False
    links: Literal["Agently", "Your browser"] = "Agently"
    pause: int = Field(0, ge=0, le=9999999999999)
    quiet: Literal["Off", "22-08", "19-09", "Custom"] = "Off"
    quietStart: str = Field("22:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    quietEnd: str = Field("08:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    detailed: bool = False
    count: bool = True
    notify: Literal["Everything", "Needs you", "Nothing"] = "Needs you"
    finishSound: Literal["Off", "Soft", "Bright"] = "Soft"
    sentSound: bool = False
    notch: bool = False
    notchWidth: int = Field(100, ge=80, le=130)
    notchHeight: int = Field(100, ge=100, le=125)
    live: bool = True
    cards: bool = True
    rest: Literal["Agently", "Linus"] = "Agently"
    dock: bool = True
    edge: Literal["Left", "Right"] = "Right"
    dockSize: int = Field(100, ge=60, le=160)
    dockY: int = Field(50, ge=0, le=100)
    hideDock: bool = False
    strip: bool = True
    dots: bool = True
    transient: bool = True
    setup: bool = False
    quitWarning: bool = True


EFFORTS = Literal["Auto", "Low", "Medium", "High"]
PERMISSIONS = Literal["Read only", "Ask me first", "Just do it"]


class WorkspaceOptions(Input):
    parallel: int = Field(3, ge=1, le=3)
    effort: EFFORTS = "Auto"
    model: str = "Local tools"
    logo: str = Field("", max_length=300000)
    website: str = Field("", max_length=1024)


class Widget(Input):
    name: Literal["Needs you", "Working now", "Handled", "Site health", "Today", "Schedules", "Brain"]
    width: int = Field(ge=2, le=12)
    height: int = Field(ge=1, le=4)


DEFAULT_LAYOUT = [
    Widget(name=n, width=w, height=h) for n, w, h in (
        ("Needs you", 5, 2), ("Working now", 4, 2), ("Handled", 3, 1),
        ("Site health", 3, 1), ("Today", 12, 1), ("Schedules", 5, 1), ("Brain", 7, 1)
    )
]


class MemberPrefs(Input):
    layout: list[Widget] = Field(default_factory=lambda: DEFAULT_LAYOUT, max_length=7)
    pins: list[str] = Field(default_factory=list, max_length=40)
    notifyAgents: dict[str, Literal["Everything", "Needs you", "Nothing"]] = Field(default_factory=dict)
    browserWidth: int = Field(481, ge=280, le=1200)
    panelWidth: int = Field(381, ge=280, le=1200)
    listWidth: int = Field(248, ge=190, le=480)
    fileView: Literal["Grid", "List"] = "Grid"
    workingFiles: bool = False
    collapsed: bool = False
    read: dict[str, int] = Field(default_factory=dict, max_length=1000)
    dismissed: list[str] = Field(default_factory=list, max_length=200)


class Update(Input):
    group: Literal["personal", "member", "workspace"]
    values: dict
    previous: dict | None = None


def check_zone(zone):
    if zone != "Automatic":
        try:
            ZoneInfo(zone)
        except (ZoneInfoNotFoundError, ValueError):
            valid(False, "Choose an IANA time zone, such as Europe/London.")


def personal(ctx):
    row = ctx.one("SELECT * FROM accounts WHERE address=?", ctx.actor)
    return dict(name=row["name"], **Personal(**json.loads(row["prefs"])).model_dump())


@action("settings", Update)
def update(ctx, p):
    old = {"personal": personal(ctx), "member": MemberPrefs(**ctx.prefs).model_dump(),
           "workspace": WorkspaceOptions(**ctx.options).model_dump()}[p.group]
    if p.group == "workspace":
        require(ctx.admin)
    if p.previous is not None and any(old.get(k) != v for k, v in p.previous.items()):
        stale()
    data = {**old, **p.values}
    if p.group == "personal":
        name = data.pop("name")
        valid(isinstance(name, str) and 0 < len(name.strip()) <= 80, "Please enter a name.")
        prefs = Personal(**data)
        check_zone(prefs.zone)
        if prefs.photo:
            import re
            valid(re.fullmatch(r"data:image/(?:png|jpeg|webp);base64,[A-Za-z0-9+/=]+", prefs.photo),
                  "Choose a PNG, JPEG or WebP photo.")
        ctx.db.execute("UPDATE accounts SET name=?,prefs=?,revision=revision+1 WHERE address=?",
                       (name.strip(), prefs.model_dump_json(), ctx.actor))
        if old.get("name") != name.strip() or old.get("title") != prefs.title:
            # Profile labels are present on each workspace's People page.
            ctx.db.execute("UPDATE workspaces SET revision=revision+1 WHERE id<>? AND id IN "
                           "(SELECT workspace FROM members WHERE address=?)", (ctx.wid, ctx.actor))
    elif p.group == "workspace":
        opts = WorkspaceOptions(**data)
        valid(opts.model in ctx.config["models"], "Select an available model.")
        if opts.logo:
            import re
            valid(re.fullmatch(r"data:image/(?:png|jpeg|webp);base64,[A-Za-z0-9+/=]+", opts.logo),
                  "Choose a PNG, JPEG or WebP logo.")
        if opts.website != old.get("website"):
            from .updates import cancel_audits
            cancel_audits(ctx)
        if opts.website:
            from .web import validate_address
            validate_address(opts.website)
        ctx.db.execute("UPDATE workspaces SET options=? WHERE id=?", (opts.model_dump_json(), ctx.wid))
    else:
        prefs = MemberPrefs(**data)
        valid(len(set(w.name for w in prefs.layout)) == len(prefs.layout), "Each widget can appear once.")
        valid(len(set(prefs.pins)) == len(prefs.pins), "An agent can only be pinned once.")
        for agent in set(prefs.pins) - set(ctx.prefs.get("pins", [])):
            valid(not ctx.get(agent, "agent")["lead"], "Linus is always pinned.")
        ctx.db.execute("UPDATE members SET prefs=? WHERE workspace=? AND address=?",
                       (prefs.model_dump_json(), ctx.wid, ctx.actor))
    ctx.touch()
    return dict(previous={k: old[k] for k in p.values})
