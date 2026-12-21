"""Bounded local views of standard Office content. Never follow external links."""

import posixpath
import re
from io import BytesIO
from zipfile import ZipFile

from .store import valid

MAX_PACKAGE = 75_000_000
MAX_ROWS = 2_000
MAX_COLS = 64
MAX_CELL = 2_000
MAX_CELLS = 16_000
MAX_TEXT = 250_000


class Package:
    def __init__(self, data):
        self.zip = ZipFile(BytesIO(data))
        files = self.zip.infolist()
        valid(len(files) <= 3000 and sum(i.file_size for i in files) <= MAX_PACKAGE,
              "This document is too large.")
        self.names = {i.filename for i in files if not i.is_dir()}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.zip.close()

    def xml(self, name):
        from lxml import etree
        valid(name in self.names, "Document content missing.")
        parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
        root = etree.fromstring(self.zip.read(name), parser)
        valid(not root.getroottree().docinfo.doctype, "Document type declarations are unsupported.")
        return root

    def relations(self, name):
        directory, filename = posixpath.split(name)
        rels = posixpath.join(directory, "_rels", filename + ".rels")
        links = {}
        if rels in self.names:
            for item in self.xml(rels):
                target = item.get("Target", "")
                if item.get("TargetMode") == "External" or ":" in target:
                    continue
                # A relationship only resolves to another in-memory ZIP member.
                dest = posixpath.normpath(posixpath.join(directory, target)).lstrip("/")
                if dest in self.names:
                    links[item.get("Id")] = dest
        return links

    def pages(self, ext):
        if ext == "docx":
            return [("Document", "word/document.xml")]
        if ext == "odt":
            return [("Document", "content.xml")]
        sheet = ext == "xlsx"
        manifest = "xl/workbook.xml" if sheet else "ppt/presentation.xml"
        tag = "{*}sheet" if sheet else "{*}sldId"
        pattern = r"xl/worksheets/sheet\d+\.xml" if sheet else r"ppt/slides/slide\d+\.xml"
        if manifest in self.names:
            rels = self.relations(manifest)
            pages = []
            unique = set()
            for item in self.xml(manifest).iter(tag):
                if item.get("state", "visible") != "visible":
                    continue
                rel = next((v for k, v in item.attrib.items() if k.endswith("}id")), None)
                target = rels.get(rel)
                if target and re.fullmatch(pattern, target) and target not in unique:
                    unique.add(target)
                    pages.append((item.get("name", "")[:100], target))
            return pages
        parts = [name for name in self.names if re.fullmatch(pattern, name)]
        return [("", part) for part in sorted(parts, key=lambda k: (len(k), k))]

    def strings(self):
        path = "xl/sharedStrings.xml"
        if path not in self.names:
            return []
        root = self.xml(path)
        return ["".join(n.text or "" for n in si.iter("{*}t")) for si in root.findall("{*}si")]


def number(value, default=0):
    return int(value) if value and re.fullmatch(r"-?\d{1,12}", value) else default


def column(value):
    result = 0
    for ch in value.upper()[:3]:
        if not "A" <= ch <= "Z":
            break
        result = result * 26 + ord(ch) - 64
    return result - 1


