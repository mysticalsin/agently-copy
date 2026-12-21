from app import discovery
from tests.base import Case, OTHER, rev


def match(template, count=3, **extra):
    return dict(template=template, count=count, **extra)


class Discovery(Case):
    def setUp(self):
        super().setUp()
        self.join()
        self.search = "Research partner"
        self.writer = "Company writer"
        self.team = "Finance team"
        self.weekly = "Weekly numbers"
        self.rows = [
            match(self.writer, 4, rules=["short", "plain"], cadence="weekly"),
            match(self.search, 9, rules=["sources"]), match(self.team), match(self.weekly)
        ]

    def save(self, **args):
        return self.act("discovery.save", **{"total": 12, "rows": self.rows, **args})

    def add(self, record, *choices):
        return self.act("discovery.hire", **rev(record), choices=list(choices))

    def tick(self, stamp):
        with self.store.connect(True) as db:
            discovery.tick(db, stamp)

    def test_input_has_no_free_form_prompt_or_rule_and_requires_distinct_minimum(self):
        for props in [dict(template=self.search, count=2), match("text"), match(self.writer, 13),
                      match(self.search, content="Unused"), match(self.search, rules=["type sentences"]),
                      match(self.writer, rules=["plain", "plain"]), match(self.team, rules=["sources"]),
                      match(self.writer, cadence="every time"), match(self.weekly, owner=OTHER)]:
            with self.denied(422):
                self.save(rows=[props])
        with self.denied(422):
            self.save(rows=[self.rows[0], self.rows[0]])
        with self.denied(422):
            self.save(total=500_001)
        self.assertEqual(self.items("discovery"), [])

    def test_versioned_private_results_undo_refresh_and_membership_removal(self):
        record = self.save()
        self.assertEqual(self.items("discovery", OTHER), [])
        with self.denied(404):
            self.act("discovery.clear", OTHER, **rev(record))
        with self.denied(404):
            self.act("discovery.hire", OTHER, **rev(record), choices=[{"template": self.search}])
        ready = self.act("discovery.update", **rev(record), template=self.writer, operation="skip")
        with self.denied(422):
            self.add(ready, {"template": self.writer})
        with self.denied(409):
            self.save(previous=record["id"], version=record["version"])
        active = self.act("discovery.update", **rev(ready), template=self.writer, operation="undo")
        new = self.save(previous=active["id"], version=active["version"], rows=[])
        self.assertEqual(self.items("discovery"), [new])
        self.act("discovery.save", OTHER, total=6, rows=self.rows[:1])
        self.act("people.remove", address=OTHER)
        self.join()
        self.assertEqual(self.items("discovery", OTHER), [])
        self.act("discovery.clear", **rev(new))
        self.assertEqual(self.items("discovery"), [])

    def test_atomic_bulk_filter_unique_names_accepted_rules_and_paused_schedule(self):
        self.hire(self.search.lower())
        record = self.save()
        choose = dict(template=self.search, rules=["sources"])
        author = dict(template=self.writer, rules=["short"], pausedSchedule=True)
        for bad in [dict(template=self.team), dict(template=self.weekly), dict(template=self.search),
                    dict(template=self.writer, rules=["sources"]), {**author, "zone": "No/Such"}]:
            with self.denied(422):
                self.add(record, choose, bad)
            self.assertEqual(len(self.items("agent")), 2)
        hired = self.add(record, choose, author)
        scout, writer = (self.get(row["target"]) for row in hired["rows"][:2])
        self.assertEqual(scout["name"], self.search + " 2")
        self.assertEqual(writer["rules"], "Keep the answer concise.")
        self.assertEqual(hired["rows"][1]["rules"], ["short"])
        self.assertEqual(writer["permission"], "Ask me first")
        schedule, = self.items("schedule")
        self.assertEqual(schedule["days"], [0])
        self.assertFalse(schedule["enabled"])
        self.assertFalse(self.items("job"))
        with self.denied(409):
            self.add(record, choose)
        fresh = self.save(previous=hired["id"], version=hired["version"])
        self.assertEqual(fresh["rows"][0]["target"], scout["id"])
        with self.denied(422):
            self.add(fresh, choose)
        self.act("discovery.clear", **rev(fresh))
        self.assertEqual(self.get(scout), scout)

    def test_private_team_members_expiry_and_no_duplicate_schedules(self):
        self.hire("Ledger")
        record = self.add(self.save(), dict(template=self.team))
        room, = self.items("room")
        self.assertFalse(room["shared"])
        self.assertEqual(len(room["agents"]), 4)
        self.assertEqual(self.get(room["roster"]["Ledger"])["name"], "Ledger 2")
        self.assertFalse(self.items("room", OTHER))
        self.assertFalse(self.items("schedule"))
        self.tick(record["expires"])
        self.assertFalse(self.items("discovery"))
        self.assertEqual(self.get(room)["name"], self.team)
        self.assertEqual(len(self.items("agent")), 6)

    def test_only_one_suggestion_per_week_after_downtime_excludes_skips_and_hires(self):
        record = self.save()
        start = record["readAt"]
        skipped = self.act("discovery.update", **rev(record), template=self.team, operation="skip")
        self.tick(start+discovery.WEEK-1)
        self.assertEqual(self.get(record), skipped)
        late = start+2*discovery.WEEK
        self.tick(late)
        first = self.get(record)
        self.assertEqual(first["reminder"], self.search)
        self.assertEqual(first["shown"], [self.search])
        later = self.act("discovery.update", **rev(first), template=self.search, operation="later")
        self.assertFalse(later["reminder"])
        self.tick(late+discovery.WEEK-1)
        self.assertEqual(self.get(later), later)
        self.act("catalog.hire", template=self.writer)
        self.tick(late+discovery.WEEK)
        other = self.get(later)
        self.assertEqual(other["reminder"], self.weekly)
        self.assertEqual(other["shown"], [self.search, self.weekly])
        hired = self.add(other, dict(template=self.weekly))
        self.assertFalse(hired["reminder"])
        self.tick(start + discovery.LIFETIME)
        self.assertFalse(self.items("discovery"))
