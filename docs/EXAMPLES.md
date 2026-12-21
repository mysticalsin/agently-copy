# Examples in Git

These are screenshots of this build running on Linux Chromium with synthetic data. The [observation ledger](REFERENCE.md) describes the original Mac captures. Each letter identifies the matching reference or request. U marks local outcomes that were never observed in the supplied videos.

The browser uses 1728 × 1084 at 2×, or 1728 × 1117 with a 33-point in-window activity area. Public images contain one pixel per logical point. F-detail uses the 621 × 785 logical crop. U-window shows a 456 × 560 auxiliary window. No original screenshots, recordings, account information, provider inventory or unrelated desktop content are included.

Regenerate from a temporary database with `python3 -m tools.gallery`. This exercises the same worker used by the application. It advances one transaction at a time for short-lived states. The date, time, sample prompts, empty services, agent configuration and local controls differ from the reference. No credentials are needed.

[Chat](examples/H.png) · [Browser](examples/B.png) · [Canvas](examples/C.png) · [Appearance](examples/S.png) · [Floating Linus](examples/F-detail.png) · [Thinking](examples/X-thinking.png)

![Floating Linus with a local room checklist](examples/F-detail.png)

| Key | Local example |
| --- | --- |
| H | [Idle Research partner and the Agents tooltip](examples/H.png) |
| B | [Browser open beside the conversation, local reader disconnected](examples/B.png) |
| C | [Canvas overview at 10:31 with no runs](examples/C.png) |
| C-customize | [Keyboard and pointer layout controls](examples/C-customize.png) |
| S | [Appearance in Graphite at default text size](examples/S.png) |
| M-brain | [Brain overview with connected columns](examples/M-brain.png) |
| K-business | [Brain · Business](examples/K-business.png) |
| K-customers | [Brain · Customers](examples/K-customers.png) |
| M-people | [Brain · People](examples/M-people.png) |
| K-voice | [Brain · Voice](examples/K-voice.png) |
| K-playbooks | [Brain · Playbooks](examples/K-playbooks.png) |
| K-add-memory | [Add knowledge · Memory](examples/K-add-memory.png) |
| K-add-webpage | [Add knowledge · Webpage](examples/K-add-webpage.png) |
| K-add-document | [Add knowledge · Document](examples/K-add-document.png) |
| K-add-image | [Add knowledge · Image](examples/K-add-image.png) |
| K-learnings | [Brain · Learnings](examples/K-learnings.png) |
| K-to-review | [Brain · To review](examples/K-to-review.png) |
| K-sources | [Brain · Sources](examples/K-sources.png) |
| K-source-dialog | [Selectable source types and integration availability](examples/K-source-dialog.png) |
| M-browse | [Marketplace · team and specialist rows](examples/M-browse.png) |
| M-specialists | [Marketplace · more specialists](examples/M-specialists.png) |
| M-teams | [Marketplace · Teams](examples/M-teams.png) |
| M-agents | [Marketplace · Agents](examples/M-agents.png) |
| M-skills | [Marketplace · Skills](examples/M-skills.png) |
| M-apps | [Marketplace · Apps](examples/M-apps.png) |
| M-yours | [Marketplace · Yours](examples/M-yours.png) |
| M-kind | [Artifacts · Kind](examples/M-kind.png) |
| M-made-by | [Artifacts · Made by](examples/M-made-by.png) |
| M-list | [Artifacts · empty list view](examples/M-list.png) |
| M-grid | [Artifacts · empty grid view](examples/M-grid.png) |
| N-room | [Room name and available participants](examples/N-room.png) |
| N-participants | [Selected participants before room creation](examples/N-participants.png) |
| N-hire | [Agent job prompt and six presets](examples/N-hire.png) |
| N-preset | [Selected preset and enabled Draft action](examples/N-preset.png) |
| N-outside | [Outside agent menu](examples/N-outside.png) |
| N-card | [Agent Card form](examples/N-card.png) |
| N-sign-in | [API key sign-in selected with credential entry disabled](examples/N-sign-in.png) |
| R-agent | [Company writer · Agent](examples/R-agent.png) |
| R-browser | [Company writer · Browser](examples/R-browser.png) |
| R-computer | [Company writer · Computer](examples/R-computer.png) |
| R-files | [Company writer · Files](examples/R-files.png) |
| R-drafts | [Company writer · Drafts](examples/R-drafts.png) |
| R-side-chat | [Company writer · Side chat](examples/R-side-chat.png) |
| R-schedules | [Company writer · Schedules](examples/R-schedules.png) |
| R-memory | [Company writer · Memory](examples/R-memory.png) |
| R-skills | [Company writer · Skills](examples/R-skills.png) |
| R-apps | [Company writer · Apps](examples/R-apps.png) |
| Q-prefill | [Schedule prompt inserted in the main composer](examples/Q-prefill.png) |
| Q-memory | [Single memory form before entry](examples/Q-memory.png) |
| Q-side | [Empty side chat with separate composer](examples/Q-side.png) |
| Q-menu | [Side chat actions](examples/Q-menu.png) |
| Q-page | [Side chat as a full page](examples/Q-page.png) |
| A-overview | [Company writer · settings](examples/A-overview.png) |
| A-runs-on | [Company writer · Runs on](examples/A-runs-on.png) |
| A-model | [Company writer · synthetic configured names, no provider contact](examples/A-model.png) |
| A-thinking | [Company writer · Thinking](examples/A-thinking.png) |
| A-permission | [Company writer · Permission](examples/A-permission.png) |
| L-usage | [Usage · seven days with no metered activity](examples/L-usage.png) |
| L-overview | [Research partner · settings](examples/L-overview.png) |
| L-runs-on | [Research partner · Runs on](examples/L-runs-on.png) |
| L-model | [Research partner · synthetic configured names, no provider contact](examples/L-model.png) |
| L-thinking | [Research partner · Thinking](examples/L-thinking.png) |
| L-permission | [Research partner · Permission](examples/L-permission.png) |
| T-profile | [Settings · Profile](examples/T-profile.png) |
| T-notifications | [Settings · Notifications](examples/T-notifications.png) |
| T-devices | [Settings · Devices](examples/T-devices.png) |
| T-privacy | [Settings · Privacy](examples/T-privacy.png) |
| T-linus | [Settings · Linus](examples/T-linus.png) |
| T-notch | [Settings · Notch](examples/T-notch.png) |
| T-plans-and-keys | [Settings · Plans and keys](examples/T-plans-and-keys.png) |
| T-how-agents-run | [Settings · How agents run](examples/T-how-agents-run.png) |
| T-connected-agents | [Settings · Connected agents](examples/T-connected-agents.png) |
| T-agent-dock | [Settings · Agent dock](examples/T-agent-dock.png) |
| T-billing | [Settings · Billing](examples/T-billing.png) |
| T-connections | [Settings · Connections](examples/T-connections.png) |
| W-workspace | [Settings · Workspace](examples/W-workspace.png) |
| W-invite | [Local invitation form with a role selector](examples/W-invite.png) |
| W-delete | [Delete confirmation with the destructive action disabled](examples/W-delete.png) |
| P-opencode | [Provider sheet · OpenCode free models, Ollama](examples/P-opencode.png) |
| P-key | [Key storage unavailable, no credential entered](examples/P-key.png) |
| P-chatgpt | [Provider sheet · Your ChatGPT plan](examples/P-chatgpt.png) |
| P-claude | [Provider sheet · Your Claude plan](examples/P-claude.png) |
| P-google | [Provider sheet · Your Google AI plan](examples/P-google.png) |
| P-grok | [Provider sheet · Your Grok plan](examples/P-grok.png) |
| F | [Linus, 4 steps, numbered room questions and the dock](examples/F.png) |
| F-detail | [Floating conversation and dock at the reference crop size](examples/F-detail.png) |
| F-steps | [Local run details expanded](examples/F-steps.png) |
| F-menu | [Open the same conversation in full or review room settings](examples/F-menu.png) |
| V-queued | [Persistent local work queue](examples/V-queued.png) |
| V-open | [Runner active · open](examples/V-open.png) |
| V-closed | [Runner active · closed](examples/V-closed.png) |
| V-reopened | [Runner active · reopened](examples/V-reopened.png) |
| V-computer | [Runner active · computer](examples/V-computer.png) |
| V-files | [Runner active · files](examples/V-files.png) |
| X-chat | [Text-only discussion of a proposed local file](examples/X-chat.png) |
| X-thinking | [Conditional reply, Thinking, queue composer and stop](examples/X-thinking.png) |
| X-followup | [Local tool explains the separate decision, no write](examples/X-followup.png) |
| U-approval | [Local approval card, reference outcome unknown](examples/U-approval.png) |
| U-result | [Durable artifact created after approval](examples/U-result.png) |
| U-receipt | [Local receipt with steps and output link](examples/U-receipt.png) |
| U-preview | [Text preview opened from the receipt](examples/U-preview.png) |
| U-workflow | [Local workflow setup with two parallel cards and a second reviewer](examples/U-workflow.png) |
| U-proposal | [Room owner reviews the workflow before any work starts](examples/U-proposal.png) |
| U-cards | [Two tasks assigned by the lead, both running](examples/U-cards.png) |
| U-review | [Combined report and a separate page approval](examples/U-review.png) |
| U-check | [Reviewer receipt with the scope of its check and a citation](examples/U-check.png) |
| U-report | [Saved page opened from its job](examples/U-report.png) |
| U-denied | [Declined draft, retry and feedback choices](examples/U-denied.png) |
| U-feedback | [Room status with a private room’s saved feedback](examples/U-feedback.png) |
| U-window | [Pinned agent in a separate Chromium Picture-in-Picture window](examples/U-window.png) |
| T-pause | [Notification pause options in the profile time zone](examples/T-pause.png) |
| T-sounds | [Per-agent overrides and local sound controls](examples/T-sounds.png) |
| U-search-setting | [Search across accessible settings by control name](examples/U-search-setting.png) |
| T-notch-on | [Responsive notch previews and active size sliders](examples/T-notch-on.png) |
| U-notch-card | [Explicit local preview over the card preferences](examples/U-notch-card.png) |
| N-empty | [Empty Rooms page with New room action](examples/N-empty.png) |
| A-expanded | [Company writer · expanded model list with synthetic names](examples/A-expanded.png) |
| N-methods | [All four sign-in options before selection](examples/N-methods.png) |