def cells_in_sheet(root, strings, formulas=False, limit=MAX_COLS):
    """Return the real row numbers. Keep sparse columns in their original positions."""
    hidden = set()
    for group in root.iter("{*}col"):
        if group.get("hidden") in ("1", "true"):
            hidden.update(range(max(0, number(group.get("min")) - 1),
                                min(number(group.get("max")), limit)))
    for index, row in enumerate(root.iter("{*}row"), 1):
        if row.get("hidden") in ("1", "true"):
            continue
        cells = []
        more = False
        for cell in row.findall("{*}c"):
            pos = column(cell.get("r", ""))
            pos = pos if pos >= 0 else len(cells)
            if pos >= limit:
                more = True
                continue
            if pos in hidden:
                continue
            raw = cell.findtext("{*}v", "")
            kind = cell.get("t")
            expression = cell.findtext("{*}f")
            if expression and formulas:
                raw = "=" + expression
            elif kind == "s":
                slot = number(raw, -1)
                raw = strings[slot] if 0 <= slot < len(strings) else ""
            elif kind == "inlineStr":
                raw = "".join(n.text or "" for n in cell.iter("{*}t"))
            elif kind == "b":
                raw = "TRUE" if raw == "1" else "FALSE"
            cells.extend([""] * (pos + 1 - len(cells)))
            cells[pos] = raw
        if cells or more:
            yield number(row.get("r"), index), cells, more


def paragraph(node):
    return "".join(part.text or "" for part in node.iter("{*}t"))


def speaker_notes(package, name):
    for target in package.relations(name).values():
        if not re.fullmatch(r"ppt/notesSlides/notesSlide\d+\.xml", target):
            continue
        for shape in package.xml(target).iter("{*}sp"):
            ph = shape.find("{*}nvSpPr/{*}nvPr/{*}ph")
            if ph is not None and ph.get("type") == "body":
                for para in shape.iter("{*}p"):
                    if line := paragraph(para).strip():
                        yield line
        break


def slide_text(package, name, root):
    for shape in root.iter("{*}sp", "{*}tbl"):
        if shape.tag.endswith("}tbl"):
            for row in shape.findall("{*}tr"):
                yield "\t".join(paragraph(c) for c in row.findall("{*}tc"))
        else:
            for para in shape.iter("{*}p"):
                yield paragraph(para)
    for i, line in enumerate(speaker_notes(package, name)):
        if i == 0:
            yield "Speaker notes"
        yield line


def office_rows(data, ext):
    with Package(data) as package:
        strings = package.strings() if ext == "xlsx" else []
        for i, (_, name) in enumerate(package.pages(ext), 1):
            root = package.xml(name)
            if ext == "xlsx":
                for _, cells, _ in cells_in_sheet(root, strings, limit=1024):
                    yield "\t".join(cells)
            elif ext == "odt":
                for para in root.iter("{*}p"):
                    yield "".join(para.itertext())
            elif ext == "pptx":
                if root.get("show", "1") in ("0", "false"):
                    continue
                started = False
                for line in slide_text(package, name, root):
                    if line.strip():
                        if not started:
                            yield f"Slide {i}"
                            started = True
                        yield line
            else:
                for para in root.iter("{*}p"):
                    yield paragraph(para)


def grid(rows):
    kept = []
    size = width = 0
    clipped = False
    for i, values, extra in rows:
        clipped |= extra or len(values) > MAX_COLS
        values = values[:MAX_COLS]
        cells = (len(kept) + 1) * max(width, len(values))
        size += sum(min(len(s), MAX_CELL) for s in values)
        if len(kept) >= MAX_ROWS or cells > MAX_CELLS or size > MAX_TEXT:
            clipped = True
            break
        clipped |= any(len(s) > MAX_CELL for s in values)
        kept.append([i, [s[:MAX_CELL] for s in values]])
        width = max(width, len(values))
    return dict(kind="grid", rows=kept, width=width, clipped=clipped)


