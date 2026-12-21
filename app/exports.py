"""Personal exports. Only visible, owned data is materialized, always locally."""

import json
import re
import tempfile
import zipfile
from concurrent.futures import CancelledError

from . import library, schedule_log
from .store import Context, now, require, stale, uid, unpack

LIFETIME = 7 * 86_400_000
BLOCK = 1_048_576
# The archive is stored as a single SQLite BLOB. Reject oversized archives
# explicitly rather than quietly omitting files, notes or messages.
ARCHIVE_LIMIT = 512 * BLOCK


def status(db, actor, stamp=None):
    row = db.execute("SELECT id,state,requested,completed,expires,records,files,error,"
                     "coalesce(length(archive),0) AS size FROM personal_exports WHERE owner=?", (actor,)).fetchone()
    if not row:
        return {"state": "none"}
    result = dict(row)
    if row["state"] == "ready" and row["expires"] <= (now() if stamp is None else stamp):
        result.update(state="expired", size=0)
    return result


def request(db, actor, previous):
    current = status(db, actor)
    if current.get("id", "") != previous:
        stale()
    require(current["state"] in ("none", "failed", "expired"),
            "Cancel or remove your previous export before starting another.", 409)
    db.execute("INSERT OR REPLACE INTO personal_exports(owner,id,state,requested) VALUES(?,?,'queued',?)",
               (actor, uid(), now()))
    return status(db, actor)


def remove(db, actor, key):
    row = db.execute("DELETE FROM personal_exports WHERE owner=? AND id=?", (actor, key))
    require(row.rowcount, "This export is unavailable.", 404)


def downloadable(db, actor, key):
    meta = status(db, actor)
    require(meta.get("id") == key and meta["state"] == "ready", "This export is unavailable.", 404)
    return meta


def contents(store, actor, key, size):
    """Bound memory and stop a pending download if access is revoked."""
    for offset in range(0, size, BLOCK):
        with store.connect(False) as db:
            row = db.execute("SELECT rowid FROM personal_exports WHERE owner=? AND id=? AND state='ready' "
                             "AND expires>?", (actor, key, now())).fetchone()
            if not row:
                return
            with db.blobopen("personal_exports", "archive", row[0], readonly=True) as stream:
                stream.seek(offset)
                data = stream.read(BLOCK)
        yield data


def label(name):
    # Host-independent paths. Unique record IDs precede every user label.
    return re.sub(r"[^a-zA-Z0-9_.-]+", "-", name).strip("-.")[:120] or "item"


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def markdown(item):
    if item["kind"] == "knowledge":
        return f"# {item['title']}\n\n{item['area']} · {item['state']}\n\n{item['text']}\n"
    if item["kind"] == "skill":
        return f"# {item['name']}\n\n{item['instructions']}\n"
    if item["kind"] == "job":
        lines = ["# " + item["agentName"], item["status"], "## Request", item["prompt"]]
        if item["answer"]:
            lines.extend([item.get("asked") or "Question", item["answer"]])
        proposal = item.get("proposal")
        if proposal:
            lines.extend(["## " + proposal["name"], proposal["text"]])
        if item["result"]:
            lines.extend(["## Response", item["result"]])
        return "\n\n".join(lines) + "\n"


class TooLarge(Exception):
    pass


def write_workspace(ctx, archive, check):
    path = f"workspaces/{ctx.wid}/"
    index = []
    count = 0
    # SQL filters ownership before selecting payloads. ctx.visible additionally
    # enforces room membership, including for this user's old room messages.
    records = ctx.db.execute("SELECT * FROM entries WHERE workspace=? AND owner=? ORDER BY rowid",
                             (ctx.wid, ctx.actor))
    for record in records:
        item = unpack(record)
        if not ctx.visible(item):
            continue
        check()
        item.pop("claim", None)
        if item["kind"] == "schedule":
            item["gaps"] = schedule_log.exported(ctx, item)
        key = item["id"]
        info = dict(id=key, kind=item["kind"], record=f"records/{key}.json")
        archive.writestr(path + info["record"], dump(item))
        rendered = markdown(item)
        if rendered:
            info["markdown"] = f"{item['kind']}/{key}.md"
            archive.writestr(path + info["markdown"], rendered)
        if item["kind"] == "artifact":
            name, _, binary = library.export(ctx, item, "original")
            info["file"] = f"files/{key}-{label(name)}"
            archive.writestr(path + info["file"], binary, compress_type=(
                zipfile.ZIP_STORED if item["uploaded"] else zipfile.ZIP_DEFLATED))
            count += 1
        index.append(info)
    archive.writestr(path + "index.json", dump(dict(name=ctx.name, id=ctx.wid, role=ctx.role,
                                                    preferences=ctx.prefs, records=index)))
    return len(index), count


