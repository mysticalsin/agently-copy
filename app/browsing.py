"""Bounded public reading for a chat. The worker performs one GET at a time.

Agents can only read user-specified pages on one enabled origin. Page text is
untrusted data. It never supplies another operation, address or access rule.
"""

import re
from typing import Literal

from pydantic import Field

from . import jobs, site_policy, web
from .actions import Edit, action
from .store import Context, now, require, stale, valid

MAX_PAGES = 6


def _target(ctx, job):
    thread, room, agent, _ = jobs.validate_job(ctx, job)
    require(ctx.config.get("site_user") == ctx.actor,
            "Only the operator of this local reader can start a browser run.")
    require(bool(ctx.config.get("sites")), "No public websites are enabled on this local server.")
    valid(not (job["skill"] or job["schedule"] or job["handoff"] or job["attachments"]
               or job.get("parentJob") or job["delegatedBy"]),
          "Ask directly in chat without a schedule, delegate, skill or attachment.")
    if room:
        require(room["owner"] == ctx.actor and room["lead"] == agent["id"],
                "Ask the lead in a room you own.")
    else:
        require(agent["owner"] == ctx.actor and agent["scope"] == "private",
                "Choose a private agent you own.")
    valid("Browser" in agent["tools"], "Enable Browser under What it can use in the agent editor.")
    return thread["target"]


def _address(ctx, url, origin):
    valid(web.checked_origin(ctx.config, url) == origin and site_policy.public_link(origin, url)
          and "|" not in url, "Choose public text pages from the same enabled site.")
    return url


def _check(ctx, job):
    target = _target(ctx, job)
    state = job["browser"]
    valid(state["target"] == target, "The active browser has changed.")
    return _address(ctx, state["urls"][len(state["pages"])], state["origin"])


def begin(ctx, job, arg):
    target = _target(ctx, job)
    addresses, _, topic = arg.partition("|")
    urls = addresses.split()
    valid(1 <= len(urls) <= MAX_PAGES and len(set(urls)) == len(urls) and len(topic.strip()) <= 160,
          "Use /browse with one to six different page addresses. Optionally add | and a short phrase.")
    origin = web.checked_origin(ctx.config, urls[0])
    for url in urls:
        _address(ctx, url, origin)
    busy = ctx.one("SELECT 1 FROM entries WHERE workspace=? AND kind='job' AND "
                   "json_extract(data,'$.status') IN ('queued','running','waiting') AND "
                   "json_extract(data,'$.browser.target')=?", ctx.wid, target)
    valid(not busy, "This browser already has a run. Finish it or hand it back first.")
    job.update(phase="browser", browser=dict(target=target, origin=origin, urls=urls,
               topic=topic.strip(), pages=[], due=0, delay=1000, blocked="", generation=0))
    jobs.step(job, f"Reading {len(urls)} public page(s) on {origin}", "Browser")
    return ctx.save(job)


def prepare(ctx, job):
    """Pin exactly one policy or public text read in this transaction."""
    state = job["browser"]
    if now() < state["due"]:
        return
    url = _check(ctx, job)
    if "allowed" not in state:
        kind = "policy"
        jobs.step(job, "Checking the site’s access rules", "Browser")
    else:
        if not state["allowed"][len(state["pages"])]:
            return _pause(ctx, job, "This site excludes this page from automated reading.")
        kind = "page"
        jobs.step(job, "Reading " + url, "Browser")
    return kind, url


def read(store, config, stop, row, token, request):
    """Recheck access and control after waiting for an executor slot."""
    kind, url = request
    with store.connect(False) as db:
        ctx = Context(db, row["workspace"], row["owner"], config)
        job = ctx.get(row["id"], "job", own=True)
        if job.get("claim") != token or _check(ctx, job) != url or stop.is_set():
            return
        addresses = job["browser"]["urls"]
    if kind == "policy":
        rules = site_policy.read(config, url)
        return dict(allowed=[rules.accepts(item) for item in addresses], delay=rules.delay)
    try:
        result = web.fetch(config, url)
    except web.SiteDenied as denied:
        return dict(blocked=denied.detail + " Sign-in is unavailable in this reader.")
    if not result["indexable"]:
        return dict(blocked="This site does not allow saving text from this page.")
    return result


