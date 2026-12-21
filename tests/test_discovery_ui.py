"""Synthetic conversation exports. Nothing here requires an account or model."""

import json

from playwright.sync_api import expect

from app import discovery
from app.store import Database
from tests.ui_base import BrowserCase


def conversations(text, count=3):
    return [{"messages": [{"role": "user", "content": text}]} for _ in range(count)]


class DiscoveryUI(BrowserCase):
    def setUp(self):
        super().setUp()
        self.seed("marketplace")
        self.click("Find my agents")
        self.calls = []
        self.p.on("request", lambda r: self.calls.append((r.url, r.post_data)) if r.method == "POST" else None)

    def upload(self, rows):
        self.dialog.locator("input[type=file]").set_input_files({
            "name": "conversations.json", "mimeType": "application/json",
            "buffer": json.dumps(rows).encode()})
        expect(self.dialog).to_contain_text(f"{len(rows)} conversations in your export")

    def read(self):
        self.click("Read my chats", self.dialog)
        expect(self.dialog.get_by_role("button", name="Read again")).to_be_visible()

    def row(self, title):
        return self.dialog.locator(".found-role").filter(has_text=title)

    def test_app_filter_rules_cadence_and_no_prompt_content_in_requests(self):
        rows = (conversations("Research glaciers in February. Cite your sources. Keep it short. Weekly.") +
                conversations("Draft a letter in plain English.") + conversations("Invoice reminder for the shop."))
        self.upload(rows)
        self.assertEqual(self.calls, [])
        self.read()
        self.assertEqual(len(self.calls), 1)
        path, raw = self.calls[0]
        self.assertTrue(path.endswith("/action/discovery.save"))
        payload = json.loads(raw)
        self.assertEqual(set(payload), {"total", "rows", "previous", "version"})
        self.assertEqual(payload["rows"][0], dict(template="Research partner", count=3,
                                                 rules=["short", "sources"], cadence="weekly"))
        self.assertNotIn("glaciers", str(self.server.get("w/" + self.wid)))
        self.click("Skip", self.row("Company writer"))
        expect(self.row("Company writer")).to_contain_text("Skipped")
        self.click("Undo skip", self.row("Company writer"))
        self.click("Hire all", self.dialog)
        expect(self.dialog.locator(".found-detail")).to_have_count(2)
        expect(self.dialog).not_to_contain_text("Collections")
        self.dialog.locator('[value="short"]').uncheck()
        self.dialog.get_by_role("checkbox", name="Add a paused schedule").check()
        self.click("Hire 2", self.dialog)
        expect(self.dialog.get_by_role("button", name="Open chat")).to_have_count(2)
        roles = {a["name"]: a for a in self.entries("agent")}
        self.assertEqual(set(roles), {"Research partner", "Company writer", "Linus"})
        self.assertEqual(roles["Research partner"]["rules"], "Cite the sources you use.")
        self.assertFalse(self.entries("schedule")[0]["enabled"])
        self.assertFalse(self.entries("job"))
        self.click("Details", self.row("Collections"))
        expect(self.dialog).to_contain_text("Stripe")
        self.click("Hire", self.dialog)
        expect(self.row("Collections")).to_contain_text("Open chat")
        self.p.goto("about:blank")
        self.server.stop()
        self.server.start()
        self.p.goto(self.server.url + "#marketplace")
        self.click("Find my agents")
        expect(self.row("Collections")).to_contain_text("Open chat")
        self.click("Clear results", self.dialog)
        self.submit()
        expect(self.dialog).to_have_count(0)
        self.assertFalse(self.entries("discovery"))
        self.assertEqual(len(self.entries("agent")), 4)
        self.assertFalse(self.entries("schedule")[0]["enabled"])

    def test_newest_limit_three_distinct_chats_own_text_and_redacted_topics(self):
        rows = conversations("Compare two places.", 3)
        for index, row in enumerate(rows):
            row["create_time"] = index + 1
        filler = conversations("No suggestion. https://example.invalid/research and draft@example.invalid", 1000)
        for index, row in enumerate(filler):
            row["create_time"] = index + 4
            row["messages"].append({"role": "assistant", "content": "Research. Rewrite."})
        rows.extend(filler)
        rows[-1]["messages"] *= 4
        rows[-1]["messages"][0]["content"] = "Research, research, research. Rewrite."
        rows[-2]["messages"][0]["content"] = "Research again."
        self.upload(rows)
        expect(self.dialog.locator("option").first).to_contain_text("1000")
        self.read()
        expect(self.dialog).to_contain_text("Nothing kept coming up")
        self.assertEqual(self.entries("discovery")[0]["total"], 1000)
        self.click("Read again", self.dialog)
        self.upload(rows)
        self.dialog.locator("select").select_option("all")
        self.read()
        expect(self.dialog.locator(".found-role")).to_have_count(1)
        expect(self.row("Research partner")).to_contain_text("5 conversations")
        self.assertEqual(len(self.entries("discovery")), 1)
        self.assertNotIn("example.invalid", str(self.calls))

    def test_offline_pause_status_stop_resume_and_retry_after_lost_connection(self):
        rows = conversations("Write a letter.")
        self.upload(rows)
        self.p.context.set_offline(True)
        self.click("Read my chats")
        expect(self.dialog.get_by_role("status")).to_contain_text("Paused")
        self.click("Run in background")
        self.click("1 working")
        self.choose("Paused · offline")
        self.click("Stop", self.dialog)
        self.assertFalse(self.calls)
        self.p.context.set_offline(False)
        self.upload(rows)
        self.p.context.set_offline(True)
        self.click("Read my chats")
        expect(self.dialog.get_by_role("status")).to_contain_text("Paused")
        self.p.route("**/action/discovery.save", lambda route: route.abort(), times=1)
        self.p.context.set_offline(False)
        expect(self.dialog.get_by_role("alert")).to_contain_text("Offline")
        self.click("Retry save")
        expect(self.row("Company writer")).to_be_visible()
        self.assertEqual(len(self.entries("discovery")), 1)
        self.assertFalse(self.entries("job"))

    def test_weekly_offer_persists_and_opens_a_private_room_without_running_any_jobs(self):
        self.upload(conversations("Review weekly numbers then reconcile payments."))
        self.read()
        expect(self.dialog.locator(".found-role")).to_have_count(1)
        record = self.entries("discovery")[0]
        self.p.keyboard.press("Escape")
        self.click("Agents", self.p.locator(".nav-rail"))
        expect(self.p.locator(".found-sidebar")).to_have_count(0)
        store = Database(self.server.db)
        with store.connect(True) as db:
            discovery.tick(db, record["readAt"] + discovery.WEEK)
        expect(self.p.locator(".found-sidebar")).to_have_text("Finance team")
        self.p.reload()
        self.click("Details", self.p.get_by_role("region", name="Linus suggests"))
        expect(self.dialog).to_contain_text("Finance lead")
        self.click("Hire team", self.dialog)
        self.click("Open room", self.dialog)
        expect(self.p.locator(".heading-agent")).to_have_text("Finance team")
        expect(self.p.locator(".found-sidebar")).to_have_count(0)
        self.assertFalse(self.entries("room")[0]["shared"])
        self.assertFalse(self.entries("job"))
        self.assertFalse(self.entries("schedule"))

    def test_parallel_tab_lock_has_a_recovery_path_and_bad_file_stays_local(self):
        self.dialog.locator("input[type=file]").set_input_files({
            "name": "notes.json", "mimeType": "application/json",
            "buffer": b'[{"not_a_chat":"empty"}]'})
        expect(self.dialog.get_by_role("alert")).to_contain_text("conversations export")
        self.click("Retry", self.dialog)
        self.upload(conversations("Compare lakes."))
        # Hold the origin's reader lease in another same-origin tab.
        other = self.p.context.new_page()
        other.goto(self.server.url)
        other.evaluate("""()=>new Promise(resolve=>
            navigator.locks.request('agently-local-history',()=>new Promise(done=>{
              window.finishTest=done
              resolve(true)
            })))""")
        self.click("Read my chats")
        expect(self.dialog.get_by_role("alert")).to_contain_text("another tab")
        self.assertFalse(self.calls)
        other.evaluate("()=>window.finishTest()")
        other.close()
        self.click("Retry", self.dialog)
        self.upload(conversations("Compare lakes."))
        self.read()
        expect(self.row("Research partner")).to_be_visible()
