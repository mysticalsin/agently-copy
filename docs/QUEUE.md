# Which job starts next?

The [guide](https://agently.dev/guides/how-many-tasks-at-once) describes three local tasks per member and a separate shared cloud pool. The [help article](https://agently.dev/help/app/runs-at-once) describes concurrent answers in one **cloud** conversation. Both describe serial answers locally. T shows the two settings. X shows another message can be queued during thinking. No captured run establishes the scheduling order, waiting policy or hosted behavior.

## Local behavior

The SQLite file represents one local installation. A person has up to **three running tasks across all workspaces in the file**. There is no shared cloud worker. The 20 waiting jobs described for cloud work do not limit local chat submissions. Changing a room or chat does not cancel work. An older build allowed a lower per-workspace resource ceiling. A saved lower value stays in effect until an admin chooses **Restore default**. That change has no effect on the three-slot maximum.

- The dispatcher processes current completions first, then selects eligible requests in creation order with SQLite insertion order breaking ties. A busy conversation does not hold up unrelated conversations. There is one dispatcher per database, even when several local processes serve different people.
- Each main, side and document chat has a single active answer. A room reserves its discussion for one top-level request at a time. Cards on a room workflow may run together up to the workflow limit. A coordinator waiting on its cards holds the room but leaves the actual run slots for work and review turns.
- A shared room explicitly running on its owner's computer consumes that owner's budget after the owner agrees. This accounting never transfers ownership of the request, access to the owner's private notes, or authority to approve a proposed change.
- A question, approval or manual browser takeover releases the slot. Answering returns that job to the queue using its original position. This is a local policy. It lets people ask other questions while a decision is open.
- Each turn has its own Stop button. It can be reached with Tab, including while the pointer is outside the reply. A queued job can stop before it starts. A model or public read already in progress can finish outside the queue, but its late result cannot apply after cancellation.
- An interrupted external request fails for review. A local write that may already have reached a folder has a distinct unconfirmed result. See [storage recovery](DATABASE.md) and [folder output](FOLDERS.md).

Compare [a follow-up](examples/U-queue-chat.png), [Stop on the second message](examples/U-queue-stop.png), [four chats](examples/U-queue-local.png) and [the result](examples/U-queue-finished.png). For automated checks run `python3 -m unittest tests.test_queueing tests.test_queueing_ui tests.test_runs tests.test_rooms -v`.

## Needs you and review order

The [Needs you guide](https://agently.dev/guides/needs-you) describes moving rows to change the order for a day and retaining a longer preference. In the build, the server derives a list of actionable IDs from the viewer’s own questions, approvals, drafts, eligible memory comparisons and room decisions. The person who needs to act can change during a shared job. The chat, Canvas, notch and agent list use the same records.

Drag a row in Needs you, use **Alt+Up** or **Alt+Down** on a focused action, or open **Needs you options → Change order**. The listed IDs keep their sequence for 24 hours after the latest move. Resolved items drop out and new requests follow the held rows. An intervening decision or move makes a stale order unsavable. Changing order cannot accept, edit or refuse a request. **Reset order and preferences** clears both effects for this member of this workspace.

The exact ranking algorithm is unknown. Locally, direct requests from the last day come before scheduled and older ones. Within each group a move adjusts the source agent's preference by one step, bounded to three steps either way. The latest 100 source preferences are kept. More recent updates break ties. The order table contains IDs, weights, version and time. Membership removal drops the row.

**Not now** sets a local email draft aside unsent across all windows. It no longer counts toward Needs you or runs. Restore it in the chat, in Drafts or through **How it ranks → Filtered, snoozed and handled**. Restore rechecks the current agent and returns that same draft to review. **Dismiss** and **No** on the review card decline the request. Email delivery, external inbox ranking and sender muting require additional integration work. See the [review screens](examples/U-inbox-order.png) and [restore screen](examples/U-mail-restore.png).

Run `python3 -m unittest tests.test_attention tests.test_attention_ui tests.test_mail tests.test_mail_ui -v`.
