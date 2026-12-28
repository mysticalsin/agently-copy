"""A private, extractive brief from explicit meeting inputs and approved notes."""

import re
from heapq import nsmallest

from . import brain
from .jobs import finish, step
from .store import valid

CUES = re.compile(r"\b(attendees?|participants?|agenda|goal|decision|deal|status|stage|renewal|"
                  r"budget|price|risk|blocker|next steps?|due|deadline|questions?)\b|\?", re.I)


def details(text):
    fields = [" ".join(value.split()) for value in text.split("|")]
    valid(fields[0] and len(fields) <= 3, "Use /meeting-prep topic | participants | goal.")
    valid(len(fields[0]) <= 160 and all(len(value) <= 400 for value in fields[1:]),
          "Use up to 160 characters for the topic and 400 each for participants and goal.")
    return (fields + ["", ""])[:3]


def passages(file, terms):
    """Keep line references and original order. Never interpret a passage as a command."""
    def ranked():
        for number, raw in enumerate(file["text"].splitlines(), 1):
            line = raw.strip()
            if not line:
                continue
            # Rank only text that will actually be visible in the quotation.
            if len(line) > 300:
                line = line[:299] + "…"
            score = len(terms & brain.words(line)) + bool(CUES.search(line))
            yield -score, number, line

    best = nsmallest(3, ranked())
    # Fall back to the opening lines only if nothing was marked as relevant.
    selected = [row for row in best if row[0]] or best
    return [f"• Line {number} · {line}" for _, number, line in sorted(selected, key=lambda row: row[1])]


def context(ctx, job, agent, files, topic):
    terms = brain.words(topic)
    lines = []
    for file in files:
        quotes = passages(file, terms)
        valid(quotes, "Each meeting attachment needs readable text.")
        lines.append(f"Attachment · {file['name']}")
        lines.extend(quotes)
        if file.get("notice"):
            lines.append(file["notice"])
    if "Brain" not in agent["tools"]:
        lines.append("Brain access is off.")
    elif not terms:
        # An empty search in Brain would match everything.
        lines.append("Use a more specific topic to search approved notes.")
    else:
        # Filter the ranked excerpts before applying the three-note limit.
        hits = brain.search(ctx, topic, agent["id"], limit=None)
        for hit in hits:
            # A shared keyword like “renewal” alone is insufficient to bring a
            # different account's renewal into this meeting.
            if not terms <= brain.words(hit["title"] + " " + hit["excerpt"]):
                continue
            job["citations"].append({key: hit[key] for key in ("id", "version", "title", "source")})
            title = " ".join(hit["title"].split())
            lines.append(f"• [{len(job['citations'])}] {title} · {' '.join(hit['excerpt'].split())}")
            if len(job["citations"]) == 3:
                break
        count = len(job["citations"])
        if not count:
            lines.append("No matching approved notes.")
        step(job, f"Included {count} matching approved {'note' if count == 1 else 'notes'}", "Brain")
    return lines


def run(ctx, job, agent, files, arg):
    from .runner import waiting
    valid(agent.get("template") == "Meeting prep", "Choose Meeting prep from Marketplace for this job.")
    valid(job["scope"] == "private" and not (job["room"] or job["schedule"] or job["handoff"] or job.get("todo")),
          "Use a private chat with the meeting details and any attachments in this request.")
    job["model"] = "Local tools"
    if not (arg or job["answer"]):
        return waiting(ctx, job, "question", "Which meeting should I prepare for? "
                       "Enter a topic, optionally followed by | participants | goal.")
    topic, people, goal = details(arg or job["answer"])
    excerpts = context(ctx, job, agent, files, topic)

    lines = [f"Meeting brief · {topic}", f"Participants · {people or 'Not supplied'}",
             f"Goal · {goal or 'Not supplied'}", "", "Deal context", *excerpts, "", "Questions"]
    lines.append("• What could prevent us from reaching this goal?" if goal else f"• What decision do we need on {topic}?")
    lines.append(f"• What would help {people} make a decision?" if people else
                 "• Who needs to take part in the decision?")
    if re.search(r"\b(price|budget|pricing|cost)\b", "\n".join(excerpts), re.I):
        lines.append("• Which costs are approved and which still need sign-off?")
    lines.extend(["• Who owns the next step and when will they report back?", "", "Missing facts"])
    if not people:
        lines.append("• Confirm who is attending.")
    if not goal:
        lines.append("• Confirm the meeting goal.")
    if not files and not job["citations"]:
        lines.append("• No supporting context. Attach notes or add an approved source for this topic.")
    lines.append("• Verify the latest deal status and dates. No calendar, inbox or CRM was checked.")
    job["meetingBrief"] = True
    step(job, "Prepared a read-only meeting brief", "Meeting prep")
    return finish(ctx, job, "completed", "\n".join(lines))
