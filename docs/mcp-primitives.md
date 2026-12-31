# Primitives, and who controls them

| primitive | controlled by | initiated when |
|---|---|---|
| Prompts | the user | a person picks it out of a menu |
| Resources | the application | the client decides this context is worth attaching |
| Tools | the model | the model decides mid-turn that it needs something |

A server that offers only tools leaves everything to the model: it has to think of asking.

## What cartographer exposes, and why each one is where it is

| capability | primitive | why |
|---|---|---|
| `list_repo_files` | tool | the model narrows a glob mid-turn |
| `outline_python_file` | tool | chosen per file, after a listing |
| `read_python_symbol` | tool | chosen per symbol, after an outline |
| `read_repo_file` | tool | the escape hatch for anything an AST cannot read |
| `cartographer://index` | resource | the client should attach this before the model speaks |
| `cartographer://outline` | resource | the whole repository's shape; an application decision, not a guess |
| `repo://{path}` | template | one file, verbatim; one address pattern rather than a list entry per file |
| `explain_symbol` | prompt | a person asks for this on purpose |

The file resource returns the bytes. The file tool returns a view of them, shaped for a model
that has to cite line numbers. `repo://{path}` and `read_repo_file` read the same file
and that is the difference between them.

## Constraints that shaped this

- List results MUST NOT vary per connection. A resource per file would still be allowed, because
  this process serves one repository, but the list would grow with it. Single files are a
  template; the listed resources are two fixed views.
- Every refusal goes through `attempt`. A tool refusal is a result with `isError: true` and a
  message to act on. A resource that does not exist is the protocol error `-32602`.
- There is no session, so a resource read carries a URI and nothing else. The
  repository root is process state, set before startup.
- `cartographer://index` and `cartographer://outline` are both bounded, at
  `MAX_INDEXED` and `MAX_OUTLINED`, because the reader pays for all of it.
  `repo://{path}` refuses files over 400,000 bytes, and the kinds of file `docs/security.md` lists.
  The index lists only files that open: 130 for click, where the count below was 142.

## Observed with the installed SDK

`mcp` 2.4.1, 31 December 2026, serving click at 8b19813f2bfca99f1018a587a8cf54fc959f2e5d, read
with this repo's own client. No model was called.

- `list_resource_templates` returned a `ListResourceTemplatesResult`, items under
  `resource_templates`.
- `repo://README.md` resolved: yes.
- `repo://src/click/core.py` resolved: no, "Unknown resource". A plain `{path}` does not match a
  raw slash.
- `repo://src%2Fclick%2Fcore.py` resolved: yes. `cartographer://index` lists addresses in this
  form, and all 142 of them opened.
- `repo://nope.md`, and escaped paths outside the root, returned `-32602`.
- `cartographer://outline`: 1595 lines, 75595 characters, 75 files. Four of click's 79 Python
  files define nothing and are left out.
- `repo://src%2Fclick%2Fcore.py` alone is 147844 characters.
- Read results carried `ttlMs: 0` and `cacheScope: private`, the SDK's defaults.
