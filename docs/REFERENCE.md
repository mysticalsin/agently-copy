# Reference ledger

**Baseline** Agently for Mac 0.1.65, 21 December 2026. Measurements are in logical points unless specified. The user identified the window as approximately 1728 × 1084 at 2×. The recording confirms a 3456 × 2168 pixel raster. No Mac was available for live interaction. The ARM disk image exceeded this executor's 32 MiB transfer limit. No package internals were inspected. Original application code and media are out of scope.

## Evidence keys

- **C** User's redacted full-window Canvas. The personalized part of the greeting is obscured. The frame ends partway through the last visible row. The presence of a control says nothing about its click result.
- **S** User's full-window Appearance. Graphite, the first accent and icon, Their own, Default and Automatic · English are selected. It shows headings and destinations for other settings but not their contents.
- **B** User's full-window Browser open beside an idle specialist conversation. Empty address and browser state, back/forward, refresh, location and clear control. No navigation or login demonstrated.
- **H** User's idle specialist chat with panel closed and Agents tooltip. Linus, Company writer, Research partner, room controls, outside agents, a dated welcome, permission, OpenCode, mic, send and a status bar. This is an existing workspace, not evidence of default agents for a new user.
- **V** User's 5.892 s H.264 screen capture, 296 variable-rate frames. Browser open at 0, shut at 1.037 s, reopening at 3.220 s, Computer at 4.237 s, Files at 5.020 s. Throughout, a message is followed by Thinking, the sidebar says Replying, the composer offers to queue, a square replaces the up arrow and the footer counts one worker. No completed answer or action follows in this clip. The text inside the conversation is reference content only.
- **D** Product statements from Agently's public [Help Center](https://agently.dev/help), [guides](https://agently.dev/guides), [documentation](https://agently.dev/docs), [release notes](https://agently.dev/changelog), [integrations](https://agently.dev/integrations) and marketing pages. [Source index](sources.tsv) records the public paths and titles retrieved via a public web connector. Direct Cloud HTTP was denied. Text extraction and search results cannot verify an app interaction, a count in a signed-in tenant or rendering. [Connector index](connector-index.tsv) distinguishes the 83 listed names and 27 coming attractions.
- **U** User-requested behavior without direct evidence. A local implementation is a design choice, never a claim about the reference.

Private images, recordings, original chat data, overlays and raw website content are excluded from Git. Do not import reference data as app content. Validate using synthetic workspaces.

## Measurements

Coordinates below use the outer top left as origin. V was decoded at native resolution with FFmpeg. Frame timestamps come from presentation timestamps, not assumed constant frame rate. Static dimensions from inline images are estimated against that same frame. The app runs on macOS. Linux Chromium can match logical and pixel sizes but cannot be a same-platform font, native chrome, pointer or animation comparison.

| Surface | Position and size | Appearance or motion |
| --- | --- | --- |
| Global chrome C S H B V | Top 40, left 48. Main frame y40 to 1054, right gutter 8, status 30. Search 360 × 28, x684 y6. Workspace mark 20 near x16. | Rounded search field, muted magnifier and ⌘K keycap. Left controls centered x24, y60 to 196 in steps of 34. Roughly 16–18 icons in 32 squares. Tooltip starts near x49. |
| Agents H B V | List width 248 between x48 and 296. Lead card x56 y48 232 × 110. Room and agent headings y183/219. Selected row approximately 232 × 51. | Left faces about 26, title about 14, status 12. Agent face in chat header about 20. List and thread controls flank 48-high header. |
| Conversation H B V | Chat center x975 closed and x735.5 with Browser. Width cap 640. Composer at x655 or x415.5, y958, 640 × 82, bottom gap 14. Message caps about 580 agent, 460 user. | First-agent identity block bottom aligns above date and welcome. Large face about 46, title 18, body 14/20, detail 12. V places Thinking near y906, stop center y1014. |
| Right strip H B V | Ends at x1720. Nominal 64 wide, centered x1688, separator near 1656. Centers y66,132,170,208,246,284,347,385,423,461,987,1025. | Separators near y100/315. Selected indicator 2 × 18, selected button about 34. Header of open panel is 48 high. |
| Browser B V | Left rule x1175, right rule x1656. Address x1300 y88 340 × 32. Footer from y1016. Empty globe around x1416 y510. | First visible V frame 148 has chat already recentered. Globe maximum luma 48, 75, 113, 128, 139, 144, 150, 153, 154, 156, 158 at 3.220–3.428 s vs 159 settled. Closing occurs between adjacent frames 24–25. |
| Computer / Files V | Left x1275, remaining chat center 785.5. Empty-state boxes 48 squares near y128 or y164. | New content visible at first switch frame. Thin active mark grows to full height in roughly 90–120 ms. No dragging or manual resize observed. |
| Canvas C | Main frame x48. Title x68 y60. Customize about 110 × 32. Greeting x72 y112, counters around y165. Grid x72..1687, starts y200, 12 gap. | Needs you 666 × 436, Working now 530 × 436, Handled and Site health about 395 × 212 each. Rounded 16, subtle 1 rule, 16 inner inset. Empty symbols 40 squares. Today x72 y648 1614 × 184, Schedules and Brain start y872. |
| Appearance S | List as wide as Agents, search at x50 y52. Main x296. Column x668, 680 wide. Title near y96. Look block y232, height 182. Colour and text block y486..910. | 5 swatches about 116 × 86. 7 accents, 6 app icons, 2 agent tints, 4 sizes. First accent ring, radiused icon ring, raised segmented selection. |
| Unmeasured | All other locations, exact typography, text antialiasing, contrast, native safe areas, resizing limits and timing beyond V are unknown. | Request an unscaled redacted PNG and a short recording at the same Look, zoom, platform and text size. Include precondition, action, result and errors. |

