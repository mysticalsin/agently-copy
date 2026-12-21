"""Read only operator-named roots. The HTTP client supplies no OS paths."""

import os
import re
import stat
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import HTTPException

from .extract import IMAGE, inspect
from .store import require, valid

EXTENSIONS = set("pdf docx xlsx pptx csv tsv md txt json yaml yml html htm pages".split()) | set(IMAGE)
PERSONAL = re.compile(r"secret|credential|password|api[-_ ]?key|auth[-_ ]?token|private[-_ ]?key|keychain", re.I)
UNAVAILABLE = "Folder unavailable or replaced"
MAX_ITEMS = 1024
MAX_FILES = 256
MAX_BYTES = 100_000_000
DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def locations(specs):
    result = {}
    for spec in specs:
        name, _, value = spec.partition("=")
        valid(value and name == name.strip() and re.fullmatch(r"[\w][\w .()-]{0,62}", name)
              and name.casefold() not in {n.casefold() for n in result},
              "Use a unique folder label and path, for example Board=/path/to/board.")
        root = Path(value).expanduser().absolute()
        valid(root.parent != root and root != Path.home(), "Choose a dedicated folder.")
        result[name] = root
    return result


def location(ctx, name):
    require(ctx.actor == ctx.config.get("folder_user"), "This folder is unavailable for your local identity.")
    root = ctx.config.get("folders", {}).get(name)
    require(root, "This folder isn’t enabled on this computer.", 403)
    return root


def identity(info):
    return f"{info.st_dev}:{info.st_ino}"


def signature(info):
    return f"{identity(info)}:{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}"


@contextmanager
def directory(name, parent=None):
    fd = os.open(name, DIRECTORY, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def binding(path):
    try:
        with directory(path) as folder:
            return identity(os.fstat(folder))
    except OSError:
        raise HTTPException(409, UNAVAILABLE) from None


def hidden(name):
    return (name.startswith((".", "~")) or name.lower() in ("node_modules", "__pycache__")
            or PERSONAL.search(name) or len(name) > 180 or re.search(r"[\x00-\x1f\x7f\\\ud800-\udfff]", name))


def reason(name, info):
    ext = Path(name).suffix[1:].lower()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        return "Links and special files are skipped."
    if ext in {"doc", "ppt", "xls"}:
        return "Save an up-to-date Office file."
    if ext == "zip":
        return "Extract archives before choosing files."
    if ext not in EXTENSIONS:
        return "Unsupported format."
    if not info.st_size:
        return "This file is empty."
    if info.st_size > (3_750_000 if ext in IMAGE else 50_000_000):
        return "Over the size limit."
    return ""


def selected(rules, path):
    """The most specific rule wins. Folder keys end in slash, the root is /."""
    if path in rules:
        return rules[path]
    parent = path.rstrip("/")
    while "/" in parent:
        parent = parent.rsplit("/", 1)[0]
        if parent + "/" in rules:
            return rules[parent + "/"]
    return rules.get("/", False)


@dataclass
class Listing:
    binding: str
    files: dict = field(default_factory=dict)
    directories: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    omitted: int = 0
    changes: dict = field(default_factory=dict)
    total: int = 0

    def choices(self):
        return {"binding": self.binding, "directories": self.directories, "omitted": self.omitted,
                "files": [{"path": p, "size": f["size"]} for p, f in self.files.items()],
                "skipped": self.skipped}


def read_entry(directory_fd, name, expected):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
    with os.fdopen(fd, "rb") as file:
        start = os.fstat(fd)
        if signature(start) != expected or reason(name, start):
            raise OSError
        data = file.read(start.st_size + 1)
        if len(data) != start.st_size or signature(os.fstat(fd)) != expected:
            raise OSError
        return data


def scan(path, plan=None):
    """Previews list names and sizes only. Inspect changed bytes outside SQLite."""
    rules = plan["rules"] if plan else {}
    previous = plan["manifest"] if plan else {}
    try:
        with directory(path) as root:
            info = os.fstat(root)
            current = identity(info)
            require(not plan or plan["binding"] == current, UNAVAILABLE, 409)
            listing = Listing(current)
            remaining = MAX_ITEMS
            chosen = 0

            def walk(parent, prefix="", depth=0):
                nonlocal remaining, chosen
                valid(depth <= 16, "Folder nesting exceeds 16 levels. Choose a smaller folder.")
                baseline = signature(os.fstat(parent))
                names = []
                with os.scandir(parent) as entries:
                    for entry in entries:
                        remaining -= 1
                        valid(remaining >= 0, f"Choose a folder with at most {MAX_ITEMS:,} entries.")
                        if hidden(entry.name):
                            listing.omitted += 1
                        else:
                            names.append(entry.name)
                for name in sorted(names, key=str.casefold):
                    relative = prefix + name
                    valid(len(relative) < 1000, "A name is too long. Choose a smaller folder.")
                    meta = os.stat(name, dir_fd=parent, follow_symlinks=False)
                    if meta.st_dev != info.st_dev:
                        listing.skipped[relative] = "Separate volumes are skipped."
                    elif stat.S_ISDIR(meta.st_mode):
                        if name.lower().endswith(".pages"):
                            listing.skipped[relative] = "Export this package as a single file."
                            continue
                        listing.directories.append(relative + "/")
                        with directory(name, parent) as child:
                            require(identity(os.fstat(child)) == identity(meta), UNAVAILABLE, 409)
                            walk(child, relative + "/", depth + 1)
                    elif skip := reason(name, meta):
                        listing.skipped[relative] = skip
                    else:
                        stamp = signature(meta)
                        listing.files[relative] = dict(size=meta.st_size, signature=stamp, identity=identity(meta))
                        if not selected(rules, relative):
                            continue
                        chosen += 1
                        listing.total += meta.st_size
                        valid(chosen <= MAX_FILES and listing.total <= MAX_BYTES,
                              "Select at most 256 files, up to 100 MB in total.")
                        if previous.get(relative, {}).get("signature") == stamp:
                            continue
                        try:
                            raw = read_entry(parent, name, stamp)
                            details = inspect(name, raw, "brain")
                            if details["type"] == "Documents" and not details["text"]:
                                # Preserve an older readable copy until the new file can be indexed.
                                if relative in previous:
                                    listing.skipped[relative] = "Cannot read the replacement document."
                                    continue
                            listing.changes[relative] = (details, raw)
                        except (HTTPException, OSError):
                            listing.skipped[relative] = "Unreadable or changed during sync."
                # A changed directory could turn a temporary gap into an apparent
                # deletion. Discard an incomplete pass and retry on the next tick.
                require(signature(os.fstat(parent)) == baseline,
                        "The directory changed during sync. Try again.", 409)

            walk(root)
            require(binding(path) == current, UNAVAILABLE, 409)
            return listing
    except OSError:
        raise HTTPException(409, UNAVAILABLE) from None
