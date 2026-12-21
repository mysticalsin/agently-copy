import re

from playwright.sync_api import expect

from tests.ui_base import BrowserCase


class BrainScreens(BrowserCase):
    def section(self, name):
        self.p.locator(".brain-nav").get_by_role("button", name=re.compile("^" + name)).click()

    def test_draft_tabs_source_review_provenance_and_search(self):
        self.seed("brain")
        p = self.p
        self.section("Playbooks")
        p.get_by_role("button", name="Add it", exact=True).first.click()
        expect(self.dialog.locator(".knowledge-context")).to_contain_text("repeatable job")
        expect(self.dialog.locator("[type=submit]")).to_be_disabled()
        self.fill("text", "Keep this while switching")
        for name in ("Webpage", "Document", "Image", "Memory"):
            self.click(name, self.dialog)
        expect(self.dialog.locator("textarea[name=text]")).to_have_value("Keep this while switching")
        self.click("Document", self.dialog)
        self.dialog.locator("[data-type=Document] input").set_input_files({
            "name": "Moonberry.md", "mimeType": "text/markdown", "buffer": b"Moonberry renewals close Friday."
        })
        self.dialog.locator("select[name=access]").select_option("private")
        self.submit()
        expect(p.locator(".review-card")).to_contain_text("Moonberry renewals")
        item = self.entries("knowledge")[0]
        self.assertEqual((item["scope"], item["state"]), ("private", "pending"))
        self.assertEqual(item["slot"], "How to do the work")
        self.click("Not right")
        expect(p.locator(".rejected")).to_be_visible()
        self.assertEqual(self.entries("knowledge")[0]["state"], "rejected")
        p.locator(".rejected summary").click()
        p.locator(".rejected button").click()
        self.click("Edit", self.dialog)
        self.fill("text", "Moonberry renewals close Thursday.")
        self.submit()
        expect(self.dialog.locator(".knowledge-copy")).to_have_text("Moonberry renewals close Thursday.")
        self.assertEqual(self.entries("knowledge")[0]["state"], "pending")
        self.click("Keep it", self.dialog)
        expect(self.dialog).not_to_be_visible()
        self.assertEqual(self.entries("knowledge")[0]["state"], "approved")
        p.keyboard.press("Control+k")
        p.get_by_role("searchbox").fill("Moonberry")
        self.dialog.locator("[data-cmd=knowledge]").click()
        self.dialog.locator("[data-cmd=source]").click()
        self.dialog.locator("summary").click()
        expect(self.dialog.locator("pre")).to_have_text("Moonberry renewals close Friday.")
        self.click("Disable", self.dialog)
        expect(self.dialog.get_by_text("Disabled", exact=True).first).to_be_visible()
        self.click("Enable", self.dialog)
        expect(self.dialog.get_by_text("Enabled", exact=True)).to_be_visible()
        self.click("Change access", self.dialog)
        self.dialog.locator("[name=audience]").select_option("workspace")
        self.submit()
        expect(self.dialog.locator(".knowledge-line")).to_contain_text("pending")
        self.assertEqual(self.entries("artifact")[0]["scope"], "workspace")
        self.click("Remove source", self.dialog)
        self.submit()
        expect(self.dialog).not_to_be_visible()
        self.assertEqual(self.entries("knowledge"), [])
        self.assertEqual(len(self.entries("artifact")), 1)

    def test_add_contact_import_and_org(self):
        self.seed("brain")
        p = self.p
        self.section("Sources")
        p.locator("[data-key='brain/sources/company']").click()
        self.click("Add a person")
        self.fill("title", "River")
        self.fill("text", "Coordinates the local garden club.")
        self.dialog.locator("[name=slot]").select_option("Partners")
        self.submit()
        expect(p.locator(".brain-directory .knowledge-line")).to_contain_text("River")
        p.get_by_role("searchbox").fill("local")
        p.locator("[data-key=Team]").click()
        expect(p.get_by_text("No matching people.")).to_be_visible()
        p.locator("[data-key=Partners]").click()
        expect(p.locator(".knowledge-line")).to_contain_text("River")
        self.section("Overview")
        p.get_by_role("button", name="Add a source", exact=True).first.click()
        self.dialog.get_by_role("searchbox").fill("Claude")
        self.dialog.get_by_role("searchbox").press("Enter")
        self.fill("memories", "- One local fact\n- One local fact\n- Another memory")
        self.submit()
        expect(p.locator(".import-notice")).to_contain_text("2 new · 1 skipped")
        expect(p.locator(".review-card")).to_have_count(2)
        self.click("Dismiss", p.locator(".import-notice"))
        self.section("Org chart")
        expect(p.locator(".org-person")).to_have_count(1)
        p.locator(".org-person").click()
        expect(p.locator(".org-chain")).to_have_text("owner")
        self.click("Move Linus to someone else")
        expect(self.dialog).to_contain_text("Ownership and permissions stay the same.")

    def test_private_folder_and_disabled_website(self):
        self.seed("brain/sources")
        p = self.p
        p.locator("[data-cmd=folder-source]").click()
        folder = self.db.parent / "samples"
        folder.mkdir()
        (folder / "example.txt").write_text("Notes from a meeting")
        (folder / "credentials.txt").write_text("Ignored example")
        self.dialog.locator("input[type=file]").set_input_files(folder)
        expect(self.dialog.locator(".folder-list input")).to_have_count(1)
        self.dialog.locator(".folder-list input").check()
        self.submit()
        expect(p.locator(".review-card")).to_have_count(1)
        item = self.entries("source")[0]
        self.assertEqual((item["folder"], item["scope"]), ("samples", "private"))
        self.section("Sources")
        self.click("Add a source")
        self.dialog.locator("[data-key='||Webpage']").click()
        self.fill("url", "https://example.invalid/notes")
        self.submit()
        expect(self.dialog.get_by_role("alert")).to_contain_text("isn’t enabled")
        self.assertEqual(len(self.entries("source")), 1)
