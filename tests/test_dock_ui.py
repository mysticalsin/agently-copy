import re

from playwright.sync_api import expect

from tests.ui_base import BrowserCase


class Dock(BrowserCase):
    def setUp(self):
        super().setUp()
        self.seed("canvas", dock=True, dots=True, transient=True)
        self.a, self.b = [self.server.act(self.wid, "agent.hire", name=name, purpose="Read notes.")
                          for name in ("Aster", "Cedar")]
        self.dock = self.p.locator(".agent-dock")
        self.float = self.p.locator(".float-chat")
        self.lead = self.face("Linus")
        self.first = self.face("Aster")
        self.second = self.face("Cedar")

    def face(self, name):
        return self.dock.get_by_role("button", name="Chat with " + name)

    def submit_for(self, agent, command="/today"):
        thread = next(t["id"] for t in self.entries("thread") if t["target"] == agent["id"])
        return self.server.act(self.wid, "job.send", prompt=command, thread=thread)

    def test_temporary_reply_preserves_pending_decision_across_read_and_pin(self):
        self.submit_for(self.a, "/page List | Read this first")
        p = self.p
        expect(self.first).to_have_class(re.compile("temporary"))
        expect(self.first).to_have_accessible_description(re.compile("New reply"))
        self.first.press("Enter")
        expect(self.float.locator("textarea")).to_be_focused()
        expect(self.float.locator(".request")).to_contain_text("Read this first")
        expect(self.dock.locator(".new-dot")).to_have_count(0)
        expect(self.float).to_have_css("animation-name", "none")
        expect(p.locator(".ticket")).to_contain_text("Aster")
        self.click("Conversation menu")
        self.choose("Keep on the dock")
        expect(self.first).not_to_have_class(re.compile("temporary"))
        p.keyboard.press("Escape")
        expect(self.float).to_have_count(0)
        expect(self.first).to_be_focused()
        self.submit_for(self.b)
        expect(self.second.locator(".new-dot")).to_be_visible()
        self.second.press("Shift+F10")
        self.choose("Mark as read")
        expect(self.second).to_have_count(0)
        p.reload()
        expect(self.first).to_be_visible()
        expect(self.second).to_have_count(0)
        expect(self.dock.locator(".new-dot")).to_have_count(0)
        self.assertEqual(["waiting", "completed"], [j["status"] for j in self.entries("job")])
        self.assertFalse(self.entries("artifact"))

    def test_open_main_in_another_window_acknowledges_only_that_thread(self):
        self.submit_for(self.a)
        self.submit_for(self.b)
        expect(self.dock.locator(".new-dot")).to_have_count(2)
        other = self.new_tab()
        other.goto(self.server.url + "#agents/" + self.b["id"])
        expect(other.locator(".response")).to_contain_text("Today")
        expect(self.second).to_have_count(0)
        expect(self.first.locator(".new-dot")).to_be_visible()
        expect(self.dock.locator(".new-dot")).to_have_count(1)

    def test_outside_click_retires_only_the_read_temporary_face(self):
        self.submit_for(self.a)
        self.submit_for(self.b)
        expect(self.dock.locator(".new-dot")).to_have_count(2)
        self.first.press("Space")
        expect(self.float.locator(".response")).to_contain_text("Today")
        expect(self.first.locator(".new-dot")).to_have_count(0)
        self.p.locator(".workspace").click()
        expect(self.p.get_by_role("menu")).to_be_visible()
        expect(self.float).to_have_count(0)
        expect(self.first).to_have_count(0)
        expect(self.second.locator(".new-dot")).to_be_visible()

    def test_keyboard_menu_pin_reorder_and_remove_restore_focus(self):
        self.p.reload()  # Load both hires before opening the menu.
        add = self.dock.get_by_role("button", name="Pin an agent")

        def choose(name):
            self.p.get_by_role("menuitem", name=name, exact=True).press("Enter")

        for name, face in (("Aster", self.first), ("Cedar", self.second)):
            add.press("Space")
            choose(name)
            expect(face).to_be_focused()
        self.second.press("Shift+F10")
        choose("Move up")
        expect(self.dock.locator(".dock-face").nth(1)).to_have_accessible_name("Chat with Cedar")
        expect(self.second).to_be_focused()
        self.second.press("Enter")
        expect(self.float.locator("textarea")).to_be_focused()
        self.float.get_by_role("button", name="Conversation menu").press("Space")
        choose("Remove from dock")
        expect(self.float).to_have_count(0)
        expect(self.second).to_have_count(0)
        expect(add).to_be_focused()

    def test_short_window_keeps_active_face_transcript_and_long_draft_visible(self):
        self.server.act(self.wid, "settings", group="personal", values={"dockSize": 160})
        self.server.act(self.wid, "settings", group="member", values={"pins": [self.a["id"], self.b["id"]]})
        p = self.p
        p.reload()
        self.second.press("Enter")
        field = self.float.locator("textarea")
        draft = "Unsent line\n" * 20
        field.fill(draft)
        p.set_viewport_size({"width": 600, "height": 220})
        expect(self.second).to_be_in_viewport(ratio=1)
        expect(self.float.locator(".transcript")).to_be_visible()
        expect(field).to_be_in_viewport(ratio=1)
        expect(field).to_be_focused()
        expect(self.float.get_by_role("button", name="Send")).to_be_in_viewport(ratio=1)
        self.dock.evaluate("dock => dock.scrollTop = 0")
        p.keyboard.press("Escape")
        expect(self.second).to_be_focused()
        expect(self.second).to_be_in_viewport(ratio=1)
        p.keyboard.press("Space")
        expect(field).to_have_value(draft)
        p.set_viewport_size({"width": 1440, "height": 940})
        expect(self.float).to_have_css("height", "540px")
        expect(field).to_have_css("height", "172px")
        self.float.get_by_role("button", name="Close floating chat").press("Enter")
        expect(self.second).to_be_focused()
        self.assertFalse(self.entries("job"))

    def test_focus_navigation_reorder_and_rapid_position_updates_are_durable(self):
        p = self.p
        self.server.act(self.wid, "settings", group="member", values={"pins": [self.a["id"], self.b["id"]]})
        expect(self.second).to_be_visible()
        self.lead.press("ArrowDown")
        expect(self.first).to_be_focused()
        self.first.press("Alt+ArrowDown")
        expect(self.dock.locator(".dock-face").nth(1)).to_have_accessible_name("Chat with Cedar")
        expect(self.first).to_be_focused()
        self.first.press("Shift+F10")
        expect(p.get_by_role("menuitem", name="Move down")).to_be_disabled()
        p.keyboard.press("Escape")
        self.first.press("Home")
        expect(self.lead).to_be_focused()
        held = []
        p.route("**/action/settings", lambda route: held.append(route), times=1)
        with p.expect_request("**/action/settings"):
            self.lead.press("Alt+PageDown")
        expect(self.dock).to_have_attribute("aria-busy", "true")
        for _ in range(3):
            self.lead.press("Alt+PageDown")
        held[0].continue_()
        expect(self.dock).to_have_attribute("aria-busy", "false")
        p.reload()
        expect(self.dock.locator(".dock-face").nth(1)).to_have_accessible_name("Chat with Cedar")
        self.assertEqual(70, self.server.get("w/" + self.wid)["personal"]["dockY"])
        self.lead.press("End")
        expect(self.dock.get_by_role("button", name="Pin an agent")).to_be_focused()

    def test_drag_while_redrawing_cancel_and_save_preserve_the_conversation(self):
        p = self.p
        self.lead.click()
        expect(self.float).to_be_visible()
        # Resolve and measure in one browser task. A locator handle acquired
        # before a hire refresh can point at a detached face with a zero rect.
        rect = p.evaluate("() => document.querySelector('.agent-dock .dock-face.active').getBoundingClientRect().toJSON()")
        self.assertGreater(rect["width"], 0)
        self.assertGreater(rect["height"], 0)
        x, y = rect["x"] + 15, rect["y"] + 17
        p.mouse.move(x, y)
        p.mouse.down()
        p.mouse.move(x, 55, steps=4)
        expect(self.dock).to_have_attribute("aria-busy", "true")
        self.server.act(self.wid, "workspace.rename", name="Other window", previous="Studio")
        expect(p.locator(".workspace")).to_contain_text("Other window")
        expect(self.dock).to_have_attribute("aria-busy", "true")
        self.assertLess(self.dock.bounding_box()["y"], 75)
        p.keyboard.press("Escape")
        p.mouse.up()
        expect(self.float).to_be_visible()
        expect(self.dock).to_have_attribute("aria-busy", "false")
        self.assertGreater(self.dock.bounding_box()["y"], 320)
        self.assertEqual(50, self.server.get("w/" + self.wid)["personal"]["dockY"])
        held = []
        p.route("**/action/settings", lambda route: held.append(route), times=1)
        p.mouse.move(x, y)
        p.mouse.down()
        p.mouse.move(x, 60, steps=6)
        with p.expect_request("**/action/settings"):
            p.mouse.up()
        expect(self.dock).to_have_attribute("aria-busy", "true")
        p.mouse.move(x, 60)
        p.mouse.down()
        p.mouse.move(x, 690, steps=6)
        p.mouse.up()
        held[0].continue_()
        expect(self.dock).to_have_attribute("aria-busy", "false")
        expect(self.float).to_be_visible()
        self.assertGreater(self.dock.bounding_box()["y"], 600)
        p.reload()
        expect(self.dock).to_be_visible()
        self.assertGreater(self.dock.bounding_box()["y"], 600)
