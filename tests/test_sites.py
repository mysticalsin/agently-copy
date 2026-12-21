"""Only disposable local sites. No real DNS or authentication service."""

import unittest

from app import site_policy, sites, web
from app.store import now
from tests.base import ADMIN, OTHER, rev
from tests.jobs_base import RunCase
from tests.local_site import site, guide, html, links


class Policy(unittest.TestCase):
    def test_robot_rules_wildcard_precedence_encoding_and_request_interval(self):
        rules = site_policy.parse("User-agent: *\nDisallow: /groups/*/private\nDisallow: /skip$\n"
                                  "User-agent: Other\nDisallow: /\nUser-agent: AgentlyLocal\n"
                                  "Disallow: /personal\nRequest-rate: 2/9")
        self.assertEqual(rules.delay, 5000)
        for path in ["/groups/a/private", "/skip", "/%70ersonal/name"]:
            self.assertFalse(rules.accepts("https://demo.invalid" + path))
        self.assertTrue(rules.accepts("https://demo.invalid/skip/other"))


class Websites(RunCase):
    def setUp(self):
        super().setUp()
        self.site = site(self)
        self.config["sites"] = [self.site.origin]
        self.clock = now() + 1000
        guide(self.site)

    def add(self, path="/", **data):
        return self.act("website.add", url=self.site.origin + path, **data)

    def next(self, wait=True):
        self.clock += 2500
        self.worker.tick(self.clock)
        request = self.worker.websites.pending
        if wait and request:
            request[1].exception(timeout=3)
        return request

    def finish(self, item):
        for _ in range(3 * sites.LIMIT + 4):
            self.next()
            current = self.get(item, item["owner"])
            if current["status"] not in sites.ACTIVE:
                return current
        self.fail("Website did not reach an idle state")

    def decide(self, item, op, **data):
        return self.act("website.control", **rev(self.get(item)), operation=op, **data)

    def test_linked_import_provenance_exclusions_recovery_review_refresh_and_removal(self):
        item = self.add(cadence="Daily")
        self.next()
        self.next()
        self.next()
        self.next()
        self.assertEqual(len(self.items("source")), 1)
        self.restart()
        final = self.finish(item)
        self.assertEqual(final["status"], "partial")
        self.assertEqual(final["passes"], 1)
        self.assertEqual(final["due"], final["checked"] + web.DAY)
        self.assertEqual(sorted(r["outcome"] for r in final["report"]),
                         sorted(["Added"]*3 + ["Restricted by website", "Failed", "Failed", "Indexing declined"]))
        addresses = [path for path, _ in self.site.requests]
        self.assertEqual(addresses.count("/"), 1)
        self.assertEqual(addresses.count("/robots.txt"), 2)
        self.assertEqual(set(addresses), {"/robots.txt", "/", "/fern", "/lake", "/down", "/locked", "/redirect"})
        for _, headers in self.site.requests:
            self.assertNotIn("Cookie", headers)
            self.assertEqual(headers["User-Agent"], "AgentlyLocal/1.0")
        by_title = {p["title"]: p for p in self.items("knowledge")}
        self.assertTrue(all(k["state"] == "pending" for k in by_title.values()))
        self.assertEqual(self.get(by_title["Lake"]["source"])["url"], self.site.origin+"/lake")
        self.assertEqual(self.advance(self.send("/search grove"))["citations"], [])
        fern = self.act("brain.review", **rev(by_title["Fern path"]), decision="approved")
        self.assertEqual(self.advance(self.send("/search grove"))["citations"][0]["id"], fern["id"])
        self.act("brain.delete", **rev(by_title["Lake"]))
        self.site.requests.clear()
        self.site.routes["/fern"] = html("<title>Fern path</title><p>The grove closes on Sunday.</p>")
        self.clock = final["due"]
        refreshed = self.finish(item)
        self.assertEqual(refreshed["passes"], 2)
        self.assertEqual(len(self.items("source")), 2)
        self.assertEqual(self.get(fern)["state"], "pending")
        self.assertIn("Sunday", self.get(fern)["text"])
        self.assertEqual(self.advance(self.send("/search grove"))["citations"], [])
        outcomes = {r["outcome"] for r in refreshed["report"]}
        self.assertTrue({"Review first", "Changed", "Removed"} <= outcomes)
        self.assertFalse(set(path for path, _ in self.site.requests) & {"/", "/lake"})
        src = self.get(fern["source"])
        with self.denied(422):
            self.act("source.cadence", **rev(src), cadence="Weekly")
        with self.denied(422):
            self.act("source.access", **rev(src), scope="workspace")
        self.decide(item, "disconnect")
        self.assertEqual(self.items("website"), [])
        self.assertNotIn("site", self.get(src))

    def test_pause_targets_the_same_pass_even_as_the_cursor_advances(self):
        plan = self.add()
        self.next()
        paused = self.act("website.control", **rev(plan), operation="pause", passId=plan["passId"])
        self.assertEqual(paused["status"], "paused")
        self.decide(paused, "resume")
        with self.denied(409):
            self.act("website.control", **rev(plan), operation="pause", passId=plan["passId"])
        self.assertEqual(self.finish(plan)["status"], "partial")
        self.assertEqual(len(self.items("source")), 3)

    def test_no_index_and_restricted_are_reported_when_all_links_are_skipped(self):
        for path in ("/hidden", "/locked"):
            plan = self.add(path)
            self.assertEqual(self.finish(plan)["status"], "partial")
        self.assertEqual(len(self.items("source")), 0)
        self.assertNotIn("/hidden", [p for p, _ in self.site.requests])

    def test_pause_late_reply_resume_cancel_and_check_now(self):
        self.site.routes["/slow"] = html("<p>Read slowly.</p>")
        item = self.add("/slow")
        self.next()
        self.next()
        request = self.next(wait=False)
        self.assertTrue(self.site.entered.wait(3))
        paused = self.decide(item, "pause")
        self.site.release.set()
        request[1].result(timeout=3)
        self.next()
        self.assertEqual(self.get(item)["status"], "paused")
        self.assertEqual(self.items("source"), [])
        self.decide(paused, "resume")
        self.next()
        self.decide(item, "cancel")
        self.next()
        self.assertFalse(self.items("source"))
        restarted = self.decide(item, "refresh")
        self.assertEqual(self.finish(restarted)["status"], "completed")
        self.assertEqual(len(self.items("source")), 1)
        changed = self.decide(item, "cadence", cadence="Weekly")
        self.assertGreater(changed["due"], now())
        self.assertFalse(self.decide(item, "cadence", cadence="By hand")["due"])

    def test_unknown_origins_policy_errors_and_bound_on_links(self):
        self.config["sites"] = []
        with self.denied():
            self.add()
        self.config["sites"] = [self.site.origin]
        self.site.routes["/robots.txt"] = (403, "text/plain", "forbidden")
        plan = self.add()
        result = self.finish(plan)
        self.assertEqual(result["status"], "failed")
        self.assertEqual([path for path, _ in self.site.requests], ["/robots.txt"])
        self.assertFalse(self.items("source"))
        self.site.routes["/robots.txt"] = (404, "text/plain", "")
        articles = ["/chapter/" + str(i) for i in range(2 * sites.LIMIT)]
        self.site.routes["/"] = html("Contents" + links(*articles))
        self.site.routes.update({name: html("Page " + name) for name in articles})
        result = self.finish(self.decide(plan, "refresh"))
        self.assertTrue(result["capped"])
        self.assertEqual(len(result["report"]), sites.LIMIT)
        self.assertEqual(len(self.items("source")), sites.LIMIT)
        with self.denied(422):
            self.add()

    def test_admin_changes_membership_and_visibility_rechecked_during_worker_read(self):
        self.join()
        self.join(ADMIN, "admin")
        with self.denied():
            self.add(actor=OTHER, scope="workspace")
        shared = self.add(actor=ADMIN, scope="workspace", cadence="Weekly")
        with self.denied():
            self.act("website.control", OTHER, **rev(shared), operation="cancel")
        self.next()
        self.next()
        self.next()
        self.act("people.role", address=ADMIN, role="member")
        self.next()
        self.assertEqual(self.get(shared)["status"], "cancelled")
        self.assertFalse(self.items("source"))
        personal = self.add(actor=OTHER)
        with self.denied(404):
            self.get(personal)
        self.act("people.remove", address=OTHER)
        self.join()
        self.assertEqual(self.get(personal, OTHER)["status"], "cancelled")

    def test_disabled_pages_remain_disabled_and_unavailable_origin_stops_changes(self):
        plan = self.add("/lake")
        self.finish(plan)
        src = self.items("source")[0]
        self.act("source.toggle", **rev(src), enabled=False)
        self.site.requests.clear()
        checked = self.finish(self.decide(plan, "refresh"))
        self.assertEqual(checked["report"][0]["outcome"], "Disabled")
        self.assertFalse(self.site.requests)
        self.decide(plan, "refresh")
        self.config["sites"] = ["https://example.invalid"]
        self.next()
        self.assertEqual(self.get(plan)["status"], "cancelled")
        self.assertFalse(self.site.requests)
