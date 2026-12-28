"""Capture the actual local build with synthetic data. Never opens user files or a user profile.

Run from the repository root with python3 -m tools.gallery. Chromium renders at
2x. Public PNG files use one pixel per logical point. --native additionally
saves the full raster out of tree for private comparison.
"""

import argparse
import fcntl
import json
import re
import tempfile
import time
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from app.server import configuration
from tools.evidence import row
from app.store import Database
from app.worker import Worker
from tests.local_tools import service
from tests.local_site import site, guide
from tests.ui_base import CHROMIUM, Loopback, ROOT, block_outbound

EXAMPLES = ROOT / "docs" / "examples"
SYMBOLS = set(re.findall(r'<symbol id="(\w+)"', (ROOT / "web" / "symbols.svg").read_text()))
WIDE = {"width": 1728, "height": 1084}
MAC_BAR = dict(WIDE, height=1117)


class Studio:
    def __init__(self, stack, native, public, *, models=(), directory=None, website=None, new=False, folder=False):
        self.native, self.public = native, public
        self.captures = []
        self.errors = []
        self.offline_demo = False
        db = Path(stack.enter_context(tempfile.TemporaryDirectory())) / "gallery.sqlite"
        # Hold the same dispatcher lock as the background process. Advancing the
        # real worker a phase at a time lets us capture otherwise short states.
        lock = stack.enter_context(open(str(db) + ".worker", "a"))
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        self.directory = directory
        self.website = website
        extra = ("--tool-url", directory.url) if directory else ("--site-origin", website.origin) if website else ()
        if folder:
            self.folder = db.parent / "local"
            self.folder.mkdir()
            extra += ("--brain-folder", f"Board={self.folder}")
            if folder == "save":
                extra += ("--save-folder", "Board")
        self.server = Loopback(db, models=models, extra=extra)
        stack.callback(self.server.close)
        self.server.start()
        config = configuration(models, sites=[website.origin] if website else [], tool_urls=[directory.url] if directory else [])
        if folder == "save":
            config.update(folders={"Board": self.folder}, save_folders=["Board"], folder_user=self.server.actor)
        self.worker = Worker(Database(db), dict(config, tool_user=self.server.actor, site_user=self.server.actor))
        stack.callback(self.worker.close)
        if not new:
            self.wid = self.server.post("workspaces", name="My Workspace")["id"]
            self.prefs(name="Test", setup=True, dock=False)
            self.agents = {}
            for spec in reversed(self.server.get("catalog")["agents"][1:3]):
                fields = {key: spec[key] for key in ("face", "name", "title", "purpose")}
                agent = self.act("agent.hire", template=spec["name"], **fields)
                self.agents[agent["name"]] = agent["id"]
            self.agents["Linus"] = self.items("agent")[0]["id"]
        pw = stack.enter_context(sync_playwright())
        if not CHROMIUM:
            raise RuntimeError("Set CHROMIUM to an existing Chromium executable")
        browser = pw.chromium.launch(executable_path=CHROMIUM)
        stack.callback(browser.close)
        self.context = browser.new_context(viewport=WIDE, device_scale_factor=2,
                                           timezone_id="UTC", locale="en-US", color_scheme="dark")
        self.context.route("**/*", lambda route: block_outbound(route, self.errors))
        self.p = self.context.new_page()
        self.p.set_default_timeout(6500)
        self.p.on("pageerror", lambda error: self.errors.append(str(error)))
        self.p.on("console", self.console)
        self.morning = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
            hour=10, minute=31, second=0, microsecond=0)
        self.p.clock.set_fixed_time(self.morning)

    def console(self, msg):
        if msg.type != "error":
            return
        if self.offline_demo and msg.text.startswith("Failed to load resource: net::ERR_"):
            return
        self.errors.append(msg.text)

    def act(self, op, **kwargs):
        return self.server.act(self.wid, op, **kwargs)

    def items(self, kind):
        return [i for i in self.server.get(f"w/{self.wid}")["entries"] if i["kind"] == kind]

    def prefs(self, **values):
        self.act("settings", group="personal", values=values)

    def navigate(self, route, ready="#page"):
        p = self.p
        if self.server.url in p.url:
            p.goto("about:blank")
        p.goto(self.server.url + "#" + route)
        p.wait_for_selector(ready)
        p.mouse.move(560, 6)

    def chat(self, agent="Research partner"):
        self.navigate("agents/" + self.agents[agent], ".conversation .composer")

    def click(self, name, scope=None):
        area = self.p.locator(scope) if scope else self.p
        area.get_by_role("button", name=name, exact=True).first.click()

    def esc(self):
        self.p.keyboard.press("Escape")

    def shot(self, key, note, hover=None, clip=None, *, point_at=None):
        p = self.p
        if point_at is not None:
            point_at.hover()
        elif hover:
            p.locator(hover).first.hover()
            p.wait_for_selector("#tip:visible")
        else:
            p.mouse.move(540, 6)
        p.evaluate("""async () => {
            await document.fonts.ready
            await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
            await Promise.allSettled(document.getAnimations().filter(a =>
              a.effect.getComputedTiming().endTime < 1000).map(a => a.finished))
        }""")
        assert re.fullmatch(r"[A-Za-z0-9-]+", key) and key not in dict(self.captures)
        assert not self.errors, self.errors
        used = p.locator('use[href^="/symbols.svg#"]').evaluate_all(
            "els=>[...new Set(els.map(el=>el.getAttribute('href').split('#')[1]))]")
        assert not set(used) - SYMBOLS, (key, "Missing icons", set(used) - SYMBOLS)
        name = key + ".png"
        if self.native:
            p.screenshot(path=self.native / name, scale="device", caret="hide", clip=clip)
        if self.public:
            p.screenshot(path=EXAMPLES / name, scale="css", caret="hide", clip=clip)
        print(key, note, flush=True)
        self.captures.append((key, note))

    def folder_output(self):
        p = self.p
        listing = self.server.post(f"w/{self.wid}/folder-files", name="Board")
        plan = self.act("folder.connect", name="Board", binding=listing["binding"], rules={"/": True})
        self.prefs(dock=True, notch=False, transient=False, dockY=52)
        self.navigate("brain/folder/"+plan["id"])
        expect(p.locator(".folder-hub")).to_contain_text("Sync complete")
        self.chat("Linus")
        self.click("Add to message")
        p.get_by_role("menuitem", name="Save to a folder…").click()
        p.locator("dialog [name=filename]").fill("Field notes.md")
        p.locator("dialog [name=contents]").fill("Meet at the east gate. Bring a waterproof jacket.")
        self.shot("U-folder-output", "Prepare a new local file in a private message")
        self.click("Add to message", "dialog")
        composer = p.locator(".conversation .composer textarea")
        expect(composer).to_have_value(re.compile("^/save Board"))
        with p.expect_response(lambda res: res.url.endswith("/action/job.send")) as response:
            composer.press("Enter")
        key = response.value.json()["id"]
        self.advance(key, 2)
        self.shot("U-folder-ask", "Review the exact destination and contents")
        self.click("Chat with Linus")
        expect(p.locator(".float-chat .request")).to_be_visible()
        self.shot("U-folder-float", "The same decision in the dock and full chat")
        with p.expect_response(lambda res: res.url.endswith("/action/job.respond")):
            self.click("Create file", ".float-chat")
        self.advance(key, 2)
        self.click("Close floating chat")
        assert (self.folder / "Field notes.md").read_text().startswith("Meet at")
        expect(p.locator(".document-chip")).to_be_visible()
        self.click("Receipt", ".conversation")
        self.shot("U-folder-receipt", "Receipt and linked synced copy after creation")
        self.click("Board", "dialog")
        expect(p.locator(".folder-hub")).to_contain_text("Saved from chat")
        self.shot("U-folder-created", "Saved from chat and waiting for Brain review")
        self.chat("Linus")
        job = self.run("/save Board | Field notes.md | Later notes")
        with p.expect_response(lambda res: res.url.endswith("/action/job.respond")):
            self.click("Create file", ".conversation")
        result = self.advance(job["id"], 2)
        assert result["status"] == "failed" and "already exists" in result["result"]
        self.shot("U-folder-exists", "The existing file was preserved")

    def folders(self):
        from tests.sample_documents import word
        root = self.folder
        sub = root / "Field notes"
        sub.mkdir()
        (sub / "Meetings.docx").write_bytes(word())
        (sub / "Trail counts.csv").write_text("Walk,Count\nPine Ridge,27\nLakeside,21\n")
        (root / "Packing list.md").write_text("Bring a waterproof jacket.")
        (root / "Earlier notes.doc").write_text("Old format")
        (root / "Archive.zip").write_text("Unsupported")
        self.navigate("brain/sources", ".brain-line")
        p = self.p
        p.locator("[data-cmd=folder-source]").click()
        self.click("Connect folder")
        self.shot("U-folder-connect", "Select a directory previously enabled at startup")
        p.locator("[data-cmd=folder-preview]").click()
        p.wait_for_selector(".folder-choice")
        p.locator(".folder-skips summary").click()
        self.shot("U-folder-files", "Choose files, include later additions and view skip reasons")
        p.locator("dialog [type=submit]").click()
        status = p.locator(".folder-hub .card [role=status]")
        expect(status).to_have_text("Synced with skips")
        p.locator(".folder-skips summary").click()
        self.shot("U-folder-sync", "Private copies awaiting review after a local sync")
        self.navigate("settings/devices", ".storage-list")
        self.shot("U-device-folder", "The active folder count on an explicitly configured local server")
        self.click("Manage folders")
        p.locator(".folder-hub [data-cmd=go]").filter(has_text="Board").first.click()
        expect(status).to_have_text("Synced with skips")
        self.click("Folder menu")
        self.shot("U-folder-menu", "Connected folder controls")
        p.get_by_role("menuitem", name="Pause").click()
        expect(status).to_have_text("Paused")
        self.shot("U-folder-paused", "Private folder paused, copies retained")
        schedule = self.act("schedule.save", name="Prepare a brief", agent=self.agents["Linus"],
                            prompt="/page Brief | Review the updated material.")
        p.reload()
        self.click("Choose schedule")
        p.locator("dialog select").select_option(schedule["id"])
        self.shot("U-folder-schedule", "Review a private schedule before enabling change triggers")
        self.esc()
        moved = root.rename(root.parent / "renamed")
        self.click("Resume")
        expect(status).to_have_text("Needs attention")
        self.shot("U-folder-unavailable", "Moved root keeps the previous good copies")
        moved.rename(root)
        self.click("Sync now")
        expect(status).to_have_text("Synced with skips")
        self.click("Folder menu")
        p.get_by_role("menuitem", name="Disconnect").click()
        self.shot("U-folder-disconnect", "Disconnect with a precise copy retention notice")

    def text_reader(self):
        from tests.sample_documents import sign, scan
        p = self.p

        def upload(name, category, mime, content):
            self.navigate("brain/business", ".brain-nav")
            self.click("Add it")
            self.click(category, "dialog")
            p.locator(f"dialog [data-type={category}] input").set_input_files({
                "name": name, "mimeType": mime, "buffer": content
            })
            p.locator("dialog [name=access]").select_option("private")
            p.locator("dialog [type=submit]").click()
            p.wait_for_selector(".review-card")

        upload("Trail sign.png", "Image", "image/png", sign())
        self.shot("U-image-review", "New image waiting for a description")
        self.click("Read text…")
        p.wait_for_selector(".scan-source img:visible")
        self.shot("U-reading", "Correct English text beside the original image")
        p.locator("dialog textarea").fill("Pine Ridge. Meet at the East Gate.")
        self.click("Save for review")
        expect(p.locator(".review-card")).to_contain_text("Meet at the East Gate")
        p.locator(".review-card [data-cmd=source]").click()
        p.locator("dialog summary").click()
        self.shot("U-transcription", "Source with the submitted transcription")
        self.esc()
        self.click("Keep it")
        expect(p.locator(".review-card")).to_have_count(0)
        upload("Notice boards.pdf", "Document", "application/pdf", scan())
        self.click("Read text…")
        self.click("Next page", "dialog")
        expect(p.locator(".scan-count")).to_have_text("2 of 2")
        expect(p.locator("dialog [type=submit]")).to_be_enabled()
        p.locator(".scan-source img").evaluate("i=>i.decode()")
        self.shot("U-scanned", "Second PDF scan and the number of pages prepared")

    def documents(self):
        from tests.sample_documents import upload
        p = self.p
        self.navigate("artifacts", ".file-filter")
        self.click("More")
        p.get_by_role("menuitem", name="Upload files…").click()
        p.locator("dialog input[type=file]").set_input_files([
            upload(name) for name in ("Field notes.pdf", "Trail counts.xlsx", "Walking group.docx", "Routes.pptx")
        ])
        p.locator("dialog [type=submit]").click()
        expect(p.locator(".file-open")).to_have_count(4)
        self.shot("U-documents", "Uploaded office files in the library")
        p.locator(".file-open").filter(has_text="Field notes").click()
        p.locator(".pdf-view img").evaluate("el=>el.decode()")
        self.shot("U-pdf", "Local PDF reader with zoom, text and page controls")
        self.esc()
        p.locator(".file-open").filter(has_text="Trail counts").click()
        p.wait_for_selector(".sheet-grid")
        self.shot("U-grid", "Visible Excel sheets and inert formulas")
        p.locator(".grid-filter input").fill("Pine")
        self.shot("U-grid-filter", "Filter the displayed rows")
        self.click("Close", "dialog")
        p.locator(".file-open").filter(has_text="Walking group").click()
        p.wait_for_selector(".word-table")
        self.shot("U-word", "Word headings, lists and table")
        self.esc()
        p.locator(".file-open").filter(has_text="Routes").click()
        p.wait_for_selector(".deck-slide")
        self.shot("U-deck", "Reader for a PowerPoint title slide")
        self.click("Next slide")
        p.wait_for_selector(".deck-slide.placed")
        self.shot("U-placed", "Read the text boxes in their slide positions")
        self.click("Next slide")
        p.locator(".deck-notes summary").click()
        self.shot("U-speaker", "Deck tables and speaker notes")

    def find_agents(self):
        from app import discovery
        def conversations(text, count=3):
            return [{"messages": [{"role": "user", "content": text}]} for _ in range(count)]

        self.wid = self.server.post("workspaces", name="My Workspace")["id"]
        self.prefs(name="Test", setup=True, dock=False)
        self.navigate("marketplace", ".market-card")
        p = self.p
        self.click("Find my agents")
        self.shot("U-find", "Choose a chat export for local review")
        picker = p.locator("dialog input[type=file]")

        def upload(rows):
            picker.set_input_files({"name": "conversations.json", "mimeType": "application/json",
                                    "buffer": json.dumps(rows).encode()})
            expect(p.locator("dialog select")).to_be_visible()

        upload(conversations("Research a lake.", 2))
        self.click("Read my chats")
        expect(p.locator("dialog")).to_contain_text("Nothing kept coming up")
        self.shot("U-find-minimum", "Fewer than three matching conversations")
        self.click("Read again")
        upload(conversations("Weekly, research trails. Cite your sources. Keep it short.", 6) +
               conversations("Review weekly numbers then reconcile payments.", 5) +
               conversations("Draft a letter. Use plain language.", 4) + conversations("Review invoice reminders."))
        self.shot("U-find-choice", "Consent, newest chats or all and retention window")
        self.click("Read my chats")
        expect(p.locator(".found-role")).to_have_count(4)
        self.shot("U-find-list", "Suggested agents and team from repeated topics")
        self.click("Hire all")
        expect(p.locator(".found-detail")).to_have_count(2)
        p.locator('input[value=short]').uncheck()
        p.locator("input[name=paused]").check()
        self.shot("U-find-rules", "Review retained rules and choose a paused schedule before hiring")
        self.click("Hire 2")
        expect(p.locator(".found-list")).to_contain_text("Open chat")
        self.shot("U-find-hired", "Open hired agents and review remaining suggestions")
        self.esc()
        record = self.items("discovery")[0]
        with Database(self.server.db).connect(True) as db:
            discovery.tick(db, record["readAt"] + discovery.WEEK)
        self.navigate("agents", ".found-sidebar")
        self.shot("U-find-reminder", "Linus suggests one remaining team after a week")
        self.click("Details", ".request")
        self.shot("U-find-team", "Review a private room and disconnected apps")
        self.click("Hire team")
        expect(p.locator(".found-list")).to_contain_text("Open room")

    def onboarding(self):
        p = self.p
        self.navigate("", ".welcome")
        self.shot("U-welcome", "First visit without a workspace")
        self.click("Create a workspace")
        self.shot("U-create", "Name an isolated local workspace")
        self.click("Create workspace")
        expect(p.locator("dialog")).to_have_accessible_name("How agents think")
        self.shot("U-first-model", "Choose a configured model or local tools")
        self.click("Continue")
        p.locator("input[name=website]").fill("https://example.invalid")
        self.shot("U-first-site", "Company website with reading disabled")
        self.click("Continue")
        p.get_by_role("checkbox", name="Stripe", exact=True).check()
        p.get_by_role("checkbox", name="Gmail", exact=True).check()
        self.shot("U-first-apps", "App choices for suggestions, without connections")
        self.click("Continue")
        self.shot("U-first-device", "Device access available to the local app")
        self.click("Continue")
        p.get_by_role("checkbox", name="Collections", exact=True).check()
        self.shot("U-first-agents", "Choose private agents from app matches")
        self.click("Hire 1 and finish")
        expect(p.locator(".welcome-card")).to_contain_text("Collections")
        self.shot("U-first-card", "Open the newly hired specialist from Linus’s chat")
        self.click("Next", ".welcome-card")
        expect(p.locator(".welcome-card")).to_contain_text("disconnected")
        self.shot("U-first-follow", "Revisit selected apps one at a time")

    def reference(self):
        # Match the 12 h roster age without binding image differences to the
        # wall time when the screenshots happen to be rebuilt.
        self.set_agent_dates(self.morning - timedelta(hours=12))
        self.chat()
        self.shot("H", "Idle Research partner and the Agents tooltip", '[data-tip="Agents"]')
        self.click("Browser", ".tool-rail")
        self.shot("B", "Browser open beside the conversation, local reader disconnected")
        self.navigate("canvas", ".dash-grid")
        self.shot("C", "Canvas overview at 10:31 with no runs", '[data-tip="Canvas"]')
        self.click("Customize")
        self.shot("C-customize", "Keyboard and pointer layout controls")
        self.navigate("settings/appearance", ".colours")
        self.shot("S", "Appearance in Graphite at default text size")

    def attention(self):
        p = self.p
        now = datetime.now(timezone.utc)
        p.clock.set_fixed_time(now)
        zone = f"Etc/GMT{now.hour - 10:+d}"
        self.prefs(zone=zone)
        threads = {t["target"]: t["id"] for t in self.items("thread")}
        for i, subject in enumerate(["Upcoming workshop", "Opening hours", "Trail notes",
                                     "Reader questions", "Volunteer day", "Route updates"]):
            agent = self.agents["Research partner" if i % 2 else "Company writer"]
            self.act("mail.prepare", thread=threads[agent], subject=subject, to=["reader@example.invalid"],
                     text="Here are the notes for the next session.")
        self.act("schedule.save", agent=self.agents["Linus"], frequency="Hourly", at="12:00", endHour=17,
                 interval=2, zone=zone, name="Check in", prompt="/today")
        self.navigate("canvas", ".dash-grid")
        self.click("Customize")
        self.click("Narrow Needs you")
        self.click("Done")
        expect(p.locator(".attention-tickets .ticket:visible")).to_have_count(4)
        self.shot("U-compact", "Four drafts on a narrower Canvas and repeated runs on Today")
        self.click("All", ".attention-controls")
        self.click("By agent", "#dialog")
        self.shot("U-inbox", "Live decisions grouped by agent")
        self.esc()
        self.click("Needs you options")
        p.get_by_role("menuitem", name="How it ranks").click()
        self.shot("U-ranking", "How local decisions rank and where deferred drafts go")
        self.click("Change order", "dialog")
        self.click("Move up Volunteer day", "dialog")
        expect(p.locator("dialog .ranked-row").first).to_contain_text("Volunteer day")
        self.shot("U-inbox-order", "A draft moved to first place with keyboard-accessible controls")
        self.esc()
        expect(p.locator(".attention-tickets .ranked-row").first).to_contain_text("Volunteer day")
        self.shot("U-inbox-ranked", "Personal row order saved to Canvas for the next day")
        self.click("Day")
        p.get_by_role("menuitem", name="Agenda").click()
        self.shot("U-agenda", "Chronological events and schedule links in the local profile time zone")

    def todos(self):
        from tests.base import rev
        p = self.p
        p.clock.set_fixed_time(datetime.now(timezone.utc))
        self.navigate("canvas", ".dash-grid")
        self.click("Needs you options")
        p.get_by_role("menuitem", name="Add a to-do").click()
        p.locator("dialog [name=title]").fill("Prepare a trail checklist")
        p.locator("dialog [name=text]").fill("Verify the bridge crossing and list Sunday’s detours.")
        self.shot("U-todo-form", "Private to-do with an optional due date")
        self.click("Add to-do", "dialog")
        self.click("To-do options")
        self.shot("U-todo-options", "Actions on a to-do in Needs you")
        p.get_by_role("menuitem", name="Remind me tomorrow").click()
        expect(p.locator(".todo-ticket")).to_have_count(0)
        self.click("Needs you options")
        p.get_by_role("menuitem", name="How it ranks").click()
        self.click("Filtered, snoozed and handled", "dialog")
        self.shot("U-snoozed", "A snoozed to-do with a local return time and Restore")
        self.click("Restore", "dialog")
        expect(p.locator("#dialog .todo-ticket")).to_have_count(0)
        self.esc()
        self.click("To-do options")
        p.get_by_role("menuitem", name="Delegate with instructions").click()
        p.locator("dialog textarea").fill("/page Detours")
        self.shot("U-todo-assign", "Delegate the to-do and written instructions to Linus")
        self.click("Delegate", "dialog")
        expect(p.locator(".conversation .turn")).to_be_visible()
        self.advance(self.items("job")[-1]["id"], 2)
        expect(p.locator(".request")).to_contain_text("bridge crossing")
        self.shot("U-todo-review", "Linus asks to save the checklist before creating a page")
        self.click("No", ".request")
        expect(p.locator(".todo-card")).to_contain_text("Mark done")
        self.shot("U-todo-return", "A declined page returns the to-do to Needs you")
        note = self.act("brain.add", title="Field team agreement", text="The team promised a report on the path.")
        p.keyboard.press("Control+k")
        p.locator("dialog input").fill("Field team")
        self.click("Field team agreement", "dialog")
        self.click("Track a promise", "dialog")
        due = (datetime.now(timezone.utc) - timedelta(days=3)).date().isoformat()
        p.locator("dialog [name=type]").select_option("theirs")
        p.locator("dialog [name=title]").fill("Send the field report")
        p.locator("dialog [name=due]").fill(due)
        self.shot("U-promise", "Link a dated promise to a reviewed private note")
        self.click("Track promise", "dialog")
        expect(p.locator(".todo-card").last).to_contain_text("A promise to you is past due")
        self.shot("U-promise-card", "A past-due promise in the private Linus conversation")
        self.click("Follow up", ".conversation")
        self.shot("U-followup", "Review and edit a local follow-up before preparing a draft")
        p.locator("dialog [name=to]").fill("field@example.invalid")
        self.click("Review in chat", "dialog")
        expect(p.locator(".request")).to_contain_text("field@example.invalid")
        self.shot("U-followup-review", "An unsent follow-up waiting for individual review")
        self.click("Canvas")
        self.click("Needs you options")
        p.get_by_role("menuitem", name="Clear all").click()
        self.shot("U-todo-clear", "Clear only the listed to-dos while preserving the draft and promise")
        self.click("Clear all", "dialog")
        expect(p.locator(".attention-tickets .ticket")).to_have_count(2)
        self.shot("U-todo-protected", "The promise and draft remain on Canvas after clearing to-dos")
        source = next(i for i in self.items("source") if i["id"] == note["source"])
        self.act("source.toggle", **rev(source), enabled=False)
        self.chat("Linus")
        expect(p.locator(".request")).to_contain_text("This promise changed")
        self.shot("U-followup-stale", "Source withdrawal removes the option to save the old draft")

    def attach_csv(self, name, contents):
        self.click("Add to message", ".conversation")
        with self.p.expect_file_chooser() as picker:
            self.p.get_by_role("menuitem", name="Attach files").click()
        picker.value.set_files(dict(name=name, mimeType="text/csv", buffer=contents.encode()))
        expect(self.p.locator(".conversation .chips")).to_contain_text(name)

    def collections(self):
        p = self.p
        invoices = (ROOT / "docs" / "samples" / "invoices.csv").read_text()
        # Keep the age bands reproducible when run on other dates.
        stamp = datetime.now(timezone.utc).date()
        ages = {"2026-11-02": 49, "2026-12-03": 18, "2026-12-16": 5}
        invoices = re.sub("|".join(ages), lambda m: (stamp - timedelta(days=ages[m[0]])).isoformat(), invoices)
        agent = self.act("agent.hire", template="Collections", name="Collections", face="receipt",
                         title="Collections specialist", purpose="Review unpaid invoices for a reminder.")
        self.navigate("agents/" + agent["id"], ".conversation .composer")
        self.attach_csv("invoices.csv", invoices)
        report = self.run("/collections")
        assert report["status"] == "completed"
        expect(p.locator(".invoice-review")).to_contain_text("Disputed")
        self.shot("U-invoices", "Open invoices by currency, excluded disputes and an individual review action")
        self.click("Next", ".invoice-review")
        expect(p.locator(".invoice-review")).to_contain_text("6–7")
        self.shot("U-invoice-skips", "Excluded invoice rows with reasons and source positions")
        self.click("Previous", ".invoice-review")
        self.click("Prepare reminder for I-100")
        expect(p.locator(".request[data-decision]")).to_contain_text("accounts@example.invalid")
        self.click("Drafts", ".tool-rail")
        self.click("Review", ".panel")
        expect(p.locator("dialog")).to_contain_text("210.50")
        self.shot("U-reminder-review", "A single reminder awaiting a local save decision in Drafts")
        self.click("Close", "dialog")
        expect(p.locator(".request[data-decision]")).to_be_visible()
        self.attach_csv("updated.csv", invoices.replace("USD,open", "USD,disputed"))
        latest = self.run("/collections")
        assert latest["status"] == "completed"
        draft = next(j for j in self.items("job") if j.get("invoiceRequest"))
        assert draft["decision"] == "withdrawn" and not draft["output"]
        item = p.locator(f'.turn[data-job="{draft["id"]}"]')
        expect(item).to_contain_text("withdrawn")
        item.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
        self.shot("U-dispute", "A later dispute withdraws the waiting reminder without saving or sending")

    def statements(self):
        ledger = (ROOT / "docs" / "samples" / "ledger.csv").read_text()
        team = self.act("team.hire", name="Back office", template="Finance team")
        self.navigate("agents/" + team["room"]["id"], ".conversation .composer")
        self.attach_csv("ledger.csv", ledger)
        result = self.run("@Bookkeeper /month-close 2026-10")
        assert result["status"] == "completed" and "Net collected 257.52" in result["result"]
        self.shot("U-book-close", "Bookkeeper totals, unsettled rows and missing categories by currency")
        self.navigate("agents/" + team["roster"]["Weekly numbers"], ".conversation .composer")
        self.attach_csv("ledger.csv", ledger)
        result = self.run("/weekly-numbers 2026-10-12")
        assert result["status"] == "completed" and "Change +12.50" in result["result"]
        self.shot("U-weekly", "Net collections and changes by paying customer across two weeks")
        self.click("Receipt", ".conversation")
        expect(self.p.locator("dialog")).to_contain_text("Grouped settled rows")
        self.shot("U-weekly-receipt", "Weekly numbers receipt with the local tool steps and source")

    def meeting(self):
        agent = self.act("agent.hire", template="Meeting prep", name="Meeting prep", face="calendar",
                         title="Meeting planner", purpose="Prepare for the next conversation.", permission="Read only")
        self.act("brain.add", title="Juniper agreement", area="Customers", text="Juniper has 12 seats through March.")
        self.act("artifact.create", type="Text and code", name="agenda.txt",
                 text="Status: trial complete.\nRisk: budget review pending.")
        self.navigate("agents/" + agent["id"], ".conversation .composer")
        self.click("Add to message", ".conversation")
        self.p.get_by_role("menuitem", name="From Artifacts").click()
        self.click("agenda.txt", "dialog")
        expect(self.p.locator(".chips")).to_contain_text("agenda.txt")
        job = self.run("/meeting-prep Juniper | Ada and Bo | Agree on a renewal date")
        assert job["status"] == "completed" and len(job["citations"]) == 1
        assert not job["output"] and len(self.items("artifact")) == 1
        expect(self.p.locator(".response")).to_contain_text("budget review pending")
        expect(self.p.locator(".source-link")).to_contain_text("Juniper agreement")
        self.shot("U-meeting", "Private meeting brief with a quoted agenda and an approved Brain note")
        self.click("Receipt", ".conversation")
        expect(self.p.locator("dialog")).to_contain_text("Prepared a read-only meeting brief")
        self.shot("U-meeting-receipt", "Source, tool steps and unanswered questions in the meeting receipt")

    def first_task(self):
        self.wid = self.server.post("workspaces", name="My Workspace")["id"]
        self.prefs(name="Test", setup=True, dock=False)
        p = self.p
        for template in ("Meeting prep", "Company writer"):
            self.navigate("marketplace", ".market-toolbar")
            self.click("Agents", ".market-toolbar")
            p.get_by_role("searchbox").fill(template)
            self.click("Add agent")
            card = p.locator(".setup-card")
            if template == "Meeting prep":
                expect(card).to_contain_text("Disconnected")
                self.shot("U-hire-providers", "Meeting prep with its suggested services disconnected")
                self.click("Later")
                expect(card).to_contain_text("When should I work?")
                self.shot("U-hire-timing", "Choose when to work or continue without a schedule")
            self.click("Not now")
            expect(card).to_contain_text("What can I use?")
            if template == "Meeting prep":
                card.locator("input[value=Drafts]").uncheck()
                self.shot("U-hire-checks", "Limit tools before starting a first task")
            self.click("Finish setup")
            expect(p.locator(".first-job")).to_be_visible()
            expect(p.locator("#alerts .toast")).to_have_count(0)
            field = p.locator(".conversation .composer textarea")
            if template == "Meeting prep":
                expect(field).to_have_value("")
                self.shot("U-hire-missing", "Missing apps and an optional local task")
            else:
                expect(field).to_have_value("/draft First article")
                self.shot("U-hire-ready", "Company writer first task in the editable composer")
        assert not self.items("job")
        for index in range(5):
            self.act("agent.hire", name=f"Guide {index + 1}", purpose="Plan a hike.")
        self.click("Agents", ".nav-rail")
        p.locator(".lead-card").click()
        expect(p.locator(".roster-row")).to_have_count(7)
        for other in p.locator(".roster-row").all():
            other.click(modifiers=["Control"])
        expect(p.locator(".conversation")).to_have_count(8)
        offered = p.get_by_role("button", name="Try a first task")
        expect(offered).to_have_count(2)
        self.shot("U-hire-panes", "First tasks collapse in split chats to preserve each agent introduction")
        offered.first.press("Space")
        expect(offered.first).to_have_attribute("aria-expanded", "true")
        self.shot("U-hire-open", "A single first-task offer expanded by keyboard")

    def catalogs(self):
        p = self.p
        self.navigate("brain", ".brain-map")
        self.shot("M-brain", "Brain overview with connected columns")
        for title in ("Business", "Customers", "People", "Voice", "Playbooks", "Learnings",
                      "To review", "Sources"):
            p.locator(".brain-nav").get_by_role("button", name=re.compile("^" + title)).click()
            code = title.lower().replace(" ", "-")
            self.shot(("M-" if title == "People" else "K-") + code, "Brain · " + title)
            if title == "Playbooks":
                self.click("Add it")
                for kind in ("Memory", "Webpage", "Document", "Image"):
                    self.click(kind, "dialog")
                    self.shot("K-add-" + kind.lower(), "Add knowledge · " + kind)
                self.esc()
        self.click("Add a source")
        p.wait_for_function("()=>document.querySelector('dialog').getAnimations().length===0")
        expect(p.locator(".source-choices")).to_have_js_property("scrollTop", 0)
        self.shot("K-source-dialog", "Hover HubSpot among the source types and disconnected integrations",
                  point_at=p.locator(".source-choices section+section .pick-row").first)
        expect(p.locator(".source-choices")).to_have_js_property("scrollTop", 0)
        # Scroll positions from the four distinct resting points of the source list.
        for section, y, app in [("first", 453, "Apollo"), ("second", 953, "Shortcut"),
                                ("third", 1553, "Lever"), ("last", 2302, "Telegram")]:
            p.locator(".source-choices").evaluate("(el,top)=>el.scrollTop=top", y)
            self.shot("K-apps-"+section, f"Source directory scrolled to {app}",
                      point_at=p.locator(f'.source-choices [data-key="{app}"]'))
            expect(p.locator(".source-choices")).to_have_js_property("scrollTop", y)
        search = p.locator(".source-picker input")
        search.fill("Example service")
        self.shot("U-source-empty", "Source search with no matches")
        search.fill("Gmail")
        search.press("Enter")
        expect(p.locator("dialog")).to_contain_text("Disconnected")
        self.shot("U-source-gmail", "Opening a provider reports no local authorization")
        self.esc()
        self.navigate("marketplace", ".ready-team")
        p.locator(".ready-team").first.evaluate(
            "e => document.querySelector('.market-scroll').scrollTop += e.getBoundingClientRect().top - 194")
        self.shot("M-browse", "Marketplace · team and specialist rows")
        p.locator(".specialist").filter(has_text="Launch desk").first.evaluate(
            "e => document.querySelector('.market-scroll').scrollTop += e.getBoundingClientRect().top - 106")
        self.shot("M-specialists", "Marketplace · more specialists")
        for title in ("Teams", "Agents", "Skills", "Apps", "Yours"):
            self.click(title, ".market-toolbar")
            self.shot("M-" + title.lower(), "Marketplace · " + title)
        self.navigate("artifacts", ".file-filter")
        for i, name in enumerate(["Kind", "Made by"]):
            p.locator(".file-filter").nth(i).click()
            self.shot("M-" + name.lower().replace(" ", "-"), "Artifacts · " + name)
            self.esc()
        for name in ("List", "Grid"):
            self.click(name)
            self.shot("M-" + name.lower(), "Artifacts · empty " + name.lower() + " view")

    def exports(self):
        self.act("artifact.create", name="Field notes", text="# Notes\nThe workspace opens at ten.")
        self.navigate("settings/privacy", ".settings-page")
        self.click("Request export", ".settings-page")
        self.shot("U-export-request", "Scope and storage warning before requesting a private ZIP")
        self.click("Request export", "dialog")
        expect(self.p.locator("dialog")).to_contain_text("Queued")
        self.shot("U-export-queued", "Cancel or close while waiting for the dispatcher")
        self.worker.tick()
        self.worker.exports.future.result(timeout=5)
        expect(self.p.locator("dialog")).to_contain_text("Your export is ready")
        self.shot("U-export-ready", "Local download and expiration details for one account")
        self.click("Remove export", "dialog")
        self.shot("U-export-remove", "Remove the archive while keeping workspace records")

    def account_removal(self):
        # Each gallery scene owns a temporary SQLite file. Only synthetic
        # .invalid identities participate in this destructive illustration.
        from tests.base import OTHER
        p = self.p
        self.server.post("workspaces", name="Personal journal")
        self.act("people.invite", address=OTHER)
        with ExitStack() as stack:
            peer = Loopback(self.server.db, OTHER)
            stack.callback(peer.close)
            peer.start()
            peer.post(f"invitations/{self.wid}", accept=True)
            self.navigate("settings/privacy", ".settings-page")
            self.click("Delete account…")
            expect(p.locator("dialog")).to_contain_text("Transfer ownership first")
            self.shot("U-delete-blocked", "Account removal blocked until the team has a different owner")
            self.esc()
            self.act("people.role", address=OTHER, role="owner")
            self.click("Delete account…")
            expect(p.locator("dialog [name=email]")).to_be_visible()
            self.shot("U-delete-review", "Local review separates workspaces to delete from workspaces to leave")
            p.locator("dialog [name=email]").fill(self.server.actor)
            self.shot("U-delete-email", "The exact local address enables permanent removal")
            self.click("Delete local account")
            expect(p.get_by_role("heading", name="This local session has ended")).to_be_visible()
            self.shot("U-deleted", "Old process and tabs closed to the deleted account")
            assert peer.get("w/"+self.wid)["role"] == "owner"

    def email_drafts(self):
        self.chat("Company writer")
        p = self.p
        self.click("Add to message", ".composer")
        p.get_by_role("menuitem", name="Prepare email draft").click()
        for key, value in dict(to="reader@example.invalid", cc="team@example.invalid", subject="Workshop hours",
                               text="Hello,\n\nThe studio will be open from noon until four on Friday. "
                                    "We’ll have the new prints on display.\n\nSee you then!").items():
            p.locator(f'dialog [name="{key}"]').fill(value)
        self.shot("U-mail-compose", "Compose a private local email draft with To and Cc")
        self.click("Review in chat", "dialog")
        expect(p.locator(".request")).to_contain_text("Workshop hours")
        self.shot("U-mail-chat", "Email review in chat with delivery disconnected")
        first = self.items("job")[0]
        self.act("mail.prepare", thread=first["thread"], subject="Print samples",
                 to=["studio@example.invalid"], text="The samples have been set aside for Friday.")
        self.click("Drafts", ".tool-rail")
        expect(p.locator(".panel")).to_contain_text("Needs you · 2")
        self.shot("U-mail-rail", "Two waiting drafts in Company writer’s rail")
        self.click("One by one")
        self.shot("U-mail-review", "One by one with the full draft and disconnection notice")
        self.click("More options for this request", "dialog")
        p.get_by_role("menuitem", name="Replace draft").click()
        p.locator("dialog [name=subject]").fill("Updated workshop hours")
        self.shot("U-mail-replace", "Replace a draft starting with its current contents")
        self.click("Replace draft", "dialog")
        expect(p.locator("dialog")).to_contain_text("Updated workshop hours")
        self.navigate("canvas", ".draft-ticket")
        self.shot("U-mail-canvas", "Needs you links to the same pending drafts")
        self.click("Draft options", ".draft-ticket >> nth=0")
        p.get_by_role("menuitem", name="Not now").click()
        expect(p.get_by_role("button", name="Show 1 deferred")).to_be_visible()
        self.shot("U-mail-defer", "One deferred draft, with a way back to review")
        self.click("Show 1 deferred")
        self.shot("U-mail-restore", "Set aside unsent in every window until explicitly restored")
        self.click("Restore", "dialog")
        expect(p.locator("dialog")).to_contain_text("No drafts set aside.")
        self.esc()
        p.locator(".draft-ticket").filter(has_text="Updated workshop hours").get_by_role("button", name="Review").click()
        with p.expect_response(lambda r: r.url.endswith("/action/job.respond")) as saved:
            self.click("Save locally", "dialog")
        assert saved.value.ok
        self.worker.tick()
        self.worker.tick()
        assert self.items("artifact")[-1]["mail"]["subject"] == "Updated workshop hours"
        self.chat("Company writer")
        self.click("Drafts", ".tool-rail")
        self.click("Updated workshop hours Not sent", ".panel")
        expect(p.locator("dialog")).to_contain_text("Stored locally")
        self.shot("U-mail-file", "Unsent email file with headers, source and local download")

    def local_tools(self):
        p = self.p
        self.navigate("settings/connections", ".setting-block")
        self.click("Connect", ".settings-page")
        p.locator("dialog [name=name]").fill("Local index")
        p.locator("dialog [name=url]").fill(self.directory.url)
        self.shot("U-connect-tool", "No-auth setup for a disposable local MCP service")
        auth = p.locator("dialog [name=auth]")
        auth.select_option("API key header")
        expect(p.locator("dialog [type=submit]")).to_be_disabled()
        self.shot("U-tool-blocked", "Blocked credential mode without a secret input")
        auth.select_option("No sign-in")
        p.locator("dialog [type=submit]").click()
        switch = p.get_by_role("switch", name="directory")
        switch.click()
        expect(switch).to_be_checked()
        self.shot("U-tools", "Enabled local read with two unsupported tools")
        self.click("Done", "dialog")
        self.chat()
        self.click("Apps", ".tool-rail")
        action = p.locator(".panel").get_by_role("button", name="directory Asks first")
        expect(action).to_be_visible()
        self.shot("U-tool-rail", "Private Apps panel with a local directory")
        action.click()
        p.locator("dialog [name=param0]").fill("Service hours")
        self.shot("U-tool-input", "Explicit arguments for a private read")
        self.click("Review in chat")
        expect(p.locator(".request")).to_contain_text("Service hours")
        assert not self.directory.calls
        self.shot("U-tool-review", "One-time tool approval before dispatch")
        self.click("Allow once")
        expect(p.locator(".thinking")).to_be_visible()
        self.worker.tick()
        self.worker.tick()
        key = self.items("job")[-1]["id"]
        self.worker._pending[key][1].result(timeout=5)
        self.worker.tick()
        expect(p.locator(".turn").last).to_contain_text("Directory result")
        self.click("Receipt", ".turn")
        p.locator("dialog summary").first.click()
        self.shot("U-tool-receipt", "Receipt for the approved read with reviewed arguments")
        self.esc()
        self.navigate("settings/connections", ".setting-block")
        self.click("Connected", ".settings-page")
        self.directory.failure = 502
        self.click("Refresh tools", "dialog")
        expect(p.locator("dialog")).to_contain_text("HTTP 502")
        self.shot("U-tool-error", "A failed refresh disables the listed tools")

    def shared_brain(self):
        self.act("brain.add", scope="workspace", title="Service hours", text="Monday through Thursday.")
        self.act("brain.add", scope="private", title="Personal note", text="Excluded.")
        self.act("skill.save", scope="workspace", name="Review notes", instructions="Cite the relevant sources.")
        self.navigate("settings/connections", ".setting-block")
        self.click("Local setup")
        expect(self.p.locator("dialog")).to_contain_text("Approved knowledge · 1")
        self.shot("U-shared-brain", "Preview the scope of the local read-only Brain client")

    def sessions(self):
        p = self.p
        with ExitStack() as stack:
            listeners = []
            for _ in range(2):
                peer = Loopback(self.server.db)
                stack.callback(peer.close)
                listeners.append(peer.start())
            self.navigate("settings/devices", ".server-sessions")
            expect(p.locator(".server-sessions")).to_contain_text("Sign out everywhere else")
            p.locator(".setting-scroll").evaluate("el=>el.scrollTop=el.scrollHeight")
            self.shot("U-sessions", "Current local listener and two separate test servers")
            self.click("Sign out everywhere else")
            self.shot("U-other-sign-out", "Review exactly which other sessions would close")
            p.locator("dialog [name=confirm]").fill(self.server.actor)
            p.locator("dialog [type=submit]").click()
            expect(p.locator("#dialog")).to_be_hidden()
            assert all(item.api.get("session").status_code == 410 for item in listeners)
            self.click("Profile", ".settings-menu")
            self.click("Sign out")
            self.shot("U-sign-out", "Local sign-out explains the effect on all tabs")
            p.locator("dialog [type=submit]").click()
            p.get_by_role("heading", name="You’re signed out").wait_for()
            self.shot("U-signed-out", "Access ended with the database retained")

    def profile(self):
        p = self.p
        self.chat("Linus")
        self.run("/today")
        self.run("/search walking routes")
        self.click("Settings")
        expect(p.locator(".activity-summary strong").first).to_have_text("2")
        p.locator(".profile-activity").evaluate("el=>el.scrollIntoView({block:'center'})")
        self.shot("U-activity", "Profile activity from two chat requests", "button.day-dot[data-level='2']")
        p.locator("button.day-dot[data-level='2']").first.click()
        expect(p.locator(".activity-event")).to_have_count(2)
        self.shot("U-activity-day", "Open either message from its calendar day")
        self.esc()
        self.prefs(notch=True)
        p.locator(".notch-trigger").wait_for()
        p.locator(".setting-scroll").evaluate("el=>el.scrollTop=el.scrollHeight")
        p.keyboard.press("Control+/")
        self.shot("U-keys", "Keyboard shortcuts with the notch enabled")
        self.esc()
        self.click("Change", ".key-settings")
        p.keyboard.press("Control+k")
        self.shot("U-blocked-key", "Reserved workspace key, save disabled")
        p.keyboard.press("Alt+Shift+u")
        self.shot("U-notch-key", "Review the new key combination before saving")
        self.click("Save shortcut", "#dialog")
        expect(p.locator(".notch-trigger")).to_have_attribute("aria-keyshortcuts", "Alt+Shift+U")
        p.keyboard.press("Alt+Shift+u")
        expect(p.locator(".notch-trigger")).to_have_attribute("aria-expanded", "true")
        self.shot("U-hotkey", "Open the activity capsule with a saved shortcut")

    def settings(self):
        self.chat()
        self.click("Browser")
        expect(self.p.locator(".browser-empty")).to_be_visible()
        self.click("Settings")
        self.p.wait_for_selector(".setting-block")
        p = self.p
        for title in ("Profile", "Notifications", "Devices", "Privacy", "Linus", "Notch",
                      "Plans and keys", "How agents run", "Connected agents", "Agent dock",
                      "Billing", "Connections", "Workspace"):
            if title == "Agent dock":
                self.prefs(dock=True, transient=False)
                expect(self.p.locator(".agent-dock")).to_be_visible()
            self.click(title, ".settings-menu")
            expect(p.locator("main h1").first).to_have_text(title)
            key = ("W-" if title == "Workspace" else "T-") + title.lower().replace(" ", "-")
            self.shot(key, "Settings · " + title)
            if title == "Agent dock":
                self.prefs(dock=False)
                expect(self.p.locator(".agent-dock")).to_have_count(0)
            if title == "Notifications":
                self.click("Not paused")
                self.shot("T-pause", "Notification pause options in the profile time zone")
                self.esc()
                p.locator(".setting-scroll").evaluate("el=>el.scrollTop=el.scrollHeight")
                expect(p.locator(".jump.pinned button.active")).to_have_text("Sounds")
                self.shot("T-sounds", "Pinned notification sections, agent overrides and local sound controls")
            elif title == "How agents run":
                p.locator(".setting-scroll").evaluate("el=>el.scrollTop=el.scrollHeight")
                expect(p.locator(".jump.pinned button.active")).to_have_text("Schedules")
                self.shot("T-run-schedules", "Chat controls and a private calendar download in place of a subscription")
            elif title == "Devices":
                self.click("Storage on this computer")
                self.p.locator(".storage-list").wait_for()
                self.p.locator(".storage-list").evaluate(
                    "e=>e.closest('.setting-block').scrollIntoView({block:'center',behavior:'instant'})")
                self.shot("U-storage", "Measured visible records by kind, disk space and inactive cleanup controls")
            elif title == "Privacy":
                p.keyboard.press("/")
                p.get_by_role("searchbox", name="Search settings").fill("Show steps")
                p.locator(".setting-results button").first.wait_for()
                self.shot("U-search-setting", "Search across accessible settings by control name")
                self.esc()
            elif title == "Notch":
                # The T recording excludes the Mac menu bar. Hide idle activity
                # here to retain the 1084-point viewport without cropping.
                self.prefs(notch=True, showIdle=False)
                expect(p.get_by_role("slider", name="Width", exact=True)).to_be_enabled()
                expect(p.locator(".notch-trigger")).to_have_count(0)
                self.shot("T-notch-preview", "Display previews and active sliders with idle activity hidden")
                p.locator(".setting-scroll").evaluate("el=>el.scrollTop=288")
                self.shot("T-notch-options", "Behaviour and Cards with the idle indicator off")
                p.locator(".setting-scroll").evaluate("el=>el.scrollTop=0")
                self.prefs(showIdle=True)
                self.bar(True)
                expect(p.locator(".notch-trigger")).to_be_visible()
                self.shot("T-notch-on", "Responsive notch previews and active size sliders")
                self.click("Send a test")
                expect(p.locator(".notch-content")).to_contain_text("Test notification")
                self.shot("U-notch-card", "Explicit local preview over the card preferences")
                self.esc()
                self.bar(False)
                expect(p.locator(".notch-trigger")).to_have_count(0)
        self.click("Invite")
        self.shot("W-invite", "Local invitation form with a role selector")
        self.esc()
        self.click("Delete workspace…")
        self.shot("W-delete", "Delete confirmation with the destructive action disabled")
        self.esc()
        self.bar(True)
        self.navigate("settings/plans", ".setting-block")
        for title in ("OpenCode free models, Ollama", "Your ChatGPT plan", "Your Claude plan",
                      "Your Google AI plan", "Your Grok plan"):
            p.get_by_text(title, exact=True).first.click()
            name = title.split()[0] if title.startswith("OpenCode") else title.split()[1]
            if name == "OpenCode":
                expect(p.locator(".model-state")).to_have_attribute("aria-busy", "false")
            self.shot("P-" + name.lower(), "Provider sheet · " + title)
            if name == "OpenCode":
                key_row = p.locator(".key-row").filter(has_text="OpenAI")
                key_row.evaluate(
                    "e=>document.querySelector('.provider-scroll').scrollTop += e.getBoundingClientRect().top - 141")
                key_row.get_by_role("button", name="Add key").click()
                self.shot("P-key", "Key storage unavailable, no credential entered")
            self.esc()
        self.bar(False)

    def bar(self, visible):
        self.prefs(notch=visible)
        self.p.set_viewport_size(MAC_BAR if visible else WIDE)

    def composer(self):
        from tests.test_revenue import MRR, PAYMENTS
        p = self.p
        self.act("skill.set", key="Revenue report", enabled=True, previous=False)
        analyst = self.act("agent.hire", name="Revenue analyst", title="Accounting",
                           purpose="Analyze the attached payment ledger.", face="star", skills=["Revenue report"])
        room = self.act("room.save", name="Finance", goal="Review collections and recurring revenue",
                        agents=[self.agents["Linus"], analyst["id"]])
        self.navigate("agents/" + room["id"], ".conversation .composer")
        box = p.locator(".composer textarea")
        box.fill("@")
        box.press("ArrowDown")
        expect(p.get_by_role("listbox")).to_contain_text("Revenue analyst")
        self.shot("U-at-agent", "Choose a recipient with the keyboard in a room")
        box.fill("@rev")
        box.press("ArrowDown")
        box.press("Enter")
        box.fill("/")
        box.press("ArrowDown")
        expect(p.get_by_role("option", selected=True)).to_contain_text("Revenue report")
        self.shot("U-skills-menu", "Assigned skills and local commands for the selected agent")
        box.press("Tab")
        self.click("Add to message")
        with p.expect_file_chooser() as picker:
            p.get_by_role("menuitem", name="Attach files").click()
        picker.value.set_files([dict(name=name, mimeType="text/csv", buffer=content.encode())
                                for name, content in [("payments.csv", PAYMENTS), ("subscriptions.csv", MRR)]])
        expect(p.locator(".chips")).to_contain_text("subscriptions.csv")
        prompt = "/revenue-report for October"
        box.fill(prompt)
        self.shot("U-skilled", "A delegated skill with two CSV attachments before submission")
        job = self.run(prompt)
        assert job["status"] == "completed" and "MRR 125" in job["result"]
        self.shot("U-monthly", "October payment rows and recurring revenue from two local files")
        job = self.run("@Revenue analyst How did revenue do in October?")
        assert job["status"] == "failed" and "Stripe is disconnected" in job["result"]
        self.shot("U-stripe-off", "A monthly question without the required input fails with guidance")

    def room_requests(self):
        p = self.p
        self.prefs(dock=True, notch=False, transient=False, dockY=52)
        self.navigate("artifacts", ".file-filter")
        self.click("Chat with Linus")
        job = self.run("/room Board prep | Linus, Research partner | /today", surface=".float-chat")
        expect(p.locator(".float-chat .request")).to_contain_text("Research partner")
        self.shot("U-room-ask", "Linus proposes a room and its first turn in the floating chat")
        if p.locator(".float-chat [data-cmd=show-request]").is_visible():
            self.click("Show all", ".float-chat")
            p.locator("dialog pre").press("End")
        self.shot("U-room-review", "The complete proposal shows the exact first request before approval")
        self.click("Create and post")
        expect(p.locator(".float-chat .request")).to_have_count(0)
        saved = self.advance(job["id"], 2, ".float-chat")
        self.worker.tick()
        self.worker.tick()
        assert saved["roomLink"]
        expect(p.locator(".float-chat")).to_contain_text("First request · completed")
        self.shot("U-room-post", "The approved room links to its independently completed brief")
        self.click("Close floating chat")
        self.chat("Linus")
        self.click("Open room", ".conversation")
        expect(p.locator(".heading-agent")).to_have_text("Board prep")
        self.shot("U-room-brief", "The first request and its receipt in the new room")
        self.chat("Linus")
        job = self.run("/change-room Board prep | name Board packet | lead Research partner | goal Compare the reports")
        self.shot("U-room-change", "A single review names every proposed room change")
        if p.locator(".conversation [data-cmd=show-request]").is_visible():
            self.click("Show all", ".conversation")
            p.locator("dialog pre").press("End")
        self.click("Apply changes")
        expect(p.locator(".conversation .request")).to_have_count(0)
        saved = self.advance(job["id"], 2)
        assert saved["status"] == "completed"
        self.run("/open-room Board packet")
        self.shot("U-room-open", "Linus offers a current room the requester can access")
        self.run("/delete-room Board packet")
        if p.locator(".conversation [data-cmd=show-request]").is_visible():
            self.click("Show all", ".conversation")
            p.locator("dialog pre").press("End")
        self.click("Delete room…")
        p.locator("dialog input[name=name]").fill("Board prep")
        self.shot("U-room-delete", "The previous name cannot confirm a separate deletion request")

    def room_tasks(self):
        from tests.base import OTHER, rev
        p = self.p
        peer = Loopback(self.server.db, OTHER)
        self.act("people.invite", address=OTHER)
        peer.start()
        try:
            peer.post(f"invitations/{self.wid}", accept=True)
            peer.act(self.wid, "settings", group="personal", values={"name": "Robin", "setup": True})
            agent = self.act("agent.hire", name="Analyst", purpose="Check the board packet.",
                             face="chart", scope="workspace")
            room = self.act("room.save", name="Board prep", agents=[agent["id"]],
                            members=[OTHER], goal="Prepare the board call")
            self.navigate("agents/" + room["id"], ".room-progress")
            box = p.locator(".composer textarea")
            box.fill("@")
            box.press("ArrowUp")
            self.shot("U-room-person", "The room suggests an agent and a person for different actions")
            box.press("Enter")
            p.locator("dialog input[name=title]").fill("Check the October figures")
            p.locator("dialog textarea").fill("Compare the board deck with the subscription report.")
            p.locator("dialog select[name=cadence]").select_option("Hourly")
            self.shot("U-room-assign", "Review the audience and quiet follow-up interval before assigning")
            self.click("Assign task", "dialog")
            expect(p.locator(".room-task-card")).to_be_visible()
            peer.act(self.wid, "room.assign", **rev(room), title="Read the brief", assignee=self.server.actor)
            expect(p.locator(".room-progress")).to_contain_text("2 open · 1 yours")
            self.shot("U-room-tasks", "Two person assignments in one room with a personal open count")
            self.click("Status")
            self.shot("U-room-status", "Active work and member assignments in Status")
            self.esc()
            for n in range(3):
                task = next(t for t in self.items("roomTask") if t["assignee"] == OTHER)
                self.worker.tick(task["next"])
            expect(p.locator(".room-task-card").first).to_contain_text("Blocked")
            self.click("View task")
            self.shot("U-room-blocked", "Three quiet follow-ups logged by the worker and a blocked task")
            self.esc()
            self.click("Canvas")
            self.shot("U-room-needs", "An assignment and a blocked task in the author’s Needs you list")
            p.locator(".ticket[data-cmd=room-task]").filter(has_text="Read the brief").first.click()
            self.click("Complete task", "dialog")
            p.locator("dialog textarea").fill("The summary matches the collected payments.")
            self.click("Complete task", "dialog")
            expect(p.locator(".room-log")).to_contain_text("Completed")
            self.shot("U-room-outcome", "The assignee records an outcome that the room can read")
        finally:
            peer.close()

    def room_roster(self):
        from tests.base import OTHER
        p = self.p
        self.act("people.invite", address=OTHER)
        peer = Loopback(self.server.db, OTHER)
        peer.start()
        try:
            peer.post(f"invitations/{self.wid}", accept=True)
            self.chat("Linus")
            p.keyboard.press("Control+k")
            p.get_by_role("searchbox").fill("Invite people")
            self.shot("U-search-invite", "Search shows Ask and the admin invitation action")
            p.get_by_role("searchbox").fill("New room")
            p.keyboard.press("ArrowDown")
            p.keyboard.press("ArrowDown")
            p.keyboard.press("Enter")
            p.get_by_role("textbox", name="Room name").fill("Trail planning")
            for name in ["Company writer", "Research partner"]:
                p.get_by_role("checkbox", name=name+" Agent").check()
            self.click("Create room", "dialog")
            expect(p.locator(".heading-agent")).to_have_text("Trail planning")
            self.click("Members")
            self.click("Members and settings")
            p.locator(f"dialog input[value='{OTHER}']").check()
            expect(p.locator('dialog [type="submit"]')).to_be_disabled()
            p.locator("dialog [type=submit]").scroll_into_view_if_needed()
            self.shot("U-room-private", "The owner reviews private agents before sharing")
            for name in ["Linus", "Research partner"]:
                self.click("Take out " + name)
            p.locator(".room-review:visible summary").click()
            p.locator(".room-review:visible input").check()
            p.locator("dialog [type=submit]").scroll_into_view_if_needed()
            self.shot("U-room-publication", "Explicit choice to share one specialist when the room is saved")
            self.click("Save", "dialog")
            expect(p.locator("dialog[open]")).to_have_count(0)
            self.click("Members")
            expect(p.locator("dialog")).to_contain_text(OTHER)
            self.shot("U-room-shared", "A shared room with one lead and two people")
            assert len([v for v in peer.get(f"w/{self.wid}")["entries"] if v["kind"]=="room"]) == 1
        finally:
            peer.close()

    def creation(self):
        self.chat()
        self.run("/today")
        self.p.clock.set_fixed_time(datetime.now(timezone.utc) + timedelta(minutes=6))
        self.click("Rooms")
        self.p.wait_for_selector(".rooms-empty")
        self.shot("N-empty", "Empty Rooms page with New room action")
        self.click("New room", ".rooms-empty")
        self.shot("N-room", "Room name and available participants")
        self.p.locator("dialog .participant").filter(has_text="Research partner").click()
        self.shot("N-participants", "Selected participants before room creation")
        self.esc()
        self.click("Hire an agent")
        self.shot("N-hire", "Agent job prompt and six presets")
        self.click("Draft this week’s posts")
        self.shot("N-preset", "Selected preset and enabled Draft action")
        self.esc()
        self.click("Add an outside agent")
        self.shot("N-outside", "Outside agent menu")
        self.p.locator("#popover").get_by_role("menuitem", name="Add an outside agent").click()
        self.p.wait_for_selector("dialog[open].outside-form")
        self.shot("N-card", "Agent Card form")
        self.click("How it signs you in None", "dialog")
        self.shot("N-methods", "All four sign-in options before selection")
        self.p.get_by_role("menuitemradio", name="An API key").click()
        self.shot("N-sign-in", "API key sign-in selected with credential entry disabled")
        self.esc()

    def loading(self):
        """Use the real loading and refresh paths. Only defer the panel request."""
        p = self.p
        self.chat("Company writer")
        for title in ("Computer", "Files", "Drafts", "Side chat", "Schedules", "Memory", "Skills", "Apps"):
            held = []
            token = title.replace(" ", "%20")
            p.route("**/revision?panel=" + token, lambda route: held.append(route), times=1)
            self.click(title, ".tool-rail")
            expect(p.get_by_role("status", name="Loading " + title)).to_be_visible()
            prefix = "A" if title in ("Memory", "Skills", "Apps") else "R"
            self.shot(prefix + "-" + title.lower().replace(" ", "-") + "-loading",
                      "Loading " + title + " · waiting for the server")
            assert len(held) == 1
            held.pop().continue_()
            expect(p.locator(".skeleton,.panel .form-error")).to_have_count(0)
        self.click("Browser", ".tool-rail")
        address = p.get_by_label("Website address")
        address.fill("https://example.invalid")
        with p.expect_response(lambda r: r.url.endswith("/read-page")) as res:
            address.press("Enter")
        assert res.value.status == 403
        expect(p.locator(".browser [role=alert]")).to_contain_text("isn’t enabled")
        self.errors[:] = [s for s in self.errors if not (s.startswith("Failed to load resource:") and "403" in s)]
        self.shot("U-browser-blocked", "Local reader rejects an origin outside the enabled list")
        self.click("Drafts", ".tool-rail")
        expect(p.locator(".panel")).to_contain_text("Nothing waiting.")
        self.click("Drafts", ".tool-rail")
        expect(p.locator(".panel")).to_have_count(0)
        p.locator(".conversation .composer textarea").fill("Keep these unsent notes")
        self.offline_demo = True
        p.context.set_offline(True)
        try:
            expect(p.locator(".top [data-cmd=retry]")).to_be_visible()
            self.click("Drafts", ".tool-rail")
            expect(p.locator(".panel")).to_contain_text("Couldn’t refresh Drafts")
            self.shot("U-offline", "Offline with draft preserved and panel retry available")
        finally:
            p.context.set_offline(False)
        self.click("Retry", ".panel")
        expect(p.locator(".panel")).to_contain_text("Nothing waiting.")
        expect(p.locator(".top [data-cmd=retry]")).to_have_count(0)
        expect(p.locator(".conversation .composer textarea")).to_have_value("Keep these unsent notes")
        self.offline_demo = False
        self.shot("U-reconnect", "Reconnected with the same draft after retry")

    def panels(self):
        self.chat("Company writer")
        p = self.p
        for title in ("Agent", "Browser", "Computer", "Files", "Drafts", "Side chat", "Schedules",
                      "Memory", "Skills", "Apps"):
            self.click(title, ".tool-rail")
            expect(p.locator(".panel-heading h3")).to_have_text(title)
            expect(p.locator(".skeleton")).to_have_count(0)
            self.shot("R-" + title.lower().replace(" ", "-"), "Company writer · " + title)
        self.click("Schedules", ".tool-rail")
        self.click("New schedule", ".panel")
        box = p.locator(".conversation .composer textarea")
        expect(box).to_have_value("Set up a schedule to ")
        self.shot("Q-prefill", "Schedule prompt inserted in the main composer")
        box.fill("")
        self.click("Memory", ".tool-rail")
        self.click("Tell it something")
        self.shot("Q-memory", "Single memory form before entry")
        self.click("Side chat", ".tool-rail")
        self.click("New", ".panel")
        p.wait_for_selector(".side-branch")
        self.shot("Q-side", "Empty side chat with separate composer")
        self.click("Side chat menu")
        self.shot("Q-menu", "Side chat actions")
        p.locator("#popover").get_by_role("menuitem", name="Open as a page").click()
        p.wait_for_selector(".branch-intro")
        self.shot("Q-page", "Side chat as a full page")
        p.locator(".chat-title [aria-label='Back to main chat']").click()

    def agent_settings(self):
        p = self.p
        for name, code in [("Company writer", "A"), ("Research partner", "L")]:
            self.bar(code == "L")
            self.chat(name)
            if code == "L":
                self.click("Usage", ".tool-rail")
                self.shot("L-usage", "Usage · seven days with no metered activity")
            self.click("Agent settings", ".tool-rail")
            self.shot(code + "-overview", name + " · settings")
            for setting in ("Runs on", "Model", "Thinking", "Permission"):
                p.locator("button.agent-setting").filter(has_text=setting).first.click()
                if setting == "Model":
                    if code == "L":
                        p.get_by_role("searchbox", name="Search models").fill("cedar")
                    self.shot(code + "-model", name + " · synthetic configured names, no provider contact")
                    if code == "A":
                        self.click("Show all 14", "dialog")
                        self.shot("A-expanded", name + " · expanded model list with synthetic names",
                                  point_at=p.locator("#model-choices [data-model]").nth(8))
                    self.click("Cancel", "dialog")
                else:
                    if setting == "Permission":
                        self.click("Ask me first", ".panel")
                    self.shot(code + "-" + setting.lower().replace(" ", "-"), name + " · " + setting)
                    if setting == "Permission":
                        self.esc()
                    p.locator(".panel-back").click()
        self.bar(False)

    def run(self, prompt, ticks=2, surface=".conversation"):
        """Use the real composer and transaction API, step the worker and wait for the revision."""
        before = len(self.items("job"))
        box = self.p.locator(surface + " .composer textarea")
        box.fill(prompt)
        with self.p.expect_response(lambda res: res.url.endswith("/action/job.send")) as response:
            box.press("Enter")
        assert response.value.ok and len(self.items("job")) == before + 1
        job = response.value.json()
        expect(self.p.locator(surface + " .turn").last).to_contain_text(prompt)
        return self.advance(job["id"], ticks, surface)

    def advance(self, key, ticks, surface=".conversation"):
        for _ in range(ticks):
            self.worker.tick()
        updated = next(j for j in self.items("job") if j["id"] == key)
        turn = self.p.locator(surface + ' [data-job="' + key + '"]')
        expect(turn).to_have_attribute("aria-label", updated["agentName"] + " · " + updated["status"])
        return updated

    def queue(self):
        self.chat("Linus")
        p = self.p
        first = self.run("/page Field guide | Meet at the trailhead at ten.", 1)
        self.run("/today", 0)
        expect(p.locator(".thinking").last).to_contain_text("Waiting for the previous reply")
        p.locator(".thinking").last.get_by_role("button", name="Stop").focus()
        self.shot("U-queue-chat", "One running turn and one queued follow-up with its own Stop")
        p.keyboard.press("Enter")
        expect(p.locator(".turn").last).to_have_attribute("aria-label", "Linus · cancelled")
        self.shot("U-queue-stop", "The first request stays active after cancelling the second")
        agent = self.act("agent.hire", name="Trip planner", title="Coordinator", face="calendar",
                         purpose="Prepare for field work.")
        for name in ("Company writer", "Research partner", "Trip planner"):
            p.locator(".roster-row").filter(has_text=name).click(modifiers=["Control"])
        for thread in self.items("thread"):
            if thread["target"] != self.agents["Linus"]:
                self.act("job.send", thread=thread["id"], prompt="/today")
        # The first page waits on review, releasing a slot. Queue one more
        # request in Linus's chat to make the local three-job ceiling visible.
        self.advance(first["id"], 1, ".conversation:first-child")
        assert any(j["agent"] == agent["id"] for j in self.items("job"))
        thread = next(t for t in self.items("thread") if t["target"] == self.agents["Linus"])
        self.act("job.send", thread=thread["id"], prompt="/today")
        expect(p.locator(".thinking").filter(has_text="Waiting for a local task")).to_have_count(1)
        expect(p.locator(".thinking").filter(has_text="Thinking")).to_have_count(3)
        self.shot("U-queue-local", "Three live chats, a queued task and an outstanding review")
        self.worker.tick()
        expect(p.locator(".thinking")).to_have_count(1)
        self.worker.tick()
        expect(p.locator(".thinking")).to_have_count(0)
        self.shot("U-queue-finished", "All four briefings finish while the page decision stays open")

    def notch_activity(self):
        p = self.p
        self.prior_day_agents()
        self.bar(True)
        self.chat("Linus")
        request = self.run("/page Visitor notes | Meet the guide at the station.")
        assert request["wait"] == "approval"
        self.navigate("canvas", ".ticket")
        p.keyboard.press("Alt+Space")
        expect(p.locator(".notch-row")).to_contain_text("Visitor notes")
        self.shot("U-notch-request", "The same decision on Canvas and in the activity strip")
        self.click("Dismiss", ".notch-row")
        expect(p.locator(".notch-content")).to_contain_text("Dismissed · 1")
        self.shot("U-notch-dismiss", "Dismissed here, still waiting on Canvas")
        self.click("Dismissed · 1", ".notch")
        self.shot("U-notch-restore", "Private restoration for this version of the request")
        self.click("Restore", ".notch")
        expect(p.locator(".notch-removed")).to_have_count(0)
        self.click("Review", ".notch")
        expect(p.locator(".conversation .request")).to_contain_text("Meet the guide")
        assert not self.items("artifact") and self.items("job")[-1] == request
        self.shot("U-notch-review", "Review opens the original request before a decision")
        self.click("No", ".conversation .request")
        expect(p.locator(".conversation .response").last).to_contain_text("Declined")
        assert not self.items("artifact")
        self.bar(False)

    def dock_activity(self):
        p = self.p
        self.prefs(dock=True, dots=True, transient=True, notch=True)
        p.set_viewport_size(MAC_BAR)
        self.navigate("canvas", ".agent-dock")
        self.click("Pin an agent")
        self.shot("U-dock-pick", "Pin menu with the remaining workspace agents")
        p.get_by_role("menuitem", name="Research partner").click()
        pin = p.get_by_role("button", name="Chat with Research partner")
        expect(pin).to_be_visible()
        writer = self.agents["Company writer"]
        thread = next(t for t in self.items("thread") if t["target"] == writer)
        key = self.act("job.send", thread=thread["id"],
                       prompt="/page Project notes | Bring a notebook to the north trail.")["id"]
        self.worker.tick()
        expect(p.locator(".statusbar")).to_contain_text("1 working")
        p.keyboard.press("Alt+Space")
        expect(p.locator(".notch-content")).to_contain_text("Company writer")
        self.shot("U-notch-run", "Live run in the activity strip and Canvas")
        self.worker.tick()
        expect(p.locator(".ticket")).to_contain_text("Company writer")
        expect(p.locator(".new-dot")).to_have_count(1)
        self.shot("U-dock-unread", "A temporary agent, unread indicator and a pending review")
        self.esc()
        temp = p.get_by_role("button", name="Chat with Company writer")
        temp.press("Shift+F10")
        self.shot("U-dock-keep", "Keyboard menu for a temporary agent")
        self.esc()
        temp.press("Enter")
        expect(p.locator(".new-dot")).to_have_count(0)
        self.shot("U-dock-reviewed", "Opening the floating chat clears the dot and leaves the decision pending")
        self.click("Conversation menu", ".float-chat")
        p.get_by_role("menuitem", name="Keep on the dock").click()
        expect(p.locator(".dock-face.temporary")).to_have_count(0)
        self.click("Close floating chat")
        temp.press("Alt+ArrowUp")
        expect(p.locator(".dock-face").nth(1)).to_have_accessible_name("Chat with Company writer")
        temp.press("Shift+F10")
        self.shot("U-dock-order", "Pinned agent moved one place with the keyboard, Linus stays first")
        self.esc()
        self.prefs(edge="Left", dockY=76, dockSize=120, discreet=True)
        expect(p.locator(".dock-assembly.left")).to_be_visible()
        p.keyboard.press("Alt+Space")
        expect(p.locator(".notch-content")).to_contain_text("Details are hidden")
        self.shot("U-notch-hidden", "Notch content hidden while the workspace remains visible")
        self.esc()
        temp.press("Enter")
        expect(p.locator(".float-chat")).to_be_visible()
        self.shot("U-dock-left", "Larger left dock, vertical position and chat clamped to the lower edge")
        self.click("No", ".float-chat")
        expect(p.locator(".float-chat .turn")).to_have_attribute("aria-label", "Company writer · denied")
        self.click("Close floating chat")
        self.prefs(edge="Right", hideDock=True, strip=True, discreet=False, dockY=50, dockSize=100)
        expect(p.locator(".dock-assembly.auto-hide.right")).to_be_visible()
        p.locator("#page").focus()
        self.shot("U-dock-strip", "A strip remains at the right edge when the dock hides")
        assert self.items("job")[-1]["id"] == key and not self.items("artifact")

    def floating(self):
        self.prefs(dock=True, notch=False, transient=False, dockY=52)
        self.navigate("artifacts", ".file-filter")
        self.click("Chat with Linus")
        self.run("Plan a room", surface=".float-chat")
        self.p.locator(".float-chat textarea").focus()
        self.shot("F", "Linus, 4 steps, numbered room questions and the dock")
        self.shot("F-detail", "Floating conversation and dock at the reference crop size",
                  clip={"x": 1107, "y": 172, "width": 621, "height": 785})
        self.p.locator(".float-chat .steps button").click()
        self.shot("F-steps", "Local run details expanded")
        self.click("Conversation menu", ".float-chat")
        self.shot("F-menu", "Open the same conversation in full or review room settings")
        self.esc()
        self.click("Close floating chat")
        self.prefs(dock=False, transient=True, dockY=50)

    def set_agent_dates(self, when):
        instant = int(when.timestamp() * 1000)
        with self.worker.store.connect(True) as db:
            db.execute("UPDATE entries SET created=?,updated=? WHERE kind='agent'", (instant, instant))

    def prior_day_agents(self):
        # Fixture dates distinguish the welcome from today's actual conversation.
        # Only the temporary agent creation dates change, never a run outcome.
        now = datetime.now(timezone.utc)
        self.set_agent_dates(now - timedelta(days=1))
        self.p.clock.set_fixed_time(now)

    def transition(self):
        self.prior_day_agents()
        self.chat()
        request = self.run("Please prepare a local draft containing only “The window is open. Bring a light jacket for the evening.” "
                           "Ask for my approval before creating it. Do not change any other files.", 0)
        self.shot("V-queued", "Persistent local work queue")
        self.advance(request["id"], 1)
        for tool, code in [("Browser", "open"), ("Browser", "closed"),
                           ("Browser", "reopened"), ("Computer", "computer"), ("Files", "files")]:
            self.click(tool, ".tool-rail")
            self.shot("V-" + code, "Runner active · " + code)
        finished = self.advance(request["id"], 1)
        assert finished["wait"] == "approval"
        self.shot("U-draft-approval", "Local draft awaiting a separate decision")

    def conversation(self):
        self.prior_day_agents()
        self.bar(True)
        self.chat()
        first = self.run("Please plan a text file called Visitor notes.txt containing only “Stop by the "
                         "information desk for a paper map and ask which paths are safe after the rain.” Ask me before saving.")
        second = self.run("Please create a new text file named Field.txt in my private Artifacts containing "
                          "only “The lake is green. The trail opens at noon. Meet at the south gate.” "
                          "Ask for my approval before writing it. Do not change any other file.")
        assert all(plan.get("filePlan") and not plan["proposal"] for plan in (first, second))
        self.shot("X-chat", "Two ordinary requests, each with a proposed local file")
        reply = self.run("Yes, if the name is free. Leave all existing files exactly as they are.", 1)
        self.shot("X-thinking", "Conditional reply, Thinking, queue composer and stop")
        self.advance(reply["id"], 1)
        assert not self.items("artifact")
        self.shot("X-followup", "Local tool explains the separate decision, no write")
        with self.p.expect_response(lambda res: res.url.endswith("/action/job.review-file")) as started:
            self.click("Review file", f'[data-job="{second["id"]}"]')
        assert started.value.json()["plan"] == second["id"]
        review = started.value.json()["id"]
        self.advance(review, 2)
        self.shot("U-approval", "Local approval card, reference outcome unknown")
        with self.p.expect_response(lambda res: res.url.endswith("/action/job.respond")):
            self.click("Save file")
        result = self.advance(review, 2)
        assert result["status"] == "completed"
        self.shot("U-result", "Durable artifact created after approval")
        self.p.locator(".turn").last.get_by_role("button", name="Receipt").click()
        self.shot("U-receipt", "Local receipt with steps and output link")
        self.click("Field.txt", "#dialog")
        self.p.locator("#dialog pre").first.wait_for()
        self.shot("U-preview", "Text preview opened from the receipt")
        self.esc()
        self.bar(False)

    def split_chats(self):
        self.act("room.save", name="Trip journal", agents=list(self.agents.values()))
        for name, face in [("Field notes", "clipboard"), ("Gear checklist", "badge"),
                           ("Route planner", "calendar"), ("Expense log", "calculator")]:
            self.act("agent.hire", name=name, title="Trip planning", face=face,
                     purpose="Help prepare the trail plan.")
        p = self.p
        self.chat("Linus")
        panes = p.locator(".conversation")
        panes.first.locator("textarea").fill("Prepare a trip checklist")
        for name in ["Company writer", "Research partner", "Trip journal", "Route planner",
                     "Gear checklist", "Field notes", "Expense log"]:
            p.locator(".roster-row").filter(has_text=name).click(modifiers=["Control"])
            if name == "Company writer":
                panes.last.locator("textarea").fill("Outline the weekend journal")
                self.shot("U-split", "Independent conversations with unsent drafts")
        expect(panes).to_have_count(8)
        self.shot("U-eight", "Eight open chats with keyboard and pointer controls")
        panes.first.get_by_role("button", name="Close pane").click()
        expect(panes.first.locator("textarea")).to_have_value("Outline the weekend journal")

    def agent_import(self):
        import io
        from zipfile import ZipFile, ZIP_DEFLATED

        p = self.p
        self.navigate("marketplace", ".market-toolbar")
        self.click("Import an agent")
        self.shot("U-import", "Local file, folder, paste, history and outside connection options")
        output = io.BytesIO()
        with ZipFile(output, "w", compression=ZIP_DEFLATED) as bundle:
            bundle.writestr("Trail/AGENTS.md",
                            "---\nname: Trail planner\ndescription: Write a short checklist for each walk.\n---\n"
                            "Read the destination notes.\nMake a list of places to stop.\n"
                            "Use https://example.invalid only as a sample address.")
            bundle.writestr("Trail/references/Gear.md", "Carry water, a jacket and a map.")
            bundle.writestr("Trail/skills/Journal/SKILL.md", "# Journal\nSummarize yesterday’s walk.")
            bundle.writestr("Trail/notes.py", "# Excluded")
        p.locator('#dialog [name="source"]').set_input_files({
            "name": "trail.zip", "mimeType": "application/zip", "buffer": output.getvalue()})
        expect(p.locator("dialog")).to_contain_text("Review these lines")
        p.get_by_role("checkbox", name="Gear.md").check()
        p.get_by_role("checkbox", name="I’ve read this page").check()
        self.shot("U-import-review", "Review marked lines and choose optional private material")
        self.click("Bring it over")
        self.shot("U-import-hire", "Imported agent before local confirmation")
        self.click("Hire", "#dialog")
        expect(p.locator("#dialog")).to_contain_text("Import summary")
        self.shot("U-import-summary", "Private import summary with page and agent links")
        self.click("How it works")
        self.click("Share a copy")
        self.shot("U-copy", "Review the portable text fields before downloading a copy")

    def decisions(self):
        p = self.p
        self.chat("Company writer")
        body = "\n".join(f"Checkpoint {i} · Record the condition of the trail." for i in range(1, 43))
        self.run("/page Route checklist | " + body)
        self.shot("U-show-all", "A long local proposal requires opening the full text")
        self.click("Show all")
        expect(p.locator('#dialog [data-cmd="approve"]')).to_be_disabled()
        self.shot("U-read-to-end", "Full review with Save disabled until the end")
        self.click("Close", "#dialog")
        self.click("More options for this request")
        p.get_by_role("menuitem", name="Tell the agent what to do instead").click()
        p.locator(".new-request input").fill("/page Route checklist | Check the first bridge.")
        self.shot("U-alternative", "A new instruction, still unsent")
        self.click("Cancel", ".new-request")
        with p.expect_response(lambda res: res.url.endswith("/action/job.respond")):
            self.click("No", ".request")
        item = self.act("schedule.save", name="Morning journal", agent=self.agents["Linus"],
                        prompt="/page Journal")
        self.act("schedule.run", id=item["id"], version=item["version"])
        self.worker.tick()
        self.worker.tick()
        self.navigate("canvas", ".canvas-body")
        ticket = p.locator('[data-widget="Needs you"] .ticket')
        ticket.click()
        self.shot("U-schedule-question", "Scheduled question opened in place on Canvas")
        self.click("Answer", "#dialog")
        p.locator('#dialog [name="text"]').fill("The lake trail reopens at noon.")
        with p.expect_response(lambda res: res.url.endswith("/action/job.respond")):
            p.locator('#dialog [type="submit"]').click()
        self.worker.tick()
        self.worker.tick()
        expect(ticket).to_contain_text("Save Journal?")
        ticket.click()
        self.shot("U-schedule-review", "Schedule decision with an expiry date")
        self.click("Close", "#dialog")
        p.locator('[data-widget="Schedules"] .ticket').click()
        self.shot("U-schedule-card", "Same question answered and write pending on the schedule")

    def agent_browser(self):
        p = self.p
        origin = self.website.origin
        self.website.routes["/members"] = (403, "text/plain", "No access")
        agent = next(a for a in self.items("agent") if a["name"] == "Research partner")
        self.act("agent.change", id=agent["id"], version=agent["version"],
                 changes={"tools": [*agent["tools"], "Browser"], "permission": "Read only"})
        self.chat()

        def step(key, predicate):
            deadline = time.monotonic() + 9
            while time.monotonic() < deadline:
                self.worker.tick()
                job = next(j for j in self.items("job") if j["id"] == key)
                if predicate(job):
                    return
                p.wait_for_timeout(60)
            raise AssertionError("Browser did not reach the requested state")

        self.click("Add to message")
        p.get_by_role("menuitem", name="Read public pages…").click()
        p.locator("dialog [name=addresses]").fill(origin+"/\n"+origin+"/page")
        p.locator("dialog [name=phrase]").fill("trail")
        self.shot("U-browse-form", "Choose public pages and search within the text locally")
        p.locator("dialog [type=submit]").click()
        composer = p.locator(".conversation .composer textarea")
        expect(composer).to_have_value("/browse "+origin+"/ "+origin+"/page | trail")
        with p.expect_response(lambda r: r.url.endswith("/action/job.send")) as result:
            composer.press("Enter")
        key = result.value.json()["id"]
        self.advance(key, 2)
        self.click("Open Browser")
        step(key, lambda j: len(j["browser"]["pages"]) == 1)
        expect(p.locator(".browser-working")).to_contain_text("Field guide")
        self.shot("U-browse-live", "Public reading in progress with one page read")
        self.click("Take over", ".browser-control")
        expect(p.locator(".address input")).to_be_focused()
        self.shot("U-browse-take", "The same handoff in chat and the Browser panel")
        p.locator(".address input").fill(origin+"/fern")
        p.locator(".address input").press("Enter")
        expect(p.locator(".web-reader")).to_contain_text("grove")
        self.shot("U-browse-control", "Read a different page while the agent waits")
        self.click("Continue here")
        self.shot("U-browse-replace", "Confirm the page replacement before returning control")
        p.locator("dialog [type=submit]").click()
        expect(p.locator(".browser-control")).to_contain_text("using the browser")
        step(key, lambda j: j["status"] == "completed")
        expect(p.locator(".response")).to_contain_text("Read 2 of 2")
        self.click("Receipt", ".conversation")
        self.shot("U-browse-receipt", "Receipt with addresses, timing and the change of page")
        self.esc()
        self.click("Close panel")
        blocked = self.run("/browse "+origin+"/members "+origin+"/lake")
        step(blocked["id"], lambda j: j["status"] == "waiting")
        expect(p.locator(".browser-request")).to_contain_text("HTTP 403")
        self.shot("U-browse-refusal", "A real HTTP refusal while the panel is closed")
        self.click("Go on without")
        expect(p.locator(".browser-request")).to_have_count(0)
        step(blocked["id"], lambda j: j["status"] == "completed")
        expect(p.locator(".response").last).to_contain_text("Left out")
        self.shot("U-browse-partial", "Completed with an explicit omission and the remaining public page")

    def web_sources(self):
        p = self.p
        self.chat()
        self.click("Browser")
        field = p.get_by_label("Website address")
        field.fill(self.website.origin + "/page")
        field.press("Enter")
        expect(p.locator(".web-reader")).to_contain_text("Thursday")
        self.click("Settings")
        self.click("Privacy", ".settings-menu")
        self.shot("U-browser-data", "One isolated text history, only the host is listed")
        self.click("Clear history", ".setting-row:has-text('Research partner')")
        self.shot("U-browser-clear", "Clear only one browser and retain saved sources")
        self.click("Clear", "dialog")
        expect(p.locator(".settings-page")).not_to_contain_text("127.0.0.1")
        self.navigate("brain/sources", ".brain-upkeep")
        self.click("Add a source")
        p.locator("[data-key='||Webpage']").click()
        self.click("The whole site")
        p.locator("#dialog [name=url]").fill(self.website.origin)
        p.locator("#dialog details summary").click()
        p.locator("#dialog [name=title]").fill("Trail guide")
        p.locator("#dialog [name=cadence]").select_option("Weekly")
        self.shot("U-site-form", "The whole site, a weekly check and a synthetic loopback address")
        self.click("Add website")
        self.click("Pause", ".site-reader")
        expect(p.locator(".site-reader [role=status]")).to_have_text("Paused")
        self.shot("U-site-pause", "Reading is paused with no page saved yet")
        self.click("Resume", ".site-reader")
        expect(p.locator(".site-reader [role=status]")).to_have_text("Queued")
        from app.store import now
        stamp = now()
        progress = False
        for i in range(40):
            self.worker.tick(stamp + i * 2500)
            pending = self.worker.websites.pending
            if pending:
                pending[1].exception(timeout=4)
            if not progress and self.items("source"):
                progress = True
                expect(p.locator(".site-reader")).to_contain_text("Field guide")
                self.shot("U-site-progress", "The first source and discovered pages in the queue")
            if self.items("website")[0]["status"] == "partial":
                break
        expect(p.locator(".site-reader [role=status]")).to_have_text("Check finished with limits")
        self.shot("U-site-report", "Page results, access exclusions, server failures and individual reviews")
        self.click("Fern path", ".site-reader")
        self.shot("U-site-source", "Page address, audience and parent website")
        self.esc()
        self.click("Change frequency")
        self.shot("U-site-frequency", "Choose a recurring check or return to manual reads")
        self.esc()
        self.click("Disconnect", ".site-reader")
        self.shot("U-site-disconnect", "Stop checks while keeping individual sources")

    def page_chat(self):
        self.chat("Company writer")
        body = ("# October board brief\n\n## Team\n\nFour people joined the studio. Onboarding runs on Fridays."
                "\n\n## Revenue\n\nOrders grew 12%. Renewals held steady."
                "\n\n\x60\x60\x60chart\nRenewals | 84\nNew customers | 32\n\x60\x60\x60"
                "\n\n## Next steps\n\n1. Review pricing.\n2. Book the board meeting.")
        p = self.p
        first = self.run("/page Board brief | " + body)
        if p.locator('.conversation [data-cmd=show-request]:visible').count():
            self.click("Show all", ".conversation")
            p.locator("#dialog pre").press("End")
        with p.expect_response(lambda res: res.url.endswith("/action/job.respond")):
            self.click("Save page")
        self.advance(first["id"], 2)
        self.click("Board brief", ".conversation .result-links")
        self.shot("U-page-open", "An authored board brief with a local chart and its originating conversation")
        self.click("Page chat", "#dialog")
        p.wait_for_selector(".page-paper")
        self.shot("U-page-chat", "Page and private discussion with the maker and original request")
        self.click("Edit with Company writer")
        self.shot("U-page-tools", "Available local edits and disconnected rewrite")
        self.esc()
        edit = self.run("Shorter, and put revenue first", surface=".page-discussion")
        self.shot("U-page-review", "Review the proposed revision beside the page")
        if p.locator('.page-discussion [data-cmd=show-request]:visible').count():
            self.click("Show all", ".page-discussion")
            p.locator("#dialog pre").press("End")
            self.shot("U-page-full", "Read the full proposed replacement before saving")
        with p.expect_response(lambda res: res.url.endswith("/action/job.respond")):
            self.click("Update page")
        self.advance(edit["id"], 2, ".page-discussion")
        expect(p.locator(".page-paper h3").first).to_have_text("Revenue")
        self.shot("U-page-revised", "A new revision on the original page with editor attribution and Undo")
        self.click("Earlier versions")
        p.locator("#dialog .revision summary").first.click()
        self.shot("U-page-history", "The earlier board brief remains available to restore")
        self.esc()
        self.click("Undo")
        self.shot("U-page-undo", "Review the restore and retain the edit in history")
        self.click("Undo edit", "#dialog")
        expect(p.locator(".page-paper h3").first).to_have_text("Team")
        self.click("Just me")
        p.get_by_role("menuitem", name="Everyone in the workspace").click()
        self.shot("U-page-share", "Review workspace access without sharing the chat")

    def note_chat(self):
        self.act("brain.add", title="Venue", text="The Cedar Fair is in the south hall.")
        self.prefs(dock=True, notch=False, transient=False, dockY=52)
        self.navigate("artifacts", ".file-filter")
        self.click("Chat with Linus")
        self.run("/search Cedar", surface=".float-chat")
        edit = self.run("That's wrong, it's the east hall.", surface=".float-chat")
        self.shot("U-note-float", "Linus checks a correction against one cited note in the floating chat")
        self.prefs(dock=False)
        self.chat("Linus")
        self.click("Edit", ".conversation .request")
        self.p.locator("#dialog [name=text]").fill("The Cedar Fair moved to the east hall.")
        self.shot("U-note-replacement", "Edit a full replacement without changing which record will be saved")
        self.click("Save edits", "#dialog")
        expect(self.p.locator(".conversation .request")).to_contain_text("moved to the east hall")
        self.shot("U-note-proposal", "A versioned replacement waits for approval in the same chat")
        with self.p.expect_response(lambda res: res.url.endswith("/action/job.respond")):
            self.click("Update note", ".conversation")
        self.advance(edit["id"], 2)
        self.run("Forget Venue")
        self.shot("U-note-removal", "An independent request to forget the new revision")
        self.click("Forget…", ".conversation")
        self.shot("U-note-confirm", "Separate permanent deletion decision with the option to keep the note")

    def corrections(self):
        self.act("brain.add", title="Book fair", text="Cedar Books gets 15% off.")
        self.navigate("brain/customers",".accounts")
        self.click("Add account information")
        p = self.p
        for key, value in (("title", "Cedar Books"), ("description", "Annual"), ("text", "$600")):
            p.locator("#dialog [name="+key+"]").fill(value)
        p.locator(".account-facts summary").click()
        p.locator("#dialog [name=discount]").fill("10")
        self.shot("U-account", "Local account fields with an explicit percentage")
        self.click("Add account", "#dialog")
        expect(p.locator(".accounts")).to_contain_text("Cedar Books")
        self.worker.tick()
        self.navigate("canvas", ".attention-tickets")
        self.shot("U-note-flag", "An older note with a single matching company and a different value")
        p.locator(".attention-tickets .ticket").click()
        self.shot("U-note-check", "Review original and proposed values with both record links")
        self.click("Update the note", "#dialog")
        expect(p.locator(".attention-tickets .ticket")).to_have_count(0)
        p.keyboard.press("Control+k")
        p.get_by_role("searchbox").fill("Book fair")
        p.locator("#dialog [data-cmd=knowledge]").click()
        self.shot("U-note-updated", "Corrected text comes from the saved note")
        self.click("Earlier versions")
        p.locator("#dialog .revision summary").first.click()
        self.shot("U-note-history", "The original text and Restore this version")

    def review(self):
        p = self.p
        self.act("brain.add", area="People", slot="Partners", title="Avery",
                 text="Trail workshop coordinator", sourceType="Imported", scope="workspace")
        self.navigate("brain", ".review-line")
        self.shot("U-overview-review", "The overview links to pending knowledge")
        self.click("Review", ".review-line")
        self.shot("U-review-person", "A proposed contact awaiting explicit review")
        self.click("Keep it", ".review-card")
        self.navigate("brain/people", ".brain-directory .knowledge-line")
        p.locator(".brain-directory .knowledge-line").click()
        self.shot("U-contact", "An approved company contact and its source")
        self.click("Forget", "#dialog")
        self.shot("U-forget", "Confirmation before removing a company contact")
        self.esc()
        self.navigate("brain/business", ".brain-slot")
        self.click("Add it")
        self.click("Document", "#dialog")
        p.locator("#dialog [data-type=Document] input").set_input_files({
            "name": "Workshop.pdf", "mimeType": "application/pdf", "buffer": b"No readable document here."
        })
        p.locator("#dialog [type=submit]").click()
        self.click("Retry", ".review-card")
        expect(p.locator(".review-card")).to_contain_text("1 retry")
        self.shot("U-unreadable", "Retry found no readable document text, so Keep it stays disabled")

    def schedules(self):
        p = self.p
        self.chat()
        box = p.locator(".conversation .composer textarea")
        box.fill("Every Monday at 8, /search trail")
        box.press("Enter")
        p.locator("#dialog [name=name]").fill("Trail bulletin")
        self.shot("U-when", "A weekly request parsed in chat and waiting for confirmation")
        self.click("Create schedule")
        expect(box).to_have_value("")
        self.click("Schedules", ".tool-rail")
        rail = p.locator(".schedule-row")
        expect(rail).to_contain_text("Mon · 08:00")
        self.shot("U-schedule-row", "Personal schedule switch and weekday in the rail")
        rail.locator('[data-cmd="schedule"]').click()
        self.click("Change", "#dialog")
        expect(box).to_have_value("Change the schedule “Trail bulletin” to ")
        box.press("End")
        p.keyboard.insert_text("every weekday at 9, /today")
        box.press("Enter")
        expect(p.locator(".schedule-delta")).to_contain_text("Before and after")
        self.shot("U-before-after", "Changes from chat shown before saving")
        self.click("Save", "#dialog")
        expect(box).to_have_value("")
        schedule = self.items("schedule")[0]
        # Advance the dispatcher through four missed weekday occurrences.
        from app.schedules import upcoming
        due = schedule["next"]
        for _ in range(4):
            due = upcoming(schedule, due)
        self.worker.tick(due)
        self.worker.tick(due + 100)
        self.navigate("canvas", ".dash-grid")
        p.locator('[data-widget="Schedules"] .ticket').click()
        expect(p.locator("#dialog .skip-group")).to_contain_text("4 times")
        self.shot("U-skipped", "Latest eligible run and grouped gaps after an absence")
        p.locator("#dialog .skip-group").click()
        expect(p.locator("#dialog .gap-list .line")).to_have_count(4)
        self.shot("U-gaps", "Actual skipped times and the reason for the gap")
        self.click("Back to schedule")
        p.get_by_role("switch", name="Share with workspace members").click()
        self.shot("U-share-schedule", "Sharing preview before expanding the audience")

    def companion(self):
        """Capture a real auxiliary window rather than compositing two screenshots."""
        parent = self.p
        self.prefs(dock=True, transient=False)
        guide = self.act("agent.hire", name="Trail guide", purpose="Look up trail reports.")
        self.act("settings", group="member", values={"pins": [guide["id"]]})
        self.act("brain.add", text="Cedar Loop opens on Friday. Bring water.", title="Cedar notice")
        self.navigate("canvas", ".dash-grid")
        self.click("Chat with Trail guide")
        self.run("/search Cedar", surface=".float-chat")
        self.click("Conversation menu", ".float-chat")
        # Chromium stalls Document PiP requests with fetch interception. All
        # resources still come from the same local origin. Observe them here.
        self.context.unroute_all()
        self.context.on("request", lambda req: self.errors.append("Non-local request")
                        if not req.url.startswith(self.server.url) else None)
        with self.context.expect_page() as opening:
            parent.get_by_role("menuitem", name="Above other apps").click()
        self.p = opening.value
        self.p.set_viewport_size({"width": 456, "height": 560})
        expect(self.p.locator(".float-chat .response")).to_contain_text("Cedar Loop")
        self.shot("U-window", "Pinned agent in a separate Chromium Picture-in-Picture window")
        with self.p.expect_event("close"):
            self.click("Close floating chat")
        self.p = parent
        self.prefs(dock=False, transient=True)

    def workflows(self):
        """Document local decisions beyond the end of the supplied chat clip."""
        agent = self.agents
        room = self.act("room.save", name="Trail journal", goal="Check trail reports",
                        agents=[agent["Linus"], agent["Research partner"], agent["Company writer"]])
        self.act("brain.add", area="Business", text="The Ridge trail opens on Friday. Bring extra water.",
                 title="Ridge trail notes", scope="room", room=room["id"])
        self.navigate("agents/" + room["id"], ".conversation")
        p = self.p
        self.click("Workflows")
        self.click("Set up")
        p.select_option("dialog [name=reviewer]", agent["Company writer"])
        p.select_option("dialog [name=delivery]", "Review a page")
        p.select_option("dialog [name=parallel]", "2")
        self.shot("U-workflow", "Local workflow setup with two parallel cards and a second reviewer")
        self.click("Review changes")
        expect(p.locator("dialog")).to_contain_text("Yes, start")
        self.shot("U-proposal", "Room owner reviews the workflow before any work starts")
        self.click("Yes, start")
        expect(p.locator("dialog")).to_contain_text("Prepare request")
        self.esc()
        job = self.run("/work Ridge trail\nWater", 4)
        expect(p.locator(".work-cards")).to_contain_text("Work · running")
        self.shot("U-cards", "Two tasks assigned by the lead, both running")
        result = self.advance(job["id"], 7)
        assert result["wait"] == "approval"
        self.shot("U-review", "Combined report and a separate page approval")
        p.locator(".work-cards button").last.click()
        expect(p.locator("dialog")).to_contain_text("Verbatim check")
        self.shot("U-check", "Reviewer receipt with the scope of its check and a citation")
        self.esc()
        show = p.locator('.turn [data-cmd="show-request"]')
        if show.is_visible():
            show.click()
            p.locator('#dialog .request pre').press("End")
            expect(p.locator('#dialog [data-cmd="approve"]')).to_be_enabled()
        with p.expect_response(lambda res: res.url.endswith("/action/job.respond")):
            self.click("Save page")
        result = self.advance(job["id"], 2)
        assert result["status"] == "completed"
        p.locator(".turn").last.locator(".document-chip").first.click()
        expect(p.locator("dialog")).to_contain_text("Ridge")
        self.shot("U-report", "Saved page opened from its job")
        self.esc()
        job = self.run("/draft Trail report | The trail is open.")
        assert job["wait"] == "approval"
        self.click("No", ".request")
        expect(p.locator(".turn").last).to_contain_text("Tell the room why")
        self.shot("U-denied", "Declined draft, retry and feedback choices")
        self.click("Tell the room why")
        p.locator("dialog textarea").fill("Include the opening date in each report.")
        self.click("Save to room memory")
        expect(p.locator(".turn").last).to_contain_text("Room feedback")
        self.click("Status")
        expect(p.locator("dialog")).to_contain_text("Include the opening date")
        self.shot("U-feedback", "Room status with a private room’s saved feedback")
        self.esc()


