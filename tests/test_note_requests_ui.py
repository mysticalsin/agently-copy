from playwright.sync_api import expect

from tests.base import rev
from tests.ui_base import BrowserCase


class NoteChat(BrowserCase):
    def setUp(self):
        super().setUp()
        self.seed(dock=True)
        self.main = self.p.locator(".conversation").first
        self.note = self.server.act(self.wid, "brain.add", title="Venue", text="The Cedar Fair is in the south hall.")

    def send(self, text, surface=None):
        area = surface or self.main
        editor = area.locator(".composer textarea")
        editor.fill(text)
        editor.press("Enter")
        expect(area.locator(".sent").last).to_have_text(text)

    def test_floating_correction_edit_in_main_restart_confirm_and_forget(self):
        self.click("Chat with Linus")
        floating = self.p.locator(".float-chat")
        self.send("/search Cedar", floating)
        expect(floating.locator(".source-link")).to_contain_text("Venue")
        self.send("That's wrong, it's in the east hall.", floating)
        expect(floating.locator(".request")).to_contain_text("in the east hall")
        self.click("Close floating chat")
        expect(self.main.locator(".request")).to_contain_text("in the south hall")
        self.click("Edit", self.main)
        self.fill("text", "Cedar Fair moved to the east hall.")
        self.submit()
        expect(self.main.locator(".request")).to_contain_text("moved to the east hall")
        self.server.stop()
        self.server.start()
        self.p.reload()
        self.main.locator(".request").press("Control+Enter")
        expect(self.main.locator(".response").last).to_contain_text("I updated the note")
        self.click("Venue", self.main)
        expect(self.dialog).to_contain_text("Cedar Fair moved to the east hall.")
        self.click("Close", self.dialog)

        self.send("Forget Venue")
        self.main.locator(".request").press("Control+Enter")
        expect(self.dialog).to_contain_text("can’t undo")
        self.click("Keep note", self.dialog)
        self.assertEqual(self.entries("knowledge")[0]["text"], "Cedar Fair moved to the east hall.")
        self.click("Forget…", self.main)
        self.click("Forget permanently", self.dialog)
        expect(self.main.locator(".response").last).to_contain_text("gone from the Brain")
        self.assertFalse(self.entries("knowledge"))
        self.assertFalse(self.entries("source"))
        self.p.reload()
        expect(self.main).to_contain_text("Source unavailable")
        expect(self.main).to_contain_text("Output removed or unavailable")
        self.assertEqual(len(self.entries("job")), 3)

    def test_changing_the_target_invalidates_modal_and_disables_stale_choice(self):
        self.send("/forget Venue")
        self.click("Forget…", self.main)
        self.server.act(self.wid, "brain.edit", **rev(self.note), text="Tomorrow", title="Venue")
        expect(self.dialog).not_to_be_visible()
        expect(self.main.locator(".request")).to_contain_text("changed or is unavailable")
        expect(self.main.locator(".request [data-cmd=approve]")).to_have_count(0)
        self.main.locator(".request").press("Escape")
        expect(self.main).to_contain_text("Declined")
        self.assertEqual(self.entries("knowledge")[0]["text"], "Tomorrow")

    def test_full_original_must_be_reviewed_before_deletion(self):
        self.server.act(self.wid, "brain.edit", **rev(self.note), title="Venue",
                        text="\n".join("Venue " + str(i) for i in range(150)))
        self.send("/forget Venue")
        self.click("Show all", self.main)
        delete = self.dialog.get_by_role("button", name="Forget…")
        expect(delete).to_be_disabled()
        self.dialog.locator("pre").press("End")
        expect(delete).to_be_enabled()
        delete.click()
        expect(self.dialog).to_contain_text("can’t undo")
        self.p.keyboard.press("Escape")
        self.main.locator(".request").press("Escape")
        expect(self.main).to_contain_text("Declined")
        self.assertEqual(len(self.entries("knowledge")), 1)
