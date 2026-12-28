"""Record local UI transitions from disposable, synthetic workspaces.

Use CSS animation times to sample a specific state without treating the time
spent by the screenshot encoder as a measurement of animation smoothness.
Never loads a user file, an existing browser profile or the original clips.
"""

import argparse
from contextlib import ExitStack
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import expect

from tools.compare import regular_dir
from tools.gallery import Studio, ROOT

OUTPUT = ROOT / "docs" / "motion"
# Times relative to V's first visible Browser opening frame, in ms.
OPEN = [0, 17, 42, 58, 75, 92, 117, 133, 150, 192, 208, 225]
# Eleven measured peaks in V. The final frame at 225 ms is a local settling check.
LEVELS = [48, 75, 113, 128, 139, 144, 150, 153, 154, 156, 158]
COMPUTER = [0, 25, 41, 58, 75, 91, 115]
FILES = [0, 17, 33, 50, 92, 115]
CROP = {"x": 1107, "y": 172, "width": 621, "height": 785}


class Recording:
    def __init__(self, studio, name, native=None, clip=None):
        self.page = studio.p
        self.name = name
        self.native = native
        self.clip = clip
        self.images = []
        self.times = []

    def shoot(self, moment):
        assert not self.times or moment > self.times[-1]
        page = self.page
        page.evaluate("() => document.fonts.ready")
        png = page.screenshot(caret="hide", scale="device", clip=self.clip)
        if self.native:
            (self.native / f"{self.name}-{moment:04}.png").write_bytes(png)
        with Image.open(BytesIO(png)) as frame:
            assert frame.size == ((1242, 1570) if self.clip else (3456, 2168))
            rgb = frame.convert("RGB")
        small = rgb.resize((rgb.width // 2, rgb.height // 2), Image.Resampling.LANCZOS)
        self.images.append(small)
        self.times.append(moment)
        return rgb

    def save(self, end):
        assert end > self.times[-1]
        durations = [b - a for a, b in zip(self.times, self.times[1:] + [end])]
        OUTPUT.mkdir(exist_ok=True)
        path = OUTPUT / (self.name + ".webp")
        # Play once. The comparison note links to snapshots of every main state.
        self.images[0].save(path, save_all=True, append_images=self.images[1:],
                            duration=durations, loop=1, lossless=True, method=4)
        with Image.open(path) as encoded:
            assert encoded.size == self.images[0].size
            encoded.seek(encoded.n_frames - 1)
            encoded.load()
            assert encoded.info["timestamp"] + encoded.info["duration"] == end
            print(self.name, encoded.n_frames, "frames", end, "ms", flush=True)


# Click the real buttons, then hold only the transition timeline, keeping
# requests, the worker, accessibility and app event handlers active.
def begin(page, selector):
    return page.evaluate("""async sel=>{
      document.querySelector(sel).click()
      await new Promise(requestAnimationFrame)
      const animations=document.getAnimations()
      for(const a of animations){
        a.pause()
        a.currentTime=0
      }
      return animations.map(a=>a.animationName)
    }""", selector)


def seek(page, ms):
    page.evaluate("""async time=>{
      for(const a of document.getAnimations()) {
        a.pause()
        a.currentTime=time
      }
      await new Promise(requestAnimationFrame)
    }""", ms)


def measure(frame):
    # Average the four physical pixels per point. Interpolating the bright
    # edge of the globe can introduce peaks above the brightest source pixel.
    def region(x1, y1, x2, y2):
        return frame.crop((2*x1, 2*y1, 2*x2, 2*y2)).convert("L").resize((x2-x1, y2-y1), Image.Resampling.BOX)
    strip = region(1656, 110, 1657, 245)
    marker = next((y + 110 for y in range(strip.height) if strip.getpixel((0, y)) > 120), None)
    return region(1400, 513, 1420, 526).getextrema()[1], marker


def rail(studio, native):
    p = studio.p
    studio.prior_day_agents()
    studio.chat()
    item = studio.run("Please prepare a local draft containing only “The window is open. "
                      "Bring a light jacket for the evening.” Ask for my approval before "
                      "creating it. Do not change any other files.", 0)
    studio.advance(item["id"], 1)
    movie = Recording(studio, "rail", native)
    track = []
    for name, start, times, position, top in [
        ("Browser", 0, [225], 415.5, 123),
        ("Browser", 1037, [0], 655.5, None),
        ("Browser", 3220, OPEN, 415.5, 123),
        ("Computer", 4237, COMPUTER, 465.5, 161),
        ("Files", 5020, FILES, 465.5, 199),
    ]:
        effects = begin(p, f'.tool-rail [aria-label="{name}"]')
        if start == 3220:
            assert "browser-enter" in effects, effects
        if top is None:
            expect(p.locator(".panel")).to_have_count(0)
        else:
            assert "indicator" in effects, effects
            expect(p.locator(".panel-heading h3")).to_have_text(name)
            expect(p.locator(".skeleton")).to_have_count(0)
        stop = p.locator('.conversation .composer .send[aria-label="Stop"]')
        bounds = stop.bounding_box()
        assert abs(bounds["y"] + bounds["height"]/2 - 1014) <= 1, bounds
        for offset in times:
            seek(p, offset)
            x = p.locator(".conversation .composer").bounding_box()["x"]
            assert abs(x - position) <= 1, (name, x, position)
            at = start + offset if start else 0
            level, mark = measure(movie.shoot(at))
            if offset == times[-1]:
                assert mark == top, (name, mark, top)
            elif offset > 0:
                assert mark is not None and top <= mark < top + 9, (name, offset, mark)
            print(at, name, x, level, mark, flush=True)
            if start == 3220:
                track.append(level)
    assert len(track) == len(OPEN)
    errors = [abs(actual - target) for actual, target in zip(track, LEVELS)]
    assert max(errors) <= 5, (track, LEVELS)
    assert abs(track[-1] - 159) <= 5, track[-1]
    assert all(a <= b + 2 for a, b in zip(track, track[1:]))
    print("Browser peak error", max(errors), "mean", round(sum(errors) / len(errors), 2))
    assert len(studio.items("job")) == 1
    movie.save(5892)


def floating(studio, native):
    p = studio.p
    studio.prefs(dock=True, notch=False, transient=False, dockY=52)
    studio.navigate("artifacts", ".file-filter")
    movie = Recording(studio, "floating", native, CROP)
    movie.shoot(0)

    def show(time):
        effects = begin(p, '[aria-label="Chat with Linus"]')
        assert "reduce-fade" in effects, effects
        expect(p.locator(".float-chat")).to_be_visible()
        for offset in (0, 30, 60, 90, 120, 150):
            seek(p, offset)
            movie.shoot(time + offset)

    show(700)
    prompt = "Plan a room"
    field = p.locator(".float-chat textarea")
    for count in range(1, len(prompt) + 1):
        field.fill(prompt[:count])
        movie.shoot(1330 + count * 66)
    job = studio.run(prompt, 0, surface=".float-chat")
    movie.shoot(2480)
    studio.advance(job["id"], 1, ".float-chat")
    movie.shoot(2890)
    done = studio.advance(job["id"], 1, ".float-chat")
    assert done["status"] == "completed" and len(done["steps"]) == 4
    expect(p.locator(".float-chat .response li")).to_have_count(4)
    movie.shoot(3630)
    p.locator(".float-chat .steps button").click()
    expect(p.locator(".float-chat .steps ol li")).to_have_count(4)
    movie.shoot(5510)
    studio.click("Close floating chat")
    expect(p.locator(".float-chat")).to_have_count(0)
    movie.shoot(6930)
    show(7650)
    expect(p.locator(".float-chat .turn")).to_have_count(1)
    expect(p.locator(".float-chat .response li")).to_have_count(4)
    assert len(studio.items("job")) == 1
    movie.save(9750)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, help="Directory outside Git for 2× application screenshots.")
    parser.add_argument("scenes", nargs="*")
    args = parser.parse_args()
    if args.native:
        args.native = regular_dir(args.native)
        args.native.mkdir(parents=True, exist_ok=True)
    scenes = {"rail": rail, "floating": floating}
    if not set(args.scenes) <= set(scenes):
        parser.error("Choose rail or floating.")
    for key in args.scenes or scenes:
        with ExitStack() as stack:
            studio = Studio(stack, None, False)
            scenes[key](studio, args.native)
            if studio.errors:
                raise RuntimeError(studio.errors)


if __name__ == "__main__":
    main()
