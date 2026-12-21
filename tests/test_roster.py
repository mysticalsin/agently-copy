from app.workspaces import answer_invite, create_workspace
from tests.base import ADMIN, OTHER, OWNER, Case, rev


class Roster(Case):
    def test_entitlement_and_invitations(self):
        self.act("people.invite", address=OTHER)
        with self.denied(404):
            self.items("agent", OTHER)
        with self.denied(404), self.store.connect(True) as db:
            answer_invite(db, ADMIN, self.wid, True)
        self.join()
        self.join(ADMIN, "admin")
        self.assertNotEqual(self.items("agent", OTHER)[0]["id"], self.lead["id"])
        with self.denied():
            self.act("people.invite", OTHER, address="missing@example.invalid")
        with self.denied():
            self.act("people.invite", ADMIN, address="missing@example.invalid", role="admin")
        with self.denied():
            self.act("people.role", ADMIN, address=OTHER, role="admin")
        self.act("people.role", address=OTHER, role="owner")
        with self.denied():
            self.act("people.role", address=OTHER, role="member")
        self.act("people.role", OTHER, address=ADMIN, role="member")

    def test_personal_settings_workspace_boundaries_and_conflicts(self):
        self.join()
        self.act("settings", group="personal", values={"look": "Light"})
        self.act("settings", group="member", values={"panelWidth": 520})
        with self.denied(409):
            self.act("settings", group="personal", values={"look": "Dusk"}, previous={"look": "Graphite"})
        with self.denied(422):
            self.act("settings", group="personal", values={"look": "Invalid"})
        with self.denied():
            self.act("settings", OTHER, group="workspace", values={"parallel": 5})
        with self.store.connect(True) as db:
            wid = create_workspace(db, OWNER, "Other")
        with self.open(wid=wid) as ctx:
            from app.settings import personal
            self.assertEqual(personal(ctx)["look"], "Light")
            self.assertEqual(ctx.prefs, {})
            with self.denied(404):
                ctx.get(self.lead["id"])
        with self.open(OTHER) as ctx:
            self.assertEqual(personal(ctx)["look"], "Graphite")

    def test_sharing_is_independent_of_conversations(self):
        self.join()
        agent = self.hire(scope="workspace")
        self.assertEqual(self.get(agent, OTHER)["owner"], OWNER)
        another = self.act("thread.main", OTHER, id=agent["id"])
        mine = self.act("thread.main", id=agent["id"])
        self.assertNotEqual(mine["id"], another["id"])
        with self.denied(404):
            self.get(mine, OTHER)
        with self.denied():
            self.act("agent.change", OTHER, **rev(agent), changes=dict(name="Overwritten"))
        with self.denied(422):
            self.act("agent.change", **rev(agent), changes=dict(permission="Just do it"))
        self.act("agent.change", **rev(agent), changes=dict(title="Writer"))
        with self.denied(409):
            self.act("agent.change", **rev(agent), changes=dict(title="Research"))

    def test_room_and_team_transactions(self):
        self.join()
        with self.denied(422):
            self.act("room.save", name="Private", agents=[self.lead["id"]], members=[OTHER])
        with self.denied(422):
            self.act("team.hire", template="Sales team", name="Sales", lead="Unlisted")
        self.assertEqual(len(self.items("agent")), 1)
        room = self.act("team.hire", template="Sales team", name="Sales", shared=True,
                        choices={"Prospector": "skip"})["room"]
        self.assertEqual(len(room["agents"]), 4)
        with self.denied(404):
            self.get(room, OTHER)
        self.act("room.save", **rev(room), name=room["name"], members=[OTHER], agents=room["agents"])
        self.assertTrue(self.get(room, OTHER)["shared"])
        with self.denied(422):
            self.act("agent.change", **rev(self.get(room["lead"])), changes=dict(scope="private"))

    def test_org_history_cycle_and_revocation(self):
        from unittest.mock import patch
        from app import org
        today = org.month_index()
        self.join()
        with patch("app.org.month_index", return_value=today - 1):
            self.act("people.report", address=OTHER, manager=OWNER)
            self.hire("Private")
            visible = self.hire("Shared", scope="workspace", reports=OTHER)
        with self.denied(422):
            self.act("people.report", address=OWNER, manager=OTHER)
        with self.open(OTHER) as ctx:
            past = org.history(ctx)["past"]
            self.assertEqual(len(past), 1)
            self.assertEqual(len(past[0]["agents"]), 2)
            self.assertIn(visible["id"], [a["id"] for a in past[0]["agents"]])
            self.assertNotIn("Private", [a["name"] for a in past[0]["agents"]])
        self.act("agent.change", **rev(visible), changes={"scope": "private"})
        with self.open(OTHER) as ctx:
            self.assertEqual(len(org.history(ctx)["past"][0]["agents"]), 1)
        self.act("people.remove", address=OTHER)
        self.assertFalse(self.get(visible).get("reports"))

    def test_people_and_roles(self):
        self.join()
        group = self.act("group.save", name="People", people=[OTHER, OWNER])
        self.act("people.report", address=OTHER, manager=OWNER)
        with self.denied(422):
            self.act("people.report", address=OWNER, manager=OTHER)
        with self.denied():
            self.act("group.delete", OTHER, **rev(group))
        self.act("group.delete", **rev(group))
        self.assertEqual(self.items("group"), [])

    def test_skills_and_branch(self):
        skill = self.act("skill.save", name="Outline", instructions="Group by date.")
        self.hire(skills=[skill["id"]])
        with self.denied(422):
            self.act("skill.remove", **rev(skill))
        branch = self.act("thread.new", parent=self.main["id"])
        self.assertEqual(branch["type"], "side")
        self.act("thread.change", **rev(branch), changes=dict(closed=True))
        self.assertTrue(self.get(branch)["closed"])
