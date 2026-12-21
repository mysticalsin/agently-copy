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

    def test_model_filter_expand_keyboard_save_override_and_restart(self):
        # Names are synthetic. This path only changes selectors, with no model requests.
        self.server.stop()
        self.server.models = ("example", "cedar-a", "cedar-b", "cedar-c", "cedar-d")
        self.server.start()
        self.p = self.new_tab(width=1728, height=1084, scale=2)
        self.seed()
        p = self.p
        self.click("Agent settings", p.locator(".tool-rail"))
        model = p.locator(".agent-setting").filter(has_text="Model")
        model.click()
        search = self.dialog.get_by_role("searchbox")
        choose = self.dialog.locator("[data-model]")
        save = self.dialog.get_by_role("button", name="Save")
        expect(search).to_be_focused()
        expect(choose).to_have_count(3)
        expect(save).to_be_disabled()
        search.press("Control+Enter")
        expect(self.dialog).to_be_visible()
        self.click("Show all 6", self.dialog)
        expect(choose).to_have_count(6)
        expect(self.dialog.get_by_role("button", name="Show fewer")).to_be_focused()
        self.click("Show fewer", self.dialog)
        expect(choose).to_have_count(3)
        search.fill("  CEDAR  ")
        expect(choose).to_have_count(4)
        expect(self.dialog.get_by_role("status")).to_contain_text("4 models match")
        search.press("ArrowDown")
        expect(choose.nth(0)).to_be_focused()
        p.keyboard.press("ArrowDown")
        p.keyboard.press("Enter")
        expect(choose.nth(1)).to_have_attribute("aria-pressed", "true")
        expect(save).to_be_enabled()
        p.keyboard.press("Escape")
        expect(search).to_have_value("")
        expect(search).to_be_focused()
        expect(choose).to_have_count(3)
        pinned = choose.nth(2)
        expect(pinned).to_have_attribute("aria-pressed", "true")
        expect(pinned).to_have_accessible_name("cedar-b · Ollama")
        search.fill("b · Ollama")
        expect(choose).to_have_count(1)
        expect(self.dialog.get_by_role("status")).to_contain_text("1 model matches")
        search.press("Control+Enter")
        expect(self.dialog).to_have_count(0)
        chip = p.locator(".model-chip")
        expect(chip).to_contain_text("cedar-b")
        chip.click()
        self.click("Local tools", self.dialog)
        self.submit()
        expect(chip).to_have_text("Local tools")
        expect(model).to_contain_text("cedar-b")
        p.reload()
        expect(chip).to_have_text("Local tools")
        chip.click()
        self.click("Agent default", self.dialog)
        self.submit()
        expect(chip).to_contain_text("cedar-b")
        p.goto("about:blank")
        self.server.stop()
        self.server.models = ()
        self.server.start()
        p.goto(self.server.url)
        self.click("Agent settings", p.locator(".tool-rail"))
        model.click()
        expect(self.dialog).to_contain_text("no longer configured")
        self.click("Local tools", self.dialog)
        self.submit()
        expect(self.dialog).to_have_count(0)
        expect(chip).to_have_text("Local tools")
        self.assertEqual(self.entries("job"), [])

    def test_outside_agent_keyboard_choices_and_origin_denial(self):
        self.seed()
        p = self.p
        self.click("Add an outside agent")
        self.choose("Add an outside agent")
        address = self.dialog.get_by_label("Agent Card address")
        expect(address).to_be_focused()
        save = self.dialog.get_by_role("button", name="Add agent")
        expect(save).to_be_disabled()
        address.fill("https://example.invalid/.well-known/agent-card.json")
        expect(save).to_be_enabled()
        method = self.dialog.locator(".method-choice")
        method.press("Space")
        options = self.dialog.get_by_role("menuitemradio")
        expect(options).to_have_count(4)
        expect(options.first).to_be_focused()
        p.keyboard.press("End")
        p.keyboard.press("Enter")
        expect(method).to_be_focused()
        expect(method).to_have_accessible_name("How it signs you in OAuth client credentials")
        expect(save).to_be_disabled()
        expect(self.dialog.locator(".auth-method input:disabled")).to_have_count(3)
        self.assertFalse(self.dialog.locator(".auth-method input:enabled").count())
        method.click()
        expect(options.last).to_be_focused()
        p.keyboard.press("Escape")
        expect(method).to_be_focused()
        for name in ["A bearer token", "An API key"]:
            method.click()
            self.click(name, self.dialog, role="menuitemradio")
            expect(self.dialog.locator(".auth-method input:disabled")).to_have_count(1)
            expect(save).to_be_disabled()
            method.press("Control+Enter")
            expect(self.dialog).to_be_visible()
        method.click()
        self.click("None", self.dialog, role="menuitemradio")
        expect(self.dialog.locator(".auth-method input")).to_have_count(0)
        with p.expect_response(lambda r: r.url.endswith("/outside")) as response:
            self.submit()
        self.assertEqual(response.value.status, 403)
        expect(self.dialog.get_by_role("alert")).to_contain_text("not enabled")
        expect(address).to_have_value("https://example.invalid/.well-known/agent-card.json")
        expect(save).to_be_enabled()
        self.click("Cancel", self.dialog)
        self.assertFalse(self.entries("outside"))
