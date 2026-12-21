"""Measure native screenshots against private, equal-size references.

By default the only output is a table of aggregate errors. Private images, blends
and difference maps must stay outside the repository. Never rescale for a match.
"""

import argparse
import os
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SIZE = (3456, 2168)
REGIONS = {
    "H": {"Roster": (48, 40, 296, 410), "Header": (296, 40, 1655, 88),
          "Intro": (660, 600, 1292, 840), "Welcome": (644, 840, 1306, 932),
          "Composer": (648, 950, 1302, 1048), "Rail": (1655, 40, 1720, 1054)},
    "B": {"Browser": (1175, 40, 1656, 1054), "Address": (1175, 88, 1656, 124),
          "Globe and guidance": (1188, 472, 1644, 660), "Composer": (410, 950, 1060, 1048)},
    "C": {"Page controls": (48, 40, 1720, 96), "Greeting": (72, 96, 700, 198),
          "Work cards": (72, 200, 1687, 636), "Timeline": (72, 648, 1687, 832),
          "Lower widgets": (72, 872, 1687, 1054)},
    "S": {"Search and list": (48, 40, 296, 635), "Themes": (668, 232, 1348, 414),
          "Colour and text": (668, 486, 1348, 910)},
}
# Logical bounding box of the black redaction in the supplied Canvas. Visible
# differences in names, clocks, icons, content and available features still count.
REDACTIONS = {"C": [(258, 106, 340, 153)]}


def regular_dir(directory):
    path = directory.resolve()
    if path.is_relative_to(ROOT):
        raise ValueError("Keep reference material and private comparison data outside Git.")
    return path


def image(path, size=SIZE):
    with Image.open(path) as original:
        if original.size != size:
            raise ValueError(f"Expected {size}, received {original.size}. Match the actual viewport and scale.")
        return original.convert("RGB")


def pixels(box):
    x0, y0, x1, y1 = box
    return (slice(2*y0, 2*y1), slice(2*x0, 2*x1))


def compare(key, original, rendered, output=None):
    a, b = image(original), image(rendered)
    regions = {"Window": (0, 0, 1728, 1084), "Top bar": (0, 0, 1728, 40), **REGIONS[key]}
    return measure(key, a, b, regions, output)


def measure(key, a, b, regions, output=None):
    if a.size != b.size or a.mode != "RGB" or b.mode != "RGB":
        raise ValueError("Inputs must be equal-sized RGB images.")
    mask = np.ones((a.height, a.width), dtype=bool)
    for box in REDACTIONS.get(key, ()):
        mask[pixels(box)] = False
    diff = np.abs(np.asarray(a).astype(np.int16) - np.asarray(b)).astype(np.uint8)
    if output:
        diff[~mask] = 0
        Image.blend(a, b, .5).save(output / f"{key}-blend.png")
        # Gains are for private inspection only. Metrics use raw arithmetic RGB.
        Image.fromarray(diff).point(lambda v: min(255, v*4)).save(output / f"{key}-diff.png")
    peak = diff.max(axis=2)
    stats = []
    for title, bounds in regions.items():
        x0, y0, x1, y1 = bounds
        if not (0 <= x0 < x1 <= a.width // 2 and 0 <= y0 < y1 <= a.height // 2):
            raise ValueError("Region outside the logical viewport.")
        region = pixels(bounds)
        visible = mask[region]
        if not visible.any():
            raise ValueError("Cannot compare a fully redacted region.")
        errors = peak[region][visible]
        stats.append((title, len(errors), float(diff[region][visible].mean()),
                      float(100*(errors >= 16).mean()), float(100*(errors >= 64).mean())))
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--renders", type=Path, required=True, help="Private --native capture directory")
    parser.add_argument("--private-output", type=Path, help="Optional, out of tree only")
    for key in REGIONS:
        parser.add_argument("--" + key, type=Path, help="Original PNG for " + key)
    args = parser.parse_args()
    renders = regular_dir(args.renders)
    selected = {k: v for k in REGIONS if (v := getattr(args, k))}
    if not selected:
        parser.error("Supply at least one original PNG with --H, --B, --C or --S")
    out = args.private_output and regular_dir(args.private_output)
    if out:
        os.umask(0o077)
        out.mkdir(mode=0o700, parents=True, exist_ok=True)
    print("| Key | Region | Pixels | Mean absolute channel error | Max channel error ≥ 16 | ≥ 64 |")
    print("| --- | --- | ---: | ---: | ---: | ---: |")
    for key, reference in selected.items():
        regular_dir(reference)
        for title, n, mae, broad, large in compare(key, reference, renders / (key + ".png"), out):
            print(f"| {key} | {title} | {n:,} | {mae:.3f} | {broad:.2f}% | {large:.2f}% |")


if __name__ == "__main__":
    main()
