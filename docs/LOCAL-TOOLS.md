# Using a local read tool

T13 shows the Connections landing page and describes a distinction between private, interactive local calls and shared or scheduled work. The [custom MCP guide](https://agently.dev/guides/add-a-custom-mcp-server) describes a broader service with remote URLs, authentication and tools that can write. Only the landing page is a measured visual reference. Screens with a working connection in the [gallery](EXAMPLES.md) use a disposable directory that handles real protocol calls on loopback.

## Operator setup

With no arguments, the app contacts no tool service. The connection dialog explains this state. A trusted operator who has chosen a compatible existing service can start the app with `python3 -m app --tool-url "$LOCAL_SERVICE"`. Repeat the option to allow another exact endpoint. A service URL has the form `http://127.0.0.1:PORT/mcp`, with an unprivileged port and a simple path. The option enables requests to that particular URL for that process's local identity. No discovery or call runs merely because the app starts.

Use only a service you know can safely handle your requests. A server describes its own behavior. The client cannot guarantee what a server does with its inputs or ensure it actually restricts itself to reads. Avoid credentials, private content, and services that perform side effects. The app has no OAuth, keys, remote server mode, automatic authorization or stored service sessions. The app's optional [read-only Brain process](BRAIN-CLIENT.md) serves the opposite direction.

1. Open Settings → Connections → Connect. Give the service a name, its exact allowed URL and choose No sign-in. Connection fetches a list of tools.
2. Inspect the service, enable a supported tool with its switch, and open a private chat with an agent you own. The agent must be set to Ask me first or Just do it.
3. Open Apps, select the tool, fill its fields and choose Review in chat. This creates a waiting job. Inspect the URL, tool name and full arguments. No declines the request. Allow once authorizes that one call. A long request must be opened in full and scrolled through. Typed replies, agents, other people and schedules cannot approve it.
4. Inspect the response and receipt in the conversation. The returned text stays in local conversation storage. It is excluded from model history and handoffs. The original request and result can still appear in personal search, your export and a private thread.
5. Refresh the tools after a service changes. A failed refresh disables all choices. A changed, new or previously failed tool needs an explicit selection. Changing the list, switching a tool or disconnecting cancels outstanding reviews and local runs for that service. Disconnect leaves completed chat receipts intact.

## Data and recovery

The app issues `initialize`, `notifications/initialized` and `tools/list`. Approved jobs discover the list again, recheck membership, permissions, enabled state, job claim and descriptor, then issue one `tools/call`. The protocol carries only public client information, discovery metadata, the tool name and explicitly reviewed fields. The app supplies no conversation, identity, file or Brain context. It accepts text-only output as inert content. Responses must be stateless JSON. HTTP streaming, remote references, attachments, implicit cookies and redirects are unsupported.

Tools must claim read-only behavior and explicitly rule out open-world access. Destructive, undescribed and incompatible tools stay disabled. Supported inputs are flat strings, booleans and finite numbers with simple bounds, required fields and choices. Limits include 18 inputs, 16,000 rendered argument characters, 64 tools, four listing pages, 512 KB per JSON response and 50,000 output characters.

A queued approval is durable. A stored dispatch claim without a live worker fails on restart and is never automatically replayed. Stopping or disconnecting cannot undo a request that reached the server. A late reply is discarded. Retry of an unsuccessful attempt returns to review. If the connection changed, start a new review. With multiple processes sharing the same database, the worker must have the same operator and endpoint configuration as the requesting process or the request fails closed.

## Checks

```sh
python3 -m unittest -v tests.test_local_tools tests.test_local_tools_ui
python3 -m tools.gallery local_tools
```

These commands use a temporary database and the [test directory](../tests/local_tools.py). They require no external service. The album deliberately includes the random port of that short-lived fixture. It cannot be used to reach a running account. Real third-party server interoperability, native prompt appearance, authentication and remote failure behavior remain unverified.
