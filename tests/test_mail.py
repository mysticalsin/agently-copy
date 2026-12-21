"""All mail operations are local draft decisions. No outbound transport is configured."""

from email import policy
from email.parser import BytesParser

from fastapi.testclient import TestClient

from app import history
from app.server import app_for
from app.worker import Worker
from tests.base import Case, OWNER, OTHER, rev

NOTE = dict(subject="Update / résumé", to=["first@example.invalid", "second@example.invalid"],
            cc=["cc@example.invalid"], text="  First line\nRésumé\nLast line  ")


class Mail(Case):
    def setUp(self):
        super().setUp()
        self.worker = Worker(self.store, self.config)
        self.addCleanup(self.worker.close)

    def draft(self, **opts):
        return self.act("mail.prepare", **{"thread": self.main["id"], **NOTE, **opts})

    def save(self, job):
        self.act("job.respond", **rev(job), choice="approve")
        self.worker.tick()
        self.worker.tick()
        return self.get(job)

    def test_edit_replace_dismiss_retry_preserves_the_edited_body(self):
        draft = self.draft()
        self.assertEqual(draft["status"], "waiting")
        changed = self.act("mail.edit", **rev(draft), **{**NOTE, "subject": "Correction", "text": "New text"})
        with self.denied(409):
            self.act("mail.edit", **rev(draft), **NOTE)
        with self.denied(422):
            self.act("job.respond", **rev(changed), choice="edit", name="Title", text="Override")
        with self.denied(422):
            self.act("job.redirect", **rev(changed), text="Use a message")
        replaced = self.act("mail.replace", **rev(changed), **{**NOTE, "text": "Use this edition"})
        previous = self.get(changed)
        self.assertEqual(previous["status"], "cancelled")
        self.assertEqual(previous["replacedBy"], replaced["id"])
        self.assertEqual(previous["proposal"]["text"], "New text")
        self.assertEqual(replaced["revises"], previous["id"])
        with self.denied(409):
            self.act("job.respond", **rev(changed), choice="approve")
        dismissed = self.act("job.respond", **rev(replaced), choice="deny")
        self.assertEqual(dismissed["result"], "Not sent.")
        retried = self.act("job.retry", id=dismissed["id"])
        self.assertEqual(retried["proposal"]["text"], "Use this edition")
        self.assertEqual(retried["wait"], "draft")
        self.assertFalse(self.items("artifact"))

    def test_not_now_is_never_an_approval_and_restore_obeys_current_access(self):
        self.join()
        draft = self.draft()
        with self.denied(404):
            self.act("mail.defer", OTHER, **rev(draft))
        deferred = self.act("mail.defer", **rev(draft))
        self.assertEqual(deferred["decision"], "deferred")
        with self.denied(409):
            self.act("job.respond", **rev(draft), choice="approve")
        with self.denied(422):
            self.act("job.respond", **rev(deferred), choice="approve")
        with self.denied(422):
            self.act("job.retry", id=deferred["id"])
        with self.denied(404):
            self.act("mail.restore", OTHER, **rev(deferred))
        agent = self.act("agent.change", **rev(self.lead), changes=dict(permission="Read only"))
        with self.denied(422):
            self.act("mail.restore", **rev(deferred))
        self.act("agent.change", **rev(agent), changes=dict(permission="Just do it"))
        restored = self.act("mail.restore", **rev(deferred))
        self.assertEqual((restored["status"], restored["wait"], restored["decision"]), ("waiting", "draft", ""))
        self.assertEqual(len(self.items("job")), 1)
        self.assertFalse(self.items("artifact"))
        with self.denied(409):
            self.act("mail.restore", **rev(deferred))
        final = self.save(restored)
        self.assertEqual(final["status"], "completed")
        self.assertEqual(len(self.items("artifact")), 1)

    def test_saved_message_is_an_unsent_private_mime_file_and_copies_omit_headers(self):
        self.join()
        self.act("agent.change", **rev(self.lead), changes={"permission": "Just do it"})
        draft = self.draft()
        self.assertEqual(draft["wait"], "draft")
        result = self.save(draft)
        self.assertEqual(result["status"], "completed", result)
        self.assertIn("Not sent", result["result"])
        item = self.get(result["output"])
        self.assertEqual(item["scope"], "private")
        self.assertEqual(item["type"], "Drafts")
        with self.denied(404):
            self.get(item, OTHER)
        first = self.enterContext(TestClient(app_for(self.path, OWNER, background=False),
                                              base_url="http://127.0.0.1"))
        second = self.enterContext(TestClient(app_for(self.path, OTHER, background=False),
                                               base_url="http://127.0.0.1"))
        target = f"/api/w/{self.wid}/files/{item['id']}"
        reply = first.get(target)
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(second.get(target).status_code, 404)
        self.assertEqual(reply.headers["content-type"], "message/rfc822")
        self.assertIn("attachment", reply.headers["content-disposition"])
        self.assertTrue(reply.headers["content-disposition"].endswith(".eml"))
        self.assertEqual(item["size"], len(reply.content))
        msg = BytesParser(policy=policy.default).parsebytes(reply.content)
        self.assertEqual(msg["X-Unsent"], "1")
        self.assertEqual(str(msg["Subject"]), NOTE["subject"])
        self.assertEqual(str(msg["To"]), ", ".join(NOTE["to"]))
        self.assertEqual(str(msg["Cc"]), NOTE["cc"][0])
        self.assertEqual(msg.get_content().replace("\r\n", "\n"), NOTE["text"] + "\n")
        changed = self.act("artifact.edit", **rev(item), name="Local message", text="Saved revision")
        self.assertEqual(changed["size"], len(first.get(target).content))
        page = self.act("draft.promote", **rev(changed))
        self.assertEqual(page["text"], "Saved revision")
        self.assertNotIn("mail", page)
        self.assertEqual(self.get(item)["type"], "Drafts")
        with self.open() as ctx:
            self.assertFalse(history.inherit(ctx, {}, result, self.lead, None))

    def test_duplicate_subjects_do_not_overwrite_and_headers_reject_line_breaks(self):
        for bad in [dict(to=["malformed"]), dict(to=["a@example.invalid\nCc: second@example.invalid"]),
                    dict(cc=NOTE["to"][:1]), dict(subject="Welcome\nBcc: "), dict(text="  ")]:
            with self.denied(422):
                self.draft(**bad)
        self.assertFalse(self.items("job"))
        a = self.save(self.draft())
        b = self.save(self.draft(text="Second body"))
        first, second = self.get(a["output"]), self.get(b["output"])
        self.assertNotEqual(first["name"], second["name"])
        self.assertEqual(first["mail"]["subject"], second["mail"]["subject"])
        self.assertEqual(first["text"], NOTE["text"])
        self.assertEqual(second["text"], "Second body")

    def test_unshared_and_versioned_decisions(self):
        self.join()
        room = self.act("room.save", agents=[self.lead["id"]], name="Reports")
        thread = next(i for i in self.items("thread") if i["target"] == room["id"])
        with self.denied(422):
            self.draft(thread=thread["id"])
        self.assertFalse(self.items("job"))
        draft = self.draft()
        with self.denied(404):
            self.act("mail.edit", OTHER, **rev(draft), **NOTE)
        self.act("agent.change", **rev(self.lead), changes={"permission": "Read only"})
        with self.denied(422):
            self.act("job.respond", **rev(draft), choice="approve")
        with self.denied(422):
            self.draft()
        self.act("job.respond", **rev(draft), choice="deny")
        self.assertFalse(self.items("artifact"))
