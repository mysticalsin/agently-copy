# Find my agents

[From your chats](examples/U-find-list.png) · [Rule review](examples/U-find-rules.png) · [Team](examples/U-find-team.png) · [Reminder](examples/U-find-reminder.png)

The [public guide](https://agently.dev/guides/find-agents-in-your-chats) describes a Mac workflow with a connected plan. The local reader works with files selected by the user. There is no native history scan, plan access or remote processing. The results are topic matches. A user still needs to decide whether each match describes a real job.

## Run it locally

1. In Marketplace, choose **Find my agents**. Choose a ChatGPT or Claude conversations export in JSON or ZIP format. The reader checks the count locally. Use a synthetic file for testing.
2. Choose the newest 1,000 or all conversations and select **Read my chats**. The tab checks only human messages for fixed patterns. Each topic counts once per chat. A result must be present in at least three chats. Some sequences of tasks map to team templates. These are deterministic suggestions and can be inaccurate.
3. Leave it running in this tab with **Run in background**. Reopen it through the working list or Marketplace. Browser offline status pauses the scan. Stop, close the tab or change workspaces to discard an unfinished scan. A browser lock limits concurrent reads within one origin where supported. After a completed scan, a failed save can be retried in that tab.
4. Inspect **Details** for a suggested job. Uncheck unwanted rules. A frequency appears if it is present in more than half the matching chats. Only an explicit choice adds a paused 9 AM search schedule. Review its actual prompt before enabling it. The schedule is an editable local starting point. It cannot query any disconnected app.
5. **Hire all** shows another review before adding eligible agents in one transaction. Jobs with disconnected app dependencies require individual review. Team hires create a private room without running a job. **Review agent** opens the ordinary editable agent form. Skipped jobs stay in the list with an undo control.
6. Reopen Marketplace after a restart to see the saved list, read a fresh export or clear it. Linus can surface up to one unfilled role per week. Clearing these suggestions, removing the member or reaching 30 days removes the private report. Previously chosen roles keep their own configuration.

## Boundaries

- The tab worker reads up to 50 MB and 500,000 conversations. It sorts by available creation timestamps and checks ChatGPT user messages and Claude human messages. It suppresses email-like tokens, links and digits before matching. Raw texts, message IDs, URLs, filenames and matching excerpts are excluded from its result format.
- The local server validates catalog names, distinct counts, a small list of rule IDs and three frequency labels. It stores a personal report in the current workspace. There is no original export upload. Saved matches can still reveal topics of interest. Anyone with access to the unencrypted local database can read its contents.
- No original conversation supplies instructions, code, connectors or credentials. Selected rule labels resolve to neutral text from the local catalog when an agent is hired. The app never signs into an external service during this workflow.
- The reminder and expiry clock runs while the local service is active and catches up after restart. Closing the tab after the server has received a completed report may leave the report saved. **Clear results** removes it from the application.

## Verification

`python3 -m unittest -v tests.test_discovery tests.test_discovery_ui tests.test_market_ui tests.test_import_ui`

The tests use temporary workspaces, two local identities, a synthetic export, a controlled clock and a loopback-only browser. They inspect the POST body, distinguish separate user messages from separate conversations, test offline behavior and exercise a private room hire. Full text recognition, rule interpretation and native access by the reference application remain unverified.
