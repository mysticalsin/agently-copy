import base64
import json
from io import BytesIO
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from app import previews
from app.server import app_for
from tests.base import Case, OTHER, OWNER, rev
from tests import sample_documents as sample


class DocumentPreviews(Case):
    def setUp(self):
        super().setUp()
        self.join()
        self.api = f"/api/w/{self.wid}"
        self.me, self.other = [self.enterContext(TestClient(
            app_for(self.path, actor, background=False), base_url="http://127.0.0.1",
            headers={"x-agently": "local"})) for actor in (OWNER, OTHER)]

    def put(self, name, raw, scope="private"):
        result = self.me.post(self.api + "/upload", files={"file": (name, raw)},
                              data={"metadata": json.dumps({"scope": scope})})
        self.assertEqual(result.status_code, 200, result.text)
        return self.get(result.json()["id"])

    def view(self, item, index=0, client=None):
        return (client or self.me).get(self.api + "/preview/" + item["id"],
                                       params={"version": item["version"], "index": index})

    def test_pdf_rasters_limits_bad_file_and_byte_preservation(self):
        raw = sample.pdf()
        record = self.put("handout.pdf", raw)
        first = self.view(record)
        self.assertEqual(first.status_code, 200, first.text[:45])
        self.assertEqual(first.headers["Cache-Control"], "no-store")
        data = first.json()
        self.assertEqual((data["count"], data["kind"]), (2, "pdf"))
        rendered = Image.open(BytesIO(base64.b64decode(data["image"])))
        self.assertEqual(rendered.format, "PNG")
        self.assertLessEqual(rendered.width * rendered.height, 1800 * 2400)
        self.assertNotEqual(data["image"], self.view(record, 1).json()["image"])
        self.assertEqual(self.view(record, 2).status_code, 422)
        self.assertEqual(self.view(record, -1).status_code, 422)
        self.assertEqual(self.view(record, client=self.other).status_code, 404)
        self.assertEqual(raw, self.me.get(self.api + "/files/" + record["id"]).content)
        bad = self.put("bad.pdf", b"Unhandled sample")
        self.assertEqual(self.view(bad).status_code, 422)
        self.assertNotIn("Unhandled sample", self.view(bad).text)
        with patch("app.previews.subprocess.run") as helper:
            helper.return_value.returncode = 3
            self.assertEqual(self.view(record).status_code, 503)

    def test_excel_sheets_gaps_formulas_hidden_rows_and_copy_with_new_name(self):
        raw = sample.workbook()
        item = self.put("walking.xlsx", raw)
        sheet = self.view(item).json()
        self.assertEqual((sheet["label"], sheet["count"], sheet["width"]), ("Weekend", 2, 4))
        self.assertEqual(sheet["rows"][-1], [7, ["Footpaths only", "", "Bikes are not permitted"]])
        self.assertEqual(sheet["rows"][1][1][-1], "=SUM(B2:C2)")
        self.assertNotIn("Hidden", item["text"] + str(sheet))
        self.assertNotIn("=SUM", item["text"])
        self.assertEqual(self.view(item, 1).json()["rows"][2][1], ["Creek", "FALSE", "3.1"])
        updated = self.act("artifact.edit", **rev(item), name="Weekend data")
        self.assertEqual(self.view(item).status_code, 409)
        copy = self.act("artifact.copy", **rev(updated), name="Plain name")
        self.assertEqual(self.view(copy).json()["rows"], sheet["rows"])
        self.assertEqual(self.view(copy, 2).status_code, 422)

    def test_word_table_deck_and_inert_csv(self):
        word = self.put("meeting.docx", sample.word(), "workspace")
        public = self.view(word, client=self.other).json()
        self.assertEqual(public["blocks"][0], ["h2", "Notes for the walking group"])
        self.assertEqual(public["blocks"][3][1][1][2], "East gate")
        slides = self.put("overview.pptx", sample.presentation())
        deck = self.view(slides).json()
        self.assertAlmostEqual(deck["ratio"], 16/9)
        self.assertTrue(deck["shapes"][0]["center"])
        self.assertEqual(deck["shapes"][0]["text"], "Exploring Pine Ridge")
        self.assertEqual(self.view(slides, 1).json()["shapes"][0]["box"][0], 8.333)
        csv = self.put("notes.csv", b'item,quantity,note\n"North, Path",42,"=A2"\n')
        self.assertEqual(self.view(csv).json()["rows"][1], [2, ["North, Path", "42", "=A2"]])
        tsv = self.put("grid.tsv", b"abc\txyz\n" * 2300)
        self.assertTrue(self.view(tsv).json()["clipped"])
        self.assertEqual(self.view(self.put("empty.docx", b"unsupported")).status_code, 422)
        self.assertEqual(self.view(self.put("page.html", b"<html>sample")).status_code, 422)

    def test_deck_speaker_notes_table_hidden_and_review_gate(self):
        reply = self.me.post(self.api + "/upload", files={"file": ("talk.pptx", sample.presentation())},
                             data={"metadata": json.dumps({"purpose": "brain"})}).raise_for_status().json()
        item, note = self.get(reply["id"]), self.get(reply["knowledge"])
        self.assertIn("Slide 3\nDeparture times\nWalk\tStart", item["text"])
        self.assertNotIn("Unused draft", item["text"])
        self.assertIn("Speaker notes\nRemind everyone", note["text"])
        self.assertEqual(note["state"], "pending")
        third = self.view(item, 2).json()
        self.assertEqual(third["tables"][0][1], ["Pine Ridge", "9 AM"])
        self.assertIn("flask", third["notes"])
        self.assertTrue(self.view(item, 3).json()["hidden"])
        self.assertEqual(self.view(item, 3).json()["shapes"], [])

    def test_second_scope_check_while_rendering(self):
        item = self.put("letters.csv", b"a,b", "workspace")
        real = previews.preview

        def slow(*args):
            view = real(*args)
            self.act("people.remove", address=OTHER)
            return view

        with patch("app.previews.preview", side_effect=slow):
            self.assertEqual(self.view(item, client=self.other).status_code, 404)
        self.assertEqual(self.view(item).status_code, 200)
