"""Same-origin web application. The trusted local process chooses the identity."""

import re
from contextlib import asynccontextmanager
from urllib.parse import quote

from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, ValidationError

from . import (account_removal, agent_imports, agents, attention, brain, discovery, exports, first_run, folder_io, folder_sync, folders,
               library, local_sessions, local_tools, mail, model_status, notch, note_checks, org, outside, previews, queueing, read_markers, rooms,
               schedule_log, schedules, settings, shared_brain, storage, todos, tool_protocol, transcription, updates, web, workspaces)
from .actions import Edit, Input, execute
from .catalog import CATALOG
from .extract import inspect
from .store import Context, Database, ROOT, now, require, valid
from .worker import Worker

STATIC = ROOT.parent / "web"


class Confirmations(Input):
    requests: list[str] = Field(max_length=100)


class ExportRequest(Input):
    previous: str = Field("", max_length=32)


class NewWorkspace(Input):
    name: str = Field(min_length=1, max_length=80)


class Answer(Input):
    accept: bool


class Browse(Input):
    url: str = Field(min_length=1, max_length=2048)
    agent: str
    room: str = ""


class Upload(library.Audience):
    purpose: str = "library"
    folder: str = Field("", max_length=160)
    area: str = "Business"
    slot: str = Field("", max_length=100)
    title: str = Field("", max_length=180)
    text: str = Field("", max_length=2000)
    description: str = Field("", max_length=1200)


def configuration(models=(), sites=(), agent_origins=(), tool_urls=(), brain_folders=(), save_folders=()):
    roots = folder_io.locations(brain_folders)
    valid(set(save_folders) <= roots.keys(), "A save destination must name a configured Brain folder.")
    return dict(models=["Local tools"] + [f"Ollama · {m}" for m in dict.fromkeys(models) if m],
                folders=roots, save_folders=sorted(set(save_folders)),
                tool_urls=[tool_protocol.endpoint(url) for url in tool_urls],
                sites=[web.validate_address(url) for url in sites],
                agents=[web.validate_address(url) for url in agent_origins])


def snapshot(ctx):
    entries = ctx.all()
    queueing.describe(ctx, entries)
    for index, item in enumerate(entries):
        if item["kind"] == "artifact":
            item.pop("text")
            entries[index] = library.present(ctx, item)
        if item["kind"] == "source":
            item.pop("original")
        if item["kind"] == "schedule":
            entries[index] = schedules.present(ctx, item)
        if item["kind"] == "folder":
            entries[index] = folders.present(item)
        if item["kind"] == "toolServer":
            item["available"] = (ctx.actor == ctx.config.get("tool_user")
                                 and item["url"] in ctx.config.get("tool_urls", ()))
        if item["kind"] == "todo":
            item["available"] = todos.current(ctx, item)
        if item["kind"] == "job":
            item.pop("claim", None)
    members = ctx.many("SELECT m.address,m.role,m.manager,a.name,json_extract(a.prefs,'$.title') AS title "
                       "FROM members m JOIN accounts a ON a.address=m.address WHERE m.workspace=? "
                       "ORDER BY m.rowid", ctx.wid)
    invitations = ctx.many("SELECT address,role,created,inviter FROM invitations WHERE workspace=?",
                           ctx.wid) if ctx.admin else []
    user = ctx.one("SELECT revision FROM accounts WHERE address=?", ctx.actor)
    entries.extend(note_checks.notices(ctx, entries))
    return dict(id=ctx.wid, name=ctx.name, revision=ctx.revision, userRevision=user["revision"],
                role=ctx.role, admin=ctx.admin, inbox=attention.summary(ctx, entries),
                notch=notch.visible(ctx, entries),
                actor=ctx.actor, entries=entries, members=members, invitations=invitations,
                member=settings.MemberPrefs(**ctx.prefs).model_dump(), personal=settings.personal(ctx),
                workspace=settings.WorkspaceOptions(**ctx.options).model_dump())


