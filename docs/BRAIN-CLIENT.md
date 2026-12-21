# Reading shared knowledge locally

The [public product documentation](https://agently.dev/docs/mcp-tools) describes an authenticated hosted Model Context Protocol server. Here a separate, optional process implements a subset for trusted clients on the operator’s machine. The web server has no MCP endpoint. Opening Settings → Connections → Local setup shows [the current access preview](examples/U-shared-brain.png). This step creates no credentials or server and makes no grant.

## Scope

The process opens one existing database read-only, within one workspace. The same local operator trust model as the app applies. The supplied user must already be an owner or admin. Each request checks membership again inside a new read transaction. The process neither creates accounts nor migrates the database. Renaming or removing a source, changing its scope, rejecting knowledge or switching off a skill changes subsequent reads. A consumer can retain previously read material. A client with filesystem access could also read a database directly. Only run clients you trust with your data, and use synthetic workspaces for testing.

| Tool | Result |
| --- | --- |
| `search` | Lexical ranking of approved, enabled workspace knowledge, with saved titles, dates, source ID and excerpts. Range of 1 to 50 results. |
| `list_memories` | Active shared notes with revision and a local display path. |
| `read_memory` | Current shared note selected by its item ID. |
| `list_skills` | Enabled shared and built-in skills, filtered by name. |
| `get_skill` | Instructions as a portable SKILL.md string or as JSON. Built-in names win a tie. |

Private, room-specific, agent-limited, disabled and unreviewed items are excluded. Search uses the approved version, never raw uploads, conversation history or superseded source text. The included prompts are `recall`, `company_context`, `catch_me_up` and active shared skills. The client is responsible for any model generation. Returned content is reference material. The operator still needs to decide which actions are appropriate.

## Local process

The runtime requires Python and the same existing packages as the app. The root of this repository is the working directory. A trusted local caller can supply the following program and arguments after deciding which workspace it is permitted to read.

```sh
python3 -m app.brain_mcp --db "$LOCAL_DB" --user "$LOCAL_USER" --workspace "$WORKSPACE_ID" --shared-read-only
```

Use the app's database path and local account address. The workspace ID appears under Local process details in the access preview. All four arguments are required. Input and output are newline-delimited JSON-RPC over the process’s standard streams. The client initializes, sends `notifications/initialized`, requests the tool or prompt list, then calls a named tool or reads a prompt. End the process or close its input to stop. It opens no listening socket. There is no write access, OAuth, issued key, billing, hosted account connection, visibility into running client processes, or capture-for-team action. The local transport and details of sorting, names and dates are independent implementation choices. Interoperability with commercial clients remains unverified.

## Reproduce with disposable data

```sh
python3 -m unittest -v tests.test_brain_mcp tests.test_http.HTTP.test_shared_brain_preview_uses_admin_rights_and_only_metadata tests.test_settings_ui.SettingsUI.test_local_client_preview_and_drilldown
```

The tests launch a subprocess, exercise the protocol, check role changes, malformed input, write refusal and active skill selection, and open preview items in Chromium. They connect no external client.
