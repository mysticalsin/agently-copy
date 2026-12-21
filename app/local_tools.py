"""Private, operator-enabled local tool lists and single-use reviewed calls."""

from fastapi import HTTPException
from pydantic import Field

from . import jobs, tool_protocol
from .actions import Edit, Input, action
from .store import now, valid, require


class Connect(Input):
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=1, max_length=255)


def permit(ctx, url):
    tool_protocol.allowed(ctx.config, url)
    require(ctx.actor == ctx.config.get("tool_user"), "This local service belongs to a different operator.")


def catalog(store, workspace, actor, config, params):
    """No database lock spans discovery. Compare revisions again before publishing."""
    editing = isinstance(params, Edit)

    def check(db):
        from .store import Context
        ctx = Context(db, workspace, actor, config)
        if editing:
            server = ctx.get(params.id, "toolServer", own=True, version=params.version)
            url = server["url"]
        else:
            url = params.url
            current = ctx.all("toolServer")
            valid(len(current) < 12, "Disconnect a service before adding another.")
            valid(not any(s["url"] == url or s["name"].casefold() == params.name.casefold()
                          for s in current), "Choose a different name and address.")
            server = None
        permit(ctx, url)
        return ctx, server, url

    with store.connect(False) as db:
        _, _, url = check(db)
    failure = ""
    try:
        with tool_protocol.discovered(config, url) as (tools, _, _):
            specs = list(tools.values())
    except HTTPException as exc:
        if not editing:
            raise
        failure = exc.detail
        specs = []
    with store.connect(True) as db:
        ctx, server, _ = check(db)
        if server:
            invalidate(ctx, server)
            previous = server["tools"]
            # Never re-enable a changed or newly discovered tool by name alone.
            enabled = [s["name"] for s in specs if s in previous and s["name"] in server["enabled"]]
            server.update(tools=specs, enabled=enabled, failure=failure, checked=now())
            return ctx.save(server)
        return ctx.create("toolServer", dict(name=params.name, url=url, checked=now(),
                                             enabled=[], tools=specs, failure=""))


def invalidate(ctx, server):
    for job in ctx.all("job"):
        if job.get("toolCall", {}).get("id") == server["id"] and job["status"] in jobs.ACTIVE:
            jobs.interrupt(ctx, job, "The local service changed. Any request already sent may still finish.")


def current(ctx, p):
    server = ctx.get(p.id, "toolServer", own=True, version=p.version)
    permit(ctx, server["url"])
    valid(not server["failure"], "Refresh tools to check this connection first.")
    spec = next((s for s in server["tools"] if s["name"] == p.name), None)
    valid(spec and not spec["unavailable"], "Only supported read-only tools can be chosen.")
    return server, spec


class Toggle(Edit):
    name: str
    enabled: bool


@action("tool.switch", Toggle)
def switch(ctx, p):
    server, _ = current(ctx, p)
    enabled = server["enabled"]
    if (p.name in enabled) == p.enabled:
        return server
    if p.enabled:
        enabled.append(p.name)
    else:
        enabled.remove(p.name)
    invalidate(ctx, server)
    return ctx.save(server)


@action("tool.disconnect", Edit)
def disconnect(ctx, p):
    server = ctx.get(p.id, "toolServer", own=True, version=p.version)
    invalidate(ctx, server)
    ctx.remove(server)


class ToolCall(Edit):
    name: str
    thread: str
    arguments: dict = Field(default_factory=dict, max_length=18)


def check_call(ctx, p):
    server, spec = current(ctx, p)
    valid(p.name in server["enabled"], "Turn on this read tool in Connections first.")
    thread = ctx.get(p.thread, "thread", own=True)
    valid(thread["scope"] == "private" and thread["type"] != "page" and not thread["room"] and not thread["closed"],
          "Use your own open chat outside a room.")
    agent = ctx.get(thread["target"], "agent", own=True)
    valid(agent["permission"] != "Read only", "This agent cannot use a local server in Read only mode.")
    text = tool_protocol.validate_args(spec, p.arguments)
    return server, spec, text


def propose(ctx, p, retry=""):
    server, spec, text = check_call(ctx, p)
    label = f'{server["name"]} · {spec["name"]}'
    attempt = jobs.submit(ctx, jobs.Send(thread=p.thread, prompt=f"Use {label}"), retry=retry)
    # Enter review atomically. A model, schedule or typed command cannot
    # consent to a call, even when the agent uses Just do it.
    attempt.update(status="waiting", wait="approval", model="Local tools", toolCall=p.model_dump(),
                   question=f'Allow {spec["name"]} once?', proposal=dict(
                       tool="MCP", name=label, text=f'{server["url"]}\n{p.name}\n{text}'))
    jobs.step(attempt, "Only the listed arguments will leave this chat. Waiting for your approval.", "MCP")
    return ctx.save(attempt)


@action("tool.review", ToolCall)
def review(ctx, p):
    return propose(ctx, p)


def checked_request(ctx, job):
    valid(job["decision"] == "approved" and job["phase"] == "apply" and job["status"] == "running",
          "Review and approve the tool request first.")
    jobs.validate_job(ctx, job)
    p = ToolCall.model_validate(job["toolCall"])
    server, spec, _ = check_call(ctx, p)
    valid(job["thread"] == p.thread and not job["schedule"] and not job.get("parentJob"),
          "Use a private chat to review a tool request.")
    return dict(url=server["url"], name=p.name, spec=spec, arguments=p.arguments)