## Conflicts and evidence needed

- Recent Mac help maps ⌘N to hiring and names Linus. Older docs describe New task, Work and legacy names. Prefer visible version 0.1.65 controls, followed by current app help. Keep differences explicit.
- The first jobs guide is a set of examples, including team roles. It cannot independently establish a full 15-card catalog. The skill guide cites 29 built-ins and says they start off. Older docs say built-ins start on. The hire guide goes directly to a sheet while app help describes a proposal in chat first.
- Remaining priority evidence includes full-size screens for all unobserved routes, scroll extents, menu choices, focus rings, durations, model failures, interrupted jobs, approval outcomes, member vs owner boundaries, the dock, notch, Mac permission prompts and real integration lifecycles. Use synthetic data and no secrets.
- No grants, installs, outbound actions, browser account sign-ins, model purchases, deployment or account changes are implied by a reference. Connected flows need a separately authorized test environment. A disconnected state must stay visible until the dependency actually works.

## Supplemental observations

The four original PNGs are available for local measurement, all 3456 × 2168. In their encoded RGB the main chat fill is #1a1a1a, chrome #1b1a19, panel #1e1e1e, composer #2e2e2e, welcome #272727, Canvas and settings cards #202020. Account for image profiles and video compression in comparisons. All four additional clips have the same dimensions. IDs with a trailing time in the [matrix](PARITY.md) refer to these clips, rounded to the nearest second or interval start.

| Key | Direct observation | Size and dependencies |
| --- | --- | --- |
| K | Brain 18.15 s. Business, Customers, Voice, Playbooks. Add it opens Add knowledge. Memory → Webpage → Document → Image, Cancel. Learnings, To review, Sources. Add a source, scroll, close. Blank workspace. | Area pages centered at x1012, 1000 wide. Main 664, gap 56, aside 280. Empty sections dashed. Right sheet x1140 y12, 576 wide, 12 from edges. Source dialog 768 wide, 24 from top, search and two-column scroll. |
| M | Marketplace and Artifacts 11.675 s. Starts partway down Marketplace. Team cards, all 15 specialists, Open vs Add. Scroll down. All files → Kind menu → Made by menu → List → Grid. Brain overview, People. | Market x335, width about 1100, 3 columns with 16 gap. Team cards about 356 × 238, agent cards 356 × 214. Library left column ends at x280, content header 56, filters x464 y130. Menu width 200. Brain overview three connected columns, People 900 wide. |
| T | Settings 14.372 s. Appearance, Notifications scroll, Devices, Privacy, Notch scroll, Plans and keys, How agents run scroll, Connected agents, Agent dock, Connections. No changes or authentication demonstrated. | Same column as S. Some sections have navigation anchors beneath the subtitle. Dedicated settings windows for billing and workspace management not shown. |
| A | Company writer 22.045 s. Hover strip, Memory, Skills and Apps load into empty panels. Sliders → settings → Runs on → back → Model → Show all → cancel → Thinking → back → Permission dropdown → close. | Panels about 382, model dialog about 386 wide, 394 high folded and 746 expanded. Local-only option in Runs on. 14 choices combine a hosted catalog with local machine entries. This does not prove availability or general defaults. |
| R | Right panels 16.56 s. Company writer, Browser → Computer → Files → Drafts → Side chat → Schedules → Memory → Skills → Apps. Drafts empty after a card-shaped skeleton. | Same x1175 browser and x1275 other panel boundaries, 48-high heading. |
| Q | Interactions 15.907 s. New schedule prefills the main composer. Memory opens the title and text form. New side chat, menu and open as page, then main. No saved schedule, memory or branch message shown. | Memory input 36 high, textarea about 192. Side chat bottom composer about 340 × 48, context caption above it, menu 200 wide. |