SCENES = ("reference", "catalogs", "first_task", "creation", "room_roster", "composer", "room_tasks", "room_requests", "statements", "collections", "meeting", "panels", "loading", "agent_settings", "settings", "profile", "sessions",
          "floating", "dock_activity", "notch_activity", "transition", "conversation", "workflows", "companion", "decisions", "agent_import", "split_chats", "shared_brain", "local_tools", "email_drafts", "exports", "account_removal", "queue", "attention", "todos", "schedules", "review", "corrections", "note_chat", "page_chat", "web_sources", "agent_browser", "onboarding", "find_agents", "documents", "text_reader", "folders", "folder_output")


def index(captures):
    rows = [
        "# Examples in Git",
        "",
        "These are screenshots of this build running on Linux Chromium with synthetic data. "
        "The [observation ledger](REFERENCE.md) describes the original Mac captures. "
        "The evidence column identifies the source state. Timestamps link to local comparison results. "
        "Local only means the exact state or interaction was never seen. Each feature links to its "
        "route, dependencies, test notes and limitations.",
        "",
        "The browser uses 1728 × 1084 at 2×, or 1728 × 1117 with a 33-point in-window activity area. "
        "Public images contain one pixel per logical point. "
        "F-detail uses the 621 × 785 logical crop. U-window shows a 456 × 560 auxiliary window. "
        "No original screenshots, "
        "recordings, account information, provider inventory or unrelated desktop content are included.",
        "",
        "Regenerate from a temporary database with `python3 -m tools.gallery`. "
        "This exercises the same worker used by the application. It advances one transaction at a "
        "time for short-lived states. The date, time, sample prompts, empty services, agent "
        "configuration and local controls differ from the reference. No credentials are needed.",
        "",
        "[Chat](examples/H.png) · [Browser](examples/B.png) · [Canvas](examples/C.png) · "
        "[Appearance](examples/S.png) · [Floating Linus](examples/F-detail.png) · "
        "[Thinking](examples/X-thinking.png)",
        "",
        "Watch the [right rail switch panels](motion/rail.webp) or "
        "[open, use and reopen a floating chat](motion/floating.webp). "
        "See the [motion checks](COMPARISONS.md#motion-and-dimensions) for timing and limits.",
        "",
        "![Floating Linus with a local room checklist](examples/F-detail.png)",
        "",
        "| Key | Local example | Evidence | Feature |",
        "| --- | --- | --- | --- |",
    ]
    rows += [row(key, caption) for key, caption in captures]
    (EXAMPLES.parent / "EXAMPLES.md").write_text("\n".join(rows) + "\n")
    readme = ROOT / "README.md"
    readme.write_text(re.sub(r"\[\d+ example screenshots\]", f"[{len(captures)} example screenshots]", readme.read_text()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenes", nargs="*", help="Optional selection from " + ", ".join(SCENES))
    parser.add_argument("--native", type=Path, help="Optional directory outside Git for 2x screenshots")
    parser.add_argument("--private-only", action="store_true", help="Leave all tracked examples unchanged")
    args = parser.parse_args()
    if args.private_only and not args.native:
        parser.error("--private-only needs --native")
    if args.native:
        if args.native.resolve().is_relative_to(ROOT):
            parser.error("--native must be outside the repository")
        args.native.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not set(args.scenes) <= set(SCENES):
        parser.error("Use --help to list available scenes")
    if not args.private_only:
        EXAMPLES.mkdir(parents=True, exist_ok=True)
    captures = {}
    previous = EXAMPLES.parent / "EXAMPLES.md"
    if not args.private_only and args.scenes and previous.exists():
        captures.update(re.findall(r"^\| ([A-Za-z0-9-]+) \| \[(.+?)\]\(examples/", previous.read_text(), re.M))
    # Never carry workflow, clock, search or scroll history across groups.
    # A selected group must have the same preconditions as a full run.
    for method in args.scenes or SCENES:
        with ExitStack() as stack:
            # Synthetic names exercise the list and filter without touching a
            # model server. No jobs or availability checks run in this scene.
            names = ("sample-brief-1.2", "sample-report-draft:4k", "sample-meeting-summary:12k",
                     "sample-newsletter-collection:8k", "sample-short-stories:18k", "sample-quick-notes",
                     "sample-calendar-events", "sample-light-edit", "sample-forecast",
                     "sample-cedar:16k", "sample-cedar:4k", "sample-cedar:8k", "sample-review/cedar:32k")
            website = site(stack) if method in ("web_sources", "agent_browser") else None
            if website:
                guide(website)
            studio = Studio(stack, args.native, not args.private_only, website=website,
                            new=method in ("onboarding", "find_agents", "first_task"),
                            folder="save" if method == "folder_output" else method == "folders",
                            models=names if method == "agent_settings" else (),
                            directory=stack.enter_context(service()) if method == "local_tools" else None)
            getattr(studio, method)()
            if studio.errors:
                raise RuntimeError(studio.errors)
            captures.update(studio.captures)
    if not args.private_only:
        index(captures.items())


if __name__ == "__main__":
    main()
