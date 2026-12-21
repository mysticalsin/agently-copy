from playwright.sync_api import expect

from tests.base import rev
from tests.ui_base import BrowserCase


class NoteChecks(BrowserCase):
    def test_conflict_from_account_exposes_source_and_note_revisions(self):
        self.seed("brain/customers", notch=True, showIdle=True)
        p = self.p
        note = self.server.act(self.wid, "brain.add", title="Book fair", text="Cedar Books gets 15% off.")
        self.click("Add account information")
        self.fill("title", "Cedar Books")
        self.fill("description", "Annual")
        self.fill("text", "$600")
        self.dialog.locator(".account-facts summary").click()
        self.fill("discount", "10")
        self.submit()
        expect(p.locator(".account-row").last).to_contain_text("Cedar Books")
        expect(p.locator(".statusbar")).to_contain_text("1 need you")
        self.click("Agent activity")
        expect(p.locator(".notch-content")).to_contain_text("Out-of-date note")
        self.click("Review", p.locator(".notch-content"))
        expect(self.dialog.locator(".note-values")).to_contain_text("15%")
        self.dialog.locator('[data-cmd=source]').click()
        expect(self.dialog).to_contain_text("Original text")
        self.click("Close", self.dialog)
        self.click("Canvas")
        target = p.locator(".attention-tickets .ticket").filter(has_text="Out-of-date note")
        target.press("Enter")
        expect(self.dialog).to_contain_text("Cedar Books gets 10% off.")
        self.click("Update the note", self.dialog)
        expect(target).to_have_count(0)
        self.server.stop()
        self.server.start()
        p.reload()
        expect(p.locator('[data-widget="Needs you"]')).to_contain_text("Nothing needs you yet")
        self.assertEqual(next(n for n in self.entries("knowledge") if n["id"] == note["id"])["text"],
                         "Cedar Books gets 10% off.")
        p.keyboard.press("Control+k")
        p.locator(".palette input").fill("Book fair")
        p.locator('.palette [data-cmd="knowledge"]').click()
        self.click("Earlier versions", self.dialog)
        self.dialog.locator("summary").first.click()
        expect(self.dialog).to_contain_text("15%")
        self.click("Restore this version", self.dialog)
        self.submit()
        expect(self.dialog).to_contain_text("Cedar Books gets 15% off.")
        self.click("Close", self.dialog)
        self.assertFalse(self.entries("noteCheck"))

    def test_external_change_closes_comparison_and_discard_changes_only_viewer(self):
        self.seed("canvas")
        note = self.server.act(self.wid, "brain.add", text="Cedar Books budget is $400.")
        account = self.server.act(self.wid, "brain.add", title="Cedar Books", slot="Accounts",
                                  area="Customers", text="Budget: $500", scope="workspace")
        chip = self.p.locator(".attention-tickets .ticket")
        expect(chip).to_contain_text("Out-of-date note")
        expect(self.p.locator("[data-cmd=show-later]")).to_have_count(0)
        chip.click()
        expect(self.dialog).to_contain_text("$500")
        self.server.act(self.wid, "brain.edit", **rev(account), title="Cedar Books", slot="Accounts",
                        area="Customers", text="Budget: $600")
        expect(self.dialog).not_to_be_visible()
        chip.click()
        expect(self.dialog).to_contain_text("$600")
        self.click("Discard", self.dialog)
        expect(chip).to_have_count(0)
        self.p.reload()
        expect(self.p.locator(".dash-grid")).to_be_visible()
        expect(chip).to_have_count(0)
        self.assertEqual(next(k for k in self.entries("knowledge") if k["id"] == note["id"]), note)
