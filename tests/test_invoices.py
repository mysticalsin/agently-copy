from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect

from tests.base import OTHER, rev
from tests.jobs_base import RunCase
from tests.ui_base import BrowserCase

BILLS = (Path(__file__).parents[1] / "docs" / "samples" / "invoices.csv").read_text()
DISPUTED = BILLS.replace("USD,open", "USD,disputed")


class Collections(RunCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch("app.invoices.today", return_value=date(2026, 12, 21)))
        self.agent = self.hire("Collector", template="Collections", permission="Just do it")
        self.thread = next(t for t in self.items("thread") if t["target"] == self.agent["id"])

    def scan(self, text=BILLS, arg="", **extra):
        file = self.act("artifact.create", name="invoices.csv", type="Text and code", text=text, **extra)
        return self.advance(self.send("/collections " + arg, thread=self.thread["id"], attachments=[file["id"]]))

    def reminder(self, report, key="I-100", **opts):
        return self.act("invoice.reminder", **rev(report), invoice=key, **opts)

    def test_excluded_statuses_age_disputed_missing_contact_and_duplicate_ids(self):
        scan = self.scan()
        self.assertEqual(scan["status"], "completed")
        self.assertIn("USD 297.50", scan["result"])
        self.assertIn("EUR 26.00", scan["result"])
        self.assertNotIn("@", str(scan["invoiceReport"]))
        rows = {row["id"]: row for row in scan["invoiceReport"]["rows"]}
        self.assertEqual([rows[f"I-{n}"]["tone"] for n in range(100, 103)], ["Firm", "Follow-up", "Gentle"])
        self.assertEqual([rows[f"I-{n}"]["reason"] for n in range(103, 107)],
                         ["Disputed", "Paid", "Void", "Check contact"])
        for i in range(103, 107):
            with self.denied(422):
                self.reminder(scan, f"I-{i}")
        long = self.scan(arg="over 18 days")
        self.assertIn("1 of 7", long["result"])
        with self.denied(422):
            self.reminder(long, "I-101")
        for bad in (BILLS.replace("I-101", "i-100"), BILLS.replace("disputed", "unknown"),
                    BILLS.replace(",87,", ",-87,"), BILLS.replace("2026-09-10", "2026-13-10")):
            self.assertEqual(self.scan(bad)["status"], "failed")
        self.assertEqual(self.scan(arg="over thirty days")["status"], "failed")
        later = self.scan(BILLS.replace("2026-11-02", "2026-12-21").replace("87,USD", "0,USD"))
        self.assertIn("Not overdue", later["result"])
        self.assertIn("No balance", later["result"])

    def test_edit_replace_retry_restore_and_source_withdrawal(self):
        source = self.scan()
        draft = self.reminder(source)
        self.assertEqual(draft["status"], "waiting")
        self.assertIn("Please review", draft["proposal"]["text"])
        self.assertEqual(draft["proposal"]["to"], ["accounts@example.invalid"])
        self.assertEqual(len(self.items("artifact")), 1)
        with self.denied(422):
            self.reminder(source)
        values = dict(to=["contact@example.invalid"], subject="Edited", text="Review this balance.")
        edited = self.act("mail.edit", **rev(draft), **values)
        replaced = self.act("mail.replace", **rev(edited), **values)
        self.assertEqual(replaced["invoiceRequest"], draft["invoiceRequest"])
        denied = self.respond(replaced, "deny")
        self.assertEqual(len(self.items("artifact")), 1)
        retry = self.act("job.retry", id=denied["id"])
        self.assertEqual(retry["invoiceRequest"], draft["invoiceRequest"])
        with self.denied(422):
            self.act("job.retry", id=denied["id"])
        later = self.act("mail.defer", **rev(retry))
        restored = self.act("mail.restore", **rev(later))
        self.restart()
        self.respond(restored)
        self.act("artifact.delete", **rev(self.get(source["attachments"][0])))
        failed = self.advance(restored)
        self.assertEqual(failed["status"], "failed")
        self.assertFalse(self.items("artifact"))

    def test_later_dispute_withdraws_pending_and_deferred_and_keeps_prior_receipt(self):
        source = self.scan()
        draft = self.reminder(source)
        later = self.act("mail.defer", **rev(self.reminder(source, "I-101")))
        kept = self.advance(self.respond(self.reminder(source, "I-102")))
        self.assertEqual(kept["status"], "completed")
        self.assertTrue(self.get(kept["output"])["mail"])
        current = self.scan(DISPUTED)
        self.assertEqual(current["status"], "completed")
        for item in (draft, later):
            updated = self.get(item)
            self.assertEqual(updated["decision"], "withdrawn")
            self.assertEqual(updated["replacedBy"], current["id"])
            self.assertEqual(updated["status"], "cancelled")
            with self.denied(422):
                self.act("job.retry", id=item["id"])
        self.assertEqual(self.get(kept), kept)
        with self.denied(409):
            self.respond(draft)
        with self.denied(422):
            self.reminder(source)
        reopened = self.scan()
        self.assertIn("Earlier dispute", reopened["result"])
        with self.denied(422):
            self.reminder(reopened)

    def test_ownership_input_scope_and_tools_are_mandatory(self):
        self.join()
        self.assertEqual(self.scan(scope="workspace")["status"], "failed")
        source = self.scan()
        with self.denied(404):
            self.reminder(source, actor=OTHER)
        self.assertEqual(self.advance(self.send("/collections", delegate=self.agent["id"],
                                                attachments=source["attachments"]))["status"], "failed")
        self.act("agent.change", **rev(self.agent), changes={"permission": "Read only"})
        with self.denied(422):
            self.reminder(source)
        fresh = self.scan()
        with self.denied(422):
            self.reminder(fresh)


