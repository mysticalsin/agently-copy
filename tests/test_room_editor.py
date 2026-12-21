"""Room creation, participant order and explicit publication of private specialists."""

from app import workspaces
from tests.base import Case, OTHER, rev


class RoomEditor(Case):
    def test_room_limits_include_owner_and_enforce_one_current_lead(self):
        agents = [self.hire("Helper " + str(i))["id"] for i in range(13)]
        with self.denied(422):
            self.act("room.save", name="Full", agents=agents)
        with self.denied(422):
            self.act("room.save", name="Out of room", agents=agents[:4], lead=agents[9])
        full = self.act("room.save", name="Team", agents=agents[:12])
        self.assertEqual(full["lead"], agents[0])
        people = [f"p{i}@example.invalid" for i in range(49)]
        with self.store.connect(True) as db:
            for person in people:
                workspaces.introduce(db, person)
                db.execute("INSERT INTO members(workspace,address,role) VALUES (?,?,'member')", (self.wid, person))
        shared = self.hire(scope="workspace")
        data = dict(name="Session", agents=[shared["id"]])
        with self.denied(422):
            self.act("room.save", **data, members=people)
        self.act("room.save", **data, members=people[:-1])
        with self.denied(422):
            self.act("room.save", **data, members=[people[1], people[1]])

    def test_share_requires_reviewed_version_atomic_roster_and_admin(self):
        first = self.hire("First")
        second = self.hire("Second")
        form = dict(name="Team", agents=[first["id"], second["id"]], shared=True,
                    shareAgents=[rev(first)])
        with self.denied(422):
            self.act("room.save", **form)
        self.assertEqual(self.get(first)["scope"], "private")
        self.assertFalse(self.items("room"))
        revised = self.act("agent.change", **rev(second), changes={"instructions": "Review differently."})
        form["shareAgents"].append(rev(second))
        with self.denied(409):
            self.act("room.save", **form)
        self.assertEqual(self.get(first)["scope"], "private")
        form["shareAgents"][-1] = rev(revised)
        self.join()
        with self.denied():
            self.act("room.save", OTHER, **form)
        with self.denied(422):
            self.act("room.save", **dict(form, agents=[first["id"]]))
        shared = self.act("room.save", **form)
        self.assertNotIn("shareAgents", shared)
        self.assertEqual(self.get(revised, OTHER)["scope"], "workspace")
        self.assertFalse(self.items("room", OTHER))
        self.assertFalse([t for t in self.items("thread", OTHER) if t["target"] == first["id"]])
        with self.denied(422):
            self.act("room.save", name="No", shared=True, agents=[self.lead["id"]],
                     shareAgents=[rev(self.lead)])
