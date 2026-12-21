import unittest
from pathlib import Path
from datetime import date

from fastapi import HTTPException
from playwright.sync_api import expect

from app.statements import report
from tests.jobs_base import RunCase
from tests.ui_base import BrowserCase

TRADES = (Path(__file__).parents[1] / "docs" / "samples" / "ledger.csv").read_text()
OCTOBER = date(2026, 10, 21)


def statement(tool, arg="", text=TRADES, as_of=OCTOBER, **data):
    return report([dict({"name": "ledger.csv", "text": text, "notice": ""}, **data)], tool, arg, as_of)


class Ledger(unittest.TestCase):
    def test_monthly_payment_breakdown_separates_payouts_and_questions(self):
        month = statement("month-close", "for 2026-10")
        self.assertEqual(month, statement("month-close", as_of=date(2026, 11, 1)))
        for value in ("Net collected 257.52", "Cash movement after payouts 157.52", "Paying customers 2",
                      "Payment · Service · 267.72", "Refund · Service · 10.20", "Payout · Transfer · 100.00",
                      "f1 (failed)", "f2 (pending)", "Which categories apply to p5?", "EUR · 1 entry",
                      "GBP · 1 entry", "11 rows checked"):
            self.assertIn(value, month)
        self.assertNotIn("After", month)
        self.assertNotIn("Before", month)
        self.assertIn("Month close · 2026-09", statement("month-close"))

    def test_weekly_compares_complete_monday_weeks_by_customer_and_currency(self):
        weekly = statement("weekly-numbers")
        self.assertEqual(weekly, statement("weekly-numbers", "2026-10-12"))
        for part in ("2026-10-12 to 2026-10-18", "Prior net 122.51 · Change +12.50", "Juniper · +35.00",
                     "Cedar · -22.50", "Change in paying customers -1", "1 pending · 1 failed",
                     "EUR · 0 entries", "Comparison unavailable"):
            self.assertIn(part, weekly)
        self.assertNotIn("Finch", weekly)
        missing = statement("weekly-numbers", text=TRADES.replace("usd,Juniper", "USD,"))
        self.assertIn("Customer movements unavailable", missing)
        self.assertNotIn("Cedar · -", missing)
        self.assertIn("Customer count incomplete", missing)

    def test_reject_duplicates_rounding_ambiguous_status_and_invalid_weeks(self):
        for original, invalid in [("p4,", "P1,"), ("10.20", "10.20000"), ("usd,", "12x,"),
                                  ("2026-10-05", "2026-02-29"), ("failed", "paid"),
                                  ("refund", "transfer"), ("GBP", '"GBP'), ("amount", "amount,amount")]:
            with self.subTest(invalid=invalid), self.assertRaises(HTTPException):
                statement("weekly-numbers", text=TRADES.replace(original, invalid))
        for task, arg in [("weekly-numbers", "2026-10-01"), ("weekly-numbers", "0001-01-01"),
                          ("month-close", "November"), ("month-close", "2001-01")]:
            with self.subTest(arg=arg), self.assertRaises(HTTPException):
                statement(task, arg)
        with self.assertRaises(HTTPException):
            statement("month-close", notice="Truncated")


class StatementRun(RunCase):
    def test_real_team_role_and_permission_checks_survive_retry(self):
        group = self.act("team.hire", name="Back office", template="Finance team")
        agent = group["roster"]["Bookkeeper"]
        file = self.act("artifact.create", type="Text and code", name="ledger.csv", text=TRADES)
        prompt = "/month-close 2026-10"
        other = self.hire("Bookkeeper")
        self.assertIn("Choose Bookkeeper", self.advance(
            self.send(prompt, delegate=other["id"], attachments=[file["id"]]))["result"])
        waiting = self.send(prompt, delegate=agent, attachments=[file["id"]])
        bookkeeper = self.get(agent)
        self.act("agent.change", id=agent, version=bookkeeper["version"], changes={"tools": []})
        failed = self.advance(waiting)
        self.assertEqual(failed["status"], "failed")
        with self.denied(422):
            self.act("job.retry", id=failed["id"])
        self.act("agent.change", id=agent, version=self.get(agent)["version"],
                 changes={"tools": ["Attachments"], "permission": "Read only"})
        result = self.advance(self.act("job.retry", id=failed["id"]))
        self.assertIn("Net collected 257.52", result["result"])
        self.assertEqual(result["permission"], "Read only")
        self.assertEqual(len(self.items("artifact")), 1)
        report = self.advance(self.send("Close the books for 2026-10", delegate=agent, attachments=[file["id"]]))
        self.assertEqual(report["result"], result["result"])


class WeeklyUI(BrowserCase):
    def test_weekly_numbers_hire_attach_review_receipt_and_restart(self):
        self.seed("marketplace")
        self.click("Agents", self.p.locator(".market-toolbar"))
        self.p.get_by_role("searchbox").fill("Weekly numbers")
        self.click("Add agent")
        self.click("Later")
        self.click("Not now")
        self.click("Finish setup")
        self.p.get_by_text("Ledger columns").press("Enter")
        expect(self.p.locator(".first-job")).to_contain_text("category")
        self.click("Add to message")
        with self.p.expect_file_chooser() as picker:
            self.choose("Attach files")
        picker.value.set_files({"name": "weekly.csv", "mimeType": "text/csv", "buffer": TRADES.encode()})
        expect(self.p.locator(".chips")).to_contain_text("weekly.csv")
        self.click("Use prompt")
        box = self.p.locator(".composer textarea")
        expect(box).to_have_value("/weekly-numbers")
        box.press("End")
        box.press_sequentially(" 2026-10-12")
        box.press("Enter")
        expect(self.p.locator(".response")).to_contain_text("Prior net 122.51")
        self.server.stop()
        self.server.start()
        self.p.reload()
        expect(self.p.locator(".response")).to_contain_text("Cedar · -22.50")
        self.click("Receipt")
        expect(self.dialog).to_contain_text("Grouped settled rows by currency")
        self.assertEqual(len(self.entries("artifact")), 1)
