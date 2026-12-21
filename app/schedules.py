"""Account-owned local schedules. Wall clock recurrences respect the chosen zone."""

import calendar
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import Field

from . import schedule_review
from .actions import Edit, Input, action
from .agents import available, main
from .jobs import ACTIVE, Send, submit
from .settings import check_zone
from .store import Context, now, valid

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
    for offset in range(63):
        local = day + timedelta(days=offset)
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
    valid(not room or p.agent in room["agents"], "Choose a room agent.")
    valid(p.zone != "Automatic", "Choose a time zone.")
    check_zone(p.zone)
    if p.frequency == "Once":
        try:
            date.fromisoformat(p.onDate)
        except ValueError:
            valid(False, "Choose a date.")
    if p.frequency == "Hourly":
        valid(p.endHour >= int(p.at[:2]), "End the interval after the start hour.")
    if p.frequency == "Weekdays":
        valid(p.days and all(0 <= day <= 6 for day in p.days), "Choose weekdays.")
    data = p.model_dump(exclude={"id", "version"})
    data["next"] = upcoming(data, now())
    valid(data["next"] or not p.enabled, "Choose a future date.")
    data["thread"] = main(ctx, room or agent)["id"]
    if p.id:
        schedule = ctx.get(p.id, "schedule", own=True, version=p.version)
        valid((schedule["agent"], schedule["room"]) == (p.agent, p.room),
              "Create a new schedule to change its audience.")
        schedule.update(data, reason="")
        return ctx.save(schedule, history=True)
    return ctx.create("schedule", dict(**data, last="", reason="", skipped=0), "room" if room else "private")


def fire(ctx, item, when, automatic=False):
    from .workflows import paused
    paused_room = paused(ctx, item["room"])
    previous = ctx.get(item["last"], "job") if item["last"] else None
    fresh_review = automatic and schedule_review.eligible(previous, item)
    blocked = previous and previous["status"] in ACTIVE and not fresh_review
    if paused_room:
        valid(automatic, "The room owner has paused standing work.")
        item.update(reason="Skipped while standing work was paused.", skipped=item["skipped"] + 1)
    elif blocked:
        valid(automatic, "This schedule still has an active run.")
        item.update(reason="Skipped while the previous run is active.", skipped=item["skipped"] + 1)
    else:
        job = submit(ctx, Send(thread=item["thread"], prompt=item["prompt"], delegate=item["agent"]),
                     schedule=item["id"])
        if fresh_review:
            job["previousAsk"] = previous["id"]
            # A pending decision must never turn into an automatic save.
            if job["permission"] == "Just do it":
                job["permission"] = "Ask me first"
            ctx.save(job)
        item.update(last=job["id"], reason="")
    if automatic:
        item.update(next=upcoming(item, when))
        item["enabled"] = bool(item["next"])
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
        available(ctx, item["agent"])
        item.update(next=upcoming(item, now()), reason="")
        valid(item["next"], "Choose a future date before resuming.")
    item.update(enabled=p.enabled)
    return ctx.save(item)


@action("schedule.delete", Edit)
def remove(ctx, p):
    ctx.remove(ctx.get(p.id, "schedule", own=True, version=p.version))


def due(db, config, when):
    schedule_review.expire(db, config, when)
    rows = db.execute("SELECT id,workspace,owner FROM entries WHERE kind='schedule' "
                      "AND json_extract(data,'$.enabled')=1 AND json_extract(data,'$.next')<=? "
                      "ORDER BY json_extract(data,'$.next') LIMIT 50", (when,)).fetchall()
    for row in rows:
        ctx = Context(db, row["workspace"], row["owner"], config)
        item = ctx.get(row["id"], "schedule")
        db.execute("SAVEPOINT trigger_run")
        try:
            fire(ctx, item, when, automatic=True)
        except HTTPException as exc:
            db.execute("ROLLBACK TO trigger_run")
            item.update(enabled=False, reason=exc.detail)
            ctx.save(item)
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
