"""The import transaction accepts reviewed text only."""

from fastapi.testclient import TestClient

from app.server import app_for
from tests.base import Case, OTHER, OWNER

ROLE = dict(name="Trail planner", purpose="Prepare a trip plan",
            origin="Agent JSON", instructions="List a route and a return time.")
PLAN = dict(name="Brief", prompt="/today", frequency="Daily", at="07:00", zone="UTC", reviewed=True)


class AgentImports(Case):
    def test_unreviewed_or_operational_input_cannot_create_children(self):
        for add in [dict(permission="Just do it"), dict(location="Cloud"), dict(model="Other"),
                    dict(tools=["Brain"]), dict(scope="workspace"), dict(instructions="password: omit"),
                    dict(notes=[dict(name="Reference", text="Today", kind="page", reviewed=False)]),
                    dict(schedules=[dict(**PLAN, enabled=True)])]:
            with self.subTest(keys=list(add)), self.denied(422):
                self.act("agent.import", roles=[{**ROLE, **add}])
        self.assertEqual(self.items("agent"), [self.lead])

    def test_rollback_and_private_crew_recurring_plans_off(self):
        self.join()
        details = [dict(name="Brief", text="Bring water.", kind=k, reviewed=True)
                   for k in ("page", "skill")]
        first = dict(ROLE, notes=details)
        other = dict(ROLE, name="Scout", schedules=[dict(PLAN, zone="Unknown/place")])
        with self.denied(422):
            self.act("agent.import", roles=[first, other], roomName="Team")
        for kind in ("room", "artifact", "schedule", "skill", "agentImport"):
            self.assertFalse(self.items(kind))
        self.assertEqual(self.items("thread"), [self.main])
        other["schedules"] = [PLAN]
        result = self.act("agent.import", roles=[first, other], roomName="Team", lead=1)
        room = self.get(result["target"])
        self.assertEqual(self.get(room["lead"])["name"], "Scout")
        self.assertFalse(room["shared"])
        self.assertFalse(self.items("activation"))
        self.assertFalse(self.items("schedule")[0]["enabled"])
        self.assertEqual(self.items("artifact")[0]["agent"], result["roles"][0]["agent"])
        for role in result["roles"]:
            a = self.get(role["agent"])
            self.assertEqual((a["permission"], a["scope"], a["tools"], a["skills"]),
                             ("Ask me first", "private", [], []))
        for kind in ("room", "artifact", "schedule", "skill", "agentImport"):
            self.assertFalse(self.items(kind, OTHER))
        self.assertEqual([a["owner"] for a in self.items("agent", OTHER)], [OTHER])

    def test_repeated_http_confirmation_has_one_result_and_separate_nonce_space(self):
        app = app_for(self.path, OWNER, background=False)
        with TestClient(app, base_url="http://127.0.0.1",
                        headers={"x-agently": "local", "x-request-id": "import-test-form"}) as client:
            endpoint = f"/api/w/{self.wid}/action/"
            result = client.post(endpoint + "job.send", json={"thread": self.main["id"], "prompt": "/today"})
            self.assertEqual(result.json()["kind"], "job")
            first = client.post(endpoint + "agent.import", json={"roles": [ROLE]})
            second = client.post(endpoint + "agent.import", json={"roles": [ROLE]})
            self.assertEqual(first.json()["kind"], "agentImport")
            self.assertEqual(first.json(), second.json())
            self.assertEqual(len(self.items("agent")), 2)
