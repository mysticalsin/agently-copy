"""Reference-derived tolerances in logical points, Chromium at device scale 2."""

import struct
from io import BytesIO

from PIL import Image
from playwright.sync_api import expect

from tests.ui_base import BrowserCase


class Geometry(BrowserCase):
    def setUp(self):
        super().setUp()
        self.p = self.new_tab(width=1728, height=1084, scale=2)
        self.seed()
        self.server.act(self.wid, "agent.hire", name="Research partner",
                        face="search", purpose="Research in the local workspace.")
        self.p.reload()
        self.p.locator(".roster-row").click()
        expect(self.p.locator(".heading-agent")).to_contain_text("Research partner")

    def box(self, selector, expected, tolerance=1):
        el = self.p.locator(selector).first
        expect(el).to_be_visible()
        # Resolve and measure in the same browser task. A status refresh can
        # replace a previously resolved DOM node between the two operations.
        rect = self.p.evaluate("sel => document.querySelector(sel).getBoundingClientRect().toJSON()", selector)
        for field, target in zip(("x", "y", "width", "height"), expected):
            if target is not None:
                self.assertAlmostEqual(rect[field], target, delta=tolerance, msg=f"{selector} {field}: {rect}")

    def test_window_chat_browser_canvas_and_appearance(self):
        self.assertEqual(struct.unpack(">II", self.p.screenshot()[16:24]), (3456, 2168))
        self.box(".top", (0, 0, 1728, 40))
        self.box(".omni", (684, 6, 360, 28))
        self.box(".nav-rail", (0, 40, 48, 1014))
        self.box(".statusbar", (0, 1054, 1728, 30))
        self.box(".side-list", (48, 40, 248, 1014))
        self.box(".lead-card", (56, 48, 232, 110))
        self.box(".roster-row", (56, None, 232, 51))
        self.box(".chat-title", (296, 40, 1359, 48))
        self.box(".composer", (655, 958, 640, 82))
        self.box(".tool-rail", (1655, 40, 65, 1014))
        icons = self.p.locator(".tool-rail button").evaluate_all(
            "buttons => buttons.map(b => b.getBoundingClientRect().y + b.offsetHeight/2)")
        self.assertEqual(len(icons), 12)
        for actual, y in zip(icons, (66, 132, 170, 208, 246, 284, 347, 385, 423, 461, 987, 1025)):
            self.assertAlmostEqual(actual, y, delta=1)
        self.click("Browser")
        self.box(".panel", (1175, 40, 481, 1014))
        self.box(".address label", (1300, 88, 340, 32))
        self.box(".composer", (415.5, 958, 640, 82))
        self.box(".browser-foot", (1176, 1016, 480, 38))
        self.click("Computer")
        self.box(".panel", (1275, 40, 381, 1014))
        self.box(".composer", (465.5, 958, 640, 82))
        self.click("Canvas")
        self.box(".frame:has([data-widget])", (48, 40, 1672, 1014))
        for title, geometry in {
            "Needs you": (72, 200, 666, 436),
            "Working now": (750, 200, 530, 436),
            "Handled": (1292, 200, 395, 212),
            "Site health": (1292, 424, 395, 212),
            "Today": (72, 648, 1614, 184),
            "Schedules": (72, 872, 666, 212),
            "Brain": (750, 872, 937, 212)
        }.items():
            self.box(f'[data-widget="{title}"]', geometry, 1.5)
        self.click("Settings")
        self.click("Appearance")
        expect(self.p.locator(".looks")).to_be_visible()
        self.box(".settings-page", (668, 40, 680, None))
        self.box(".settings-menu .search-field", (50, 52, 234, 36))
        self.box(".looks .setting-box", (668, 232, 680, 182))
        self.box(".colours .setting-box", (668, 486, 680, 424))

    def test_scrolled_sections_notch_previews_and_keyboard_focus(self):
        page = self.p
        page.emulate_media(reduced_motion="reduce")
        self.click("Settings")
        self.click("Notifications")
        bar = page.get_by_role("navigation", name="Sections")
        title = page.locator(".jump-title")
        expect(title).to_be_hidden()
        sounds = bar.get_by_role("button", name="Sounds")
        sounds.press("Enter")
        expect(title).to_be_visible()
        expect(title).to_have_text("Notifications")
        expect(sounds).to_have_attribute("aria-current", "location")
        expect(page.locator(".setting-block").last).to_be_focused()
        self.box(".jump", (668, 40, 680, 48), 1.5)
        self.box(".setting-block:last-of-type .setting-box", (668, 834, 680, 140), 2)
        page.locator(".setting-scroll").evaluate("el=>el.scrollTo(0, 0)")
        expect(title).to_be_hidden()
        expect(bar.locator("[aria-current]")).to_have_count(0)

        self.click("Notch")
        expect(page.get_by_role("slider", name="Width", exact=True)).to_be_disabled()
        self.box(".notch-previews>div:first-child .screen", (684, 346, 318, 112), 2)
        self.box(".notch-previews>div+div .screen", (1014, 346, 318, 112), 2)
        self.box(".notch-previews>div:first-child .capsule", (757, 346, 172, 30), 2)
        self.box(".notch-previews>div+div .capsule", (1098, 372, 150, 24), 2)
        page.locator(".setting-scroll").evaluate("el=>el.scrollTop=288")
        self.box(".notch-adjust .setting-block:nth-child(3) .setting-box", (668, 904, 680, 70), 4)

        self.click("How agents run")
        schedules = bar.get_by_role("button", name="Schedules")
        schedules.press("Space")
        expect(title).to_have_text("How agents run")
        expect(schedules).to_have_attribute("aria-current", "location")
        self.box(".setting-block:last-of-type .setting-box", (668, 904, 680, 70), 2)
        self.assertGreater(page.locator(".setting-block:last-of-type svg use")
                           .evaluate("el=>el.getBBox().width"), 0)
        mod = page.get_by_role("button", name="⌘ Enter", exact=True)
        mod.press("Space")
        expect(mod).to_have_attribute("aria-pressed", "true")
        expect(mod).to_be_focused()
        expect(page.get_by_text("Return starts a new line.", exact=True)).to_be_visible()

    def test_settings_sections_and_dock_dividers(self):
        self.click("Browser")
        expect(self.p.locator(".browser-empty")).to_be_visible()
        self.click("Settings")
        self.click("Agent dock")
        rows = self.p.locator(".dock-controls .setting-row")
        expect(rows).to_have_count(9)
        for index, (top, height) in enumerate(zip(
                (200, 264, 328, 418, 482, 552, 622, 692, 756),
                (64, 64, 90, 64, 70, 70, 70, 64, 64)), 1):
            self.box(f".dock-controls .setting-row:nth-child({index})", (688, top, 640, height), 1.5)
        self.box(".dock-controls+.setting-block .setting-box", (668, 894, 680, 140), 1.5)
        self.click("Devices")
        expect(self.p.locator(".storage-list")).to_be_visible()
        self.box(".settings-page .setting-block:first-of-type .setting-box", (668, 286, 680, 210), 2)
        self.box(".settings-page .setting-block:nth-of-type(2) .setting-box", (668, 570, 680, None), 2)
        self.click("Privacy")
        expect(self.p.locator("[data-section=privacy]")).to_be_visible()
        self.box(".settings-page .setting-block:nth-of-type(2) .setting-box", (668, 490, 680, 140), 2)
        self.box(".settings-page .setting-block:nth-of-type(3) .setting-box", (668, 704, 680, 230), 2)

    def test_rail_marker_raster_and_no_replay_on_refresh(self):
        p = self.p
        self.click("Browser")
        rail = p.locator(".tool-rail")
        expect(rail.locator('[aria-pressed=true]')).to_have_accessible_name("Browser")
        clip = {"x": 1652, "y": 120, "width": 10, "height": 24}
        with Image.open(BytesIO(p.screenshot(clip=clip, animations="disabled"))) as image:
            # Four bright columns and 36 rows at 2×, centred on the separator.
            mark = image.convert("L").point(lambda value: 255 if value > 160 else 0)
            self.assertEqual(mark.getbbox(), (7, 6, 11, 42))
        self.server.act(self.wid, "agent.hire", name="Reader", purpose="Read notes.")
        expect(p.locator(".roster-row")).to_have_count(2)
        self.assertEqual(rail.locator(".active").evaluate(
            "el=>[getComputedStyle(el).animationName, getComputedStyle(el,'::before').animationName]"),
            ["none", "none"])
        self.click("Computer")
        self.assertEqual(rail.locator(".active").evaluate(
            "el=>getComputedStyle(el,'::before').animationName"), "indicator")

    def test_v_transition_samples_and_first_frame_geometry(self):
        # Sample the computed browser animation at V's actual relative timestamps.
        # Seeking makes this deterministic under contention. This measures the
        # opacity curve, not real-time frame delivery or platform compositor lag.
        times = [0, 17, 42, 58, 75, 92, 117, 133, 150, 192, 208]
        observed = [48, 75, 113, 128, 139, 144, 150, 153, 154, 156, 158]
        result = self.p.evaluate("""async times => {
          const tool = name => document.querySelector('.tool-rail [aria-label="'+name+'"]').click()
          const left = sel => document.querySelector(sel).getBoundingClientRect().x
          const frame = () => new Promise(resolve => requestAnimationFrame(resolve))
          tool("Browser")
          await frame()
          const el = document.querySelector(".panel-body")
          const animation = el.getAnimations().find(a => a.animationName === 'browser-enter')
          const x = left(".composer")
          const opacity = times.map(time => {
            animation.pause()
            animation.currentTime = time
            return Number(getComputedStyle(el).opacity)
          })
          tool("Browser")
          await frame()
          const closed = left(".composer")
          tool("Computer")
          await frame()
          const computer = left(".panel")
          tool("Files")
          await frame()
          return {opacity, x, closed, computer, files:left('.panel')}
        }""", times)
        self.assertAlmostEqual(result["x"], 415.5, delta=1)
        self.assertAlmostEqual(result["closed"], 655.5, delta=1)
        self.assertEqual((result["computer"], result["files"]), (1275, 1275))
        for alpha, code in zip(result["opacity"], observed):
            self.assertAlmostEqual(27 + alpha * (159 - 27), code, delta=3)

    def test_provider_sheet_open_check_rows_and_disconnected_accounts(self):
        p = self.p
        self.server.act(self.wid, "settings", group="personal", values={"notch": True})
        p.set_viewport_size({"width": 1728, "height": 1117})
        p.goto(self.server.url + "#settings/plans")
        expect(p.locator(".notch-trigger")).to_be_visible()
        p.get_by_text("OpenCode free models, Ollama", exact=True).click()
        expect(self.dialog.locator(".model-state")).to_have_attribute("aria-busy", "false")
        p.locator("dialog").evaluate("d=>Promise.all(d.getAnimations().map(a=>a.finished))")
        self.box(".provider-sheet", (1268, 45, 450, 1060))
        self.box(".provider-scroll>.setting-box", (1289, 182, 398), 2)
        self.box(".provider-scroll>.setting-box>.setting-row:first-child", (1308, 182, 360, 130), 2)
        self.box(".provider-scroll .key-row", (1308, 452, 360, 70), 2)
        self.assertEqual(self.dialog.locator(".key-row").count(), 10)
        p.keyboard.press("Escape")
        p.get_by_text("Your ChatGPT plan", exact=True).click()
        expect(self.dialog.get_by_role("button", name="Disconnect")).to_be_disabled()
        expect(self.dialog.get_by_role("button", name="Remove")).to_be_disabled()
        p.locator("dialog").evaluate("d=>Promise.all(d.getAnimations().map(a=>a.finished))")
        self.box(".host-setup", (1289, 434, 408), 2)
        self.click("Account details", self.dialog)
        expect(self.dialog.locator(".account-hint")).to_contain_text("secure account storage")
        self.assertEqual(self.dialog.locator("input").count(), 0)
