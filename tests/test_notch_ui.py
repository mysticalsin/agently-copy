"""Keyboard and cross-window checks for in-window cards. No desktop grants."""

from playwright.sync_api import expect

from tests.base import rev
from tests.ui_base import BrowserCase


class NotchUI(BrowserCase):
    def setUp(self):
        super().setUp()
        self.seed(notch=True, showIdle=True)
        self.chat = self.p.locator(".conversation")
        self.box = self.chat.locator(".composer textarea")
        self.notch = self.p.locator(".notch")
        self.trigger = self.notch.locator(".notch-trigger")

    def test_dismiss_restore_edit_and_review_never_change_an_approval(self):
        p = self.p
        self.box.fill("/page Reserve | Open at noon.")
        self.box.press("Enter")
        expect(self.chat.locator(".request")).to_be_visible()
        before = self.entries("job")[0]
        self.box.focus()
        p.keyboard.press("Alt+Space")
        dismiss = self.notch.get_by_role("button", name="Dismiss", exact=True)
        dismiss.press("Enter")
        show = self.notch.get_by_role("button", name="Dismissed · 1")
        expect(show).to_be_focused()
        expect(self.notch).not_to_contain_text("Reserve")
        expect(p).to_have_title("(1) Studio · Agently Local")
        self.assertEqual(self.entries("job"), [before])
        p.keyboard.press("Escape")
        expect(self.box).to_be_focused()
        self.server.stop()
        self.server.start()
        p.goto(self.server.url + "#canvas")
        expect(p.locator(".ticket")).to_contain_text("Linus")
        p.keyboard.press("Alt+Space")
        show.press("Enter")
        expect(self.notch).to_contain_text("Reserve")
        self.click("Restore", self.notch)
        review = self.notch.get_by_role("button", name="Review")
        expect(review).to_be_focused()
        expect(self.trigger).to_have_accessible_description("1 waiting")
        dismiss.click()
        expect(show).to_be_visible()
        self.server.act(self.wid, "job.respond", **rev(before), choice="edit", text="After 1 PM.", name="Reserve")
        expect(show).to_have_count(0)
        expect(dismiss).to_be_visible()
        review.press("Enter")
        expect(self.notch.locator(".notch-content")).to_have_count(0)
        expect(self.chat.locator(".request")).to_contain_text("After 1 PM.")
        self.assertFalse(self.entries("artifact"))
        self.click("No", self.chat)
        expect(p).to_have_title("Studio · Agently Local")
        self.assertFalse(self.entries("artifact"))

    def test_question_requires_review_and_no_browser_permission_is_requested(self):
        p = self.p
        self.box.fill("/file Reserve.txt")
        self.box.press("Enter")
        expect(self.chat.locator(".request")).to_be_visible()
        p.keyboard.press("Alt+Space")
        expect(self.notch.get_by_role("button", name="Dismiss")).to_have_count(0)
        expect(self.notch).to_contain_text("Reserve.txt")
        self.click("Review", self.notch)
        expect(self.chat.locator(".request")).to_be_visible()
        self.assertEqual(self.entries("job")[0]["wait"], "question")
        self.assertFalse(self.server.get("w/" + self.wid)["notch"]["reminded"])

    def test_completion_has_a_short_line_and_a_longer_expanded_view(self):
        p = self.p
        p.clock.install()
        self.box.fill("/today")
        self.box.press("Enter")
        expect(self.trigger.locator(".notch-line")).to_contain_text("completed")
        p.clock.fast_forward(3500)
        expect(self.trigger.locator(".notch-line")).to_have_count(0)
        p.keyboard.press("Alt+Space")
        expect(self.notch.locator(".notch-row")).to_contain_text("/today")
        p.clock.fast_forward(12000)
        expect(self.notch).to_contain_text("No current activity")

    def test_failure_keeps_the_reason_visible_longer(self):
        p = self.p
        p.clock.install()
        self.box.fill("/unknown-command")
        self.box.press("Enter")
        expect(self.chat.locator(".danger")).to_be_visible()
        expect(self.trigger.locator(".notch-line")).to_contain_text("Unknown tool")
        p.clock.fast_forward(3500)
        expect(self.trigger.locator(".notch-line")).to_be_visible()
        p.clock.fast_forward(7500)
        expect(self.trigger.locator(".notch-line")).to_have_count(0)
