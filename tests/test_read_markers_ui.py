"""Only an exposed part of a main transcript should clear its dock indicator."""

from playwright.sync_api import expect

from tests.ui_base import BrowserCase


class ReadMarkersUI(BrowserCase):
    def test_floating_chat_covers_reply_but_not_the_turn_footer(self):
        self.seed(dock=True, dots=True, transient=True, edge="Left")
        p = self.p
        p.set_viewport_size({"width": 900, "height": 760})
        p.emulate_media(reduced_motion="reduce")
        reader = self.server.act(self.wid, "agent.hire", name="Reader", purpose="Read notes.")
        p.locator(".roster-row").filter(has_text="Reader").click()
        self.click("Toggle sidebar")
        expect(p.locator(".roster")).to_have_count(0)
        self.click("Chat with Linus")
        floating = p.locator(".float-chat")
        expect(floating).to_be_visible()
        thread = next(t["id"] for t in self.entries("thread") if t["target"] == reader["id"])
        self.server.act(self.wid, "job.send", thread=thread, prompt="/search juniper")
        reply = p.locator(".conversation .response")
        expect(reply).to_contain_text("No matching approved knowledge")
        # The short response fits entirely behind Linus. The centre of the
        # wider article at the Receipt row still has a clear line of sight.
        self.assertTrue(reply.evaluate("""el => {
            const bubble = el.getBoundingClientRect()
            const turn = el.closest('.turn').getBoundingClientRect()
            const chat = document.querySelector('.float-chat').getBoundingClientRect()
            return bubble.left >= chat.left && bubble.right <= chat.right &&
                   bubble.top >= chat.top && bubble.bottom <= chat.bottom &&
                   turn.left + turn.width/2 > chat.right
        }"""))
        # Wait for a real acknowledgement from the exposed transcript.
        field = floating.locator("textarea")
        field.fill("/today")
        field.press("Enter")
        expect(floating.locator(".response")).to_contain_text("Today")
        dock = p.get_by_role("navigation", name="Agent dock")
        expect(dock.get_by_role("button", name="Chat with Linus").locator(".new-dot")).to_have_count(0)
        self.assertNotIn(thread, self.server.get("w/" + self.wid)["member"]["read"])
        temporary = dock.get_by_role("button", name="Chat with Reader")
        expect(temporary.locator(".new-dot")).to_be_visible()
        # Outside clicks dismiss the chat without a full redraw.
        p.locator(".chat-title").click(position={"x": 450, "y": 8})
        expect(floating).to_have_count(0)
        expect(temporary).to_have_count(0)
        self.assertIn(thread, self.server.get("w/" + self.wid)["member"]["read"])

    def test_short_window_reads_tall_answer_when_its_end_is_exposed(self):
        p = self.p
        p.set_viewport_size({"width": 960, "height": 270})
        self.seed(dock=True, dots=True, transient=True)
        thread = self.entries("thread")[0]["id"]
        self.server.act(self.wid, "job.send", thread=thread, prompt="/help")
        answer = p.locator(".conversation .response")
        expect(answer).to_contain_text("Local tools")
        # Only the footer fits at the end of the transcript.
        self.assertTrue(answer.evaluate("""el => {
            const log = el.closest('.transcript')
            log.scrollTop = log.scrollHeight
            const viewport = log.getBoundingClientRect()
            const bubble = el.getBoundingClientRect()
            return bubble.height > viewport.height && bubble.bottom <= viewport.top
        }"""))
        dot = p.get_by_role("button", name="Chat with Linus").locator(".new-dot")
        expect(dot).to_be_visible()
        answer.evaluate("el => el.scrollIntoView({block: 'end'})")
        expect(dot).to_have_count(0)
        self.assertIn(thread, self.server.get("w/" + self.wid)["member"]["read"])

    def test_files_covers_main_chat_until_resize(self):
        self.seed(dock=True, dots=True, transient=True)
        p = self.p
        p.set_viewport_size({"width": 800, "height": 760})
        p.emulate_media(reduced_motion="reduce")
        self.server.act(self.wid, "settings", group="member", values={"panelWidth": 540})
        agent = self.server.act(self.wid, "agent.hire", name="Reader", purpose="Read notes.")
        p.locator(".roster-row").filter(has_text="Reader").click()
        self.click("Files", p.locator(".tool-rail"))
        panel = p.get_by_role("complementary", name="Files")
        expect(panel).to_be_visible()
        threads = {t["target"]: t["id"] for t in self.entries("thread") if t["type"] == "main"}
        lead = next(a for a in self.entries("agent") if a["lead"])

        def request(target):
            return self.server.act(self.wid, "job.send", prompt="/today", thread=threads[target["id"]])

        hidden = request(agent)
        expect(p.locator(".conversation .response")).to_contain_text("Today")
        self.assertLessEqual(panel.bounding_box()["x"], p.locator(".conversation").bounding_box()["x"])
        # Exercise a real automatic acknowledgement in the same window while
        # Files still covers Reader. Only Linus's reply is in view.
        shown = request(lead)
        self.click("Chat with Linus")
        expect(p.locator(".float-chat .response")).to_contain_text("Today")
        dock = p.get_by_role("navigation", name="Agent dock")
        expect(dock.get_by_role("button", name="Chat with Linus").locator(".new-dot")).to_have_count(0)
        self.click("Close floating chat")
        seen = self.server.get("w/" + self.wid)["member"]["read"]
        self.assertIn(shown["thread"], seen)
        self.assertNotIn(hidden["thread"], seen)
        reader = dock.get_by_role("button", name="Chat with Reader")
        expect(reader.locator(".new-dot")).to_be_visible()
        p.set_viewport_size({"width": 1440, "height": 940})
        expect(reader).to_have_count(0)
        expect(panel).to_be_visible()
        self.assertIn(hidden["thread"], self.server.get("w/" + self.wid)["member"]["read"])
