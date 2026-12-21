"""Reviewed tool calls are local, deliberately initiated and never automatic."""

import json
import time

from fastapi.testclient import TestClient

from app import history, local_tools, tool_protocol
from app.server import app_for, configuration
from app.worker import Worker
from tests.base import Case, rev, OTHER, OWNER
from tests.local_tools import service


class LocalTools(Case):
    def setUp(self):
        super().setUp()
        self.service = self.enterContext(service())
        self.config = configuration(tool_urls=[self.service.url])
        self.config["tool_user"] = OWNER
        self.worker = Worker(self.store, self.config)
        self.addCleanup(self.worker.close)
        self.request = local_tools.Connect(name="Directory", url=self.service.url)

    def read(self, p):
        return local_tools.catalog(self.store, self.wid, OWNER, self.config, p)

    def enable(self):
        srv = self.read(self.request)
        self.assertEqual(srv["enabled"], [])
        self.assertFalse(srv["tools"][0]["unavailable"])
        self.assertTrue(srv["tools"][1]["unavailable"])
        self.assertTrue(srv["tools"][2]["unavailable"])
        return self.act("tool.switch", **rev(srv), name="directory", enabled=True)

    def prepare(self, srv, topic="returns"):
        return self.act("tool.review", **rev(srv), name="directory", thread=self.main["id"],
                        arguments={"topic": topic})

    def approve(self, job):
        return self.act("job.respond", **rev(job), choice="approve")

    def finish(self, job):
        for _ in range(100):
            self.worker.tick()
            item = self.get(job)
            if item["status"] not in ("queued", "running"):
                return item
            time.sleep(.01)
        self.fail("Local test request did not finish.")

    def test_review_deny_retry_receipt_and_exact_payload_without_history(self):
        self.act("brain.add", text="Context marker")
        self.finish(self.act("job.send", thread=self.main["id"], prompt="/today"))
        service = self.enable()
        proposal = self.prepare(service)
        self.assertEqual((proposal["status"], proposal["wait"]), ("waiting", "approval"))
        self.assertIn(self.service.url, proposal["proposal"]["text"])
        self.assertIn('"topic": "returns"', proposal["proposal"]["text"])
        with self.denied(422):
            self.act("job.respond", **rev(proposal), choice="edit", name="Unexpected", text="Different")
        with self.denied(422):
            self.act("job.redirect", **rev(proposal), text="/today")
        self.act("job.respond", **rev(proposal), choice="deny")
        with self.denied(409):
            self.approve(proposal)
        retry = self.act("job.retry", id=proposal["id"])
        self.assertEqual(retry["status"], "waiting")
        self.worker.tick()
        self.assertEqual(self.service.calls, [])
        self.approve(retry)
        saved = self.finish(retry)
        self.assertEqual(saved["status"], "completed", saved["result"])
        self.assertEqual(saved["result"], "Directory result for returns")
        self.assertEqual(saved["decision"], "approved")
        self.assertEqual(saved["retryOf"], proposal["id"])
        self.assertEqual(self.service.calls, [{"name": "directory", "arguments": {"topic": "returns"}}])
        sent = json.dumps(self.service.envelopes)
        for value in ["Context marker", self.wid, self.main["id"], OWNER, "/today", self.lead["name"]]:
            self.assertNotIn(value, sent)
        with self.open() as ctx:
            self.assertFalse(history.inherit(ctx, {}, saved, self.lead, None))
        with self.denied(422):
            self.act("job.send", thread=self.main["id"], prompt="use it", handoff=saved["id"])

    def test_invalid_fields_private_access_and_permission(self):
        service = self.enable()
        for args in [{}, {"topic": []}, {"topic": "", "count": 1}, {"topic": "a", "extra": 2},
                     {"topic": "a", "count": True}, {"topic": "a", "count": 6}, {"topic": "a", "format": "No"}]:
            with self.denied(422):
                self.act("tool.review", **rev(service), name="directory", arguments=args, thread=self.main["id"])
        for name in ["change", "online", "missing"]:
            with self.denied(422):
                self.act("tool.switch", **rev(service), name=name, enabled=True)
        self.join()
        with self.denied(404):
            self.act("tool.disconnect", OTHER, **rev(service))
        room = self.act("room.save", agents=[self.lead["id"]], name="Reports")
        thread = next(i for i in self.items("thread") if i["target"] == room["id"])
        with self.denied(422):
            self.act("tool.review", **rev(service), name="directory", thread=thread["id"], arguments={"topic": "a"})
        self.act("agent.change", **rev(self.lead), changes={"permission": "Read only"})
        with self.denied(422):
            self.prepare(service)
        self.assertFalse(self.service.calls)

    def test_refresh_after_changed_descriptor_closes_pending_and_requires_enablement(self):
        service = self.enable()
        job = self.prepare(service)
        self.service.tools[0]["description"] = "Changed"
        self.approve(job)
        failed = self.finish(job)
        self.assertEqual(failed["status"], "failed")
        self.assertIn("details changed", failed["result"])
        second = self.act("job.retry", id=job["id"])
        updated = self.read(local_tools.Edit(**rev(service)))
        self.assertFalse(updated["enabled"])
        self.assertEqual(self.get(second)["status"], "cancelled")
        self.assertEqual(self.service.calls, [])
        self.service.failure = 401
        error = self.read(local_tools.Edit(**rev(updated)))
        self.assertIn("sign-in", error["failure"])
        self.assertFalse(error["tools"])
        self.service.failure = 0
        success = self.read(local_tools.Edit(**rev(error)))
        self.assertFalse(success["failure"])
        self.assertTrue(success["tools"])

    def test_cancel_during_discovery_prevents_accepted_request(self):
        job = self.approve(self.prepare(self.enable()))
        self.service.hold = "tools/list"
        self.worker.tick()
        self.worker.tick()
        self.assertTrue(self.service.working.wait(3))
        self.act("job.stop", **rev(job))
        self.service.release.set()
        self.worker._pending[job["id"]][1].result(timeout=3)
        self.assertFalse(self.service.calls)
        self.assertEqual(self.get(job)["status"], "cancelled")

    def test_disconnect_during_call_discards_reply_and_recovery_never_replays(self):
        srv = self.enable()
        job = self.approve(self.prepare(srv))
        self.service.hold = "tools/call"
        self.worker.tick()
        self.worker.tick()
        self.assertTrue(self.service.working.wait(3))
        self.act("tool.disconnect", **rev(srv))
        self.service.release.set()
        self.worker._pending[job["id"]][1].result(timeout=3)
        self.worker.tick()
        stopped = self.get(job)
        self.assertEqual(stopped["status"], "cancelled")
        self.assertNotIn("Directory result", stopped["result"])
        self.assertFalse(self.items("toolServer"))
        job = self.approve(self.prepare(self.enable()))
        self.worker.tick()
        self.worker.tick()
        self.worker._pending[job["id"]][1].result(timeout=3)
        other = Worker(self.store, self.config)
        self.addCleanup(other.close)
        other.tick()
        other.tick()
        self.assertIn("interrupted", self.get(job)["result"])
        self.assertEqual(len(self.service.calls), 2)

    def test_exact_allowlist_transport_errors_and_no_grants(self):
        for url in ["https://example.invalid/mcp", self.service.url+"?key=value", self.service.url+"/..",
                    "http://user@127.0.0.1:1234/mcp", "http://127.0.0.1:80/mcp"]:
            with self.denied(422):
                tool_protocol.endpoint(url)
        with self.denied(403):
            self.read(local_tools.Connect(name="Other", url=self.service.url+"a"))
        self.assertEqual(self.service.envelopes, [])
        client = self.enterContext(TestClient(app_for(self.path, OWNER, background=False),
                                             base_url="http://127.0.0.1", headers={"x-agently": "local"}))
        result = client.post(f"/api/w/{self.wid}/local-tools", json=self.request.model_dump())
        self.assertEqual(result.status_code, 403)
        self.assertEqual(self.service.envelopes, [])
        for code in [302, 401, 502]:
            self.service.failure = code
            with self.denied(422):
                self.read(self.request)
            self.assertFalse(self.items("toolServer"))
        self.service.failure = 0
        self.service.tool_error = True
        job = self.finish(self.approve(self.prepare(self.enable())))
        self.assertEqual(job["status"], "failed")
        self.assertIn("reported an error", job["result"])
