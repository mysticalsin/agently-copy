# Visual checks

## Method

- The four private Mac 0.1.65 PNGs and the local Chromium screenshots each measured 3456 × 2168. The local browser ran at 1728 × 1084, device scale 2, Graphite, default text. Engine used for this pass was Chromium 156.0.8078.79 built on Debian GNU/Linux 13 (trixie). Platform and type rendering differ. Same-platform validation is open.
- Browser rendering, real localhost API responses and a disposable SQLite workspace produced the [public examples](EXAMPLES.md). The four comparison inputs from the build were captured at full device scale. Public thumbnails are captured separately at CSS scale. No resampling, offsets, registration or post-processing were applied before scoring.
- The script compares encoded RGB values. Mean absolute error averages absolute differences across channels and pixels on a 0–255 scale. The last columns count pixels with at least one channel differing by the indicated amount. The single masked rectangle covers the Canvas redaction at logical [258,106] to [340,153], excluding 15,416 pixels. All other differences count, including the time, name, supplied model choice, local-only descriptions, original faces and differing message text.
- Private 50% blends and 4× absolute-difference maps were inspected. They must remain out of Git. Most pixels are flat fills, which makes aggregate error look small even when text is different. The table measures rendering error. It does not measure functionality, accessibility or percentage of product parity.

See also the [92 measured recording frames](FRAMES.md), including transient panels and model search.

## Original still comparison

These measurements predate the rail correction below. The private PNGs and clips were unavailable in the resumed workspace. The refreshed gallery reflects the current build. The original whole-window scores have not been recomputed.

| Key | Region | Pixels | Mean absolute channel error | Max channel error ≥ 16 | ≥ 64 |
| --- | --- | ---: | ---: | ---: | ---: |
| H | Window | 7,492,608 | 1.535 | 1.36% | 0.86% |
| H | Top bar | 276,480 | 1.902 | 1.80% | 0.84% |
| H | Roster | 367,040 | 5.027 | 4.94% | 2.57% |
| H | Header | 260,928 | 3.195 | 2.41% | 1.60% |
| H | Intro | 606,720 | 4.766 | 4.58% | 3.10% |
| H | Welcome | 243,616 | 14.060 | 10.32% | 8.21% |
| H | Composer | 256,368 | 2.687 | 2.63% | 1.45% |
| H | Rail | 263,640 | 2.156 | 2.42% | 1.55% |
| B | Window | 7,492,608 | 1.996 | 1.76% | 1.16% |
| B | Top bar | 276,480 | 1.892 | 1.80% | 0.84% |
| B | Browser | 1,950,936 | 1.797 | 1.61% | 1.13% |
| B | Address | 69,264 | 2.588 | 3.15% | 0.85% |
| B | Globe and guidance | 342,912 | 7.897 | 7.15% | 5.31% |
| B | Composer | 254,800 | 2.700 | 2.65% | 1.46% |
| C | Window | 7,477,192 | 2.057 | 1.71% | 1.07% |
| C | Top bar | 276,480 | 1.927 | 1.80% | 0.84% |
| C | Page controls | 374,528 | 2.203 | 1.68% | 1.17% |
| C | Greeting | 240,808 | 8.365 | 7.31% | 5.76% |
| C | Work cards | 2,816,560 | 1.926 | 1.94% | 1.20% |
| C | Timeline | 1,188,640 | 2.603 | 1.57% | 0.85% |
| C | Lower widgets | 1,175,720 | 2.212 | 1.87% | 1.16% |
| S | Window | 7,492,608 | 1.850 | 1.74% | 1.03% |
| S | Top bar | 276,480 | 2.073 | 2.05% | 0.84% |
| S | Search and list | 590,240 | 4.536 | 4.31% | 2.90% |
| S | Themes | 495,040 | 3.254 | 4.37% | 1.54% |
| S | Colour and text | 1,153,280 | 5.651 | 5.28% | 3.36% |

The initial window errors were 1.611 for H, 2.062 for B, 2.250 for C and 2.020 for S. Changes included search centering and tracking, lead and roster alignment, agent heading and introduction spacing, Canvas empty-state baselines, timeline badges and appearance typography. A first adjustment to the lead card moved the whole roster down, worsening its error from 5.466 to 6.400. Shifting the text inside the card instead brought that region to 5.030. Results are specific to the capture environment and fixture date.