def _pause(ctx, job, reason=""):
    state = job["browser"]
    state.update(blocked=reason, generation=state["generation"] + 1)
    job.update(status="waiting", wait="browser", question=reason or "You have control of the browser.")
    jobs.step(job, reason or "You took over the browser", "Browser")
    ctx.save(job)


def excerpt(text, phrase):
    line = " ".join(text.split())
    if not line:
        return "No readable text on this page."
    if phrase:
        match = re.search(re.escape(phrase), line, re.IGNORECASE)
        if not match:
            return "No match in the text read from this page."
        start = max(0, match.start() - 180)
    else:
        start = 0
    return ("…" if start else "") + line[start:start+620] + ("…" if len(line) > start + 620 else "")


def _done(ctx, job):
    state = job["browser"]
    pages = state["pages"]
    if len(pages) < len(state["urls"]):
        return ctx.save(job)
    # Keep provenance and the exact bounded excerpts in the receipt.
    count = sum("excerpt" in page for page in pages)
    topic = f" · {state['topic']}" if state["topic"] else ""
    lines = [f"Read {count} of {len(pages)} pages{topic}"]
    for n, page in enumerate(pages, 1):
        if "skipped" in page:
            lines.append(f"{n}. Left out {page['url']}\n{page['skipped']}")
        else:
            lines.append(f"{n}. {page['title'] or page['url']}\n{page['excerpt']}")
    return jobs.finish(ctx, job, "completed" if count else "failed", "\n\n".join(lines))


def received(ctx, job, result):
    url = _check(ctx, job)
    valid(result, "The public read was interrupted. Review and retry.")
    state = job["browser"]
    job.pop("claim", None)
    if "allowed" in result:
        state.update(**result, due=now() + result["delay"])
        jobs.step(job, "Site rules checked", "Browser")
        return ctx.save(job)
    state["due"] = now() + state["delay"]
    if result.get("blocked"):
        return _pause(ctx, job, result["blocked"])
    valid(result["url"] == url, "The page address changed.")
    state["pages"].append(dict(url=url, title=result["title"], duration=result["duration"],
                               truncated=result["truncated"], at=now(),
                               excerpt=excerpt(result["text"], state["topic"])))
    jobs.step(job, f"Read page {len(state['pages'])} of {len(state['urls'])}", "Browser")
    return _done(ctx, job)


class Control(Edit):
    command: Literal["take", "resume", "skip", "replace"]
    generation: int = Field(ge=0)
    url: str = Field("", max_length=2048)


@action("browser.control", Control)
def control(ctx, p):
    job = ctx.get(p.id, "job", own=True)
    state = job.get("browser")
    valid(state and job["phase"] == "browser", "This browser is no longer in use.")
    valid(bool(p.url) == (p.command == "replace"), "Only Continue here takes a new address.")
    # An in-flight page may have advanced since the last poll. A Take over
    # remains valid only in the same uninterrupted interval of agent control.
    if state["generation"] != p.generation or p.version > job["version"]:
        stale()
    if p.command == "take":
        valid(job["status"] == "running", "The agent is no longer using this browser.")
        if job.pop("claim", None):
            state["due"] = now() + state["delay"]
            jobs.step(job, "Discarding any reply already on its way", "Browser")
        _pause(ctx, job)
        return job
    if p.version != job["version"]:
        stale()
    valid(job["status"] == "waiting" and job["wait"] == "browser", "You do not have control.")
    url = _check(ctx, job)
    if p.command == "replace":
        _address(ctx, p.url, state["origin"])
        valid(p.url not in state["urls"], "Choose a different page on this site.")
        state["urls"][len(state["pages"])] = p.url
        jobs.step(job, f"Changed {url} to {p.url}", "Browser")
    elif p.command == "skip":
        state["pages"].append(dict(url=url, skipped=state["blocked"] or "Skipped at your request.", at=now()))
        jobs.step(job, "Left out " + url, "Browser")
    else:
        valid(not state["blocked"], "Skip this page or choose a different public page.")
    state.pop("allowed", None)
    state.update(blocked="", generation=state["generation"] + 1)
    job.update(wait="", question="", status="queued")
    jobs.step(job, "You handed the browser back", "Browser")
    return _done(ctx, job)
