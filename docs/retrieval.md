# Search

The agent has two ways to search a repository. Both are tools, so it decides when to use them. They are only offered with

    export CARTOGRAPHER_TOOLSET=search

| | `search_text` | `search_code` |
|---|---|---|
| Answers | where is this exact text | what does something like this |
| Use it when | you know a name or a phrase | you do not know the name |
| Looks at | every line of every file it may open | the name, signature and docstring of each Python function, class and method |
| Returns | up to 50 lines, and how many there are | the 8 closest symbols, always |
| Can say "nothing" | yes | no: there is always a closest one |
| Needs | nothing | an embedding model on disk |

A symbol that was only seen in a search does not count as read. If the map names it, the scan goes back and opens it.

## What is embedded

One entry for each function, class and method, with its path, name, signature and docstring. The code inside is left out.
If a name is defined more than once, the last one is used, because `@overload` stubs come first. At click `8.5.0` that is
1,281 entries from 79 files. 576 of them are in `src`.

The vectors are compared one by one in plain Python. There are too few to need a vector database.

## When an entry is out of date

Every search starts by hashing the files. An entry is used only if its file has the same content as when it was embedded,
by the same rule as the notes in `docs/memory.md`, and if it was embedded by the same model. Changed files are embedded
again, and files that are gone are dropped.

## Files and hostile text

Both searches read only what `read_file` may read. What they find comes back inside the fence, because file names, symbol
names and matching lines are text from outside. See `docs/security.md`.

The index is `.cartographer/index.sqlite`, in the same private folder as the saved scans. It holds paths, names, line
ranges and vectors, and no source text. Delete it with `rm .cartographer/index.sqlite`. The next search builds it again.

## The model

`minishlab/potion-base-8M`, MIT licence, at one fixed revision. It is a table with a vector for each piece of a word, so it
runs without a GPU and without a server. cartographer never downloads it. It loads three files from a folder, and only if
their hashes are the pinned ones. `CARTOGRAPHER_EMBEDDER` names another folder. Without the model, `search_code` returns
an error that points to `search_text`.

<!-- PENDING-RUN: the commands below were written from the published source of model2vec 0.13.0 and have not been run. -->

    uv add "model2vec==0.13.0"

    FOLDER=.cartographer/potion-base-8M
    FROM=https://huggingface.co/minishlab/potion-base-8M/resolve/bf8b056651a2c21b8d2565580b8569da283cab23
    mkdir -p -m 700 .cartographer
    mkdir -p "$FOLDER"
    for f in model.safetensors tokenizer.json config.json; do curl -fL "$FROM/$f" -o "$FOLDER/$f"; done

    shasum -a 256 "$FOLDER/model.safetensors"
    git hash-object "$FOLDER/tokenizer.json" "$FOLDER/config.json"

The first line must print `f65d0f325faadc1e121c319e2faa41170d3fa07d8c89abd48ca5358d9a223de2`. The others must print
`3e511f68ccf95c33b9ffd214a94c6d25bdb3034f` and `7df26884a1aaaefbd7a30b37c32a25477cfb4c0e`.

- The three files are 30.9 MB. `model2vec` and the packages it brings are 23.8 MB on macOS arm64 with Python 3.15.
- `StaticModel.from_pretrained("minishlab/potion-base-8M")` fetches only these three files and `README.md`. The repository
  also has an ONNX file of 30.2 MB, which it leaves out.
- That call has no argument for a revision, and by default it asks the hub again every time. If a local folder does not
  exist, it treats the path as a name on the hub. So the files are checked first, and the hub is switched off.
- If you already have these files, for example in the cache of the hub, set `CARTOGRAPHER_EMBEDDER` to that folder.

## A fixed list of questions

`evals/search-click.json` has 12 questions about click `8.5.0`. The right answers come from the source. For the questions
about names they come from the syntax tree. The list was finished before any search was scored.

- Eight describe what code does, without its name. One right symbol is enough. For the text search, one word was taken from
  each question. Another word could do better or worse.
- Four are about a known name. All right symbols are needed.

    uv run python -m cartographer.search_check text evals/search-click.json "$CARTOGRAPHER_TARGET"

    meaning
      right named first  question
      1/1       3     3  ask the user a question and wait for the answer
      0/1       1     -  show how far a long loop has got
      0/1       2     -  break long help text into lines that fit the terminal
      0/1      11     -  check that a number is between a smallest and a largest value
      0/1       9     -  suggest similar names when the user mistypes an option
      3/1      10     4  let the user write text in their own editor and get it back
      0/1       2     -  hide what is typed when asking for a secret
      0/1       3     -  remove colors from output that does not go to a terminal
    solved 2 of 8

    name
      right named first  question
     17/17     27     1  which functions in src call echo
      1/1       1     1  where in src is UsageError raised
      3/3       4     2  which functions in src call make_context
      8/13     20     2  which functions in src use environment variables through environ
    solved 3 of 4

"Named" is how many different symbols the reply mentions. In the last question the reply was cut at 50 lines: `environ` is
also the start of `environment`.

Every call of `echo` in `src` is on a line with `echo(`. There are 25 such calls, and the text is on 43 lines. Of the
other 18, six are examples in docstrings, four are definitions, and eight use `_echo` or `_pause_echo`.

<!-- PENDING-RUN: the same table for `search_check meaning`. Report both tables whatever they show. -->

## A real scan

<!-- PENDING-RUN: one scan with CARTOGRAPHER_TOOLSET=search, planned in maps/day-23/run.py.
If the agent uses the tools: how often, for what, and what it opened next.
If it does not: "The agent had both tools and never used one of them / either of them." Then say so in the post too.
Compare with Day 22's scan without memory: same commit, model id, turns, reply cap and passes. Different: two more tools in every
request, and code changed in between. One run each. -->
