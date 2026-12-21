"""Shared status, private attention, reminder recovery and membership changes."""

from app import attention
from tests.base import ADMIN, OTHER, OWNER, rev
from tests.test_rooms import RoomCase


class RoomTasks(RoomCase):
    def assign(self, assignee=OTHER, author=OWNER, **opts):
        return self.act("room.assign", author, **rev(self.get(self.room, author)), assignee=assignee,
                        title="Check the board deck", text="Compare the totals with the ledger.", **opts)

    def update(self, task, operation, actor=OTHER, **opts):
        return self.act("room.task", actor, **rev(task), operation=operation, **opts)

    def needs(self, who):
        with self.open(who) as ctx:
            return attention.summary(ctx, ctx.all())["ids"]

    def test_assignee_only_can_record_progress_and_outcome(self):
        self.join(ADMIN, role="admin")
        task = self.assign()
        self.assertEqual(task["thread"], self.thread)
        self.assertEqual(self.needs(OTHER), [task["id"]])
        self.assertFalse(self.needs(OWNER))
        self.assertFalse(self.needs(ADMIN))
        self.assertEqual(task["next"], 0)
        with self.denied(404):
            self.get(task, ADMIN)
        with self.denied():
            self.update(task, "complete", OWNER, note="Do not allow.")
        with self.denied(422):
            self.update(task, "complete")
        blocked = self.update(task, "block", note="Need October totals.")
        self.assertEqual(self.needs(OWNER), [blocked["id"]])
        with self.denied(409):
            self.update(task, "resume")
        resumed = self.update(blocked, "resume")
        self.assertFalse(self.needs(OWNER))
        changed = self.update(resumed, "progress", note="Found them.")
        done = self.update(changed, "complete", note="Totals match.")
        self.restart()
        self.assertEqual(self.get(task)["events"][-1]["note"], "Totals match.")
        self.assertFalse(self.needs(OTHER))
        self.assertFalse(self.needs(OWNER))
        with self.denied(422):
            self.update(done, "cancel", OWNER)

    def test_followup_is_opt_in_recovers_once_resets_on_progress_and_stops_when_blocked(self):
        hour = 3_600_000
        task = self.assign(cadence="Hourly")
        quiet = self.assign()
        late = task["next"] + 9*hour
        self.worker.tick(late)
        self.restart()
        self.worker.tick(late)
        first = self.get(task)
        self.assertEqual(first["next"], late + hour)
        self.assertEqual(first["nudges"], 1)
        new = self.update(first, "progress", note="Part one checked.")
        self.assertEqual(new["nudges"], 0)
        self.restart()
        for n in (1, 2, 3):
            self.worker.tick(new["next"] + (n-1)*hour)
            refreshed = self.get(task)
            self.assertEqual(refreshed["nudges"], n)
            self.assertEqual(refreshed["state"], "blocked" if n == 3 else "open")
        self.assertEqual([e["count"] for e in refreshed["events"] if e["event"] == "Follow-up"], [1, 1, 2, 3])
        self.assertEqual(refreshed["next"], 0)
        self.worker.tick(late + 100*hour)
        self.assertEqual(self.get(task), refreshed)
        self.assertEqual(self.get(quiet), quiet)
        self.assertEqual(self.needs(OWNER), [task["id"]])
        assigned = self.update(refreshed, "reassign", OWNER, assignee=OWNER)
        self.assertEqual(assigned["nudges"], 0)
        self.assertEqual(assigned["state"], "open")
        self.assertEqual(self.needs(OTHER), [quiet["id"]])

    def test_private_tasks_and_assignment_do_not_follow_a_departing_member(self):
        self.join(ADMIN)
        with self.denied(422):
            self.assign(ADMIN)
        with self.denied(404):
            self.act("room.assign", ADMIN, **rev(self.room), title="Cross-room", assignee=ADMIN)
        task = self.assign(cadence="Daily")
        reverse = self.assign(OWNER, OTHER)
        other = self.assign(OWNER)
        with self.denied():
            self.update(task, "reassign", OTHER, assignee=OWNER)
        with self.denied():
            self.update(task, "cancel")
        self.edit(members=[])
        self.assertEqual(self.get(task)["state"], "cancelled")
        self.assertEqual(self.get(reverse)["state"], "cancelled")
        self.assertEqual(self.needs(OWNER), [other["id"]])
        with self.denied(404):
            self.update(task, "progress", note="Now private.")
        self.edit(members=[OTHER])
        self.assertFalse(self.needs(OTHER))
        with self.denied(409):
            self.act("room.assign", id=self.room["id"], version=1, title="Stale", assignee=OTHER)

    def test_leave_workspace_removal_and_room_delete_stop_reminders(self):
        task = self.assign(cadence="Every three days")
        self.act("room.leave", OTHER, **rev(self.room))
        self.assertEqual(self.get(task)["next"], 0)
        self.edit(members=[OTHER])
        replacement = self.assign(cadence="Daily")
        self.act("people.remove", address=OTHER)
        self.assertEqual(self.get(replacement)["state"], "cancelled")
        self.worker.tick(replacement["next"] + 500)
        self.assertFalse(self.needs(OWNER))
        self.act("room.delete", **rev(self.get(self.room)), name=self.room["name"])
        self.assertFalse(self.items("roomTask"))

    def test_only_author_and_room_owner_can_cancel_or_reassign_anothers_task(self):
        self.join(ADMIN, role="admin")
        self.edit(members=[ADMIN, OTHER])
        item = self.assign(OTHER, OTHER)
        with self.denied():
            self.update(item, "cancel", ADMIN)
        changed = self.update(item, "reassign", OWNER, assignee=ADMIN)
        self.assertEqual(self.needs(ADMIN), [item["id"]])
        self.assertFalse(self.needs(OTHER))
        self.update(changed, "cancel", OTHER)
        self.assertFalse(self.needs(ADMIN))
