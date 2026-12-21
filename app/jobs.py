"""Durable job state machine. Only the worker commits approved side effects."""

from .actions import Edit, action
from .store import require, now

ACTIVE = ("queued", "running", "waiting")
TERMINAL = ("completed", "failed", "cancelled", "denied")


def step(job, text, tool=""):
    job["steps"].append(dict(at=now(), text=text, tool=tool))


def finish(ctx, job, status, text):
    assert status in TERMINAL and job["status"] in ACTIVE
    job.update(status=status, result=text, ended=now(), wait="", phase="done")
    job.pop("claim", None)
    step(job, status.capitalize())
    return ctx.save(job)


def interrupt(ctx, job, why):
    if job["status"] in ACTIVE:
        return finish(ctx, job, "cancelled", why)
    return job


@action("job.stop", Edit)
def stop(ctx, p):
    job = ctx.get(p.id, "job", own=True)
    # A stop seen during a phase change must still apply to the same job.
    # Terminal jobs are immutable. Retry always has another identity.
    require(p.version <= job["version"])
    return interrupt(ctx, job, "Stopped by you.")
