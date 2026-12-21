"""Exercise comparison math with synthetic pixels, independent of any user capture."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from tools.compare import ROOT, image, measure, regular_dir
from tools.frames import SAMPLES, native_size


class Comparisons(unittest.TestCase):
    def setUp(self):
        self.base = Image.new("RGB", (4, 2))
        self.render = self.base.copy()
        for i, value in enumerate([0, 15, 16, 64]):
            self.render.putpixel((i, 0), (value, 0, 0))

    def test_equal_scale_bounds_channels_mask_and_peak_thresholds(self):
        regions = {"all": (0, 0, 2, 1), "right": (1, 0, 2, 1)}
        with patch("tools.compare.REDACTIONS", {"sample": [(0, 0, 1, 1)]}):
            masked = measure("sample", self.base, self.render, regions)
            raw = measure("other", self.base, self.render, regions)
        self.assertEqual(masked[0][1:], masked[1][1:])
        self.assertEqual(masked[0][1:], (4, 80/12, 50, 25))
        self.assertEqual(raw[1], masked[1])
        self.assertEqual(raw[0], ("all", 8, 95/24, 25, 12.5))
        with self.assertRaises(ValueError):
            measure("other", self.base, self.render, {"bad": (-1, 0, 1, 1)})
        with self.assertRaises(ValueError):
            measure("other", self.base, self.render.convert("RGBA"), regions)
        with self.assertRaises(ValueError):
            measure("other", self.base, self.render.resize((8, 4)), regions)
        with patch("tools.compare.REDACTIONS", {"sample": [(0, 0, 2, 1)]}):
            with self.assertRaisesRegex(ValueError, "fully redacted"):
                measure("sample", self.base, self.render, regions)

    def test_size_and_private_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            png = Path(tmp) / "outside.png"
            self.base.save(png)
            with self.assertRaisesRegex(ValueError, "actual viewport"):
                image(png)
            self.assertEqual(image(png, self.base.size).size, self.base.size)
            shortcut = Path(tmp) / "shortcut"
            shortcut.symlink_to(ROOT, target_is_directory=True)
            for directory in [ROOT, ROOT / "docs", shortcut / "private"]:
                with self.assertRaisesRegex(ValueError, "outside Git"):
                    regular_dir(directory)
            self.assertEqual(regular_dir(png), png.resolve())

    def test_each_recording_has_a_matching_public_scene_and_native_region(self):
        self.assertEqual({key[0] for key in SAMPLES}, set("KMTALPNQRVX"))
        for key, (seconds, (x0, y0, x1, y1)) in SAMPLES.items():
            with self.subTest(key=key):
                self.assertGreater(seconds, 0)
                width, height = native_size(key)
                self.assertTrue(0 <= x0 < x1 <= width / 2 and 0 <= y0 < y1 <= height / 2)
                with Image.open(ROOT / "docs" / "examples" / (key + ".png")) as example:
                    self.assertEqual(example.size, (width // 2, height // 2))
