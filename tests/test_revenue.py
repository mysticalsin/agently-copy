"""The guide's monthly question must never silently total unrelated rows."""

import unittest

from fastapi import HTTPException

from app.revenue import report
from tests.jobs_base import RunCase


PAYMENTS = """date,amount,currency,status,account
2026-09-30,99,usd,paid,Before
2026-10-01,123.50,usd,paid,Branch
2026-10-12,50.50,USD,refunded,Branch
2026-10-20,42.10,EUR,paid,Beam
2026-10-20,94.30,USD,paid,Finch
2026-10-23,10,USD,failed,Zephyr
2026-11-01,80,EUR,open,Later
"""
MRR = """month,currency,account,mrr
2026-09,USD,Branch,70
2026-10,USD,Branch,80
2026-09,USD,Finch,0
2026-10,USD,Finch,30
2026-09,USD,Globe,20
2026-10,USD,Globe,15
2026-09,USD,Air,10
2026-10,USD,Air,0
"""


def csv(text):
    return dict(name="rows.csv", text=text, notice="")


class Revenue(unittest.TestCase):
    def test_filter_sort_split_currency_and_compute_each_movement(self):
        text = report([csv(PAYMENTS), csv(MRR)], "for October")
        self.assertEqual(text, report([csv(PAYMENTS), csv(MRR)], "for 2026-10"))
        self.assertEqual(text, report([csv(PAYMENTS), csv(MRR)], "for October 2026"))
        self.assertIn("EUR · 1 payment row", text)
        self.assertIn("Net collected 42.10", text)
        self.assertIn("USD · 4 payment rows", text)
        self.assertIn("Net collected 167.30", text)
        self.assertIn("Failed 10 (1 payment", text)
        self.assertNotIn("Before", text)
        self.assertNotIn("Later", text)
        self.assertLess(text.index("Finch"), text.index("Branch"))
        for value in ("MRR 125", "ARR 1500", "New or reactivated 30", "Churned 10", "Expansion 10",
                      "Contraction 5", "growth from 2026-09 · 25.00%"):
            self.assertIn(value, text)

    def test_year_rollover_incomplete_data_and_zero_baseline(self):
        text = "month,currency,account,mrr\n2026-01,USD,A,90\n"
        partial = report([csv(text)], "for January")
        self.assertIn("Movement unavailable", partial)
        self.assertNotIn("Churned", partial)
        opening = report([csv(text + "2025-12,USD,A,0")], "for January")
        self.assertIn("from 2025-12 · unavailable", opening)
        self.assertIn("New or reactivated 90", opening)
        unknown = report([csv(text + "2025-12,USD,A,0\n2025-12,USD,B,40")], "for January")
        self.assertIn("Movement unavailable", unknown)

    def test_refuse_ambiguous_dates_incomplete_snapshots_and_invalid_csv(self):
        for data, period in [
            (PAYMENTS + "2025-10-01,50,USD,open,Fir", "October"),
            (PAYMENTS, "Feb 2026"), (PAYMENTS, "2026-02"), (PAYMENTS, "2026-13"),
            (PAYMENTS.replace("2026-10-01", "2026-02-29"), "October"),
            (MRR + "2026-10,USD,Finch,45", "October"), (MRR, ""),
            ("amount,currency,status\n24,USD,paid", "October"),
            ("AMOUNT,Amount,currency,status\n0,10,USD,paid", ""),
            ("amount,currency,status\n20,USD,paid,other", ""),
            (PAYMENTS + '2026-10-04,33,USD,open,"', "October"),
            (PAYMENTS.replace("123.50", "1e9"), "October"),
            (PAYMENTS.replace("Branch", "Hidden\nrow"), "October"),
        ]:
            with self.subTest(data=data[:26], period=period), self.assertRaises(HTTPException):
                report([csv(data)], period)

    def test_quoted_names_are_literal_in_chat_and_missing_accounts_prevent_ranking(self):
        raw = '\ufeffAMOUNT,currency,Status,account\n42,USD,paid,"https://a.invalid, **label**"'
        self.assertIn("\x60https://a.invalid, **label**\x60", report([csv(raw)], ""))
        total = report([csv(raw + "\n80,USD,paid,")], "")
        self.assertIn("Top accounts unavailable", total)
        self.assertIn("Net collected 122", total)
        self.assertNotIn("a.invalid", total)


class MonthlyJob(RunCase):
    def test_documented_question_requires_an_assigned_enabled_skill_and_source(self):
        prompt = "How did revenue do in October?"
        self.assertEqual(self.advance(self.send(prompt))["skill"], "")
        self.act("skill.set", key="Revenue report", enabled=True, previous=False)
        agent = self.hire("Analyst", skills=["Revenue report"])
        disconnected = self.advance(self.send(prompt, delegate=agent["id"]))
        self.assertEqual(disconnected["status"], "failed")
        self.assertIn("Stripe is disconnected", disconnected["result"])
        records = [self.act("artifact.create", name=f"{i}.csv", type="Text and code", text=rows)
                   for i, rows in enumerate((PAYMENTS, MRR))]
        job = self.advance(self.send("@Analyst " + prompt, attachments=[row["id"] for row in records]))
        self.assertEqual(job["skill"], "Revenue report")
        self.assertIn("MRR 125", job["result"])
        self.assertIn("Net collected 167.30", job["result"])
        self.assertEqual(job["status"], "completed")
