"""Local, bounded extraction. Uploaded HTML and source code stay inert text."""

from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import re

from .store import valid

MB = 1_000_000
TEXT_LIMIT = 250_000
IMAGE = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
         "gif": "image/gif", "webp": "image/webp"}
AUDIO = {"mp3": "audio/mpeg", "m4a": "audio/mp4", "wav": "audio/wav",
         "ogg": "audio/ogg", "flac": "audio/flac", "aac": "audio/aac"}
VIDEO = {"mp4": "video/mp4", "m4v": "video/mp4", "webm": "video/webm",
         "mov": "video/quicktime", "ogv": "video/ogg"}
DOC = {"pdf", "docx", "pptx", "xlsx", "pages", "doc", "ppt", "xls", "odt", "rtf"}
TEXT = set("csv tsv md txt json yaml yml html htm xml svg css js ts jsx tsx cpp h c go py "
           "rb java swift sql sh rs log toml ini scala kt lua php vue svelte patch tex".split())


def filename(name):
    valid(isinstance(name, str) and 0 < len(name.strip()) <= 180 and name.strip() not in (".", "..")
          and not re.search(r'[/\\\x00-\x1f\x7f]', name), "Use a simple file name without folders.")
    return name.strip()


class Words(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ignored = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template", "noscript"):
            self.ignored += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template", "noscript") and self.ignored:
            self.ignored -= 1

    def handle_data(self, data):
        if not self.ignored and data.strip():
            self.parts.append(data.strip())


def web_text(text):
    doc = Words()
    doc.feed(text)
    doc.close()
    return "\n".join(doc.parts)


def read_image(data):
    from PIL import Image
    with Image.open(BytesIO(data), formats=("PNG", "JPEG", "GIF", "WEBP")) as im:
        valid(im.width * im.height <= 32_000_000, "Use an image under 32 megapixels.")
        im.verify()
        return Image.MIME[im.format]


def office_rows(data, ext):
    """Extract plain visible text without following document references."""
    from lxml import etree
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    with ZipFile(BytesIO(data)) as archive:
        valid(len(archive.infolist()) <= 3000 and
              sum(i.file_size for i in archive.infolist()) <= 75 * MB, "This document is too large.")
        pattern = {"docx": r"word/document.xml", "pptx": r"ppt/slides/slide\d+.xml",
                   "xlsx": r"xl/worksheets/sheet\d+.xml", "odt": "content.xml"}[ext]
        names = [n for n in archive.namelist() if re.fullmatch(pattern, n)]
        strings = []
        if ext == "xlsx" and "xl/sharedStrings.xml" in archive.namelist():
            source = etree.fromstring(archive.read("xl/sharedStrings.xml"), parser)
            strings = ["".join(si.itertext()) for si in source.findall("{*}si")]
        for name in sorted(names, key=lambda x: (len(x), x)):
            root = etree.fromstring(archive.read(name), parser)
            if ext == "xlsx":
                for row in root.iter("{*}row"):
                    cells = []
                    for cell in row.findall("{*}c"):
                        value = cell.findtext("{*}v", "")
                        if cell.get("t") == "s":
                            value = strings[int(value)]
                        if cell.get("t") == "inlineStr":
                            value = "".join(cell.itertext())
                        cells.append(value)
                    yield "\t".join(cells)
            else:
                for para in root.iter("{*}p"):
                    if ext == "odt":
                        yield "".join(para.itertext())
                    else:
                        yield "".join(node.text or "" for node in para.iter("{*}t"))


def extract_document(data, ext):
    if ext == "pdf":
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            return
        for page in reader.pages[:150]:
            yield page.extract_text() or ""
    elif ext in ("docx", "xlsx", "pptx", "odt"):
        yield from office_rows(data, ext)
    elif ext == "pages":
        with ZipFile(BytesIO(data)) as z:
            if "QuickLook/Preview.pdf" in z.namelist() and z.getinfo("QuickLook/Preview.pdf").file_size < 20 * MB:
                yield from extract_document(z.read("QuickLook/Preview.pdf"), "pdf")


def inspect(name, data, purpose):
    ext = Path(filename(name)).suffix.lower().lstrip(".")
    limit = {"chat": 10, "brain": 50, "library": 50}[purpose] * MB
    if ext in IMAGE:
        limit = min(limit, {"chat": 5, "brain": 3.75, "library": 50}[purpose] * MB)
    valid(0 < len(data) <= limit, f"Choose a nonempty file up to {limit / MB:g} MB.")
    result = dict(text="", notice="", mime="application/octet-stream", size=len(data))
    if ext in IMAGE:
        try:
            mime = read_image(data)
        except Exception:
            valid(False, "This image can’t be decoded. Try a smaller PNG, JPEG, GIF, or WebP.")
        valid(mime == IMAGE[ext], "Check the image extension.")
        result.update(type="Images", mime=mime)
    elif ext in AUDIO or ext in VIDEO:
        valid(purpose != "brain", "Add a document, note or image to the Brain.")
        result.update(type="Audio" if ext in AUDIO else "Video", mime=(AUDIO | VIDEO)[ext])
    elif ext in DOC:
        result.update(type="Documents", mime="application/pdf" if ext == "pdf" else result["mime"])
        try:
            length, parts = 0, []
            for line in extract_document(data, ext):
                parts.append(line)
                length += len(line) + 1
                if length > TEXT_LIMIT:
                    break
            result["text"] = "\n".join(parts).strip()
        except Exception:
            result["notice"] = "Unable to extract text. Check the format or add a note."
    elif ext in TEXT or not ext:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeError:
            valid(False, "Use UTF-8 text.")
        valid("\x00" not in text, "Use a plain text file.")
        if ext in ("html", "htm") and purpose == "brain":
            text = web_text(text)
        result.update(type="Text and code", text=text, mime="text/plain")
    else:
        valid(False, "This file type is unavailable.")
    if len(result["text"]) > TEXT_LIMIT:
        result.update(text=result["text"][:TEXT_LIMIT], notice="Only the first 250,000 characters are searchable.")
    if result["type"] == "Documents" and not result["text"]:
        result["notice"] = "No readable text. Download the file or add a note."
    return result
