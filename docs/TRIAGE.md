# Needs you

The empty widget is visible in [Canvas](examples/C.png). Agently’s [Needs you guide](https://agently.dev/guides/needs-you) and [help page](https://agently.dev/help/app/needs-you) describe populated lists. The [examples](EXAMPLES.md) show local interpretations where a populated Mac capture is missing.

## To-dos and decisions

1. On Canvas, focus the Needs you header menu. Add a to-do, give it a title and details, and optionally enter a due date. These are personal records in the current workspace, with a card in Linus’s main chat. A due date brings the task into Needs you two calendar days beforehand. Other tasks appear immediately.
2. Use a row’s [menu](examples/U-todo-options.png) to mark it done, edit it, dismiss it, open the chat or ask for a reminder. Tomorrow and Next week return it at 09:00 after one or seven calendar days in your chosen profile zone. Automatic uses your browser zone. Editing replaces a snooze. A stopped server catches up on its next start.
3. Choose How it ranks, then Filtered, snoozed and handled to [restore a task](examples/U-snoozed.png). Clear all confirms the exact displayed set of active personal to-dos. It leaves questions, decisions, promises, snoozed tasks and drafts alone. If another window changed the set, reopen the confirmation.
4. Delegate with instructions to send the title and details to Linus in your personal chat. Use `/page Checklist` to prepare a [reviewable document](examples/U-todo-review.png) or `/summary` for an extract. A stopped, declined or failed run returns the to-do. Retry is limited to its unchanged version. After successful delegation the card links to the job. You decide whether to restore the task.
5. Ask Linus “What needs me?” or use `/needs` in a personal chat to see a summary of up to 20 items. The list button opens the live records. The summary cannot be handed off or included in subsequent model history.

## Promises

Open an approved personal Brain note available to Linus, choose [Track a promise](examples/U-promise.png), select the direction, then enter the commitment and due date. The linked card is private and keeps the note revision. A promise appears in Needs you after the due day has ended. Mark done or Not a promise records the decision next to the note, preserving the original wording. A change to the note, a disabled source or removal of Brain access prevents it from being used for new work.

For a promise made to you, Follow up offers an [editable local template](examples/U-followup.png). Enter a recipient, review it and choose whether to keep the draft locally. Delivery is disconnected. The server checks the promise and current note again before it accepts the review. A separate draft still requires a decision when the promise is dismissed. No inbox, calendar or Slack feed is read, and no automatic promise recognition, interpretation of sender intent, muting or remote delivery is claimed.

## Local checks

`python3 -m unittest -v tests.test_todos tests.test_todos_ui tests.test_attention tests.test_attention_ui tests.test_mail tests.test_mail_ui` exercises the clock, membership, stale versions, delegation, unsent drafts, ordering, restart, the notch, live search and keyboard operation with temporary data.
