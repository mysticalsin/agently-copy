"""Preference boundaries, stale updates, clocks and uploaded avatars."""

import base64
from datetime import datetime
from io import BytesIO
from zoneinfo import ZoneInfo

from PIL import Image

from app.settings import personal
from app.runner import today
from tests.base import Case, OTHER


def picture(format="PNG"):
    stream = BytesIO()
    Image.new("RGB", (16, 16), "teal").save(stream, format)
    return stream.getvalue()


class Preferences(Case):
    def profile(self):
        with self.open() as ctx:
            return personal(ctx)

    def test_notch_key_requires_canonical_nonconflicting_modifier(self):
        for key in ("A", "Shift+B", "Alt+Tab", "Control+K", "Meta+1", "Control+N", "Alt+Alt+A",
                    "Control+Enter", "Control+Shift", "Control+Alt+Shift+1+2", "Meta+ B"):
            with self.subTest(key=key), self.denied(422):
                self.act("settings", group="personal", values=dict(notchKey=key))
        for key in ("Control+Shift+N", "Alt+Space", "Meta+Shift+5", "Alt+Meta+U"):
            self.act("settings", group="personal", values=dict(notchKey=key))
            self.assertEqual(self.profile()["notchKey"], key)

    def test_zone_name_and_local_today(self):
        for zone in ["Invalid", "", "X" * 140, "../relative"]:
            with self.denied(422):
                self.act("settings", group="personal", values=dict(zone=zone))
        with self.denied(422):
            self.act("settings", group="personal", values=dict(name="  "))
        for zone in ("Pacific/Kiritimati", "America/Los_Angeles"):
            self.act("settings", group="personal", values=dict(zone=zone))
            with self.open() as ctx:
                result = today(ctx, dict(room="", id="-", steps=[]))
                self.assertIn(str(datetime.now(ZoneInfo(zone)).date()) + " " + zone, result)

    def test_avatar_and_logo_require_matching_raster_bytes(self):
        def uri(kind, data):
            return f"data:image/{kind};base64," + base64.b64encode(data).decode()

        for field, group in [("photo", "personal"), ("logo", "workspace")]:
            for value in ["X", "data:image/png;base64,!!", uri("png", b""),
                          uri("png", b"x" * 215_001), uri("png", picture("JPEG")),
                          uri("png", picture()[:20]), uri("gif", picture("GIF"))]:
                with self.denied(422):
                    self.act("settings", group=group, values={field: value})
            before = ""
            for kind in ("png", "jpeg", "webp"):
                value = uri(kind, picture(kind.upper()))
                saved = self.act("settings", group=group, values={field: value})
                self.assertEqual(saved["previous"][field], before)
                self.assertEqual(saved["saved"][field], value)
                before = value
            self.act("settings", group=group, values={field: ""})

    def test_undo_rechecks_saved_fields_and_membership(self):
        older = self.act("settings", group="personal", values=dict(name="  Sky  ", title="Pilot"))
        self.assertEqual(older["saved"], dict(name="Sky", title="Pilot"))
        self.act("settings", group="personal", values=dict(title="Lead"))
        with self.denied(409):
            self.act("settings", group="personal", values=older["previous"], previous=older["saved"])
        self.assertEqual(self.profile()["title"], "Lead")
        self.join()
        with self.denied():
            self.act("settings", actor=OTHER, group="workspace", values=dict(effort="High"))
        with self.denied(404):
            self.act("settings", actor=OTHER, group="member",
                     values=dict(notifyAgents={self.lead["id"]: "Everything"}))
        self.act("settings", group="member", values=dict(notifyAgents={self.lead["id"]: "Needs you"}))
        for values in (dict(banners="perhaps"), dict(pause=-1), dict(quietStart="24:01"),
                       dict(quietEnd="1:00"), dict(scale=98), dict(notchHeight=150)):
            with self.denied(422):
                self.act("settings", group="personal", values=values)