def word(root):
    body = root.find("{*}body")
    valid(body is not None, "This document has no readable body.")
    blocks = []
    size = 0
    clipped = False
    for node in body:
        if len(blocks) >= 2000 or size >= MAX_TEXT:
            clipped = True
            break
        if not isinstance(node.tag, str):
            continue
        if node.tag.endswith("}p"):
            style = node.find("{*}pPr/{*}pStyle")
            label = "" if style is None else next(iter(style.attrib.values()), "").lower()
            kind = {"title": "h2", "subtitle": "h3", "heading1": "h2", "heading2": "h3",
                    "heading3": "h4", "quote": "blockquote", "listbullet": "bullet"}.get(label, "p")
            value = paragraph(node)
            if value:
                blocks.append([kind, value[:MAX_TEXT-size]])
                size += len(value)
        if node.tag.endswith("}tbl"):
            table = []
            for row in node.findall("{*}tr"):
                if len(table) >= 200 or size >= MAX_TEXT:
                    clipped = True
                    break
                values = [paragraph(cell) for cell in row.findall("{*}tc")]
                clipped |= len(values) > MAX_COLS or any(len(v) > MAX_CELL for v in values)
                values = [s[:MAX_CELL] for s in values[:MAX_COLS]]
                size += sum(len(s)+1 for s in values)
                table.append(values)
            blocks.append(["table", table])
    return dict(kind="word", blocks=blocks, clipped=clipped or size > MAX_TEXT)


def deck(package, root, name):
    """Text and positions only. Inherited placeholders get a readable layout."""
    size = package.xml("ppt/presentation.xml").find("{*}sldSz") if "ppt/presentation.xml" in package.names else None
    w = number(size.get("cx"), 0) if size is not None else 0
    h = number(size.get("cy"), 0) if size is not None else 0
    ratio = w / h if w > 0 and h > 0 else 16/9
    shapes = []
    clipped = False
    if root.get("show", "1") in ("0", "false"):
        return dict(kind="deck", shapes=[], tables=[], notes="", hidden=True, clipped=False, ratio=16/9)
    for sp in root.iter("{*}sp"):
        if len(shapes) >= 60:
            clipped = True
            break
        text = "\n".join(paragraph(p) for p in sp.iter("{*}p")).strip()
        if not text:
            continue
        ph = sp.find("{*}nvSpPr/{*}nvPr/{*}ph")
        kind = ph.get("type", "") if ph is not None else ""
        off = sp.find("{*}spPr/{*}xfrm/{*}off")
        ext = sp.find("{*}spPr/{*}xfrm/{*}ext")
        box = None
        if off is not None and ext is not None and w > 0 and h > 0:
            coords = (number(off.get("x"))/w, number(off.get("y"))/h,
                      number(ext.get("cx"))/w, number(ext.get("cy"))/h)
            if all(0 <= n <= 1 for n in coords) and coords[2] > .02 and coords[3] > .02:
                box = [round(n*100, 3) for n in coords]
        clipped |= len(text) > 4000
        shapes.append(dict(title=kind in ("title", "ctrTitle"), center=kind in ("ctrTitle", "subTitle"),
                           text=text[:4000], box=box))
    tables = []
    cells = 0
    for node in root.iter("{*}tbl"):
        if len(tables) >= 6:
            clipped = True
            break
        table = []
        for row in node.findall("{*}tr"):
            values = [paragraph(c) for c in row.findall("{*}tc")[:MAX_COLS + 1]]
            if len(table) >= 200 or cells + len(values) > 1000:
                clipped = True
                break
            cells += len(values)
            clipped |= len(values) > MAX_COLS or any(len(s) > 250 for s in values)
            table.append([s[:250] for s in values[:MAX_COLS]])
        if table:
            tables.append(table)
    notes = "\n".join(speaker_notes(package, name))
    return dict(kind="deck", shapes=shapes, notes=notes[:25_000], tables=tables,
                clipped=clipped or len(notes) > 25_000, ratio=max(.5, min(ratio, 3)))


def preview(data, ext, index):
    with Package(data) as package:
        pages = package.pages(ext)
        valid(pages and 0 <= index < len(pages), "This part of the document is unavailable.")
        label, part = pages[index]
        root = package.xml(part)
        if ext == "xlsx":
            view = grid(cells_in_sheet(root, package.strings(), formulas=True))
        elif ext == "pptx":
            view = deck(package, root, part)
        else:
            view = word(root)
        return dict(view, count=len(pages), label=label)
