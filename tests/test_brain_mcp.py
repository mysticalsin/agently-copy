"""Read-only local sessions on synthetic, mutable workspaces."""

import io
import json
import subprocess
import sys

from app.brain_mcp import BrainServer, MAX_LINE
from app.catalog import SKILLS
from app.workspaces import create_workspace
from tests.base import Case, OWNER, OTHER, ADMIN, rev


def rpc(method, **params):
    return {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}


ready = {"jsonrpc": "2.0", "method": "notifications/initialized"}


class SharedBrain(Case):
    def client(self, actor=OWNER, workspace=None):
        server = BrainServer(self.path, workspace or self.wid, actor)
        self.assertIn("result", server.respond(rpc("initialize", protocolVersion="2025-06-18")))
        self.assertIsNone(server.respond(ready))
        return server

    def tool(self, method, **args):
        reply = self.client().respond(rpc("tools/call", name=method, arguments=args))["result"]
        self.assertFalse(reply["isError"], reply)
        self.assertEqual(json.loads(reply["content"][0]["text"]), reply["structuredContent"])
        return reply["structuredContent"]

    def test_stdio_handshake_read_and_refuse_mutations(self):
        note = self.act("brain.add", title="Alpha", text="Refund period 30 days.", scope="workspace")
        lines = [
            rpc("tools/list"), rpc("initialize", protocolVersion="2025-03-26"),
            ready, rpc("ping"), rpc("tools/list"), rpc("tools/call", name="read_memory",
                                                       arguments={"itemId": note["id"]}),
            rpc("tools/call", name="forget", arguments={"itemId": note["id"]}),
            rpc("tools/call", name="remember", arguments={"content": "unexpected"}),
            rpc("tools/call", name="save_page"), rpc("tools/call", name="search", arguments={"query": "Refund"}),
        ]
        result = subprocess.run(
            [sys.executable, "-m", "app.brain_mcp", "--db", str(self.path), "--user", OWNER,
             "--workspace", self.wid, "--shared-read-only"],
            input="".join(json.dumps(line) + "\n" for line in lines), capture_output=True, text=True,
            timeout=10, check=True)
        self.assertEqual(result.stderr, "")
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(rows), 9)
        self.assertEqual(rows[0]["error"]["code"], -32002)
        self.assertEqual(rows[1]["result"]["protocolVersion"], "2025-03-26")
        self.assertEqual(rows[2]["result"], {})
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in rows[3]["result"]["tools"]))
        self.assertEqual(len(rows[3]["result"]["tools"]), 5)
        body = rows[4]["result"]["structuredContent"]
        self.assertEqual((body["content"], body["revision"]), (note["text"], 1))
        self.assertTrue(body["path"].endswith(".md"))
        self.assertTrue(all(r["error"]["code"] == -32602 for r in rows[5:8]))
        hit = rows[-1]["result"]["structuredContent"]["matches"][0]
        self.assertEqual(hit["source"]["id"], note["source"])
        self.assertEqual(hit["itemId"], note["id"])
        self.assertGreater(hit["score"], 0)
        self.assertEqual(self.items("knowledge"), [note])

    def test_only_approved_enabled_shared_material_and_immediate_revocation(self):
        self.join()
        self.join(ADMIN, role="admin")
        a = self.hire(scope="workspace")
        room = self.act("room.save", agents=[a["id"]], members=[OTHER], name="Reports")
        self.act("brain.add", text="Ref internal room", scope="room", room=room["id"])
        self.act("brain.add", text="Ref internal private")
        self.act("brain.add", text="Ref internal specialist", scope="workspace", agent=a["id"])
        off = self.act("brain.add", text="Ref internal disabled", scope="workspace")
        self.act("source.toggle", **rev(self.get(off["source"])), enabled=False)
        pending = self.act("brain.add", text="Ref internal unreviewed", scope="workspace", sourceType="Imported")
        rejected = self.act("brain.add", text="Ref internal rejected", scope="workspace", sourceType="Imported")
        self.act("brain.review", **rev(rejected), decision="rejected")
        note = self.act("brain.add", text="Ref published", scope="workspace")
        admin = self.client(ADMIN)
        for request in [rpc("tools/call", name="list_memories"),
                        rpc("tools/call", name="search", arguments={"query": "Ref"}),
                        rpc("prompts/get", name="catch_me_up"), rpc("prompts/get", name="company_context"),
                        rpc("prompts/get", name="recall", arguments={"topic": "Ref"})]:
            reply = json.dumps(admin.respond(request))
            self.assertNotIn("internal", reply)
            self.assertIn("published", reply)
        self.assertEqual(len(self.tool("list_memories")["memories"]), 1)
        self.act("brain.review", **rev(pending), decision="approved")
        hits = self.tool("search", query="Ref")["matches"]
        self.assertCountEqual([r["itemId"] for r in hits], [note["id"], pending["id"]])
        self.assertEqual(len(self.tool("list_memories")["memories"]), 1)
        self.act("source.access", **rev(self.get(note["source"])), scope="private")
        reply = admin.respond(rpc("tools/call", name="read_memory", arguments={"itemId": note["id"]}))
        self.assertTrue(reply["result"]["isError"])
        self.assertNotIn("published", json.dumps(reply))
        self.act("people.role", address=ADMIN, role="member")
        self.assertEqual(admin.respond(rpc("tools/list"))["error"]["code"], -32001)
        with self.store.connect(True) as db:
            wid = create_workspace(db, OWNER, "Second")
        self.assertEqual(self.client(workspace=wid).respond(rpc(
            "tools/call", name="list_memories"))["result"]["structuredContent"]["memories"], [])
        self.assertEqual(BrainServer(self.path, wid, ADMIN).respond(rpc("initialize"))["error"]["code"], -32001)

    def test_skill_selection_uses_current_workspace_activation(self):
        key = next(iter(SKILLS))
        self.act("skill.save", name="Personal", instructions="Local only.")
        copy = self.act("skill.save", name=key, instructions="Review orders.", scope="workspace")
        self.act("skill.set", key=key, previous=False, enabled=True)
        self.assertEqual(len(self.tool("list_skills")["skills"]), 2)
        self.assertEqual(self.tool("get_skill", name=key, format="json")["instructions"], SKILLS[key])
        body = self.tool("get_skill", id=copy["id"])
        self.assertEqual(body["filename"], "SKILL.md")
        self.assertTrue(body["content"].startswith("---\nname:"))
        self.assertIn("Review orders.", body["content"])
        prompts = self.client().respond(rpc("prompts/list"))["result"]["prompts"]
        self.assertNotIn("Personal", json.dumps(prompts))
        self.assertEqual(len(prompts), 5)
        self.act("skill.set", key=copy["id"], previous=True, enabled=False)
        self.assertEqual(len(self.tool("list_skills")["skills"]), 1)
        call = rpc("tools/call", name="get_skill", arguments={"id": copy["id"]})
        self.assertTrue(self.client().respond(call)["result"]["isError"])

    def test_protocol_validation_and_parse_recovery(self):
        client = self.client()
        invalid = [{"query": ""}, {"query": "x", "limit": 51}, {"query": "x", "limit": True},
                   {"query": "x", "workspace": "other"}, ["x"]]
        for args in invalid:
            reply = client.respond(rpc("tools/call", name="search", arguments=args))
            self.assertEqual(reply["error"]["code"], -32602)
        data = b"{\n" + b"x" * (MAX_LINE + 20) + b"\n" + json.dumps(rpc("ping")).encode() + b"\n"
        result = io.BytesIO()
        client.serve(io.BytesIO(data), result)
        replies = [json.loads(row) for row in result.getvalue().splitlines()]
        self.assertEqual([r["error"]["code"] for r in replies[:2]], [-32700, -32600])
        self.assertEqual(replies[-1]["result"], {})
