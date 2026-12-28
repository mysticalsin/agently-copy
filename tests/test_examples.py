"""Check the public reproductions and their index without any private reference files."""

import re
import struct
import unittest
from pathlib import Path

from PIL import Image

from tools.evidence import BY_KEY, FEATURES, evidence

DOCS = Path(__file__).resolve().parents[1] / "docs"


class GitExamples(unittest.TestCase):
    def test_motion_examples_decode_at_their_documented_sizes_and_times(self):
        gallery = (DOCS / "EXAMPLES.md").read_text()
        scenes = {
            "rail": ((1728, 1084), 5892, {0, 1037, 3220, 4237, 5020}),
            "floating": ((621, 785), 9750, {0, 700, 3630, 5510, 6930, 7650}),
        }
        for name, (size, duration, states) in scenes.items():
            with self.subTest(name=name):
                path = f"motion/{name}.webp"
                self.assertIn(f"]({path})", gallery)
                with Image.open(DOCS / path) as movie:
                    self.assertEqual(movie.format, "WEBP")
                    self.assertEqual(movie.size, size)
                    self.assertEqual(movie.info["loop"], 1)
                    self.assertFalse({"exif", "xmp", "icc_profile"}.intersection(movie.info))
                    timeline = set()
                    elapsed = 0
                    for index in range(movie.n_frames):
                        movie.seek(index)
                        movie.load()
                        self.assertEqual(movie.info["timestamp"], elapsed)
                        timeline.add(elapsed)
                        self.assertGreater(movie.info["duration"], 0)
                        elapsed += movie.info["duration"]
                    self.assertTrue(states.issubset(timeline), timeline)
                    self.assertEqual(elapsed, duration)

    def test_reference_scenes_are_listed_with_original_build_images(self):
        md = (DOCS / "EXAMPLES.md").read_text()
        rows = re.findall(r"^\| ([\w-]+) \| \[.+?\]\(examples/([\w-]+)\.png\) \|", md, re.M)
        self.assertEqual(len(rows), len(dict(rows)))
        files = {f.stem: f for f in (DOCS / "examples").glob("*.png")}
        self.assertEqual({key for key, _ in rows}, files.keys())
        self.assertEqual(set(BY_KEY), set(files))
        self.assertEqual(sum(len(keys.split()) for keys in FEATURES.values()), len(files))
        matrix = (DOCS / "PARITY.md").read_text()
        frames = (DOCS / "FRAMES.md").read_text()
        for key, feature in BY_KEY.items():
            self.assertIn(f"{evidence(key)} | [{feature}](PARITY.md#{feature.lower()})", md)
            self.assertIn(f'<a name="{feature.lower()}"></a>{feature} |', matrix)
            if "FRAMES.md" in evidence(key):
                self.assertIn(f'<a name="{key.lower()}"></a>', frames)
        self.assertTrue(set("HBCSKMTALPNQRVFXWU") <= {key.split("-")[0] for key in files})
        self.assertTrue({"X-chat", "X-thinking", "F-detail", "U-report", "U-denied"} <= files.keys())
        self.assertIn(f"[{len(files)} example screenshots]", (DOCS.parent / "README.md").read_text())
        for key, name in rows:
            self.assertEqual(key, name)
            data = files[key].read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            dims = struct.unpack(">II", data[16:24])
            crops = {"F-detail": [(621, 785)], "U-window": [(456, 560)]}
            self.assertIn(dims, crops.get(key, [(1728, 1084), (1728, 1117)]))
            # No EXIF, annotations, browser metadata or additional data after IEND.
            pos = 8
            tags = []
            while pos < len(data):
                tags.append(data[pos + 4:pos + 8])
                size = int.from_bytes(data[pos:pos + 4], "big")
                pos += size + 12
            self.assertEqual(len(data), pos)
            self.assertEqual(tags[-1], b"IEND")
            self.assertFalse(set(tags) & {b"eXIf", b"tEXt", b"zTXt", b"iTXt"})
