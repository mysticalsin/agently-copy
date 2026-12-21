from io import BytesIO

from PIL import Image

from app import imports
from app.brain import search
from app.extract import inspect
from app.library import Audience, store_upload, versions, export
from tests.base import Case, OTHER, rev


class Knowledge(Case):
    def test_pending_review_edit_reject_disable_delete(self):
        item = self.act("brain.add", sourceType="Imported", text="Garden monthly rate is 100")
        def results():
            with self.open() as ctx:
                return search(ctx, "garden", self.lead["id"])
        self.assertEqual(results(), [])
        approved = self.act("brain.review", **rev(item), decision="approved")
        self.assertEqual(results()[0]["source"], item["source"])
        updated = self.act("brain.edit", **rev(approved), text="Garden costs 200", area="Customers")
        self.assertEqual(results(), [])
        rejected = self.act("brain.review", **rev(updated), decision="rejected")
        self.assertEqual(results(), [])
        approved = self.act("brain.review", **rev(rejected), decision="approved")
        self.assertIn("200", results()[0]["excerpt"])
        source = self.get(item["source"])
        self.assertIn("100", source["original"])
        self.act("source.toggle", **rev(source), enabled=False)
        self.assertEqual(results(), [])
        self.act("brain.delete", **rev(approved))
        self.assertEqual(self.items("source"), [])

    def test_room_workspace_and_agent_boundaries(self):
        self.join()
        a = self.hire(scope="workspace")
        room = self.act("room.save", agents=[a["id"]], members=[OTHER], name="Reports")
        self.act("brain.add", text="Shared", scope="workspace")
        self.act("brain.add", text="Room only", scope="room", room=room["id"])
        self.act("brain.add", text="Personal")
        self.act("brain.add", text="Specialist", agent=a["id"])
        with self.open() as ctx:
            def results(agent, room=None):
                return {i["title"] for i in search(ctx, "", agent["id"], room)}
            self.assertEqual(results(a, room), {"Shared", "Room only"})
            self.assertEqual(results(a), {"Shared", "Specialist", "Personal"})
            self.assertEqual(results(self.lead), {"Shared", "Personal"})
        with self.open(OTHER) as ctx:
            self.assertEqual([i["title"] for i in search(ctx, "", a["id"])], ["Shared"])
            self.assertEqual(len(search(ctx, "", a["id"], room)), 2)
        self.act("room.leave", OTHER, **rev(room))
        self.assertEqual([k["title"] for k in self.items("knowledge", OTHER)], ["Shared"])

    def test_durable_import_pause_recovery_access_and_cancel(self):
        self.join()
        memories = [f"Decision {n}" for n in range(124)] + ["Decision 0"]
        pending = self.act("import.begin", memories=memories, scope="workspace")
        with self.denied(404):
            self.get(pending, OTHER)
        with self.open() as ctx:
            self.assertTrue(imports.step(ctx.db))
        self.assertEqual(self.get(pending)["processed"], 100)
        self.act("import.control", id=pending["id"], operation="pause")
        with self.open() as ctx:
            self.assertFalse(imports.step(ctx.db))
            self.assertEqual(search(ctx, "Decision"), [])
        self.act("import.control", id=pending["id"], operation="resume")
        with self.open() as ctx:
            self.assertTrue(imports.step(ctx.db))
            self.assertIsNone(ctx.one("SELECT * FROM import_chunks"))
        result = self.get(pending)
        self.assertEqual((result["status"], result["added"], result["skipped"]), ("completed", 124, 1))
        self.assertEqual(len(self.items("knowledge", OTHER)), 124)
        pending = self.act("import.begin", memories=memories)
        self.act("import.control", id=pending["id"], operation="cancel")
        with self.open() as ctx:
            self.assertIsNone(ctx.one("SELECT * FROM import_chunks"))
            self.assertFalse(imports.step(ctx.db))

    def test_file_access_tracks_knowledge_and_requires_another_review(self):
        self.join()
        data = b"Budget review"
        with self.open() as ctx:
            item = store_upload(ctx, Audience(), "report.txt", data, inspect("report.txt", data, "brain"))
        memory = self.act("brain.add", artifact=item["id"], sourceType="File")
        self.act("brain.review", **rev(memory), decision="approved")
        source = self.get(memory["source"])
        shared = self.act("source.access", **rev(source), scope="workspace")
        self.assertEqual(self.get(item, OTHER)["scope"], "workspace")
        self.assertEqual(self.get(memory, OTHER)["state"], "pending")
        with self.denied():
            self.act("source.access", OTHER, **rev(shared), scope="private")
        self.act("source.access", **rev(shared), scope="private")
        for target in (item, memory, source):
            with self.denied(404):
                self.get(target, OTHER)

    def test_deduplicate_import(self):
        data = ["Insight", "insight", "Another"]
        created = self.act("brain.import", memories=data)
        self.assertEqual(len(created["created"]), 2)
        self.assertEqual(self.act("brain.import", memories=data)["skipped"], 3)


