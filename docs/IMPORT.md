# Agent import

The import behavior is based on the public [import guide](https://agently.dev/help/app/import-agent) and [sharing guide](https://agently.dev/help/app/agent-sharing). The native import dialog and resulting records have not been observed. [Review](examples/U-import-review.png), [Hire](examples/U-import-hire.png) and [Summary](examples/U-import-summary.png) are local examples.

## Walkthrough

1. Open Marketplace → Import an agent. Paste instructions or choose a file or folder. Original source files stay in the browser. Avoid selecting anything that contains confidential information. The browser reads text for review.
2. Check the proposed names, instructions, rules, warnings and omissions. Review these lines uses a limited set of text patterns. A conversation-only export will offer a separate local history review.
3. Select extra pages, text skills or schedules individually. Read their contents and check the acknowledgment for each selected item. Leave the boxes clear to exclude them.
4. Choose **Bring it over** or **Bring the team over**. Adjust the form. For a team, also choose a lead and private room name.
5. **Hire** submits the selected data to the local API. Closing before that point creates nothing. Newly imported roles begin private with Ask me first, no tools or app connections and the workspace default model. Optional text skills are off and unassigned. Optional schedules are paused. Pages are private, associated with the new role and excluded from Brain ingestion. There is no code execution.
6. Open the summary from **How it works** to revisit the related records. **Share a copy** offers a six-field JSON download. The export excludes chats, files, schedules, skills, model, identifiers and permission settings. A recipient imports an independent copy. There is no public link service.

## Supported input

| Input | Local behavior |
| --- | --- |
| Pasted instructions, a selected Markdown or text file | Plain UTF-8 content. Simple name and description front matter and Markdown heading fallback. |
| Folder or ZIP | Recognized AGENT, AGENTS, SOUL and SKILL Markdown files, Claude agents directory, Copilot instruction and agent Markdown, agent.json, projects.json and agents.yaml or agents.yml. For one identified owner, supporting Markdown and text in references, documents or knowledge and a MEMORY.md file are optional private pages. |
| Agent JSON | Name, title, face, purpose, instructions, rules. Instructions may also use prompt_template or system_prompt. Missing instructions fall back to purpose for a single agent. Unknown properties, tools and requested providers are excluded. |
| Project array or object with projects | Choose one project with an instructions field or equivalent. Optional short text files from docs or files and optional instruction text from skills. |
| Schedules in JSON | Explicit name, prompt, at (24-hour clock), zone and Daily, Weekdays, Monthly or Hourly frequency. Normal schedule validation also applies. |
| Crew roles | Restricted named mappings with indented role, goal and optional backstory scalar values. No general YAML tags, nested task interpretation, variables or Python support. Up to twelve roles in one private room. |
| Conversation-only export | A separate [history reader](DISCOVERY.md) looks for repeated topics after consent. Only counts and fixed catalog, rule and cadence labels can be saved. |

Use a regular ZIP with no archive comment. Only stored or deflated, non-encrypted, UTF-8 members are supported. Maximum archive size is 50 MB with 20,000 directory entries and a 5 MB directory. Normal selected entries are capped at 200 KB, projects.json at 4 MB, and the browser at 64 entries or 6 MB selected data. The API accepts up to 1.5 MB of reviewed records with up to 15 notes and ten optional schedules per role. Keep instruction and note bodies under 50,000 characters each.

## Boundaries

Names associated with credentials, hidden directories, executable formats and paths outside the selected folder are excluded before normal member decoding. Known secret labels and private key blocks are removed from recognized text. These checks cannot identify every private value or unusual file. Read the entire preview before confirming. No imported instructions authorize operations or override permissions.

The browser tests cover selection, omitted content, no POST before confirmation, cancel, retry, private pages, crew order, schedule pause, a separate export round trip and history routing. Server tests cover whole-transaction rollback, actor visibility, request replay and rejection of unknown operational settings. Only synthetic fixtures are used. Real provider exports and original macOS flows still need comparison.

```sh
python3 -m unittest -v tests.test_agent_imports tests.test_import_ui tests.test_market_ui
```
