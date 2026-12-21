import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from fastapi.testclient import TestClient

from app.server import app_for, configuration
from tests.base import Case, OWNER, OTHER, rev
from tests.local_site import site


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"<html lang='en'><title>Studio</title><h1>Work</h1><img src='example'></html>")

    def log_message(self, *args):
        pass


class HTTP(Case):
    def client(self, actor=OWNER, config=None):
        app = app_for(self.path, actor, background=False, config=config)
        return self.enterContext(TestClient(app, base_url="http://127.0.0.1", headers={"x-agently": "local"}))

    def setUp(self):
        super().setUp()
        self.api = f"/api/w/{self.wid}"
        self.me = self.client()
        self.other = self.client(OTHER)

    def test_scope_and_origin_checks(self):
        self.assertEqual(self.me.get(self.api, headers={"host": "other.invalid"}).status_code, 403)
        self.assertEqual(self.me.get(self.api, headers={"origin": "https://other.invalid"}).status_code, 403)
        self.assertEqual(self.me.post("/api/workspaces", json={"name": "No"},
                                      headers={"x-agently": ""}).status_code, 403)
        self.assertEqual(self.other.get(self.api).status_code, 404)
        self.assertEqual(self.me.post(self.api + "/action/people.invite", json={"address": OTHER}).status_code, 200)
        self.assertEqual(self.other.get(self.api).status_code, 404)
        self.assertEqual(self.other.post(f"/api/invitations/{self.wid}", json={"accept": True}).status_code, 200)
        self.assertEqual(self.other.get(self.api).json()["role"], "member")
        self.assertEqual(self.other.post(self.api + "/action/people.invite",
                                         json={"address": "new@example.invalid"}).status_code, 403)
        self.assertEqual(self.other.get(self.api + "/item/" + self.lead["id"]).status_code, 404)
        self.assertEqual(self.me.get("/api/session").json()["user"]["address"], OWNER)
        self.assertEqual(len(self.me.get("/api/catalog").json()["agents"]), 15)

    def test_shared_brain_preview_uses_admin_rights_and_only_metadata(self):
        self.join()
        url = self.api + "/brain-client"
        self.assertEqual(self.other.get(url).status_code, 403)
        self.act("brain.add", title="Private", text="Text")
        shared = self.act("brain.add", title="Available", text="Shared text", scope="workspace")
        self.act("skill.save", name="Team method", instructions="Private instructions")
        reply = self.me.get(url).json()
        self.assertEqual(reply["knowledge"], [dict(id=shared["id"], title="Available", type="Memory")])
        self.assertEqual(reply["skills"], [])
        self.act("people.role", role="admin", address=OTHER)
        self.assertEqual(self.other.get(url).json()["knowledge"], reply["knowledge"])

    def test_upload_edit_access_and_ranges(self):
        self.join()
        body = {"file": ("sample.md", b"welcome here", "text/plain")}
        result = self.me.post(self.api + "/upload", files=body, data={"metadata": json.dumps({"purpose": "brain"})})
        self.assertEqual(result.status_code, 200, result.text)
        key = result.json()["id"]
        url = self.api + "/files/" + key
        self.assertEqual(self.me.get(url).content, b"welcome here")
        response = self.me.get(url, headers={"Range": "bytes=1-3"})
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response.content, b"elc")
        self.assertEqual(self.me.get(url, headers={"Range": "bytes=60-80"}).status_code, 416)
        self.assertEqual(self.other.get(url).status_code, 404)
        self.assertEqual(self.other.get(self.api + "/history/" + key).status_code, 404)
        self.assertEqual(self.other.get(self.api + "/item/" + result.json()["knowledge"]).status_code, 404)
        self.assertEqual(self.me.post(self.api + "/upload", files=body, data={"metadata": "oops"}).status_code, 422)

    def test_page_visibility_content_search_and_revoke(self):
        self.join()
        page = self.act("artifact.create", name="Outlook", text="forecast Àpril")
        def search(user):
            return user.post(self.api + "/library-search", json={"query": "àPRIL"}).json()
        def change(user, version, scope):
            data = dict(id=page["id"], version=version, scope=scope)
            return user.post(self.api + "/action/artifact.share", json=data)
        self.assertEqual(search(self.other), [])
        self.assertEqual(search(self.me), [page["id"]])
        self.assertEqual(change(self.me, 1, "workspace").status_code, 200)
        self.assertEqual(search(self.other), [page["id"]])
        self.assertEqual(change(self.other, 2, "private").status_code, 403)
        self.assertEqual(change(self.me, 1, "private").status_code, 409)
        self.assertEqual(change(self.me, 2, "private").status_code, 200)
        self.assertEqual(search(self.other), [])
        self.assertEqual(self.other.get(self.api + "/files/" + page["id"]).status_code, 404)

    def test_safe_replay_and_delete(self):
        headers = {"x-request-id": "client-event-123"}
        data = dict(prompt="/today", thread=self.main["id"])
        a, b = [self.me.post(self.api + "/action/job.send", json=data, headers=headers).json() for _ in range(2)]
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(len(self.items("job")), 1)
        self.join()
        batch = dict(requests=["client-event-123", "never-delivered"])
        for client, accepted in ((self.me, ["client-event-123"]), (self.other, [])):
            res = client.post(self.api + "/confirmations", json=batch)
            self.assertEqual(res.json(), {"accepted": accepted})
        self.assertEqual(self.me.post(self.api + "/confirmations", json={"requests": ["bad"]}).status_code, 422)
        action = self.api + "/action/workspace.delete"
        revision = self.me.get(self.api).json()["revision"]
        body = dict(name="Studio", revision=revision)
        self.assertEqual(self.other.post(action, json=body).status_code, 403)
        self.assertEqual(self.me.post(action, json=dict(body, name="Other")).status_code, 422)
        self.assertEqual(self.me.post(action, json=body).status_code, 200)
        self.assertEqual(self.me.get(self.api).status_code, 404)
        with self.store.connect(False) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM entries").fetchone()[0], 0)

    def test_web_import_and_audit(self):
        local = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
        self.addCleanup(local.server_close)
        self.addCleanup(local.shutdown)
        threading.Thread(target=local.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{local.server_port}"
        data = {"sourceType": "Webpage", "url": base + "/page"}
        self.assertEqual(self.me.post(self.api + "/webpage", json=data).status_code, 403)
        enabled = self.client(config=configuration(sites=[base]))
        result = enabled.post(self.api + "/webpage", json=data)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["state"], "pending")
        self.assertIn("Studio", result.json()["text"])
        self.act("settings", group="workspace", values=dict(website=base + "/page"))
        checks = enabled.post(self.api + "/audit", json={}).json()["checks"]
        self.assertFalse(checks["Image alternatives"])
        self.assertTrue(checks["Language"])

    def test_outside_agent_in_memory_no_credentials_or_history(self):
        import httpx
        origin = "https://fixture.invalid"
        seen = []

        def handler(request):
            self.assertNotIn("authorization", request.headers)
            self.assertNotIn("cookie", request.headers)
            if request.method == "GET":
                return httpx.Response(200, json={"name": "Test agent", "url": origin + "/a2a"})
            body = json.loads(request.content)
            seen.append(body["params"])
            return httpx.Response(200, json={"id": body["id"], "result": {
                "kind": "message", "role": "agent", "parts": [{"kind": "text", "text": "Fixture reply"}]}})

        config = configuration(agent_origins=[origin])
        config["fixture"] = httpx.MockTransport(handler)
        client = self.client(config=config)
        card = {"url": origin + "/.well-known/agent-card.json"}
        url = self.api + "/outside"
        self.assertEqual(self.me.post(url, json=card).status_code, 403)
        item = client.post(url, json=card).json()
        endpoint = url + "/" + item["id"]
        self.join()
        self.assertEqual(self.other.post(endpoint, json=dict(prompt="Denied")).status_code, 404)
        self.assertEqual(client.post(endpoint, json=dict(prompt="Review")).json()["result"], "Fixture reply")
        self.assertEqual(len(seen), 1)
        self.assertEqual(list(seen[0]), ["message"])
        self.assertEqual(seen[0]["message"]["parts"], [{"kind": "text", "text": "Review"}])
        self.act("outside.remove", id=item["id"], version=item["version"])
        self.assertFalse(self.items("outsideTurn"))

    def test_calendar_snapshot_and_read_only_reader(self):
        self.act("schedule.save", name="Review, work", prompt="/today", agent=self.lead["id"])
        response = self.me.get(self.api + "/schedules.ics")
        self.assertIn("SUMMARY:Review\\, work", response.text)
        self.assertGreaterEqual(response.text.count("BEGIN:VEVENT"), 59)
        self.assertNotIn("prompt", response.text)
        self.assertEqual(self.me.get("/api/models").json(), {
            "enabled": False, "available": [], "missing": [], "status": "disabled"})
        self.assertEqual(self.me.post(self.api + "/read-page", json=dict(
            agent=self.lead["id"], url="https://fixture.invalid/")).status_code, 403)

    def test_room_reader_requires_current_access_before_and_after_loading(self):
        self.join()
        host = self.hire(scope="workspace")
        room = self.act("room.save", name="Map", agents=[host["id"]], members=[OTHER])
        web = site(self)
        client = self.client(OTHER, configuration(sites=[web.origin]))
        endpoint = self.api + "/read-page"
        data = dict(room=room["id"], agent=host["id"], url=web.origin + "/slow")
        wrong = client.post(endpoint, json=dict(data, agent=self.lead["id"]))
        self.assertEqual(wrong.status_code, 422)
        self.assertEqual(web.requests, [])
        with ThreadPoolExecutor(max_workers=1) as pool:
            response = pool.submit(client.post, endpoint, json=data)
            try:
                self.assertTrue(web.entered.wait(4))
                self.act("room.save", **rev(room), name=room["name"], agents=room["agents"])
            finally:
                web.release.set()
            result = response.result(timeout=5)
        self.assertEqual(result.status_code, 404)
        self.assertNotIn("Ridge", result.text)
        self.assertEqual(client.post(endpoint, json=data).status_code, 404)
        self.assertEqual(len(web.requests), 1)
