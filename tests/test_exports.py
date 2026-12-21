"""Snapshot, expiry, cancellation and identity checks for account-wide downloads."""

import io
import json
import threading
from unittest.mock import patch
from zipfile import ZipFile

from fastapi.testclient import TestClient

from app import exports, workspaces
from app.server import app_for
from app.store import now
from app.worker import Worker
from tests.base import Case, OWNER, OTHER, rev


class Exports(Case):
    def setUp(self):
        super().setUp()
        self.join()
        self.me = self.client(OWNER)
        self.other = self.client(OTHER)
        self.start()

    def client(self, actor):
        return self.enterContext(TestClient(app_for(self.path, actor, background=False),
                                            base_url="http://127.0.0.1", headers={"x-agently": "local"}))

    def start(self):
        self.worker = Worker(self.store, self.config)
        self.addCleanup(self.worker.close)

    def finish(self):
        jobs = self.worker.exports
        clock = max(jobs.next_check, now())
        jobs.tick(clock)
        self.assertIsNotNone(jobs.future)
        jobs.future.result(timeout=5)
        jobs.tick(clock)

    def test_zip_is_personal_across_workspaces_and_keeps_original_file_bytes(self):
        with self.store.connect(True) as db:
            wid = workspaces.create_workspace(db, OWNER, "Second")
        otherpage = self.me.post(f"/api/w/{wid}/action/artifact.create",
                                 json={"name": "Handbook", "text": "# Notes\nThis is the second workspace."}).json()
        mine = self.act("brain.add", text="My own note")
        self.act("brain.add", OTHER, text="Hidden by owner")
        self.act("artifact.create", OTHER, name="Somebody else", text="A private file")
        self.act("artifact.create", OTHER, name="Shared by another", text="Another member", scope="workspace")
        with self.open() as ctx:
            # Temporary worker state must never be included in either format.
            from app.jobs import submit, Send
            job = submit(ctx, Send(prompt="/today", thread=self.main["id"]))
            job.update(status="running", claim="internal-worker-only")
            ctx.save(job)
        file_content = b"Hello, world.\n" * 90000
        with self.open() as ctx:
            from app.library import store_upload, Audience
            upload = store_upload(ctx, Audience(), "sample.csv", file_content, dict(
                text="Hello, world.", type="Documents", size=len(file_content), mime="text/csv", notice=""))
        self.assertNotIn("internal-worker-only", self.me.get(f"/api/w/{self.wid}/export").text)
        queued = self.me.post("/api/exports", json={}).json()
        self.assertEqual(queued["state"], "queued")
        self.assertEqual(self.me.post("/api/exports", json={}).status_code, 409)
        url = "/api/exports/" + queued["id"]
        self.assertEqual(self.me.get(url).status_code, 404)
        self.finish()
        ready = self.me.get("/api/exports").json()
        self.assertEqual(ready["state"], "ready")
        self.assertEqual(ready["files"], 2)
        self.assertEqual(ready["expires"] - ready["completed"], 7 * 86400000)
        self.assertEqual(self.other.get("/api/exports").json(), {"state": "none"})
        self.assertEqual(self.other.get(url).status_code, 404)
        self.assertEqual(self.other.post(url + "/remove", json={}).status_code, 404)
        response = self.me.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(len(response.content), ready["size"])
        with ZipFile(io.BytesIO(response.content)) as archive:
            self.assertIsNone(archive.testzip())
            for name in archive.namelist():
                self.assertFalse(name.startswith("/") or ".." in name.split("/"))
            combined = b"".join(archive.read(k) for k in archive.namelist())
            for hidden in [b"Hidden by owner", b"A private file", b"Shared by another", b"internal-worker-only"]:
                self.assertNotIn(hidden, combined)
            self.assertIn(b"My own note", archive.read(f"workspaces/{self.wid}/knowledge/{mine['id']}.md"))
            self.assertIn(b"## Request", archive.read(f"workspaces/{self.wid}/job/{job['id']}.md"))
            self.assertIn(b"second workspace", archive.read(f"workspaces/{wid}/files/{otherpage['id']}-Handbook.md"))
            self.assertEqual(archive.read(f"workspaces/{self.wid}/files/{upload['id']}-sample.csv"), file_content)
            self.assertEqual(set(json.loads(archive.read("account.json"))["workspaces"]), {self.wid, wid})

    def test_room_access_and_member_removal_revoke_download_even_after_rejoin(self):
        agent = self.hire(scope="workspace")
        room = self.act("room.save", name="Studio", agents=[agent["id"]], members=[OTHER])
        self.act("brain.add", OTHER, text="Only in Studio", scope="room", room=room["id"])
        queued = self.other.post("/api/exports", json={}).json()
        self.finish()
        url = "/api/exports/" + queued["id"]
        self.assertEqual(self.other.get(url).status_code, 200)
        self.act("room.save", name="Studio", agents=[agent["id"]], members=[], **rev(room))
        self.assertEqual(self.other.get(url).status_code, 404)
        queued = self.other.post("/api/exports", json={}).json()
        self.finish()
        url = "/api/exports/" + queued["id"]
        with ZipFile(io.BytesIO(self.other.get(url).content)) as data:
            self.assertNotIn(b"Only in Studio", b"".join(data.read(k) for k in data.namelist()))
        self.act("people.remove", address=OTHER)
        self.join()
        self.assertEqual(self.other.get(url).status_code, 404)

    def test_revoke_while_building_and_cancel_while_streaming(self):
        gate, done = threading.Event(), threading.Event()
        original = exports.write_workspace

        def hold(*args):
            gate.set()
            done.wait(timeout=5)
            return original(*args)

        self.other.post("/api/exports", json={})
        with patch("app.exports.write_workspace", side_effect=hold):
            self.worker.exports.tick(now())
            self.assertTrue(gate.wait(4))
            self.assertEqual(self.other.get("/api/exports").json()["state"], "preparing")
            self.act("people.remove", address=OTHER)
            done.set()
            self.worker.exports.future.result(timeout=5)
        self.assertEqual(self.other.get("/api/exports").json()["state"], "none")
        self.start()
        key = self.me.post("/api/exports", json={}).json()["id"]
        self.finish()
        with patch("app.exports.BLOCK", 128):
            stream = exports.contents(self.store, OWNER, key, self.me.get("/api/exports").json()["size"])
            self.assertEqual(len(next(stream)), 128)
            self.me.post(f"/api/exports/{key}/remove", json={}).raise_for_status()
            self.assertEqual(list(stream), [])

    def test_preparing_recovers_after_restart_failure_retry_and_expiry(self):
        key = self.me.post("/api/exports", json={}).json()["id"]
        with self.store.connect(True) as db:
            db.execute("UPDATE personal_exports SET state='preparing'")
        self.start()
        with patch("app.exports.ARCHIVE_LIMIT", 1):
            jobs = self.worker.exports
            jobs.tick(now())
            with self.assertRaises(exports.TooLarge):
                jobs.future.result(timeout=4)
            jobs.tick(now())
        self.assertEqual(self.me.get("/api/exports").json()["state"], "failed")
        queued = self.me.post("/api/exports", json={"previous": key}).json()
        self.assertNotEqual(queued["id"], key)
        self.finish()
        ready = self.me.get("/api/exports").json()
        url = "/api/exports/" + ready["id"]
        with patch("app.exports.now", return_value=ready["expires"]):
            self.assertEqual(self.me.get(url).status_code, 404)
            self.assertEqual(self.me.get("/api/exports").json()["state"], "expired")
        self.worker.exports.tick(ready["expires"] + 1)
        with self.store.connect(False) as db:
            self.assertIsNone(db.execute("SELECT archive FROM personal_exports").fetchone()[0])
