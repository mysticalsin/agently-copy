from app.store import Database
from app.worker import Worker
from tests.base import Case, rev


class RunCase(Case):
    def setUp(self):
        super().setUp()
        self.restart()

    def restart(self, **opts):
        self.worker = Worker(Database(self.path), self.config, **opts)
        self.addCleanup(self.worker.close)

    def send(self, prompt, **options):
        options.setdefault("thread", self.main["id"])
        return self.act("job.send", prompt=prompt, **options)

    def advance(self, job, ticks=2):
        for _ in range(ticks):
            self.worker.tick()
        return self.get(job)

    def respond(self, job, choice="approve", **opts):
        return self.act("job.respond", **rev(job), choice=choice, **opts)
