"""One PDFium call per short-lived process. Bytes in, page count plus PNG out."""

import math
import os
import struct
import sys


def main():
    if sys.platform.startswith("linux"):
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
        resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        import pypdfium2 as pdf
    except ImportError:
        return 3
    data = sys.stdin.buffer.read(50_000_001)
    if not 0 < len(data) <= 50_000_000:
        return 2
    with pdf.PdfDocument(data) as document:
        index = int(sys.argv[1])
        if not 0 <= index < len(document):
            return 4
        page = document.get_page(index)
        width, height = page.get_size()
        if not all(0 < v <= 30_000 and math.isfinite(v) for v in (width, height)):
            return 2
        pixels = page.render(scale=min(1800/width, 2400/height, 4), draw_annots=False)
        image = pixels.to_pil()
        stream = sys.stdout.buffer
        stream.write(struct.pack("!I", len(document)))
        image.save(stream, "PNG", compress_level=3)
        image.close()
        pixels.close()
        page.close()
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(main())
