from app import brain, updates, web
from app.server import configuration
from app.store import now
from app.worker import Worker
from tests.base import Case, OTHER, rev
from tests.local_site import site


class WebsiteChecks(Case):
    def setUp(self):
        super().setUp()
        self.site = site(self)
        self.config = configuration(sites=[self.site.origin])
        self.url = self.site.origin + "/page"
        self.restart()

    def restart(self):
        self.worker = Worker(self.store, self.config)
        self.addCleanup(self.worker.close)

    def add(self, url=None, actor=None):
        url = url or self.url
        request = web.ImportPage(sourceType="Webpage", url=url, cadence="Daily")
        with self.open(**({"actor": actor} if actor else {})) as ctx:
            k = web.webpage(ctx, request, web.fetch(self.config, url))
        return k, self.get(k["source"], **({"actor": actor} if actor else {}))

    def finish_at(self, stamp, success=True):
        _, task = self.worker.website_checks.pending
        if success:
            task.result(timeout=5)
        else:
            self.assertIsNotNone(task.exception(timeout=5))
        self.worker.tick(stamp + 1)

    def test_daily_health_catches_up_once_after_restart_with_failed_read_and_recovery(self):
        self.join()
        self.act("settings", group="workspace", values=dict(website=self.url))
        with self.denied():
            self.act("site.daily", OTHER, url=self.url, enabled=True)
        self.worker.tick(now() + web.DAY)
        self.assertFalse(self.site.requests)
        plan = self.act("site.daily", url=self.url, enabled=True)
        self.restart()
        due = plan["webDue"] + 3 * web.DAY
        self.worker.tick(due)
        self.finish_at(due)
        a = self.items("audit")
        self.assertEqual(len(a), 1)
        self.assertTrue(a[0]["automatic"])
        self.assertTrue(all(a[0]["checks"].values()))
        self.assertGreater(a[0]["length"], 40)
        self.assertFalse(self.get(plan)["webError"])
        self.site.status = 503
        self.restart()
        due = self.get(plan)["webDue"]
        self.worker.tick(due - 9000)
        self.assertEqual(len(self.site.requests), 1)
        self.worker.tick(due)
        self.finish_at(due, False)
        self.assertIn("HTTP 503", self.get(plan)["webError"])
        self.assertEqual(len(self.items("audit")), 1)
        self.site.status = 200
        due = self.get(plan)["webDue"]
        self.worker.tick(due)
        self.finish_at(due)
        self.assertEqual(len(self.items("audit")), 2)
        self.assertFalse(self.get(plan)["webError"])
        self.act("settings", group="workspace", values=dict(website=self.url+"2"))
        self.assertFalse(self.items("auditPlan"))
        self.worker.tick(due + 2 * web.DAY)
        self.assertEqual(len(self.site.requests), 3)

    def test_webpage_updates_preserve_history_require_review_and_stop_when_disabled(self):
        k, src = self.add()
        due = src["webDue"]
        self.worker.tick(due)
        self.assertEqual(len(self.site.requests), 1)
        approval = self.act("brain.review", **rev(k), decision="approved")
        self.worker.tick(due+4000)
        self.finish_at(due+4000)
        self.assertEqual(self.get(k)["version"], approval["version"])
        self.site.note = "Ridge opens on Friday."
        due = self.get(src)["webDue"]
        self.worker.tick(due)
        self.finish_at(due)
        next_review = self.get(k)
        self.assertEqual(next_review["state"], "pending")
        self.assertIn("Friday", next_review["text"])
        with self.open() as ctx:
            self.assertFalse(brain.search(ctx, "Friday"))
            original = ctx.one("SELECT data FROM revisions WHERE entry=? AND version=?",
                               src["id"], src["version"] + 1)
            self.assertIn("Thursday", original[0])
        self.act("brain.review", **rev(next_review), decision="approved")
        with self.open() as ctx:
            self.assertTrue(brain.search(ctx, "Friday"))
        disabled = self.act("source.toggle", **rev(self.get(src)), enabled=False)
        self.assertEqual(disabled["webDue"], 0)
        self.worker.tick(due + web.DAY * 2)
        self.assertEqual(len(self.site.requests), 3)

    def test_read_in_flight_cannot_replace_user_edits_or_cross_a_removal(self):
        k, src = self.add()
        item = self.act("brain.review", **rev(k), decision="approved")
        with self.open() as ctx:
            dest = updates.prepare(ctx, ctx.get(src["id"]))
        self.site.note = "New trail"
        result = web.fetch(self.config, self.url)
        self.act("brain.edit", **rev(item), text="A deliberate correction")
        with self.denied(422), self.open() as ctx:
            updates.finish(ctx, dest, result, now())
        self.assertEqual(self.get(item)["text"], "A deliberate correction")
        self.act("source.delete", **rev(src))
        with self.denied(404), self.open() as ctx:
            updates.finish(ctx, dest, result, now())
        self.assertFalse(self.items("source"))

    def test_deleting_or_disabling_a_plan_discards_delayed_response(self):
        url = self.site.origin + "/slow"
        self.act("settings", group="workspace", values=dict(website=url))
        plan = self.act("site.daily", url=url, enabled=True)
        stamp = now()
        self.worker.tick(stamp)
        self.assertTrue(self.site.entered.wait(timeout=2))
        self.act("site.daily", url=url, previous=plan["id"], enabled=False)
        self.site.release.set()
        self.finish_at(stamp)
        self.assertFalse(self.items("audit"))
        self.assertFalse(self.items("auditPlan"))

    def test_removing_an_admin_clears_audit_and_source_cadence(self):
        self.join(role="admin")
        self.act("settings", group="workspace", values=dict(website=self.url))
        self.act("site.daily", OTHER, url=self.url, enabled=True)
        k, src = self.add(actor=OTHER)
        self.act("brain.review", OTHER, **rev(k), decision="approved")
        self.act("people.role", address=OTHER, role="member")
        self.assertFalse(self.items("auditPlan"))
        self.act("people.remove", address=OTHER)
        self.worker.tick(now()+2*web.DAY)
        self.assertEqual(len(self.site.requests), 1)
        self.join()
        self.assertFalse(self.get(src, OTHER)["webDue"])

    def test_reader_collects_only_same_origin_links_and_never_follows_redirects(self):
        result = web.fetch(self.config, self.url)
        self.assertEqual(result["links"], [self.site.origin + key for key in ("/second", "/other")])
        self.assertNotIn("ignoredPrint", result["text"])
        with self.denied(422):
            web.fetch(self.config, self.site.origin + "/redirect")
        self.assertEqual([p for p, _ in self.site.requests], ["/page", "/redirect"])
        for _, headers in self.site.requests:
            for field in ("Authorization", "Cookie", "Referer", "X-Agently"):
                self.assertNotIn(field, headers)
