"""Explicitly reviewed, create-only exports to one bound directory."""

import os
import re
from pathlib import PurePosixPath

from fastapi import HTTPException

from . import folder_io as disk, jobs, library
from .store import now, require, valid

UNCERTAIN = ("The app stopped before it could confirm this file. Check the destination first. "
             "This attempt will not be repeated.")


def check_name(name):
    valid(not re.search(r"[\ud800-\udfff]", name) and re.fullmatch(r"[\w][\w .()-]{0,169}\.(?:txt|md|pdf|docx)", name, re.I)
          and len(os.fsencode(name)) <= 240 and not disk.hidden(name),
          "Use a new .txt, .md, .pdf or .docx name without a path.")


def allowed(ctx, job, agent):
    valid(job["owner"] == ctx.actor == agent["owner"] and job["scope"] == agent["scope"] == "private"
          and not any(job[k] for k in ("room", "schedule", "delegatedBy", "handoff", "skill"))
          and "Artifacts" in agent["tools"] and job["permission"] != "Read only",
          "Use your own private agent with permission to create Artifacts.")


def destination(ctx, job):
    pin = job["folderTarget"]
    folder = ctx.get(pin["id"], "folder", own=True)
    require(folder["name"] in ctx.config.get("save_folders", ()),
            "Saving to this folder is off. The local operator must enable it separately.")
    require(not folder["paused"] and pin["control"] == folder.get("control", 0)
            and pin["name"] == folder["name"], "Folder settings changed. Start another request.", 409)
    path = disk.location(ctx, folder["name"])
    require(disk.binding(path) == folder["binding"], disk.UNAVAILABLE, 409)
    name = job["proposal"]["name"]
    check_name(name)
    valid(disk.selected(folder["rules"], name),
          "Select this file or the whole folder in the Brain before saving.")
    return folder, path


def propose(ctx, job, agent, arg, docs):
    from .runner import waiting
    allowed(ctx, job, agent)
    label, _, rest = arg.partition("|")
    name, _, text = rest.partition("|")
    name = name.strip()
    check_name(name)
    folder = next((x for x in ctx.all("folder") if x["name"] == label.strip()), None)
    valid(folder, "Choose a connected folder in the Brain. Use /save Folder | name.txt | contents")
    text = text.strip() or job["answer"] or "\n\n".join(docs)
    job["folderTarget"] = dict(id=folder["id"], name=folder["name"], control=folder.get("control", 0))
    job.update(permission="Ask me first", proposal=dict(name=name, tool="save", text=text))
    destination(ctx, job)
    if not text:
        job.pop("folderTarget")
        job["proposal"] = None
        return waiting(ctx, job, "question", "What text should the new file contain?")
    valid(len(text) <= 50_000 and "\x00" not in text, "Use up to 50,000 characters of plain text.")
    jobs.step(job, "Prepared a new file. An existing item cannot be replaced.", "Folders")
    return waiting(ctx, job, "approval", f"Create {name} in {folder['name']}?")


def encoded(proposal):
    name = proposal["name"]
    text = proposal["text"]
    valid(0 < len(text) <= 50_000 and "\x00" not in text, "Check the file contents.")
    kind = name.rpartition(".")[-1].lower()
    if kind in {"txt", "md"}:
        return text.encode("utf-8")
    title = PurePosixPath(name).stem
    if kind == "pdf":
        valid(all(c in "\n\r\t" or 32 <= ord(c) <= 255 for c in title + text),
              "This PDF font cannot display some characters. Try Word or plain text.")
    return library.export(None, dict(name=title, text=text, uploaded=False, type="Pages"), kind)[2]


def publish(path, root_id, name, data, job):
    """A complete file or no new file. No symlink resolution or replacement."""
    staged = ".agently-" + job["id"] + ".part"
    with disk.directory(path) as folder:
        require(disk.identity(os.fstat(folder)) == root_id, disk.UNAVAILABLE, 409)
        fd = os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     mode=0o600, dir_fd=folder)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
                original = os.fstat(f.fileno())
                require(original.st_nlink == 1 and disk.binding(path) == root_id, disk.UNAVAILABLE, 409)
                os.link(staged, name, src_dir_fd=folder, dst_dir_fd=folder, follow_symlinks=False)
                job["published"] = True
        finally:
            os.unlink(staged, dir_fd=folder)
        os.fsync(folder)
        info = os.stat(name, dir_fd=folder, follow_symlinks=False)
        require(disk.identity(info) == disk.identity(original) and info.st_size == len(data)
                and disk.binding(path) == root_id, UNCERTAIN, 409)
        return disk.signature(info)


def apply(ctx, job):
    _, _, agent, _ = jobs.validate_job(ctx, job)
    allowed(ctx, job, agent)
    valid(job["decision"] == "approved" and job.get("writeAttempt"), "Review and approve this file first.")
    folder, path = destination(ctx, job)
    name = job["proposal"]["name"]
    data = encoded(job["proposal"])
    try:
        signature = publish(path, folder["binding"], name, data, job)
    except FileExistsError:
        raise HTTPException(409, "A file with this name already exists. It was not overwritten.") from None
    except OSError:
        raise HTTPException(409, "Could not create the file. Check the folder and available space.") from None
    stamp = now()
    job.update(fileResult=dict(bytes=len(data), at=stamp, name=name))
    # Only bind a future Artifact to this run if it is still this exact file.
    recent = folder.get("saved", [])
    recent.append(dict(job=job["id"], path=name, signature=signature))
    folder.update(saved=recent[-100:], next=0, status="Syncing")
    ctx.save(folder)
    jobs.step(job, f"Created {name} · {len(data)} bytes", "Folders")
    return jobs.finish(ctx, job, "completed", f"Created {name} in {folder['name']}. The next sync checks it for review.")


def uncertain(ctx, job):
    job.update(unconfirmed=True, decision="unconfirmed")
    return jobs.finish(ctx, job, "failed", UNCERTAIN)
