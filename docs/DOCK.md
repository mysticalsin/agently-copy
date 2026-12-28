# Agent dock and floating chat

[The cropped Linus conversation](examples/F-detail.png) uses the **same thread** as its full-page chat. The local `/room` command produces a numbered planning checklist. The exchange shown in F doesn't demonstrate which prompt triggers that result. Its prompt, the four-step disclosure and the reply are observations, with no assumed connection between the prompt and any automatic action. The menu choices and keyboard bindings below are local design decisions where the recording doesn't show them.

Open **Settings → Agent dock** and turn the dock on. Linus stays first. Use **+** to pin another agent. The dock and notch can be switched on separately. **Above other apps** requests a separate Chromium Document Picture-in-Picture window after a click. The operating system and browser decide where it goes. Returning to the main window or switching workspaces closes that window. The local notch runs inside the app. Native macOS window levels, display attachment, shortcuts above other apps and camera-cutout positioning need macOS evidence.

## Actions

| In the dock | Keyboard | Result |
| --- | --- | --- |
| Select a face | Up, Down, Home, End | Focus moves between faces and the add button. |
| Toggle the chat | Enter, Space | Open the agent's main conversation. Escape closes the chat and returns focus. |
| Open the face menu | Shift+F10 or Context Menu | Keep, unpin, change order, mark as read, open the full chat or go to settings as applicable. |
| Reorder pinned faces | Alt+Up, Alt+Down | Save the new order for this workspace. |
| Move along the edge | Alt+Page Up, Alt+Page Down | Move by 5% of window height. Alt+Home and Alt+End go to the limits. Drag vertically with the pointer. Escape cancels a drag. |
| Open the activity strip | Alt+Space if enabled and available to the window | See active work or the privacy message. |

Open the main conversation, type a draft, and open its dock face. The draft follows the thread. A separate side chat or job branch has its own draft. The 380 × 540 point floating window aligns to its active face and stays inside the available viewport.

Watch [Linus open, respond and reopen](motion/floating.webp). The example runs a single local task. In a short window the draft field scrolls so the transcript stays visible. Keyboard pinning and reordering return focus to the affected face. Removing the last visible copy of a face returns focus to **Pin an agent**.

## Reading and deciding

An ended run or a wait for input can make the agent appear temporarily on the dock. Showing dots and showing temporary agents are separate preferences. With the dock enabled, a visible main transcript near the latest reply or **Mark as read** advances a per-person, per-workspace read marker. Hidden documents, open dialogs, room threads and scrolled-back transcripts don't automatically clear the main thread. A transaction skips stale versions. A reply received while an older version was open can still raise a dot. Read state never grants approval.

See a [running task](examples/U-notch-run.png), its [new reply](examples/U-dock-unread.png), the [decision after viewing](examples/U-dock-reviewed.png), and the [left dock](examples/U-dock-left.png). The gallery declines that request and verifies no artifact exists.

If Files or a floating chat covers the bottom centre of a reply, its dot stays until the reply is exposed. Resizing the window triggers a fresh visibility check. Clicking outside the floating chat removes its temporary face once the reply has been read. Unread agents stay on the dock.

Run `python3 -m unittest tests.test_read_markers tests.test_read_markers_ui tests.test_dock_ui tests.test_panels_ui tests.test_companion tests.test_chat_ui -v` to exercise these paths against temporary SQLite files.

## Notch requests

The [Mac guide](https://agently.dev/guides/needs-you) describes **Dismiss** for an approval on the notch. In this build, open the in-window strip and find a [pending decision](examples/U-notch-request.png). Dismiss takes just this version off your strip. The [Canvas ticket](examples/U-notch-dismiss.png), chat card and window title still reflect the request. Expand Dismissed for a local [Restore](examples/U-notch-restore.png) control, or choose [Review](examples/U-notch-review.png) to open the original request. A changed request reappears. Each room member sees their own decisions. A member who requests work and the person hosting it may have separate decisions on the same run.

The [activity guide](https://agently.dev/guides/set-up-the-notch) describes short completion lines and longer failures. The local strip shows a tool and its recorded step count while active. It shows a completion for three seconds and an error for ten. The expanded list keeps those results for twelve and sixty seconds. Hide details conceals the counts and descriptions manually. This build has no system-wide screen sharing detector, haptics or native menu bar.

Desktop banners start off. With existing browser permission and an explicit banner opt-in, the running tab can attempt a [two-minute reminder](https://agently.dev/help/app/notifications) for an unanswered question. Quiet hours, pausing, agent levels and manual hiding apply. Only one tab can claim the delayed attempt for a particular version. A crash or browser failure after a claim can lose the alert. The question remains in Needs you. No background process sends alerts when all tabs are closed. No browser grant was requested or delivery confirmed by the local tests.

Run `python3 -m unittest tests.test_notch tests.test_notch_ui -v` to check revision handling, dismissal, elapsed display time, restart, role boundaries and claim deduplication.
