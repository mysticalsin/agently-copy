# Examples in Git

These are screenshots of this build running on Linux Chromium with synthetic data. The [observation ledger](REFERENCE.md) describes the original Mac captures. The evidence column identifies the source state. Timestamps link to local comparison results. Local only means the exact state or interaction was never seen. Each feature links to its route, dependencies, test notes and limitations.

The browser uses 1728 × 1084 at 2×, or 1728 × 1117 with a 33-point in-window activity area. Public images contain one pixel per logical point. F-detail uses the 621 × 785 logical crop. U-window shows a 456 × 560 auxiliary window. No original screenshots, recordings, account information, provider inventory or unrelated desktop content are included.

Regenerate from a temporary database with `python3 -m tools.gallery`. This exercises the same worker used by the application. It advances one transaction at a time for short-lived states. The date, time, sample prompts, empty services, agent configuration and local controls differ from the reference. No credentials are needed.

[Chat](examples/H.png) · [Browser](examples/B.png) · [Canvas](examples/C.png) · [Appearance](examples/S.png) · [Floating Linus](examples/F-detail.png) · [Thinking](examples/X-thinking.png)

Watch the [right rail switch panels](motion/rail.webp) or [open, use and reopen a floating chat](motion/floating.webp). See the [motion checks](COMPARISONS.md#motion-and-dimensions) for timing and limits.

![Floating Linus with a local room checklist](examples/F-detail.png)

| Key | Local example | Evidence | Feature |
| --- | --- | --- | --- |
| H | [Idle Research partner and the Agents tooltip](examples/H.png) | [PNG](COMPARISONS.md) | [Frame](PARITY.md#frame) |
| B | [Browser open beside the conversation, local reader disconnected](examples/B.png) | [PNG](COMPARISONS.md) | [Browser](PARITY.md#browser) |
| C | [Canvas overview at 10:31 with no runs](examples/C.png) | [PNG](COMPARISONS.md) | [Canvas](PARITY.md#canvas) |
| C-customize | [Keyboard and pointer layout controls](examples/C-customize.png) | Local only | [Customize](PARITY.md#customize) |
| S | [Appearance in Graphite at default text size](examples/S.png) | [PNG](COMPARISONS.md) | [Look](PARITY.md#look) |
| M-brain | [Brain overview with connected columns](examples/M-brain.png) | [M 10.60 s](FRAMES.md#m-brain) | [Overview](PARITY.md#overview) |
| K-business | [Brain · Business](examples/K-business.png) | [K 0.80 s](FRAMES.md#k-business) | [Business](PARITY.md#business) |
| K-customers | [Brain · Customers](examples/K-customers.png) | [K 2.60 s](FRAMES.md#k-customers) | [Customers](PARITY.md#customers) |
| M-people | [Brain · People](examples/M-people.png) | [M 11.44 s](FRAMES.md#m-people) | [Directory](PARITY.md#directory) |
| K-voice | [Brain · Voice](examples/K-voice.png) | [K 3.25 s](FRAMES.md#k-voice) | [Voice](PARITY.md#voice) |
| K-playbooks | [Brain · Playbooks](examples/K-playbooks.png) | [K 4.10 s](FRAMES.md#k-playbooks) | [Playbooks](PARITY.md#playbooks) |
| K-add-memory | [Add knowledge · Memory](examples/K-add-memory.png) | [K 5.10 s](FRAMES.md#k-add-memory) | [MemoryForm](PARITY.md#memoryform) |
| K-add-webpage | [Add knowledge · Webpage](examples/K-add-webpage.png) | [K 6.05 s](FRAMES.md#k-add-webpage) | [WebForm](PARITY.md#webform) |
| K-add-document | [Add knowledge · Document](examples/K-add-document.png) | [K 6.78 s](FRAMES.md#k-add-document) | [DocForm](PARITY.md#docform) |
| K-add-image | [Add knowledge · Image](examples/K-add-image.png) | [K 7.60 s](FRAMES.md#k-add-image) | [ImageForm](PARITY.md#imageform) |
| K-learnings | [Brain · Learnings](examples/K-learnings.png) | [K 9.60 s](FRAMES.md#k-learnings) | [Learnings](PARITY.md#learnings) |
| K-to-review | [Brain · To review](examples/K-to-review.png) | [K 10.85 s](FRAMES.md#k-to-review) | [Review](PARITY.md#review) |
| K-sources | [Brain · Sources](examples/K-sources.png) | [K 12.10 s](FRAMES.md#k-sources) | [Sources](PARITY.md#sources) |
| K-source-dialog | [Hover HubSpot among the source types and disconnected integrations](examples/K-source-dialog.png) | [K 12.85 s](FRAMES.md#k-source-dialog) | [SourcePicker](PARITY.md#sourcepicker) |
| M-browse | [Marketplace · team and specialist rows](examples/M-browse.png) | [M 0.80 s](FRAMES.md#m-browse) | [Market](PARITY.md#market) |
| M-specialists | [Marketplace · more specialists](examples/M-specialists.png) | [M 4.60 s](FRAMES.md#m-specialists) | [Hire](PARITY.md#hire) |
| M-teams | [Marketplace · Teams](examples/M-teams.png) | Local only | [AllTeams](PARITY.md#allteams) |
| M-agents | [Marketplace · Agents](examples/M-agents.png) | Local only | [Hire](PARITY.md#hire) |
| M-skills | [Marketplace · Skills](examples/M-skills.png) | Local only | [SkillList](PARITY.md#skilllist) |
| M-apps | [Marketplace · Apps](examples/M-apps.png) | Local only | [AppList](PARITY.md#applist) |
| M-yours | [Marketplace · Yours](examples/M-yours.png) | Local only | [YourAgents](PARITY.md#youragents) |
| M-kind | [Artifacts · Kind](examples/M-kind.png) | [M 6.55 s](FRAMES.md#m-kind) | [Kind](PARITY.md#kind) |
| M-made-by | [Artifacts · Made by](examples/M-made-by.png) | [M 7.65 s](FRAMES.md#m-made-by) | [Maker](PARITY.md#maker) |
| M-list | [Artifacts · empty list view](examples/M-list.png) | [M 8.60 s](FRAMES.md#m-list) | [View](PARITY.md#view) |
| M-grid | [Artifacts · empty grid view](examples/M-grid.png) | [M 9.65 s](FRAMES.md#m-grid) | [View](PARITY.md#view) |
| N-empty | [Empty Rooms page with New room action](examples/N-empty.png) | [N 3.40 s](FRAMES.md#n-empty) | [RoomPrompt](PARITY.md#roomprompt) |
| N-room | [Room name and available participants](examples/N-room.png) | [N 0.95 s](FRAMES.md#n-room) | [RoomPrompt](PARITY.md#roomprompt) |
| N-participants | [Selected participants before room creation](examples/N-participants.png) | [N 1.95 s](FRAMES.md#n-participants) | [RoomPrompt](PARITY.md#roomprompt) |
| N-hire | [Agent job prompt and six presets](examples/N-hire.png) | [N 4.72 s](FRAMES.md#n-hire) | [HirePrompt](PARITY.md#hireprompt) |
| N-preset | [Selected preset and enabled Draft action](examples/N-preset.png) | [N 7.00 s](FRAMES.md#n-preset) | [HirePrompt](PARITY.md#hireprompt) |
| N-outside | [Outside agent menu](examples/N-outside.png) | [N 15.30 s](FRAMES.md#n-outside) | [OutsidePrompt](PARITY.md#outsideprompt) |
| N-card | [Agent Card form](examples/N-card.png) | [N 17.90 s](FRAMES.md#n-card) | [OutsidePrompt](PARITY.md#outsideprompt) |
| N-methods | [All four sign-in options before selection](examples/N-methods.png) | [N 18.93 s](FRAMES.md#n-methods) | [OutsidePrompt](PARITY.md#outsideprompt) |
| N-sign-in | [API key sign-in selected with credential entry disabled](examples/N-sign-in.png) | [N 20.00 s](FRAMES.md#n-sign-in) | [OutsidePrompt](PARITY.md#outsideprompt) |
| R-agent | [Company writer · Agent](examples/R-agent.png) | Local only | [AboutAgent](PARITY.md#aboutagent) |
| R-browser | [Company writer · Browser](examples/R-browser.png) | [R 1.65 s](FRAMES.md#r-browser) | [Browser](PARITY.md#browser) |
| R-computer | [Company writer · Computer](examples/R-computer.png) | [R 2.75 s](FRAMES.md#r-computer) | [Computer](PARITY.md#computer) |
| R-files | [Company writer · Files](examples/R-files.png) | [R 4.10 s](FRAMES.md#r-files) | [Files](PARITY.md#files) |
| R-drafts | [Company writer · Drafts](examples/R-drafts.png) | [R 5.30 s](FRAMES.md#r-drafts) | [DraftEmpty](PARITY.md#draftempty) |
| R-side-chat | [Company writer · Side chat](examples/R-side-chat.png) | [R 6.93 s](FRAMES.md#r-side-chat) | [Side](PARITY.md#side) |
| R-schedules | [Company writer · Schedules](examples/R-schedules.png) | [R 9.00 s](FRAMES.md#r-schedules) | [Schedules](PARITY.md#schedules) |
| R-memory | [Company writer · Memory](examples/R-memory.png) | [R 9.74 s](FRAMES.md#r-memory) | [Memory](PARITY.md#memory) |
| R-skills | [Company writer · Skills](examples/R-skills.png) | [R 10.78 s](FRAMES.md#r-skills) | [SkillsRail](PARITY.md#skillsrail) |
| R-apps | [Company writer · Apps](examples/R-apps.png) | [R 12.40 s](FRAMES.md#r-apps) | [AppsRail](PARITY.md#appsrail) |
| Q-prefill | [Schedule prompt inserted in the main composer](examples/Q-prefill.png) | [Q 5.20 s](FRAMES.md#q-prefill) | [SchedulePrefill](PARITY.md#scheduleprefill) |
| Q-memory | [Single memory form before entry](examples/Q-memory.png) | [Q 7.62 s](FRAMES.md#q-memory) | [Tell](PARITY.md#tell) |
| Q-side | [Empty side chat with separate composer](examples/Q-side.png) | [Q 11.15 s](FRAMES.md#q-side) | [SideStart](PARITY.md#sidestart) |
| Q-menu | [Side chat actions](examples/Q-menu.png) | [Q 12.10 s](FRAMES.md#q-menu) | [SideOpen](PARITY.md#sideopen) |
| Q-page | [Side chat as a full page](examples/Q-page.png) | [Q 14.50 s](FRAMES.md#q-page) | [SideOpen](PARITY.md#sideopen) |
| R-computer-loading | [Loading Computer · waiting for the server](examples/R-computer-loading.png) | [R 2.08 s](FRAMES.md#r-computer-loading) | [Skeleton](PARITY.md#skeleton) |
| R-files-loading | [Loading Files · waiting for the server](examples/R-files-loading.png) | [R 3.42 s](FRAMES.md#r-files-loading) | [Skeleton](PARITY.md#skeleton) |
| R-drafts-loading | [Loading Drafts · waiting for the server](examples/R-drafts-loading.png) | [R 4.96 s](FRAMES.md#r-drafts-loading) | [Skeleton](PARITY.md#skeleton) |
| R-side-chat-loading | [Loading Side chat · waiting for the server](examples/R-side-chat-loading.png) | [R 5.82 s](FRAMES.md#r-side-chat-loading) | [Skeleton](PARITY.md#skeleton) |
| R-schedules-loading | [Loading Schedules · waiting for the server](examples/R-schedules-loading.png) | [R 8.48 s](FRAMES.md#r-schedules-loading) | [Skeleton](PARITY.md#skeleton) |
| A-memory-loading | [Loading Memory · waiting for the server](examples/A-memory-loading.png) | [A 2.88 s](FRAMES.md#a-memory-loading) | [Skeleton](PARITY.md#skeleton) |
| A-skills-loading | [Loading Skills · waiting for the server](examples/A-skills-loading.png) | [A 4.53 s](FRAMES.md#a-skills-loading) | [Skeleton](PARITY.md#skeleton) |
| A-apps-loading | [Loading Apps · waiting for the server](examples/A-apps-loading.png) | [A 9.08 s](FRAMES.md#a-apps-loading) | [Skeleton](PARITY.md#skeleton) |
| U-browser-blocked | [Local reader rejects an origin outside the enabled list](examples/U-browser-blocked.png) | Local only | [Browser](PARITY.md#browser) |
| U-offline | [Offline with draft preserved and panel retry available](examples/U-offline.png) | Local only | [Offline](PARITY.md#offline) |
| U-reconnect | [Reconnected with the same draft after retry](examples/U-reconnect.png) | Local only | [Offline](PARITY.md#offline) |
| A-overview | [Company writer · settings](examples/A-overview.png) | [A 10.82 s](FRAMES.md#a-overview) | [AgentSettings](PARITY.md#agentsettings) |
| A-runs-on | [Company writer · Runs on](examples/A-runs-on.png) | [A 11.75 s](FRAMES.md#a-runs-on) | [AgentPlace](PARITY.md#agentplace) |
| A-model | [Company writer · synthetic configured names, no provider contact](examples/A-model.png) | [A 14.15 s](FRAMES.md#a-model) | [ModelSheet](PARITY.md#modelsheet) |
| A-expanded | [Company writer · expanded model list with synthetic names](examples/A-expanded.png) | [A 14.90 s](FRAMES.md#a-expanded) | [ModelSheet](PARITY.md#modelsheet) |
| A-thinking | [Company writer · Thinking](examples/A-thinking.png) | [A 16.98 s](FRAMES.md#a-thinking) | [Effort](PARITY.md#effort) |
| A-permission | [Company writer · Permission](examples/A-permission.png) | [A 19.85 s](FRAMES.md#a-permission) | [AgentPermission](PARITY.md#agentpermission) |
| L-usage | [Usage · seven days with no metered activity](examples/L-usage.png) | [L 3.20 s](FRAMES.md#l-usage) | [Usage](PARITY.md#usage) |
| L-overview | [Research partner · settings](examples/L-overview.png) | [L 7.35 s](FRAMES.md#l-overview) | [AgentSettings](PARITY.md#agentsettings) |
| L-runs-on | [Research partner · Runs on](examples/L-runs-on.png) | [L 8.15 s](FRAMES.md#l-runs-on) | [AgentPlace](PARITY.md#agentplace) |
| L-model | [Research partner · synthetic configured names, no provider contact](examples/L-model.png) | [L 12.72 s](FRAMES.md#l-model) | [ModelFilter](PARITY.md#modelfilter) |
| L-thinking | [Research partner · Thinking](examples/L-thinking.png) | [L 14.70 s](FRAMES.md#l-thinking) | [Effort](PARITY.md#effort) |
| L-permission | [Research partner · Permission](examples/L-permission.png) | [L 17.20 s](FRAMES.md#l-permission) | [AgentPermission](PARITY.md#agentpermission) |
| T-profile | [Settings · Profile](examples/T-profile.png) | Local only | [Profile](PARITY.md#profile) |
| T-notifications | [Settings · Notifications](examples/T-notifications.png) | [T 2.40 s](FRAMES.md#t-notifications) | [Notify](PARITY.md#notify) |
| T-pause | [Notification pause options in the profile time zone](examples/T-pause.png) | Local only | [NoticePause](PARITY.md#noticepause) |
| T-sounds | [Pinned notification sections, agent overrides and local sound controls](examples/T-sounds.png) | [T 3.55 s](FRAMES.md#t-sounds) | [Notify](PARITY.md#notify) |
| T-devices | [Settings · Devices](examples/T-devices.png) | [T 4.60 s](FRAMES.md#t-devices) | [Devices](PARITY.md#devices) |
| T-privacy | [Settings · Privacy](examples/T-privacy.png) | [T 6.10 s](FRAMES.md#t-privacy) | [Privacy](PARITY.md#privacy) |
| U-search-setting | [Search across accessible settings by control name](examples/U-search-setting.png) | Local only | [SettingList](PARITY.md#settinglist) |
| T-linus | [Settings · Linus](examples/T-linus.png) | Local only | [Linus](PARITY.md#linus) |
| T-notch | [Settings · Notch](examples/T-notch.png) | [T, different host](REFERENCE.md#settings-measurements) | [NotchSettings](PARITY.md#notchsettings) |
| T-notch-on | [Responsive notch previews and active size sliders](examples/T-notch-on.png) | [T, different host](REFERENCE.md#settings-measurements) | [NotchSettings](PARITY.md#notchsettings) |
| U-notch-card | [Explicit local preview over the card preferences](examples/U-notch-card.png) | Local only | [NotchSettings](PARITY.md#notchsettings) |
| T-plans-and-keys | [Settings · Plans and keys](examples/T-plans-and-keys.png) | [T 9.50 s](FRAMES.md#t-plans-and-keys) | [Plans](PARITY.md#plans) |
| T-how-agents-run | [Settings · How agents run](examples/T-how-agents-run.png) | [T 10.60 s](FRAMES.md#t-how-agents-run) | [RunDefaults](PARITY.md#rundefaults) |
| T-connected-agents | [Settings · Connected agents](examples/T-connected-agents.png) | [T 12.18 s](FRAMES.md#t-connected-agents) | [Connected](PARITY.md#connected) |
| T-agent-dock | [Settings · Agent dock](examples/T-agent-dock.png) | [T 13.00 s](FRAMES.md#t-agent-dock) | [DockSettings](PARITY.md#docksettings) |
| T-billing | [Settings · Billing](examples/T-billing.png) | Local only | [Billing](PARITY.md#billing) |
| T-connections | [Settings · Connections](examples/T-connections.png) | [T 14.00 s](FRAMES.md#t-connections) | [Connections](PARITY.md#connections) |
| W-workspace | [Settings · Workspace](examples/W-workspace.png) | [User report](REFERENCE.md#follow-up-examples) | [WorkspaceReport](PARITY.md#workspacereport) |
| W-invite | [Local invitation form with a role selector](examples/W-invite.png) | [User report](REFERENCE.md#follow-up-examples) | [WorkspaceReport](PARITY.md#workspacereport) |
| W-delete | [Delete confirmation with the destructive action disabled](examples/W-delete.png) | [User report](REFERENCE.md#follow-up-examples) | [WorkspaceReport](PARITY.md#workspacereport) |
| P-opencode | [Provider sheet · OpenCode free models, Ollama](examples/P-opencode.png) | [P 2.78 s](FRAMES.md#p-opencode) | [PlanCheck](PARITY.md#plancheck) |
| P-key | [Key storage unavailable, no credential entered](examples/P-key.png) | [P 5.07 s](FRAMES.md#p-key) | [PlanKey](PARITY.md#plankey) |
| P-chatgpt | [Provider sheet · Your ChatGPT plan](examples/P-chatgpt.png) | [P 10.18 s](FRAMES.md#p-chatgpt) | [PlanAccounts](PARITY.md#planaccounts) |
| P-claude | [Provider sheet · Your Claude plan](examples/P-claude.png) | [P 12.53 s](FRAMES.md#p-claude) | [PlanInstall](PARITY.md#planinstall) |
| P-google | [Provider sheet · Your Google AI plan](examples/P-google.png) | [P 14.68 s](FRAMES.md#p-google) | [PlanInstall](PARITY.md#planinstall) |
| P-grok | [Provider sheet · Your Grok plan](examples/P-grok.png) | [P 16.46 s](FRAMES.md#p-grok) | [PlanInstall](PARITY.md#planinstall) |
| F | [Linus, 4 steps, numbered room questions and the dock](examples/F.png) | [Inline F](REFERENCE.md#follow-up-examples) | [DockChat](PARITY.md#dockchat) |
| F-detail | [Floating conversation and dock at the reference crop size](examples/F-detail.png) | [Inline F](REFERENCE.md#follow-up-examples) | [DockChat](PARITY.md#dockchat) |
| F-steps | [Local run details expanded](examples/F-steps.png) | Local only | [DockChat](PARITY.md#dockchat) |
| F-menu | [Open the same conversation in full or review room settings](examples/F-menu.png) | Local only | [DockChat](PARITY.md#dockchat) |
| V-queued | [Persistent local work queue](examples/V-queued.png) | Local only | [Queue](PARITY.md#queue) |
| V-open | [Runner active · open](examples/V-open.png) | [V 0.60 s](FRAMES.md#v-open) | [Transitions](PARITY.md#transitions) |
| V-closed | [Runner active · closed](examples/V-closed.png) | [V 1.80 s](FRAMES.md#v-closed) | [Transitions](PARITY.md#transitions) |
| V-reopened | [Runner active · reopened](examples/V-reopened.png) | [V 3.62 s](FRAMES.md#v-reopened) | [Transitions](PARITY.md#transitions) |
| V-computer | [Runner active · computer](examples/V-computer.png) | [V 4.68 s](FRAMES.md#v-computer) | [Transitions](PARITY.md#transitions) |
| V-files | [Runner active · files](examples/V-files.png) | [V 5.66 s](FRAMES.md#v-files) | [Transitions](PARITY.md#transitions) |
| U-draft-approval | [Local draft awaiting a separate decision](examples/U-draft-approval.png) | Local only | [Approval](PARITY.md#approval) |
| X-chat | [Two ordinary requests, each with a proposed local file](examples/X-chat.png) | [X 0.35 s](FRAMES.md#x-chat) | [PlainConfirmation](PARITY.md#plainconfirmation) |
| X-thinking | [Conditional reply, Thinking, queue composer and stop](examples/X-thinking.png) | [X 5.80 s](FRAMES.md#x-thinking) | [PlainConfirmation](PARITY.md#plainconfirmation) |
| X-followup | [Local tool explains the separate decision, no write](examples/X-followup.png) | Local only | [PlainConfirmation](PARITY.md#plainconfirmation) |
| U-approval | [Local approval card, reference outcome unknown](examples/U-approval.png) | Local only | [Approval](PARITY.md#approval) |
| U-result | [Durable artifact created after approval](examples/U-result.png) | Local only | [Receipt](PARITY.md#receipt) |
| U-receipt | [Local receipt with steps and output link](examples/U-receipt.png) | Local only | [Receipt](PARITY.md#receipt) |
| U-preview | [Text preview opened from the receipt](examples/U-preview.png) | Local only | [Preview](PARITY.md#preview) |
| U-workflow | [Local workflow setup with two parallel cards and a second reviewer](examples/U-workflow.png) | Local only | [Workflow](PARITY.md#workflow) |
| U-proposal | [Room owner reviews the workflow before any work starts](examples/U-proposal.png) | Local only | [Workflow](PARITY.md#workflow) |
| U-cards | [Two tasks assigned by the lead, both running](examples/U-cards.png) | Local only | [WorkflowCards](PARITY.md#workflowcards) |
| U-review | [Combined report and a separate page approval](examples/U-review.png) | Local only | [WorkflowCards](PARITY.md#workflowcards) |
| U-check | [Reviewer receipt with the scope of its check and a citation](examples/U-check.png) | Local only | [WorkflowCards](PARITY.md#workflowcards) |
| U-report | [Saved page opened from its job](examples/U-report.png) | Local only | [WorkflowCards](PARITY.md#workflowcards) |
| U-denied | [Declined draft, retry and feedback choices](examples/U-denied.png) | Local only | [RoomStatus](PARITY.md#roomstatus) |
| U-feedback | [Room status with a private room’s saved feedback](examples/U-feedback.png) | Local only | [RoomStatus](PARITY.md#roomstatus) |
| U-window | [Pinned agent in a separate Chromium Picture-in-Picture window](examples/U-window.png) | Local only | [DockWindow](PARITY.md#dockwindow) |
| U-show-all | [A long local proposal requires opening the full text](examples/U-show-all.png) | Local only | [ReadAll](PARITY.md#readall) |
| U-read-to-end | [Full review with Save disabled until the end](examples/U-read-to-end.png) | Local only | [ReadAll](PARITY.md#readall) |
| U-alternative | [A new instruction, still unsent](examples/U-alternative.png) | Local only | [Revise](PARITY.md#revise) |
| U-schedule-question | [Scheduled question opened in place on Canvas](examples/U-schedule-question.png) | Local only | [ScheduleDecision](PARITY.md#scheduledecision) |
| U-schedule-review | [Schedule decision with an expiry date](examples/U-schedule-review.png) | Local only | [ScheduleDecision](PARITY.md#scheduledecision) |
| U-schedule-card | [Same question answered and write pending on the schedule](examples/U-schedule-card.png) | Local only | [ScheduleDecision](PARITY.md#scheduledecision) |
| U-import | [Local file, folder, paste, history and outside connection options](examples/U-import.png) | Local only | [Import](PARITY.md#import) |
| U-import-review | [Review marked lines and choose optional private material](examples/U-import-review.png) | Local only | [ImportReview](PARITY.md#importreview) |
| U-import-hire | [Imported agent before local confirmation](examples/U-import-hire.png) | Local only | [ImportReview](PARITY.md#importreview) |
| U-import-summary | [Private import summary with page and agent links](examples/U-import-summary.png) | Local only | [ImportReview](PARITY.md#importreview) |
| U-copy | [Review the portable text fields before downloading a copy](examples/U-copy.png) | Local only | [AgentShare](PARITY.md#agentshare) |
| U-split | [Independent conversations with unsent drafts](examples/U-split.png) | Local only | [Split](PARITY.md#split) |
| U-eight | [Eight open chats with keyboard and pointer controls](examples/U-eight.png) | Local only | [Split](PARITY.md#split) |
| U-shared-brain | [Preview the scope of the local read-only Brain client](examples/U-shared-brain.png) | Local only | [MCPShared](PARITY.md#mcpshared) |
| U-connect-tool | [No-auth setup for a disposable local MCP service](examples/U-connect-tool.png) | Local only | [CustomName](PARITY.md#customname) |
| U-tool-blocked | [Blocked credential mode without a secret input](examples/U-tool-blocked.png) | Local only | [CustomAuth](PARITY.md#customauth) |
| U-tools | [Enabled local read with two unsupported tools](examples/U-tools.png) | Local only | [CustomTools](PARITY.md#customtools) |
| U-tool-rail | [Private Apps panel with a local directory](examples/U-tool-rail.png) | Local only | [CustomTools](PARITY.md#customtools) |
| U-tool-input | [Explicit arguments for a private read](examples/U-tool-input.png) | Local only | [CustomReview](PARITY.md#customreview) |
| U-tool-review | [One-time tool approval before dispatch](examples/U-tool-review.png) | Local only | [CustomReview](PARITY.md#customreview) |
| U-tool-receipt | [Receipt for the approved read with reviewed arguments](examples/U-tool-receipt.png) | Local only | [CustomReview](PARITY.md#customreview) |
| U-tool-error | [A failed refresh disables the listed tools](examples/U-tool-error.png) | Local only | [CustomFailure](PARITY.md#customfailure) |
| U-mail-compose | [Compose a private local email draft with To and Cc](examples/U-mail-compose.png) | Local only | [MailCompose](PARITY.md#mailcompose) |
| U-mail-chat | [Email review in chat with delivery disconnected](examples/U-mail-chat.png) | Local only | [MailCompose](PARITY.md#mailcompose) |
| U-mail-rail | [Two waiting drafts in Company writer’s rail](examples/U-mail-rail.png) | Local only | [MailReview](PARITY.md#mailreview) |
| U-mail-review | [One by one with the full draft and disconnection notice](examples/U-mail-review.png) | Local only | [MailReview](PARITY.md#mailreview) |
| U-mail-replace | [Replace a draft starting with its current contents](examples/U-mail-replace.png) | Local only | [MailReplace](PARITY.md#mailreplace) |
| U-mail-canvas | [Needs you links to the same pending drafts](examples/U-mail-canvas.png) | Local only | [MailCanvas](PARITY.md#mailcanvas) |
| U-mail-defer | [One deferred draft, with a way back to review](examples/U-mail-defer.png) | Local only | [MailCanvas](PARITY.md#mailcanvas) |
| U-mail-file | [Unsent email file with headers, source and local download](examples/U-mail-file.png) | Local only | [MailExport](PARITY.md#mailexport) |
| U-export-request | [Scope and storage warning before requesting a private ZIP](examples/U-export-request.png) | Local only | [ExportScope](PARITY.md#exportscope) |
| U-export-queued | [Cancel or close while waiting for the dispatcher](examples/U-export-queued.png) | Local only | [ExportRequest](PARITY.md#exportrequest) |
| U-export-ready | [Local download and expiration details for one account](examples/U-export-ready.png) | Local only | [ExportScope](PARITY.md#exportscope) |
| U-export-remove | [Remove the archive while keeping workspace records](examples/U-export-remove.png) | Local only | [ExportRequest](PARITY.md#exportrequest) |
| U-compact | [Four drafts on a narrower Canvas and repeated runs on Today](examples/U-compact.png) | Local only | [NeedsCompact](PARITY.md#needscompact) |
| U-inbox | [Live decisions grouped by agent](examples/U-inbox.png) | Local only | [NeedsAgent](PARITY.md#needsagent) |
| U-ranking | [How local decisions rank and where deferred drafts go](examples/U-ranking.png) | Local only | [NeedsMenu](PARITY.md#needsmenu) |
| U-agenda | [Chronological events and schedule links in the local profile time zone](examples/U-agenda.png) | Local only | [DayAgenda](PARITY.md#dayagenda) |
| U-when | [A weekly request parsed in chat and waiting for confirmation](examples/U-when.png) | Local only | [ScheduleLanguage](PARITY.md#schedulelanguage) |
| U-schedule-row | [Personal schedule switch and weekday in the rail](examples/U-schedule-row.png) | Local only | [ScheduleRow](PARITY.md#schedulerow) |
| U-before-after | [Changes from chat shown before saving](examples/U-before-after.png) | Local only | [ScheduleChange](PARITY.md#schedulechange) |
| U-skipped | [Latest eligible run and grouped gaps after an absence](examples/U-skipped.png) | Local only | [ScheduleAway](PARITY.md#scheduleaway) |
| U-gaps | [Actual skipped times and the reason for the gap](examples/U-gaps.png) | Local only | [ScheduleGaps](PARITY.md#schedulegaps) |
| U-share-schedule | [Sharing preview before expanding the audience](examples/U-share-schedule.png) | Local only | [ScheduleShare](PARITY.md#scheduleshare) |
| U-overview-review | [The overview links to pending knowledge](examples/U-overview-review.png) | Local only | [ReviewLine](PARITY.md#reviewline) |
| U-review-person | [A proposed contact awaiting explicit review](examples/U-review-person.png) | Local only | [SharedReview](PARITY.md#sharedreview) |
| U-contact | [An approved company contact and its source](examples/U-contact.png) | Local only | [ContactForget](PARITY.md#contactforget) |
| U-forget | [Confirmation before removing a company contact](examples/U-forget.png) | Local only | [ContactForget](PARITY.md#contactforget) |
| U-unreadable | [Retry found no readable document text, so Keep it stays disabled](examples/U-unreadable.png) | Local only | [ReviewFile](PARITY.md#reviewfile) |
| U-account | [Local account fields with an explicit percentage](examples/U-account.png) | Local only | [OldKinds](PARITY.md#oldkinds) |
| U-note-flag | [An older note with a single matching company and a different value](examples/U-note-flag.png) | Local only | [OldNote](PARITY.md#oldnote) |
| U-note-check | [Review original and proposed values with both record links](examples/U-note-check.png) | Local only | [OldNote](PARITY.md#oldnote) |
| U-note-updated | [Corrected text comes from the saved note](examples/U-note-updated.png) | Local only | [OldChoice](PARITY.md#oldchoice) |
| U-note-history | [The original text and Restore this version](examples/U-note-history.png) | Local only | [OldChoice](PARITY.md#oldchoice) |
| U-note-float | [Linus checks a correction against one cited note in the floating chat](examples/U-note-float.png) | Local only | [NoteSingle](PARITY.md#notesingle) |
| U-note-replacement | [Edit a full replacement without changing which record will be saved](examples/U-note-replacement.png) | Local only | [NoteSingle](PARITY.md#notesingle) |
| U-note-proposal | [A versioned replacement waits for approval in the same chat](examples/U-note-proposal.png) | Local only | [NoteSingle](PARITY.md#notesingle) |
| U-note-removal | [An independent request to forget the new revision](examples/U-note-removal.png) | Local only | [NoteForget](PARITY.md#noteforget) |
| U-note-confirm | [Separate permanent deletion decision with the option to keep the note](examples/U-note-confirm.png) | Local only | [NoteForget](PARITY.md#noteforget) |
| U-page-open | [An authored board brief with a local chart and its originating conversation](examples/U-page-open.png) | Local only | [PagePrivate](PARITY.md#pageprivate) |
| U-page-chat | [Page and private discussion with the maker and original request](examples/U-page-chat.png) | Local only | [PagePrivate](PARITY.md#pageprivate) |
| U-page-tools | [Available local edits and disconnected rewrite](examples/U-page-tools.png) | Local only | [PageEdit](PARITY.md#pageedit) |
| U-page-review | [Review the proposed revision beside the page](examples/U-page-review.png) | Local only | [PageEdit](PARITY.md#pageedit) |
| U-page-full | [Read the full proposed replacement before saving](examples/U-page-full.png) | Local only | [PageEdit](PARITY.md#pageedit) |
| U-page-revised | [A new revision on the original page with editor attribution and Undo](examples/U-page-revised.png) | Local only | [PageUndo](PARITY.md#pageundo) |
| U-page-history | [The earlier board brief remains available to restore](examples/U-page-history.png) | Local only | [PageUndo](PARITY.md#pageundo) |
| U-page-undo | [Review the restore and retain the edit in history](examples/U-page-undo.png) | Local only | [PageUndo](PARITY.md#pageundo) |
| U-page-share | [Review workspace access without sharing the chat](examples/U-page-share.png) | Local only | [PageScope](PARITY.md#pagescope) |
| U-site-form | [The whole site, a weekly check and a synthetic loopback address](examples/U-site-form.png) | Local only | [SiteScope](PARITY.md#sitescope) |
| U-site-pause | [Reading is paused with no page saved yet](examples/U-site-pause.png) | Local only | [SiteControls](PARITY.md#sitecontrols) |
| U-site-progress | [The first source and discovered pages in the queue](examples/U-site-progress.png) | Local only | [SitePlan](PARITY.md#siteplan) |
| U-site-report | [Page results, access exclusions, server failures and individual reviews](examples/U-site-report.png) | Local only | [SitePlan](PARITY.md#siteplan) |
| U-site-source | [Page address, audience and parent website](examples/U-site-source.png) | Local only | [SitePlan](PARITY.md#siteplan) |
| U-site-frequency | [Choose a recurring check or return to manual reads](examples/U-site-frequency.png) | Local only | [SiteControls](PARITY.md#sitecontrols) |
| U-site-disconnect | [Stop checks while keeping individual sources](examples/U-site-disconnect.png) | Local only | [SiteControls](PARITY.md#sitecontrols) |
| U-welcome | [First visit without a workspace](examples/U-welcome.png) | Local only | [FirstRun](PARITY.md#firstrun) |
| U-create | [Name an isolated local workspace](examples/U-create.png) | Local only | [FirstRun](PARITY.md#firstrun) |
| U-first-model | [Choose a configured model or local tools](examples/U-first-model.png) | Local only | [SetupModel](PARITY.md#setupmodel) |
| U-first-site | [Company website with reading disabled](examples/U-first-site.png) | Local only | [SetupWebsite](PARITY.md#setupwebsite) |
| U-first-apps | [App choices for suggestions, without connections](examples/U-first-apps.png) | Local only | [SetupApps](PARITY.md#setupapps) |
| U-first-device | [Device access available to the local app](examples/U-first-device.png) | Local only | [Permissions](PARITY.md#permissions) |
| U-first-agents | [Choose private agents from app matches](examples/U-first-agents.png) | Local only | [SetupAgents](PARITY.md#setupagents) |
| U-first-card | [Open the newly hired specialist from Linus’s chat](examples/U-first-card.png) | Local only | [SetupAgents](PARITY.md#setupagents) |
| U-first-follow | [Revisit selected apps one at a time](examples/U-first-follow.png) | Local only | [SetupApps](PARITY.md#setupapps) |
| U-find | [Choose a chat export for local review](examples/U-find.png) | Local only | [FindConsent](PARITY.md#findconsent) |
| U-find-minimum | [Fewer than three matching conversations](examples/U-find-minimum.png) | Local only | [FindMinimum](PARITY.md#findminimum) |
| U-find-choice | [Consent, newest chats or all and retention window](examples/U-find-choice.png) | Local only | [FindConsent](PARITY.md#findconsent) |
| U-find-list | [Suggested agents and team from repeated topics](examples/U-find-list.png) | Local only | [FindReview](PARITY.md#findreview) |
| U-find-rules | [Review retained rules and choose a paused schedule before hiring](examples/U-find-rules.png) | Local only | [FindReview](PARITY.md#findreview) |
| U-find-hired | [Open hired agents and review remaining suggestions](examples/U-find-hired.png) | Local only | [FindHire](PARITY.md#findhire) |
| U-find-reminder | [Linus suggests one remaining team after a week](examples/U-find-reminder.png) | Local only | [FindAgain](PARITY.md#findagain) |
| U-find-team | [Review a private room and disconnected apps](examples/U-find-team.png) | Local only | [FindReview](PARITY.md#findreview) |
| U-documents | [Uploaded office files in the library](examples/U-documents.png) | Local only | [PreviewFile](PARITY.md#previewfile) |
| U-pdf | [Local PDF reader with zoom, text and page controls](examples/U-pdf.png) | Local only | [PreviewPDF](PARITY.md#previewpdf) |
| U-grid | [Visible Excel sheets and inert formulas](examples/U-grid.png) | Local only | [PreviewGrid](PARITY.md#previewgrid) |
| U-grid-filter | [Filter the displayed rows](examples/U-grid-filter.png) | Local only | [PreviewGrid](PARITY.md#previewgrid) |
| U-word | [Word headings, lists and table](examples/U-word.png) | Local only | [PreviewWord](PARITY.md#previewword) |
| U-deck | [Reader for a PowerPoint title slide](examples/U-deck.png) | Local only | [PreviewDeck](PARITY.md#previewdeck) |
| U-placed | [Read the text boxes in their slide positions](examples/U-placed.png) | Local only | [PreviewDeck](PARITY.md#previewdeck) |
| U-speaker | [Deck tables and speaker notes](examples/U-speaker.png) | Local only | [DeckNotes](PARITY.md#decknotes) |
| U-image-review | [New image waiting for a description](examples/U-image-review.png) | Local only | [ReadImage](PARITY.md#readimage) |
| U-reading | [Correct English text beside the original image](examples/U-reading.png) | Local only | [ReadImage](PARITY.md#readimage) |
| U-transcription | [Source with the submitted transcription](examples/U-transcription.png) | Local only | [ReviewImage](PARITY.md#reviewimage) |
| U-scanned | [Second PDF scan and the number of pages prepared](examples/U-scanned.png) | Local only | [ReadScan](PARITY.md#readscan) |
| U-folder-connect | [Select a directory previously enabled at startup](examples/U-folder-connect.png) | Local only | [FolderList](PARITY.md#folderlist) |
| U-folder-files | [Choose files, include later additions and view skip reasons](examples/U-folder-files.png) | Local only | [FolderChoose](PARITY.md#folderchoose) |
| U-folder-sync | [Private copies awaiting review after a local sync](examples/U-folder-sync.png) | Local only | [FolderSync](PARITY.md#foldersync) |
| U-folder-menu | [Connected folder controls](examples/U-folder-menu.png) | Local only | [FolderMenu](PARITY.md#foldermenu) |
| U-folder-paused | [Private folder paused, copies retained](examples/U-folder-paused.png) | Local only | [FolderMenu](PARITY.md#foldermenu) |
| U-folder-schedule | [Review a private schedule before enabling change triggers](examples/U-folder-schedule.png) | Local only | [FolderEvent](PARITY.md#folderevent) |
| U-folder-unavailable | [Moved root keeps the previous good copies](examples/U-folder-unavailable.png) | Local only | [FolderSkip](PARITY.md#folderskip) |
| U-folder-disconnect | [Disconnect with a precise copy retention notice](examples/U-folder-disconnect.png) | Local only | [FolderMenu](PARITY.md#foldermenu) |
| U-folder-output | [Prepare a new local file in a private message](examples/U-folder-output.png) | Local only | [FolderTarget](PARITY.md#foldertarget) |
| U-folder-ask | [Review the exact destination and contents](examples/U-folder-ask.png) | Local only | [FolderTarget](PARITY.md#foldertarget) |
| U-folder-float | [The same decision in the dock and full chat](examples/U-folder-float.png) | Local only | [FolderProof](PARITY.md#folderproof) |
| U-folder-receipt | [Receipt and linked synced copy after creation](examples/U-folder-receipt.png) | Local only | [FolderProof](PARITY.md#folderproof) |
| U-folder-created | [Saved from chat and waiting for Brain review](examples/U-folder-created.png) | Local only | [FolderWrite](PARITY.md#folderwrite) |
| U-folder-exists | [The existing file was preserved](examples/U-folder-exists.png) | Local only | [FolderProof](PARITY.md#folderproof) |
| U-device-folder | [The active folder count on an explicitly configured local server](examples/U-device-folder.png) | Local only | [DeviceFiles](PARITY.md#devicefiles) |
| U-browser-data | [One isolated text history, only the host is listed](examples/U-browser-data.png) | Local only | [BrowserData](PARITY.md#browserdata) |
| U-browser-clear | [Clear only one browser and retain saved sources](examples/U-browser-clear.png) | Local only | [BrowserData](PARITY.md#browserdata) |
| U-storage | [Measured visible records by kind, disk space and inactive cleanup controls](examples/U-storage.png) | Local only | [Storage](PARITY.md#storage) |
| U-browse-form | [Choose public pages and search within the text locally](examples/U-browse-form.png) | Local only | [BrowserRun](PARITY.md#browserrun) |
| U-browse-live | [Public reading in progress with one page read](examples/U-browse-live.png) | Local only | [BrowserRun](PARITY.md#browserrun) |
| U-browse-take | [The same handoff in chat and the Browser panel](examples/U-browse-take.png) | Local only | [BrowserTake](PARITY.md#browsertake) |
| U-browse-control | [Read a different page while the agent waits](examples/U-browse-control.png) | Local only | [BrowserTake](PARITY.md#browsertake) |
| U-browse-replace | [Confirm the page replacement before returning control](examples/U-browse-replace.png) | Local only | [BrowserTake](PARITY.md#browsertake) |
| U-browse-receipt | [Receipt with addresses, timing and the change of page](examples/U-browse-receipt.png) | Local only | [BrowserRun](PARITY.md#browserrun) |
| U-browse-refusal | [A real HTTP refusal while the panel is closed](examples/U-browse-refusal.png) | Local only | [BrowserBlock](PARITY.md#browserblock) |
| U-browse-partial | [Completed with an explicit omission and the remaining public page](examples/U-browse-partial.png) | Local only | [BrowserBlock](PARITY.md#browserblock) |
| U-dock-pick | [Pin menu with the remaining workspace agents](examples/U-dock-pick.png) | Local only | [DockKeys](PARITY.md#dockkeys) |
| U-notch-run | [Live run in the activity strip and Canvas](examples/U-notch-run.png) | Local only | [Notch](PARITY.md#notch) |
| U-dock-unread | [A temporary agent, unread indicator and a pending review](examples/U-dock-unread.png) | Local only | [DockUnread](PARITY.md#dockunread) |
| U-dock-keep | [Keyboard menu for a temporary agent](examples/U-dock-keep.png) | Local only | [DockUnread](PARITY.md#dockunread) |
| U-dock-reviewed | [Opening the floating chat clears the dot and leaves the decision pending](examples/U-dock-reviewed.png) | Local only | [DockUnread](PARITY.md#dockunread) |
| U-dock-order | [Pinned agent moved one place with the keyboard, Linus stays first](examples/U-dock-order.png) | Local only | [DockKeys](PARITY.md#dockkeys) |
| U-notch-hidden | [Notch content hidden while the workspace remains visible](examples/U-notch-hidden.png) | Local only | [Notch](PARITY.md#notch) |
| U-dock-left | [Larger left dock, vertical position and chat clamped to the lower edge](examples/U-dock-left.png) | Local only | [DockDrag](PARITY.md#dockdrag) |
| U-dock-strip | [A strip remains at the right edge when the dock hides](examples/U-dock-strip.png) | Local only | [DockDrag](PARITY.md#dockdrag) |
| U-delete-blocked | [Account removal blocked until the team has a different owner](examples/U-delete-blocked.png) | Local only | [DeletePlan](PARITY.md#deleteplan) |
| U-delete-review | [Local review separates workspaces to delete from workspaces to leave](examples/U-delete-review.png) | Local only | [DeletePlan](PARITY.md#deleteplan) |
| U-delete-email | [The exact local address enables permanent removal](examples/U-delete-email.png) | Local only | [DeletePlan](PARITY.md#deleteplan) |
| U-deleted | [Old process and tabs closed to the deleted account](examples/U-deleted.png) | Local only | [DeletePrivate](PARITY.md#deleteprivate) |
| U-queue-chat | [One running turn and one queued follow-up with its own Stop](examples/U-queue-chat.png) | Local only | [Queue](PARITY.md#queue) |
| U-queue-stop | [The first request stays active after cancelling the second](examples/U-queue-stop.png) | Local only | [Queue](PARITY.md#queue) |
| U-queue-local | [Three live chats, a queued task and an outstanding review](examples/U-queue-local.png) | Local only | [QueueCapacity](PARITY.md#queuecapacity) |
| U-queue-finished | [All four briefings finish while the page decision stays open](examples/U-queue-finished.png) | Local only | [QueueCapacity](PARITY.md#queuecapacity) |
| U-mail-restore | [Set aside unsent in every window until explicitly restored](examples/U-mail-restore.png) | Local only | [MailCanvas](PARITY.md#mailcanvas) |
| U-inbox-order | [A draft moved to first place with keyboard-accessible controls](examples/U-inbox-order.png) | Local only | [NeedsOrder](PARITY.md#needsorder) |
| U-inbox-ranked | [Personal row order saved to Canvas for the next day](examples/U-inbox-ranked.png) | Local only | [NeedsOrder](PARITY.md#needsorder) |
| U-activity | [Profile activity from two chat requests](examples/U-activity.png) | Local only | [ProfileActivity](PARITY.md#profileactivity) |
| U-activity-day | [Open either message from its calendar day](examples/U-activity-day.png) | Local only | [ProfileActivity](PARITY.md#profileactivity) |
| U-keys | [Keyboard shortcuts with the notch enabled](examples/U-keys.png) | Local only | [Shortcuts](PARITY.md#shortcuts) |
| U-blocked-key | [Reserved workspace key, save disabled](examples/U-blocked-key.png) | Local only | [NotchShortcut](PARITY.md#notchshortcut) |
| U-notch-key | [Review the new key combination before saving](examples/U-notch-key.png) | Local only | [NotchShortcut](PARITY.md#notchshortcut) |
| U-hotkey | [Open the activity capsule with a saved shortcut](examples/U-hotkey.png) | Local only | [NotchShortcut](PARITY.md#notchshortcut) |
| U-sessions | [Current local listener and two separate test servers](examples/U-sessions.png) | Local only | [LocalSessions](PARITY.md#localsessions) |
| U-other-sign-out | [Review exactly which other sessions would close](examples/U-other-sign-out.png) | Local only | [LocalSessions](PARITY.md#localsessions) |
| U-sign-out | [Local sign-out explains the effect on all tabs](examples/U-sign-out.png) | Local only | [SignOut](PARITY.md#signout) |
| U-signed-out | [Access ended with the database retained](examples/U-signed-out.png) | Local only | [SignOut](PARITY.md#signout) |
| U-todo-form | [Private to-do with an optional due date](examples/U-todo-form.png) | Local only | [Triage](PARITY.md#triage) |
| U-todo-options | [Actions on a to-do in Needs you](examples/U-todo-options.png) | Local only | [Triage](PARITY.md#triage) |
| U-snoozed | [A snoozed to-do with a local return time and Restore](examples/U-snoozed.png) | Local only | [Triage](PARITY.md#triage) |
| U-todo-assign | [Delegate the to-do and written instructions to Linus](examples/U-todo-assign.png) | Local only | [TaskAssignment](PARITY.md#taskassignment) |
| U-todo-review | [Linus asks to save the checklist before creating a page](examples/U-todo-review.png) | Local only | [TaskAssignment](PARITY.md#taskassignment) |
| U-todo-return | [A declined page returns the to-do to Needs you](examples/U-todo-return.png) | Local only | [TaskAssignment](PARITY.md#taskassignment) |
| U-promise | [Link a dated promise to a reviewed private note](examples/U-promise.png) | Local only | [Commitment](PARITY.md#commitment) |
| U-promise-card | [A past-due promise in the private Linus conversation](examples/U-promise-card.png) | Local only | [Commitment](PARITY.md#commitment) |
| U-followup | [Review and edit a local follow-up before preparing a draft](examples/U-followup.png) | Local only | [FollowUp](PARITY.md#followup) |
| U-followup-review | [An unsent follow-up waiting for individual review](examples/U-followup-review.png) | Local only | [FollowUp](PARITY.md#followup) |
| U-todo-clear | [Clear only the listed to-dos while preserving the draft and promise](examples/U-todo-clear.png) | Local only | [NeedsClear](PARITY.md#needsclear) |
| U-todo-protected | [The promise and draft remain on Canvas after clearing to-dos](examples/U-todo-protected.png) | Local only | [NeedsClear](PARITY.md#needsclear) |
| U-followup-stale | [Source withdrawal removes the option to save the old draft](examples/U-followup-stale.png) | Local only | [FollowUp](PARITY.md#followup) |
| U-notch-request | [The same decision on Canvas and in the activity strip](examples/U-notch-request.png) | Local only | [NotchDismiss](PARITY.md#notchdismiss) |
| U-notch-dismiss | [Dismissed here, still waiting on Canvas](examples/U-notch-dismiss.png) | Local only | [NotchDismiss](PARITY.md#notchdismiss) |
| U-notch-restore | [Private restoration for this version of the request](examples/U-notch-restore.png) | Local only | [NotchDismiss](PARITY.md#notchdismiss) |
| U-notch-review | [Review opens the original request before a decision](examples/U-notch-review.png) | Local only | [NotchDismiss](PARITY.md#notchdismiss) |
| U-search-invite | [Search shows Ask and the admin invitation action](examples/U-search-invite.png) | Local only | [PaletteActions](PARITY.md#paletteactions) |
| U-room-private | [The owner reviews private agents before sharing](examples/U-room-private.png) | Local only | [RoomShareReview](PARITY.md#roomsharereview) |
| U-room-publication | [Explicit choice to share one specialist when the room is saved](examples/U-room-publication.png) | Local only | [RoomShareReview](PARITY.md#roomsharereview) |
| U-room-shared | [A shared room with one lead and two people](examples/U-room-shared.png) | Local only | [RoomShareReview](PARITY.md#roomsharereview) |
| U-at-agent | [Choose a recipient with the keyboard in a room](examples/U-at-agent.png) | Local only | [RoomMentions](PARITY.md#roommentions) |
| U-skills-menu | [Assigned skills and local commands for the selected agent](examples/U-skills-menu.png) | Local only | [ComposerSkills](PARITY.md#composerskills) |
| U-skilled | [A delegated skill with two CSV attachments before submission](examples/U-skilled.png) | Local only | [ComposerSkills](PARITY.md#composerskills) |
| U-monthly | [October payment rows and recurring revenue from two local files](examples/U-monthly.png) | Local only | [RevenueMeasures](PARITY.md#revenuemeasures) |
| U-stripe-off | [A monthly question without the required input fails with guidance](examples/U-stripe-off.png) | Local only | [RevenueMeasures](PARITY.md#revenuemeasures) |
| U-room-person | [The room suggests an agent and a person for different actions](examples/U-room-person.png) | Local only | [RoomMentions](PARITY.md#roommentions) |
| U-room-assign | [Review the audience and quiet follow-up interval before assigning](examples/U-room-assign.png) | Local only | [RoomPeople](PARITY.md#roompeople) |
| U-room-tasks | [Two person assignments in one room with a personal open count](examples/U-room-tasks.png) | Local only | [RoomPeople](PARITY.md#roompeople) |
| U-room-status | [Active work and member assignments in Status](examples/U-room-status.png) | Local only | [RoomPeople](PARITY.md#roompeople) |
| U-room-blocked | [Three quiet follow-ups logged by the worker and a blocked task](examples/U-room-blocked.png) | Local only | [RoomFollowup](PARITY.md#roomfollowup) |
| U-room-needs | [An assignment and a blocked task in the author’s Needs you list](examples/U-room-needs.png) | Local only | [RoomPeople](PARITY.md#roompeople) |
| U-room-outcome | [The assignee records an outcome that the room can read](examples/U-room-outcome.png) | Local only | [RoomFollowup](PARITY.md#roomfollowup) |
| U-room-ask | [Linus proposes a room and its first turn in the floating chat](examples/U-room-ask.png) | Local only | [RoomBrief](PARITY.md#roombrief) |
| U-room-post | [The approved room links to its independently completed brief](examples/U-room-post.png) | Local only | [RoomBrief](PARITY.md#roombrief) |
| U-room-brief | [The first request and its receipt in the new room](examples/U-room-brief.png) | Local only | [RoomBrief](PARITY.md#roombrief) |
| U-room-change | [A single review names every proposed room change](examples/U-room-change.png) | Local only | [RoomChange](PARITY.md#roomchange) |
| U-room-open | [Linus offers a current room the requester can access](examples/U-room-open.png) | Local only | [RoomOpen](PARITY.md#roomopen) |
| U-room-delete | [The previous name cannot confirm a separate deletion request](examples/U-room-delete.png) | Local only | [RoomDeleteCard](PARITY.md#roomdeletecard) |
| U-room-review | [The complete proposal shows the exact first request before approval](examples/U-room-review.png) | Local only | [RoomBrief](PARITY.md#roombrief) |
| K-apps-first | [Source directory scrolled to Apollo](examples/K-apps-first.png) | [K 14.10 s](FRAMES.md#k-apps-first) | [SourceScroll](PARITY.md#sourcescroll) |
| K-apps-second | [Source directory scrolled to Shortcut](examples/K-apps-second.png) | [K 15.10 s](FRAMES.md#k-apps-second) | [SourceScroll](PARITY.md#sourcescroll) |
| K-apps-third | [Source directory scrolled to Lever](examples/K-apps-third.png) | [K 15.85 s](FRAMES.md#k-apps-third) | [SourceScroll](PARITY.md#sourcescroll) |
| K-apps-last | [Source directory scrolled to Telegram](examples/K-apps-last.png) | [K 16.85 s](FRAMES.md#k-apps-last) | [SourceScroll](PARITY.md#sourcescroll) |
| U-source-empty | [Source search with no matches](examples/U-source-empty.png) | Local only | [SourcePicker](PARITY.md#sourcepicker) |
| U-source-gmail | [Opening a provider reports no local authorization](examples/U-source-gmail.png) | Local only | [SourcePicker](PARITY.md#sourcepicker) |
| T-notch-preview | [Display previews and active sliders with idle activity hidden](examples/T-notch-preview.png) | [T 7.35 s](FRAMES.md#t-notch-preview) | [NotchSettings](PARITY.md#notchsettings) |
| T-notch-options | [Behaviour and Cards with the idle indicator off](examples/T-notch-options.png) | [T 8.55 s](FRAMES.md#t-notch-options) | [NotchSettings](PARITY.md#notchsettings) |
| T-run-schedules | [Chat controls and a private calendar download in place of a subscription](examples/T-run-schedules.png) | [T 11.58 s](FRAMES.md#t-run-schedules) | [RunDefaults](PARITY.md#rundefaults) |
| U-hire-providers | [Meeting prep with its suggested services disconnected](examples/U-hire-providers.png) | Local only | [HireSteps](PARITY.md#hiresteps) |
| U-hire-timing | [Choose when to work or continue without a schedule](examples/U-hire-timing.png) | Local only | [HireSteps](PARITY.md#hiresteps) |
| U-hire-checks | [Limit tools before starting a first task](examples/U-hire-checks.png) | Local only | [HireSteps](PARITY.md#hiresteps) |
| U-hire-missing | [Missing apps and an optional local task](examples/U-hire-missing.png) | Local only | [StartDraft](PARITY.md#startdraft) |
| U-hire-ready | [Company writer first task in the editable composer](examples/U-hire-ready.png) | Local only | [StartDraft](PARITY.md#startdraft) |
| U-book-close | [Bookkeeper totals, unsettled rows and missing categories by currency](examples/U-book-close.png) | Local only | [MonthClose](PARITY.md#monthclose) |
| U-weekly | [Net collections and changes by paying customer across two weeks](examples/U-weekly.png) | Local only | [WeekReport](PARITY.md#weekreport) |
| U-weekly-receipt | [Weekly numbers receipt with the local tool steps and source](examples/U-weekly-receipt.png) | Local only | [WeekReport](PARITY.md#weekreport) |
| U-invoices | [Open invoices by currency, excluded disputes and an individual review action](examples/U-invoices.png) | Local only | [CollectInvoices](PARITY.md#collectinvoices) |
| U-invoice-skips | [Excluded invoice rows with reasons and source positions](examples/U-invoice-skips.png) | Local only | [CollectInvoices](PARITY.md#collectinvoices) |
| U-reminder-review | [A single reminder awaiting a local save decision in Drafts](examples/U-reminder-review.png) | Local only | [CollectInvoices](PARITY.md#collectinvoices) |
| U-dispute | [A later dispute withdraws the waiting reminder without saving or sending](examples/U-dispute.png) | Local only | [CollectInvoices](PARITY.md#collectinvoices) |
| U-hire-panes | [First tasks collapse in split chats to preserve each agent introduction](examples/U-hire-panes.png) | Local only | [StartDraft](PARITY.md#startdraft) |
| U-hire-open | [A single first-task offer expanded by keyboard](examples/U-hire-open.png) | Local only | [StartDraft](PARITY.md#startdraft) |
| U-meeting | [Private meeting brief with a quoted agenda and an approved Brain note](examples/U-meeting.png) | Local only | [MeetBrief](PARITY.md#meetbrief) |
| U-meeting-receipt | [Source, tool steps and unanswered questions in the meeting receipt](examples/U-meeting-receipt.png) | Local only | [MeetBrief](PARITY.md#meetbrief) |