def build(store, owner, key, stopped):
    """Use one consistent SQLite snapshot without holding a write lock."""
    output = tempfile.SpooledTemporaryFile(max_size=8 * BLOCK)

    def check():
        if output.tell() > ARCHIVE_LIMIT:
            raise TooLarge()
        if stopped():
            raise CancelledError()

    try:
        with store.connect(False) as db, zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED,
                                                        compresslevel=4) as archive:
            user = db.execute("SELECT name,prefs FROM accounts WHERE address=?", (owner,)).fetchone()
            spaces = [r[0] for r in db.execute("SELECT workspace FROM members WHERE address=? ORDER BY rowid",
                                               (owner,))]
            archive.writestr("account.json", dump(dict(name=user["name"], address=owner,
                                                        preferences=json.loads(user["prefs"]), workspaces=spaces)))
            archive.writestr("README.md", "# Local data export\n\nPrivate snapshot. Keep this archive safe. "
                             "Each workspace index links current records to their readable copies. "
                             "Files and Markdown can include untrusted content. Review before opening.\n")
            records = files = 0
            for wid in spaces:
                count, blobs = write_workspace(Context(db, wid, owner), archive, check)
                records += count
                files += blobs
        check()
        size = output.tell()
        output.seek(0)
        # No stale build can publish over a cancellation, revocation, newer
        # request, or another worker that has already finished.
        with store.connect(True) as db:
            row = db.execute("SELECT rowid FROM personal_exports WHERE owner=? AND id=? AND state='preparing'",
                             (owner, key)).fetchone()
            if not row or stopped():
                return
            stamp = now()
            db.execute("UPDATE personal_exports SET state='ready',completed=?,expires=?,records=?,files=?,"
                       "archive=zeroblob(?) WHERE rowid=?", (stamp, stamp + LIFETIME, records, files, size, row[0]))
            with db.blobopen("personal_exports", "archive", row[0]) as data:
                while chunk := output.read(BLOCK):
                    data.write(chunk)
    finally:
        output.close()


class Dispatcher:
    """Process one archive at a time alongside chat and website work."""

    def __init__(self, store, pool, stop):
        self.store, self.pool, self.stop = store, pool, stop
        self.future = None
        self.next_check = 0
        self.key = None

    def tick(self, stamp):
        if self.future is not None:
            if not self.future.done():
                return
            try:
                self.future.result()
            except CancelledError:
                return
            except Exception as exc:
                message = ("The archive exceeds the 512 MiB local limit. Download files individually."
                           if isinstance(exc, TooLarge) else "Couldn’t prepare your export. Check local storage and retry.")
                with self.store.connect(True) as db:
                    db.execute("UPDATE personal_exports SET state='failed',error=? WHERE id=? AND state='preparing'",
                               (message, self.key))
            finally:
                self.future = None
        if stamp < self.next_check or self.stop.is_set():
            return
        self.next_check = stamp + 900
        with self.store.connect(True) as db:
            db.execute("UPDATE personal_exports SET state='expired',archive=NULL WHERE state='ready' AND expires<=?",
                       (stamp,))
            row = db.execute("SELECT id,owner FROM personal_exports WHERE state IN ('queued','preparing') "
                             "ORDER BY requested LIMIT 1").fetchone()
            if not row:
                return
            self.key = row["id"]
            db.execute("UPDATE personal_exports SET state='preparing' WHERE id=?", (self.key,))
        self.future = self.pool.submit(build, self.store, row["owner"], self.key, self.stop.is_set)
