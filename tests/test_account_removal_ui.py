"""Run the destructive path only in disposable local test databases."""

from playwright.sync_api import expect

from tests.base import OTHER, OWNER
from tests.ui_base import BrowserCase


class AccountRemovalUI(BrowserCase):
    def test_wrong_email_cancel_stale_then_end_both_tabs_and_clear_drafts(self):
        self.seed()
        p = self.p
        p.locator(".conversation .composer textarea").fill("Unsent local notes")
        self.assertIn("Unsent local notes", p.evaluate("JSON.stringify(sessionStorage)"))
        second = p.context.new_page()
        second.goto(self.server.url + "#agents")
        second.locator(".conversation .composer textarea").fill("Another draft")
        p.goto(self.server.url + "#settings/privacy")
        self.click("Delete account…")
        expect(self.dialog.get_by_label("Type "+OWNER+" to confirm")).to_be_focused()
        submit = self.dialog.locator("[type=submit]")
        expect(submit).to_be_disabled()
        self.fill("email", OTHER)
        expect(submit).to_be_disabled()
        self.fill("email", OWNER)
        expect(submit).to_be_enabled()
        p.keyboard.press("Escape")
        expect(self.dialog).to_have_count(0)
        self.assertEqual(len(self.server.get("session")["workspaces"]), 1)
        self.click("Delete account…")
        self.fill("email", OWNER)
        self.server.post("workspaces", name="New space")
        self.submit()
        expect(self.dialog.get_by_role("alert")).to_contain_text("changed")
        expect(submit).to_have_count(0)
        self.click("Review again")
        expect(self.dialog).to_contain_text("New space")
        expect(submit).to_be_disabled()
        self.fill("email", OWNER)
        self.submit()
        for page in (p, second):
            expect(page.get_by_role("heading", name="This local session has ended")).to_be_visible()
            self.assertEqual(page.evaluate("Object.keys(sessionStorage).filter(k=>k.startsWith('agently.'))"), [])
            self.assertEqual(page.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('workspace-'))"), [])
        self.assertEqual(self.server.api.get("session").status_code, 410)
        self.server.stop()
        self.server.start()
        p.goto(self.server.url)
        expect(p.get_by_role("button", name="Create a workspace")).to_be_visible()
        self.assertEqual(self.server.get("session")["workspaces"], [])

    def test_ownership_block_links_to_the_right_workspace_and_does_not_grant_access(self):
        self.seed("settings/privacy")
        team = self.server.post("workspaces", name="Studio two")["id"]
        self.server.act(team, "people.invite", address=OTHER)
        other = self.launch(OTHER)
        other.post("invitations/"+team, accept=True)
        self.click("Delete account…")
        expect(self.dialog).to_contain_text("Transfer ownership first")
        expect(self.dialog).to_contain_text("Studio two")
        expect(self.dialog.locator("[type=submit]")).to_have_count(0)
        self.click("Manage people", self.dialog)
        expect(self.p).to_have_url(self.server.url+"#settings/workspace")
        expect(self.p.locator(".settings-page")).to_contain_text(OTHER)
        self.assertEqual(other.get("w/"+team)["role"], "member")
        self.assertEqual(other.api.get("w/"+self.wid).status_code, 404)
        self.assertEqual(len(self.server.get("session")["workspaces"]), 2)
