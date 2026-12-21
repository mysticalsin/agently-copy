"""A recording model boundary lets us check exactly which text would leave a chat."""

from unittest.mock import patch

from app.worker import Worker
from tests.base import Case, rev


class ConversationHistory(Case):
    def setUp(self):
        super().setUp()
        self.config["models"].append("Ollama · fixture")
        self.payloads = []

        def record(payload):
            self.payloads.append(payload)
            return "Test fixture answer", {}

        self.worker = Worker(self.store, self.config, model=record)
        self.addCleanup(self.worker.close)
        self.lead = self.act("agent.change", **rev(self.lead), changes={"model": "Ollama · fixture"})
        self.scout = self.hire("Scout", model="Ollama · fixture")

    def send(self, prompt, **options):
        options.setdefault("thread", self.main["id"])
        return self.act("job.send", prompt=prompt, **options)

    def process(self, job, finish=True):
        self.worker.tick()
        self.worker.tick()
        pending = self.worker._pending.get(job["id"])
        if pending:
            pending[1].result(timeout=3)
            if finish:
                self.worker.tick()
        return self.get(job)

    def last_request(self):
        return "\n".join(item["content"] for item in self.payloads[-1]["messages"])

    def test_forks_copy_only_past_completed_turns_and_answers(self):
        with patch("app.store.now", return_value=1), patch("app.agents.now", return_value=1), \
                patch("app.jobs.now", return_value=1):
            first = self.process(self.send("/search\nBoreal"))
            self.assertEqual(first["status"], "completed")
            prompt = self.process(self.send("/page Winter"))
            answer = self.act("job.respond", **rev(prompt), choice="answer", text="Use a wool jacket")
            proposal = self.process(answer)
            self.act("job.respond", **rev(proposal), choice="approve")
            self.process(proposal)
            branch = self.act("thread.new", parent=self.main["id"])
            direct = self.act("thread.new", type="job", parent=self.main["id"], job=first["id"])
            self.process(self.send("/search spring"))
            request = self.process(self.send("Which clothes?", thread=branch["id"]))
        self.assertEqual(request["historyIds"], [first["id"], prompt["id"]])
        self.assertIn("Use a wool jacket", self.last_request())
        self.assertIn("What text", self.last_request())
        self.assertNotIn("spring", self.last_request())
        self.process(self.send("What is next?", thread=direct["id"]))
        self.assertIn("Boreal", self.last_request())
        self.assertNotIn("wool jacket", self.last_request())
        self.assertNotIn("Which clothes?", self.last_request())
        self.process(self.send("Main only"))
        self.assertIn("spring", self.last_request())
        self.assertNotIn("What is next?", self.last_request())
        self.assertNotIn("Which clothes?", self.last_request())

    def test_handoff_and_delayed_commit_check_original_restrictions(self):
        memory = self.act("brain.add", text="Birch is in season.", agent=self.lead["id"])
        first = self.process(self.send("/search Birch"))
        self.assertIn("in season", first["result"])
        with self.denied(422):
            self.send("Read this", delegate=self.scout["id"], handoff=first["id"])
        self.process(self.send("New job", delegate=self.scout["id"]))
        self.assertNotIn("Birch", self.last_request())
        inherited = self.process(self.send("/summary", handoff=first["id"]))
        with self.denied(422):
            self.send("Read this", delegate=self.scout["id"], handoff=inherited["id"])
        ask = self.process(self.send("/page Brief", handoff=inherited["id"]))
        self.assertIn("in season", ask["proposal"]["text"])
        self.act("source.toggle", **rev(self.get(memory["source"])), enabled=False)
        approved = self.act("job.respond", **rev(ask), choice="approve")
        self.assertEqual(self.process(approved)["status"], "failed")
        self.assertFalse(self.items("artifact"))
        self.process(self.send("Do you recall?"))
        self.assertNotIn("in season", self.last_request())
        with self.denied(422):
            self.send("Read this", handoff=first["id"])

    def test_attachment_and_history_evidence_rechecked_after_model_request(self):
        file = self.act("artifact.create", name="Field", text="Evergreen passage.")
        first = self.process(self.send("/summary", attachments=[file["id"]]))
        self.assertIn("Evergreen", first["result"])
        job = self.process(self.send("Follow up"), finish=False)
        self.assertIn("Evergreen", self.last_request())
        self.assertEqual(job["evidence"][file["id"]], file["version"])
        self.act("artifact.edit", **rev(file), name="Field", text="Replaced content.")
        self.worker.tick()
        self.assertEqual(self.get(job)["status"], "failed")
        self.assertNotIn("Test fixture answer", self.get(job)["result"])
        self.process(self.send("Try again"))
        self.assertNotIn("Evergreen", self.last_request())
        with self.denied(422):
            self.send("Pass it", handoff=first["id"])

    def test_unreviewed_memory_never_enters_a_followup_as_history(self):
        item = self.process(self.send("/remember Woodpeckers nest in May."))
        saved = self.process(self.act("job.respond", **rev(item), choice="approve"))
        self.process(self.send("When are nests occupied?"))
        self.assertNotIn("Woodpeckers", self.last_request())
        self.act("brain.review", **rev(self.get(saved["output"])), decision="approved")
        self.process(self.send("Tell me about woodpeckers"))
        self.assertIn("Woodpeckers nest in May", self.last_request())
        self.assertNotIn("/remember", self.last_request())

    def test_delegate_gets_only_the_chosen_result(self):
        self.process(self.send("/search A separate topic"))
        self.act("brain.add", text="Cedar trail is open")
        job = self.process(self.send("/search Cedar"))
        next_job = self.process(self.send("Build on it", handoff=job["id"], delegate=self.scout["id"]))
        self.assertIn("Cedar trail", self.last_request())
        self.assertNotIn("A separate topic", self.last_request())
        self.assertEqual(len(self.payloads[-1]["messages"]), 2)
        self.assertTrue(next_job["evidence"])
