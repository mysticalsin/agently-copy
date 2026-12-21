import re
import shutil
import unittest

from playwright.sync_api import expect

from tests.sample_documents import scan, sign
from tests.ui_base import BrowserCase


@unittest.skipUnless(shutil.which("tesseract"), "Requires existing local English Tesseract")
class TranscriptionUI(BrowserCase):
    def add(self, pdf=False):
        self.seed("brain/business")
        self.p.get_by_role("button", name="Add it").first.click()
        name = "Document" if pdf else "Image"
        self.click(name, self.dialog)
        self.dialog.locator(f"[data-type={name}] input").set_input_files({
            "name": "Travel.pdf" if pdf else "Board.png", "mimeType": "application/pdf" if pdf else "image/png",
            "buffer": scan() if pdf else sign()
        })
        self.dialog.locator("select[name=access]").select_option("private")
        self.submit()
        expect(self.p.locator(".review-card")).to_be_visible()

    def test_image_fail_retry_cancel_edit_review_persistence_and_source(self):
        self.add()
        p = self.p
        p.route("**/read-text", lambda route: route.abort(), times=1)
        self.click("Read text…")
        status = self.dialog.locator(".scan-source [role=status]")
        expect(status).to_contain_text("Offline")
        self.click("Retry", self.dialog)
        expect(self.dialog.locator("textarea")).to_have_value(re.compile("East Gate"))
        self.click("Enlarge original", self.dialog)
        source = self.dialog.locator(".scan-source")
        self.assertTrue(source.evaluate("el=>el.scrollWidth > el.clientWidth"))
        self.click("Fit original", self.dialog)
        self.assertTrue(source.evaluate("el=>el.scrollWidth === el.clientWidth"))
        self.click("Cancel", self.dialog)
        self.assertFalse(self.entries("knowledge")[0]["text"])
        self.click("Read text…")
        expect(self.dialog.locator("textarea")).to_have_value(re.compile("PINE RIDGE"))
        self.fill("text", "Pine Ridge, use the East Gate.")
        self.submit()
        expect(self.dialog).not_to_be_visible()
        expect(p.locator(".review-card")).to_contain_text("East Gate")
        self.assertEqual(self.entries("knowledge")[0]["state"], "pending")
        self.server.stop()
        self.server.start()
        p.reload()
        p.locator(".review-card [data-cmd=source]").click()
        self.dialog.locator("summary").click()
        expect(self.dialog.locator("pre")).to_have_text("Pine Ridge, use the East Gate.")
        p.keyboard.press("Escape")
        self.click("Keep it")
        expect(p.locator(".review-card")).to_have_count(0)
        self.assertEqual(self.entries("knowledge")[0]["state"], "approved")

    def test_page_corrections_remembered_after_changing_pages_and_rejection(self):
        self.add(pdf=True)
        self.click("Read text…")
        field = self.dialog.locator("textarea")
        expect(field).to_have_value(re.compile("PINE"))
        self.fill("text", "First gate")
        self.click("Next page")
        expect(field).to_have_value(re.compile("LAKE"))
        self.click("Previous page")
        expect(field).to_be_enabled()
        expect(field).to_have_value("First gate")
        self.submit()
        expect(self.dialog).not_to_be_visible()
        words = self.entries("knowledge")[0]["text"]
        self.assertIn("Page 1\nFirst gate\n\nPage 2\nLAKE", words)
        self.click("Not right")
        expect(self.p.locator(".review-card")).to_have_count(0)

    def test_lost_source_while_reading_closes_the_panel(self):
        self.add()
        p = self.p
        pending = []
        p.route("**/read-text", lambda route: pending.append(route), times=1)
        self.click("Read text…")
        expect(self.dialog.locator(".scan-source [role=status]")).to_contain_text("Reading")
        rec = self.entries("source")[0]
        self.server.act(self.wid, "source.toggle", id=rec["id"], version=rec["version"], enabled=False)
        expect(self.dialog).not_to_be_visible()
        pending[0].continue_()
        expect(p.locator(".review-card")).to_contain_text("Enable this source")
        self.assertFalse(self.entries("knowledge")[0]["text"])
