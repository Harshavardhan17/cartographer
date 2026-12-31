# Asking a question without being able to call the client

Spec: https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/mrtr

Server-initiated requests were removed in 2026-07-28. A server that needs more
information returns an `InputRequiredResult` and the client retries the original
request with the answers. Only `tools/call`, `resources/read` and `prompts/get` may
answer this way.

## The wire shape, from the spec

Interim result:

    {
      "jsonrpc": "2.0",
      "id": 2,
      "result": {
        "resultType": "input_required",
        "inputRequests": {
          "github_login": {
            "method": "elicitation/create",
            "params": {
              "mode": "form",
              "message": "Please provide your GitHub username",
              "requestedSchema": {
                "type": "object",
                "properties": { "name": { "type": "string" } },
                "required": ["name"]
              }
            }
          }
        },
        "requestState": "eyJsb2NhdGlvbiI6Ik5ldyBZb3JrIn0..."
      }
    }

Retry, with a different JSON-RPC id:

    {
      "jsonrpc": "2.0",
      "id": 3,
      "method": "tools/call",
      "params": {
        "name": "get_weather",
        "arguments": { "location": "New York" },
        "inputResponses": {
          "github_login": { "action": "accept", "content": { "name": "octocat" } }
        },
        "requestState": "eyJsb2NhdGlvbiI6Ik5ldyBZb3JrIn0..."
      }
    }

`action` is one of `accept`, `decline`, `cancel`. Form-mode elicitation MUST NOT be
used for passwords, API keys, tokens or payment credentials; those go through URL mode.

## What cartographer implements, and at which layer

| spec concept | here |
|---|---|
| `inputRequests` | a `tool` result starting `input required:` |
| `inputResponses` | the `commit` argument on the retry |
| `requestState` | the `request_state` argument, sealed by `mrtr.seal` |
| a different JSON-RPC id | two independent `tools/call` requests |

The argument-level version is what the spec describes for stateful tools: a handle is
"an ordinary string in a tool result and an ordinary argument to subsequent tool
calls". Its honest limitation: a tool result can only ask the model to ask the person.
An `elicitation/create` inside `inputRequests` is what makes a client render a form.

Installed SDK, and whether it can return an InputRequiredResult from a tool:

- `mcp` version: 2.4.1
- Input/Elicit names exported from `mcp`: `InputRequiredRoundsExceededError`,
  `UrlElicitationRequiredError`. `InputRequiredResult` is in `mcp_types`.
- A tool can return an `InputRequiredResult`: yes. A separate test tool returned one with an
  `elicitation/create` form. With a scripted answer the round trip completed in process and over
  stdio. The SDK sealed the `requestState` itself and refused an edited one with `-32602`. A client
  with no elicitation support failed with "Elicitation not supported".
- cartographer does not use that yet, so its first `map_repo` result has `resultType: "complete"`
  on the wire: to the protocol it is an ordinary answer that happens to be a question.

## How the state is protected

Required by the spec: treat `requestState` as attacker-controlled, protect its
integrity, reject what fails verification. Recommended: principal, expiry, and an
identifier for the originating request, all inside the protected payload.

| control | here |
|---|---|
| integrity | HMAC-SHA256 over the JSON body, prefixed to it |
| key | a per-process random key; `CARTOGRAPHER_STATE_SECRET` overrides it |
| expiry | `expires`, 300s, inside the signed body |
| originating request | `request`, a SHA-256 of the method plus sorted arguments |
| principal | not applicable: stdio, one local user, no authorization |
| replay | bounded by the TTL and the request digest, not prevented |

Single-use is not enforced. The spec is explicit that these measures bound the replay
window rather than guaranteeing at-most-once, and that a server needing at-most-once
must enforce it server-side. Mapping the same commit twice is idempotent and costs
money, not correctness, so cartographer does not.

## Checked on 31 December 2026

Against click at `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, in process and over stdio. The answers
were scripted and a stand-in replaced the mapper; no model was called.

- `HEAD` and `8.5.0` were accepted, and the map was stamped with the full commit.
- An edited state, a missing state, a different turn budget, `HEAD~1` and an unknown name were each
  refused with a reason.
- A state issued by one server process was refused by the next.

Not covered: the stamp is worked out before the map starts, so a commit made during a map is not
noticed.
