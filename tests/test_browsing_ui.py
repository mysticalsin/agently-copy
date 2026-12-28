import re

from playwright.sync_api import expect

from tests.base import rev
from tests.local_site import guide, site
from tests.ui_base import BrowserCase


class ReadPanel(BrowserCase):
    def prepare(self, enabled=True):
        self.site = site(self)
        self.base = self.site.origin
        guide(self.site)
        self.site.routes["/members"] = 403, "text/plain", "Unusable"
        self.server.stop()
        self.server.extra = "--site-origin", self.base
        self.server.start()
        self.seed()
        if enabled:
            agent = self.entries("agent")[0]
            self.server.act(self.wid, "agent.change", **rev(agent),
                            changes={"tools": [*agent["tools"], "Browser"]})
            self.p.reload()
        self.message = self.p.locator(".conversation textarea")
        self.reading = self.p.locator(".browser-control")
        self.address = self.p.get_by_label("Website address", exact=True)

    def open_form(self):
        self.click("Add to message")
        self.choose("Read public pages…")

    def test_setup_picker_keyboard_takeover_change_page_and_receipt(self):
        self.prepare(enabled=False)
        p = self.p
        self.open_form()
        expect(self.dialog).to_contain_text("Browser is off")
        self.click("Edit agent")
        self.dialog.get_by_role("checkbox", name="Browser").check()
        self.submit()
        expect(self.dialog).not_to_be_visible()
        self.open_form()
        self.fill("addresses", "https://example.invalid/page")
        self.submit()
        expect(self.dialog).to_contain_text("one enabled site")
        self.fill("addresses", self.base+"/slow\n"+self.base+"/page")
        self.fill("phrase", "grove")
        self.submit()
        expect(self.message).to_have_value("/browse "+self.base+"/slow "+self.base+"/page | grove")
        self.message.press("Enter")
        self.click("Open Browser")
        expect(self.address).to_be_disabled()
        expect(self.reading).to_contain_text("Linus is using the browser")
        expect(self.address).to_have_value(self.base+"/slow")
        self.assertTrue(self.site.entered.wait(6))
        take = self.reading.get_by_role("button", name="Take over")
        take.focus()
        take.press("Enter")
        expect(self.reading).to_contain_text("You have control")
        self.site.release.set()
        expect(self.address).to_be_focused()
        expect(p.locator(".browser-request")).to_contain_text("Hand back")
        self.address.fill(self.base+"/fern")
        self.address.press("Enter")
        expect(p.locator(".web-reader")).to_contain_text("grove")
        self.click("Continue here")
        expect(self.dialog).to_contain_text(self.base+"/slow")
        expect(self.dialog).to_contain_text(self.base+"/fern")
        self.submit()
        expect(self.reading).to_contain_text("using the browser")
        self.click("Close panel")
        expect(p.locator(".response")).to_contain_text("Read 2 of 2", timeout=11000)
        expect(p.locator(".response")).to_contain_text("grove is green")
        self.click("Receipt")
        expect(self.dialog).to_contain_text("Changed "+self.base+"/slow")
        expect(self.dialog).to_contain_text("You handed the browser back")
        self.click("Fern path", self.dialog)
        expect(p.locator(".web-reader")).to_contain_text("grove is green")
        expect(self.reading).to_have_count(0)
        self.assertNotIn("grove", str(self.site.requests))

    def test_take_over_keeps_keyboard_focus_when_the_next_page_loads(self):
        self.prepare()
        self.message.fill(f"/browse {self.base}/slow {self.base}/page {self.base}/fern")
        self.message.press("Enter")
        self.click("Open Browser")
        self.assertTrue(self.site.entered.wait(6))
        take = self.reading.get_by_role("button", name="Take over")
        take.focus()
        expect(take).to_be_focused()
        self.site.release.set()
        expect(self.p.locator(".browser-working")).to_contain_text("1 of 3 pages")
        # Use the physical keyboard. Locator.press would refocus a replaced button.
        self.assertTrue(take.evaluate("button => document.activeElement === button"))
        self.p.keyboard.press("Enter")
        expect(self.reading).to_contain_text("You have control")
        expect(self.address).to_be_focused()

    def test_access_refusal_waits_on_canvas_and_survives_restart(self):
        self.prepare()
        p = self.p
        self.message.fill("/browse "+self.base+"/members "+self.base+"/page")
        self.message.press("Enter")
        expect(p.locator(".browser-request")).to_contain_text("HTTP 403", timeout=8000)
        self.assertNotIn("Unusable", str(self.entries("job")))
        self.server.stop()
        self.server.start()
        p.goto(self.server.url+"#canvas")
        expect(p.locator(".ticket").first).to_contain_text("403")
        p.locator(".ticket").first.click()
        self.click("Open Browser")
        expect(self.reading).to_contain_text("Sign-in is unavailable")
        p.set_viewport_size({"width": 1040, "height": 790})
        self.click("Back to chat (1)")
        self.click("Go on without")
        expect(p.locator(".response")).to_contain_text("Read 1 of 2", timeout=10000)
        expect(p.locator(".response")).to_contain_text("Left out")
        self.assertEqual("completed", self.entries("job")[0]["status"])

    def test_control_and_stop_synchronize_in_two_windows(self):
        self.prepare()
        remote = self.new_tab()
        remote.goto(self.server.url+"#agents")
        self.click("Browser", remote)
        self.message.fill("/browse "+self.base+"/slow")
        self.message.press("Enter")
        panel = remote.locator(".browser-control")
        expect(panel).to_contain_text("using the browser")
        self.click("Take over", panel)
        expect(self.p.locator(".browser-request")).to_be_visible()
        self.click("Hand back", self.p.locator(".browser-request"))
        expect(panel).to_contain_text("using the browser")
        self.click("Stop", self.p.locator(".thinking"))
        expect(panel).to_have_count(0)
        self.site.release.set()
        expect(remote.locator(".response")).to_contain_text("Stopped by you")
        expect(remote.locator(".turn")).to_have_attribute("aria-label", re.compile("cancelled"))
        self.assertFalse(self.entries("job")[0]["browser"]["pages"])

    def test_disconnected_setup_and_failed_retry(self):
        self.seed()
        self.open_form()
        expect(self.dialog).to_contain_text("No websites are enabled")
        self.click("Close", self.dialog)
        self.assertEqual([], self.entries("job"))
        self.p.locator(".conversation textarea").fill("/browse https://example.invalid")
        self.p.locator(".conversation textarea").press("Enter")
        expect(self.p.locator(".response")).to_contain_text("No public websites are enabled")
        self.click("Retry")
        expect(self.p.locator(".response")).to_have_count(2)
        self.assertTrue(all(j["status"]=="failed" for j in self.entries("job")))
