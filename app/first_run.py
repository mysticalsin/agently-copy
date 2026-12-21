"""Complete personal onboarding and any explicitly chosen local work atomically."""

from pydantic import Field

from . import agents, settings, sites
from .actions import Edit, Input, action
from .catalog import APPS, SPECIALISTS
from .store import require, stale, valid, versioned


class Start(Input):
    model: str = Field("", max_length=240)
    linusVersion: int = Field(0, ge=0)
    website: str = Field("", max_length=1024)
    previousSite: str = Field("", max_length=1024)
    readSite: bool = False
    apps: list[str] = Field(default_factory=list, max_length=12)
    templates: list[str] = Field(default_factory=list, max_length=5)


def unique(labels, catalog, error):
    valid(len(labels) == len(set(labels)) and set(labels) <= {item["name"] for item in catalog}, error)


@action("setup.finish", Start)
def finish(ctx, p):
    # The flag lives on the person, while apps, chats and the website belong
    # only to the workspace in which the person completed setup.
    if settings.personal(ctx)["setup"]:
        stale()
    unique(p.apps, APPS, "Choose each listed app once.")
    unique(p.templates, SPECIALISTS, "Choose each listed agent once.")
    valid(p.website or not p.readSite, "Choose a public website first.")
    if p.website:
        require(ctx.admin, "Only an owner or admin can change the company website.")
        settings.update(ctx, settings.Update(group="workspace", values={"website": p.website},
                                             previous={"website": p.previousSite}))
    site = ""
    if p.readSite:
        # Queue one pass. The standard reader still enforces the explicit
        # origin allowlist and sends new content to review.
        site = sites.add(ctx, sites.Website(url=p.website, scope="workspace"))["id"]
    if p.model:
        valid(p.model in ctx.config["models"], "Select a configured model.")
        lead = agents.lead(ctx)
        versioned(lead, p.linusVersion)
        if p.model != lead["model"]:
            lead["model"] = p.model
            ctx.save(lead)

    active = [a for a in ctx.all("agent") if not a["archived"]]
    taken = {a["name"].casefold() for a in active}
    installed = {a.get("template") for a in active}
    hired = []
    for name in p.templates:
        valid(name not in installed and name.casefold() not in taken,
              f"{name} is already in this workspace. Leave it out of your selection.")
        item = agents.hire_catalog(ctx, agents.CatalogHire(template=name))
        if p.model and item["model"] != p.model:
            item["model"] = p.model
            ctx.save(item)
        hired.append(item["id"])
    if site or p.apps or hired:
        ctx.create("welcome", dict(site=site, apps=p.apps, agents=hired))
    settings.update(ctx, settings.Update(group="personal", values={"setup": True},
                                         previous={"setup": False}))
    return dict(agents=hired, site=site)


@action("setup.next", Edit)
def next_step(ctx, p):
    """Dismiss just the current card. Never change agent, site or app access."""
    plan = ctx.get(p.id, "welcome", own=True, version=p.version)
    if plan["site"]:
        plan["site"] = ""
    elif plan["agents"]:
        plan["agents"].pop(0)
    elif plan["apps"]:
        plan["apps"].pop(0)
    if not (plan["site"] or plan["agents"] or plan["apps"]):
        ctx.remove(plan)
    else:
        ctx.save(plan)