def binary_response(request, item, name, mime, raw, inline):
    if inline and mime.startswith(("image/", "audio/", "video/")):
        mode = "inline"
    else:
        mode = "attachment"
    headers = {"Content-Disposition": f"{mode}; filename*=UTF-8''{quote(name, safe='')}",
               "Accept-Ranges": "bytes"}
    size, status = len(raw), 200
    value = request.headers.get("range")
    if value:
        match = re.fullmatch(r"bytes=(\d{0,12})-(\d{0,12})", value)
        if not match or not any(match.groups()):
            return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
        start, end = match.groups()
        first = int(start) if start else max(0, size - int(end))
        last = min(size - 1, int(end)) if start and end else size - 1
        if first > last:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
        headers["Content-Range"] = f"bytes {first}-{last}/{size}"
        raw, status = raw[first:last + 1], 206
    return Response(raw, status_code=status, media_type=mime, headers=headers)


def app_for(path, actor="local@example.invalid", *, config=None, background=True, port=0):
    store = Database(path)
    actor = workspaces.address(actor)
    config = {**configuration(), **(config or {}), "tool_user": actor, "folder_user": actor, "site_user": actor}
    with store.connect(True) as db:
        workspaces.introduce(db, actor)
        instance = db.execute("SELECT instance FROM accounts WHERE address=?", (actor,)).fetchone()[0]
        store.identity = (actor, instance)
        client = local_sessions.start(db, actor, port)
        store.client_id = client["id"]
    worker = Worker(store, config)
    monitor = folder_sync.Monitor(store, config)

    @asynccontextmanager
    async def lifespan(_):
        if background:
            worker.start()
            monitor.start()
        try:
            yield
        finally:
            monitor.close()
            worker.close()
            local_sessions.stop(store)

    app = FastAPI(title="Agently local", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.store = store
    app.state.worker = worker

    @app.middleware("http")
    async def local_only(request, call_next):
        host = request.headers.get("host", "")
        origin = request.headers.get("origin")
        if (not re.fullmatch(r"(localhost|127\.0\.0\.1)(:\d{1,5})?", host)
                or origin and origin != "http://" + host
                or request.headers.get("sec-fetch-site") in ("cross-site", "same-site")):
            return JSONResponse({"detail": "Use the local app window."}, status_code=403)
        if request.headers.get("x-account-instance", instance) != instance:
            return JSONResponse({"detail": "The local account changed. This session has ended."}, status_code=410)
        if request.headers.get("x-session-epoch", str(client["epoch"])) != str(client["epoch"]):
            return JSONResponse({"detail": "This session has ended."}, status_code=410,
                                headers={"X-Session-Ended": "signed-out"})
        if request.method not in ("GET", "HEAD"):
            if request.headers.get("x-agently") != "local":
                return JSONResponse({"detail": "Open the app to make changes."}, status_code=403)
            limit = 52_000_000 if request.url.path.endswith("/upload") else 2_000_000
            size = request.headers.get("content-length", "")
            if not size.isdigit() or len(size) > 10 or int(size) > limit:
                return JSONResponse({"detail": "Request is missing a valid size or is too large."}, status_code=413)
        response = await call_next(request)
        response.headers.update({
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer", "Cross-Origin-Resource-Policy": "same-origin",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
                                       "style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; "
                                       "base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
        })
        return response

    @app.exception_handler(RequestValidationError)
    @app.exception_handler(ValidationError)
    async def malformed(request, error):
        return JSONResponse({"detail": "Check the required fields and try again."}, status_code=422)

    def context(db, wid):
        return Context(db, wid, actor, config)

    @app.get("/api/session")
    def session():
        local_sessions.touch(store, client)
        with store.connect(False) as db:
            result = workspaces.session(db, actor)
            result["local"] = client
            result["capabilities"] = {k: config[k] for k in ("models", "sites")}
            result["capabilities"]["saveFolders"] = config.get("save_folders", [])
            result["capabilities"]["folders"] = sorted(config.get("folders", {}))
            result["capabilities"]["localTools"] = bool(config.get("tool_urls"))
            result["archive"] = exports.status(db, actor)
            return result

    @app.get("/api/account/sessions")
    def sessions():
        with store.connect(False) as db:
            return local_sessions.listing(db, actor, client["id"])

    @app.post("/api/account/sign-out")
    def sign_out(p: local_sessions.End):
        with store.connect(True) as db:
            return local_sessions.end(db, actor, client["id"], p)

    @app.get("/api/account/removal")
    def deletion_preview():
        with store.connect(False) as db:
            return account_removal.preview(db, actor)

    @app.post("/api/account/removal")
    def delete_account(confirmation: account_removal.Confirmation):
        with store.connect(True) as db:
            return account_removal.remove(db, actor, confirmation)

    @app.get("/api/models")
    def models():
        with store.connect(False):
            pass
        return model_status.check(config["models"])

    @app.get("/api/catalog")
    def catalog():
        with store.connect(False):
            return CATALOG

    @app.post("/api/workspaces")
    def create(p: NewWorkspace):
        with store.connect(True) as db:
            return dict(id=workspaces.create_workspace(db, actor, p.name))

    @app.post("/api/invitations/{wid}")
    def invite(wid: str, p: Answer):
        with store.connect(True) as db:
            workspaces.answer_invite(db, actor, wid, p.accept)
            return dict(accepted=p.accept)

    @app.get("/api/w/{wid}")
    def state(wid: str):
        with store.connect(False) as db:
            return snapshot(context(db, wid))

    @app.get("/api/w/{wid}/storage")
    def storage_usage(wid: str):
        with store.connect(False) as db:
            return storage.measure(context(db, wid), store.path)

    @app.get("/api/w/{wid}/brain-client")
    def client_access(wid: str):
        """Preview the read surface without attaching a client or issuing a grant."""
        with store.connect(False) as db:
            ctx = context(db, wid)
            require(ctx.admin)
            return dict(revision=ctx.revision,
                        knowledge=[dict(id=item["id"], title=item["title"], type=source["type"])
                                   for item, source in shared_brain.approved(ctx)],
                        skills=[meta for meta, _ in shared_brain.active_skills(ctx)])

    @app.get("/api/w/{wid}/revision")
    def revision(wid: str):
        local_sessions.touch(store, client)
        with store.connect(False) as db:
            ctx = context(db, wid)
            user = ctx.one("SELECT revision FROM accounts WHERE address=?", actor)
            return dict(workspace=ctx.revision, user=user["revision"], archive=exports.status(db, actor),
                        listener=client["id"])

    @app.post("/api/w/{wid}/confirmations")
    def confirmations(wid: str, batch: Confirmations):
        """Reconcile an ambiguous response without resubmitting any message."""
        with store.connect(False) as db:
            ctx = context(db, wid)
            requested = set(batch.requests)
            valid(all(re.fullmatch(r"[a-zA-Z0-9-]{10,80}", key) for key in requested),
                  "Invalid request ID.")
            matched = []
            for key in requested:
                row = ctx.one("SELECT result FROM submissions WHERE workspace=? AND actor=? "
                              "AND request_id=?", wid, actor, key)
                if row:
                    job = ctx._load(row["result"])
                    if ctx.visible(job) and job["kind"] == "job" and job["owner"] == actor:
                        matched.append(key)
            return dict(accepted=matched)

    @app.post("/api/w/{wid}/action/{op}")
    def dispatch(wid: str, op: str, payload: dict, request: Request):
        with store.connect(True) as db:
            ctx = context(db, wid)
            nonce = request.headers.get("x-request-id")
            replay = {"job.send": "job", "tool.review": "job", "mail.prepare": "job", "agent.import": "agentImport",
                      "room.assign": "roomTask", "todo.create": "todo", "todo.delegate": "job", "todo.followup": "job"}.get(op)
            if replay and nonce:
                valid(re.fullmatch("[a-zA-Z0-9-]{10,80}", nonce), "Invalid request ID.")
                if replay != "job":
                    nonce = replay + "/" + nonce
                saved = ctx.one("SELECT result FROM submissions WHERE workspace=? AND actor=? AND request_id=?",
                                wid, actor, nonce)
                if saved:
                    return ctx.get(saved["result"], replay, own=True)
            result = execute(ctx, op, payload)
            if replay and nonce:
                ctx.db.execute("INSERT INTO submissions VALUES(?,?,?,?)", (wid, actor, nonce, result["id"]))
            return result

    @app.get("/api/w/{wid}/item/{key}")
    def item(wid: str, key: str):
        with store.connect(False) as db:
            ctx = context(db, wid)
            obj = ctx.get(key)
            if obj["kind"] == "schedule":
                return schedules.present(ctx, obj)
            if obj["kind"] == "folder":
                return folders.present(obj)
            if obj["kind"] == "artifact":
                return library.present(ctx, obj)
            obj.pop("claim", None)
            return obj

    @app.get("/api/w/{wid}/org")
    def org_history(wid: str):
        with store.connect(False) as db:
            return org.history(context(db, wid))

    @app.post("/api/w/{wid}/library-search")
    def search(wid: str, p: library.Query):
        with store.connect(False) as db:
            return library.matches(context(db, wid), p.query)

    @app.get("/api/w/{wid}/history/{key}")
    def history(wid: str, key: str):
        with store.connect(False) as db:
            return library.versions(context(db, wid), key)

    @app.post("/api/w/{wid}/upload")
    def upload(wid: str, file: UploadFile, metadata: str = Form("{}")):
        with store.connect(False) as db:
            context(db, wid)
        p = Upload.model_validate_json(metadata)
        valid(p.purpose in ("library", "chat", "brain"), "Choose a file destination.")
        data = file.file.read(50_000_001)
        name = file.filename or "File"
        details = inspect(name, data, p.purpose)
        with store.connect(True) as db:
            ctx = context(db, wid)
            artifact = library.store_upload(ctx, p, name, data, details)
            if p.purpose == "brain":
                knowledge = brain.add(ctx, brain.Add(**p.model_dump(exclude={"purpose"}),
                                                      sourceType="File", artifact=artifact["id"]))
                return dict(id=artifact["id"], knowledge=knowledge["id"])
            return dict(id=artifact["id"])

    @app.get("/api/w/{wid}/files/{key}")
    def download(wid: str, key: str, request: Request, fmt: str = "original", inline: bool = False):
        with store.connect(False) as db:
            ctx = context(db, wid)
            record = ctx.get(key, "artifact")
            name, mime, raw = library.export(ctx, record, fmt)
            return binary_response(request, record, name, mime, raw, inline)

    @app.post("/api/w/{wid}/folder-files")
    def folder_files(wid: str, p: folders.Label):
        with store.connect(False) as db:
            path = folder_io.location(context(db, wid), p.name)
        result = folder_io.scan(path).choices()
        with store.connect(False) as db:
            folder_io.location(context(db, wid), p.name)
        return result

    @app.post("/api/w/{wid}/read-text")
    def read_text(wid: str, p: transcription.Request):
        with store.connect(False) as db:
            kind, raw = transcription.original(context(db, wid), p)
        suggestion = transcription.suggest(kind, raw, p.index)
        with store.connect(False) as db:
            transcription.inputs(context(db, wid), p)
        return suggestion

    @app.get("/api/w/{wid}/preview/{key}")
    def document_preview(wid: str, key: str, version: int, index: int = 0):
        with store.connect(False) as db:
            ctx = context(db, wid)
            record = ctx.get(key, "artifact", version=version)
            valid(record["uploaded"], "Choose an uploaded document.")
            binary = ctx.one("SELECT content FROM binaries WHERE entry=?", key)
            valid(binary, "The original file is unavailable.")
        view = previews.preview(record, binary[0], index)
        # Rendering can outlive a workspace or room membership change.
        with store.connect(False) as db:
            context(db, wid).get(key, "artifact", version=version)
        return view

    @app.post("/api/w/{wid}/local-tools")
    def connect_tools(wid: str, p: local_tools.Connect):
        return local_tools.catalog(store, wid, actor, config, p)

    @app.post("/api/w/{wid}/local-tools/refresh")
    def refresh_tools(wid: str, p: Edit):
        return local_tools.catalog(store, wid, actor, config, p)

    @app.post("/api/w/{wid}/outside")
    def add_outside(wid: str, p: outside.Card):
        with store.connect(False) as db:
            context(db, wid)
        spec = outside.load_card(config, p)
        with store.connect(True) as db:
            ctx = context(db, wid)
            valid(not any(a["url"] == p.url for a in ctx.all("outside")), "Already connected.")
            return ctx.create("outside", spec)

    @app.post("/api/w/{wid}/outside/{key}")
    def ask_outside(wid: str, key: str, p: outside.Message):
        with store.connect(False) as db:
            agent = context(db, wid).get(key, "outside", own=True)
        result = outside.ask(config, agent, p)
        with store.connect(True) as db:
            ctx = context(db, wid)
            ctx.get(key, "outside", own=True, version=agent["version"])
            return ctx.create("outsideTurn", dict(agent=key, prompt=p.prompt, result=result))

    @app.post("/api/w/{wid}/read-page")
    def read(wid: str, p: Browse):
        def check_access():
            with store.connect(False) as db:
                ctx = context(db, wid)
                if p.room:
                    room = ctx.get(p.room, "room")
                    valid(room["lead"] == p.agent, "The room lead changed. Reopen the browser.")
                agents.available(ctx, p.agent)
        check_access()
        page = web.fetch(config, p.url)
        # Membership and the room lead may change while the page loads.
        check_access()
        return page

    @app.post("/api/w/{wid}/webpage")
    def website(wid: str, p: web.ImportPage):
        with store.connect(False) as db:
            ctx = context(db, wid)
            library.check_audience(ctx, p)
        result = web.fetch(config, p.url)
        with store.connect(True) as db:
            return web.webpage(context(db, wid), p, result)

    @app.post("/api/w/{wid}/refresh-page")
    def refresh_page(wid: str, p: Edit):
        with store.connect(False) as db:
            ctx = context(db, wid)
            entry = ctx.get(p.id, "source", own=True, version=p.version)
            target = updates.prepare(ctx, entry)
        result = web.fetch(config, target.url)
        with store.connect(True) as db:
            return updates.finish(context(db, wid), target, result, now())

    @app.post("/api/w/{wid}/audit")
    def audit(wid: str):
        with store.connect(False) as db:
            ctx = context(db, wid)
            require(ctx.admin)
            url = ctx.options.get("website")
            valid(url, "Choose your website in Workspace settings.")
        result = web.fetch(config, url)
        with store.connect(True) as db:
            return web.save_audit(context(db, wid), result)

    @app.get("/api/w/{wid}/schedules/{key}/gaps/{gap}")
    def missed_times(wid: str, key: str, gap: int, before: int = 0):
        valid(0 < gap < 2**63 and 0 <= before < 2**63, "Choose a valid group and time.")
        with store.connect(False) as db:
            return schedule_log.page(context(db, wid), key, gap, before)

    @app.get("/api/w/{wid}/schedules.ics")
    def calendar(wid: str):
        with store.connect(False) as db:
            return Response(schedules.calendar_export(context(db, wid)), media_type="text/calendar",
                            headers={"Content-Disposition": 'attachment; filename="schedules.ics"'})

    @app.get("/api/exports")
    def personal_export():
        with store.connect(False) as db:
            return exports.status(db, actor)

    @app.post("/api/exports")
    def request_export(p: ExportRequest):
        with store.connect(True) as db:
            return exports.request(db, actor, p.previous)

    @app.post("/api/exports/{key}/remove")
    def remove_export(key: str):
        with store.connect(True) as db:
            exports.remove(db, actor, key)
            return exports.status(db, actor)

    @app.get("/api/exports/{key}")
    def download_export(key: str):
        with store.connect(False) as db:
            size = exports.downloadable(db, actor, key)["size"]
        return StreamingResponse(exports.contents(store, actor, key, size), media_type="application/zip",
                                 headers={"Content-Length": str(size),
                                          "Content-Disposition": 'attachment; filename="local-data.zip"'})

    @app.get("/api/w/{wid}/export")
    def export(wid: str):
        with store.connect(False) as db:
            ctx = context(db, wid)
            mine = [item for item in ctx.all() if item["owner"] == actor]
            for item in mine:
                item.pop("claim", None)
            return dict(workspace=ctx.name, personal=settings.personal(ctx), records=mine)

    app.mount("/", StaticFiles(directory=STATIC, html=True), name="ui")
    return app
