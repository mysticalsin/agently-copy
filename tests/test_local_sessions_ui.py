"""Use multiple tabs and independent loopback servers over one disposable file."""

from playwright.sync_api import expect

from tests.base import OTHER, OWNER
from tests.ui_base import BrowserCase


class SessionUI(BrowserCase):
    def test_profile_sign_out_clears_both_tabs_and_keeps_persisted_data(self):
        self.seed()
        p = self.p
        self.server.act(self.wid, "artifact.create", name="Persistent", text="Workspace record")
        second = p.context.new_page()
        second.goto(self.server.url + "#agents")
        draft = ".conversation .composer textarea"
        p.locator(draft).fill("Draft one")
        second.locator(draft).fill("Draft two")
        self.click("Settings")
        self.click("Sign out")
        expect(self.dialog).to_contain_text("Unsent chat drafts")
        self.click("Cancel", self.dialog)
        self.assertEqual(self.entries("artifact")[0]["name"], "Persistent")
        self.click("Sign out")
        self.submit()
        for page in (p, second):
            expect(page.get_by_role("heading", name="You’re signed out")).to_be_visible()
            self.assertEqual(page.evaluate("Object.keys(sessionStorage).filter(k=>k.startsWith('agently.'))"), [])
            self.assertEqual(page.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('workspace-'))"), [])
        self.assertEqual(self.server.api.get("session").status_code, 410)
        self.server.stop()
        self.server.start()
        second.goto(self.server.url)
        expect(second.locator(draft)).to_have_value("")
        self.assertEqual(self.entries("artifact")[0]["name"], "Persistent")
        self.assertEqual(self.entries("job"), [])

    def test_sessions_isolate_accounts_reject_stale_list_and_close_only_other_windows(self):
        self.seed("settings/devices")
        p = self.p
        devices = p.locator(".server-sessions")
        b = self.launch(OWNER)
        c = self.launch(OWNER)
        other = self.launch(OTHER)
        window = self.new_tab()
        window.goto(b.url + "#agents")
        window.locator(".conversation textarea").fill("A local draft")
        self.click("Refresh", devices)
        expect(devices).to_contain_text(str(b.port))
        expect(devices).not_to_contain_text(str(other.port))
        self.click("Sign out everywhere else", devices)
        expect(self.dialog).to_contain_text(str(c.port))
        self.fill("confirm", OTHER)
        submit = self.dialog.locator("[type=submit]")
        expect(submit).to_be_disabled()
        self.fill("confirm", OWNER)
        d = self.launch(OWNER)
        self.submit()
        expect(self.dialog.get_by_role("alert")).to_contain_text("changed")
        self.assertEqual(len(b.get("account/sessions")), 4)
        p.keyboard.press("Escape")
        expect(devices).to_contain_text(str(d.port))
        self.click("Sign out", devices.locator(".setting-row").filter(has_text=str(b.port)))
        self.fill("confirm", OWNER)
        self.submit()
        expect(window.get_by_role("heading", name="You’re signed out")).to_be_visible()
        self.assertEqual(b.api.get("session").status_code, 410)
        expect(devices).not_to_contain_text(str(b.port))
        self.click("Sign out everywhere else", devices)
        self.fill("confirm", OWNER)
        self.submit()
        expect(self.dialog).to_have_count(0)
        expect(devices).not_to_contain_text("Sign out everywhere else")
        self.assertEqual(c.api.get("session").status_code, 410)
        self.assertEqual(d.api.get("session").status_code, 410)
        self.assertEqual(other.api.get("session").status_code, 200)
        self.assertEqual(len(self.server.get("account/sessions")), 1)

    def test_offline_tab_after_sign_out_and_restart_cannot_restore_its_old_draft(self):
        self.seed()
        p = self.p
        draft = p.locator(".conversation textarea")
        draft.fill("Keep inside this session")
        self.assertIn("Keep inside", p.evaluate("JSON.stringify(sessionStorage)"))
        p.context.set_offline(True)
        expect(p.locator(".top")).to_contain_text("Offline")
        current = self.server.get("session")["local"]["id"]
        self.server.post("account/sign-out", current=current, mode="here")
        self.server.stop()
        self.server.start()
        p.context.set_offline(False)
        expect(p.get_by_role("heading", name="You’re signed out")).to_be_visible()
        p.goto(self.server.url)
        expect(draft).to_have_value("")
        self.assertNotIn("Keep inside", p.evaluate("JSON.stringify(sessionStorage)"))
