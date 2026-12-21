from playwright.sync_api import expect

from tests import sample_documents as sample
from tests.ui_base import BrowserCase


class DocumentUI(BrowserCase):
    def upload(self, *names):
        self.seed("artifacts")
        self.click("More")
        self.choose("Upload files…")
        self.dialog.locator("[type=file]").set_input_files([sample.upload(name) for name in names])
        self.submit()
        expect(self.p.locator(".file-open")).to_have_count(len(names))

    def open(self, name):
        self.p.locator(".file-open").filter(has_text=name).click()

    def test_pdf_reading_zoom_text_retry_keyboard_and_download(self):
        self.upload("notes.pdf")
        p = self.p
        p.route("**/preview/**", lambda route: route.abort(), times=1)
        self.open("notes.pdf")
        expect(self.dialog.get_by_role("alert")).to_contain_text("Offline")
        self.click("Retry")
        image = p.get_by_role("img", name="Page 1 of 2 of notes.pdf")
        expect(image).to_be_visible()
        self.assertGreater(image.evaluate("i=>i.naturalWidth"), 1000)
        original = image.bounding_box()["width"]
        self.click("Zoom in")
        self.assertAlmostEqual(image.bounding_box()["width"], original * 1.2, delta=1)
        self.click("120%")
        self.assertEqual(image.bounding_box()["width"], original)
        p.keyboard.press("PageDown")
        expect(p.get_by_role("img", name="Page 2 of 2 of notes.pdf")).to_be_visible()
        expect(self.dialog.get_by_role("button", name="Next page")).to_be_disabled()
        self.click("Text")
        expect(self.dialog.locator("pre")).to_contain_text("Lake entries")
        self.click("Preview")
        self.click("Previous page")
        expect(image).to_be_visible()
        with p.expect_download() as download:
            self.dialog.get_by_role("link", name="Download").click()
        self.assertEqual(sample.pdf(), download.value.path().read_bytes())
        p.keyboard.press("Escape")
        expect(self.dialog).not_to_be_visible()
        expect(p.locator(".file-open")).to_be_focused()

    def test_xlsx_csv_filtered_cells_hidden_sheet_and_sizing(self):
        self.upload("walks.xlsx", "samples.csv")
        p = self.p
        self.open("walks.xlsx")
        expect(self.dialog.get_by_role("cell", name="=SUM(B2:C2)")).to_be_visible()
        expect(self.dialog.get_by_role("rowheader", name="7")).to_be_visible()
        expect(self.dialog.locator(".sheet-grid")).not_to_contain_text("Hidden")
        query = self.dialog.get_by_role("searchbox")
        query.fill("pine")
        expect(self.dialog.locator("tbody tr:visible")).to_have_count(1)
        query.press("ArrowLeft")
        expect(self.dialog.locator(".sheet-grid")).to_contain_text("Pine Ridge")
        self.click("Next sheet")
        expect(self.dialog.locator(".document-tools")).to_contain_text("Routes · Sheet 2 of 2")
        expect(self.dialog.get_by_role("cell", name="Creek")).to_be_visible()
        expect(self.dialog.get_by_role("button", name="Next sheet")).to_be_disabled()
        p.keyboard.press("PageUp")
        expect(self.dialog.locator(".document-tools")).to_contain_text("Weekend")
        p.set_viewport_size({"width": 400, "height": 780})
        expect(self.dialog.locator(".sheet-scroll")).to_be_visible()
        self.assertTrue(self.dialog.evaluate("el=>el.scrollWidth<=el.clientWidth"))
        p.keyboard.press("Escape")
        self.open("samples.csv")
        expect(self.dialog.get_by_role("cell", name="<b>Trail</b>")).to_be_visible()
        expect(self.dialog.locator(".sheet-grid b")).to_have_count(0)

    def test_deck_and_word_file_navigation_and_late_reply(self):
        self.upload("routes.pptx", "walks.docx")
        p = self.p
        held = []
        p.route("**/preview/**", lambda route: held.append(route), times=1)
        self.open("walks.docx")
        expect(self.dialog.locator(".reader-wait")).to_be_visible()
        expect(self.dialog.get_by_role("button", name="Next file")).to_be_enabled()
        p.keyboard.press("ArrowRight")
        expect(self.dialog.locator(".deck-slide h2")).to_have_text("Exploring Pine Ridge")
        self.assertEqual(len(held), 1)
        held[0].continue_()
        self.click("Next slide")
        expect(self.dialog.locator(".placed")).to_contain_text("Lake path")
        expect(self.dialog.locator(".word-document")).to_have_count(0)
        self.click("Next slide")
        self.dialog.locator(".deck-notes summary").click()
        expect(self.dialog.get_by_role("cell", name="9 AM")).to_be_visible()
        expect(self.dialog.locator(".deck-notes p")).to_contain_text("waterproof")
        p.keyboard.press("ArrowLeft")
        expect(self.dialog.get_by_role("heading", name="Meeting points")).to_be_visible()
        expect(self.dialog.get_by_role("cell", name="Boathouse")).to_be_visible()
        self.assertIn("What to bring", self.dialog.aria_snapshot())
        word = next(i for i in self.entries("artifact") if i["name"] == "walks.docx")
        self.server.act(self.wid, "artifact.edit", id=word["id"], version=word["version"], name="Renamed")
        expect(self.dialog.locator(".word-document")).to_have_count(0)
        self.click("Reload")
        expect(self.dialog.locator(".word-document")).to_be_visible()
        expect(self.dialog.locator("#dialog-title")).to_have_text("Renamed")
