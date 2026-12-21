import io
import json
from zipfile import ZipFile, ZIP_DEFLATED

from playwright.sync_api import expect

from tests.ui_base import BrowserCase


class Marketplace(BrowserCase):
    def test_search_hire_finish_setup_reload_archive_restore(self):
        self.seed("marketplace")
        p = self.p
        expect(p.locator(".ready-team")).to_have_count(3)
        self.click("Next teams")
        expect(p.locator(".ready-team").first).to_contain_text("Customer support")
        self.click("All 6")
        expect(p.locator(".ready-team")).to_have_count(6)
        self.click("Agents", p.locator(".market-toolbar"))
        expect(p.locator(".specialist")).to_have_count(15)
        p.get_by_role("searchbox").fill("meeting prep")
        expect(p.locator(".specialist")).to_have_count(1)
        self.click("Add agent")
        expect(p.locator(".setup-card")).to_contain_text("Disconnected")
        self.click("Later")
        p.locator(".setup-card").get_by_text("Not now").wait_for()
        p.reload()
        self.click("Not now")
        p.locator(".setup-card input[value=Drafts]").uncheck()
        # An unrelated write triggers a live refresh before committing the choices.
        self.server.act(self.wid, "settings", group="personal", values={"look": "Umber"})
        expect(p.locator("html")).to_have_attribute("data-look", "Umber")
        expect(p.locator(".setup-card input[value=Drafts]")).not_to_be_checked()
        self.click("Finish setup")
        expect(p.locator(".setup-card")).to_have_count(0)
        hired = self.entries("agent")[-1]
        self.assertNotIn("Drafts", hired["tools"])
        self.assertEqual(hired["template"], "Meeting prep")
        self.click("Marketplace")
        self.click("Yours")
        self.click("Archive…")
        self.submit()
        self.click("Restore")
        self.submit()
        expect(p.locator(".yours-card").get_by_role("button", name="Archive…", exact=True)).to_be_visible()
        self.assertFalse(self.entries("agent")[-1]["archived"])

    def test_propose_team_review_before_hire_and_local_schedules(self):
        self.seed("marketplace")
        p = self.p
        finance = p.locator(".ready-team").filter(has_text="Finance team")
        self.click("See the team", finance)
        expect(self.dialog).to_contain_text("Overdue invoices")
        self.click("Build with Linus", self.dialog)
        self.click("Hire team", p.locator(".team-proposal"))
        expect(self.dialog.locator(".team-role")).to_have_count(4)
        self.fill("name1", "Payments")
        self.dialog.locator("[name=choice2]").select_option("skip")
        self.submit()
        expect(self.dialog.locator(".team-role")).to_have_count(3)
        self.dialog.locator(".team-role").last.locator('[value="Memory"]').uncheck()
        self.submit()
        self.click("Back", self.dialog)
        expect(self.dialog.locator(".team-role").last.locator('[value="Memory"]')).not_to_be_checked()
        self.submit()
        self.submit()
        expect(self.dialog).to_contain_text("Paused schedules")
        self.assertEqual(len(self.entries("agent")), 1)
        self.assertEqual(len(self.entries("room")), 0)
        self.click("Hire the team")
        expect(p.locator(".heading-agent")).to_contain_text("Finance")
        self.assertEqual(len(self.entries("room")[0]["agents"]), 3)
        self.assertEqual(len(self.entries("agent")), 4)
        self.assertEqual(len(self.entries("schedule")), 2)
        self.assertFalse(any(i["enabled"] for i in self.entries("schedule")))
        p.locator(".lead-card").click()
        self.click("Open Finance", p.locator(".team-proposal"))
        expect(p.locator(".heading-agent")).to_contain_text("Finance")

    def test_own_team_and_local_ledger_skill(self):
        self.seed("marketplace")
        p = self.p
        self.click("Build a team with Linus")
        self.fill("name", "Accounts")
        self.fill("purpose", "Compare billing records")
        self.fill("roles", "Bill lead — handle questions\nAnalyst — summarize records")
        self.submit()
        for _ in range(3):
            self.click("Continue", self.dialog)
        self.click("Hire the team")
        expect(p.locator(".heading-agent")).to_contain_text("Accounts")
        self.click("Marketplace")
        self.click("Skills", p.locator(".market-toolbar"))
        report = p.locator(".market-skill").filter(has_text="Revenue report")
        report.get_by_role("switch").click()
        expect(report.get_by_role("switch")).to_have_attribute("aria-checked", "true")
        self.click("Details", report)
        self.click("Revenue report for Analyst", self.dialog, role="switch")
        expect(self.dialog.get_by_role("switch", name="Revenue report for Analyst")).to_have_attribute("aria-checked", "true")
        p.keyboard.press("Escape")
        self.click("Agents", p.locator(".nav-rail"))
        p.locator(".roster-row").filter(has_text="Analyst").click()
        self.click("Skills")
        expect(p.locator(".skill-rail-item").get_by_role("switch")).to_have_attribute("aria-checked", "true")
        self.click("Add to message")
        with p.expect_file_chooser() as selector:
            self.choose("Attach files")
        selector.value.set_files({"name": "payments.csv", "mimeType": "text/csv",
                                  "buffer": b"amount,currency,status\n30,USD,paid\n5,USD,refunded"})
        expect(p.locator(".chips")).to_contain_text("payments.csv")
        p.locator(".composer textarea").fill("/revenue-report")
        self.click("Send")
        expect(p.locator(".response")).to_contain_text("Net collected 25")
        self.assertEqual(self.entries("job")[-1]["skill"], "Revenue report")

    def test_app_disconnect_and_private_history(self):
        self.seed("marketplace/apps")
        p = self.p
        expect(p.locator(".app-card")).to_have_count(110)
        p.get_by_role("searchbox").fill("Gmail")
        self.click("Details", p.locator(".app-card").filter(has_text="Gmail").first)
        expect(self.dialog).to_contain_text("Disconnected")
        p.keyboard.press("Escape")
        p.get_by_role("searchbox").fill("")
        self.click("Browse", p.locator(".market-toolbar"))
        self.click("Find my agents")
        export = io.BytesIO()
        with ZipFile(export, "w", compression=ZIP_DEFLATED) as z:
            z.writestr("conversations.json", json.dumps([
                {"chat_messages": [{"sender": "human", "text": "Research canal paths"}]},
                {"chat_messages": [{"sender": "human", "text": "Research transport"}]},
                {"mapping": {"node": {"message": {"author": {"role": "user"},
                                                   "content": {"parts": ["Research boats"]}}}}}
            ]))
        self.dialog.locator("input[type=file]").set_input_files({
            "name": "export.zip", "mimeType": "application/zip", "buffer": export.getvalue()})
        self.click("Read my chats")
        expect(self.dialog).to_contain_text("Research partner")
        self.click("Review agent")
        expect(self.dialog.locator("[name=name]")).to_have_value("Research partner")
        self.assertEqual(len(self.entries("agent")), 1)
        self.assertEqual(len(self.entries("artifact")), 0)
        self.assertNotIn("transport", str(self.server.get("w/" + self.wid)))
