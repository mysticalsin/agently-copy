"""Only conservative structured fields can yield an out-of-date note."""

import unittest

from app import brain, headlines, note_checks
from app.library import versions
from app.store import now
from tests.base import Case, ADMIN, OTHER, OWNER, rev


class Fields(unittest.TestCase):
    def compare(self, note, facts):
        return headlines.compare(note, {"cedar books": ("id", headlines.account_fields(facts))})

    def test_supported_fields_keep_punctuation_and_other_sentences(self):
        cases = (
            ("gets 10% off", "Discount: 12%", "gets 12% off"),
            ("renews on 2030-08-01", "Renewal date: 2030-08-02", "renews on 2030-08-02"),
            ("budget is £1,500", "Budget: £2,300", "budget is £2,300"),
            ("deal stage: Qualified", "Deal stage: Closed won", "deal stage: Closed won"),
            ("deal value is $3,200.10", "Deal value: $2,900", "deal value is $2,900"),
        )
        for before, field, after in cases:
            start, end = "Workshop.\n  Cedar Books ", ".  \nCheck next month."
            with self.subTest(field=field):
                note = start + before + end
                key, change = self.compare(note, field)
                self.assertEqual(key, "id")
                self.assertEqual(change.replace(note), start + after + end)
                self.assertEqual(change.field, field.split(":")[0])

    def test_skip_ambiguous_unqualified_equal_or_wrong_entity(self):
        for line, facts in (
            ("Cedar Books budget: $300", "Budget: €500"),
            ("Cedar Books budget: 300", "Budget: $500"),
            ("Cedar Books deal value: $1,000.0", "Deal value: $1000"),
            ("Cedar Books deal stage: Lost or active", "Deal stage: Qualified"),
            ("Cedar Books renews 2030-02-28", "Renewal date: 2031-02-29"),
            ("Other Cedar Books gets 20% off.", "Discount: 10%"),
            ("If Cedar Books gets 20% off.", "Discount: 10%"),
            ("Cedar Books gets 20% off for two years.", "Discount: 10%"),
            ("Cedar Books gets 20% off.", "Discount: 15%\nDiscount: 10%"),
            ("Cedar Books gets 20% off.", "Discount: 150%"),
            ("Cedar Books gets 20% off.\nCedar Books discount: 15%", "Discount: 10%"),
            ("Cedar Books gets 20% off.\nCedar Books budget: $40", "Discount: 10%\nBudget: $60"),
        ):
            with self.subTest(line=line, facts=facts):
                self.assertIsNone(self.compare(line, facts))


class Notice(Case):
    def setUp(self):
        super().setUp()
        self.clock = now()

    def add(self, text="Cedar Books gets 15% off.", actor=OWNER, **data):
        self.clock += 100
        with self.open(actor) as ctx:
            from unittest.mock import patch
            with patch("app.store.now", return_value=self.clock):
                return brain.add(ctx, brain.Add(text=text, **data))

    def account(self, **opts):
        return self.add(**{"title": "Cedar Books", "slot": "Accounts", "area": "Customers",
                           "text": "Discount: 10%", "scope": "workspace", **opts})

    def checks(self, actor=OWNER, *, process=True):
        with self.open(actor) as ctx:
            if process:
                note_checks.tick(ctx.db, self.clock)
            return note_checks.notices(ctx, ctx.all())

    def test_private_note_latest_fact_versions_and_cross_member_discard(self):
        self.join()
        note = self.add(actor=OTHER)
        account = self.account()
        self.assertFalse(self.checks())
        [check] = self.checks(OTHER)
        self.assertEqual((check["previous"], check["current"]), ("15%", "10%"))
        self.assertEqual(check["corrected"], "Cedar Books gets 10% off.")
        with self.denied(404):
            self.act("note.decide", id=check["id"], choice="update")
        applied = self.act("note.decide", OTHER, id=check["id"], choice="update")
        self.assertEqual(applied["text"], check["corrected"])
        self.assertEqual(applied["title"], applied["text"])
        self.assertFalse(self.checks(OTHER))
        with self.denied(409):
            self.act("note.decide", OTHER, id=check["id"], choice="discard")
        with self.open(OTHER) as ctx:
            self.assertEqual(versions(ctx, note["id"])[0]["values"]["text"], note["text"])
            self.assertEqual(ctx.get(account["id"])["text"], "Discount: 10%")

    def test_hidden_pending_duplicate_or_replaced_facts_are_never_applied(self):
        a = self.hire(scope="workspace")
        self.add()
        self.account(scope="private")
        self.account(agent=a["id"])
        self.account(sourceType="Imported")
        self.assertFalse(self.checks())
        fact = self.account()
        [check] = self.checks()
        another = self.account()
        self.assertFalse(self.checks())
        with self.denied(409):
            self.act("note.decide", id=check["id"], choice="update")
        self.act("brain.delete", **rev(another))
        self.assertEqual(self.checks()[0]["id"], check["id"])
        self.act("source.toggle", **rev(self.get(fact["source"])), enabled=False)
        self.assertFalse(self.checks(process=False))
        with self.denied(409):
            self.act("note.decide", id=check["id"], choice="update")
        self.act("source.toggle", **rev(self.get(fact["source"])), enabled=True)
        self.act("brain.edit", **rev(fact), title="Cedar Books", area="Customers",
                 slot="Accounts", text="Discount: 9%")
        with self.denied(409):
            self.act("note.decide", id=check["id"], choice="update")

    def test_no_push_after_discard_until_new_version_and_rolling_weekly_limit(self):
        for i in range(5):
            self.add(title="Reminder " + str(i))
        self.account()
        group = self.checks()
        self.assertEqual(len(group), 3)
        for item in group:
            self.act("note.decide", id=item["id"], choice="discard")
        self.assertFalse(self.checks())
        self.clock += note_checks.WEEK - 1
        self.assertFalse(self.checks())
        self.clock += 1
        second = self.checks()
        self.assertEqual(len(second), 2)
        self.assertFalse({a["note"] for a in group} & {a["note"] for a in second})
        self.assertEqual({a["text"] for a in self.items("knowledge") if not a["slot"]},
                         {"Cedar Books gets 15% off."})

    def test_admin_only_for_shared_note_without_auto_correction_and_role_loss(self):
        self.join()
        self.join(ADMIN, "admin")
        self.add(scope="workspace")
        self.account()
        self.assertFalse(self.checks(OTHER))
        [manager] = self.checks(ADMIN)
        self.assertFalse(manager["corrected"])
        with self.denied():
            self.act("note.decide", ADMIN, id=manager["id"], choice="update")
        self.act("people.role", address=ADMIN, role="member")
        self.assertFalse(self.checks(ADMIN))
        with self.denied():
            self.act("note.decide", ADMIN, id=manager["id"], choice="discard")
        self.assertTrue(self.checks()[0]["corrected"])

    def test_newer_note_is_never_overwritten_and_member_cascade_is_clean(self):
        self.join()
        self.account()
        self.add(actor=OTHER)
        self.assertFalse(self.checks(OTHER))
        self.add("Larch gets 30% off.", actor=OTHER)
        self.account(title="Larch")
        [check] = self.checks(OTHER)
        self.act("people.remove", address=OTHER)
        self.join()
        with self.denied(404):
            self.act("note.decide", OTHER, id=check["id"], choice="update")
        with self.open() as ctx:
            current = ctx.revision
        self.act("workspace.delete", name="Studio", revision=current)
        with self.store.connect(False) as db:
            self.assertFalse(list(db.execute("PRAGMA foreign_key_check")))
            self.assertFalse(list(db.execute("SELECT 1 FROM comparison_queue")))
