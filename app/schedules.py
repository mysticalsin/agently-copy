"""Account-owned local schedules. Wall clock recurrences respect the chosen zone."""

import calendar
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import Field

from . import schedule_log, schedule_review
from .actions import Edit, Input, action
from .agents import available, main
from .jobs import Send, submit
from .settings import check_zone
from .store import Context, now, unpack, valid, versioned

UTC = timezone.utc


class Schedule(Input):
    id: str = ""
    version: int = 0
    name: str = Field(min_length=1, max_length=120)
    prompt: str = Field(min_length=1, max_length=12000)
    agent: str
    room: str = ""
    zone: str = "UTC"
    frequency: Literal["Once", "Hourly", "Daily", "Weekdays", "Monthly"] = "Daily"
    at: str = Field("07:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    onDate: str = ""
    interval: Literal[1, 2, 3, 4, 6, 12] = 1
    endHour: int = Field(20, ge=0, le=23)
    days: list[int] = [0, 1, 2, 3, 4]
    monthDay: int = Field(1, ge=1, le=31)
    enabled: bool = True
    away: Literal["Wait", "Skip"] = "Wait"
    notify: bool = True
    skipWeekends: bool = False
    roomVersion: int | None = None
    leadJob: bool = False
    ask: bool = False


def upcoming(spec, after):
    """Choose the first occurrence strictly after an instant, once per local minute.

    A DST gap moves the time forward, and an overlap uses the first occurrence.
    """
    zone = ZoneInfo(spec["zone"])
    day = datetime.fromtimestamp(after / 1000, zone).date()
    start = time.fromisoformat(spec["at"])
    freq = spec["frequency"]
    if freq == "Once":
        ts = datetime.combine(date.fromisoformat(spec["onDate"]), start, zone).timestamp() * 1000
        return int(ts) if ts > after else 0
    hours = (range(start.hour, spec["endHour"] + 1, spec["interval"])
             if freq == "Hourly" else [start.hour])
    for offset in range(740 if freq == "Monthly" else 8):
        local = day + timedelta(days=offset)
        if spec.get("skipWeekends") and local.weekday() >= 5:
            continue
        if freq == "Weekdays" and local.weekday() not in spec["days"]:
            continue
        if freq == "Monthly" and local.day != min(spec["monthDay"], calendar.monthrange(local.year, local.month)[1]):
            continue
        for hour in hours:
            ts = datetime.combine(local, start.replace(hour=hour), zone).timestamp() * 1000
            if ts > after:
                return int(ts)
    return 0


def timeline(item):
    """Instants near the next run. The UI chooses its local day separately."""
    if not item["enabled"] or not item["next"]:
        return []
    instants = [item["next"]]
    # A local day can be 25 hours. Include a small margin for profile zones
    # that differ from the timezone used to run the schedule.
    if item["frequency"] != "Once":
        horizon = item["next"] + 26 * 3600_000
        while len(instants) < 30:
            stamp = upcoming(item, instants[-1])
            if not stamp or stamp >= horizon:
                break
            instants.append(stamp)
    return instants


@action("schedule.save", Schedule)
def save(ctx, p):
    agent = available(ctx, p.agent)
    room = ctx.get(p.room, "room") if p.room else None
    if room and p.roomVersion is not None:
        versioned(room, p.roomVersion)
    valid(not room or agent["id"] in room["agents"], "Choose a room agent.")
    valid(not p.leadJob or (room and room["lead"] == p.agent),
          "The room lead changed. Review the current lead before setting up this job.")
    valid(p.zone != "Automatic", "Choose a time zone.")
    check_zone(p.zone)
    if p.frequency == "Once":
        try:
            day = date.fromisoformat(p.onDate)
            valid(not p.skipWeekends or day.weekday() < 5, "Choose a weekday or allow weekends.")
        except ValueError:
            valid(False, "Choose a date.")
    if p.frequency == "Hourly":
        valid(p.endHour >= int(p.at[:2]), "End the interval after the start hour.")
    if p.frequency == "Weekdays":
        valid(p.days and all(0 <= day <= 6 for day in p.days), "Choose weekdays.")
        valid(not p.skipWeekends or any(day < 5 for day in p.days), "Choose at least one weekday.")
    data = p.model_dump(exclude={"id", "version", "roomVersion"})
    if room:
        data["notify"] = False
    data["next"] = upcoming(data, now())
    valid(data["next"] or not p.enabled, "Choose a future date.")
    data["thread"] = main(ctx, room or agent)["id"]
    if p.id:
        schedule = ctx.get(p.id, "schedule", own=True, version=p.version)
        valid((schedule["agent"], schedule["room"]) == (p.agent, p.room),
              "Create a new schedule to change its audience.")
        # Editing the text or notification preference must not silently
        # discard a pending occurrence during recovery.
        if schedule["enabled"] and p.enabled and all(
            schedule.get(key, False) == data[key] for key in (
                "at", "onDate", "zone", "frequency", "days", "interval", "endHour", "monthDay", "skipWeekends")
        ):
            data["next"] = schedule["next"]
        schedule.update(data, reason="")
        return ctx.save(schedule, history=True)
    return ctx.create("schedule", dict(**data, last="", reason="", skipped=0), "room" if room else "private")


def active(ctx, item):
    rows = ctx.db.execute(
        "SELECT * FROM entries WHERE workspace=? AND kind='job' AND json_extract(data,'$.schedule')=? "
        "AND json_extract(data,'$.status') IN ('queued','running','waiting')",
        (ctx.wid, item["id"]))
    return [job for job in map(unpack, rows) if ctx.visible(job) and not job.get("parentJob")]


def check_target(ctx, item):
    from .workflows import paused
    available(ctx, item["agent"])
    if item["room"]:
        room = ctx.get(item["room"], "room")
        valid(item["agent"] in room["agents"], "This agent is no longer in the room.")
        valid(not item.get("leadJob") or room["lead"] == item["agent"],
              "The room lead changed. Review the lead before starting another job.")
    return not paused(ctx, item["room"])


def check_manual(ctx, item):
    valid(check_target(ctx, item), "The room owner has paused standing work.")
    valid(not any(job["status"] != "waiting" for job in active(ctx, item)),
          "This schedule already has a run in progress.")


def mark_job(ctx, item, job, stamp, source, replace=None):
    job.update(scheduledFor=stamp, trigger=source)
    if replace:
        job["previousAsk"] = replace["id"]
    if (replace or item.get("ask")) and job["permission"] == "Just do it":
        job["permission"] = "Ask me first"
    ctx.save(job)
    item.update(last=job["id"], reason="")


def automatic(ctx, item, when):
    # While the service is away a slot stays eligible only until another
    # falls due. Persist earlier times rather than replaying a burst of work.
    slots = [item["next"]]
    following = upcoming(item, slots[-1])
    while following and following <= when:
        slots.append(following)
        following = upcoming(item, following)
    current = slots[-1]
    missed = item.get("away") == "Skip" and when - current >= 60_000
    schedule_log.skipped(ctx, item, "The local server was away.", slots if missed else slots[:-1])
    item.update(next=following, enabled=bool(following))
    if missed:
        return
    if not check_target(ctx, item):
        schedule_log.skipped(ctx, item, "Standing work in this room was paused.", [current])
        return
    pending = active(ctx, item)
    replace = None
    if pending:
        if len(pending) == 1 and schedule_review.eligible(pending[0], item):
            replace = pending[0]
        else:
            waiting = any(j["status"] == "waiting" for j in pending)
            reason = "A run is waiting for an answer." if waiting else "A run is still in progress."
            schedule_log.skipped(ctx, item, reason, [current])
            return
    job = submit(ctx, Send(thread=item["thread"], prompt=item["prompt"], delegate=item["agent"]),
                 schedule=item["id"])
    mark_job(ctx, item, job, current, "Scheduled", replace)


def fire(ctx, item, when, automatic_run=False):
    if automatic_run:
        automatic(ctx, item, when)
    else:
        check_manual(ctx, item)
        job = submit(ctx, Send(thread=item["thread"], prompt=item["prompt"], delegate=item["agent"]),
                     schedule=item["id"])
        mark_job(ctx, item, job, when, "Run now")
    return ctx.save(item)


@action("schedule.run", Edit)
def run(ctx, p):
    return fire(ctx, ctx.get(p.id, "schedule", own=True, version=p.version), now())


class Pause(Edit):
    enabled: bool


@action("schedule.enable", Pause)
def enable(ctx, p):
    item = ctx.get(p.id, "schedule", own=True, version=p.version)
    if p.enabled:
        check_target(ctx, item)
        item.update(next=upcoming(item, now()), reason="")
        valid(item["next"], "Choose a future date before resuming.")
    item.update(enabled=p.enabled)
    return ctx.save(item)


class Options(Edit):
    notify: bool | None = None
    shared: bool | None = None


@action("schedule.options", Options)
def options(ctx, p):
    item = ctx.get(p.id, "schedule", own=True, version=p.version)
    valid(not item["room"], "A room schedule always answers in its room.")
    valid(p.notify is not None or p.shared is not None, "Choose an option to change.")
    if p.notify is not None:
        item["notify"] = p.notify
    if p.shared is not None:
        item["scope"] = "workspace" if p.shared else "private"
    return ctx.save(item, history=True)


def present(ctx, item):
    """Sharing a personal schedule never shares its agent, chat, runs or skipped history."""
    if item["owner"] != ctx.actor and item["scope"] == "workspace":
        item = {field: item[field] for field in (
            "id", "workspace", "kind", "version", "created", "updated", "owner", "scope", "name", "prompt",
            "zone", "at", "frequency", "days", "monthDay", "onDate", "interval", "endHour", "enabled",
            "skipWeekends", "away", "next") if field in item}
        item.update(summary=True, agent="", room="", last="")
    else:
        item["gaps"] = schedule_log.recent(ctx, item)
    item["occurrences"] = timeline(item)
    return item


@action("schedule.delete", Edit)
def remove(ctx, p):
    ctx.remove(ctx.get(p.id, "schedule", own=True, version=p.version))


def due(db, config, when):
    schedule_review.expire(db, config, when)
    rows = db.execute("SELECT id,workspace,owner FROM entries WHERE kind='schedule' "
                      "AND json_extract(data,'$.enabled')=1 AND json_extract(data,'$.next')<=? "
                      "ORDER BY json_extract(data,'$.next') LIMIT 50", (when,)).fetchall()
    for row in rows:
        db.execute("SAVEPOINT trigger_run")
        try:
            ctx = Context(db, row["workspace"], row["owner"], config)
            item = ctx.get(row["id"], "schedule", own=True)
            fire(ctx, item, when, automatic_run=True)
        except HTTPException as exc:
            db.execute("ROLLBACK TO trigger_run")
            # A deleted membership or inaccessible room must not block every
            # other workspace. The dispatcher can only disable this one row.
            db.execute("UPDATE entries SET data=json_set(data,'$.enabled',json('false'),'$.reason',?), "
                       "updated=?, version=version+1 WHERE workspace=? AND id=? AND kind='schedule'",
                       (exc.detail, now(), row["workspace"], row["id"]))
            db.execute("UPDATE workspaces SET revision=revision+1 WHERE id=?", (row["workspace"],))
        finally:
            db.execute("RELEASE trigger_run")
    return len(rows)


def calendar_export(ctx):
    """An on-demand UTF-8 iCalendar snapshot. No secret links or subscriptions."""
    def clean(value):
        return value.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "") \
                    .replace(",", "\\,").replace(";", "\\;")

    def stamp(ms):
        return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y%m%dT%H%M%SZ")

    def fold(line):
        parts = [""]
        for char in line:
            if len((parts[-1] + char).encode()) > 75:
                parts.append(" ")
            parts[-1] += char
        return "\r\n".join(parts)

    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Agently Local//Schedules//EN"]
    current = now()
    until = current + 60 * 86400000
    for schedule in ctx.all("schedule"):
        if not schedule["enabled"]:
            continue
        when = schedule["next"]
        while when and when < until and len(lines) < 200000:
            lines.extend(["BEGIN:VEVENT", f"UID:{schedule['id']}-{when}@local.invalid",
                          "DTSTAMP:" + stamp(current), "DTSTART:" + stamp(when),
                          "SUMMARY:" + clean(schedule["name"]), "END:VEVENT"])
            when = upcoming(schedule, when)
    lines.append("END:VCALENDAR")
    return ("\r\n".join(map(fold, lines)) + "\r\n").encode()
