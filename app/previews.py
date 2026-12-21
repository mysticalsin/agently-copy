"""Render uploads on demand. The web process never runs an embedded document."""

import base64
import csv
import io
import struct
import subprocess
import sys
from pathlib import Path
from threading import BoundedSemaphore
from zipfile import ZipFile

from fastapi import HTTPException

from . import office
from .store import require, valid

PDF_SCRIPT = Path(__file__).with_name("pdf_view.py")
RENDERERS = BoundedSemaphore(2)
FORMATS = {"pdf", "pages", "docx", "pptx", "xlsx", "csv", "tsv"}


def format_of(file):
    return file.get("fileFormat") or ("pdf" if file["mime"] == "application/pdf" else
                                      Path(file["name"]).suffix.lower().lstrip("."))


def pdf_page(raw, index):
    try:
        result = subprocess.run([sys.executable, "-I", str(PDF_SCRIPT), str(index)],
                                input=raw, timeout=9, stderr=subprocess.DEVNULL, stdout=subprocess.PIPE)
    except subprocess.TimeoutExpired:
        raise HTTPException(408, "This page took too long to render. Try the text view.") from None
    require(result.returncode != 3, "PDF rendering is unavailable on this computer.", 503)
    valid(result.returncode != 4, "Choose a page in this document.")
    valid(result.returncode == 0 and result.stdout[4:12] == b"\x89PNG\r\n\x1a\n",
          "Unable to open this PDF. Check that it is readable and unlocked.")
    return struct.unpack("!I", result.stdout[:4])[0], result.stdout[4:]


def preview(file, data, index):
    ext = format_of(file)
    valid(file["uploaded"] and ext in FORMATS, "No formatted preview for this file.")
    valid(0 <= index < 100_000, "Choose a page in this file.")
    require(RENDERERS.acquire(timeout=3), "The document reader is busy. Try again.", 503)
    try:
        if ext in {"pdf", "pages"}:
            if ext == "pages":
                with ZipFile(io.BytesIO(data)) as archive:
                    info = archive.getinfo("QuickLook/Preview.pdf")
                    valid(info.file_size < 20_000_000, "This embedded preview is too large.")
                    data = archive.read(info)
            count, raw = pdf_page(data, index)
            return dict(kind="pdf", count=count, image=base64.b64encode(raw).decode("ascii"))
        if ext in {"csv", "tsv"}:
            valid(index == 0, "Choose the first sheet.")
            source = io.TextIOWrapper(io.BytesIO(data), encoding="utf-8-sig", newline="")
            rows = csv.reader(source, delimiter="," if ext == "csv" else "\t")
            return dict(office.grid((i, row, False) for i, row in enumerate(rows, 1)), count=1)
        return office.preview(data, ext, index)
    except HTTPException:
        raise
    except Exception:
        # Corrupt files may include private information in their error messages.
        raise HTTPException(422, "Can’t format this document. Try the text view or download.") from None
    finally:
        RENDERERS.release()
