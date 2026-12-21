"""Conservative public-site subscription rules, applied only to linked pages.

This reader has no account, cookies, forms, scripts or link guessing. It only
considers addresses from the operator's exact configured origin and the
website's own visible anchors. A failure to check site rules stops the pass.
"""

from dataclasses import dataclass
from fnmatch import fnmatchcase
from urllib.parse import unquote, urlsplit

import httpx

from .store import valid
from .web import checked_origin, validate_address

AGENT = "AgentlyLocal/1.0"
MAX_POLICY = 128_000


@dataclass(frozen=True)
class Rules:
    excluded: tuple = ()
    delay: int = 1000

    def accepts(self, address):
        path = urlsplit(address).path or "/"
        for rule in self.excluded:
            # Skip even when a competing Allow could permit a narrower path.
            pattern = rule.removesuffix("$").replace("[", "[[]").replace("?", "[?]")
            if not rule.endswith("$"):
                pattern += "*"
            if fnmatchcase(path, pattern) or fnmatchcase(unquote(path), pattern):
                return False
        return True


def parse(text):
    """Read only restrictions, applying both the wildcard and this reader's rules."""
    names = []
    directives = False
    excluded = []
    delay = 1
    for raw in text.splitlines():
        field, sep, value = raw.split("#")[0].partition(":")
        if not sep:
            continue
        field, value = field.strip().casefold(), value.strip()
        if field == "user-agent":
            if directives:
                names = []
            names.append(value.casefold())
            directives = False
            continue
        directives = True
        if not any(name and (name == "*" or name in AGENT.casefold()) for name in names):
            continue
        if field == "disallow" and value:
            valid(len(value) <= 2048, "This website has unsupported access rules.")
            excluded.append(unquote(value))
        if field == "crawl-delay":
            valid(value.isdecimal() and len(value) <= 3, "This website has unsupported request limits.")
            delay = max(delay, int(value))
        if field == "request-rate":
            count, slash, period = value.partition("/")
            valid(slash and count.isdecimal() and period.isdecimal() and len(value) <= 9 and int(count),
                  "This website has unsupported request limits.")
            delay = max(delay, (int(period)+int(count)-1) // int(count))
    valid(delay <= 60, "This site requires a longer delay than the local reader supports.")
    return Rules(tuple(excluded), delay * 1000)


def read(config, root):
    origin = checked_origin(config, root)
    try:
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=8) as client:
            with client.stream("GET", origin + "/robots.txt",
                               headers={"User-Agent": AGENT, "Accept": "text/plain"}) as result:
                if result.status_code in (404, 410):
                    return Rules()
                valid(result.status_code == 200 and result.headers.get(
                    "content-type", "").lower().split(";")[0] == "text/plain",
                    "Couldn’t verify this website’s access rules.")
                raw = bytearray()
                for block in result.iter_bytes(chunk_size=32768):
                    raw.extend(block)
                    valid(len(raw) <= MAX_POLICY, "This website has a large access policy.")
        return parse(raw.decode("utf-8-sig"))
    except (UnicodeError, httpx.HTTPError, httpx.InvalidURL):
        valid(False, "Couldn’t read this website’s access rules.")


def public_link(origin, address):
    """Validate an HTML anchor again at the queue boundary."""
    from fastapi import HTTPException
    try:
        if validate_address(address) != origin or len(address) > 2048:
            return False
        path = unquote(urlsplit(address).path)
        if any(ch in path for ch in ("?", "#", "\\", ";", "\n", "\r", "\x00")):
            return False
        # Avoid account links and noisy binary downloads, including GET logout.
        sensitive = {"login", "logout", "signin", "signout", "sign-in", "sign-out",
                     "unsubscribe", "account", "admin", "delete", "remove", "session", "oauth"}
        if sensitive & set(path.casefold().split("/")):
            return False
        return not path.lower().endswith((".jpg", ".jpeg", ".gif", ".png", ".webp", ".svg", ".ico",
                                          ".pdf", ".css", ".js", ".zip", ".mp3", ".mp4", ".mov"))
    except (HTTPException, ValueError):
        return False
