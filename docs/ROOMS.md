# Rooms

## People and tasks

In a room's main conversation, **Assign task** creates a task for a current person. You can also type `@`, move with the arrow keys and choose a teammate with Enter or Tab. Choosing a person opens a review form. Choosing an agent changes the draft recipient. The local runner executes agent requests as jobs. It does not infer an assignment to another person from prose.

Everyone in a room sees its history. The goal and open count above the chat open **Status**, which lists people and active jobs. The personal count includes tasks assigned to you and decisions you can make on agent jobs. Closing a chat or changing screens does not complete a task. Use the room's transcript, search or Needs you to find the task again.

- The assignee can post progress, block with a reason, resume and complete with an outcome. The requester or room owner can cancel or reassign an active task.
- Follow-ups are off unless the requester chooses an interval. Hourly, daily and every three days are elapsed durations. Progress, resuming or reassignment restarts the quiet period. Three reminders without an update block the task. The requester also sees a blocked task in Needs you.
- The dispatcher processes at most one overdue reminder per task on restart. It schedules the next interval from that check. Events live in SQLite, with the latest 100 visible per task. No external message or provider call is involved.
- Removal of the requester or assignee cancels their outstanding tasks. A departing member loses the room's history. Shared activity remains visible to remaining members. Deleting an account removes structured attribution from retained task updates.

The [room guide](https://agently.dev/guides/agents-in-a-room) describes the count, assignments, follow-ups and blocking. Their exact controls, cadence and recovery rules were unavailable in the captures. These are explicit local choices. See [person assignment](examples/U-room-assign.png), [blocked task](examples/U-room-blocked.png) and [recorded outcome](examples/U-room-outcome.png).
