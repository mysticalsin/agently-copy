from unittest.mock import patch

from app import folder_io, folder_sync, folder_output
from app.extract import inspect
from tests.base import OWNER, OTHER, rev
from tests.jobs_base import RunCase


class FolderSaves(RunCase):
    def setUp(self):
        super().setUp()
        self.root = self.path.parent / "out"
        self.root.mkdir()
        self.config.update(folders={"Board": self.root}, folder_user=OWNER, save_folders=["Board"])
        self.plan = self.act("folder.connect", name="Board", binding=folder_io.binding(self.root), rules={"/": True})
        self.sync()

    def sync(self):
        self.assertTrue(folder_sync.scan_once(self.store, self.config))

    def save(self, name="Brief.md", text="Visit the east gate."):
        return self.advance(self.send(f"/save Board | {name} | {text}"))

    def test_answer_edit_deny_and_policy_always_requires_review(self):
        self.act("agent.change", **rev(self.lead), changes={"permission": "Just do it"})
        missing = self.save(text="")
        self.assertEqual(missing["wait"], "question")
        request = self.advance(self.respond(missing, "answer", text="Draft"))
        self.assertEqual((request["wait"], request["permission"]), ("approval", "Ask me first"))
        self.assertFalse(list(self.root.iterdir()))
        with self.denied(422):
            self.respond(request, "edit", name="Another.md", text="Different name")
        edited = self.respond(request, "edit", name="Brief.md", text="Edited proposed content")
        with self.denied(409):
            self.respond(request)
        self.assertEqual(self.respond(edited, "deny")["status"], "denied")
        self.assertFalse(list(self.root.iterdir()))
        next_ = self.advance(self.act("job.retry", id=request["id"]))
        self.assertEqual(next_["wait"], "question")
        self.act("job.stop", **rev(next_))
        committed = self.save()
        self.advance(self.respond(committed), 1)
        self.act("job.stop", **rev(self.get(committed)))
        self.advance(committed)
        self.assertFalse(list(self.root.iterdir()))

    def test_new_file_receipt_provenance_and_review(self):
        self.join()
        plan = self.save()
        self.assertEqual(plan["wait"], "approval")
        with self.denied(404):
            self.act("job.respond", OTHER, **rev(plan), choice="approve")
        proposal = self.respond(plan, "edit", name=plan["proposal"]["name"], text="# Local draft")
        job = self.advance(self.respond(proposal))
        self.assertEqual(job["status"], "completed", job.get("result"))
        self.assertEqual(job["fileResult"]["bytes"], len(b"# Local draft"))
        self.assertEqual((self.root / "Brief.md").read_text(), "# Local draft")
        self.assertEqual(len(list(self.root.iterdir())), 1)
        self.sync()
        artifact = self.get(self.get(job)["output"])
        self.assertEqual((artifact["maker"], artifact["job"]), (self.lead["id"], job["id"]))
        self.assertFalse(self.items("artifact", OTHER))
        self.assertEqual(self.items("knowledge")[0]["state"], "pending")
        self.assertEqual(self.get(self.plan)["saved"][0]["path"], "Brief.md")
        (self.root / "Brief.md").write_text("Changed by someone else")
        self.act("folder.control", **rev(self.get(self.plan)), mode="sync")
        self.sync()
        self.assertFalse(self.get(artifact)["maker"])

    def test_no_permission_no_room_no_schedule_no_path_and_no_overwrite(self):
        self.config["save_folders"] = []
        self.assertEqual(self.save()["status"], "failed")
        self.config["save_folders"] = ["Board"]
        for name in ("../else.txt", "/tmp/else.md", "folder/test.txt", "test.exe", ".hidden.md",
                     "auth-token.txt", "bad|name", "test.log"):
            self.assertEqual(self.save(name)["status"], "failed", name)
        schedule = self.act("schedule.save", name="Reminder", prompt="/save Board | Surprise.md | data",
                            agent=self.lead["id"])
        run = self.act("schedule.run", **rev(schedule))
        self.assertEqual(self.advance(self.get(run["last"]))["status"], "failed")
        room = self.act("room.save", name="Readers", agents=[self.lead["id"]], lead=self.lead["id"])
        thread = next(t for t in self.items("thread") if t["room"] == room["id"])
        in_room = self.advance(self.send("/save Board | Surprise.md | data", thread=thread["id"]))
        self.assertEqual(in_room["status"], "failed")
        self.assertFalse(list(self.root.iterdir()))
        pending = self.respond(self.save())
        target = self.root / "Brief.md"
        target.write_bytes(b"Existing")
        done = self.advance(pending)
        self.assertEqual(done["status"], "failed")
        self.assertIn("already exists", done["result"])
        self.assertEqual(target.read_bytes(), b"Existing")
        self.assertEqual(list(self.root.iterdir()), [target])

    def test_permissions_and_binding_rechecked_at_approval_and_publication(self):
        pending = self.save()
        self.act("folder.control", **rev(self.get(self.plan)), mode="pause")
        self.act("folder.control", **rev(self.get(self.plan)), mode="resume")
        with self.denied(409):
            self.respond(pending)
        self.respond(pending, "deny")
        queued = self.respond(self.save("Report.docx"))
        self.act("folder.choose", **rev(self.get(self.plan)), rules={"Only.txt": True})
        self.assertEqual(self.advance(queued)["status"], "failed")
        self.assertEqual(self.save("Report.docx")["status"], "failed")
        approved = self.respond(self.save("Only.txt"))
        renamed = self.root.rename(self.root.parent / "original")
        self.root.mkdir()
        self.assertEqual(self.advance(approved)["status"], "failed")
        self.assertFalse(list(self.root.iterdir()))
        self.assertFalse(list(renamed.iterdir()))

    def test_document_bytes_and_no_automatic_replay_across_restarts(self):
        for name in ("New.docx", "Agenda.pdf", "Draft.txt"):
            result = self.advance(self.respond(self.save(name)))
            self.assertEqual(result["status"], "completed", result["result"])
            file = self.root / name
            self.assertIn("east gate", inspect(name, file.read_bytes(), "brain")["text"])
        job = self.respond(self.save("Before.txt"))
        attempt = self.advance(job, 1)
        self.assertTrue(attempt.get("writeAttempt"))
        self.restart()
        unconfirmed = self.advance(attempt)
        self.assertTrue(unconfirmed.get("unconfirmed"))
        with self.denied(422):
            self.act("job.retry", id=job["id"])
        self.assertFalse((self.root / "Before.txt").exists())
        after = self.respond(self.save("After.txt"))
        original = folder_output.publish

        def stopped(*args):
            original(*args)
            raise OSError

        with patch("app.folder_output.publish", side_effect=stopped):
            late = self.advance(after)
        self.assertTrue(late.get("unconfirmed"))
        self.restart()
        self.advance(late, 3)
        self.assertEqual((self.root / "After.txt").read_text(), "Visit the east gate.")
        with self.denied(422):
            self.act("job.retry", id=after["id"])
