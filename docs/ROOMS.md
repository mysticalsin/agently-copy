# Rooms

## People and tasks

In a room's main conversation, **Assign task** creates a task for a current person. You can also type `@`, move with the arrow keys and choose a teammate with Enter or Tab. Choosing a person opens a review form. Choosing an agent changes the draft recipient. The local runner executes agent requests as jobs. It does not infer an assignment to another person from prose.

Everyone in a room sees its history. The goal and open count above the chat open **Status**, which lists people and active jobs. The personal count includes tasks assigned to you and decisions you can make on agent jobs. Closing a chat or changing screens does not complete a task. Use the room's transcript, search or Needs you to find the task again.

- The assignee can post progress, block with a reason, resume and complete with an outcome. The requester or room owner can cancel or reassign an active task.
- Follow-ups are off unless the requester chooses an interval. Hourly, daily and every three days are elapsed durations. Progress, resuming or reassignment restarts the quiet period. Three reminders without an update block the task. The requester also sees a blocked task in Needs you.
- The dispatcher processes at most one overdue reminder per task on restart. It schedules the next interval from that check. Events live in SQLite, with the latest 100 visible per task. No external message or provider call is involved.
- Removal of the requester or assignee cancels their outstanding tasks. A departing member loses the room's history. Shared activity remains visible to remaining members. Deleting an account removes structured attribution from retained task updates.

The [room guide](https://agently.dev/guides/agents-in-a-room) describes the count, assignments, follow-ups and blocking. Their exact controls, cadence and recovery rules were unavailable in the captures. These are explicit local choices. See [person assignment](examples/U-room-assign.png), [blocked task](examples/U-room-blocked.png) and [recorded outcome](examples/U-room-outcome.png).

## Start with Linus

Use `/room Board prep` to see the participant checklist from the floating-chat flow. Choose **Review room** to open the editor. For the separate [documented card flow](https://agently.dev/help/app/rooms), use an explicit roster and brief in your own Linus chat. The following commands assume a Research partner agent already exists.

```text
/room Board prep | Linus, Research partner | /today
/change-room Board prep | name Board packet | lead Research partner | goal Compare the reports
/open-room Board packet
```

The first named agent leads. **Show all** opens [the full review](examples/U-room-review.png) if the preview is short. **Create and post** creates the room and queues the brief as you in one transaction. A separate worker runs the request under the room's permission ceiling. Check its independent result from [the first request link](examples/U-room-post.png). A successful creation says nothing about whether that turn will succeed.

The [change review](examples/U-room-change.png) applies one list or none of it. Separate operations with a vertical bar. Additional terms include `location Local` or `location Agent default`, `access Read only` or `access Ask me first`, `add` or `remove` with an agent name, `share`, `private`, and `invite` or `exclude` with the address of an existing workspace member. Shared rooms only take workspace agents. Personal Linus stays in private rooms. Membership and policy edits stop ongoing room jobs and pause schedules here. This can differ from the timing of the Mac product.

Use `this` as the room name in the room itself. Only the lead can propose a change there. An existing participant can approve renaming and additions to an already shared room. Other changes require its owner. A request can neither enable Just do it nor add agents while it is on. Agent settings remain separate. Scheduled jobs cannot make these requests.

The room owner can ask Linus privately with `/delete-room` followed by the current name. A [separate confirmation](examples/U-room-delete.png) requires the exact name and checks the reviewed contents again. Deletion is irreversible. The command syntax, full review, name requirement, version guards and scope limits are local design choices. General natural-language interpretation, hosted plans, external channels and exact Mac approval behavior are unverified.
