"""Local server lifetime, isolation and stale-window behavior."""

from fastapi.testclient import TestClient

from app.server import app_for
from app.store import SignedOut
from tests.base import Case, OWNER, OTHER


class Sessions(Case):
    def open_client(self, port, actor=OWNER):
        client = self.enterContext(TestClient(app_for(self.path, actor, port=port, background=False),
                                               base_url="http://127.0.0.1", headers={"x-agently": "local"}))
        session = client.get("/api/session").raise_for_status().json()
        client.local = session["local"]
        return client

    def end(self, client, mode, targets=(), *, code=200, confirm=OWNER, current=None):
        result = client.post("/api/account/sign-out", json=dict(current=current or client.local["id"],
                                                                  mode=mode, targets=list(targets), confirm=confirm))
        self.assertEqual(result.status_code, code, result.text[:120])
        if code == 200:
            self.assertEqual(result.json(), dict(here=mode == "here", ended=len(targets) or 1))

    def listing(self, client):
        return client.get("/api/account/sessions").raise_for_status().json()

    def test_close_blocks_old_reads_writes_worker_and_reopened_tab(self):
        a = self.open_client(4100)
        old = a.local
        self.end(a, "here", targets=[old["id"]], code=422)
        self.end(a, "here")
        for target in ("session", "catalog", "account/removal", "account/sessions", "exports", "models",
                       "w/" + self.wid, "w/" + self.wid + "/revision"):
            denial = a.get("/api/" + target)
            self.assertEqual(denial.status_code, 410)
            self.assertEqual(denial.headers["x-session-ended"], "signed-out")
        self.assertEqual(a.post("/api/workspaces", json=dict(name="Stale")).status_code, 410)
        with self.assertRaises(SignedOut):
            a.app.state.worker.tick()
        again = self.open_client(4100)
        self.assertNotEqual(again.local["epoch"], old["epoch"])
        self.assertEqual(len(self.listing(again)), 1)
        self.assertEqual(again.get("/api/session", headers={"X-Session-Epoch": str(old["epoch"])}).status_code, 410)
        self.assertEqual(again.get("/api/session").json()["workspaces"][0]["id"], self.wid)
        self.end(again, "here", current=old["id"], code=409)
        self.end(again, "here")
        with self.store.connect(False) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM local_sessions WHERE ended>0").fetchone()[0], 1)

    def test_sign_out_another_listener_or_everywhere_else_checks_exact_set(self):
        me = self.open_client(4100)
        peer = self.open_client(4101)
        other = self.open_client(4102, OTHER)
        peer_id = peer.local["id"]
        records = self.listing(me)
        self.assertEqual([i["port"] for i in records], [4100, 4101])
        self.assertEqual([i["here"] for i in records], [True, False])
        self.assertTrue(all(item["active"] >= item["started"] for item in records))
        self.end(me, "other", [peer_id], confirm=OTHER, code=422)
        self.end(me, "other", [me.local["id"]], code=422)
        self.end(me, "other", [other.local["id"]], code=409)
        self.end(me, "elsewhere", [peer_id, other.local["id"]], code=409)
        third = self.open_client(4103)
        self.end(me, "elsewhere", [peer_id], code=409)
        self.assertEqual(len(self.listing(peer)), 3)
        self.end(me, "other", [peer_id])
        self.end(me, "other", [peer_id], code=409)
        self.assertEqual(peer.get("/api/session").status_code, 410)
        self.assertEqual(len(self.listing(third)), 2)
        fourth = self.open_client(4104)
        self.end(me, "elsewhere", [third.local["id"], fourth.local["id"]])
        self.assertEqual(len(self.listing(me)), 1)
        self.assertEqual(len(self.listing(other)), 1)
        for client in (third, fourth):
            self.assertEqual(client.get("/api/session").status_code, 410)

    def test_normal_restart_preserves_epoch_and_closed_window_cannot_end_replacement(self):
        first = self.open_client(4100)
        second = self.open_client(4101)
        before = self.listing(first)
        second.app.state.store.next_contact = 0
        second.get("/api/w/" + self.wid + "/revision").raise_for_status()
        self.assertGreaterEqual(self.listing(first)[1]["active"], before[1]["active"])
        second.close()
        replacement = self.open_client(4101)
        self.assertEqual(replacement.local["epoch"], second.local["epoch"])
        self.assertNotEqual(replacement.local["id"], second.local["id"])
        self.end(first, "other", [second.local["id"]], code=409)
        self.assertEqual(len(self.listing(first)), 2)
