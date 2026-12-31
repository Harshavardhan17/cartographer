# Trust boundaries

Published guidance:
https://modelcontextprotocol.io/specification/2026-07-28/basic/security_best_practices
https://modelcontextprotocol.io/specification/2026-07-28/server/tools

## What the guidance covers, and what it does not

Sections that bear on this server:

| section | subject | applies here as |
|---|---|---|
| Confused Deputy Problem | OAuth proxy servers, static client ids, DCR, consent cookies | not directly: no proxy, no OAuth. The pattern is the model |
| State Handle Hijacking | server-minted handles arriving as tool arguments | `request_state`, signed and expiring |
| Local MCP Server Compromise | a stdio server on a developer's machine | the client SHOULD sandbox us; we also sandbox ourselves |
| Tools, Security Considerations | validate inputs, access controls, rate limit, sanitize outputs | the root allowlist, the suffix rule, the byte cap |

Neither page has a section on prompt injection. The MCP project's local server guide names it,
and tool poisoning, as threats, and its main answer is isolation:
https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/local-server-security
The fence described below is this project's own design decision. Do not read it as an
implementation of a published control.

The confused deputy as used here is Norm Hardy's, from 1988: a program with authority that uses
it on a file named by someone else. https://doi.org/10.1145/54289.871709

## The three controls

### 1. Roots come from the launcher, not the caller

`map_repo` takes a path, and that path may be chosen by a model. `CARTOGRAPHER_ROOT` is set
by whoever started the process. Only the second one may widen the boundary; the first is
checked against it.

- allowed = the serving root, plus anything in `CARTOGRAPHER_ALLOWED_ROOTS`
  (`os.pathsep`-separated)
- compared after `expanduser().resolve()`, using `parents`, never a string prefix
- checked before asking whether the folder exists, so a refusal does not reveal that
- compared with the root the process started with, not the one being mapped at the moment

### 2. Only some shapes of file are openable

Enforced in `tools.resolve`, so every tool that opens a file, and the `repo://{path}`
resource, inherit it. `cartographer://index` lists only files that pass. Listing is not
covered: `list_files` (the `list_repo_files` tool) never opens a file, so it still prints
names such as `.env`. A name is not content; this rule guards content.

| rule | why |
|---|---|
| no dot-prefixed path component | `.git/config`, `.env`, `.env.local`, `.ssh` |
| suffix in `READABLE_SUFFIXES`, or a name in `READABLE_NAMES` | an allowlist you can read in one screen beats a denylist of names an attacker picks |
| `MAX_BYTES` on `st_size` | `read_file` caps output at 400 lines but reads the whole file first |

Order: boundary, then existence, then shape, all on the resolved path. A link named `notes.md`
that points at `.env` is refused as `.env`. A symlink named `notes.md` pointing outside
the repository has to be refused by the boundary rule before the suffix rule sees a
friendly name.

Known gap: the rules look at names, not contents. `.json` and `.yaml` are allowed, so a file such
as `credentials.json` in an allowed repository is readable, and would be sent to the model
provider if the agent read it. The root allowlist is what bounds that.

Known cost: CI workflows in `.github/` are not readable either.

### 3. Repository text is fenced when it enters a prompt

On the wire, a tool result arrives in a message whose `role` is `tool`. That role is the
channel marker. `mapper.evidence` flattens the transcript into one string for the
synthesis call and destroys the roles, so the boundary is re-established in text:

- one marker per run, `UNTRUSTED-` plus `secrets.token_hex(8)`
- stated once in a preamble, wrapped around every tool result
- a fixed delimiter would be one a committed file could contain

This is mitigation, not a fix. It restores information the flattening step threw away. It was
checked on the prompt text only: no run has tested how a model reacts to it.

## Not done

- The process runs with the developer's full privileges. Real isolation is a container or
  a chroot, which the published guidance names as the client's job and which this server
  does not do to itself.
- No authorization: stdio, one local user. `permitted_root` is a filesystem boundary, not
  an identity check.
- The explorer's own tool messages are not fenced; the `tool` role carries that.
- The explorer's conclusion is not fenced either, although it was written by a model that read
  untrusted text.
- If `CARTOGRAPHER_ROOT` is not set, the serving root is the folder the server was started in.
  An editor may start it anywhere, so always set it.
- Nothing rate-limits calls. The byte cap bounds one call, not a thousand.
- File names are not hidden. Listings show every name under the root, including ones
  the reader refuses to open.

## Checked on 31 December 2026

With the real server over stdio, on a throwaway repository holding fake secrets. No model was called.

- The served folder was accepted. Its neighbour, the folder above it, an absent folder and a name
  sharing its prefix were refused with the same wording.
- `.env`, `.git/config`, a link named `notes.md` pointing at `.env`, a link leading outside, and
  `key.pem` were refused. `credentials.json` was readable: that is the known gap above.

## Text that comes back later

Memory gives repository text a second way into a prompt, in a later scan. It passes the same root and file checks, and comes
back inside a fence. See `docs/memory.md`.

Search results are the same kind of text. `search_text` and `search_code` look only at files that `read_file` may open, and
fence what they find. See `docs/retrieval.md`.

With `--by-folder` each agent can open only its own files. This is one more check after the others, and it opens nothing that
was closed before. See `docs/parallelism.md`.

Traces keep file names, sizes and tokens, and no content. Error messages are left out, because they can quote a file or a map. See
`docs/tracing.md`.

## It does not write into the repository

Maps and saved scans stay outside the repository that is read, unless a person asks for something else. See `docs/boundary.md`.