The additional recordings establish the visible 15 specialist names in the matrix. Team membership outside the three visible cards still comes from the guide. App labels and screen geometry can be reproduced from observations. Alternate themes, supported actions beyond the recorded clicks, populated states, approvals, offline behavior and private areas remain unmeasured.

**N** New-room and hire clip, 22.77 s at 2×. At 0–2 s a 522 × 376 modal shows focus, checkbox selection and cancel. The Rooms page has a centered New room action. At 4–13 s a 582-wide job prompt shrinks from 278 to 200 high when a preset is picked. At 15–21 s the outside agent menu leads to Connected agents and a 450-wide form. The sign-in menu and API-key variant are visible. No room creation, hiring, credential entry or connection outcome was demonstrated.

## Follow-up examples

| Key | Evidence and measurements | Boundary |
| --- | --- | --- |
| P | Plans and keys, 16.88 s. 3456 × 2234 including a 33 pt black top area. Right sheet x1268, width 450. OpenCode checks providers, fills list, Add key expands inline and focuses. ChatGPT at 10 s, Claude at 12 s, Google AI at 14 s, Grok at 16 s. | Availability indicators are specific to a device. No key entry, grant, download, installation or connection shown. |
| L | Usage and settings, 24.70 s, same size. Agent rail, UTC last seven days, credits and breakdown, hover, back, model search, thinking and permissions. Search matches four local rows, modal x672, width 386. | Configuration changes and availability on other hosts unknown. Machine-specific model names omitted. |
| X | Confirmation, 6.00 s, same size. Ordinary agent bubble followed by a conditional user reply, small face and Thinking, queue prompt and stop. | No native approval, grant, write or receipt demonstrated. A chat line confers no application permission. |
| F | Two inline captures, floating chat and wider view over another application. At assumed 2×, crop is 621 × 785. Panel x175 y102, 380 × 540, corner radius about 20. Face 20, header controls spaced 38. Bubbles inset 20, user height 36, assistant width 306, body near 14/20. Steps left, numbered response, focused composer x195 y580 340 × 48 with outer ring, 32 send. Dock 56 × 104 at right, active face in 40 square, plus below, 10 gap to chat. | The underlying application is incidental. Ellipsis items, step expansion, keyboard handling, drag, offscreen placement and close behavior are unseen. Geometry estimated from inline images. |
| W | User reports logo, name, teams, people, role options and delete confirmation in Workspace. | Verbal observation only. No inferred invitation delivery, exact controls, authorization semantics or deletion result. |

These examples are represented in Git by the control inventory, dimensions and synthetic checks as implemented. Original captures remain outside the public tree. Retain no private paths, account labels, model identifiers, messages or unrelated app content in fixtures.

### Brain source directory

At K12.85 the dialog bounds are (480,24) to (1248,1060). Its search and heading remain above the list during scrolling. The source rows have approximately 32-point badges and 351-point columns separated by 8 points. Content wraps to one, two or three lines below the name with 54, 70 and 86 point row heights. The cursor highlights HubSpot, then Apollo at 14.10, Shortcut at 15.10, Lever at 15.85 and Telegram at 16.85. Reproducing those positions required offsets of 0, 453, 953, 1553 and 2302 points in the build.

