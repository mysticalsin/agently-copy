"""Optional, allow-listed read-only public page import and site checks."""

from html.parser import HTMLParser
from time import monotonic
from urllib.parse import urlsplit

import httpx

from .brain import Add, add
from .extract import web_text, TEXT_LIMIT
from .store import valid, require, now


def validate_address(address):
    try:
        parsed = urlsplit(address)
        valid(parsed.scheme in ("http", "https") and parsed.hostname and not parsed.username
              and not parsed.password and not parsed.fragment and not parsed.query
              and not any(c.isspace() or c == chr(92) for c in address), "Use a public webpage URL without credentials or parameters.")
        origin = f"{parsed.scheme}://{parsed.netloc.lower()}"
        valid(parsed.scheme == "https" or parsed.hostname in ("localhost", "127.0.0.1"),
              "Use HTTPS for public websites.")
        return origin
    except ValueError:
        valid(False, "Check the URL.")


class Signals(HTMLParser):
    def __init__(self):
        super().__init__()
        self.checks = {"Title": False, "Description": False, "Heading": False,
                       "Language": False, "Image alternatives": True, "Viewport": False}

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "title":
            self.checks["Title"] = True
        if tag == "h1":
            self.checks["Heading"] = True
        if tag == "meta" and attrs.get("name") in ("description", "viewport") and attrs.get("content"):
            self.checks[attrs["name"].capitalize()] = True
        if tag == "html" and attrs.get("lang"):
            self.checks["Language"] = True
        if tag == "img" and "alt" not in attrs:
            self.checks["Image alternatives"] = False


def fetch(config, address):
    origin = validate_address(address)
    require(origin in config["sites"], "This website isn’t enabled on the local server.")
    original = httpx.URL(address)
    valid(str(original.copy_with(path="/", query=None)).rstrip("/") == origin, "Use a canonical origin.")
    try:
        started = monotonic()
        with httpx.Client(trust_env=False, timeout=8, follow_redirects=False) as client:
            with client.stream("GET", address, headers={"Accept": "text/html,text/plain"}) as page:
                valid(page.status_code == 200, f"The website returned HTTP {page.status_code}.")
                mime = page.headers.get("Content-Type", "").split(";")[0]
                valid(mime in ("text/html", "text/plain"), "Choose HTML or plain text.")
                data = bytearray()
                for chunk in page.iter_bytes(chunk_size=65536):
                    data.extend(chunk)
                    valid(len(data) <= 2_000_000, "Choose a page under 2 MB.")
        markup = data.decode("utf-8", errors="replace")
        parser = Signals()
        parser.feed(markup)
        return dict(url=address, duration=round(1000 * (monotonic() - started)), checks=parser.checks,
                    text=(web_text(markup) if mime == "text/html" else markup)[:TEXT_LIMIT])
    except httpx.HTTPError:
        valid(False, "The site could not be reached.")


def save_audit(ctx, result):
    require(ctx.admin)
    valid(ctx.options.get("website") == result["url"], "The website changed. Run the check again.")
    return ctx.create("audit", dict(url=result["url"], duration=result["duration"],
                                    checks=result["checks"], checked=now()), "workspace")


def webpage(ctx, p, result):
    valid(p.sourceType == "Webpage" and not p.artifact, "Choose a webpage.")
    data = p.model_copy(update=dict(text=result["text"], title=p.title or p.url[:180]))
    return add(ctx, data, address=p.url)
