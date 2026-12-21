"""Optional, allow-listed read-only public page import and site checks."""

from html.parser import HTMLParser
from time import monotonic
from typing import Literal
from urllib.parse import urljoin, urlsplit

from fastapi import HTTPException

import httpx

from .brain import Add, add
from .extract import web_text, TEXT_LIMIT
from .store import valid, require, now

DAY = 86_400_000
INTERVAL = {"By hand": 0, "Daily": DAY, "Weekly": DAY * 7}
Cadence = Literal["By hand", "Daily", "Weekly"]


class ImportPage(Add):
    cadence: Cadence = "By hand"


def next_check(cadence, stamp):
    return stamp + INTERVAL[cadence] if INTERVAL[cadence] else 0


def validate_address(address):
    try:
        parsed = urlsplit(address)
        valid(parsed.scheme in ("http", "https") and parsed.hostname and parsed.username is None
              and parsed.password is None and not parsed.fragment and not parsed.query
              and not any(c.isspace() or ord(c) < 32 or c == chr(92) for c in address)
              and (parsed.port is None or 0 < parsed.port < 65536),
              "Use a public webpage URL without credentials or parameters.")
        origin = f"{parsed.scheme}://{parsed.netloc.lower()}"
        valid(parsed.scheme == "https" or parsed.hostname in ("localhost", "127.0.0.1"),
              "Use HTTPS for public websites.")
        return origin
    except ValueError:
        valid(False, "Check the URL.")


class Signals(HTMLParser):
    def __init__(self, address):
        super().__init__()
        self.address = address
        self.origin = validate_address(address)
        self.links = []
        self.indexable = self.follow = True
        self.title = []
        self.heading = []
        self.tag = ""
        self.skip = 0
        self.checks = {"Title": False, "Description": False, "Heading": False,
                       "Language": False, "Image alternatives": True, "Viewport": False}

    def handle_starttag(self, tag, attributes):
        if tag in ("script", "style", "noscript", "template"):
            self.skip += 1
        if self.skip:
            return
        attrs = dict(attributes)
        if tag in ("title", "h1"):
            self.tag = tag
        if tag == "meta" and (attrs.get("name") or "").casefold() in ("robots", "agentlylocal"):
            self.rules(attrs.get("content") or "")
        rel = (attrs.get("rel") or "").casefold().split()
        if tag == "a" and attrs.get("href") and len(self.links) < 64 and "nofollow" not in rel \
                and "download" not in attrs:
            try:
                link = urljoin(self.address, attrs["href"]).split("#")[0]
                if (link != self.address and link not in self.links and len(link) <= 2048
                        and validate_address(link) == self.origin):
                    self.links.append(link)
            except (HTTPException, ValueError):
                pass
        if tag == "meta" and attrs.get("name") in ("description", "viewport") and attrs.get("content"):
            self.checks[attrs["name"].capitalize()] = True
        if tag == "html" and attrs.get("lang"):
            self.checks["Language"] = True
        if tag == "img" and "alt" not in attrs:
            self.checks["Image alternatives"] = False

    def rules(self, value):
        directives = set(value.lower().replace(",", " ").split())
        if directives & {"noindex", "none", "noarchive", "nosnippet"}:
            self.indexable = False
        if directives & {"nofollow", "none"}:
            self.follow = False

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "template") and self.skip:
            self.skip -= 1
        if tag == self.tag:
            self.tag = ""

    def handle_data(self, data):
        if self.skip or not data.strip():
            return
        if self.tag == "title":
            self.title.append(data.strip())
            self.checks["Title"] = True
        if self.tag == "h1":
            self.heading.append(data.strip())
            self.checks["Heading"] = True


def checked_origin(config, address):
    origin = validate_address(address)
    require(origin in config["sites"], "This website isn’t enabled on the local server.")
    try:
        original = httpx.URL(address)
        valid(str(original.copy_with(path="/", query=None)).rstrip("/") == origin, "Use a canonical origin.")
        return origin
    except (ValueError, httpx.InvalidURL):
        valid(False, "Check the website address.")


class SiteDenied(HTTPException):
    """A public page returned 401/403. Do not try to authenticate or follow it."""


def fetch(config, address):
    checked_origin(config, address)
    try:
        started = monotonic()
        with httpx.Client(trust_env=False, timeout=8, follow_redirects=False) as client:
            with client.stream("GET", address, headers={"Accept": "text/html,text/plain",
                                                       "User-Agent": "AgentlyLocal/1.0"}) as page:
                if page.status_code in (401, 403):
                    raise SiteDenied(422, f"The website returned HTTP {page.status_code}.")
                valid(page.status_code == 200, f"The website returned HTTP {page.status_code}.")
                mime = page.headers.get("Content-Type", "").split(";")[0]
                valid(mime in ("text/html", "text/plain"), "Choose HTML or plain text.")
                robots = page.headers.get("X-Robots-Tag", "")
                data = bytearray()
                for chunk in page.iter_bytes(chunk_size=65536):
                    data.extend(chunk)
                    valid(len(data) <= 2_000_000, "Choose a page under 2 MB.")
        markup = data.decode("utf-8", errors="replace")
        parser = Signals(address)
        parser.rules(robots)
        if mime == "text/html":
            parser.feed(markup)
            parser.close()
        content = web_text(markup) if mime == "text/html" else markup
        title = " ".join(parser.title or parser.heading)[:180]
        return dict(url=address, duration=round(1000 * (monotonic() - started)), checks=parser.checks,
                    length=len(data), title=title, links=parser.links if parser.follow else [],
                    indexable=parser.indexable, truncated=len(content) > TEXT_LIMIT,
                    text=content[:TEXT_LIMIT])
    except (httpx.HTTPError, ValueError, httpx.InvalidURL):
        valid(False, "The site could not be reached.")


def save_audit(ctx, result, *, automatic=False, stamp=None):
    require(ctx.admin)
    valid(ctx.options.get("website") == result["url"], "The website changed. Run the check again.")
    return ctx.create("audit", dict(url=result["url"], duration=result["duration"],
                                    checks=result["checks"], checked=stamp or now(), automatic=automatic,
                                    length=result["length"], title=result["title"]), "workspace")


def webpage(ctx, p, result):
    valid(p.sourceType == "Webpage" and not p.artifact, "Choose a webpage.")
    valid(result.get("indexable", True), "This page does not allow indexing.")
    data = p.model_copy(update=dict(text=result["text"], title=p.title or result["title"] or p.url[:180]))
    item = add(ctx, data, address=p.url)
    source = ctx.get(item["source"], "source", own=True)
    stamp = now()
    source.update(checked=stamp, cadence=p.cadence, webDue=next_check(p.cadence, stamp),
                  notice=truncation_notice(result), webError="")
    ctx.save(source)
    return item


def truncation_notice(result):
    return "Page text limited to 250,000 characters." if result["truncated"] else ""
