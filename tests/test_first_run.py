"""A first visit spans identities, sites and multiple linked agents."""

from app import first_run, settings, workspaces  # register the actions
from app.actions import execute
from tests.base import Case, OTHER, rev


class FirstRun(Case):
    def done(self, actor=None):
        with self.open(*([actor] if actor else [])) as ctx:
            return settings.personal(ctx)["setup"]

    def test_installs_in_order_once_per_person_and_consumes_one_card_at_a_time(self):
        self.join()
        self.config["models"].append("Ollama · example")
        result = self.act("setup.finish", model=self.config["models"][-1], linusVersion=self.lead["version"],
                          templates=["Weekly numbers", "Company writer"], apps=["Stripe", "Slack"])
        self.assertTrue(self.done())
        with self.denied(422):
            self.act("settings", group="personal", values={"setup": False})
        self.assertFalse(self.done(OTHER))
        self.assertEqual(self.items("welcome", OTHER), [])
        self.assertEqual(self.items("agent", OTHER)[0]["name"], "Linus")
        self.assertEqual(len(self.items("agent", OTHER)), 1)
        hired = [self.get(i) for i in result["agents"]]
        self.assertEqual([a["name"] for a in hired], ["Weekly numbers", "Company writer"])
        self.assertEqual([a["setup"] for a in hired], ["apps", "schedule"])
        self.assertTrue(all(a["model"] == "Ollama · example" for a in self.items("agent")))
        self.assertEqual(len(self.items("thread")), 3)
        self.assertFalse(self.items("job"))
        self.assertFalse(self.items("schedule"))
        card, = self.items("welcome")
        with self.denied(404):
            self.act("setup.next", OTHER, **rev(card))
        self.act("setup.next", **rev(card))
        with self.denied(409):
            self.act("setup.next", **rev(card))
        for remaining in (["Stripe", "Slack"], ["Stripe", "Slack"], ["Slack"]):
            plan = self.get(card)
            self.assertEqual(plan["apps"], remaining)
            self.act("setup.next", **rev(plan))
        self.assertFalse(self.items("welcome"))
        self.assertEqual(len(self.items("agent")), 3)
        with self.store.connect(True) as db:
            second = workspaces.create_workspace(db, self.lead["owner"], "Other")
        with self.denied(409), self.open(wid=second) as ctx:
            execute(ctx, "setup.finish", {"templates": ["Research partner"]})
        self.act("setup.finish", OTHER)
        self.assertTrue(self.done(OTHER))

    def test_disabled_or_unselected_read_no_implicit_work_and_role_checks(self):
        self.join()
        website = "https://example.invalid"
        self.config["sites"] = []
        with self.denied():
            self.act("setup.finish", OTHER, website=website)
        with self.denied():
            self.act("setup.finish", website=website, readSite=True)
        self.assertFalse(self.done())
        with self.open() as ctx:
            self.assertFalse(ctx.options.get("website"))
        self.act("setup.finish", website=website)
        self.assertFalse(self.items("website"))
        self.assertFalse(self.items("welcome"))
        self.assertFalse(self.items("auditPlan"))
        with self.open() as ctx:
            self.assertEqual(ctx.options["website"], website)

    def test_all_effects_roll_back_on_late_conflict_and_no_unsolicited_contact(self):
        self.hire("company writer")
        website = "https://example.invalid"
        self.config["sites"] = [website]
        for bad in (dict(apps=["Stripe", "Stripe"]), dict(apps=["Unlisted"]),
                    dict(templates=["Company writer", "Company writer"]),
                    dict(templates=["Research partner", "Company writer"]),
                    dict(model="Hosted"), dict(website=website + "?query")):
            with self.denied(422):
                self.act("setup.finish", **{"website": website, "readSite": True, **bad})
        for bad in (dict(previousSite="other"), dict(model="Local tools", linusVersion=91)):
            with self.denied(409):
                self.act("setup.finish", website=website, readSite=True, **bad)
        with self.open() as ctx:
            self.assertFalse(ctx.options.get("website"))
        self.assertFalse(self.done())
        self.assertFalse(self.items("website"))
        self.assertEqual(len(self.items("agent")), 2)
        answer = self.act("setup.finish", website=website, readSite=True)
        plan = self.get(answer["site"])
        self.assertEqual((plan["status"], plan["cadence"]), ("queued", "By hand"))
        self.assertEqual(self.items("welcome")[0]["site"], plan["id"])
        self.assertFalse(self.items("knowledge"))
