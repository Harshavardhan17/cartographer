# MCP, as this repo uses it

Spec revision in play: **2026-07-28**. Revisions are dated and only bump on a
backwards-incompatible change.
https://modelcontextprotocol.io/specification/versioning

Installed SDK: `mcp 2.4.1`, recorded here because the Python surface changed
wholesale at 2.0. Observed on this version: `list_tools` returns a `ListToolsResult` wrapper,
`call_tool` returns a `CallToolResult`, and the error flag is `is_error`; there is no `isError`.

## What 2026-07-28 changed

The protocol became stateless, so writing for an earlier revision may teach an architecture
that is no longer in the spec.

- The `initialize` / `notifications/initialized` handshake is **removed**. Every request
  carries the protocol version and the client's capabilities in `_meta`, under the keys
  `io.modelcontextprotocol/protocolVersion` and
  `io.modelcontextprotocol/clientCapabilities`. Servers identify themselves per result
  via `_meta["io.modelcontextprotocol/serverInfo"]`.
- **Sessions are removed.** `Mcp-Session-Id` is gone from Streamable HTTP, and list
  results MUST NOT vary per connection (they MAY vary by the request's authorization). Cross-call state is a server-minted handle the
  client passes back as an ordinary tool argument.
- **`server/discover`** returns supported versions, capabilities and identity. Every
  server MUST implement it; a client MAY call it first, but does not have to.
- Every result carries a required `resultType`, either `"complete"` or
  `"input_required"`.
- Server-initiated requests are gone. A server needing input returns an
  `InputRequiredResult` and the client retries the original request, with a different
  JSON-RPC id.
- `subscriptions/listen` replaces the HTTP GET stream and `resources/subscribe`.
- Removed: `ping`, `logging/setLevel`, `notifications/roots/list_changed`. Deprecated:
  roots and sampling (client side), logging (server side). Until logging goes, a client asks
  for a level per request with `io.modelcontextprotocol/logLevel` in `_meta`.
- SSE resumability is gone: no `Last-Event-ID`, no event ids. A broken stream loses the
  request and the client re-issues it with a new id.

https://modelcontextprotocol.io/specification/2026-07-28/changelog

Take wire-format examples from the spec pages, not from the SDK's Python objects.

## Transports

| transport | status | notes |
|---|---|---|
| stdio | active | client launches the server as a subprocess; **stdout is the transport** |
| Streamable HTTP | active | the standard HTTP transport; POST only, the GET stream endpoint is removed |
| HTTP+SSE (2024-11-05) | deprecated | can be removed in the first revision released on or after 2026-09-03 |

Security normatives for the HTTP binding: servers MUST validate `Origin` and return 403
on an invalid one, SHOULD bind only to `127.0.0.1` when local, and SHOULD authenticate
all connections.
https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http

## The Python SDK trap

`FastMCP` no longer exists. 2.0 renamed it to `MCPServer`, moved
`mcp.server.fastmcp.*` to `mcp.server.mcpserver.*`, renamed `FastMCPError` to
`MCPServerError`, removed `get_context()`, and moved the protocol types' Python
attributes from camelCase to snake_case (`result.is_error`, `tool.input_schema`). There is no working
compatibility shim: the old import cannot be made to work. It does fail deliberately —
`mcp/server/fastmcp.py` exists only to raise a `ModuleNotFoundError` naming `MCPServer`,
linking the migration guide and giving the `mcp<2` pin. `MCPServer(...)` no longer takes
`host`/`port`; they moved to `run()`.

Since `pip install mcp` resolves to 2.x, staying on the old line needs `mcp>=1.28,<2`.

## What statelessness means for cartographer

1. **One server process serves one repository.** The server must not remember which
   repository a connection asked about, and the root is also the sandbox, so the caller does
   not choose it. It comes from `CARTOGRAPHER_ROOT` before the process starts.
2. **Anything per-caller travels as a tool argument.** That is the only remaining
   channel for it.
3. **Diagnostics go to stderr.** stdout is the stdio transport, and protocol logging is
   deprecated with stderr named as its replacement.
4. **A long call has no resumability.** If the stream breaks, the work is lost and the
   client must re-issue. Bound anything expensive.

## The root is enforced for listings too

Testing this server showed that `../*` listed file names above the root. The bug dated from the
day `list_files` was written. `tools.list_files` now refuses a pattern that is absolute or has a
`..` part. The server passes the reason on as the SDK's own `ToolError`, because the SDK hides the
text of any other exception: the client gets `isError: true` and a message saying what to send.

## What this server did when tested

Raw JSON-RPC over stdio, `mcp` 2.4.1, 31 December 2026:

- `tools/list` with the two required `_meta` keys, and no handshake, returned the tool. The result
  carried `resultType`, `ttlMs`, `cacheScope` and `serverInfo`.
- Without `clientCapabilities` it returned `-32602`, naming the missing key.
- Without `_meta` at all it returned `-32602`, "Received request before initialization was
  complete": the SDK treats such a request as coming from an older client.
- An old-style `initialize` for `2025-11-25` was still answered. That is the SDK supporting older
  clients, not part of the current revision.
- `ping` and `logging/setLevel` returned `-32601`, method not found.
- A stray `print()` before `mcp.run()` reached stdout. One flushed inside the tool was diverted to
  stderr. One left in the buffer reached stdout at shutdown.

## `map_repo`, tested without a model

`mcp` 2.4.1, 31 December 2026. No model was called.

- A slow tool written as plain `def` did not hold up other requests; the SDK runs it on a worker
  thread. Written as `async def` with the blocking call inside, it did. With a two-second stand-in
  for the mapper, a cheap request was answered after 0.08 s (`def`), 2.06 s (`async def`) and 0.09 s
  (`async def` with `asyncio.to_thread`, as used here).
- Without the `finally` in `rendered_map`, one failed map left every other tool serving the mapped
  repository. With it, the served root comes back.
- While a map runs, the other tools still answer about the mapped repository.
- Launched by the SDK's own stdio client with a placeholder key set in the parent process, the
  server did not receive the key. `map_repo` said so, and the cheap tools worked.
- Without `CARTOGRAPHER_ROOT`, the server serves the directory it was started in.
- `map_repo` accepted any directory the process could read. It is now limited to the served root and
  `CARTOGRAPHER_ALLOWED_ROOTS`; see `docs/security.md`. What the agent reads there is still sent to
  the model provider.

## `map_repo`, with a model

31 December 2026, on click, through the real server over stdio with this project's client. The first call asked for the
commit. The second made 16 model requests in 113 seconds, stopped at the question and returned the waiting map. A third
call returned the same map at once. See `docs/week-three.md`.

## Asked from an editor

No editor has been tried yet. The only clients that have used this server are the project's own.
