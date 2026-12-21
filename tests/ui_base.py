"""Browser tests use disposable SQLite files and loopback HTTP only."""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from playwright.sync_api import sync_playwright, expect

from tests.base import OWNER

ROOT = Path(__file__).resolve().parents[1]
CHROMIUM = os.environ.get("CHROMIUM") or shutil.which("chromium") or shutil.which("google-chrome")


class Loopback:
    def __init__(self, path, actor=OWNER, extra=(), *, models=()):
        self.db = path
        self.actor = actor
        self.extra = extra
        self.models = models
        self.process = None
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}/"
        self.api = httpx.Client(base_url=self.url + "api/", headers={"x-agently": "local"}, trust_env=False)

    def start(self):
        env = dict(os.environ, AGENTLY_OLLAMA_MODELS=",".join(self.models))
        self.process = subprocess.Popen(
            [sys.executable, "-m", "app", "--user", self.actor, "--db", str(self.db),
             "--port", str(self.port), *self.extra], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        until = time.monotonic() + 12
        while time.monotonic() < until:
            if self.process.poll() is not None:
                raise RuntimeError(self.process.stderr.read())
            try:
                self.api.get("session", timeout=1).raise_for_status()
                return self
            except httpx.NetworkError:
                time.sleep(.05)
        raise TimeoutError("The local application did not start")

    def stop(self):
        if self.process is not None:
            self.process.terminate()
            try:
                self.process.wait(timeout=7)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
            log = self.process.stderr.read()
            self.process.stderr.close()
            self.process = None
            if "Traceback" in log:
                raise AssertionError(log)

    def close(self):
        self.api.close()
        self.stop()

    def post(self, endpoint, **params):
        res = self.api.post(endpoint, json=params)
        if res.status_code >= 400:
            raise AssertionError(f"{res.status_code} {endpoint} {res.text[:400]}")
        return res.json()

    def get(self, endpoint):
        return self.api.get(endpoint).raise_for_status().json()

    def act(self, wid, operation, /, **values):
        return self.post(f"w/{wid}/action/{operation}", **values)


def block_outbound(route, errors):
    if urlsplit(route.request.url).hostname != "127.0.0.1":
        errors.append("Unexpected non-local browser request")
        route.abort()
    else:
        route.continue_()


@unittest.skipUnless(CHROMIUM, "Set CHROMIUM to an existing Chrome or Chromium executable")
class BrowserCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        cls.browser = cls.playwright.chromium.launch(executable_path=CHROMIUM)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "ui.sqlite"
        self.errors = []
        self.server = self.launch(OWNER)
        self.p = self.new_tab()

    def launch(self, actor, extra=()):
        server = Loopback(self.db, actor, extra)
        self.addCleanup(server.close)
        return server.start()

    def new_tab(self, *, width=1440, height=940, scale=1):
        context = self.browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=scale,
                                           locale="en-US", timezone_id="UTC")
        self.addCleanup(context.close)
        context.route("**/*", lambda route: block_outbound(route, self.errors))
        page = context.new_page()
        page.set_default_timeout(6000)
        page.on("pageerror", lambda err: self.errors.append(str(err)))
        page.on("console", lambda msg: self.errors.append(msg.text)
                if msg.type == "error" and "Failed to load resource" not in msg.text else None)
        return page

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def seed(self, route="agents", **personal):
        self.wid = self.server.post("workspaces", name="Studio")["id"]
        self.server.act(self.wid, "settings", group="personal", values={"setup": True, "dock": False, **personal})
        self.p.goto(self.server.url + "#" + route)
        expect(self.p.locator("#page")).to_be_visible()

    def entries(self, kind):
        return [o for o in self.server.get("w/" + self.wid)["entries"] if o["kind"] == kind]

    def click(self, name, scope=None, role="button"):
        (scope or self.p).get_by_role(role, name=name, exact=True).click()

    def choose(self, name):
        self.click(name, self.p.locator("#popover"), role="menuitem")

    @property
    def dialog(self):
        return self.p.locator("#dialog[open]")

    def fill(self, name, value):
        self.dialog.locator(f'[name="{name}"]').fill(value)

    def submit(self):
        self.dialog.locator('[type="submit"]').click()
