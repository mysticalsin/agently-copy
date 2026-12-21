"""Single local dispatcher per database. SQLite is the queue, never process memory."""

import fcntl
import logging
import threading
from concurrent.futures import ThreadPoolExecutor

import httpx
from fastapi import HTTPException

from . import browsing, discovery, exports, folder_output, imports, jobs, local_tools, note_checks, runner, schedules, site_reader, tool_protocol, updates, workflows
from .store import ClosedAccount, Context, now, uid, valid

LOG = logging.getLogger("agently.worker")


def local_model(payload):
    # Only the local, explicitly configured Ollama chat API. No arbitrary URLs
    # or redirects, tool execution, model management, or remote fallback.
    with httpx.Client(trust_env=False, timeout=90) as client:
        response = client.post("http://127.0.0.1:11434/api/chat", json=payload)
        response.raise_for_status()
        data = response.json()
        reply = data["message"]["content"]
        if not isinstance(reply, str) or not reply.strip():
            raise ValueError("Missing response")
        return reply[:100000], {k: data.get(k, 0) for k in ("prompt_eval_count", "eval_count", "total_duration")}


class Worker:
    def __init__(self, store, config, model=local_model):
        self.store = store
        self.config = config
        self.model = model
        self.executor = ThreadPoolExecutor(max_workers=6, thread_name_prefix="model")
        self.websites = site_reader.Reader(store, config, self.executor)
        self.website_checks = updates.Dispatcher(store, config, self.executor)
        self.stop = threading.Event()
        self.exports = exports.Dispatcher(store, self.executor, self.stop)
        self.loop = None
        self._due = 0
        self._pending = {}
        self._creating = {}
        self._import_due = 0
        self._locked = False

    def start(self):
        self.loop = threading.Thread(target=self._run, daemon=True, name="local-dispatch")
        self.loop.start()

    def close(self):
        self.stop.set()
        if self.loop:
            self.loop.join(timeout=10)
        self.executor.shutdown(wait=False, cancel_futures=True)

    def _run(self):
        with open(str(self.store.path) + ".worker", "a") as lock:
            while not self.stop.is_set():
                if not self._locked:
                    try:
                        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                        self._locked = True
                    except BlockingIOError:
                        self.stop.wait(0.5)
                        continue
                try:
                    active = self.tick()
                    self.stop.wait(0.075 if active else 0.22)
                except ClosedAccount:
                    self.stop.set()
                    return
                except Exception:
                    LOG.exception("Dispatcher paused after a local error")
                    self.stop.wait(1)

    def tick(self, stamp=None):
        stamp = now() if stamp is None else stamp
        self.exports.tick(stamp)
        self.website_checks.tick(stamp)
        self.websites.tick(stamp)
        if stamp >= self._due:
            with self.store.connect(True) as db:
                schedules.due(db, self.config, stamp)
                note_checks.tick(db, stamp)
                discovery.tick(db, stamp)
            self._due = stamp + 1000
        if stamp >= self._import_due:
            with self.store.connect(True) as db:
                importing = imports.step(db)
            self._import_due = stamp + (220 if importing else 500)
        with self.store.connect(False) as db:
            rows = list(db.execute("SELECT id,owner,workspace FROM entries WHERE kind='job' AND "
                                   "json_extract(data,'$.status') IN ('running','queued') "
                                   "ORDER BY created,rowid"))
        # The executor may outlive a cancelled request. Forget its reply.
        live = {r["id"] for r in rows}
        for key in self._creating.keys() - live:
            self._creating.pop(key)
        for key in set(self._pending) - live:
            self._pending.pop(key)[1].cancel()
        for row in rows:
            self.advance(row)
        return bool(rows)

    def advance(self, row):
        request = None
        attempt = None
        with self.store.connect(True) as db:
            if not db.execute("SELECT 1 FROM members WHERE workspace=? AND address=?",
                              (row["workspace"], row["owner"])).fetchone():
                return
            ctx = Context(db, row["workspace"], row["owner"], self.config)
            job = ctx._load(row["id"])
            if not job or job["status"] not in ("queued", "running") or not ctx.visible(job):
                return
            db.execute("SAVEPOINT phase")
            try:
                if job["status"] == "queued":
                    self.start_if_free(ctx, job)
                    if job["status"] == "running" and job.get("folderTarget") and job["phase"] == "apply":
                        # Persist that a publish is starting. Only this live worker can
                        # finish it. A restart may mean a write with no committed receipt.
                        job["writeAttempt"] = uid()
                        ctx.save(job)
                        attempt = job["id"], job["writeAttempt"]
                elif job.get("folderTarget") and job["phase"] == "apply":
                    token = self._creating.pop(job["id"], None)
                    if token and token == job.get("writeAttempt"):
                        folder_output.apply(ctx, job)
                    else:
                        folder_output.uncertain(ctx, job)
                elif job.get("claim"):
                    self.complete_request(ctx, job)
                elif job["phase"] == "browser":
                    payload = browsing.prepare(ctx, job)
                    if payload:
                        token = uid()
                        job["claim"] = token
                        ctx.save(job)
                        request = (job["id"], token, browsing.read,
                                   (self.store, self.config, self.stop, row, token, payload))
                elif job.get("toolCall"):
                    payload = local_tools.checked_request(ctx, job)
                    token = uid()
                    job["claim"] = token
                    jobs.step(job, "Checking tool details before one local read", "MCP")
                    ctx.save(job)
                    request = (job["id"], token, self.read_tool, (row, token, payload))
                elif job["phase"] == "coordinate":
                    workflows.coordinate(ctx, job)
                elif job["phase"] == "apply":
                    runner.apply(ctx, job)
                else:
                    result = runner.prepare(ctx, job)
                    if "messages" in result:
                        token = uid()
                        job["claim"] = token
                        ctx.save(job)
                        request = (job["id"], token, self.model, (result,))
            except Exception as exc:
                db.execute("ROLLBACK TO phase")
                published = job.get("published")
                job = ctx.get(row["id"], "job")
                if published:
                    folder_output.uncertain(ctx, job)
                    return
                if isinstance(exc, HTTPException):
                    message = exc.detail
                else:
                    LOG.error("Worker stopped a run (%s)", type(exc).__name__)
                    message = "The local tool could not complete this request."
                jobs.finish(ctx, job, "failed", message)
            finally:
                db.execute("RELEASE phase")
        if attempt:
            self._creating[attempt[0]] = attempt[1]
        if request:
            key, token, fn, args = request
            self._pending[key] = token, self.executor.submit(fn, *args)

    def read_tool(self, row, token, payload):
        def still_approved():
            if self.stop.is_set():
                return False
            with self.store.connect(False) as db:
                ctx = Context(db, row["workspace"], row["owner"], self.config)
                current = ctx.get(row["id"], "job", own=True)
                if current.get("claim") != token:
                    return False
                return local_tools.checked_request(ctx, current) == payload
        return tool_protocol.call(self.config, payload, still_approved)

    @staticmethod
    def start_if_free(ctx, job):
        running = ctx.many("SELECT id,owner,json_extract(data,'$.phase') AS phase,"
                           "json_extract(data,'$.parentJob') AS parent,json_extract(data,'$.thread') AS thread,"
                           "json_extract(data,'$.room') AS room FROM entries WHERE kind='job' "
                           "AND workspace=? AND json_extract(data,'$.status')='running'", ctx.wid)
        parent = job.get("parentJob")
        if parent:
            valid(any(j["id"] == parent and j["phase"] == "coordinate" for j in running),
                  "The room stopped working on this card.")
        same = [j for j in running if j["owner"] == ctx.actor and j["phase"] != "coordinate"]
        if len(same) >= min(3, ctx.options.get("parallel", 3)):
            return
        if any((j["thread"] == job["thread"] or job["room"] and job["room"] == j["room"])
               and not (parent and parent in (j["id"], j["parent"])) for j in running):
            return
        job.update(status="running", started=job["started"] or now())
        jobs.step(job, "Resuming public reading" if job["phase"] == "browser" else
                  "Preparing local read" if job.get("toolCall") else
                  "Thinking" if job["phase"] == "plan" else "Checking before saving")
        ctx.save(job)

    def complete_request(self, ctx, job):
        pending = self._pending.get(job["id"])
        valid(pending and pending[0] == job["claim"],
              "The browser read was interrupted by restart. Review and retry." if job.get("browser") else
              "The local read was interrupted. Review and retry." if job.get("toolCall") else
              "The model connection was interrupted by restart. Review and retry.")
        future = pending[1]
        if not future.done():
            return
        self._pending.pop(job["id"])
        if job.get("browser"):
            return browsing.received(ctx, job, future.result())
        if job.get("toolCall"):
            local_tools.checked_request(ctx, job)
            text = future.result()
            valid(text, "The local read was interrupted. Review and retry.")
            jobs.step(job, "Received a text result", "MCP")
            return jobs.finish(ctx, job, "completed", text)
        jobs.validate_job(ctx, job)
        try:
            reply, usage = future.result()
        except Exception:
            valid(False, "No response from the selected local model. Check the connection and retry.")
        job.update(usage=usage)
        jobs.step(job, "Received a reply", "Local model")
        if job.get("modelRevision"):
            from .page_chats import propose
            return propose(ctx, job, reply)
        jobs.finish(ctx, job, "completed", reply)
