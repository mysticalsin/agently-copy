"""Unsubmitted text stays in the originating browser session."""

from playwright.sync_api import expect

from tests.ui_base import BrowserCase


class Unsent(BrowserCase):
    def setUp(self):
        super().setUp()
        self.seed(dock=True)
        self.box = self.p.locator(".conversation .composer textarea")

    def test_main_side_chips_dock_and_separate_workspace_across_restart(self):
        p = self.p
        self.server.act(self.wid, "agent.hire", name="Scout", purpose="Interpret reports.")
        self.server.act(self.wid, "artifact.create", name="Map", text="Blue lake")
        expect(p.locator(".roster-row")).to_contain_text("Scout")
        self.click("Add to message")
        self.choose("Delegate")
        self.click("Scout", self.dialog)
        self.click("Add to message")
        self.choose("From Artifacts")
        self.click("Map", self.dialog)
        self.box.fill("A personal draft")
        self.click("Side chat")
        self.click("Start a side chat")
        branch = p.locator(".side-branch")
        branch.locator("textarea").fill("Separate notes")
        self.click("Side chat menu")
        self.choose("Open as a page")
        expect(self.box).to_have_value("Separate notes")
        self.server.stop()
        expect(p.locator(".top")).to_contain_text("Offline")
        self.box.fill("Updated while offline")
        self.server.start()
        p.reload()
        expect(self.box).to_have_value("Updated while offline")
        p.locator(".chat-title [aria-label='Back to main chat']").click()
        expect(self.box).to_have_value("A personal draft")
        chips = p.locator(".conversation .chips")
        expect(chips).to_contain_text("Scout")
        expect(chips).to_contain_text("Map")
        self.click("Chat with Linus")
        mini = p.locator(".float-chat textarea")
        expect(mini).to_have_value("A personal draft")
        mini.fill("Dock draft")
        mini.press("Escape")
        self.click("Studio")
        self.choose("New workspace")
        self.fill("name", "Another")
        self.submit()
        expect(p.locator(".workspace")).to_have_text("Another")
        expect(self.box).to_be_empty()
        self.box.fill("Separate workspace")
        self.click("Another")
        self.choose("Studio")
        expect(self.box).to_have_value("Dock draft")
        for forbidden in ("Dock draft", "Updated while offline", "Separate workspace"):
            self.assertNotIn(forbidden, str(self.server.get("w/" + self.wid)))
        self.assertEqual(len(self.entries("job")), 0)
        other = self.new_tab()
        other.goto(self.server.url)
        expect(other.locator(".conversation textarea")).to_be_empty()

    def test_lost_reply_after_commit_reconciles_without_resending(self):
        p = self.p
        sends = []

        def drop_response(route):
            sends.append(route.request.post_data)
            self.assertTrue(route.fetch().ok)
            route.abort("failed")

        p.route("**/action/job.send", drop_response)
        self.box.fill("/today")
        self.box.press("Enter")
        expect(p.locator("#alerts")).to_contain_text("Offline.")
        p.reload()
        expect(p.locator(".turn .response")).to_be_visible()
        expect(self.box).to_be_empty()
        self.assertEqual(len(sends), 1)
        self.assertEqual(len(self.entries("job")), 1)

    def test_failed_before_delivery_reloads_unsent_and_waits_for_explicit_retry(self):
        p = self.p
        requests = []

        def fail_once(route):
            requests.append(route.request.headers.get("x-request-id"))
            if len(requests) == 1:
                route.abort("failed")
            else:
                route.continue_()

        p.route("**/action/job.send", fail_once)
        self.box.fill("/today")
        self.box.press("Enter")
        expect(p.locator("#alerts")).to_contain_text("Offline.")
        with p.expect_response(lambda r: r.url.endswith("/confirmations")):
            p.reload()
        expect(self.box).to_have_value("/today")
        self.assertEqual(len(requests), 1)
        self.assertFalse(self.entries("job"))
        self.box.press("Enter")
        expect(p.locator(".response")).to_contain_text("Today")
        self.assertEqual(len(requests), 2)
        self.assertTrue(requests[0])
        self.assertEqual(requests[0], requests[1])
        p.reload()
        expect(self.box).to_be_empty()
        self.assertEqual(len(self.entries("job")), 1)

    def test_late_confirmation_does_not_erase_edits(self):
        p = self.p
        pending = []

        def drop_response(route):
            self.assertTrue(route.fetch().ok)
            route.abort("failed")

        p.route("**/action/job.send", drop_response)
        p.route("**/confirmations", lambda route: pending.append(route))
        self.box.fill("/today")
        self.box.press("Enter")
        expect(p.locator(".response")).to_be_visible()
        expect(p.locator(".send")).to_be_enabled()
        self.box.fill("Do this next")
        self.assertTrue(pending)
        for route in pending:
            route.continue_()
        expect(self.box).to_have_value("Do this next")
        p.reload()
        expect(self.box).to_have_value("Do this next")
        self.assertEqual(len(self.entries("job")), 1)
