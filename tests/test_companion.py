"""A separate, real Chromium Document Picture-in-Picture window."""

from playwright.sync_api import expect

from tests.ui_base import BrowserCase


class Companion(BrowserCase):
    def setUp(self):
        super().setUp()
        # Chromium stalls auxiliary-window requests under Playwright fetch
        # interception. The app's same-origin CSP still applies. Observe
        # requests and fail if either document loads outside the local app.
        self.p.context.unroute_all()
        self.p.context.on("request", lambda req: self.errors.append("Unexpected non-local request")
                          if not req.url.startswith(self.server.url) else None)
        self.seed(dock=True)
        if not self.p.evaluate("typeof window.documentPictureInPicture?.requestWindow === 'function'"):
            self.skipTest("Browser lacks Document Picture-in-Picture")

    def pop(self, menu=True):
        with self.p.context.expect_page(timeout=6000) as created:
            if menu:
                self.click("Conversation menu")
                self.choose("Above other apps")
            else:
                self.click("Above other apps")
        mini = created.value
        mini.on("pageerror", lambda err: self.errors.append(str(err)))
        mini.set_default_timeout(5000)
        mini.set_viewport_size({"width": 456, "height": 560})
        expect(mini.locator(".float-chat")).to_be_visible()
        box = mini.locator(".float-chat").bounding_box()
        self.assertEqual((box["width"], box["height"]), (380, 540))
        return mini

    def test_second_window_draft_messages_return_and_switch(self):
        main = self.p.locator(".conversation textarea")
        main.fill("Shared draft")
        self.click("Chat with Linus")
        mini = self.pop()
        expect(self.p.locator(".float-chat")).to_have_count(0)
        expect(self.p.locator(".agent-dock")).to_have_count(0)
        field = mini.locator(".float-chat textarea")
        expect(field).to_have_value("Shared draft")
        field.fill("/today")
        expect(main).to_have_value("/today")
        field.press("Enter")
        expect(field).to_have_value("")
        expect(main).to_have_value("")
        expect(mini.locator(".turn .response")).to_contain_text("completed today")
        self.assertEqual(len(self.entries("job")), 1)
        self.click("Conversation menu", mini)
        with mini.expect_event("close"):
            mini.get_by_role("menuitem", name="Open in Agently").click()
        expect(self.p.locator(".agent-dock")).to_be_visible()
        expect(self.p.locator(".turn .response")).to_contain_text("completed today")
        self.click("Settings")
        self.click("Agent dock", self.p.locator(".settings-menu"))
        mini = self.pop(menu=False)
        expect(mini.locator(".turn .response")).to_contain_text("completed today")
        self.server.post("workspaces", name="Other")
        self.p.locator(".workspace").click()
        with mini.expect_event("close"):
            self.choose("Other")
        expect(self.p.locator(".workspace")).to_have_text("Other")
        expect(self.p.locator(".turn")).to_have_count(0)
        expect(self.p.locator(".agent-dock")).to_be_visible()

    def test_agent_review_and_close_from_main_window(self):
        self.server.act(self.wid, "agent.hire", name="Planner", purpose="Write trail plans.")
        expect(self.p.locator('.roster-row')).to_contain_text('Planner')
        self.click("Pin an agent")
        self.choose("Planner")
        self.click("Chat with Planner")
        mini = self.pop()
        expect(mini.locator(".float-chat")).to_have_accessible_name("Planner floating chat")
        field = mini.locator("textarea")
        field.fill("/page Expedition | Meet at dawn")
        field.press("Enter")
        expect(mini.locator(".request")).to_contain_text("Meet at dawn")
        self.assertFalse(self.entries("artifact"))
        self.click("Save page", mini)
        expect(mini.locator(".response")).to_contain_text("Saved Expedition")
        self.assertEqual(len(self.entries("artifact")), 1)
        field.fill("Check footwear")
        with mini.expect_event("close"):
            self.click("Return dock")
        self.click("Chat with Planner")
        expect(self.p.locator(".float-chat textarea")).to_have_value("Check footwear")
        expect(self.p.locator(".float-chat .response")).to_contain_text("Saved Expedition")