The welcome and Browser copy are intentionally different to describe available capabilities. The Mac service and model labels are absent from the build when unavailable. The logo, agent art, calendar glyph and connector symbols are original approximations. Native fonts, graphics, caret and pointer behavior, corner shapes, shadows, scrollbars, transitions outside V and the populated states need more evidence.

## Motion and dimensions

- [Geometry checks](../tests/test_geometry.py) assert window, roster, chat cap, panel bounds, composer, rail centers, settings cards and each Canvas widget within 1 to 1.5 logical points. This does not guarantee subpixel edge or text matching.
- V showed the content recentered on the first observed frame. The Browser globe’s video levels rose from 48 to 158 over 208 ms, with estimated floor 27 and settled 159. A 225 ms opacity curve from 0.16 through cubic-bezier(0.26, 0.82, 0.19, 0.92) approximates that ramp. The test seeks the browser animation at 11 measured relative times and checks predicted levels within 3 codes, and checks open, closed and switched geometry at the first animation frame. This is a computed style check. Frame delivery, compositor blending, grading and macOS timing remain unverified.
- F has an inline-only reference. The [local crop](examples/F-detail.png) uses 621 × 785 at CSS scale, outer card 380 × 540, 20-point side inset, 340 × 48 focusable composer, 56 × 104 dock and 10-point gap. Dock tests exercise both edges and top clamping. No F pixel comparison or OS overlay is implied.
- Video walkthroughs other than V support control observations and approximate positions. See [reference ledger](REFERENCE.md). The gallery recreates keyframes using local states and synthetic prompts. There is no full-video equivalence test.

### Watch the local runs

| Example | Playback | What the check demonstrates |
| --- | --- | --- |
| [Switching the right rail](motion/rail.webp) | 5.892 seconds, 1728 × 1084 | One running task. Browser closes at 1.037 s and reopens at 3.220 s, then Computer at 4.237 s and Files at 5.020 s. See [open](examples/V-open.png), [closed](examples/V-closed.png), [Computer](examples/V-computer.png) and [Files](examples/V-files.png). |
| [A floating Linus conversation](motion/floating.webp) | 9.750 seconds, 621 × 785 | Open, type a prompt, submit, see four questions, inspect four steps, close and reopen the same turn. Only the [resting layout](examples/F-detail.png) has a reference. All timing for this example is a local choice. |

Both examples use an isolated database, the real composer and worker, and synthetic text. The recorder seeks CSS animations and holds selected states. This controls sampling even when screenshot capture takes longer than the transition. Playback speed and frame delivery on a Mac remain unverified.

The original two-point selection mark was clipped to one point. The new full-window raster check finds the four bright columns starting at x = 1655.5 points, with the Browser mark at y = 123 through 140.5. At 2× this covers 4 × 36 physical pixels. The recorder checks that the mark is visible at the first positive sample after each switch and that it settles at the measured height. On short windows the mark sits inside the scrolling rail. An ordinary job refresh no longer replays the entry animation.

The recorder also checks the rendered Browser globe against the eleven levels preserved in [the measurement ledger](REFERENCE.md#measurements). It samples a 20 × 13 point region starting at (1400, 513), averages each 2 × 2 block of grayscale pixels and takes the peak. Over the first 208 ms, the measured mean absolute difference was **1.55** and the maximum was **3** on a 0–255 scale. The five-level tolerance is a local regression threshold. This result describes the globe sample alone.

## Reproduce

Run from the repository root. Supply an existing Chromium binary with the CHROMIUM environment variable if needed. These paths are placeholders for authorized private images and directories outside the repository.

```sh
python3 -m unittest -v tests.test_geometry tests.test_panels_ui tests.test_examples
python3 -m tools.motion
# The commands below require the original private PNGs.
python3 -m tools.gallery --private-only --native "$OUTPUT" reference
python3 -m tools.compare --renders "$OUTPUT" --private-output "$OVERLAYS" \
  --H "$CHAT_PNG" --B "$BROWSER_PNG" --C "$CANVAS_PNG" --S "$APPEARANCE_PNG"
```

The comparison fails on any mismatched raster. Keeping an authorized copy on a Mac and capturing this build there with matching scale, window size, date, font and identical synthetic content is still required for a Mac-to-Mac result.
