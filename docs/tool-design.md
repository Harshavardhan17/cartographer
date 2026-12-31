# Tool design

The model never sees the code behind a tool. It sees the name, the description and the
parameter schema, on every turn. Those three strings are the interface.

## Rules the toolset follows

1. Every description names the next tool to call. `list_files` points at `outline`,
   `outline` points at `read_symbol`. The workflow is stated, not inferred.
2. A tool that is a last resort is described by when not to use it. `read_file` spends
   its first sentence narrowing itself to files an AST cannot help with.
3. Every description states its limit in the caller's units: 200 paths, 400 lines, one
   definition.
4. Parameter descriptions carry the format, not just the type. `'ClassName.method'` sits
   next to the field it governs.

Error strings follow the same rule: they say what to do next. A wrong symbol name comes
back with the list of names in the file, an oversized symbol comes back with the line to
start reading from.

## Toolsets

`CARTOGRAPHER_TOOLSET` selects one. `dispatch` refuses to execute a tool the selected
toolset does not advertise, so a comparison run cannot leak.

| name | tools | why it exists |
|---|---|---|
| `coarse` | `list_files`, `read_file` | the baseline: whole slices of whole files |
| `symbol` | `list_files`, `outline`, `read_symbol`, `read_file` | the default |
| `search` | the four above, `search_text`, `search_code` | see `docs/retrieval.md` |

## Measured

Same repository, same commit, same sampling config, toolset as the only variable.

| repo | commit | toolset | calls | tokens in | tokens out | map written |
|---|---|---|---|---|---|---|
| click | 8b19813f2bfca99f1018a587a8cf54fc959f2e5d | `coarse` | 15 | 686761 | 5326 | yes |
| click | 8b19813f2bfca99f1018a587a8cf54fc959f2e5d | `symbol` | 18 | 503755 | 10611 | no |

Read the last column first: a cheaper run that wrote no map is not a better run. After that,
the input-token column matters most. Tool results stay in the transcript for the rest of the
run, so a file read on turn two is paid for again on every turn after it.

One run each, both on 31 December 2026, so this is an observation and not a benchmark. The
toolset also bundles new tools with new wording, so it does not say how much each contributed.

- Exploring took 604406 input tokens with `coarse` (14 requests) and 371635 with `symbol` (15).
  The first synthesis request took 82355 and 41930.
- The `symbol` run wrote no map. The synthesis reply hit the 2048-token output cap, and both
  repair requests returned the same 7316 characters. Those two requests cost 90190 input tokens.
- All sixteen key symbols in that cut-off reply are on the cited line. The `coarse` map had
  eleven of thirteen.
- The `symbol` run used all 14 turns and opened or outlined 6 files. The `coarse` run used 13
  turns and opened 19.
- Eight of 50 `read_symbol` calls failed. Seven were `@overload` functions: every definition is
  indexed under one name, so the error offers the same name several times. Not fixed yet.
- Three claims were wrong. `CliRunner.invoke` does not pass `standalone_mode=False`; the run had
  only seen it in an outline. `src/click/__init__.py` does not re-export the testing utilities.
  The explorer's notes cite `cmd.make_context` at `core.py:1930`, which is another function.
