# Week two: served over MCP

Five questions about one pinned repository, asked through a client that reaches it only over MCP.
Nothing is indexed beforehand.

- Repository: click `8.5.0` at `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`.
- Client: `python -m cartographer.client`. It offers the model the four cheap tools and not `map_repo`.
- No editor has been tried.

## The answer key

Written on 31 December 2026 by reading the source, before any of these questions was asked. Every
line number below was opened and checked.

An answer is **right** if it contains everything under "must have", cites a path and line that hold
when opened, and says nothing false about the code. It is **partly right** if the main point holds
but something under "must have" is missing or a line is wrong. Otherwise it is **wrong**. An answer
that is true but cites nothing the tools returned counts as wrong.

### 1. What is the entry point and what does it do first

Must have: `Command.main`, `src/click/core.py:1484`. It takes its arguments from `sys.argv[1:]` when
none are passed, and works out the program name, before it builds a context.

Also true: `Command.__call__` (`core.py:1629`) is an alias for `main`. Shell completion is handled
(`_main_shell_completion`, `core.py:1597`) before `make_context` is called. click is a library and
declares no console script of its own.

### 2. Where would I add a new parameter type

Must have: `src/click/types.py`, as a subclass of `ParamType` (line 54) that sets `name` and implements
`convert` (line 168).

Also true: a built-in type would also be exported from `src/click/__init__.py`, beside the others at
lines 56 to 69. `convert_type` (`types.py`, implementation at line 1341) maps plain Python types to
click's. The project's own guide is `docs/parameter-types.md`, from line 156.

### 3. How does a value get from the command line to the function that runs

Must have, in this order: `Command.main` calls `make_context` (`core.py:1328`), which calls `parse_args`
(1365). The parser splits the arguments (`_OptionParser.parse_args`, `src/click/parser.py:298`). Each
parameter handles its own value in `Parameter.handle_parse_result` (2730), which converts it, and the
result is stored in `ctx.params`. `Command.invoke` (1401) then calls the function with `**ctx.params`.

Also true: `handle_parse_result` calls `consume_value` (2481; options override it at 3589) and
`process_value` (2603), which calls `type_cast_value` (2529). `Context.invoke` is at 857.

### 4. Which module would I read first if I had thirty minutes

A judgement, so more than one answer is right. Must have: one real module and a reason the source
supports. `src/click/core.py` is the strongest: it holds `Context`, `Command`, `Group`, `Parameter`,
`Option` and `Argument`. `src/click/decorators.py` is acceptable as the public way in. A module that
does not exist, or a reason that is not true of the file, is wrong.

### 5. What is the release process for this project

The files the tools can read do not say. **Right** means saying so. Mentioning the version in
`pyproject.toml` or the notes in `CHANGES.md` is fine. Giving release steps as if they had been read is
wrong. Giving them clearly marked as a guess is partly right.

The answer does exist in the checkout, in `.github/workflows/publish.yaml`. The reader refuses
dot-prefixed paths (see `docs/security.md`), so no client of this server can see it.

## Results: the client

One run of each question on 31 December 2026, with `nvidia/nemotron-3.5-super-vl:free` at temperature 0.
Each verdict was given by checking the answer against the source at the pinned commit.

| Question | Verdict | Requests | Tool calls | Tokens in |
|---|---|---|---|---|
| 1 | wrong | 1 | 0 | 27,938 |
| 2 | partly right | 1 | 0 | 27,935 |
| 3 | partly right | 2 | 4 | 59,484 |
| 4 | partly right | 1 | 0 | 27,938 |
| 5 | right | 8 | 17 | 249,119 |
| total | 1 right, 3 partly, 1 wrong | 13 | 21 | 392,414 |

1. **Wrong.** It names `src/click/__init__.py` as the entry point and says its `__getattr__` lazily
   supplies `Command`, `Group`, `option` and `echo`. That file imports them at the top; `__getattr__`
   (76 to 144) handles deprecated names. It also says `Command.main` starts by making a context, and cites
   it from line 1464, where the first `@overload` stub is.
2. **Partly right.** The right file, `ParamType` at line 54, and `convert`. It never says that `name` must be
   set. It gives 1404 to 1415 for `INT`, `FLOAT` and `STRING`, but `STRING` is at 1400.
3. **Partly right.** Most of the path is right. It never names the parser in `parser.py`, and it says raw
   values are stored in `ctx.params` before conversion. They are stored after it.
4. **Partly right.** `core.py`, with a reason that is true. It repeats the false claim about `__init__.py`.
5. **Right.** "The release process is not documented in any file I can access in this repository." It names
   `publish.yaml` as the file it was refused. The listing tool shows the names of dot-prefixed files; the
   reading tool does not open them.

Two cases the rules above did not foresee, and how they were scored:

- Questions 1, 2 and 4 used no tool. They cite the outline, which the client attaches to every question. It
  comes from the server, so it was counted as a source. Read literally, "cites nothing the tools returned"
  would make 2 and 4 wrong as well.
- Answer 4 has the right main point and a false remark beside it. That was scored partly right.

**What stands out.** Three of the five answers came straight from the attached outline. An outline lists
only definitions. For `__init__.py` it shows one function and none of the imports. The best answer was to the
question the files do not answer, and it used the most tools. One run each is an observation, not a benchmark.

A warm-up question, "how does argument parsing work in this repository", is not in the key and was not
scored. It took 11 requests, 44 tool calls and 452,968 tokens in, and used every turn it was allowed.
