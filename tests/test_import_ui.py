import io
import json
from zipfile import ZipFile, ZIP_DEFLATED

from playwright.sync_api import expect

from tests.ui_base import BrowserCase


def archive(entries):
    output = io.BytesIO()
    with ZipFile(output, mode="w", compression=ZIP_DEFLATED) as directory:
        for name, content in entries.items():
            directory.writestr(name, content)
    return output.getvalue()


class ImportUI(BrowserCase):
    def setUp(self):
        super().setUp()
        self.seed("marketplace")
        self.click("Import an agent")

    def choose_file(self, name, content):
        if isinstance(content, str):
            content = content.encode()
        self.dialog.locator('input[name="source"]').set_input_files({
            "name": name, "mimeType": "application/octet-stream", "buffer": content})

    def test_private_skill_zip_review_redaction_pages_and_reopen(self):
        p = self.p
        posted = []
        p.on("request", lambda r: posted.append(r.post_data) if r.method == "POST" else None)
        content = archive({
            "planner/AGENTS.md": "---\nname: Scout\nmodel: Never\n---\nPlan a day hike.\npassword: omit-this-line\nRead https://example.invalid",
            "planner/references/equipment.md": "Bring a map. Never send this list.",
            "planner/skills/list/SKILL.md": "---\nname: List maker\n---\nSummarize each stop.",
            "planner/MEMORY.md": "Do not include this information in the agent.",
            "planner/credentials/AGENTS.md": "skip-this-content",
            "planner/secret.md": "skip-this-content",
            "planner/tokens/skill.md": "skip-this-content",
            "planner/run.py": "skip-this-content",
        })
        self.choose_file("planner.zip", content)
        expect(self.dialog).to_have_accessible_name("Review the import")
        expect(self.dialog).to_contain_text("4 entries omitted")
        expect(self.dialog).to_contain_text("3 · Hidden or sensitive file name")
        expect(self.dialog).to_contain_text("1 · Unsupported format")
        expect(self.dialog).to_contain_text("Review these lines")
        expect(self.dialog).to_contain_text("[sensitive line removed]")
        expect(self.dialog).not_to_contain_text("omit-this-line")
        expect(self.dialog).not_to_contain_text("skip-this-content")
        expect(self.dialog).not_to_contain_text("Never\n---")
        for name in ["equipment.md", "List maker"]:
            self.dialog.get_by_role("checkbox", name=name).check()
        self.submit()
        expect(self.dialog).to_have_accessible_name("Review the import")
        for kind in ["page", "skill"]:
            self.dialog.get_by_role("checkbox", name="I’ve read this " + kind).check()
        self.submit()
        expect(self.dialog).to_have_accessible_name("Hire an agent")
        self.dialog.locator('[name="face-0"]').select_option("pen")
        self.fill("title-0", "Trip planner")
        self.assertFalse(posted)
        self.submit()
        expect(self.dialog).to_have_accessible_name("Import summary")
        self.assertEqual(len(posted), 1)
        for omitted in ("omit-this-line", "skip-this-content", "Do not include this", "run.py", "Never\""):
            self.assertNotIn(omitted, posted[0])
        [agent] = [a for a in self.entries("agent") if not a["lead"]]
        self.assertEqual((agent["name"], agent["face"], agent["permission"], agent["tools"]),
                         ("Scout", "pen", "Ask me first", []))
        self.assertEqual([a["name"] for a in self.entries("skill")], ["List maker"])
        self.assertFalse(self.entries("activation"))
        self.assertFalse(self.entries("knowledge"))
        self.assertEqual([a["name"] for a in self.entries("artifact")], ["equipment.md"])
        self.click("How it works")
        self.click("Import summary")
        self.click("Open Scout")
        expect(p.locator(".conversation")).to_have_accessible_name("Scout")
        p.reload()
        expect(p.locator(".heading-agent")).to_contain_text("Scout")

    def test_paste_cancel_and_crew_import_chooses_second_lead(self):
        self.fill("instructions", "Keep a calendar.")
        self.submit()
        self.click("Cancel")
        self.assertEqual(len(self.entries("agent")), 1)
        self.click("Import an agent")
        self.choose_file("agents.yaml",
                         "planner:\n  role: Planner\n  goal: |\n    Choose a trail.\n  tools: ignored\n"
                         "reader:\n  role: Reader\n  goal: Check conditions.\n  backstory: Local guide")
        self.click("Bring the team over")
        self.fill("roomName", "Field team")
        self.dialog.locator('[name="lead"]').select_option("1")
        self.click("Hire team")
        self.click("Open the room")
        expect(self.p.locator(".heading-agent")).to_contain_text("Field team")
        [room] = self.entries("room")
        self.assertEqual([a["name"] for a in self.entries("agent") if a["id"] == room["lead"]], ["Reader"])
        self.assertNotIn("ignored", str(self.entries("agent")))

    def test_invalid_archive_retry_projects_and_paused_schedule(self):
        self.choose_file("invalid.zip", b"incomplete")
        expect(self.dialog.get_by_role("alert")).to_contain_text("ZIP")
        self.choose_file("projects.json", json.dumps([
            {"name": "First", "prompt_template": "Not selected"},
            {"name": "Second", "prompt_template": "Prepare the briefing",
             "schedules": [{"name": "Rounds", "prompt": "/today", "at": "08:00",
                            "zone": "UTC", "frequency": "Daily", "enabled": True}]}
        ]))
        self.dialog.get_by_role("radio", name="Second").check()
        self.dialog.get_by_role("checkbox", name="Rounds").check()
        self.dialog.get_by_role("checkbox", name="I’ve read this schedule").check()
        self.click("Bring it over")
        self.click("Hire")
        self.click("Open schedule")
        expect(self.dialog).to_contain_text("Paused")
        self.assertFalse(self.entries("schedule")[0]["enabled"])
        self.assertFalse(self.entries("job"))
        self.assertEqual([a["name"] for a in self.entries("agent")], ["Linus", "Second"])

    def test_history_routed_to_local_reader_with_consent(self):
        contents = archive({"conversations.json": json.dumps([
            {"messages": [{"role": "user", "content": "Research a walk."}]},
            {"messages": [{"role": "user", "content": "Research nearby towns."}]},
            {"messages": [{"role": "user", "content": "Research a district."}]}])})
        self.choose_file("export.zip", contents)
        self.click("Find my agents", self.dialog)
        expect(self.dialog).to_contain_text("3 conversations")
        self.click("Read my chats")
        expect(self.dialog).to_contain_text("Research partner")
        self.assertEqual(len(self.entries("agent")), 1)

    def test_folder_filter_reads_only_selected_plain_instructions(self):
        result = self.p.evaluate("""async ()=> {
          const {readAgents}=await import('/import-reader.js')
          const opened=[]
          const files=['Sample/AGENTS.md','Sample/lookup.py','Sample/tokens/skill.md',
            'Sample/.env','Sample/private/SOUL.md','Sample/.git/agent.json','Sample/auth/AGENTS.md',
            'Sample/.github/copilot-instructions.md','Sample/.claude/agents/reader.md'].map(path=>({
            webkitRelativePath:path,size:40,
            arrayBuffer:async()=>{opened.push(path); return new TextEncoder().encode('Keep a travel journal.').buffer}
          }))
          const parsed=await readAgents(files,true)
          return [opened,parsed.roles.map(a=>a.origin)]
        }""")
        self.assertEqual(result, [["Sample/AGENTS.md", "Sample/.github/copilot-instructions.md",
                                   "Sample/.claude/agents/reader.md"], ["Markdown", "Copilot", "Markdown"]])

    def test_export_copy_excludes_private_content_and_imports_independently(self):
        p = self.p
        self.click("Cancel")
        agent = self.server.act(self.wid, "agent.hire", name="Ridge writer", purpose="Write reports.",
                                instructions="Summarize the ridge.\npassword: omitted field", face="pen")
        thread = next(v for v in self.entries("thread") if v["target"] == agent["id"])
        self.server.act(self.wid, "job.send", thread=thread["id"], prompt="/today")
        p.goto(self.server.url + "#marketplace/yours")
        p.locator(".yours-card .market-title").filter(has_text="Ridge writer").click()
        self.click("Share a copy")
        expect(self.dialog).to_contain_text("Sensitive lines were removed")
        with p.expect_download() as download:
            self.submit()
        contents = download.value.path().read_bytes()
        spec = json.loads(contents)
        self.assertEqual(set(spec), {"name", "title", "purpose", "instructions", "rules", "face"})
        self.assertNotIn("omitted field", str(spec))
        self.assertNotIn("/today", str(spec))
        self.click("Import an agent")
        self.choose_file("agent.json", contents)
        self.fill("display-0", "New ridge writer")
        self.click("Bring it over")
        self.click("Hire")
        self.click("Open New ridge writer")
        expect(p.locator(".heading-agent")).to_contain_text("New ridge writer")
        self.assertEqual(len(self.entries("agent")), 3)
        self.assertEqual(len(self.entries("job")), 1)
        self.assertNotEqual(self.entries("agent")[-1]["id"], agent["id"])
