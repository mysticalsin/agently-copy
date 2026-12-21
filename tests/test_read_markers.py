from app import read_markers  # Registers the scoped action.
from tests.base import OTHER, rev
from tests.jobs_base import RunCase


class ReadMarkers(RunCase):
    def mark(self, *jobs):
        return self.act("dock.read", replies=[rev(j) for j in jobs])["changed"]

    def receipts(self):
        with self.open() as ctx:
            return ctx.prefs.get("read", {})

    def test_read_progress_merges_and_cannot_acknowledge_unseen_edits(self):
        first = self.advance(self.send("/today"))
        later = self.advance(self.send("/page Notes | Original"))
        agent = self.hire()
        thread = self.act("thread.main", id=agent["id"])
        second = self.advance(self.send("/today", thread=thread["id"]))
        self.assertTrue(self.mark(first, second))
        self.assertFalse(self.mark(first))
        edited = self.respond(later, "edit", text="Updated", name="Notes")
        self.assertFalse(self.mark(later))
        self.assertEqual(first["updated"], self.receipts()[first["thread"]])
        self.assertTrue(self.mark(edited))
        self.assertFalse(self.mark(first))
        self.assertEqual({thread["id"]: second["updated"], first["thread"]: edited["updated"]}, self.receipts())
        self.assertEqual("waiting", self.get(edited)["status"])
        self.assertFalse(self.items("artifact"))

    def test_room_branch_unfinished_and_foreign_markers_do_not_advance(self):
        self.join()
        queued = self.send("/today")
        with self.denied(422):
            self.mark(queued)
        valid = self.advance(queued)
        with self.denied(404):
            self.act("dock.read", actor=OTHER, replies=[rev(valid)])
        branch = self.act("thread.new", parent=self.main["id"])
        answer = self.advance(self.send("/today", thread=branch["id"]))
        with self.denied(422):
            self.mark(valid, answer)
        room = self.act("room.save", name="Library", agents=[self.lead["id"]])
        thread = next(t for t in self.items("thread") if t["room"] == room["id"])
        reply = self.advance(self.send("/today", thread=thread["id"]))
        with self.denied(422):
            self.mark(reply)
        self.assertEqual({}, self.receipts())
