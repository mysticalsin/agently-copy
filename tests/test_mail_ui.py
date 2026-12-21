"""Drafts keep one authoritative record across windows, chat, Canvas and the rail."""

from email import policy
from email.parser import BytesParser

from playwright.sync_api import expect

from tests.test_mail import NOTE
from tests.ui_base import BrowserCase


class DraftScreens(BrowserCase):
    def add(self, title="Return hours"):
        return self.server.act(self.wid, "mail.prepare", thread=self.entries("thread")[0]["id"],
                               **{**NOTE, "subject": title})

    def test_edit_queue_defer_dismiss_and_save_download_across_restart(self):
        self.seed()
        p = self.p
        self.click("Add to message", p.locator(".composer"))
        self.choose("Prepare email draft")
        self.fill("to", "reader@example.invalid")
        self.fill("cc", "archive@example.invalid")
        self.fill("subject", "Hours")
        self.fill("text", "First version.")
        self.submit()
        card = p.locator(".turn .request").first
        expect(card).to_contain_text("reader@example.invalid")
        expect(card).to_contain_text("disconnected")
        self.add()
        self.click("Drafts", p.locator(".tool-rail"))
        expect(p.locator(".panel")).to_contain_text("Needs you · 2")
        self.click("One by one")
        expect(self.dialog).to_contain_text("1 of 2")
        self.click("Next", self.dialog)
        expect(self.dialog).to_contain_text("Return hours")
        self.click("Dismiss", self.dialog)
        expect(p.locator(".panel")).to_contain_text("Needs you · 1")
        expect(p.locator(".turn").last).to_contain_text("Not sent.")
        other = self.new_tab()
        other.goto(self.server.url + "#canvas")
        box = other.locator('[data-widget="Needs you"]')
        expect(box).to_contain_text("Hours")
        self.click("Draft options", box)
        self.click("Not now", other, role="menuitem")
        expect(box).to_contain_text("Drafts set aside")
        self.click("Show 1 deferred", box)
        self.click("Review", box)
        remote = other.locator("#dialog[open]")
        expect(remote).to_contain_text("First version.")
        self.click("Edit", card)
        self.fill("subject", "Opening times")
        self.fill("text", "Open at noon.")
        self.submit()
        expect(self.dialog).to_contain_text("Open at noon.")
        expect(remote).to_have_count(0)
        expect(box).to_contain_text("Opening times")
        self.click("Review", box)
        expect(remote).to_contain_text("Open at noon.")
        self.click("Save locally", remote)
        expect(box).to_contain_text("Nothing needs you")
        expect(self.dialog).to_have_count(0)
        expect(p.locator(".panel")).to_contain_text("Saved locally · 1")
        expect(p.locator(".turn").first).to_contain_text("Not sent")
        other.close()
        self.server.stop()
        self.server.start()
        p.reload()
        self.click("Drafts", p.locator(".tool-rail"))
        self.click("Opening times Not sent", p.locator(".panel"))
        expect(self.dialog).to_contain_text("reader@example.invalid")
        expect(self.dialog).to_contain_text("Open at noon.")
        with p.expect_download() as saved:
            self.dialog.get_by_role("link", name="Download .eml").click()
        self.assertTrue(saved.value.suggested_filename.endswith(".eml"))
        eml = BytesParser(policy=policy.default).parsebytes(saved.value.path().read_bytes())
        self.assertEqual(str(eml["Subject"]), "Opening times")
        self.assertEqual(str(eml["To"]), "reader@example.invalid")
        self.assertEqual(str(eml["Cc"]), "archive@example.invalid")
        self.assertEqual(str(eml["X-Unsent"]), "1")
        self.assertEqual(eml.get_content().strip(), "Open at noon.")
        self.click("Copy body to a page", self.dialog)
        expect(self.dialog).to_contain_text("Pages")
        expect(self.dialog).not_to_contain_text("reader@example.invalid")
        self.assertEqual(len(self.entries("artifact")), 2)

    def test_replace_uses_current_edits_and_long_message_needs_review(self):
        self.seed()
        self.add()
        p = self.p
        card = p.locator(".turn .request")
        self.click("Edit", card)
        self.fill("text", "My updated text")
        self.submit()
        expect(self.dialog).to_contain_text("My updated text")
        self.click("More options for this request", self.dialog)
        self.choose("Replace draft")
        expect(self.dialog.get_by_label("Message")).to_have_value("My updated text")
        self.fill("text", "New revision\n" + "Line of text\n" * 110 + "Last line")
        self.submit()
        expect(self.dialog).to_contain_text("Last line")
        expect(self.dialog.get_by_role("button", name="Save locally")).to_be_disabled()
        self.click("Close", self.dialog)
        expect(p.locator(".turn").first).to_contain_text("Replaced by a newer draft")
        self.click("Show whole draft", card)
        self.dialog.locator("pre").press("End")
        expect(self.dialog.get_by_role("button", name="Save locally")).to_be_enabled()
        self.click("No", self.dialog)
        expect(p.locator(".turn").last).to_contain_text("Not sent.")
        self.assertEqual(self.entries("artifact"), [])
