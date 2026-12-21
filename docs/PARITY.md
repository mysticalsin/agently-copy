# Parity matrix

Each row is a reference target or an explicitly unverified requirement. Routes are local destinations. See the [reference ledger](REFERENCE.md) for dimensions, states, evidence keys, timing and limitations. Unlisted dimensions and unshown actions are unknown. D links describe claims. U means no direct evidence. Numbers following recording keys are approximate seconds. A passing local test does not establish reference parity.

| ID | Local destination | Evidence | Control or state to compare | Dependency | Implementation and limits | Check |
| --- | --- | --- | --- | --- | --- | --- |
| Frame | `#agents` | H S B C V | Window, top bar, workspace mark and name, chevron, search and keycap, status bar | graphite desktop | Open | Pending · Shell |
| Nav | `#agents` | H C S | Bot, grid, brain, geometric library and storefront icons, selected background, adjacent tooltip, bug, settings, profile | pointer, focus | Open | Pending · Shell |
| Search | `#search` | [D](https://agently.dev/guides/keyboard-shortcuts) | ⌘K opens Ask first, matches agents, rooms, chats, pages, schedules, settings and actions, Enter selects | authorized index | Open | Pending · Shell |
| Shortcuts | `#settings/profile` | [D](https://agently.dev/help/app/keyboard-shortcuts) | ⌘/ help, ⌘N hire, ⌘1 Linus, ⌘2–9 agents, ⌘, settings, Ctrl elsewhere | browser accelerator conflicts | Open | Pending · Shell |
| Status | `#agents` | V [D](https://agently.dev/changelog) | 0 to 1 working counter, attention and plan usage, filter list on count | run state, plan | Open | Pending · Shell |
| Offline | `all` | U | Loading, empty, reconnect, stale edit conflict, error, retry and focus return | network | Open | Pending · Recovery |
| FirstRun | `#setup` | [D](https://agently.dev/help/app/setup) | Once per person, website, apps, thinking provider, Skip step, Esc, first-agent recommendations | onboarding | Open | Pending · Workspace |
| Permissions | `#setup` | [D](https://agently.dev/help/app/mac-permissions) | Accessibility, microphone, screen recording, disk access and re-prompt | Mac OS | Open | Pending · Native |
| SignIn | `#setup` | [D](https://agently.dev/help/app/sign-in) | Sign in and confirm identity before sensitive changes | identity service | Open | Pending · Identity |
| Switcher | `#workspaces` | H [D](https://agently.dev/help/app/workspaces) | Switch from upper left, selected workspace, new, switch back | membership | Open | Pending · Workspace |
| Workspace | `#settings/workspace` | [D](https://agently.dev/help/app/workspaces) | Rename on blur with Undo, plan limits, logo, owner-only delete | admin, owner | Open | Pending · Workspace |
| People | `#settings/workspace` | [D](https://agently.dev/help/app/invite-teammate) | People list, invited state, make admin or member, make owner, remove | role checks | Open | Pending · People |
| Invite | `#settings/workspace` | [D](https://agently.dev/help/app/invite-teammate) | Email, role, invite, resend, cancel, admin may only invite members | owner, admin, delivery | Open | Pending · People |
| Join | `#workspaces` | [D](https://agently.dev/help/app/invite-teammate) | Matching identity accepts invitation, access starts on join | verified address | Open | Pending · People |
| Groups | `#settings/workspace` | [D](https://agently.dev/help/app/teams) | Create, manage, rename, remove groups of people without changing agent access | admin | Open | Pending · People |
| Isolation | `all` | [D](https://agently.dev/guides/invite-your-team) | Shared Brain, personal conversations, no cross-workspace listing, links or downloads | server checks | Open | Pending · Isolation |
| RoomPrompt | `#rooms` | N0 | Focus purpose, Linus prechecked, choose agent, Cancel, X, disabled Create until name, empty rooms CTA | room draft | Open | Pending · Rooms |
| HirePrompt | `#agents` | N4 | Autofocus job, six examples, choosing hides presets and enables Draft, Not now | prompt | Open | Pending · Agents |
| OutsidePrompt | `#settings/connected` | N15 | Outside + menu, Agent Card HTTPS address, optional operator, None, API key, bearer or OAuth client credentials, conditional input | secure connection | Open | Pending · Outside |
| Lead | `#agents` | H B V | Linus lead card, chief of staff, orbit face, click for chat | per-person agent | Open | Pending · Agents |
| Lists | `#agents` | H B V [D](https://agently.dev/changelog) | Rooms +, Agents show/filter and +, outside agents +, name, age, title changes to Replying, sidebar button, ⌘backslash | roster | Open | Pending · Agents |
| Hire | `#agents` | [D](https://agently.dev/guides/set-up-your-first-agent) | Describe role or choose example, change name and look, choose where, Hire with ⌘Enter, setup cards | agent editor | Open | Pending · Agents |
| Import | `#marketplace` | [D](https://agently.dev/help/app/import-agent) | File or folder, paste instructions, preview omissions, confirm or cancel, ignore sensitive files | browser file reader | Open | Pending · Import |
| Discover | `#marketplace` | [D](https://agently.dev/guides/find-agents-in-your-chats) | History scan, progress, offline pause, background, stop, skip, retry, hire selected | consent, Mac plans | Open | Pending · Native |
| Edit | `#agents/agent` | [D](https://agently.dev/help/app/manage-agents) | Change look, job, title, instructions, rules, tools, history, sharing, publish | owner | Open | Pending · Agents |
| Reporting | `#brain/org` | [D](https://agently.dev/help/app/org-chart) | Reports to changes presence in org chart without transferring ownership | member and agent | Open | Pending · People |
| Archive | `#marketplace` | [D](https://agently.dev/help/app/manage-agents) | Archive stops hand-offs, schedules and chat, restore, protect Linus | agent owner | Open | Pending · Agents |
| AgentShare | `#agents/agent` | [D](https://agently.dev/help/app/agent-sharing) | Workspace sharing, separate configuration export, preview privacy omissions, revocable links | admin, sharing service | Open | Pending · Agents |
| Outside | `#settings/connected` | H [D](https://agently.dev/guides/company-memory-in-your-ai-tools) | Outside agents, linked tools, scopes, revoke, no past room messages | MCP client and consent | Open | Pending · Outside |
| Rooms | `#rooms` | [D](https://agently.dev/help/app/rooms) | Create, members, lead or @mention, editable goal, status and tasks, rename, leave, delete | room membership | Open | Pending · Rooms |
| RoomShare | `#rooms` | [D](https://agently.dev/help/app/room-setup) | Private by default, member list, shared-only sources, refuse private agents, restore privacy, cancel removed work | room owner | Open | Pending · Rooms |
| RoomRules | `#rooms/memory` | [D](https://agently.dev/help/app/rooms) | Rules and feedback from refusals, private preferences excluded, score approvals | room scope | Open | Pending · Rooms |
| Workflow | `#rooms/workflows` | [D](https://agently.dev/help/app/room-standing-work) | Workflow roles, cards, version, review, pause, lead assignment | owner, standing jobs | Open | Pending · Rooms |
| Intro | `#agents` | H B | Thread heading, main chat selector, centered identity, job, maker/date, day separator, welcome bubble | agent and date | Open | Pending · Chat |
| Messages | `#agents` | H V [D](https://agently.dev/docs/chatting-with-agents) | Durable history, user on right, assistant on left, scrolling, day groups | threads | Open | Pending · Chat |
| Threads | `#agents` | H U | Main chat drop-down, per-job and side conversations, context on resume | same durable thread | Open | Pending · Chat |
| Composer | `#agents` | H V | Message field, +, shield, permission, model, mic, disabled arrow, active square stop, queue while running | thread, runner | Open | Pending · Chat |
| Attach | `#agents` | [D](https://agently.dev/docs/chatting-with-agents) | Pick or drop files, remove before send, per-request attachment, image and document limits | artifact storage | Open | Pending · Artifacts |
| Send | `#agents` | [D](https://agently.dev/help/app/chat-preferences) | Return sends, Shift-Return newline, optional ⌘Return, show steps, links | personal setting | Open | Pending · Chat |
| Model | `#agents` | H [D](https://agently.dev/help/app/model-choice) | Model for this thread, OpenCode selected in sample, plan, fallback, quotas and location | configured model | Open | Pending · Runner |
| RunPlace | `#agents/agent` | [D](https://agently.dev/help/app/agent-location) | This Mac, Cloud computer or Agently cloud, paid with plan, key or credits | runtime availability | Open | Pending · Runner |
| Effort | `#agents/agent` | A16 [D](https://agently.dev/help/app/new-agent-defaults) | Thinking and defaults, Auto, Low, Medium, High | model supports effort | Open | Pending · Runner |
| Permission | `#agents/agent` | H [D](https://agently.dev/help/app/manage-agents) | Read only, Ask me first, Just do it owner only, shared constraints | runner policy | Open | Pending · Policy |
| Handoff | `#agents` | [D](https://agently.dev/guides/agents-in-a-room) | Direct, Linus delegation, member mention, task context, progress and report | agent scope | Open | Pending · Delegation |
| Split | `#agents` | [D](https://agently.dev/help/app/new-task) | Drag a row, modifier-click, context menu, up to eight, close or open alone | wide layout | Open | Pending · Chat |
| Queue | `#agents` | V [D](https://agently.dev/help/app/runs-at-once) | Serial local and room work, queued follow-up, concurrent elsewhere, throttle | worker | Open | Pending · Runner |
| Progress | `#agents` | V [D](https://agently.dev/docs/chatting-with-agents) | Thinking, steps, active tool, reply, footer and sidebar update together | live updates | Open | Pending · Runner |
| Question | `#agents` | [D](https://agently.dev/help/app/needs-you) | Wait on question, answer from item, reopen, resume, attention count | requester | Open | Pending · Decisions |
| Approval | `#agents` | [D](https://agently.dev/help/app/approve-cards) | Explain operation, show all before approval, No left, optional Edit, action right, explicit press only | requester, revision | Open | Pending · Decisions |
| Revise | `#agents` | [D](https://agently.dev/help/app/approve-cards) | Feedback, edit, dismiss, Ctrl-Enter to approve, Escape to decline, fold to result | decision policy | Open | Pending · Decisions |
| Allow | `#agents` | [D](https://agently.dev/help/app/always-allowed) | Scoped approval, persistent exceptions, list and revoke, risky writes always ask | tool policy | Open | Pending · Policy |
| Stop | `#agents` | V U | Stop queued, active or waiting job, no late effects, failed and denied cases, retry linked to original | transaction | Open | Pending · Runner |
| Receipt | `#agents` | C U | Open steps, provenance and durable result from Handled, chat or file | job | Open | Pending · Runner |
| Recovery | `#agents` | U | Restart during work, no duplicate effect, retain prompt, failure and retry | durable queue | Open | Pending · Recovery |
| Rail | `#agents` | B H V | Header left/right toggles, strip, active marker, close X, resizing, narrow takeover, right strip remains | window | Open | Pending · Rail |
| AboutAgent | `#agents/agent` | B [D](https://agently.dev/guides/manage-your-agents) | Face, right now, how it works, owner, settings | agent | Open | Pending · Rail |
| Browser | `#agents/browser` | B V [D](https://agently.dev/help/app/agent-browser) | Address, back, forward, reload, empty, location, clear, take over, hand back, sign-in failure | isolated browser | Open | Pending · Browser |
| Computer | `#agents/computer` | V [D](https://agently.dev/help/app/cloud-computer) | Screen, Use this Mac off, folder, quota, awake, sleep, take over and hand back, terminal | Mac or cloud host | Open | Pending · Native |
| Files | `#agents/files` | V [D](https://agently.dev/help/app/pages) | Show in Finder, empty state, kind chips, newest first, next, previous and Escape | agent or room | Open | Pending · Artifacts |
| Drafts | `#agents/drafts` | H [D](https://agently.dev/help/app/email-sent) | Draft list, one by one, whole draft, edit, dismiss, sending and unconfirmed states | delivery service | Open | Pending · Drafts |
| Side | `#agents/side` | H Q10 | Bubble icon, independent side conversations, promote, sync with floating and full chat | thread | Open | Pending · Chat |
| Schedules | `#agents/schedules` | H [D](https://agently.dev/help/app/schedules) | Recurring icon, create, owner, time zone, once, hourly, weekday, monthly, room scope | worker clock | Open | Pending · Schedules |
| ScheduleRun | `#agents/schedules` | [D](https://agently.dev/help/app/manage-schedule) | Pause, change, run now, last and next run, skip while waiting, recent receipts, retry | worker clock | Open | Pending · Schedules |
| CalendarFeed | `#settings/run` | [D](https://agently.dev/help/app/schedules-calendar) | 60 day read-only calendar subscription, copy and reset private feed | separate link secret | Open | Pending · Schedules |
| Memory | `#agents/memory` | H A3 | Brain icon, scoped memory, review, history | knowledge ACL | Open | Pending · Brain |
| SkillsRail | `#agents/skills` | H A5 [D](https://agently.dev/help/app/agents-skills) | Wand icon, agent switches, + or slash to run | enabled skills | Open | Pending · Skills |
| AppsRail | `#agents/apps` | H A9 [D](https://agently.dev/help/app/connect-app) | Grid icon, connect, agent access, disconnect | connections | Open | Pending · Connectors |
| LowerRail | `#agents` | H V A10 | Gauge target unknown, sliders open agent settings | need tooltip or capture | Open | Pending · Rail |
| Dock | `#settings/dock` | [D](https://agently.dev/help/app/agent-dock) | Linus fixed first, +, face, context menu, pins, reorder, drag vertically, left/right, size, hide and strip, unread dots | personal workspace pins | Open | Pending · Dock |
| Floating | `#agents` | [D](https://agently.dev/guides/agent-dock) | Small chat, close outside, open full, remove, keep, clear dot, real message box | same chat | Open | Pending · Dock |
| DockOS | `#settings/dock` | [D](https://agently.dev/help/app/agent-dock) | Above all apps and desktops, display choice, fall back when detached | native display | Open | Pending · Native |
| Notch | `#settings/notch` | [D](https://agently.dev/guides/set-up-the-notch) | Hover or Option-Space, working, count, Review, Dismiss, temporary success or longer failure, pause | attention | Open | Pending · Dock |
| NotchOS | `#settings/notch` | [D](https://agently.dev/help/app/notch-settings) | 80–130 width, 100–125 height, reset, idle, live, cards, haptics, hide details while sharing | system surfaces | Open | Pending · Native |
| SideStart | `#agents/side` | R6 Q10 | New or Start a side chat, snapshot at stated time, list back, independent composer | branch context | Open | Pending · Chat |
| SideOpen | `#agents/side` | Q11 Q13 | Ellipsis, Open as a page, Close, full width chat without Main chat selector, return to main | thread identity | Open | Pending · Chat |
| SchedulePrefill | `#agents/schedules` | Q3 | New schedule inserts Set up a schedule to and focuses, no submission | composer | Open | Pending · Schedules |
| Tell | `#agents/memory` | Q7 | Tell it something, Back, Title and Text, disabled Save, Cancel, no saved outcome | agent scope | Open | Pending · Brain |
| DraftEmpty | `#agents/drafts` | R4 R5 | Loading card to nothing waiting message | held items | Open | Pending · Drafts |
| AgentSettings | `#agents/settings` | A10 | Runs on, Model, Thinking, Permission, two Soon rows, Share, Plan, Archive and X | owner | Open | Pending · Agents |
| AgentPlace | `#agents/settings` | A11 | Runs on opens subpage with Back, local indicated, per-chat override and schedule context | host | Open | Pending · Runner |
| ModelSheet | `#agents/settings` | A13 | Search, three initial options, Show all 14, Show fewer, no limits reported, disabled Save, Cancel | device-specific discovery | Open | Pending · Runner |
| AgentPermission | `#agents/settings` | A19 | Subpage, back, checkmark, Ask me first, Read only and Just do it menu | change authority | Open | Pending · Policy |
| Skeleton | `#agents` | A2 A4 A9 | Memory 3 single rows, Skills 4 double rows, Apps 3 double rows then empty and CTA | fetch in flight | Open | Pending · Rail |
| Canvas | `#canvas` | C | Title, Layout Overview, Customize, greeting and zero counts | clock, personalized layout | Open | Pending · Canvas |
| Customize | `#canvas` | C U | Widget picker, add, remove, reorder and resize with keyboard, save per user, restore | layout store | Open | Pending · Canvas |
| Needs | `#canvas` | C [D](https://agently.dev/help/app/needs-you) | Empty inbox, decision queue, review in context, narrow All, per-agent list | tasks, decisions | Open | Pending · Canvas |
| Triage | `#canvas` | [D](https://agently.dev/guides/needs-you) | Done, tomorrow, next week, dismiss, mute sender, delegate, history, restore, check now | source-specific actions | Open | Pending · Canvas |
| Working | `#canvas` | C V | Empty sparkles, running details, open source conversation | runs | Open | Pending · Canvas |
| Handled | `#canvas` | C | Empty checklist, finished work with receipts | receipts | Open | Pending · Canvas |
| Health | `#canvas` | C | No website, daily speed, accessibility, SEO and basics described only | website and auditor | Open | Pending · Website |
| Today | `#canvas` | C | Day selector, meetings and agents timeline, 08–19 labels, current time rule, connect calendar | clock, calendar | Open | Pending · Canvas |
| Brief | `#canvas` | C | Schedules suggests a daily 7 AM briefing with Add | schedule | Open | Pending · Schedules |
| KnowledgeCount | `#canvas` | C | Brain count, empty state and Open link | scoped accepted facts | Open | Pending · Brain |
| Overview | `#brain` | M10 | Ask the Brain, labeled source-to-knowledge-to-agent connections, counts, add source, connect another AI | ACL | Open | Pending · Brain |
| Business | `#brain/business` | K0 | What we sell, why customers choose us, Add it, muted Linus actions, Saved here and Who uses it Soon | area | Open | Pending · Brain |
| Customers | `#brain/customers` | K2 | Accounts table, Company, Plan, A year, target customer, competitors | area | Open | Pending · Brain |
| Directory | `#brain/people` | M11 | Search and chips Everyone, Team, Customers, Prospects, Partners, Investors, Vendors, empty hint | contacts | Open | Pending · Brain |
| Voice | `#brain/voice` | K3 | How we sound, preferences and things to avoid, empty and add | area | Open | Pending · Brain |
| Playbooks | `#brain/playbooks` | K4 | How to do the work, what good work looks like, Add it opens contextual drawer | area | Open | Pending · Brain |
| Learnings | `#brain/learnings` | K9 | What we have learned, what we have decided with dates | area | Open | Pending · Brain |
| Org | `#brain/org` | K0 [D](https://agently.dev/help/app/org-chart) | Org chart, search, chain, room filter, reporting lines, cycle prevention, historical scrubber | members | Open | Pending · People |
| Sources | `#brain/sources` | K11 | Folders on this Mac with status, company profile, all documents, notes, add a source | source store | Open | Pending · Sources |
| SourcePicker | `#brain/sources` | K12 | Add a source, X, focused search, two columns, Files and notes, Import from ChatGPT or Claude, Website, scroll apps and Connect | catalog | Open | Pending · Sources |
| MemoryForm | `#brain/add` | K4 | Context, textarea, optional title and description, workspace scope, disabled Add memory, Cancel and X | author | Open | Pending · Sources |
| WebForm | `#brain/add` | K5 | URL, page vs whole site, Keep it up to date, disabled Add webpage | approved sites | Open | Pending · Website |
| DocForm | `#brain/add` | K6 | Drop or browse PDF, DOCX, XLSX, PPTX, CSV, TSV, MD, TXT, JSON, YAML, HTML and Pages up to 50 MB each | extractors | Open | Pending · Sources |
| ImageForm | `#brain/add` | K7 | Drop or browse PNG, JPEG, GIF and WebP up to 3.75 MB each, Add image | decoder | Open | Pending · Sources |
| AIImport | `#brain/add` | K12 [D](https://agently.dev/help/app/add-knowledge) | Paste memories from another assistant, skip duplicates, bulk progress and resume | imported user text | Open | Pending · Sources |
| Review | `#brain/review` | K10 [D](https://agently.dev/help/app/brain-sections) | All caught up, inferred knowledge withheld until Keep it, Not right, unreadable source, edit | reviewer | Open | Pending · Review |
| Scope | `#brain` | [D](https://agently.dev/help/app/source-visibility) | Only you vs workspace, source visibility, agent scope, personal mail never shared | ACL | Open | Pending · Isolation |
| Citations | `#brain` | [D](https://agently.dev/docs/brain) | Search, provenance, citation back to source, edit, delete, restore versions | index | Open | Pending · Review |
| Sync | `#brain/sources` | [D](https://agently.dev/help/app/sync-problems) | Disconnected, resync, folder sync, mail capture and failure | connector grants | Open | Pending · Connectors |
| Library | `#artifacts` | M5 | All files then types, Made by list, empty, blank Grid and List, ellipsis | membership | Open | Pending · Artifacts |
| Kind | `#artifacts` | M6 | Kind All, Pages, Images, Video, Audio, Documents, Text and code, active tick | artifact metadata | Open | Pending · Artifacts |
| Maker | `#artifacts` | M7 | Anyone, Me, Any agent, Linus, Agently Support, accessible agents | provenance | Open | Pending · Artifacts |
| View | `#artifacts` | M8 [D](https://agently.dev/help/app/pages) | Grid or List, more, working files, search, newest first, From opens chat | file store | Open | Pending · Artifacts |
| Preview | `#artifacts` | [D](https://agently.dev/help/app/pages) | Upload, author, open, previous and next, preview or download, delete, room readonly | file type and owner | Open | Pending · Preview |
| Page | `#artifacts` | [D](https://agently.dev/help/app/page-sharing) | Editor, history, restore, sharing, export Markdown, text, PDF, Word, related chat | owner | Open | Pending · Pages |
| Live | `#artifacts` | [D](https://agently.dev/guides/pages) | Dynamic pages, slides, chart, diagram, dashboard, regenerate, older formats read-only | renderer | Open | Pending · Pages |
| Market | `#marketplace` | M0 M3 | Three-column cards, scroll, search/filter, agent setup, already hired opens agent | catalog | Open | Pending · Market |
| AllTeams | `#marketplace` | M0 [D](https://agently.dev/guides/hire-a-team) | Ready-made teams, All 6 and arrows, agent faces, app marks, count, Build with Linus and See the team | catalog | Open | Pending · Market |
| Build | `#marketplace` | M1 [D](https://agently.dev/help/app/marketplace) | From your chats, Build your own, agent or team, proposal in chat, nothing hired before confirmation | dialog | Open | Pending · Market |
| TeamHire | `#marketplace` | [D](https://agently.dev/guides/hire-a-team) | Roles, reuse or omit, scope, location, final review, atomic hire, room and schedules | agents, membership | Open | Pending · Market |
| YourAgents | `#marketplace` | [D](https://agently.dev/help/app/manage-agents) | Mine, Workspace and Archived filters, restore, share | ownership | Open | Pending · Market |
| SkillList | `#marketplace` | [D](https://agently.dev/guides/give-agents-skills) | Built-in skills, switches, max 25 active, write or import, edit, remove and assign | admin, agents | Open | Pending · Skills |
| AppList | `#marketplace` | K13 [D](https://agently.dev/integrations) | Names and categories in connector-index, search, details, connect, configure, remove, failed and offline | API connection | Open | Pending · Connectors |
| Updates | `#marketplace` | U | Version/update behavior unverified | catalog versions | Open | Pending · Market |
| SettingList | `#settings` | S [D](https://agently.dev/help/app/find-a-setting) | Search settings, slash focuses, match control names, Enter opens, section anchors, scope labels, undo | preferences | Open | Pending · Settings |
| Profile | `#settings/profile` | S [D](https://agently.dev/help/app/account) | Name, photo, time zone, call name, role, activity, shortcuts, sign out | identity | Open | Pending · Settings |
| Look | `#settings/appearance` | S [D](https://agently.dev/guides/change-how-agently-looks) | Graphite, Harbor, Umber, Dusk, Light with preview, immediate selection and Undo | personal | Open | Pending · Appearance |
| Accent | `#settings/appearance` | S [D](https://agently.dev/guides/change-how-agently-looks) | Default, Iris, Sky, Lagoon, Orchid, Rose, Steel, focus and active tint | theme | Open | Pending · Appearance |
| Icon | `#settings/appearance` | S [D](https://agently.dev/help/app/app-icon) | Six choices, Graphite, Paper, Harbor, Umber, Dusk, Sage | native dock | Open | Pending · Appearance |
| Sizing | `#settings/appearance` | S [D](https://agently.dev/help/app/appearance) | Their own or Tinted, Smaller, Default, Larger, Largest scales 90/100/110/125, sample | theme | Open | Pending · Appearance |
| Language | `#settings/appearance` | S [D](https://agently.dev/help/app/language) | Automatic English, menu and assistant language | translations | Open | Pending · Settings |
| Notify | `#settings/notifications` | T2 | Pause, notch link, Mac banners, content, quiet hours, count, open OS settings | native notifications | Open | Pending · Settings |
| Levels | `#settings/notifications` | T3 | Every agent and overrides, Everything, Needs you, Nothing, sound preview, finish and send sounds | local alerts | Open | Pending · Settings |
| Devices | `#settings/devices` | T4 | Startup, stay awake, quit warning, permissions status and recheck, updates, storage, phone, signed-in devices | Mac OS | Open | Pending · Native |
| Privacy | `#settings/privacy` | T5 | Always allowed list, browser data, export, analytics cookie and usage switches, delete account | personal data | Open | Pending · Settings |
| Account | `#settings/privacy` | [D](https://agently.dev/help/app/data-and-deletion) | ZIP, 7 days, delete requires identity and sole ownership checks | auth and delivery | Open | Pending · Identity |
| Linus | `#settings/linus` | S [D](https://agently.dev/help/app/talk-to-jarvis) | Voice, wake word, mic, talk, mute, interruption | Mac audio and voice service | Open | Pending · Native |
| NotchSettings | `#settings/notch` | T7 T8 | Show, preview on two displays, sliders, reset, behavior, feedback, test card | native shell | Open | Pending · Dock |
| Plans | `#settings/plans` | T9 | Claude, ChatGPT, OpenCode, Google AI and Grok, add account, limits, check again, keys, upgrade, fallback | provider and billing | Open | Pending · Runner |
| RunDefaults | `#settings/run` | T10 | Thinks with, Works, Auto through High, cloud 5, Mac 3, queued up to 20 | workspace defaults | Open | Pending · Runner |
| ChatSettings | `#settings/run` | T11 | Send with, Show steps, Open links in, calendar link | personal | Open | Pending · Settings |
| Connected | `#settings/connected` | T12 | Outside agents empty, Agent Card, request code, connect AI app | external identity | Open | Pending · Outside |
| DockSettings | `#settings/dock` | T12 | Show, position, display, edge, 60–160%, hide, strip, new replies and temporary agents, pins | native shell | Open | Pending · Dock |
| Connections | `#settings/connections` | T13 | Add app, import, custom MCP local or remote, tools reading Brain and new key | connector access | Open | Pending · Connectors |
| Billing | `#settings/billing` | S [D](https://agently.dev/help/app/plan-billing) | Plan, usage, credits, upgrade, invoices and limits | billing provider | Open | Pending · Billing |
| Vault | `#settings/vault` | [D](https://agently.dev/help/app/vault) | Conditional Vault, secrets, restricted use, replace and delete | secure vault | Open | Pending · Identity |
| Support | `#support` | S [D](https://agently.dev/help/app/support) | Report bug, categories, optional screenshot, support chat, tickets, human follow-up | support service | Open | Pending · Support |
| Background | `system` | [D](https://agently.dev/help/app/mac-window) | Close to menu bar, show, quit warning, continue in cloud | Mac process | Open | Pending · Native |
| Phone | `system` | [D](https://agently.dev/help/app/iphone-app) | Phone pairing, notifications, response gestures, takeover | iOS | Open | Pending · Native |
| Slack | `system` | [D](https://agently.dev/help/jarvis-in-slack) | Workspace chat sync, mentions, approval actions | Slack access | Open | Pending · Connectors |
| Focus | `all` | U | Tab order, focus ring, Escape, keyboard alternatives, accessible names, reduced motion, screen readers | browser and OS | Open | Pending · Access |
| Transitions | `all` | V A3 K5 M6 U | Panel appearance, switching, hover, selected, disabled, loading, error recovery | visual measurements | Open | Pending · Access |
| Specialist1 | `#marketplace` | M1 | Meeting prep | catalog | Open | Pending · Market |
| Specialist2 | `#marketplace` | M1 | Research partner | catalog | Open | Pending · Market |
| Specialist3 | `#marketplace` | M1 | Company writer | catalog | Open | Pending · Market |
| Specialist4 | `#marketplace` | M1 | Security review | catalog | Open | Pending · Market |
| Specialist5 | `#marketplace` | M4 | Launch desk | catalog | Open | Pending · Market |
| Specialist6 | `#marketplace` | M4 | Pricing desk | catalog | Open | Pending · Market |
| Specialist7 | `#marketplace` | M4 | Collections | catalog | Open | Pending · Market |
| Specialist8 | `#marketplace` | M4 | Bookkeeper | catalog | Open | Pending · Market |
| Specialist9 | `#marketplace` | M4 | Ops runner | catalog | Open | Pending · Market |
| Specialist10 | `#marketplace` | M4 | Recruiter | catalog | Open | Pending · Market |
| Specialist11 | `#marketplace` | M4 | Customer success | catalog | Open | Pending · Market |
| Specialist12 | `#marketplace` | M4 | Inbox triage | catalog | Open | Pending · Market |
| Specialist13 | `#marketplace` | M4 | Weekly numbers | catalog | Open | Pending · Market |
| Specialist14 | `#marketplace` | M4 | Bug triage | catalog | Open | Pending · Market |
| Specialist15 | `#marketplace` | M4 | Social | catalog | Open | Pending · Market |
| Team1 | `#marketplace` | M1 [D](https://agently.dev/guides/hire-a-team) | Sales team | catalog | Open | Pending · Market |
| Team2 | `#marketplace` | M1 [D](https://agently.dev/guides/hire-a-team) | Content studio | catalog | Open | Pending · Market |
| Team3 | `#marketplace` | M1 [D](https://agently.dev/guides/hire-a-team) | Finance team | catalog | Open | Pending · Market |
| Team4 | `#marketplace` | [D](https://agently.dev/guides/hire-a-team) | Customer support | catalog | Open | Pending · Market |
| Team5 | `#marketplace` | [D](https://agently.dev/guides/hire-a-team) | Recruiting | catalog | Open | Pending · Market |
| Team6 | `#marketplace` | [D](https://agently.dev/guides/hire-a-team) | Investor updates | catalog | Open | Pending · Market |
| Playbook1 | `#marketplace` | [D](https://agently.dev/guides/give-agents-skills) | Revenue report | catalog | Open | Pending · Skills |
| Playbook2 | `#marketplace` | [D](https://agently.dev/guides/give-agents-skills) | Investor update | catalog | Open | Pending · Skills |
| Playbook3 | `#marketplace` | [D](https://agently.dev/guides/give-agents-skills) | Pipeline review | catalog | Open | Pending · Skills |
| Playbook4 | `#marketplace` | [D](https://agently.dev/guides/give-agents-skills) | Cash position brief | catalog | Open | Pending · Skills |
| Playbook5 | `#marketplace` | [D](https://agently.dev/guides/give-agents-skills) | Calendar prep | catalog | Open | Pending · Skills |
| Playbook6 | `#marketplace` | [D](https://agently.dev/guides/give-agents-skills) | Customer health check | catalog | Open | Pending · Skills |
| Playbook7 | `#marketplace` | [D](https://agently.dev/guides/give-agents-skills) | LinkedIn post | catalog | Open | Pending · Skills |
| Playbook8 | `#marketplace` | [D](https://agently.dev/docs/skills) | sales-outreach | catalog | Open | Pending · Skills |
| Playbook9 | `#marketplace` | [D](https://agently.dev/docs/skills) | content-marketing | catalog | Open | Pending · Skills |
| Playbook10 | `#marketplace` | [D](https://agently.dev/docs/skills) | deep-research-digest | catalog | Open | Pending · Skills |
| Playbook11 | `#marketplace` | [D](https://agently.dev/docs/skills) | competitor-analysis | catalog | Open | Pending · Skills |
| Playbook12 | `#marketplace` | [D](https://agently.dev/docs/skills) | inbox-triage | catalog | Open | Pending · Skills |
| Playbook13 | `#marketplace` | [D](https://agently.dev/docs/skills) | x-post | catalog | Open | Pending · Skills |
| Playbook14 | `#marketplace` | [D](https://agently.dev/docs/skills) | x-article | catalog | Open | Pending · Skills |
| Playbook15 | `#marketplace` | [D](https://agently.dev/docs/skills) | refresh-active-page | catalog | Open | Pending · Skills |
| App1 | `#marketplace` | [D](https://agently.dev/integrations) | HubSpot · CRM, sales & calls · listed | catalog | Open | Pending · Connectors |
| App2 | `#marketplace` | [D](https://agently.dev/integrations) | Slack · Messaging & social · listed | catalog | Open | Pending · Connectors |
| App3 | `#marketplace` | [D](https://agently.dev/integrations) | Outlook · Email & calendar · listed | catalog | Open | Pending · Connectors |
| App4 | `#marketplace` | [D](https://agently.dev/integrations) | Superhuman · Email & calendar · listed | catalog | Open | Pending · Connectors |
| App5 | `#marketplace` | [D](https://agently.dev/integrations) | Gmail · Email & calendar · listed | catalog | Open | Pending · Connectors |
| App6 | `#marketplace` | [D](https://agently.dev/integrations) | Notion · Docs, files & knowledge · listed | catalog | Open | Pending · Connectors |
| App7 | `#marketplace` | [D](https://agently.dev/integrations) | Google Calendar · Email & calendar · listed | catalog | Open | Pending · Connectors |
| App8 | `#marketplace` | [D](https://agently.dev/integrations) | Stripe · Finance & commerce · listed | catalog | Open | Pending · Connectors |
| App9 | `#marketplace` | [D](https://agently.dev/integrations) | Linear · Projects & code · listed | catalog | Open | Pending · Connectors |
| App10 | `#marketplace` | [D](https://agently.dev/integrations) | Intercom · Customer support · listed | catalog | Open | Pending · Connectors |
| App11 | `#marketplace` | [D](https://agently.dev/integrations) | Google Drive · Docs, files & knowledge · listed | catalog | Open | Pending · Connectors |
| App12 | `#marketplace` | [D](https://agently.dev/integrations) | GitHub · Projects & code · listed | catalog | Open | Pending · Connectors |
| App13 | `#marketplace` | [D](https://agently.dev/integrations) | X (Twitter) · Messaging & social · listed | catalog | Open | Pending · Connectors |
| App14 | `#marketplace` | [D](https://agently.dev/integrations) | LinkedIn · Messaging & social · listed | catalog | Open | Pending · Connectors |
| App15 | `#marketplace` | [D](https://agently.dev/integrations) | Jira · Projects & code · listed | catalog | Open | Pending · Connectors |
| App16 | `#marketplace` | [D](https://agently.dev/integrations) | Jira Data Center · Projects & code · listed | catalog | Open | Pending · Connectors |
| App17 | `#marketplace` | [D](https://agently.dev/integrations) | Confluence · Docs, files & knowledge · listed | catalog | Open | Pending · Connectors |
| App18 | `#marketplace` | [D](https://agently.dev/integrations) | Asana · Projects & code · listed | catalog | Open | Pending · Connectors |
| App19 | `#marketplace` | [D](https://agently.dev/integrations) | Attio · CRM, sales & calls · listed | catalog | Open | Pending · Connectors |
| App20 | `#marketplace` | [D](https://agently.dev/integrations) | Dropbox · Docs, files & knowledge · listed | catalog | Open | Pending · Connectors |
| App21 | `#marketplace` | [D](https://agently.dev/integrations) | Airtable · Docs, files & knowledge · listed | catalog | Open | Pending · Connectors |
| App22 | `#marketplace` | [D](https://agently.dev/integrations) | Gong · CRM, sales & calls · listed | catalog | Open | Pending · Connectors |
| App23 | `#marketplace` | [D](https://agently.dev/integrations) | Fireflies · CRM, sales & calls · listed | catalog | Open | Pending · Connectors |
| App24 | `#marketplace` | [D](https://agently.dev/integrations) | Granola · CRM, sales & calls · listed | catalog | Open | Pending · Connectors |
| App25 | `#marketplace` | [D](https://agently.dev/integrations) | Freshdesk · Customer support · listed | catalog | Open | Pending · Connectors |
| App26 | `#marketplace` | [D](https://agently.dev/integrations) | Coda · Docs, files & knowledge · listed | catalog | Open | Pending · Connectors |
| App27 | `#marketplace` | [D](https://agently.dev/integrations) | Ashby · HR & recruiting · listed | catalog | Open | Pending · Connectors |
| App28 | `#marketplace` | [D](https://agently.dev/integrations) | Apollo · CRM, sales & calls · listed | catalog | Open | Pending · Connectors |
| App29 | `#marketplace` | [D](https://agently.dev/integrations) | Klaviyo · Marketing & email · listed | catalog | Open | Pending · Connectors |
| App30 | `#marketplace` | [D](https://agently.dev/integrations) | SendGrid · Marketing & email · listed | catalog | Open | Pending · Connectors |
| App31 | `#marketplace` | [D](https://agently.dev/integrations) | Instantly · Marketing & email · listed | catalog | Open | Pending · Connectors |
| App32 | `#marketplace` | [D](https://agently.dev/integrations) | Kustomer · Customer support · listed | catalog | Open | Pending · Connectors |
| App33 | `#marketplace` | [D](https://agently.dev/integrations) | Mixpanel · Analytics & SEO · listed | catalog | Open | Pending · Connectors |
| App34 | `#marketplace` | [D](https://agently.dev/integrations) | Amplitude · Analytics & SEO · listed | catalog | Open | Pending · Connectors |
| App35 | `#marketplace` | [D](https://agently.dev/integrations) | PostHog · Analytics & SEO · listed | catalog | Open | Pending · Connectors |
| App36 | `#marketplace` | [D](https://agently.dev/integrations) | Metabase · Analytics & SEO · listed | catalog | Open | Pending · Connectors |
| App37 | `#marketplace` | [D](https://agently.dev/integrations) | Datadog · Developer & ops · listed | catalog | Open | Pending · Connectors |
| App38 | `#marketplace` | [D](https://agently.dev/integrations) | Expensify · Finance & commerce · listed | catalog | Open | Pending · Connectors |
| App39 | `#marketplace` | [D](https://agently.dev/integrations) | Make · Automation · listed | catalog | Open | Pending · Connectors |
| App40 | `#marketplace` | [D](https://agently.dev/integrations) | Cal.com · Email & calendar · listed | catalog | Open | Pending · Connectors |
| App41 | `#marketplace` | [D](https://agently.dev/integrations) | Shortcut · Projects & code · listed | catalog | Open | Pending · Connectors |
| App42 | `#marketplace` | [D](https://agently.dev/integrations) | Luma · Email & calendar · listed | catalog | Open | Pending · Connectors |
| App43 | `#marketplace` | [D](https://agently.dev/integrations) | Twilio · Messaging & social · listed | catalog | Open | Pending · Connectors |
| App44 | `#marketplace` | [D](https://agently.dev/integrations) | Discourse · Messaging & social · listed | catalog | Open | Pending · Connectors |
| App45 | `#marketplace` | [D](https://agently.dev/integrations) | Chargebee · Finance & commerce · listed | catalog | Open | Pending · Connectors |
| App46 | `#marketplace` | [D](https://agently.dev/integrations) | WooCommerce · Finance & commerce · listed | catalog | Open | Pending · Connectors |
| App47 | `#marketplace` | [D](https://agently.dev/integrations) | Recharge · Finance & commerce · listed | catalog | Open | Pending · Connectors |
| App48 | `#marketplace` | [D](https://agently.dev/integrations) | Greenhouse · HR & recruiting · listed | catalog | Open | Pending · Connectors |
| App49 | `#marketplace` | [D](https://agently.dev/integrations) | HiBob · HR & recruiting · listed | catalog | Open | Pending · Connectors |
| App50 | `#marketplace` | [D](https://agently.dev/integrations) | Lattice · HR & recruiting · listed | catalog | Open | Pending · Connectors |
| App51 | `#marketplace` | [D](https://agently.dev/integrations) | Teamtailor · HR & recruiting · listed | catalog | Open | Pending · Connectors |
| App52 | `#marketplace` | [D](https://agently.dev/integrations) | Workable · HR & recruiting · listed | catalog | Open | Pending · Connectors |
| App53 | `#marketplace` | [D](https://agently.dev/integrations) | Salesforce · CRM, sales & calls · listed | catalog | Open | Pending · Connectors |
| App54 | `#marketplace` | [D](https://agently.dev/integrations) | Calendly · Email & calendar · listed | catalog | Open | Pending · Connectors |
| App55 | `#marketplace` | [D](https://agently.dev/integrations) | GitLab · Projects & code · listed | catalog | Open | Pending · Connectors |
| App56 | `#marketplace` | [D](https://agently.dev/integrations) | GitLab (self-managed) · Projects & code · listed | catalog | Open | Pending · Connectors |
| App57 | `#marketplace` | [D](https://agently.dev/integrations) | Front · Customer support · listed | catalog | Open | Pending · Connectors |
| App58 | `#marketplace` | [D](https://agently.dev/integrations) | SHOPLINE · Finance & commerce · listed | catalog | Open | Pending · Connectors |
| App59 | `#marketplace` | [D](https://agently.dev/integrations) | Shopify · Finance & commerce · listed | catalog | Open | Pending · Connectors |
| App60 | `#marketplace` | [D](https://agently.dev/integrations) | Brevo · Marketing & email · listed | catalog | Open | Pending · Connectors |
| App61 | `#marketplace` | [D](https://agently.dev/integrations) | Braze · Marketing & email · listed | catalog | Open | Pending · Connectors |
| App62 | `#marketplace` | [D](https://agently.dev/integrations) | Customer.io · Marketing & email · listed | catalog | Open | Pending · Connectors |
| App63 | `#marketplace` | [D](https://agently.dev/integrations) | Loops · Marketing & email · listed | catalog | Open | Pending · Connectors |
| App64 | `#marketplace` | [D](https://agently.dev/integrations) | Canny · Customer support · listed | catalog | Open | Pending · Connectors |
| App65 | `#marketplace` | [D](https://agently.dev/integrations) | Plain · Customer support · listed | catalog | Open | Pending · Connectors |
| App66 | `#marketplace` | [D](https://agently.dev/integrations) | Crisp · Customer support · listed | catalog | Open | Pending · Connectors |
| App67 | `#marketplace` | [D](https://agently.dev/integrations) | Pendo · Analytics & SEO · listed | catalog | Open | Pending · Connectors |
| App68 | `#marketplace` | [D](https://agently.dev/integrations) | Grafana · Developer & ops · listed | catalog | Open | Pending · Connectors |
| App69 | `#marketplace` | [D](https://agently.dev/integrations) | Cloudflare · Developer & ops · listed | catalog | Open | Pending · Connectors |
| App70 | `#marketplace` | [D](https://agently.dev/integrations) | Vercel · Developer & ops · listed | catalog | Open | Pending · Connectors |
| App71 | `#marketplace` | [D](https://agently.dev/integrations) | incident.io · Developer & ops · listed | catalog | Open | Pending · Connectors |
| App72 | `#marketplace` | [D](https://agently.dev/integrations) | Telegram · Messaging & social · listed | catalog | Open | Pending · Connectors |
| App73 | `#marketplace` | [D](https://agently.dev/integrations) | Paddle · Finance & commerce · listed | catalog | Open | Pending · Connectors |
| App74 | `#marketplace` | [D](https://agently.dev/integrations) | Google Search Console · Analytics & SEO · listed | catalog | Open | Pending · Connectors |
| App75 | `#marketplace` | [D](https://agently.dev/integrations) | Google Analytics · Analytics & SEO · listed | catalog | Open | Pending · Connectors |
| App76 | `#marketplace` | [D](https://agently.dev/integrations) | ActiveCampaign · Marketing & email · listed | catalog | Open | Pending · Connectors |
| App77 | `#marketplace` | [D](https://agently.dev/integrations) | Gorgias · Customer support · listed | catalog | Open | Pending · Connectors |
| App78 | `#marketplace` | [D](https://agently.dev/integrations) | Lever · HR & recruiting · listed | catalog | Open | Pending · Connectors |
| App79 | `#marketplace` | [D](https://agently.dev/integrations) | BambooHR · HR & recruiting · listed | catalog | Open | Pending · Connectors |
| App80 | `#marketplace` | [D](https://agently.dev/integrations) | Copper · CRM, sales & calls · listed | catalog | Open | Pending · Connectors |
| App81 | `#marketplace` | [D](https://agently.dev/integrations) | PandaDoc · Docs, files & knowledge · listed | catalog | Open | Pending · Connectors |
| App82 | `#marketplace` | [D](https://agently.dev/integrations) | Supabase · Developer & ops · listed | catalog | Open | Pending · Connectors |
| App83 | `#marketplace` | [D](https://agently.dev/integrations) | Jotform · Docs, files & knowledge · listed | catalog | Open | Pending · Connectors |
| App84 | `#marketplace` | [D](https://agently.dev/integrations) | Basecamp · Projects & code · coming | catalog | Open | Pending · Connectors |
| App85 | `#marketplace` | [D](https://agently.dev/integrations) | Bitbucket · Projects & code · coming | catalog | Open | Pending · Connectors |
| App86 | `#marketplace` | [D](https://agently.dev/integrations) | Bitly · Marketing & email · coming | catalog | Open | Pending · Connectors |
| App87 | `#marketplace` | [D](https://agently.dev/integrations) | Box · Docs, files & knowledge · coming | catalog | Open | Pending · Connectors |
| App88 | `#marketplace` | [D](https://agently.dev/integrations) | ClickUp · Projects & code · coming | catalog | Open | Pending · Connectors |
| App89 | `#marketplace` | [D](https://agently.dev/integrations) | Close · CRM, sales & calls · coming | catalog | Open | Pending · Connectors |
| App90 | `#marketplace` | [D](https://agently.dev/integrations) | Discord · Messaging & social · coming | catalog | Open | Pending · Connectors |
| App91 | `#marketplace` | [D](https://agently.dev/integrations) | Docusign · Docs, files & knowledge · coming | catalog | Open | Pending · Connectors |
| App92 | `#marketplace` | [D](https://agently.dev/integrations) | Eventbrite · Email & calendar · coming | catalog | Open | Pending · Connectors |
| App93 | `#marketplace` | [D](https://agently.dev/integrations) | Harvest · Finance & commerce · coming | catalog | Open | Pending · Connectors |
| App94 | `#marketplace` | [D](https://agently.dev/integrations) | Help Scout · Customer support · coming | catalog | Open | Pending · Connectors |
| App95 | `#marketplace` | [D](https://agently.dev/integrations) | Mailchimp · Marketing & email · coming | catalog | Open | Pending · Connectors |
| App96 | `#marketplace` | [D](https://agently.dev/integrations) | Miro · Docs, files & knowledge · coming | catalog | Open | Pending · Connectors |
| App97 | `#marketplace` | [D](https://agently.dev/integrations) | monday.com · Projects & code · coming | catalog | Open | Pending · Connectors |
| App98 | `#marketplace` | [D](https://agently.dev/integrations) | PayPal · Finance & commerce · coming | catalog | Open | Pending · Connectors |
| App99 | `#marketplace` | [D](https://agently.dev/integrations) | Pipedrive · CRM, sales & calls · coming | catalog | Open | Pending · Connectors |
| App100 | `#marketplace` | [D](https://agently.dev/integrations) | Productboard · Projects & code · coming | catalog | Open | Pending · Connectors |
| App101 | `#marketplace` | [D](https://agently.dev/integrations) | Reddit · Messaging & social · coming | catalog | Open | Pending · Connectors |
| App102 | `#marketplace` | [D](https://agently.dev/integrations) | Smartsheet · Projects & code · coming | catalog | Open | Pending · Connectors |
| App103 | `#marketplace` | [D](https://agently.dev/integrations) | Square · Finance & commerce · coming | catalog | Open | Pending · Connectors |
| App104 | `#marketplace` | [D](https://agently.dev/integrations) | Todoist · Projects & code · coming | catalog | Open | Pending · Connectors |
| App105 | `#marketplace` | [D](https://agently.dev/integrations) | Trello · Projects & code · coming | catalog | Open | Pending · Connectors |
| App106 | `#marketplace` | [D](https://agently.dev/integrations) | Typeform · Docs, files & knowledge · coming | catalog | Open | Pending · Connectors |
| App107 | `#marketplace` | [D](https://agently.dev/integrations) | Vimeo · Marketing & email · coming | catalog | Open | Pending · Connectors |
| App108 | `#marketplace` | [D](https://agently.dev/integrations) | WordPress.com · Marketing & email · coming | catalog | Open | Pending · Connectors |
| App109 | `#marketplace` | [D](https://agently.dev/integrations) | Wrike · Projects & code · coming | catalog | Open | Pending · Connectors |
| App110 | `#marketplace` | [D](https://agently.dev/integrations) | Zendesk · Customer support · coming | catalog | Open | Pending · Connectors |
| PlanCheck | `#settings/plans` | P1 P3 | OpenCode checking → free warning, Ollama, Copilot sign in, Zen, Go, model list, browser and disconnect | native runtime | Open | Pending · Providers |
| PlanKey | `#settings/plans` | P4 | Add key → empty field, Get a key, Cancel and disabled Save for OpenAI. Anthropic, Gemini, OpenRouter, xAI, Groq, DeepSeek and Mistral rows | keychain | Open | Pending · Providers |
| PlanAccounts | `#settings/plans` | P10 | Signed-out ChatGPT plan, Default, ellipsis, Add account, Disconnect, Codex host and Remove | account | Open | Pending · Providers |
| PlanInstall | `#settings/plans` | P12 P14 P16 | Claude Code, Antigravity CLI and Grok Build, setup and install or use another installation | Mac binaries | Open | Pending · Providers |
| Usage | `#agents/usage` | L0 L5 | UTC seven-day chart, zero credits with two runs, Chats, payer and hover highlight | accounting | Open | Pending · Runner |
| ModelFilter | `#agents/settings` | L12 | Typing narrows model rows, clear search icon, Save disabled with no selection, Cancel | available providers | Open | Pending · Runner |
| AgentNext | `#agents/settings` | L7 L16 | Local plan change applies on next run. Chat override wins. Permission explains exceptions | runner policy | Open | Pending · Policy |
| PlainConfirmation | `#agents` | X0 X5 | Plain agent reply asks for confirmation in text. Conditional follow-up → Thinking and queued composer. No visible approval card or final result | conversation | Open | Pending · Decisions |
| DockChat | `#agents` | F | Edge dock floating Linus, three-dot menu, close, steps disclosure, numbered reply, pill composer with caret and disabled send | main conversation | Open | Pending · Dock |
| DockOverlay | `system` | F P L | Dock face then plus visible on top of a second app and plan sheet. Notch face and three dots | Mac window manager | Open | Pending · Native |
| WorkspaceReport | `#settings/workspace` | W | Workspace name and logo, teams, people, invite Member or Admin, delete confirmation | admin | Open | Pending · Workspace |
