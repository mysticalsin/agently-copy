from playwright.sync_api import expect

from tests.ui_base import BrowserCase


class FolderOutputUI(BrowserCase):
    def prepare(self):
        self.root = self.db.parent / "ready"
        self.root.mkdir()
        self.server.stop()
        self.server.extra = ("--brain-folder", f"Board={self.root}", "--save-folder", "Board")
        self.server.start()
        self.seed()
        spec = self.server.post(f"w/{self.wid}/folder-files", name="Board")
        self.server.act(self.wid, "folder.connect", name="Board", binding=spec["binding"], rules={"/": True})
        self.p.goto(self.server.url + "#brain/folders")
        expect(self.p.locator(".folder-hub")).to_contain_text("Sync complete")
        self.p.goto(self.server.url + "#agents")
        self.composer = self.p.locator(".conversation .composer textarea")
        self.card = self.p.locator(".conversation .request").last

    def test_private_file_request_edit_restart_receipt_and_existing_file(self):
        self.prepare()
        p = self.p
        self.composer.fill("Bring water.")
        self.click("Add to message")
        self.choose("Save to a folder…")
        self.fill("filename", "../name")
        self.submit()
        expect(self.dialog.get_by_role("alert")).to_contain_text("simple name")
        self.fill("filename", "Ridge.txt")
        self.submit()
        expect(self.composer).to_have_value("/save Board | Ridge.txt | Bring water.")
        self.assertFalse(self.entries("job"))
        self.composer.press("Enter")
        expect(self.card).to_contain_text("Create Ridge.txt in Board?")
        self.click("Edit", self.card)
        self.fill("text", "Pack a coat.")
        self.submit()
        expect(self.card).to_contain_text("Pack a coat.")
        self.assertEqual(list(self.root.iterdir()), [])
        self.server.stop()
        self.server.start()
        p.reload()
        self.click("Create file", self.card)
        turn = p.locator(".conversation .turn").last
        expect(turn).to_contain_text("Created Ridge.txt in Board")
        file = self.root / "Ridge.txt"
        self.assertEqual(file.read_text(), "Pack a coat.")
        self.click("Ridge.txt", turn)
        expect(self.dialog.locator(".preview-frame")).to_contain_text("Pack a coat.")
        p.keyboard.press("Escape")
        self.click("Receipt", turn)
        expect(self.dialog.locator(".receipt")).to_contain_text("12 bytes")
        self.click("Board", self.dialog)
        expect(p.locator(".folder-hub")).to_contain_text("Saved from chat")
        p.locator(".folder-hub [data-cmd=receipt]").click()
        self.click("Open conversation", self.dialog)
        self.composer.fill("/save Board | Ridge.txt | Replacement")
        self.composer.press("Enter")
        self.click("Create file", self.card)
        expect(turn).to_contain_text("already exists")
        self.assertEqual(file.read_text(), "Pack a coat.")
        self.assertEqual(self.entries("knowledge")[0]["state"], "pending")

    def test_folder_disabled_while_reviewing_and_floating_denial(self):
        self.prepare()
        self.server.act(self.wid, "settings", group="personal", values={"dock": True})
        self.composer.fill("/save Board | Notice.md | First")
        self.composer.press("Enter")
        expect(self.card).to_contain_text("Notice.md")
        self.click("Chat with Linus")
        floating = self.p.locator(".float-chat")
        expect(floating.locator(".request")).to_contain_text("Notice.md")
        self.click("No", floating.locator(".request"))
        expect(floating.locator(".turn").last).to_contain_text("Declined")
        self.click("Close floating chat", floating)
        expect(self.p.locator(".turn").last).to_contain_text("Declined")
        self.click("Retry", self.p.locator(".turn").last)
        expect(self.card).to_contain_text("Notice.md")
        folder = self.entries("folder")[0]
        self.server.act(self.wid, "folder.control", id=folder["id"], version=folder["version"], mode="pause")
        expect(self.card).to_contain_text("folder changed")
        expect(self.card.get_by_role("button", name="Create file")).to_have_count(0)
        self.click("No", self.card)
        self.assertEqual(list(self.root.iterdir()), [])
