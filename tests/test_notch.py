"""A notification can change visibility without authorizing or changing the work."""

from unittest.mock import patch

from app.server import snapshot
from tests.base import OTHER, OWNER, rev
from tests.jobs_base import RunCase
from tests.test_rooms import RoomCase


def state(case, actor=OWNER):
    with case.open(actor) as ctx:
        return snapshot(ctx)


class Cards(RunCase):
    def test_dismissal_survives_restart_but_not_an_edit_or_decision(self):
        pending = self.advance(self.send("/page Trail | First"))
        self.act("notch.dismiss", **rev(pending))
        self.act("notch.dismiss", **rev(pending))
        self.restart()
        snap = state(self)
        self.assertEqual(snap["notch"]["dismissed"], [pending["id"]])
        self.assertEqual(snap["inbox"]["ids"], [pending["id"]])
        self.assertEqual(self.get(pending), pending)
        self.act("notch.restore", **rev(pending))
        self.assertFalse(state(self)["notch"]["dismissed"])
        self.act("notch.dismiss", **rev(pending))
        updated = self.respond(pending, "edit", name="Notes", text="Second")
        with self.denied(409):
            self.act("notch.dismiss", **rev(pending))
        self.assertFalse(state(self)["notch"]["dismissed"])
        self.act("notch.dismiss", **rev(updated))
        self.respond(updated, "deny")
        with self.denied():
            self.act("notch.restore", **rev(self.get(updated)))
        with self.open() as ctx:
            self.assertEqual(ctx.one("SELECT count(*) FROM notch_cards")[0], 0)
        self.assertFalse(self.items("artifact"))

    def test_question_claim_is_separate_from_an_approval_and_only_once(self):
        question = self.advance(self.send("/file Cabin.txt"))
        with self.denied(422):
            self.act("notch.dismiss", **rev(question))
        def claim():
            return self.act("notch.remind", **rev(question))

        due = question["updated"] + 120000
        with patch("app.notch.now", return_value=due + 1):
            self.assertFalse(claim()["claimed"])
        self.act("settings", group="personal", values={"notch": True, "banners": True, "pause": due+10})
        with patch("app.notch.now", return_value=due):
            self.assertFalse(claim()["claimed"])
        self.act("settings", group="personal", values={"pause": 0})
        with patch("app.notch.now", return_value=due-1):
            self.assertEqual(claim(), {"claimed": False, "remaining": 1})
        with patch("app.notch.now", return_value=due):
            self.assertTrue(claim()["claimed"])
            self.restart()
            self.assertFalse(claim()["claimed"])
        self.assertEqual(state(self)["notch"]["reminded"], [question["id"]])
        self.respond(question, "answer", text="Meet at noon.")
        approval = self.advance(question)
        self.assertFalse(state(self)["notch"]["reminded"])
        with self.denied(422):
            self.act("notch.remind", **rev(approval))
        self.assertEqual(approval["wait"], "approval")
        self.assertFalse(self.items("artifact"))

    def test_private_version_and_role_required(self):
        self.join()
        item = self.advance(self.send("/page Travel | Updated."))
        for op in ("notch.dismiss", "notch.restore", "notch.remind"):
            with self.denied(404):
                self.act(op, OTHER, **rev(item))
        self.assertFalse(state(self, OTHER)["notch"]["dismissed"])


class SharedCards(RoomCase):
    def test_room_host_and_requester_have_independent_decisions(self):
        gate = self.send("/page Team | Draft", actor=OTHER)
        with self.denied():
            self.act("notch.dismiss", OTHER, **rev(gate))
        self.act("notch.dismiss", **rev(gate))
        self.assertEqual(state(self)["notch"]["dismissed"], [gate["id"]])
        self.assertFalse(state(self, OTHER)["notch"]["dismissed"])
        self.act("job.respond", choice="approve", **rev(gate))
        decision = self.advance(gate)
        self.assertEqual(decision["wait"], "approval")
        self.assertFalse(state(self)["notch"]["dismissed"])
        with self.denied():
            self.act("notch.dismiss", **rev(decision))
        self.act("notch.dismiss", OTHER, **rev(decision))
        self.assertFalse(state(self)["notch"]["dismissed"])
        self.assertEqual(state(self, OTHER)["inbox"]["ids"], [gate["id"]])
        self.assertEqual(state(self, OTHER)["notch"]["dismissed"], [gate["id"]])
        self.act("people.remove", address=OTHER)
        with self.open() as ctx:
            self.assertEqual(ctx.one("SELECT count(*) FROM notch_cards")[0], 0)
