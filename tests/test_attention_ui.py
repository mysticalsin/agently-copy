"""Live Canvas decisions, accessible compact layout and the profile-zone timeline."""

from datetime import datetime, timezone

from playwright.sync_api import expect

from tests.test_mail import NOTE
from tests.ui_base import BrowserCase


class Attention(BrowserCase):
    def setUp(self):
        super().setUp()
        self.p.set_viewport_size({"width": 1260, "height": 985})
        # Keep the schedule comfortably in the future and the jobs on the same
        # local day, even when this suite crosses midnight on the server.
        self.zone = f"Etc/GMT{datetime.now(timezone.utc).hour - 11:+d}"
        self.seed("canvas", zone=self.zone)
        self.agent = self.server.act(self.wid, "agent.hire", name="Reader", purpose="Review notes.")
        self.threads = [item["id"] for item in self.entries("thread")]
        self.widget = self.p.locator('[data-widget="Needs you"]')

    def prepare(self, index, thread=0):
        return self.server.act(self.wid, "mail.prepare", thread=self.threads[thread],
                               **{**NOTE, "subject": f"Hours {index}"})

    def test_keyboard_mouse_order_live_refresh_restart_and_reset(self):
        p = self.p
        for index in range(3):
            self.prepare(index, index % 2)
        other = self.new_tab()
        other.goto(self.server.url+"#canvas")
        secondary = other.locator(".attention-tickets .draft-ticket")
        items = self.widget.locator(".ranked-row")
        expect(items).to_have_count(3)
        initial = self.server.get("w/"+self.wid)["inbox"]["ids"]
        before = [item["proposal"]["name"] for key in initial for item in self.entries("job") if item["id"] == key]
        review = items.nth(1).get_by_role("button", name="Review")
        review.press("Alt+ArrowUp")
        expect(items.first).to_contain_text(before[1])
        expect(items.first.get_by_role("button", name="Review")).to_be_focused()
        expect(secondary.first).to_contain_text(before[1])
        items.last.drag_to(items.first)
        expect(items.first).to_contain_text(before[2])
        expect(secondary.first).to_contain_text(before[2])
        self.server.stop()
        self.server.start()
        p.reload()
        expect(items.first).to_contain_text(before[2])
        self.click("Needs you options")
        self.choose("Change order")
        self.click("Move down "+before[2], self.dialog)
        expect(self.dialog.locator(".ranked-row").first).to_contain_text(before[1])
        expect(self.dialog.get_by_role("button", name="Move down "+before[2])).to_be_focused()
        self.click("Reset order and preferences", self.dialog)
        expect(items.first).to_contain_text(before[0])
        expect(secondary.first).to_contain_text(before[0])
        self.assertFalse(self.server.get("w/"+self.wid)["inbox"]["learned"])
        self.assertEqual([item["status"] for item in self.entries("job")], ["waiting"]*3)

    def test_narrow_gates_four_live_drafts_restore_group_and_review_from_roster(self):
        p = self.p
        for i in range(6):
            self.prepare(i, i % 2)
        expect(self.widget.locator(".ticket")).to_have_count(6)
        expect(self.widget.locator(".ticket:visible")).to_have_count(4)
        self.click("All", self.widget)
        expect(self.dialog.locator(".draft-ticket")).to_have_count(6)
        self.click("By agent", self.dialog)
        expect(self.dialog.locator("section h3")).to_have_count(2)
        item = self.prepare(6)
        expect(self.dialog.locator(".draft-ticket")).to_have_count(7)
        self.click("Draft options", self.dialog.locator(".draft-ticket").filter(has_text="Hours 6"))
        self.choose("Not now")
        expect(self.dialog.locator("[data-inbox=later]")).to_contain_text("Hours 6")
        p.keyboard.press("Escape")
        expect(self.widget).to_contain_text("Show 1 deferred")
        trigger = self.widget.locator(".needs-menu")
        p.mouse.move(0, 0)
        expect(trigger).to_have_css("opacity", "0")
        trigger.press("Enter")
        self.choose("How it ranks")
        self.click("Filtered, snoozed and handled", self.dialog)
        self.click("Restore", self.dialog)
        expect(self.dialog).to_contain_text("No drafts set aside.")
        self.click("Handled", self.dialog)
        expect(self.dialog).to_contain_text("Nothing handled yet.")
        p.keyboard.press("Escape")
        p.set_viewport_size({"width": 1728, "height": 1084})
        expect(self.widget.locator(".ticket:visible")).to_have_count(7)
        expect(self.widget.locator(".all-needs")).not_to_be_visible()
        self.click("Agents")
        p.locator(".roster-needs").press("Enter")
        expect(self.dialog.locator("[data-inbox=by-agent]")).to_be_visible()
        expect(self.dialog.locator("section h3")).to_have_count(2)
        self.click("Review", self.dialog.locator(".draft-ticket").filter(has_text="Hours 6"))
        expect(self.dialog).to_contain_text("Hours 6")
        self.click("Dismiss", self.dialog)
        expect(p.locator(".roster-needs")).to_contain_text("6")
        self.assertEqual(next(j for j in self.entries("job") if j["id"] == item["id"])["status"], "denied")
        self.click("Canvas")
        self.click("Needs you options")
        self.choose("Check now")
        expect(p.locator("#alerts")).to_contain_text("Updated from this workspace")
        self.click("Needs you options")
        self.choose("All")
        self.click("Handled", self.dialog)
        expect(self.dialog.locator(".ticket")).to_contain_text("Hours 6")
        self.dialog.locator(".ticket").press("Enter")
        expect(self.dialog).to_contain_text("Run receipt")

    def test_profile_day_hourly_occurrences_and_overlap_keep_every_block_reachable(self):
        p = self.p
        for i in range(5):
            self.prepare(i)
        item = self.server.act(self.wid, "schedule.save", agent=self.agent["id"], name="Check notes",
                               prompt="/today", zone=self.zone, frequency="Hourly", at="14:20", endHour=22)
        grid = p.locator('[data-widget="Today"]')
        blocks = grid.locator(".timeline-item")
        expect(blocks).to_have_count(14)
        rows = grid.locator(".time-row[role=group]")
        expect(rows).to_have_count(2)
        self.assertIn("2:20 pm", blocks.nth(5).get_attribute("aria-label"))
        self.assertIn("10:20 pm", blocks.last.get_attribute("aria-label"))
        overlaps = blocks.evaluate_all("""blocks => {
          const boxes = blocks.map(el=>el.getBoundingClientRect())
          return boxes.some((a,i)=>boxes.slice(i+1).some(b=>
            b.x<a.right && a.x<b.right && b.y<a.bottom && a.y<b.bottom))
        }""")
        self.assertFalse(overlaps)
        blocks.last.press("Enter")
        expect(self.dialog).to_contain_text("Check notes")
        p.keyboard.press("Escape")
        self.click("Day")
        self.choose("Agenda")
        expect(grid.locator(".draft-ticket")).to_have_count(5)
        upcoming = grid.locator('[data-key="' + item["id"] + '"]')
        expect(upcoming).to_have_count(9)
        expect(upcoming.first).to_contain_text("2:20 pm")
        expect(upcoming.last).to_contain_text("10:20 pm")
        self.click("Agenda")
        self.choose("Day")
        blocks.first.press("Enter")
        expect(p.locator(".turn").first).to_contain_text("Hours 0")
