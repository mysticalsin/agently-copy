# agently-copy

An independent, local implementation of the Agently desktop workflows. The public example gallery uses a temporary database, synthetic people and original UI artwork. This is a work in progress.

[355 example screenshots](docs/EXAMPLES.md) · [Parity matrix](docs/PARITY.md) · [Reference ledger](docs/REFERENCE.md) · [Visual comparisons](docs/COMPARISONS.md) · [Architecture](docs/ARCHITECTURE.md)

Watch the [right rail](docs/motion/rail.webp) switch between Browser, Computer and Files during a task, or [ask Linus a question in floating chat](docs/motion/floating.webp) and open the same conversation again.

[![Graphite workspace with the Browser panel open](docs/examples/B.png)](docs/EXAMPLES.md)

## Try the local workspace

On a trusted single-user computer with Python 3.12, FastAPI, Uvicorn, Pydantic 2, python-multipart and HTTPX already available, run the following from the repository root.

```sh
python3 -m app
```

Open [127.0.0.1:4173](http://127.0.0.1:4173), create a workspace, and try `/today`, `/room` or `/page Field notes` with Linus. The page command asks for text and then a separate review. Approved output appears in Artifacts. The local tools perform explicit operations. Open-ended model chat requires a compatible provider that you already run and opt into.

This development server trusts the operator's local identity and stores SQLite data under the home directory. It provides no remote sign-in. Keep it on loopback, avoid real secrets and do not publish the data or original reference captures.

Try the [revenue report example](docs/REVENUE.md) to assign a skill, delegate in a room and calculate an October report from two local CSVs.

Use [Meeting prep](docs/MEETING.md) to turn an attached agenda and approved Brain notes into a private brief with citations, questions and missing details.

Use the [sample ledger](docs/samples/ledger.csv) for [month-end close and weekly comparisons](docs/STATEMENTS.md). These calculations require no provider access. [Review overdue invoices](docs/COLLECTIONS.md) covers dispute handling and private, unsent email drafts.

See [room tasks and follow-ups](docs/ROOMS.md) for shared assignments and [Needs you and personal to-dos](docs/TRIAGE.md) for Canvas actions, linked promises and unsent follow-ups.

See [storage, upgrades and recovery](docs/DATABASE.md) before opening an existing database. See [how the queue works](docs/QUEUE.md) for concurrency across workspaces. The [scheduling guide](docs/SCHEDULES.md) covers recurrence, missed times, access and notifications.

[Agent dock and floating chat](docs/DOCK.md) explains the menu, keyboard controls and unread indicators. [Browser](docs/BROWSER.md) covers public text reading and handing control back to an agent. [Private folders](docs/FOLDERS.md) covers snapshot imports and optional local sync. [Page chat](docs/PAGES.md) covers editing, sharing and restoring a page. [Brain review and corrections](docs/BRAIN.md) explains who can change knowledge and how the local worker flags an old note. [Local Brain client](docs/BRAIN-CLIENT.md) describes optional, read-only access for a trusted process. [Local tool calls](docs/LOCAL-TOOLS.md) use a separate, explicitly allowed service and require a decision per request. Both are off by default.

## Check the build

```sh
python3 -m unittest discover -s tests -v
```

The suite uses an existing Chromium binary, Python Playwright, Pillow and NumPy. Set `CHROMIUM` to your executable if it is outside the search path. The [comparison method](docs/COMPARISONS.md) covers matching viewport and device scale, generating the two animated examples and interpreting differences. Local tests cannot establish Mac equivalence.
