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