class Library(Case):
    def test_text_preserved_history_and_export(self):
        page = self.act("artifact.create", name="Entry", text="  one\n")
        updated = self.act("artifact.edit", **rev(page), name="Revised", text="two")
        with self.open() as ctx:
            self.assertEqual(versions(ctx, page["id"])[0]["values"]["text"], "  one\n")
            for fmt in ("docx", "pdf"):
                name, _, data = export(ctx, updated, fmt)
                self.assertIn("two", inspect(name, data, "brain")["text"])
        restored = self.act("restore", **rev(updated), revision=1)
        self.assertEqual(restored["text"], "  one\n")
        self.join()
        with self.denied(404):
            self.get(page, OTHER)
        shared = self.act("artifact.copy", **rev(restored), scope="workspace", name="Shared")
        self.assertEqual(self.get(shared, OTHER)["text"], "  one\n")
        with self.denied():
            self.act("artifact.delete", OTHER, **rev(shared))

    def test_binary_types_and_limits(self):
        buf = BytesIO()
        Image.new("RGB", (8, 8)).save(buf, format="PNG")
        data = buf.getvalue()
        details = inspect("sample.png", data, "brain")
        self.assertEqual(details["mime"], "image/png")
        with self.denied(422):
            inspect("sample.jpg", data, "chat")
        with self.denied(422):
            inspect("sample.txt", b"x" * 10000001, "chat")
        with self.denied(422):
            inspect("folder/file.txt", b"x", "library")
        with self.open() as ctx:
            item = store_upload(ctx, Audience(), "sample.png", data, details)
            self.assertEqual(export(ctx, item, "original")[2], data)
        memory = self.act("brain.add", artifact=item["id"], sourceType="File")
        with self.denied(422):
            self.act("brain.review", **rev(memory), decision="approved")
        with self.denied(422):
            self.act("artifact.delete", **rev(item))
        self.act("source.delete", **rev(self.get(memory["source"])))
        self.act("artifact.delete", **rev(item))
        with self.open() as ctx:
            self.assertIsNone(ctx.one("SELECT * FROM binaries"))
        for name, category in [("clip.mp4", "Video"), ("voice.wav", "Audio"), ("plain.md", "Text and code")]:
            self.assertEqual(inspect(name, b"metadata", "library")["type"], category)

    def test_office_and_web(self):
        from openpyxl import Workbook
        from pptx import Presentation
        book = Workbook()
        book.active.append(["A", 7])
        buf = BytesIO()
        book.save(buf)
        self.assertIn("A\t7", inspect("data.xlsx", buf.getvalue(), "brain")["text"])
        deck = Presentation()
        deck.slides.add_slide(deck.slide_layouts[0]).shapes.title.text = "Welcome"
        buf = BytesIO()
        deck.save(buf)
        self.assertIn("Welcome", inspect("deck.pptx", buf.getvalue(), "brain")["text"])
        html = b"<b>Visible</b><script>Hidden</script>"
        self.assertEqual(inspect("x.html", html, "brain")["text"], "Visible")
        self.assertIn("No readable", inspect("x.pdf", b"unreadable", "brain")["notice"])
