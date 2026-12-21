"""On-demand, local text suggestions for a pending image or an unreadable PDF."""

import base64
import os
import shutil
import subprocess
from io import BytesIO
from threading import BoundedSemaphore

from fastapi import HTTPException
from pydantic import Field

from . import brain, previews
from .actions import action, Edit
from .extract import TEXT_LIMIT
from .store import now, require, valid

READERS = BoundedSemaphore(2)


class Pinned(Edit):
    sourceVersion: int = Field(ge=1)
    fileVersion: int = Field(ge=1)


class Request(Pinned):
    index: int = Field(default=0, ge=0, lt=100_000)


class Text(Pinned):
    text: str = Field(min_length=1, max_length=TEXT_LIMIT)


def inputs(ctx, p):
    item = brain.managed(ctx, p.id, "knowledge", p.version)
    source = brain.managed(ctx, item["source"], "source", p.sourceVersion)
    valid(item["state"] == "pending" and not item["text"].strip()
          and source["type"] == "File" and source["enabled"], "Choose an enabled, unread file in To review.")
    file = ctx.get(source["artifact"], "artifact", version=p.fileVersion)
    valid(file["uploaded"] and (file["type"] == "Images" or file["mime"] == "application/pdf")
          and all(item[k] == source[k] == file[k] for k in ("room", "scope", "agent")),
          "Choose an image or PDF with the same audience.")
    return item, source, file


def original(ctx, p):
    _, _, file = inputs(ctx, p)
    binary = ctx.one("SELECT content FROM binaries WHERE entry=?", file["id"])
    valid(binary, "The original file is unavailable.")
    return file["type"], binary[0]


def readable_image(raw):
    from PIL import Image, ImageOps
    # Strip metadata, apply orientation and composite transparent text on white.
    # Only a re-encoded, fixed-size PNG reaches the command-line reader.
    with Image.open(BytesIO(raw), formats=("PNG", "JPEG", "GIF", "WEBP")) as image:
        valid(image.width * image.height <= 32_000_000, "Use a smaller image.")
        animation = getattr(image, "is_animated", False)
        image.thumbnail((2400, 2400))
        bitmap = ImageOps.exif_transpose(image).convert("RGBA")
        white = Image.new("RGB", bitmap.size, "white")
        white.paste(bitmap, mask=bitmap.getchannel("A"))
        pixels = BytesIO()
        white.save(pixels, "PNG", compress_level=2)
        return pixels.getvalue(), animation


def recognize(png):
    executable = shutil.which("tesseract")
    require(executable, "No local text reader is available. Add a description manually.", 503)
    try:
        result = subprocess.run([executable, "stdin", "stdout", "-l", "eng", "--psm", "6"],
                                input=png, timeout=12, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                env={**os.environ, "OMP_THREAD_LIMIT": "1"})
    except subprocess.TimeoutExpired:
        raise HTTPException(408, "Reading took too long. Retry or type the text yourself.") from None
    except OSError:
        raise HTTPException(503, "The local text reader could not start.") from None
    require(not result.returncode, "Check that the local reader has English available.", 503)
    return result.stdout.decode("utf-8", errors="replace").replace("\x00", "").strip()


def suggest(kind, raw, index):
    require(READERS.acquire(timeout=2), "Both readers are busy. Try again shortly.", 503)
    try:
        count, animated = 1, False
        if kind == "Images":
            valid(index == 0, "Choose the first image.")
            png, animated = readable_image(raw)
        else:
            count, png = previews.pdf_page(raw, index)
        text = recognize(png)
        return dict(count=count, index=index, animated=animated, text=text[:TEXT_LIMIT],
                    clipped=len(text) > TEXT_LIMIT, image=base64.b64encode(png).decode("ascii"))
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "This image could not be read. Add a description manually.") from None
    finally:
        READERS.release()


@action("brain.transcribe", Text)
def save(ctx, p):
    item, src, _ = inputs(ctx, p)
    valid("\x00" not in p.text, "Use plain text.")
    # A human can supply or correct the entire text. It is never an attestation
    # that the reader recognized these exact words. The artifact stays unchanged.
    src.update(original=p.text, transcribed=now(), transcriber=ctx.actor,
               notice="Transcription supplied for review. Check it against the original file.")
    ctx.save(src, history=True)
    item.update(text=p.text, reviewed=0, reviewer="", inferred=True)
    return ctx.save(item, history=True)
