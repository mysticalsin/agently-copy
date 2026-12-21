"""Narrow local page revisions. Unrecognized prose cannot approve a change."""

import re

from .store import valid

TOOLS = {"append", "replace", "revise", "shorten", "move-first", "rewrite"}
HELP = ("/replace exact text | new text\n/append new paragraph\n/revise full page\n"
        "/move-first heading\n/shorten\n/rewrite instructions (connected local model)\n"
        "Every page change waits for review.")


def literal(text):
    """The supported natural forms each describe one deterministic operation."""
    hit = re.fullmatch(r'(?:please )?replace ["“]([^"“”\n]+)["”] with ["“]([^"“”\n]+)["”][.!]?', text, re.I)
    if hit and "|" not in hit[1]:
        return "replace", hit[1] + " | " + hit[2]
    hit = re.fullmatch(r"(?:make (?:it|this) )?shorter(?:,? (?:and )?put ([\w -]{1,80}) first)?[.!]?", text, re.I)
    if hit:
        return "shorten", (hit[1] or "").strip()
    hit = re.fullmatch(r"put ([\w -]{1,80}) first[.!]?", text, re.I)
    if hit:
        return "move-first", hit[1].strip()
    return None


def move_first(text, term):
    """Move one Markdown section, keeping nested headings with their parent."""
    valid(term and len(term) <= 160 and "\n" not in term, "Give the exact heading, for example /move-first Revenue")
    lines = text.splitlines()
    sections, fenced = [], False
    for i, line in enumerate(lines):
        if line.startswith("\x60\x60\x60"):
            fenced = not fenced
        if not fenced and (match := re.match(r"^(#{1,4})\s+(.+)", line)):
            sections.append((len(match[1]), i, match[2].strip()))
    valid(not fenced and not text.startswith(("#!play", "#!slides")), "Use Edit for slides or open blocks.")
    matches = [pos for pos, (_, _, title) in enumerate(sections) if title.casefold() == term.casefold()]
    valid(len(matches) == 1, "Choose one exact, unique Markdown heading.")
    pos = matches[0]
    level, start, _ = sections[pos]
    earlier = start
    for depth, i, _ in reversed(sections[:pos]):
        if depth < level:
            break
        if depth == level:
            earlier = i
    if earlier == start:
        return text
    end = next((i for depth, i, _ in sections[pos+1:] if depth <= level), len(lines))
    before = "\n".join(lines[:earlier]).rstrip()
    moved = "\n".join(lines[start:end]).rstrip()
    rest = "\n".join(lines[earlier:start]+lines[end:]).strip()
    return "\n\n".join(part for part in (before, moved, rest) if part)


def shorten(text):
    """Keep one lead sentence per paragraph. Leave lists and fenced data intact."""
    valid(not text.startswith(("#!play", "#!slides")), "Use Edit to shorten a presentation.")
    shortened, part, fenced = [], [], False

    def flush():
        if part:
            paragraph = " ".join(part)
            first = re.split(r"(?<=[.?!])\s+(?=[A-Z0-9])", paragraph, maxsplit=1)[0]
            shortened.extend(part if first == paragraph else [first])
            part.clear()

    for line in text.splitlines():
        fence = line.startswith("\x60\x60\x60")
        if fenced or fence or not line.strip() or re.match(r"^\s*(?:[#*+\->]|\d+[.)]\s)", line):
            flush()
            shortened.append(line)
        else:
            part.append(line)
        if fence:
            fenced = not fenced
    flush()
    return "\n".join(shortened)


def revise(text, tool, arg):
    if tool == "replace":
        old, sep, new = arg.partition("|")
        old, new = old.strip(), new.strip()
        valid(sep and old and new, "Use /replace exact text | new text")
        valid(text.count(old) == 1, "Choose text that appears exactly once in the page.")
        return text.replace(old, new, 1)
    if tool == "append":
        valid(arg, "Give a paragraph to append.")
        return (text.rstrip() + "\n\n" + arg).strip()
    if tool == "revise":
        valid(arg, "Give the full replacement text.")
        return arg
    if tool == "move-first":
        return move_first(text, arg)
    valid(tool == "shorten", "Choose an edit.")
    return shorten(move_first(text, arg) if arg else text)
