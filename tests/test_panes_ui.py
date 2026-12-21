"""The public guide describes up to eight independent desktop chats."""

from playwright.sync_api import expect

from tests.ui_base import BrowserCase


class Panes(BrowserCase):
    def setUp(self):
        super().setUp()
        self.seed()
        self.panes = self.p.locator(".panes .conversation")

    def hire(self, count):
        for n in range(1, count + 1):
            self.server.act(self.wid, "agent.hire", name=f"Guide {n}", purpose="Brief me on the trail.")
        expect(self.p.locator(".roster-row")).to_have_count(count)

    def row(self, index):
        return self.p.locator(".roster-row").filter(has_text=f"Guide {index}")

    def test_eight_composers_drag_modifier_keyboard_close_first_and_open_alone(self):
        self.hire(8)
        p = self.p
        self.row(1).drag_to(self.panes.first.locator(".transcript"))
        expect(self.panes).to_have_count(2)
        self.row(2).press("Shift+F10")
        self.choose("Open side by side")
        expect(self.panes).to_have_count(3)
        self.row(3).click(button="right")
        self.choose("Open side by side")
        for person in range(4, 8):
            self.row(person).click(modifiers=["Control"])
        expect(self.panes).to_have_count(8)
        for index, pane in enumerate(self.panes.all()):
            expect(pane.get_by_role("button", name="Open on its own")).to_be_visible()
            expect(pane.get_by_role("button", name="Close pane")).to_be_visible()
            pane.locator("textarea").fill(f"Notes {index}")
        self.row(8).click(modifiers=["Control"])
        expect(p.locator("#alerts")).to_contain_text("Up to eight")
        expect(self.panes).to_have_count(8)
        self.click("Close pane", self.panes.first)
        expect(self.panes).to_have_count(7)
        expect(self.panes.first).to_have_accessible_name("Guide 1")
        expect(self.panes.first.locator("textarea")).to_be_focused()
        for index, pane in enumerate(self.panes.all(), 1):
            expect(pane.locator("textarea")).to_have_value(f"Notes {index}")
        self.click("Open on its own", self.panes.nth(4))
        expect(self.panes).to_have_count(1)
        expect(self.panes.first).to_have_accessible_name("Guide 5")
        expect(self.panes.first.locator("textarea")).to_have_value("Notes 5")
        p.locator(".lead-card").click()
        expect(self.panes.first.locator("textarea")).to_have_value("Notes 0")
        self.assertFalse(self.entries("job"))

    def test_side_branch_in_second_pane_preserves_primary_and_its_draft(self):
        self.hire(1)
        self.row(1).click(modifiers=["Control"])
        first, other = self.panes.first, self.panes.nth(1)
        first.locator("textarea").fill("Waiting for the lead")
        other.locator("textarea").fill("Hold in main chat")
        self.click("Main chat", other)
        self.choose("New side chat")
        expect(other.locator(".branch-intro")).to_be_visible()
        expect(other.locator("textarea")).to_be_focused()
        expect(other.locator("textarea")).to_have_value("")
        other.locator("textarea").fill("/today")
        other.locator("textarea").press("Enter")
        expect(other.locator(".response")).to_contain_text("Today")
        self.click("Chat options", other)
        self.choose("Back to main chat")
        expect(other.locator("textarea")).to_have_value("Hold in main chat")
        expect(other.locator(".turn")).to_have_count(0)
        self.click("Main chat", other)
        self.choose("Side chat")
        expect(other.locator(".response")).to_contain_text("Today")
        expect(first.locator("textarea")).to_have_value("Waiting for the lead")
        self.click("Open on its own", other)
        expect(self.panes).to_have_count(1)
        expect(first.locator(".branch-intro")).to_be_visible()
        self.p.reload()
        expect(first.locator(".response")).to_contain_text("Today")
        [job] = self.entries("job")
        self.assertEqual(job["agentName"], "Guide 1")
        [side] = [t for t in self.entries("thread") if t["type"] == "side"]
        self.assertEqual((job["thread"], job["agent"]), (side["id"], side["target"]))

    def test_eight_pane_intros_and_composers_fit_the_reference_viewport(self):
        p = self.p
        p.set_viewport_size({"width": 1728, "height": 1084})
        for title in ("Company writer", "Research partner"):
            self.server.act(self.wid, "catalog.hire", template=title)
        self.server.act(self.wid, "room.save", name="Journal",
                        agents=[i["id"] for i in self.entries("agent")])
        for n in range(4):
            self.server.act(self.wid, "agent.hire", name=f"Guide {n}", purpose="Prepare a trail plan.")
        # Leave the first-job offer on both agents after setup. Their introductions
        # and the entire composer must still fit when all eight panes are open.
        for item in self.entries("agent"):
            for stage in ("apps", "schedule", "checks"):
                if item.get("setup") == stage:
                    item = self.server.act(self.wid, "agent.setup", id=item["id"],
                                           version=item["version"], stage=stage, tools=["Brain"])
        p.reload()
        expect(p.locator(".roster-row")).to_have_count(7)
        for row in p.locator(".roster-row").all():
            row.click(modifiers=["Control"])
        expect(self.panes).to_have_count(8)
        for pane in self.panes.all():
            bounds = pane.locator(".transcript").bounding_box()
            face = pane.locator(".intro").first.bounding_box()
            self.assertGreaterEqual(face["y"], bounds["y"] - 1)
            self.assertLessEqual(face["y"] + face["height"], bounds["y"] + bounds["height"] + 1)
            self.assertTrue(pane.locator(".composer").evaluate("el => el.scrollWidth <= el.clientWidth + 1"))

        held = self.panes.filter(has=p.locator(".first-job"))
        expect(held).to_have_count(2)
        prompt = held.first.get_by_role("button", name="Try a first task")
        expect(prompt).to_have_attribute("aria-expanded", "false")
        prompt.press("Space")
        expect(prompt).to_have_attribute("aria-expanded", "true")
        expect(prompt).to_be_focused()
        expect(held.nth(1).get_by_role("button", name="Try a first task")).to_have_attribute("aria-expanded", "false")
        held.first.get_by_role("button", name="Use prompt").press("Enter")
        expect(held.first.locator("textarea")).to_be_focused()
        expect(held.first.locator("textarea")).not_to_have_value("")
        expect(held.nth(1).locator("textarea")).to_have_value("")
        prompt.press("Enter")
        expect(prompt).to_have_attribute("aria-expanded", "false")
        expect(held.first.locator("textarea")).not_to_have_value("")
