"""Synthetic local directories. No path is ever taken from the browser."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from app import brain, folder_io as disk, folder_sync
from app.server import app_for
from app.store import now
from tests.base import OWNER, OTHER, rev
from tests.jobs_base import RunCase


class Folders(RunCase):
    def setUp(self):
        super().setUp()
        self.root = self.path.parent / "reading"
        self.root.mkdir()
        self.path1 = self.root / "Costs.txt"
        self.path1.write_text("Pier entry is three pounds.")
        self.config.update(folders=disk.locations([f"Board={self.root}"]), folder_user=OWNER)
        self.epoch = now()

    def connect(self, rules=None):
        return self.act("folder.connect", name="Board", binding=disk.binding(self.root),
                        rules=rules or {"/": True})

    def sync(self, plus=0, expected=True):
        self.assertEqual(folder_sync.scan_once(self.store, self.config, self.epoch + plus), expected)
        return next(iter(self.items("folder")), None)

    def mode(self, mode, record=None):
        return self.act("folder.control", **rev(record or self.items("folder")[0]), mode=mode)

    def test_selection_boundaries_inventory_and_review(self):
        self.join()
        sub = self.root / "Handouts"
        sub.mkdir()
        (sub / "Book.txt").write_text("Friday only")
        (sub / "Ignore.txt").write_text("Spare")
        (self.root / "also.txt").write_text("Blue")
        (self.root / "handout.doc").write_text("Old")
        (self.root / "image.png").write_bytes(b"Malformed")
        (self.root / ".hidden").write_text("Not selected")
        (self.root / "credentials.txt").write_text("Ignored")
        (self.root / "shortcut.txt").symlink_to(self.path1)
        with patch("app.folder_io.read_entry", side_effect=AssertionError("Read before selection")):
            preview = disk.scan(self.root).choices()
        self.assertCountEqual(preview["skipped"], ["handout.doc", "shortcut.txt"])
        self.assertEqual(preview["omitted"], 2)
        plan = self.connect({"Handouts/": True, "Handouts/Ignore.txt": False, "Costs.txt": True, "image.png": True})
        with self.denied():
            self.act("folder.connect", OTHER, name="Board", binding=plan["binding"], rules={"/": True})
        with self.denied(404):
            self.act("folder.control", OTHER, **rev(plan), mode="disconnect")
        folder = self.sync()
        self.assertEqual(folder["status"], "Synced with skips")
        self.assertIn("image.png", folder["skipped"])
        self.assertCountEqual(folder["manifest"], ["Costs.txt", "Handouts/Book.txt"])
        self.assertFalse(self.items("artifact", OTHER))
        self.assertFalse(self.items("knowledge", OTHER))
        self.assertFalse(self.items("folder", OTHER))
        with self.open() as ctx:
            self.assertFalse(brain.search(ctx, "Pier"))
        entry = folder["manifest"]["Costs.txt"]
        note = self.act("brain.review", **rev(self.get(entry["knowledge"])), decision="approved")
        with self.open() as ctx:
            self.assertIn("Pier", brain.search(ctx, "Pier")[0]["excerpt"])
            self.assertFalse(brain.search(ctx, "Pier", room=dict(id="room", shared=False)))
        with self.denied(422):
            self.act("source.access", **rev(self.get(entry["source"])), scope="workspace")
        with self.denied(422):
            self.act("artifact.copy", **rev(self.get(entry["artifact"])), name="Copy", scope="workspace")
        with self.denied(422):
            self.act("brain.add", sourceType="File", artifact=entry["artifact"])
        self.act("brain.edit", **rev(note), area="Business", title="Costs", text="Updated only here")
        self.assertEqual(self.path1.read_text(), "Pier entry is three pounds.")
        (self.root / "New.txt").write_text("not added")
        (sub / "New.txt").write_text("yes")
        self.sync(59_999, False)
        folder = self.sync(60_000)
        self.assertEqual(folder["changes"], 1)
        self.assertEqual(self.get(note)["text"], "Updated only here")
        self.assertNotIn("New.txt", folder["manifest"])
        self.assertIn("Handouts/New.txt", folder["manifest"])

    def test_rename_edit_restart_delete_pause_unavailable_and_disconnect(self):
        self.connect()
        record = self.sync()["manifest"]["Costs.txt"]
        note = self.act("brain.review", **rev(self.get(record["knowledge"])), decision="approved")
        renamed = self.path1.rename(self.root / "Rates.txt")
        self.restart()
        self.mode("sync")
        synced = self.sync(1000)
        self.assertEqual(synced["manifest"]["Rates.txt"]["source"], record["source"])
        self.assertEqual(self.get(note)["state"], "approved")
        self.mode("pause")
        renamed.write_text("New admission price")
        self.sync(64_000, False)
        self.assertEqual(self.get(note)["state"], "approved")
        self.mode("resume")
        self.sync(65_000)
        changed = self.get(note)
        self.assertEqual((changed["text"], changed["state"]), ("New admission price", "pending"))
        self.assertTrue(self.get(record["source"])["relative"].endswith("Rates.txt"))
        revised = self.get(record["artifact"])
        with self.open() as ctx:
            version = ctx.one("SELECT min(version) FROM revisions WHERE entry=?", revised["id"])[0]
        with self.denied(422):
            self.act("restore", **rev(revised), revision=version)
        moved = self.root.rename(self.root.parent / "moved")
        self.root.mkdir()
        self.mode("sync")
        failed = self.sync(67_000)
        self.assertEqual(failed["issue"], disk.UNAVAILABLE)
        self.assertEqual(self.get(note), changed)
        self.root.rmdir()
        moved.rename(self.root)
        renamed.write_bytes(b"Cannot read\x00")
        skipped = self.sync(128_000)
        self.assertEqual(skipped["status"], "Synced with skips")
        self.assertEqual(self.get(note), changed)
        renamed.unlink()
        self.path1.write_text("A new file")
        current = self.sync(190_000)
        self.assertEqual(len(current["manifest"]), 1)
        self.assertEqual(self.items("artifact")[0]["name"], "Costs.txt")
        self.path1.unlink()
        self.assertFalse(self.sync(250_000)["manifest"])
        self.assertFalse(self.items("knowledge"))
        self.assertFalse(self.items("artifact"))
        self.path1.write_text("Final")
        self.sync(310_000)
        self.mode("disconnect")
        self.assertFalse(self.items("folder"))
        self.assertNotIn("folderId", self.items("source")[0])
        self.assertEqual(self.items("knowledge")[0]["text"], "Final")
        self.assertEqual(self.path1.read_text(), "Final")

    def test_stale_scan_cannot_cross_pause_user_edit_or_membership_loss(self):
        folder = self.connect()
        read = disk.scan

        def pause(root, plan):
            self.mode("pause", folder)
            return read(root, plan)

        with patch("app.folder_io.scan", side_effect=pause):
            self.assertEqual(self.sync()["status"], "Paused")
        self.assertEqual(self.items("source"), [])
        self.mode("resume")
        self.sync()
        self.path1.write_text("Changed on disk")
        note = self.items("knowledge")[0]

        def edit(root, plan):
            self.act("brain.edit", **rev(note), title="Edited", text="Save this edit")
            return read(root, plan)

        with patch("app.folder_io.scan", side_effect=edit):
            self.assertEqual(self.sync(65_000)["status"], "Needs attention")
        self.assertEqual(self.get(note)["text"], "Save this edit")
        self.join()
        self.config["folder_user"] = OTHER
        self.act("folder.connect", OTHER, binding=disk.binding(self.root), name="Board", rules={"/": True})

        def remove(root, plan):
            self.act("people.remove", address=OTHER)
            return read(root, plan)

        with patch("app.folder_io.scan", side_effect=remove):
            self.sync(70_000)
        self.join()
        self.assertEqual(self.items("source", OTHER), [])
        self.assertTrue(self.items("folder", OTHER)[0]["paused"])

    def test_forget_a_copy_choose_files_and_invalidated_selection(self):
        self.connect()
        first = self.sync()
        src = self.items("source")[0]
        self.act("source.delete", **rev(src))
        self.assertTrue(self.path1.exists())
        with self.denied(409):
            self.act("folder.choose", **rev(first), rules={"/": True})
        empty = self.sync(60_001)
        self.assertFalse(self.items("source"))
        with self.denied(422):
            self.act("folder.choose", **rev(empty), rules={"../etc": True})
        self.act("folder.choose", **rev(empty), rules={"Costs.txt": True})
        next_ = self.sync(60_005)
        self.assertEqual(len(next_["manifest"]), 1)
        self.act("folder.choose", **rev(next_), rules={"/": True, "Costs.txt": False})
        self.sync(60_010)
        self.assertFalse(self.items("knowledge"))
        self.assertEqual(self.path1.read_text(), "Pier entry is three pounds.")

    def test_folder_event_excludes_names_knowledge_and_initial_pass(self):
        plan = self.connect()
        schedule = self.act("schedule.save", name="Refresh", prompt="/search Pier", agent=self.lead["id"])
        self.act("folder.trigger", **rev(plan), schedule=schedule["id"], scheduleVersion=schedule["version"])
        self.sync()
        self.assertFalse(self.items("job"))
        self.act("brain.review", **rev(self.items("knowledge")[0]), decision="approved")
        (self.root / "extra.txt").write_text("New entry")
        self.mode("sync")
        folder = self.sync(3_000)
        run = self.get(folder["lastRun"])
        self.assertEqual((run["trigger"], run["attachments"]), ("Folder change", []))
        self.assertNotIn("Costs.txt", str(run))
        done = self.advance(run)
        self.assertEqual(done["result"], "No matching approved knowledge.")
        self.assertEqual(self.get(schedule)["next"], schedule["next"])
        self.path1.write_text("Another price")
        self.mode("sync")
        self.sync(6_000)
        self.assertEqual(len(self.items("job")), 1)
        second = self.sync(63_000)
        self.assertEqual(len(self.items("job")), 2)
        self.advance(self.get(second["lastRun"]))
        self.act("schedule.enable", **rev(self.get(schedule)), enabled=False)
        self.path1.write_text("Updated prices")
        third = self.sync(124_000)
        self.assertIn("unavailable", third["triggerStatus"])
        self.assertFalse(third["schedule"])
        self.assertEqual(len(self.items("job")), 2)

    def test_listing_api_only_reveals_selected_root_to_configured_user(self):
        def client(config):
            return self.enterContext(TestClient(app_for(self.path, OWNER, background=False, config=config),
                                                base_url="http://127.0.0.1", headers={"x-agently": "local"}))
        path = f"/api/w/{self.wid}/folder-files"
        disabled = client(None)
        self.assertEqual(disabled.post(path, json={"name": "Board"}).status_code, 403)
        api = client(self.config)
        for query in [{"name": str(self.root)}, {"name": "Not configured"}, {"name": "../Board"}]:
            self.assertEqual(api.post(path, json=query).status_code, 403)
        data = api.post(path, json={"name": "Board"}).raise_for_status()
        self.assertNotIn(str(self.root.parent), data.text)
        self.assertNotIn("Pier entry", data.text)
        self.assertEqual(data.json()["files"][0]["path"], self.path1.name)
        self.assertNotIn(str(self.root), api.get("/api/session").text)
