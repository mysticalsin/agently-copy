"""Only a disposable loopback document server receives requests."""

from unittest.mock import patch

from fastapi import HTTPException

from app import browsing
from app.store import now
from tests.base import rev, OWNER, OTHER
from tests.jobs_base import RunCase
from tests.local_site import guide, site, html


class BrowserRuns(RunCase):
    def setUp(self):
        super().setUp()
        self.site = site(self)
        guide(self.site)
        self.origin = self.site.origin
        self.site.routes["/members"] = (403, "text/plain", "Access refused")
        self.site.routes["/verify"] = (401, "text/plain", "Access refused")
        self.config.update(sites=[self.origin], site_user=OWNER)
        self.lead = self.act("agent.change", **rev(self.lead), changes={
            "tools": [*self.lead["tools"], "Browser"], "permission": "Read only"})
        self.stamp = now()
        self.enterContext(patch("app.browsing.now", side_effect=lambda: self.stamp))

    def run_pages(self, *paths, phrase="", **options):
        args = " ".join(self.origin + path for path in paths)
        return self.advance(self.send("/browse " + args + (" | " + phrase if phrase else ""), **options))

    def tick(self, job, advance=2000):
        self.stamp += advance
        item = self.advance(job, 1)
        if item.get("claim"):
            try:
                self.worker._pending[job["id"]][1].result(3)
            except HTTPException:
                pass
            item = self.advance(job, 1)
        return item

    def control(self, job, command, **kwargs):
        return self.act("browser.control", **rev(job), generation=job["browser"]["generation"],
                        command=command, **kwargs)

    def test_read_only_source_receipt_and_rule_delay(self):
        job = self.run_pages("/", "/fern", phrase="grove")
        self.assertEqual("running", job["status"])
        job = self.tick(job)
        self.assertEqual(["/robots.txt"], [x[0] for x in self.site.requests])
        self.tick(job, 999)
        self.assertEqual(1, len(self.site.requests))
        job = self.tick(job, 1)
        self.assertEqual(1, len(job["browser"]["pages"]))
        job = self.tick(job)
        self.assertEqual("completed", job["status"])
        self.assertIn("Read 2 of 2", job["result"])
        self.assertIn("No match", job["result"])
        self.assertIn("The grove is green", job["result"])
        self.assertEqual(["/robots.txt", "/", "/fern"], [x[0] for x in self.site.requests])
        self.assertNotIn("grove", str(self.site.requests))
        self.assertEqual([], self.items("artifact"))
        self.assertEqual([], self.items("knowledge"))
        with self.denied(422):
            self.control(job, "take")

    def test_scope_disabled_selection_and_agent_revalidation(self):
        self.config["site_user"] = OTHER
        self.assertIn("operator", self.run_pages("/")["result"])
        self.config["site_user"] = OWNER
        self.config["sites"] = []
        self.assertIn("enabled", self.run_pages("/")["result"])
        self.config["sites"] = [self.origin]
        for path in ("/account", "/login", "/test?query", "/redirect#item", "/file.zip"):
            self.assertEqual("failed", self.run_pages(path)["status"], path)
        self.assertEqual("failed", self.run_pages("/page", "/page")["status"])
        self.assertEqual("failed", self.run_pages(*[f"/{n}" for n in range(7)])["status"])
        self.assertEqual("failed", self.advance(self.send("/browse https://example.invalid/"))["status"])
        self.assertFalse(self.site.requests)
        job = self.tick(self.run_pages("/page"))
        self.act("agent.change", **rev(self.lead), changes={"tools": []})
        changed = self.tick(job)
        self.assertIn("settings changed", changed["result"])
        self.assertIn("Enable Browser", self.run_pages("/")["result"])
        self.assertEqual(["/robots.txt"], [x[0] for x in self.site.requests])

    def test_blocked_page_stays_waiting_across_restart_and_other_jobs_can_run(self):
        self.join()
        job = self.tick(self.tick(self.run_pages("/members", "/fern")))
        self.assertEqual(("waiting", "browser"), (job["status"], job["wait"]))
        self.assertIn("403", job["question"])
        self.assertNotIn("Access refused", str(job))
        self.worker.close()
        self.restart()
        self.assertEqual(job, self.advance(job))
        self.assertEqual("completed", self.advance(self.send("/today"))["status"])
        with self.denied(422):
            self.respond(job, "approve")
        with self.denied(422):
            self.control(job, "resume")
        with self.denied(404):
            self.control(job, "skip", actor=OTHER)
        side = self.act("thread.new", parent=self.main["id"])
        self.assertIn("already has a run", self.run_pages("/lake", thread=side["id"])["result"])
        back = self.control(job, "skip")
        self.assertEqual("queued", back["status"])
        with self.denied(409):
            self.control(job, "skip")
        done = self.tick(self.tick(self.tick(back)))
        self.assertEqual("completed", done["status"])
        self.assertIn("Left out", done["result"])
        self.assertIn("403", done["result"])
        self.assertIn("grove", done["result"])

    def test_policy_exclusions_and_noindex_never_store_content(self):
        job = self.tick(self.tick(self.run_pages("/hidden", "/locked")))
        self.assertIn("excludes", job["question"])
        job = self.control(job, "skip")
        job = self.tick(self.tick(self.tick(job)))
        self.assertIn("saving text", job["question"])
        done = self.control(job, "skip")
        self.assertEqual("failed", done["status"])
        self.assertIn("Read 0 of 2", done["result"])
        self.assertNotIn("Excluded.", str(done))
        self.assertNotIn("/hidden", [x[0] for x in self.site.requests])
        self.assertNotIn("/hidden-child", [x[0] for x in self.site.requests])

    def test_replace_next_address_and_ignore_result_that_arrives_after_takeover(self):
        job = self.tick(self.run_pages("/slow"))
        self.stamp += 2000
        running = self.advance(job, 1)
        pending = self.worker._pending[running["id"]][1]
        self.assertTrue(self.site.entered.wait(2))
        held = self.control(job, "take")
        self.site.release.set()
        self.assertIn("Thursday", pending.result(4)["text"])
        self.assertEqual(held, self.advance(job))
        self.assertNotIn("Thursday", str(held))
        with self.denied(409):
            self.control(job, "take")
        with self.denied(403):
            self.control(held, "replace", url="https://other.invalid/")
        with self.denied(422):
            self.control(held, "replace", url=self.origin+"/account")
        back = self.control(held, "replace", url=self.origin+"/fern")
        done = self.tick(self.tick(self.tick(back)))
        self.assertEqual("completed", done["status"])
        self.assertIn("grove", done["result"])
        self.assertNotIn("Thursday", done["result"])

    def test_stop_after_request_start_prevents_next_request_and_a_late_reply(self):
        job = self.tick(self.run_pages("/slow", "/fern"))
        self.stamp += 2000
        running = self.advance(job, 1)
        future = self.worker._pending[job["id"]][1]
        self.assertTrue(self.site.entered.wait(2))
        stopped = self.act("job.stop", **rev(running))
        self.site.release.set()
        future.result(4)
        self.assertEqual("cancelled", stopped["status"])
        self.assertIn("discarded", stopped["result"])
        self.assertEqual(stopped, self.tick(job))
        self.assertEqual(["/robots.txt", "/slow"], [x[0] for x in self.site.requests])

    def test_interrupted_active_request_and_retry_after_http_failure(self):
        job = self.run_pages("/down")
        self.advance(job, 1)
        self.worker._pending[job["id"]][1].result(timeout=3)
        self.worker.close()
        self.restart()
        failure = self.advance(job, 1)
        self.assertIn("interrupted by restart", failure["result"])
        retry = self.advance(self.act("job.retry", id=job["id"]))
        failure = self.tick(self.tick(retry))
        self.assertIn("503", failure["result"])
        self.site.routes["/down"] = html("Recovered")
        retry = self.advance(self.act("job.retry", id=retry["id"]))
        done = self.tick(self.tick(retry))
        self.assertIn("Recovered", done["result"])
        self.assertEqual(failure["id"], done["retryOf"])

    def test_private_room_has_independent_browser_identity(self):
        room = self.act("room.save", name="Observatory", agents=[self.lead["id"]])
        conv = next(thread for thread in self.items("thread") if thread["target"] == room["id"])
        held = self.control(self.run_pages("/page"), "take")
        other = self.run_pages("/fern", thread=conv["id"])
        self.assertEqual(room["id"], other["browser"]["target"])
        self.assertEqual("completed", self.tick(self.tick(other))["status"])
        resumed = self.control(held, "resume")
        self.assertEqual("completed", self.tick(self.tick(self.tick(resumed)))["status"])

    def test_bounded_text_preserves_exact_spelling_and_never_expands_a_command(self):
        text = "a" * 300 + " Aster [link] /save page" + "b" * 1000
        result = browsing.excerpt(text, "aster")
        self.assertIn("Aster [link] /save page", result)
        self.assertLessEqual(len(result), 622)
        self.assertIn("No readable", browsing.excerpt("", ""))

    def test_shared_room_member_can_read_receipt_but_cannot_operate_the_owners_reader(self):
        self.join()
        specialist = self.hire("Rover", scope="workspace", tools=["Browser"])
        room = self.act("room.save", name="Observatory", agents=[specialist["id"]], members=[OTHER])
        thread = next(t for t in self.items("thread") if t["target"] == room["id"])
        job = self.run_pages("/page", thread=thread["id"])
        with self.denied():
            self.control(job, "take", actor=OTHER)
        held = self.control(job, "take")
        with self.denied():
            self.control(held, "resume", actor=OTHER)
        done = self.tick(self.tick(self.tick(self.control(held, "resume"))))
        self.assertIn("Thursday", self.get(done, OTHER)["result"])
        message = self.act("job.send", actor=OTHER, prompt="/browse " + self.origin + "/page",
                           thread=thread["id"])
        requests = len(self.site.requests)
        blocked = self.advance(message)
        self.assertEqual("failed", blocked["status"])
        self.assertIn("operator", blocked["result"])
        self.assertEqual(requests, len(self.site.requests))

    def test_withdraw_agent_tool_in_flight_and_check_unauthorized_delegation(self):
        child = self.hire("Helper", tools=["Browser"])
        direct = self.run_pages("/page", delegate=child["id"])
        self.assertEqual("failed", direct["status"])
        self.assertFalse(self.site.requests)
        job = self.tick(self.run_pages("/slow"))
        self.stamp += 2000
        self.advance(job, 1)
        reply = self.worker._pending[job["id"]][1]
        self.assertTrue(self.site.entered.wait(3))
        self.act("agent.change", **rev(self.lead), changes={"tools": []})
        self.site.release.set()
        reply.result(4)
        changed = self.tick(job)
        self.assertEqual("failed", changed["status"])
        self.assertNotIn("Thursday", str(changed))
