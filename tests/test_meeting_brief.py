"""Run the local Meeting prep specialist against a disposable workspace."""

from unittest.mock import Mock

from tests.base import OTHER, rev
from tests.jobs_base import RunCase


class MeetingBrief(RunCase):
    def setUp(self):
        super().setUp()
        self.agent = self.hire("Planner", template="Meeting prep", permission="Read only")
        self.thread = self.act("thread.main", id=self.agent["id"])["id"]

    def test_delegate_answer_after_restart_sources_and_handoff(self):
        self.join()
        note = self.act("brain.add", title="Juniper renewal", text="Budget review is on Friday.",
                        agent=self.agent["id"])
        self.act("brain.add", text="Juniper renewal is Monday.", agent=self.lead["id"])
        self.act("brain.add", text="Juniper renewal is Tuesday.", sourceType="Imported")
        self.act("brain.add", text="Juniper renewal is Wednesday.", actor=OTHER)
        self.act("brain.add", text="Maple renewal is on Thursday.")
        agenda = self.act("artifact.create", name="agenda.txt", type="Text and code",
                          text="Cover sheet\nStatus pending\nWho will sign?\nNext step · Confirm the quote.")
        asked = self.advance(self.send("@Planner /meeting-prep", attachments=[agenda["id"]]))
        self.assertEqual(asked["wait"], "question")
        self.assertEqual(asked["citations"], [])
        self.restart()
        job = self.advance(self.respond(asked, "answer", text="Juniper renewal | Ada, Bo | Agree on timing"))
        self.assertEqual((job["status"], job["permission"], job["scope"]), ("completed", "Read only", "private"))
        self.assertTrue(job["meetingBrief"])
        self.assertEqual(job["citations"], [dict(**rev(note), title=note["title"], source=note["source"])])
        self.assertEqual(job["fileVersions"], {agenda["id"]: agenda["version"]})
        result = job["result"]
        for value in ("Meeting brief · Juniper renewal", "Participants · Ada, Bo", "Goal · Agree on timing",
                      "Attachment · agenda.txt", "Line 2 · Status pending", "Who will sign?",
                      "Line 4 · Next step", "[1] Juniper renewal", "Friday", "Which costs are approved"):
            self.assertIn(value, result)
        for value in ("Monday", "Tuesday", "Wednesday", "Thursday", "Cover sheet"):
            self.assertNotIn(value, result)
        self.assertEqual(self.items("artifact"), [agenda])
        self.assertFalse(job["proposal"] or job["output"])
        self.assertFalse(self.items("job", OTHER))
        # The sender cannot pass along content reserved for the specialist.
        with self.denied(422):
            self.send("/summary", handoff=job["id"])

    def test_topic_only_tool_limits_and_no_accidental_match_all(self):
        self.act("brain.add", text="Juniper forecast.")
        for subject in ("the", "!!!", "J", "Pine"):
            result = self.advance(self.send("/meeting-prep " + subject, thread=self.thread))
            self.assertEqual(result["status"], "completed")
            self.assertFalse(result["citations"])
            self.assertNotIn("forecast", result["result"])
        self.act("agent.change", **rev(self.agent), changes={"tools": []})
        result = self.advance(self.send("/meeting-prep Juniper", thread=self.thread))
        self.assertFalse(result["citations"])
        for text in ("Participants · Not supplied", "Goal · Not supplied", "Brain access is off",
                     "What decision do we need on Juniper?", "No supporting context", "No calendar"):
            self.assertIn(text, result["result"])

    def test_all_topic_words_before_limit_and_bounded_quotations(self):
        for i in range(4):
            self.act("brain.add", title=f"Related {i}", text="Juniper renewal " + str(i))
        # A partial title match can outrank an exact body match in Brain.
        for i in range(14):
            self.act("brain.add", title=f"Renewal {i}", text="Other renewal.")
        agenda = self.act("artifact.create", name="Notes", text="Start\n" + "x" * 320 + "\nEnd\nExtra")
        job = self.advance(self.send("/meeting-prep Juniper renewal || Pick a date",
                                     thread=self.thread, attachments=[agenda["id"]]))
        self.assertEqual(len(job["citations"]), 3)
        self.assertTrue(all(c["title"].startswith("Related") for c in job["citations"]))
        self.assertIn("x" * 299 + "…", job["result"])
        self.assertIn("Goal · Pick a date", job["result"])
        self.assertNotIn("Extra", job["result"])
        self.assertNotIn("Other renewal", job["result"])

    def test_recheck_knowledge_attachments_and_agent_before_resume(self):
        note = self.act("brain.add", text="Juniper opening.")
        waiting = self.advance(self.send("/meeting-prep", thread=self.thread))
        self.act("source.toggle", **rev(self.get(note["source"])), enabled=False)
        done = self.advance(self.respond(waiting, "answer", text="Juniper"))
        self.assertIn("No matching approved notes", done["result"])
        self.assertFalse(done["citations"])
        page = self.act("artifact.create", name="Notes", text="Original")
        waiting = self.advance(self.send("/meeting-prep", thread=self.thread, attachments=[page["id"]]))
        self.act("artifact.edit", **rev(page), name="Notes", text="Updated")
        failed = self.advance(self.respond(waiting, "answer", text="Juniper"))
        self.assertEqual(failed["status"], "failed")
        self.assertIn("attachment changed", failed["result"])
        waiting = self.advance(self.send("/meeting-prep", thread=self.thread))
        self.act("agent.change", **rev(self.agent), changes={"tools": ["Brain"]})
        failed = self.advance(self.respond(waiting, "answer", text="Juniper"))
        self.assertEqual(failed["status"], "failed")
        self.assertIn("settings changed", failed["result"])

    def test_room_rejects_private_command_before_saving_goal_or_job(self):
        self.join()
        planner = self.act("agent.change", **rev(self.agent), changes={"scope": "workspace"})
        lead = self.hire("Host", scope="workspace")
        room = self.act("room.save", name="Sales", agents=[lead["id"], planner["id"]], members=[OTHER])
        chat = next(t for t in self.items("thread") if t["room"] == room["id"])
        prompt = "/meeting-prep Juniper | Ada | Discuss the budget"
        for text, delegate in ((prompt, ""), ("@Planner: " + prompt, ""), (prompt.upper(), planner["id"])):
            with self.subTest(prompt=text, delegate=delegate), self.denied(422):
                self.send(text, thread=chat["id"], delegate=delegate)
        self.assertEqual(self.get(room, OTHER)["goal"], "")
        self.assertEqual(self.get(room)["version"], room["version"])
        self.assertFalse(self.items("job"))
        self.assertFalse(self.items("job", OTHER))

    def test_malformed_inputs_handoffs_and_named_impostor(self):
        fake = self.hire("Meeting prep")
        rejected = self.advance(self.send("/meeting-prep Juniper", delegate=fake["id"]))
        self.assertEqual(rejected["status"], "failed")
        self.assertIn("Choose Meeting prep", rejected["result"])
        prior = self.advance(self.send("/today", thread=self.thread))
        rejected = self.advance(self.send("/meeting-prep Juniper", thread=self.thread, handoff=prior["id"]))
        self.assertEqual(rejected["status"], "failed")
        self.assertIn("private chat", rejected["result"])
        for arg in ("| Ada | Goal", "Name | Ada | Goal | extra", "x" * 161, "Name || " + "y" * 401):
            rejected = self.advance(self.send("/meeting-prep " + arg, thread=self.thread))
            self.assertEqual(rejected["status"], "failed")
            self.assertFalse(rejected["citations"])

    def test_local_command_does_not_implicitly_invoke_a_same_named_skill(self):
        self.config["models"].append("Ollama · fixture")
        self.worker.model = Mock()
        skill = self.act("skill.save", name="Meeting prep", instructions="Answer plainly.")
        self.act("agent.change", **rev(self.agent), changes={"model": "Ollama · fixture", "skills": [skill["id"]]})
        local = self.advance(self.send("/meeting-prep Juniper", thread=self.thread))
        self.assertEqual((local["status"], local["skill"], local["model"]), ("completed", "", "Local tools"))
        other = self.hire("Notes", model="Ollama · fixture", skills=[skill["id"]])
        rejected = self.advance(self.send("/meeting-prep Juniper", delegate=other["id"]))
        self.assertEqual(rejected["status"], "failed")
        self.assertIn("Choose Meeting prep", rejected["result"])
        self.worker.model.assert_not_called()
        explicit = self.send("Help me plan", skill=skill["id"], thread=self.thread)
        self.assertEqual(explicit["skill"], skill["id"])
        self.act("job.stop", **rev(explicit))
        room = self.act("room.save", name="Planning", agents=[self.agent["id"]])
        chat = next(t for t in self.items("thread") if t["room"] == room["id"])
        with self.denied(422):
            self.send("/meeting-prep Juniper", thread=chat["id"])
        explicit = self.send("/meeting-prep Example", skill=skill["id"], thread=chat["id"])
        self.assertEqual(explicit["skill"], skill["id"])
        self.act("job.stop", **rev(explicit))
