import unittest

import httpx
from playwright.sync_api import expect

from app.model_status import check
from app.server import configuration
from tests.ui_base import BrowserCase


class LocalAvailability(unittest.TestCase):
    def test_no_unrequested_model_names_and_no_contacts_when_disabled(self):
        requests = []

        def tags(request):
            self.assertEqual(request.method, "GET")
            self.assertEqual(str(request.url), "http://127.0.0.1:11434/api/tags")
            self.assertFalse(request.content)
            requests.append(request.url)
            return httpx.Response(200, json={"models": [
                {"name": "example:latest"}, {"name": "test:2"}, {"name": "unlisted"}
            ]})

        transport = httpx.MockTransport(tags)
        self.assertEqual("disabled", check(["Local tools"], transport)["status"])
        self.assertFalse(requests)
        models = configuration(["example", "test:2", "test:2"])["models"]
        result = check(models, transport)
        self.assertEqual(result["available"], ["example", "test:2"])
        self.assertEqual(result["status"], "ready")
        self.assertEqual(len(requests), 1)
        result = check(models + ["Ollama · absent"], transport)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["missing"], ["absent"])
        self.assertNotIn("unlisted", str(result))
        self.assertEqual(check(["Ollama · absent"], transport)["status"], "missing")

    def test_unreachable_and_malformed_provider(self):
        for status, body, expected in [
            (200, {}, "invalid"), (200, {"models": [None]}, "invalid"),
            (200, {"models": [{"name": 5}]}, "invalid"), (200, {"models": []}, "missing"),
            (200, {"models": None}, "invalid"), (503, {}, "disconnected"),
            (302, {}, "disconnected")
        ]:
            result = check(["Ollama · test"], httpx.MockTransport(lambda r: httpx.Response(status, json=body)))
            self.assertEqual(result["status"], expected)
            self.assertEqual(result["available"], [])

        def refuse(request):
            raise httpx.ConnectError("unavailable")
        self.assertEqual(check(["Ollama · test"], httpx.MockTransport(refuse))["status"], "disconnected")


class ProviderScreens(BrowserCase):
    def test_provider_check_inline_information_and_cancel_without_collecting_keys(self):
        self.seed("settings/plans")
        p = self.p
        posts = []
        p.on("request", lambda r: posts.append(r.url) if r.method != "GET" else None)
        held = []
        p.route("**/api/models", lambda route: held.append(route), times=1)
        p.get_by_text("OpenCode free models, Ollama", exact=True).click()
        state = self.dialog.locator(".model-state")
        expect(state).to_have_attribute("aria-busy", "true")
        expect(state).to_contain_text("Checking providers")
        held[0].abort()
        expect(state).to_contain_text("Offline")
        self.click("Check again", self.dialog)
        expect(state).to_contain_text("No Ollama models are enabled")
        row = self.dialog.locator(".key-row").filter(has_text="OpenAI")
        add = row.get_by_role("button", name="Add key")
        add.click()
        placeholder = row.get_by_role("textbox", name="OpenAI API key")
        expect(placeholder).to_be_focused()
        expect(placeholder).not_to_be_editable()
        p.keyboard.type("sample")
        expect(placeholder).not_to_contain_text("sample")
        expect(row.get_by_role("button", name="Save key")).to_be_disabled()
        expect(self.dialog.locator("input,textarea")).to_have_count(0)
        other = self.dialog.locator(".key-row").filter(has_text="Anthropic")
        self.click("Add key", other)
        expect(placeholder).to_have_count(0)
        expect(self.dialog.locator("#key-help")).to_have_count(1)
        add.click()
        expect(placeholder).to_be_focused()
        self.click("Cancel", row)
        expect(placeholder).to_have_count(0)
        expect(add).to_be_focused()
        self.click("Sign in", self.dialog)
        expect(self.dialog.locator(".account-hint")).to_contain_text("does not sign into")
        p.keyboard.press("Escape")
        for name in ("Your ChatGPT plan", "Your Claude plan", "Your Google AI plan", "Your Grok plan"):
            p.get_by_text(name, exact=True).click()
            expect(self.dialog).to_contain_text("Not set up")
            expect(self.dialog.get_by_role("button", name="Choose installation")).to_be_disabled()
            self.click("Close", self.dialog)
        self.assertFalse(posts)
