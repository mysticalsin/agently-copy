"""Native-point geometry, transitions, keyboard operation and real panel actions."""

from playwright.sync_api import expect

from tests.ui_base import BrowserCase


class Panels(BrowserCase):
    def panel(self, name):
        self.click(name, self.p.locator(".tool-rail"))
        expect(self.p.locator(".panel")).to_have_accessible_name(name)
        expect(self.p.locator(".panel .skeleton")).to_have_count(0)
        return self.p.locator(".panel")

    def test_loading_failure_retry_and_disconnected_integrations(self):
        self.seed()
        p = self.p
        held = []
        p.route("**/revision?panel=Drafts", lambda route: held.append(route), times=1)
        self.click("Drafts")
        expect(p.get_by_role("status", name="Loading Drafts")).to_be_visible()
        self.assertEqual(len(held), 1)
        held[0].abort()
        expect(p.locator(".panel")).to_contain_text("Couldn’t refresh Drafts")
        self.click("Retry")
        expect(p.locator(".panel")).to_contain_text("Nothing waiting.")
        self.panel("Browser")
        box = p.get_by_label("Website address")
        box.fill("https://example.invalid")
        box.press("Enter")
        expect(p.locator(".browser .form-error")).to_contain_text("isn’t enabled")
        self.click("Clear browser data")
        self.submit()
        expect(box).to_have_value("")
        self.panel("Computer")
        p.locator(".control-row").click()
        expect(self.dialog).to_contain_text("disconnected")
        p.keyboard.press("Escape")
        self.panel("Apps")
        self.click("Connect an app")
        expect(p.locator(".app-card").first).to_be_visible()

    def test_spinner_only_replaces_body_and_late_failure_stays_on_its_panel(self):
        self.seed()
        p = self.p
        held = []
        p.route("**/revision?panel=Files", lambda route: held.append(route), times=1)
        self.click("Files")
        expect(p.get_by_role("status", name="Loading Files")).to_be_visible()
        p.locator(".composer textarea").fill("unfinished note")
        p.locator(".panel").evaluate("el => window.lastPanel = el")
        self.assertEqual(len(held), 1)
        held.pop().continue_()
        expect(p.locator(".panel")).to_contain_text("No files yet")
        self.assertTrue(p.locator(".panel").evaluate("el => window.lastPanel === el"))
        expect(p.locator(".composer textarea")).to_be_focused()
        expect(p.locator(".composer textarea")).to_have_value("unfinished note")
        p.route("**/revision?panel=Computer", lambda route: held.append(route), times=1)
        self.click("Computer")
        expect(p.get_by_role("status", name="Loading Computer")).to_be_visible()
        self.panel("Files")
        with p.expect_event("requestfailed", lambda r: r.url.endswith("revision?panel=Computer")):
            held.pop().abort()
        expect(p.locator(".panel")).to_contain_text("No files yet")
        expect(p.locator(".panel")).not_to_contain_text("Couldn’t refresh")

    def test_rail_model_permission_and_memory_scope(self):
        self.seed()
        p = self.p
        self.panel("Agent settings")
        p.locator(".agent-setting[data-key='Thinking']").click()
        self.click("High")
        expect(p.locator(".panel")).to_contain_text("Limits passages")
        p.locator(".panel-back").click()
        p.locator(".agent-setting[data-key='Permission']").click()
        self.click("Ask me first", p.locator(".panel"))
        self.choose("Read only")
        expect(p.locator(".composer")).to_contain_text("Read only")
        self.p.reload()
        expect(p.locator(".composer")).to_contain_text("Read only")
        self.click("Local tools", p.locator(".composer"))
        self.dialog.get_by_role("searchbox").fill("this-model-is-absent")
        expect(self.dialog).to_contain_text("No matching models")
        self.click("Cancel", self.dialog)
        self.panel("Memory")
        self.click("Tell it something")
        form = p.locator(".memory-form")
        expect(form.locator("button[type=submit]")).to_be_disabled()
        form.get_by_label("Title").fill("Research rule")
        form.get_by_label("Text").fill("Maple sites have seven gates.")
        self.click("Save", form)
        expect(p.locator(".panel")).to_contain_text("Research rule")
        field = p.locator(".composer textarea")
        field.fill("/search maple")
        field.press("Enter")
        expect(p.locator(".result-links")).to_contain_text("Research rule")
        p.locator(".source-link").click()
        expect(self.dialog).to_contain_text("seven gates")
        p.keyboard.press("Escape")
        field.fill("/file rule.txt | Maple")
        field.press("Enter")
        expect(p.locator(".turn").last).to_contain_text("Read only prevents saving.")
        self.assertEqual(self.entries("artifact"), [])
        self.assertEqual(self.entries("agent")[0]["effort"], "High")
        self.panel("Usage")
        expect(p.locator(".usage")).to_contain_text("2 runs")
        p.locator(".usage .control-row").first.click()
        expect(self.dialog).to_contain_text("/search maple")

    def test_short_rail_keeps_keyboard_selection_visible_through_refresh_and_close(self):
        self.seed()
        p = self.p
        p.set_viewport_size({"width": 800, "height": 384})
        p.emulate_media(reduced_motion="reduce")
        rail = p.get_by_role("navigation", name="Agent tools")
        tools = rail.get_by_role("button")
        expect(tools).to_have_count(12)
        self.assertGreater(rail.evaluate("n=>n.scrollHeight - n.clientHeight"), 0)

        def check_focus(button):
            expect(button).to_be_focused()
            expect(button).to_be_in_viewport(ratio=1)

        tools.first.focus()
        for i in range(1, 12):
            p.keyboard.press("Tab")
            check_focus(tools.nth(i))
        settings = tools.last
        expect(settings).to_have_accessible_name("Agent settings")
        p.keyboard.press("Enter")
        expect(settings).to_have_attribute("aria-pressed", "true")
        check_focus(settings)
        self.server.act(self.wid, "agent.hire", name="Reader", purpose="Read notes.")
        expect(p.locator(".roster-row")).to_contain_text("Reader")
        check_focus(settings)
        p.keyboard.press("Escape")
        check_focus(settings)
        p.keyboard.press("Shift+Tab")
        p.keyboard.press("Space")
        expect(p.locator(".panel")).to_have_accessible_name("Usage")
        check_focus(tools.nth(10))
        p.get_by_role("button", name="Close panel").press("Enter")
        expect(p.locator(".panel")).to_have_count(0)
        check_focus(tools.nth(10))

        # Indirect navigation from the top of the rail to the bottom.
        tools.first.press("Enter")
        p.locator(".panel").get_by_role("button", name="Agent settings").press("Enter")
        check_focus(settings)
        thinking = p.locator(".agent-setting").filter(has_text="Thinking")
        thinking.press("Space")
        check_focus(p.locator(".panel-back"))
        p.keyboard.press("Enter")
        check_focus(thinking)

    def test_narrow_prefill_and_side_reply_reveal_main_composer(self):
        self.seed()
        p = self.p
        p.set_viewport_size({"width": 800, "height": 760})
        field = p.locator(".conversation textarea")
        self.panel("Schedules")
        p.get_by_role("button", name="New schedule").press("Enter")
        expect(p.locator(".panel")).to_have_count(0)
        expect(field).to_be_focused()
        expect(field).to_have_value("Set up a schedule to ")
        self.assertFalse(self.entries("job") or self.entries("schedule"))
        field.fill("Remember this draft")
        self.panel("Side chat")
        self.click("Start a side chat")
        side = p.locator(".side-branch")
        side.locator("textarea").fill("/search nonexistent")
        side.locator("textarea").press("Enter")
        expect(side.locator(".response")).to_contain_text("No matching")
        self.click("Side chat menu")
        self.choose("Add reply to main chat")
        expect(p.locator(".panel")).to_have_count(0)
        expect(field).to_be_focused()
        expect(field).to_have_value("Remember this draft\nNo matching approved knowledge.")
        self.click("Toggle panel")
        expect(side.locator(".response")).to_contain_text("No matching")
        self.assertEqual(len(self.entries("job")), 1)

    def test_late_send_preserves_address_focus_and_selection(self):
        self.seed()
        p = self.p
        field = p.locator(".conversation textarea")
        for index, width in enumerate((1440, 800)):
            p.set_viewport_size({"width": width, "height": 760})
            held = []
            p.route("**/action/job.send", lambda route: held.append(route), times=1)
            field.fill("/today")
            with p.expect_request("**/action/job.send"):
                if index:
                    field.press("Enter")
                else:
                    self.click("Send", p.locator(".conversation"))
            expect(field).to_be_focused()
            self.panel("Browser")
            address = p.get_by_label("Website address")
            address.fill("new draft")
            address.press("Home")
            with p.expect_response("**/action/job.send"):
                held.pop().continue_()
            replies = p.locator(".conversation .response")
            expect(replies).to_have_count(index + 1)
            expect(replies.last).to_contain_text("Today")
            expect(address).to_be_focused()
            p.keyboard.type("my ")
            expect(address).to_have_value("my new draft")
            self.click("Close panel")
            expect(field).to_have_value("")

    def test_narrow_files_keeps_tab_out_of_hidden_chat_and_restores_draft(self):
        self.seed()
        p = self.p
        field = p.locator(".conversation textarea")
        field.fill("Unsent")
        self.panel("Files")
        field.focus()
        p.set_viewport_size({"width": 800, "height": 760})
        files = p.locator(".tool-rail").get_by_role("button", name="Files")
        expect(files).to_be_focused()
        p.get_by_role("separator", name="Resize panel").press("Shift+Tab")
        self.assertFalse(p.evaluate("()=>!!document.activeElement.closest('.panes')"))
        # Check Chromium's actual accessibility tree. A selector can still
        # match the underlying textarea inside an inert subtree.
        session = p.context.new_cdp_session(p)

        def composer_visible():
            nodes = session.send("Accessibility.getFullAXTree")["nodes"]
            return any(not node["ignored"] and node.get("role", {}).get("value") == "textbox"
                       and node.get("name", {}).get("value") == "Message Linus" for node in nodes)

        self.assertFalse(composer_visible())
        p.set_viewport_size({"width": 1440, "height": 940})
        expect(p.locator(".panes")).to_have_js_property("inert", False)
        self.assertTrue(composer_visible())
        expect(field).to_have_value("Unsent")
        field.focus()
        expect(field).to_be_focused()
        # At intermediate sizes part of chat remains visible beside Files.
        # Click that area to return to chat without activating a covered button.
        p.set_viewport_size({"width": 1060, "height": 760})
        expect(files).to_be_focused()
        page = p.locator("#page")
        self.assertGreater(p.locator(".panel").bounding_box()["x"] - page.bounding_box()["x"], 24)
        page.click(position={"x": 12, "y": 50})
        expect(p.locator(".panel")).to_have_count(0)
        expect(field).to_have_value("Unsent")
        self.assertFalse(self.entries("job"))

    def test_keyboard_resize_escape_and_reduced_motion(self):
        self.seed()
        p = self.p
        p.emulate_media(reduced_motion="reduce")
        self.panel("Browser")
        sep = p.get_by_role("separator", name="Resize panel")
        side = p.get_by_role("separator", name="Resize sidebar")
        for el, key, size in ((sep, "ArrowLeft", "497"), (side, "ArrowRight", "264")):
            with p.expect_response(lambda r: r.url.endswith("/action/settings") and r.ok):
                el.press(key)
            expect(el).to_have_attribute("aria-valuenow", size)
            expect(el).to_be_focused()
        p.reload()
        expect(side).to_have_attribute("aria-valuenow", "264")
        self.panel("Browser")
        expect(sep).to_have_attribute("aria-valuenow", "497")
        self.assertLess(p.locator(".panel-body").evaluate(
            "e => parseFloat(getComputedStyle(e).animationDuration)"), 0.002)
        p.keyboard.press("Escape")
        expect(p.locator(".panel")).to_have_count(0)
        expect(p.get_by_role("button", name="Browser", exact=True)).to_be_focused()
        p.keyboard.press("Control+\\")
        expect(p.locator(".roster")).to_have_count(0)
        p.keyboard.press("Control+\\")
        expect(p.locator(".roster")).to_be_visible()

    def test_duplicate_background_snapshot_preserves_live_handles(self):
        self.seed()
        p = self.p
        self.panel("Memory")
        held = []
        target = self.server.url + "api/w/" + self.wid
        p.route(target, lambda route: held.append(route), times=1)
        with p.expect_request(target):
            self.server.act(self.wid, "agent.hire", name="Reader", purpose="Read notes.")
        handle = p.get_by_role("separator", name="Resize panel")
        handle.press("ArrowLeft")
        expect(handle).to_have_attribute("aria-busy", "false")
        expect(p.locator(".roster-row")).to_contain_text("Reader")
        handle.evaluate("e=>window.firstHandle=e")
        with p.expect_event("requestfinished", lambda r: r.url == target):
            held[0].continue_()
        p.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
        self.assertTrue(handle.evaluate("e=>window.firstHandle===e"))
        expect(handle).to_be_focused()

    def test_key_repeat_during_save_and_drag_during_poll(self):
        self.seed()
        p = self.p
        self.panel("Memory")
        sep = p.get_by_role("separator", name="Resize panel")
        held = []
        p.route("**/action/settings", lambda route: held.append(route), times=1)
        sep.focus()
        for _ in range(5):
            p.keyboard.press("ArrowLeft")
        expect(sep).to_have_attribute("aria-valuenow", "461")
        self.assertEqual(len(held), 1)
        with p.expect_response(lambda r: r.url.endswith("/action/settings")
                               and r.request.post_data_json["values"]["panelWidth"] == 461 and r.ok):
            held[0].continue_()
        expect(sep).to_have_attribute("aria-busy", "false")
        expect(sep).to_be_focused()
        left = p.get_by_role("separator", name="Resize sidebar")
        box = left.bounding_box()
        x, y = box["x"]+2, box["y"]+100
        p.mouse.move(x, y)
        p.mouse.down()
        p.mouse.move(x+25, y)
        self.server.act(self.wid, "agent.hire", name="Reader", purpose="Read notes.")
        expect(p.locator(".roster-row")).to_contain_text("Reader")
        expect(left).to_have_attribute("aria-valuenow", "273")
        p.mouse.move(x+50, y)
        with p.expect_response(lambda r: r.url.endswith("/action/settings") and r.ok):
            p.mouse.up()
        p.reload()
        expect(left).to_have_attribute("aria-valuenow", "298")
        self.panel("Memory")
        expect(sep).to_have_attribute("aria-valuenow", "461")

    def test_dock_alignment_and_drag_on_both_edges(self):
        self.seed("canvas", dock=True)
        p = self.p
        self.server.act(self.wid, "agent.hire", name="Reader", purpose="Notes")
        p.reload()
        self.click("Pin an agent")
        self.choose("Reader")
        self.click("Chat with Reader")
        dock = p.locator(".agent-dock")
        chat = p.locator(".float-chat")
        button = dock.locator(".dock-face.active")

        def align(side):
            expect(chat).to_be_visible()
            a, b, d = chat.bounding_box(), button.bounding_box(), dock.bounding_box()
            self.assertAlmostEqual(a["y"] + a["height"]/2, b["y"] + b["height"]/2, delta=.5)
            gap = a["x"] - d["width"] if side == "Left" else d["x"] - a["x"] - a["width"]
            self.assertAlmostEqual(gap, 10, delta=.5)

        align("Right")
        self.click("Close floating chat")
        self.server.act(self.wid, "settings", group="personal", values={"edge": "Left"})
        p.reload()
        self.click("Chat with Reader")
        align("Left")
        b = button.bounding_box()
        p.mouse.move(b["x"] + 20, b["y"] + 20)
        p.mouse.down()
        p.mouse.move(b["x"] + 20, 15, steps=7)
        with p.expect_response(lambda r: r.url.endswith("/action/settings") and r.ok):
            p.mouse.up()
        expect(chat).to_be_visible()
        expect(dock).to_have_attribute("aria-busy", "false")
        self.assertGreaterEqual(chat.bounding_box()["y"], 9)
        p.reload()
        expect(dock).to_be_visible()
        self.assertLess(dock.bounding_box()["y"], 100)
        self.click("Chat with Reader")
        self.click("Conversation menu")
        self.choose("Remove from dock")
        expect(chat).to_have_count(0)
        expect(dock.locator(".dock-face")).to_have_count(1)
