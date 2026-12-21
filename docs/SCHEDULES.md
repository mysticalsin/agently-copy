# Scheduling local work

Open an agent’s **Schedules** rail and select **New schedule**. The composer keeps the recorded prefill. Add a task and submit to review the schedule. Plain English cadences can also start the same review from an empty composer.

| Example | Suggested setting |
| --- | --- |
| `Every Monday at 8, /today` | Monday at 08:00 |
| `Every weekday at 2:30 pm, /search trail` | Monday to Friday at 14:30 |
| `Every 3 hours, /today` | 08:00, 11:00, 14:00, 17:00 and 20:00 |
| `On the 1st of every month at 9, /today` | First day at 09:00 |
| `Once on 2030-06-04 at 10:15, /today` | One run on the chosen date |

The [parser](../web/schedule-language.js) covers a small English grammar. Check the prompt, time zone and recurrence before saving. An unsupported cadence after the prefill stays in the task text and the editor uses its defaults. Other messages use the normal chat route. Use the editor for custom ranges. **Edit** changes the fields directly. **Change** starts a request in chat for a new cadence, Pause or Resume. An existing unsent message is preserved. Review the before and after values and confirm. These local editing screens are based on the [guide](https://agently.dev/guides/schedules) and [management help](https://agently.dev/help/app/manage-schedule). The recording ends before submission.

## Timing and recovery

- Each due time uses the schedule’s IANA zone. Displayed times for past and future runs use the profile zone. Spring gaps move forward. Repeated wall times run once. End-of-month dates clamp to the last day. Skip weekends omits those dates.
- The dispatcher runs only while the server is up. On restart, **Wait** catches up the latest due slot and records the earlier ones as missed. **Skip** ignores runs delayed by at least a minute. This grace interval is a local choice.
- A queued or running job prevents another launch. **Run now** may start another job while an answer is pending. The previous request remains open. The regular timer skips unanswered questions and changed decisions. An untouched automatic approval can be superseded when a newer occurrence reaches the identical proposal under the same configuration. An outstanding scheduled approval expires after seven days.
- Each missed time is stored in the local database. Consecutive misses with the same cause share an expandable entry. Recent runs includes the newest 30 entries. Open a group to load each time, 100 per page. Open a receipt to see its steps, outputs and timing. Deleting a schedule removes its missed-time history and leaves jobs and receipts in the conversation.

## Access and limits

Personal schedules are private by default. **Share with workspace members** previews the name, instructions and timing before sharing. Other members see that plan in Canvas and its name and dates on their calendar snapshot. They have no access to the private agent, chat or results through that plan. Unsharing removes it from live views. A previously downloaded calendar cannot be recalled.

Room schedules post to the room. The editor checks the participants and lead again at save time. Changing the roster or policy pauses standing work, and a job pinned to the previous lead cannot restart under a different lead. Create a replacement for the new lead. This is a local implementation of [the documented room behavior](https://agently.dev/help/app/schedules).

**Notify me** controls successful personal results. Questions and failures still respect the app’s general notification settings. Notifications require an open window. The local build has no cloud failover, connected app preflight, credit accounting or live calendar subscription. A download provides a read-only 60-day iCalendar file.

See [schedule tests](../tests/test_schedules.py), [browser journeys](../tests/test_schedules_ui.py) and [the database notes](DATABASE.md).
