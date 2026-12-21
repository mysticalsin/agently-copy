"""Shared changes, visibility and file re-indexing all need an explicit reviewer."""

from io import BytesIO

from reportlab.pdfgen.canvas import Canvas

from app import brain
from app.library import store_upload, Audience
from tests.base import Case, OWNER, OTHER, ADMIN, rev


class SharedReview(Case):
    def test_member_contact_proposal_and_only_admin_can_forget_it(self):
        self.join()
        self.join(ADMIN, role="admin")
        contact = self.act("brain.add", OTHER, area="People", slot="Partners",
                           scope="workspace", title="Reader", text="Workshop organiser")
        self.assertEqual(contact["state"], "pending")
        with self.open() as ctx:
            self.assertFalse(brain.search(ctx, "Workshop"))
        with self.denied():
            self.act("brain.review", OTHER, **rev(contact), decision="approved")
        approved = self.act("brain.review", ADMIN, **rev(contact), decision="approved")
        with self.open(OTHER) as ctx:
            self.assertEqual(brain.search(ctx, "Workshop")[0]["id"], contact["id"])
        src = self.get(contact["source"])
        for op, record, args in (
            ("brain.edit", approved, dict(text="Change")),
            ("brain.delete", approved, {}),
            ("source.delete", src, {}),
            ("source.toggle", src, dict(enabled=False)),
            ("source.access", src, dict(scope="private")),
            ("restore", approved, dict(revision=1)),
        ):
            with self.denied():
                self.act(op, OTHER, **rev(record), **args)
        corrected = self.act("brain.edit", OWNER, **rev(approved), area="People", slot="Team",
                             title="Reader", text="Workshop organiser and facilitator")
        self.act("brain.delete", ADMIN, **rev(corrected))
        self.assertFalse(self.items("source", OTHER))
        self.assertFalse(self.items("knowledge"))

    def test_admin_cannot_read_personal_notes_or_promote_a_disabled_file(self):
        self.join()
        note = self.act("brain.add", OTHER, area="People", slot="Team", title="Name", text="Person")
        source = self.get(note["source"], OTHER)
        self.act("brain.edit", OTHER, **rev(note), area="People", slot="Team", title="Name", text="Current")
        with self.denied(404):
            self.act("brain.delete", **rev(note))
        shared = self.act("source.access", OTHER, **rev(source), scope="workspace")
        current = self.get(note)
        self.assertEqual(current["state"], "pending")
        disabled = self.act("source.toggle", **rev(shared), enabled=False)
        with self.denied(422):
            self.act("brain.review", **rev(current), decision="approved")
        self.act("source.toggle", **rev(disabled), enabled=True)
        self.act("brain.review", **rev(current), decision="approved")
        with self.open() as ctx, self.denied():
            from app.library import versions
            versions(ctx, current["id"])

    def test_parser_retry_recovers_real_pdf_and_holds_new_text_for_review(self):
        self.join()
        # The binary is the same PDF the original importer couldn't index.
        data = BytesIO()
        pdf = Canvas(data)
        pdf.drawString(30, 600, "Cedar wetlands")
        pdf.save()
        with self.open() as ctx:
            raw = data.getvalue()
            file = store_upload(ctx, Audience(), "Notes.pdf", raw, dict(
                type="Documents", text="", notice="No readable text.", mime="application/pdf", size=len(raw)))
        note = self.act("brain.add", artifact=file["id"], sourceType="File")
        with self.denied(404):
            self.act("brain.retry-file", OTHER, **rev(note))
        with self.denied(422):
            self.act("brain.review", **rev(note), decision="approved")
        fresh = self.act("brain.retry-file", **rev(note))
        self.assertIn("Cedar wetlands", fresh["text"])
        self.assertEqual(self.get(file)["text"], fresh["text"])
        self.assertEqual(self.get(note["source"])["original"], fresh["text"])
        self.assertEqual(fresh["state"], "pending")
        with self.denied(422):
            self.act("brain.retry-file", **rev(fresh))
        with self.open() as ctx:
            self.assertFalse(brain.search(ctx, "Cedar"))
        self.act("brain.review", **rev(fresh), decision="approved")
        with self.open() as ctx:
            self.assertEqual(brain.search(ctx, "Cedar")[0]["id"], note["id"])
