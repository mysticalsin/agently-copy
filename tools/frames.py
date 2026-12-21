"""Measure recorded controls at the native viewport using locally available FFmpeg.

Provide each clip as --clip K=/private/path.mov or provide private decoded
frames as --frames /private/path. Without --private-output nothing is saved.
The public table contains measurements only. Timestamps are in seconds from
the start. Bounds are half-open and use logical points at 2x.
"""

import argparse
import io
import os
import subprocess
from pathlib import Path

from PIL import Image

from tools.compare import image, measure, regular_dir

PANEL = (1275, 40, 1656, 1054)
BROWSER = (1175, 40, 1656, 1054)
SETTINGS = (668, 96, 1348, 1054)
ROOM = (603, 354, 1125, 730)
KNOWLEDGE = (1140, 12, 1716, 1072)
AREA = (512, 80, 1512, 900)
FILES = (438, 120, 1460, 430)
SHEET = (1268, 45, 1718, 1105)
TALL_PANEL = (1275, 73, 1656, 1087)
MODELS = (672, 150, 1058, 935)
SAMPLES = {
    "K-business": (.8, AREA),
    "K-customers": (2.6, AREA),
    "K-voice": (3.25, AREA),
    "K-playbooks": (4.1, AREA),
    "K-add-memory": (5.1, KNOWLEDGE),
    "K-add-webpage": (6.05, KNOWLEDGE),
    "K-add-document": (6.78, KNOWLEDGE),
    "K-add-image": (7.6, KNOWLEDGE),
    "K-learnings": (9.6, AREA),
    "K-to-review": (10.85, AREA),
    "K-sources": (12.1, AREA),
    "K-source-dialog": (12.85, (480, 24, 1248, 1060)),
    "K-apps-first": (14.10, (480, 24, 1248, 1060)),
    "K-apps-second": (15.10, (480, 24, 1248, 1060)),
    "K-apps-third": (15.85, (480, 24, 1248, 1060)),
    "K-apps-last": (16.85, (480, 24, 1248, 1060)),
    "M-browse": (.8, (335, 114, 1435, 1030)),
    "M-specialists": (4.6, (335, 120, 1435, 1030)),
    "M-kind": (6.55, FILES),
    "M-made-by": (7.65, FILES),
    "M-list": (8.6, FILES),
    "M-grid": (9.65, FILES),
    "M-brain": (10.6, (436, 72, 1586, 780)),
    "M-people": (11.44, (562, 78, 1462, 525)),
    "N-room": (.95, ROOM),
    "N-participants": (1.95, ROOM),
    "N-empty": (3.4, (836, 460, 1180, 650)),
    "N-hire": (4.72, (573, 403, 1155, 681)),
    "N-preset": (7, (573, 442, 1155, 642)),
    "N-outside": (15.3, (64, 324, 470, 458)),
    "N-card": (17.9, (639, 205, 1089, 880)),
    "N-methods": (18.93, (639, 602, 1089, 854)),
    "N-sign-in": (20, (639, 205, 1089, 880)),
    "T-notifications": (2.4, SETTINGS),
    "T-sounds": (3.55, SETTINGS),
    "T-devices": (4.6, SETTINGS),
    "T-privacy": (6.1, SETTINGS),
    "T-notch-preview": (7.35, SETTINGS),
    "T-notch-options": (8.55, SETTINGS),
    "T-plans-and-keys": (9.5, SETTINGS),
    "T-how-agents-run": (10.6, SETTINGS),
    "T-run-schedules": (11.58, SETTINGS),
    "T-connected-agents": (12.18, SETTINGS),
    "T-agent-dock": (13.0, SETTINGS),
    "T-connections": (14, SETTINGS),
    "P-opencode": (2.78, SHEET),
    "P-key": (5.07, SHEET),
    "P-chatgpt": (10.18, SHEET),
    "P-claude": (12.53, SHEET),
    "P-google": (14.68, SHEET),
    "P-grok": (16.46, SHEET),
    "A-overview": (10.82, PANEL),
    "A-runs-on": (11.75, PANEL),
    "A-model": (14.15, MODELS),
    "A-expanded": (14.9, MODELS),
    "A-thinking": (16.98, PANEL),
    "A-permission": (19.85, PANEL),
    "L-usage": (3.2, TALL_PANEL),
    "L-overview": (7.35, TALL_PANEL),
    "L-runs-on": (8.15, TALL_PANEL),
    "L-model": (12.72, MODELS),
    "L-thinking": (14.7, TALL_PANEL),
    "L-permission": (17.2, TALL_PANEL),
    "R-computer-loading": (2.08, PANEL),
    "R-files-loading": (3.42, PANEL),
    "R-drafts-loading": (4.96, PANEL),
    "R-side-chat-loading": (5.82, PANEL),
    "R-schedules-loading": (8.48, PANEL),
    "A-memory-loading": (2.88, PANEL),
    "A-skills-loading": (4.53, PANEL),
    "A-apps-loading": (9.08, PANEL),
    "R-browser": (1.65, BROWSER),
    "R-computer": (2.75, PANEL),
    "R-files": (4.1, PANEL),
    "R-drafts": (5.3, PANEL),
    "R-side-chat": (6.93, PANEL),
    "R-schedules": (9, PANEL),
    "R-memory": (9.74, PANEL),
    "R-skills": (10.78, PANEL),
    "R-apps": (12.4, PANEL),
    "Q-prefill": (5.2, (384, 900, 1238, 1050)),
    "Q-memory": (7.62, PANEL),
    "Q-side": (11.15, PANEL),
    "Q-menu": (12.1, PANEL),
    "Q-page": (14.5, (296, 40, 1656, 1054)),
    "V-open": (.6, BROWSER),
    "V-closed": (1.8, (296, 40, 1656, 1054)),
    "V-reopened": (3.62, BROWSER),
    "V-computer": (4.68, PANEL),
    "V-files": (5.66, PANEL),
    "X-chat": (.35, (605, 708, 1315, 1078)),
    "X-thinking": (5.8, (605, 750, 1315, 1078)),
}


