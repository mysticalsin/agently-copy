import json
import shutil
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import brain
from app.server import app_for
from tests.base import Case, OWNER, OTHER, rev
from tests.sample_documents import sign, scan


class Transcription(Case):
    def setUp(self):
        super().setUp()
        self.join()
        self.url = f"/api/w/{self.wid}"
        self.me, self.member = [self.enterContext(TestClient(
            app_for(self.path, actor, background=False), base_url="http://127.0.0.1",
            headers={"x-agently": "local"})) for actor in (OWNER, OTHER)]

    def add(self, pdf=False, scope="private"):
        raw = scan() if pdf else sign()
        record = self.me.post(self.url+"/upload", files={"file": ("Map.pdf" if pdf else "Meet.png", raw)},
                              data={"metadata": json.dumps(dict(scope=scope, purpose="brain"))}).raise_for_status().json()
        item = self.get(record["knowledge"])
        return dict(**rev(item), sourceVersion=self.get(item["source"])["version"],
                    fileVersion=self.get(record["id"])["version"])

    def read(self, data, client=None, **opts):
        return (client or self.me).post(self.url+"/read-text", json=dict(data, **opts))

    @unittest.skipUnless(shutil.which("tesseract"), "Requires existing local English Tesseract")
    def test_scan_pages_enforced_review_and_provenance(self):
        pinned = self.add(pdf=True)
        first = self.read(pinned).raise_for_status().json()
        second = self.read(pinned, index=1).raise_for_status().json()
        self.assertEqual(first["count"], 2)
        self.assertIn("PINE RIDGE", first["text"])
        self.assertIn("LAKE VIEW", second["text"])
        self.assertEqual(self.read(pinned, index=2).status_code, 422)
        self.assertEqual(self.get(pinned["id"])["text"], "")
        self.assertEqual(self.read(pinned, self.member).status_code, 404)
        saved = self.act("brain.transcribe", **pinned, text="Page 2\nLAKE VIEW\nCorrected location")
        self.assertEqual(saved["state"], "pending")
        with self.open() as ctx:
            self.assertFalse(brain.search(ctx, "LAKE"))
        src = self.get(saved["source"])
        self.assertEqual((src["transcriber"], src["original"]), (OWNER, saved["text"]))
        file = self.get(src["artifact"])
        self.assertEqual(file["text"], "")
        self.assertEqual(scan(), self.me.get(self.url+"/files/"+file["id"]).content)
        self.act("brain.review", **rev(saved), decision="approved")
        with self.open() as ctx:
            self.assertEqual(brain.search(ctx, "Corrected")[0]["id"], saved["id"])
        with self.denied(409):
            self.act("brain.transcribe", **pinned, text="Replacement")

    def test_privacy_role_and_late_reader(self):
        pinned = self.add(scope="workspace")
        self.assertEqual(self.read(pinned, self.member).status_code, 403)
        with self.denied():
            self.act("brain.transcribe", OTHER, **pinned, text="Inject text")
        item = self.get(pinned["id"])
        src = self.get(item["source"])

        def stale(_):
            self.act("source.toggle", **rev(src), enabled=False)
            return "Stale reading"

        with patch("app.transcription.recognize", side_effect=stale):
            reply = self.read(pinned)
            self.assertEqual(reply.status_code, 409)
            self.assertNotIn("Stale reading", reply.text)
        with self.denied(409):
            self.act("brain.transcribe", **pinned, text="Updated")
        pinned["sourceVersion"] += 1
        self.assertEqual(self.read(pinned).status_code, 422)

    def test_unavailable_reader_manual_entry_and_renamed_file(self):
        pinned = self.add()
        with patch("app.transcription.shutil.which", return_value=None):
            self.assertEqual(self.read(pinned).status_code, 503)
        self.assertEqual(self.read(pinned, index=1).status_code, 422)
        src = self.get(self.get(pinned["id"])["source"])
        original = self.get(src["artifact"])
        updated = self.act("artifact.edit", **rev(original), name="Logo")
        self.assertEqual(self.read(pinned).status_code, 409)
        with self.denied(409):
            self.act("brain.transcribe", **pinned, text="Typed")
        pinned["fileVersion"] = updated["version"]
        self.assertEqual(self.act("brain.transcribe", **pinned, text="Typed")["text"], "Typed")
