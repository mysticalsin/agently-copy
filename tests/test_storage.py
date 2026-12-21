from unittest.mock import patch

from app import library, storage, workspaces
from tests.base import Case, OTHER


class TestStorage(Case):
    def measure(self):
        with self.open() as ctx:
            report = storage.measure(ctx, self.path)
        self.assertEqual(sum(report["sizes"].values()), report["total"])
        return report

    def test_size_counts_blobs_and_revisions_without_leaking_other_owners(self):
        self.join()
        before = self.measure()
        self.assertEqual(0, before["sizes"]["uploads"])
        with self.open(OTHER) as ctx:
            for scope in ("workspace", "private"):
                library.store_upload(ctx, library.Audience(scope=scope), "Trial.txt", b"abc", {})
        with self.store.connect(True) as db:
            workspaces.create_workspace(db, OTHER, "Separate")
        self.assertEqual(before["total"], self.measure()["total"])
        with self.open() as ctx:
            item = library.store_upload(ctx, library.Audience(), "Draft.txt", b"first", {})
            item.update(name="Change.txt")
            ctx.save(item, history=True)
        result = self.measure()
        self.assertGreater(result["sizes"]["library"], 0)
        self.assertGreater(result["sizes"]["revisions"], 0)
        self.assertEqual(5, result["sizes"]["uploads"])
        self.assertEqual(before["count"] + 1, result["count"])
        self.assertGreater(result["free"], 0)
        with self.open() as ctx:
            ctx.remove(item)
        self.assertEqual(before["total"], self.measure()["total"])

    def test_free_disk_unavailable_and_room_expiry(self):
        self.join()
        with self.open(OTHER) as ctx:
            room = ctx.create("room", dict(members=[ctx.actor, self.lead["owner"]]))
        before = self.measure()
        with self.open() as ctx:
            library.store_upload(ctx, library.Audience(scope="room", room=room["id"]), "Note.md", b"test", {})
        self.assertEqual(4, self.measure()["sizes"]["uploads"])
        with self.open(OTHER) as ctx:
            room.update(members=[ctx.actor])
            ctx.save(room)
        with patch("app.storage.disk_usage", side_effect=OSError):
            result = self.measure()
        self.assertEqual(before["total"], result["total"])
        self.assertIsNone(result["free"])