def native_size(key):
    return 3456, 2234 if key[0] in "LPX" else 2168


def sample(source, stamp, size):
    if not source.is_file():
        raise ValueError("Supply an existing local video.")
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file,pipe", "-threads", "3",
         "-ss", str(stamp), "-noautorotate", "-i", str(source), "-an", "-sn", "-frames:v", "1",
         "-vf", "format=rgb24", "-threads", "2", "-f", "image2pipe", "-vcodec", "bmp", "-"],
        capture_output=True, check=True, timeout=60)
    if not result.stdout:
        raise ValueError("Recording ended before the specified time.")
    return image(io.BytesIO(result.stdout), size)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--renders", type=Path, required=True, help="Gallery at device scale")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--clip", action="append", help="Evidence letter and private path, e.g. R=/private/rail.mov")
    group.add_argument("--frames", type=Path, help="Read the private PNGs from an earlier run")
    parser.add_argument("--private-output", type=Path, help="Optional private frames, blends and diffs outside Git")
    parser.add_argument("--only", nargs="+", choices=SAMPLES, help="Optional subset")
    args = parser.parse_args()
    renders = regular_dir(args.renders)
    out = args.private_output and regular_dir(args.private_output)
    frames = args.frames and regular_dir(args.frames)
    if out:
        os.umask(0o077)
        out.mkdir(mode=0o700, parents=True, exist_ok=True)
    sources = {}
    for entry in args.clip or []:
        key, sep, filename = entry.partition("=")
        if key not in {k[0] for k in SAMPLES} or not sep or not filename or key in sources:
            parser.error("Specify one distinct evidence key per clip")
        sources[key] = regular_dir(Path(filename))
    selected = args.only or [k for k in SAMPLES if frames or k[0] in sources]
    if sources and any(k[0] not in sources for k in selected):
        parser.error("Missing clip for a requested key")
    print("| Key | Seconds | Region in points | Window MAE | Region MAE | Region ≥ 16 | Region ≥ 64 |")
    print("| --- | ---: | --- | ---: | ---: | ---: | ---: |")
    for key in selected:
        stamp, region = SAMPLES[key]
        size = native_size(key)
        original = (image(frames / f"{key}-reference.png", size) if frames else
                    sample(sources[key[0]], stamp, size))
        if out and not frames:
            original.save(out / f"{key}-reference.png")
        build = image(renders / f"{key}.png", size)
        window = (0, 0, size[0]//2, size[1]//2)
        totals = measure(key, original, build, {"Window": window, "Control": region}, out)
        _, _, mean, broad, large = totals[1]
        label = f'<a name="{key.lower()}"></a>[{key}](examples/{key}.png)'
        print(f"| {label} | {stamp:.2f} | {region} | {totals[0][2]:.3f} | "
              f"{mean:.3f} | {broad:.2f}% | {large:.2f}% |", flush=True)


if __name__ == "__main__":
    main()
