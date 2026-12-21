"""Export progress and downloads use the same local data as the app."""

import fcntl
import json
from zipfile import ZipFile

from playwright.sync_api import expect

from tests.ui_base import BrowserCase


class ExportScreen(BrowserCase):
    def test_export_queue_restart_download_and_removal(self):
        self.seed("settings/privacy")
        self.server.act(self.wid, "artifact.create", name="Field notes", text="# Open hours\nNine to five")
        self.server.stop()
        # Prevent the real dispatcher from starting a build until after a
        # restart. The UI should remain usable with pending work.
        with open(str(self.db)+".worker", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.server.start()
            self.p.reload()
            self.click("Request export", self.p.locator(".settings-page"))
            expect(self.dialog).to_contain_text("without encryption")
            self.click("Request export", self.dialog)
            expect(self.dialog).to_contain_text("Queued")
            self.click("Close", self.dialog)
            self.p.reload()
            self.click("View progress")
            expect(self.dialog).to_contain_text("Queued")
            self.server.stop()
        self.server.start()
        expect(self.dialog.get_by_role("link", name="Download ZIP")).to_be_visible(timeout=8500)
        with self.p.expect_download() as event:
            self.dialog.get_by_role("link", name="Download ZIP").click()
        self.assertEqual(event.value.suggested_filename, "local-data.zip")
        with ZipFile(event.value.path()) as archive:
            self.assertIsNone(archive.testzip())
            file = next(f for f in archive.namelist() if f.endswith("Field-notes.md"))
            self.assertEqual(archive.read(file), b"# Open hours\nNine to five")
        with self.p.expect_download() as event:
            self.click("Download JSON", self.dialog)
        data = json.loads(event.value.path().read_bytes())
        self.assertTrue(any(item.get("name") == "Field notes" for item in data["records"]))
        other = self.new_tab()
        other.goto(self.server.url+"#settings/privacy")
        self.click("Download", other.locator(".settings-page"))
        expect(other.get_by_role("link", name="Download ZIP")).to_be_visible()
        self.click("Remove export", self.dialog)
        self.submit()
        expect(self.dialog).to_have_count(0)
        expect(other.get_by_role("link", name="Download ZIP")).to_have_count(0)
        self.assertEqual(self.server.get("exports")["state"], "none")
        self.assertTrue(any(a["name"] == "Field notes" for a in self.entries("artifact")))

    def test_export_can_be_cancelled_without_removing_data(self):
        self.seed("settings/privacy")
        self.server.stop()
        with open(str(self.db)+".worker", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.server.start()
            self.p.reload()
            self.click("Request export")
            self.click("Request export", self.dialog)
            self.click("Cancel export", self.dialog)
            self.submit()
            expect(self.dialog).to_have_count(0)
            expect(self.p.get_by_role("button", name="Request export")).to_be_visible()
            self.assertEqual(self.server.get("exports")["state"], "none")
            self.assertTrue(self.entries("agent"))
