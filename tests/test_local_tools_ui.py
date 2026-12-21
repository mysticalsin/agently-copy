"""Connections, rail, reviewed calls and receipts against a disposable local directory."""

from playwright.sync_api import expect

from tests.local_tools import service
from tests.ui_base import BrowserCase


class LocalToolScreens(BrowserCase):
    def connect(self):
        self.directory = self.enterContext(service())
        self.server.stop()
        self.server.extra = ("--tool-url", self.directory.url)
        self.server.start()
        self.seed("settings/connections")
        self.click("Connect", self.p.locator(".settings-page"))
        self.fill("name", "Index")
        self.fill("url", self.directory.url)
        self.submit()
        expect(self.dialog).to_contain_text("Read-only · Asks first")
        expect(self.dialog.get_by_role("switch", name="change")).to_be_disabled()
        expect(self.dialog.get_by_role("switch", name="online")).to_be_disabled()
        switch = self.dialog.get_by_role("switch", name="directory")
        switch.focus()
        self.p.keyboard.press("Space")
        expect(switch).to_be_checked()
        expect(switch).to_be_focused()
        self.click("Done", self.dialog)

    def test_disconnected_and_credential_modes_accept_no_secrets(self):
        self.seed("settings/connections")
        self.click("Connect", self.p.locator(".settings-page"))
        expect(self.dialog.get_by_label("Name")).to_be_focused()
        self.fill("name", "Directory")
        self.fill("url", "http://127.0.0.1:8000/mcp")
        expect(self.dialog).to_contain_text("access is off")
        expect(self.dialog.locator("[type=submit]")).to_be_disabled()
        for name in ("API key header", "Sign in (OAuth)"):
            self.dialog.get_by_label("Authentication").select_option(name)
            expect(self.dialog).to_contain_text("credential storage")
            expect(self.dialog.locator("input")).to_have_count(2)
            expect(self.dialog.locator("[type=submit]")).to_be_disabled()
        self.p.keyboard.press("Escape")
        self.assertFalse(self.entries("toolServer"))

    def test_connect_review_deny_retry_confirm_result_restart_and_disconnect(self):
        self.connect()
        p = self.p
        self.click("Agents")
        p.locator(".composer textarea").fill("Unsent private draft")
        self.click("Apps", p.locator(".tool-rail"))
        p.locator(".panel").get_by_role("button", name="directory Asks first").click()
        self.fill("param0", "Return window")
        self.fill("param1", "2")
        self.dialog.locator('[name="param2"]').select_option(label="Short")
        self.dialog.locator('[name="param3"]').select_option(label="false")
        self.submit()
        card = p.locator(".request")
        expect(card).to_contain_text(self.directory.url)
        expect(card).to_contain_text('"archived": false')
        expect(card.get_by_role("button", name="Edit")).to_have_count(0)
        self.click("No", card)
        expect(p.locator(".turn")).to_contain_text("Declined")
        self.click("Retry")
        expect(card).to_be_visible()
        self.assertEqual(self.directory.calls, [])
        if card.get_by_role("button", name="Show all").is_visible():
            self.click("Show all", card)
            card = self.dialog.locator(".request")
            card.locator("pre").press("End")
        self.click("Allow once", card)
        expect(p.locator(".turn").last).to_contain_text("Directory result for Return window")
        self.assertEqual(self.directory.calls, [{"name": "directory", "arguments": {
            "topic": "Return window", "count": 2, "format": "Short", "archived": False}}])
        expect(p.locator(".composer textarea")).to_have_value("Unsent private draft")
        expect(p.locator(".turn").last.get_by_role("button", name="Hand off")).to_have_count(0)
        self.server.stop()
        self.server.start()
        p.reload()
        self.click("Receipt", p.locator(".turn").last)
        self.dialog.locator("summary").first.click()
        expect(self.dialog).to_contain_text('"count": 2')
        expect(self.dialog).to_contain_text("Received a text result")
        self.p.keyboard.press("Escape")
        p.goto(self.server.url + "#settings/connections")
        self.click("Connected", p.locator(".settings-page"))
        self.click("Disconnect", self.dialog)
        self.submit()
        expect(self.dialog).to_have_count(0)
        self.assertEqual(self.entries("toolServer"), [])
        self.assertEqual(len(self.directory.calls), 1)

    def test_refresh_error_and_recover_requires_new_choice(self):
        self.connect()
        self.click("Connected", self.p.locator(".settings-page"))
        self.directory.failure = 502
        self.click("Refresh tools", self.dialog)
        expect(self.dialog).to_contain_text("HTTP 502")
        self.directory.failure = 0
        self.click("Refresh tools", self.dialog)
        expect(self.dialog).to_contain_text("Connected")
        expect(self.dialog.get_by_role("switch", name="directory")).not_to_be_checked()
        self.assertFalse(self.directory.calls)