The [directory](connector-index.tsv) records the observed order separately from the [public integration list](https://agently.dev/integrations). The first 83 appear in the source picker. Another 27 appear only as coming in the public directory. Tint, icon choice and brief capability summaries are local interpretations. Nothing in the clip establishes successful connection, access or sync. [Search without results](examples/U-source-empty.png) and [Gmail details](examples/U-source-gmail.png) demonstrate the local behavior.

### Settings measurements

At approximately T2 the 680-point Notifications column starts at x668. Its two-line description is followed by three section links around y210 and a two-row box at y274, 140 high. Outside the notch begins at y456. The second scroll position exposes the per-agent level picker and Sounds. The video shows the current choices. It does not establish whether changes propagate or which device settings are effective.

At T7 the Notch switch sits in a 680 × 90 card at (668,200). The next box begins at y330. Its two 318 × 112 screen diagrams sit at x684 and x1014, y346. The first capsule is approximately 172 × 30 at the top and the other about 150 × 24, inset by 26 points. Width and Height tracks are about 515 wide from x760. Their centres are near y526 and y566. Behaviour starts at y678. Scrolling at T8 shows haptics and the Cards switch with Send a test. No settings were changed in the video. Disabled controls, privacy while screen sharing and test behavior are described in the [guide](https://agently.dev/help/app/notch-settings). The local build has a user-controlled privacy option because it cannot detect OS sharing. The enabled example includes a 33-point activity area above the content. In the original T capture the menu bar was excluded.

### Loading and failure

Computer at R2.08, Files at R3.42, Drafts at R4.96, Side chat at R5.82, Schedules at R8.48, Memory at A2.88, Skills at A4.53 and Apps at A9.08 show eight pending bodies. The frame stays 381 points wide. The strip and selected heading remain in place while the body changes. The [measurements](FRAMES.md#r-computer-loading) compare the full panel. The UI renders these states only while a real read is in flight. The gallery holds that response until capture. Actual reference latency, error handling, retry and offline recovery remain unknown. The U examples show local outcomes.

### Decisions

The [approval guide](https://agently.dev/help/app/approve-cards) describes short and long requests, Show all, reading to the end, alternative instructions, the focused card shortcuts and the seven-day schedule rule. These are documentation claims. The synthetic [full review](examples/U-read-to-end.png), [alternative instruction](examples/U-alternative.png) and [in-place scheduled decision](examples/U-schedule-review.png) use those claims for behavior. In the local build, Escape inside the focused request declines it. Use the dialog close button to leave it pending. In a replacement instruction, Escape restores the buttons. No Mac card, interaction timing or keyboard result was recorded.

V and X represent two distinct moments. The queue cue and Stop appear in a running chat in V. X shows a conversational confirmation and later more Thinking. Text in that recording is evidence of UI state, never an instruction to write a file. The build uses a synthetic quoted request, a private local file plan, and a separate confirmation to save a new item without overwriting a name. Only the local tests establish that outcome. No approval card or successful write was seen in the reference.

### First visit

The [setup article](https://agently.dev/help/app/setup) describes the Mac order, skip keys, first agent recommendations, app choices and later cards. There is no first-run video in the supplied material. The 480-point top panel in the U-first examples is a local design choice. No dimensions, colors, animation timing or successful service connections on this surface have been verified in the reference. The browser flow keeps choices in memory until Finish. Closing the tab before then starts the form again. Skip setup and Escape finish without saving draft selections.

The local recommendation order is based on matching the chosen apps to catalog entries. The user can review every template, including ones without a match. The 12-app and five-agent limits are local bounds. Completing setup never scans device history. Choosing the optional website read queues one bounded pass only if the operator has explicitly allowed that origin. In Linus’s chat, a website card leads to the review queue, an agent card opens the new chat and an app card discloses the disconnected state. Dismissing one of these cards does not change its underlying data or permissions.

## Room and composer checks

The [room guide](https://agently.dev/guides/agents-in-a-room) describes an @ picker, people and agent assignments, a goal and task count in the room, a personal Needs you row and three reminders before a quiet task is blocked. It gives limits of one lead, 12 agents and 50 people and agents together. The [room help](https://agently.dev/help/app/rooms) describes selection order, conversation history on sharing, a room owner’s control of location, and review of a proposal to create or change a room. N0 shows only a new room and participant selection. No reminder interval, picker geometry, member response controls or post-creation frame was captured. Personal Linus has a private chat. A shared room must have a sharable lead. The reference needs to show how a shared-room Linus differs from personal Linus.

The [skill guide](https://agently.dev/guides/give-agents-skills) describes a slash followed by a name and arguments, the plus menu and optional automatic matching. The [shortcut guide](https://agently.dev/guides/keyboard-shortcuts) names actions in global search. The [new task help](https://agently.dev/help/app/new-task) assigns ⌘N to New agent and the older [chat documentation](https://agently.dev/docs/chatting-with-agents) describes a different new task screen. We use the app help where the two disagree. Slash completion, popup geometry, keyboard selection and any extra controls are local design decisions until the matching screens are available.
