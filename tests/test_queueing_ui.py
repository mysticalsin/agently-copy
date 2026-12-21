import fcntl

from playwright.sync_api import expect

from app.server import configuration
from app.store import Database
from app.worker import Worker
from tests.ui_base import BrowserCase


class JobOrder(BrowserCase):
    def test_reason_per_turn_cancel_only_one_and_restart(self):
        p = self.p
        self.seed()
        self.server.stop()
        with open(str(self.db)+".worker", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.server.start()
            worker = Worker(Database(self.db), configuration())
            self.addCleanup(worker.close)
            p.reload()
            field = p.locator(".composer textarea")
            field.fill("/page Trail | Keep this draft")
            field.press("Enter")
            turns = p.locator(".turn")
            expect(turns).to_have_count(1)
            worker.tick()
            expect(field).to_have_attribute("placeholder", "Queue a message for when Linus finishes")
            field.fill("/today")
            field.press("Enter")
            expect(turns).to_have_count(2)
            expect(turns.last.get_by_role("status")).to_contain_text("Waiting for the previous reply")
            expect(turns.first.get_by_role("status")).to_contain_text("Thinking")
            stop = turns.last.get_by_role("button", name="Stop")
            stop.focus()
            expect(stop).to_be_focused()
            stop.press("Enter")
            expect(turns.last).to_have_attribute("aria-label", "Linus · cancelled")
            expect(turns.first).to_have_attribute("aria-label", "Linus · running")
            self.server.stop()
        self.server.start()
        p.reload()
        expect(turns.first.get_by_role("region", name="Approval required")).to_contain_text("Keep this draft")
        expect(turns.last).to_have_attribute("aria-label", "Linus · cancelled")
        self.click("No", turns.first)
        expect(turns.first).to_have_attribute("aria-label", "Linus · denied")
        self.assertFalse(self.entries("artifact"))
