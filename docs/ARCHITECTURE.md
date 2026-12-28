# How the local workspace runs

Start with [the setup guide](../README.md#try-the-local-workspace). One Python process serves the browser on loopback and starts a dispatcher. Several processes can use the same local SQLite database. The host selects each process’s identity, so that computer and the people who can launch processes on it must be trusted. The database contains unencrypted workspace data. Keep it outside Git.

## Follow a request

| Stage | Code | What to inspect |
| --- | --- | --- |
| Render the workspace | [main.js](../web/main.js), [state.js](../web/state.js) | The hash selects the route. A workspace snapshot supplies the entries each surface can see. A revision check triggers refresh. Scroll owners and focused controls have stable identifiers. |
| Compose a message | [conversation.js](../web/conversation.js), [session-drafts.js](../web/session-drafts.js) | The main chat and floating window share a thread. A side conversation has a separate ID. Edits are drafts until submitted. An interrupted send can be checked against the server’s submission record. |
| Accept a command | [server.py](../app/server.py), [actions.py](../app/actions.py), [store.py](../app/store.py) | FastAPI routes a workspace action to a registered handler. The handler validates its input and the acting member’s access. The database records the request ID and accepted job together for a retried send. |
| Prepare work | [jobs.py](../app/jobs.py), [queueing.py](../app/queueing.py), [worker.py](../app/worker.py) | Each job records the requester, thread, target, permissions and input versions. A file lock elects one dispatcher per database. Admitted jobs move from queued to running. The [queue guide](QUEUE.md) covers rooms, capacity and ordering. |
| Resolve a turn | [runner.py](../app/runner.py), [history.py](../app/history.py) | The runner checks current access and versions. A read can return a result, a question can wait for an answer, and a proposed write can wait for a decision. An answer or approval sends work back through the queue. |
| Show the outcome | [decisions.js](../web/decisions.js), [canvas.js](../web/canvas.js), [dock.js](../web/dock.js) | The transcript, Canvas and dock use the same job. The receipt exposes steps and a result or output link. Reading a reply or dismissing a notification leaves the underlying approval unchanged. |

## Two paths through the same worker

**Read an agenda.** [Meeting prep](MEETING.md) can ask for a topic and resume after restart. The [brief builder](../app/meeting_brief.py) quotes attached text and asks [Brain](../app/brain.py) for permitted, approved notes. It stores versioned citations and the result on the private job. Imported or inferred knowledge awaits review. A later handoff checks the receiving agent’s access to the cited evidence.

**Create a page.** With Ask me first enabled, send `/page Field notes | Bring the map.` Review the proposed name and text before saving. The worker checks the job again before applying a decision. Declining leaves no page. A successful save produces an artifact linked from the receipt. [Page chat](PAGES.md) explains how revisions and restores work. A retry has its own identity.

The local dispatcher can continue while a browser tab is closed, provided a server is running. Closing the last server stops background work. See [database migrations and recovery](DATABASE.md) for interrupted work and [local folder output](FOLDERS.md) for the separate case where a filesystem write may have finished before its receipt was saved.

## What needs a separate service

The default local tools support explicit commands. General model chat needs a compatible local provider selected by the operator. [Browser reads](BROWSER.md), [local tool calls](LOCAL-TOOLS.md) and [folder access](FOLDERS.md) each require their own configuration. A catalog listing or an installed specialist does not connect an account. Native Mac permissions, cloud execution, billing and provider delivery remain outside the tested local flows.

## Check a change

Run the full suite from the repository root with `python3 -m unittest discover -s tests -v`. The browser fixtures run real loopback servers with disposable databases. For a short tour of the two paths above, run the following command.

```sh
python3 -m unittest -v tests.test_meeting_brief tests.test_meeting_brief_ui tests.test_chat_ui
```

Use the [parity matrix](PARITY.md) to find the evidence and dependencies for a screen. The [example gallery](EXAMPLES.md) and [visual checks](COMPARISONS.md) use synthetic workspaces. Keep original captures and comparison overlays outside the repository.