class CollectionsUI(BrowserCase):
    def attach(self, text):
        self.click("Add to message")
        with self.p.expect_file_chooser() as picker:
            self.choose("Attach files")
        picker.value.set_files(dict(name="invoices.csv", mimeType="text/csv", buffer=text.encode()))
        expect(self.p.locator(".chips")).to_contain_text("invoices.csv")

    def test_dispute_in_second_tab_closes_a_stale_decision_in_drafts(self):
        self.seed("agents")
        agent = self.server.act(self.wid, "agent.hire", name="Collections", template="Collections",
                                purpose="Review overdue invoices.")
        target = self.server.url + "#agents/" + agent["id"]
        self.p.goto(target)
        data = BILLS.replace("2026-11-02", (date.today() - timedelta(days=35)).isoformat())
        self.attach(data)
        box = self.p.locator(".conversation .composer textarea")
        box.fill("/collections")
        box.press("Enter")
        self.click("Prepare reminder for I-100")
        expect(self.p.locator(".request[data-decision]")).to_be_visible()
        second = self.new_tab()
        second.goto(target)
        self.click("Drafts", second.locator(".tool-rail"))
        self.click("Review", second.locator(".panel"))
        expect(second.locator("#dialog[open]")).to_contain_text("USD 210.50")
        self.attach(data.replace("USD,open", "USD,disputed"))
        box.fill("/collections")
        box.press("Enter")
        expect(self.p.locator(".turn").nth(1)).to_contain_text("was withdrawn")
        expect(second.locator("#dialog[open]")).to_have_count(0)
        expect(second.locator(".panel")).to_contain_text("Nothing waiting")
        expect(second.get_by_role("button", name="Prepare reminder for I-100")).to_have_count(0)
        self.assertFalse(any(f.get("mail") for f in self.entries("artifact")))

    def test_prepare_review_from_drafts_block_disputed_and_save_unsent_after_restart(self):
        self.seed("agents")
        agent = self.server.act(self.wid, "agent.hire", name="Collections", template="Collections",
                                purpose="Review overdue invoices.")
        p = self.p
        p.goto(self.server.url + "#agents/" + agent["id"])
        data = BILLS.replace("2026-11-02", (date.today() - timedelta(days=35)).isoformat())
        self.attach(data)
        box = p.locator(".conversation .composer textarea")
        box.fill("/collections")
        box.press("Enter")
        report = p.get_by_role("region", name="Invoice review")
        expect(report).to_contain_text("I-100")
        self.click("Next", report)
        expect(report).to_contain_text("6–7 of 7")
        expect(report).to_be_focused()
        self.click("Previous", report)
        expect(report.get_by_role("button", name="Prepare reminder for I-103")).to_have_count(0)
        self.click("Prepare reminder for I-100", report)
        expect(p.locator(".request[data-decision]")).to_contain_text("accounts@example.invalid")
        self.server.stop()
        self.server.start()
        p.reload()
        self.click("Drafts", p.locator(".tool-rail"))
        self.click("Review", p.locator(".panel"))
        expect(self.dialog).to_contain_text("USD 210.50")
        self.click("Save locally", self.dialog)
        expect(p.locator(".panel")).to_contain_text("Saved locally · 1")
        expect(p.locator(".turn").last).to_contain_text("Not sent.")
        records = self.entries("artifact")
        self.assertEqual(len(records), 2)
        self.assertEqual(records[-1]["mail"]["subject"], "Invoice I-100 · payment reminder")
