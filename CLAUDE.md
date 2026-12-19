# Working guidelines for Claude

How to work in this repository. Read this before making changes. See
[docs/CONCEPT.md](docs/CONCEPT.md) for what the project is and does, and
[docs/concept/](docs/concept/) for each topic.

## Golden rules

1. **Nothing is enabled by default.** This server talks to a live accounting
   system holding real business records. The `tools.json` policy file is the
   only thing that decides which tools exist, a tool it does not name is off,
   and an installation without the file offers none at all. Nothing may weaken
   that: no tool may register itself past the file, and no default may stand
   in for a decision nobody made. **One exception, and only one:**
   `server_status`, which reads no record and writes nothing, is offered
   whatever the file says, so a model can still say why nothing else is
   there. See docs/concept/permissions.md section 9.2. Never call a write
   tool against an account that has not been explicitly confirmed as a test
   account — call `get_profile` first and check the organization.
2. **Virtual environment only.** Never the global Python or pip. A
   `uv`-created `.venv` counts, so `uv run ...` satisfies this rule. Without
   uv, invoke the project interpreter directly:
   - `.\.venv\Scripts\python.exe ...` (PowerShell)
   - `.venv/Scripts/python.exe ...` (Bash on Windows)
3. **English in the repo.** All code, comments, docstrings and documentation
   are English. Conversation with the user may be German. **One exception,
   and only one:** the text a person reads on screen in `configui/` is
   German, because that interface has exactly one audience and Lexware Office
   is sold for German companies only. Code, comments and docstrings there are
   English like everywhere else, and a message raised outside `configui/` is
   quoted into the page rather than translated — a German paraphrase would be
   a second copy of a rule that lives in the code.
4. **stdio is sacred.** stdout carries the MCP JSON-RPC stream. Never
   `print()` to stdout from server or library code, log to **stderr** only.
5. **One rate limiter.** Every request to Lexware passes the single
   `ratelimit.TokenBucket` that `api/connection.py` owns — retries and pagination
   follow-ups included. The upstream limit is global across all endpoints, so a
   second bucket anywhere is a bug. See docs/concept/client.md section 10.1.
   A file an upload fetches from a URL comes from another server and takes
   no token, see docs/concept/configuration.md section 7.2. **A throwaway
   probe script is not an exception**: build a `LexwareClient` rather than a
   bare `httpx.AsyncClient`, or the third request comes back 429 and the
   account has been told this key misbehaves.
6. **Secrets never travel.** The API key is never logged, never returned in a
   tool result, and redacted from error text. No real key, tenant ID,
   organization ID, voucher ID or customer record in any versioned file.
   **Nor does a filesystem path of this machine.** Anything handed to the
   client ends up in a model's context: a path carries a user name and a
   directory layout, and the caller cannot act on it anyway. Say what to set
   or which command to run, and let stderr name the file for the person
   sitting at the machine. The one exception is a path the caller supplied
   or asked for, such as a download's destination.
7. **The repo stands on its own.** State a convention as this project's
   decision. Do not reference the author's other repositories, local
   filesystem paths, or email addresses in versioned files.

## Environment

- Windows, PowerShell or Bash. Python 3.11-3.15.
- Set up: `uv sync --extra dev`. Without uv: `py -m venv .venv` then
  `.\.venv\Scripts\python.exe -m pip install -e ".[dev]"`.
- Run the server (stdio): `uv run benethos-lexware-office-mcp`, or
  `.\.venv\Scripts\python.exe -m benethos_lexware_office_mcp`.
- `LXO_MCP_API_KEY` must be set for anything that talks to the API. The test
  suite does not need it.

## Project layout

The structure, see docs/ARCHITECTURE.md for the full table.

```
src/benethos_lexware_office_mcp/
  server.py       # PolicyServer (an MCPServer that lists what the policy allows)
  cli.py          # the console script: arguments, --tools, setup, what a start reports
  __main__.py     # enables `python -m benethos_lexware_office_mcp`
  __init__.py     # __version__, which every module may import
  py.typed        # the package ships its type hints
  env.sample      # the commented settings sample --settings-sample prints
  errors.py       # the ToolError hierarchy, and redact
  settings/       # settings resolution, credential lookup
    __init__.py   # Settings, load_settings, the defaults
    locations.py  # where configuration lives, and which one file applies
    parse.py      # one setting's raw text -> its value, and the path rule
                  # a setting and a fetched URL share
    envfile.py    # reading and writing a .env, comments left alone
  logbook/        # every line on stderr, and what a line may never carry
                  # output (the handler, the levels), access (uvicorn),
                  # the catalogue: lifecycle, policy, api, calls, files,
                  # configui, and tally, which counts a tool call's API calls,
                  # and _describe, what of an error or an id a line may carry
  records/        # the shape of the data between the model and the API
    payloads.py   # tool arguments -> API request bodies
    formatting.py # API JSON -> compact tool output
    types.py      # every Literal and model a tool's schema is built from
  api/            # everything that talks to Lexware
    connection.py # ALL HTTP access to Lexware: auth, retries, error mapping
    client.py     # LexwareClient, one method per endpoint, ClientProvider, Health
    ratelimit.py  # the one token bucket, clock injectable for tests
    refusal.py    # a refused answer read into a ToolError
  files/          # what becomes of a file, behind the files tools
    storage.py    # where downloads land, filenames made safe first, uploads read
                  # and checked, wherever they came from
    fetch.py      # an upload fetched from a URL LXO_MCP_UPLOAD_URLS allows,
                  # its own client, never the API's
    resources.py  # downloads published as MCP resources for the client
    rendering.py  # PDF pages -> PNG, the only module touching pypdfium2
    delivery.py   # a download saved and answered with a link, or read back
                  # as text, image, pages or a blob
  policy.py       # the tool policy file, and what a tool declares itself to be
  transport/      # how a client reaches the server
    stdio.py      # the default: the client owns the process
    http.py       # the bearer guard, a generated token, the host allowlist,
                  # and one answer per request around the SSE app
    setup_prompt.py # over stdio, a prompt that starts `setup` for the person
    watch.py      # ending the process when its settings file changes
  configui/       # the local configuration interface, `setup` serves it:
                  # state, cost, probe, stamp, profiles, transfer, pages,
                  # actions, app, and templates, the one module importing
                  # jinja2, with templates/ and static/ beside it - never
                  # part of the server process
  tools/
    _base.py      # registration helper, tidies the docstring first
    <group>.py    # one module per resource group, thin tool definitions
                  # built: diagnostics, contacts, vouchers, articles,
                  #        sales_documents, files, deeplinks, master_data
    status.py     # server_status, the one tool outside the policy file
  prompts/        # recipes a person picks in the client, offered whatever
    _base.py      # the policy says: the Prompt class and the shared texts
    <name>.py     # one module per prompt: open_items, due_dates_ahead,
                  # missing_receipts, unchecked_receipts, contact_overview,
                  # contact_duplicates, find_document
docs/             # CONCEPT.md, the overview with every section, beside it
                  # ARCHITECTURE.md, LOGGING.md, ROADMAP.md, RELEASING.md
                  # and TOOL-SIZES.md, the table a script writes, and
                  # concept/, one file per topic
scripts/
  sync_tool_sizes.py # writes docs/TOOL-SIZES.md from the tool list
tests/            # offline, httpx MockTransport - the whole of the gate
  helpers.py      # the client, provider, server and scripted transport every suite builds,
                  # and the served configuration interface with a browser for it
  stdio_check.py  # the server over stdio without a key, as a client speaks
                  # to it, run by hand and by freshness.yml, not a test
  test_tool_sizes.py # docs/TOOL-SIZES.md is what the script would write
live/             # talks to a real account, run by hand, outside testpaths
  smoke.py        # read-only live check
  api_shape.py    # records response shapes, so drift becomes a diff
  upload_from_url.py # writes: one upload fetched from 127.0.0.1, test account only
  _common.py      # what the scripts share: masked ids, a receipt to upload
  shapes/         # one timestamped capture per run
assets/
  brand/          # the organisation's brand rules, checked by the brand job:
    icon.svg      # the project icon, in the README title and the registry entry
    icon.png      # 512x512, rendered from it - commit both together
    social-preview.png # 1280x640, GitHub's link preview, uploaded by hand
  render_icon.py  # renders both PNGs, a pinned resvg in a throwaway environment
  architecture.svg # the diagram under "How it works" in the README
  icon.svg, icon.png # the old addresses, which 0.5.2
                  # and earlier link to - kept, no longer rendered
containers/       # README.md says which folder is for what
  images/lexware-office-mcp/
    Dockerfile    # the image, built with the repository root as context
  production/     # the published image at the version .env names, no clone needed
  development/    # built from this checkout, a project, ports and volumes of its own
.github/
  dependabot.yml  # the declared ranges, the pinned actions, the pinned images
                  # and the line of each compose image
  publish/
    mcp-registry/
      server.json # the MCP Registry entry, sent by publish.yml at a release
    mcpb/         # the Claude Desktop bundles: manifest.json as the pinned
                  # one ships, server.py that uv starts, build.py that stages
                  # it, and with --auto-update the one that runs the newest
                  # release from PyPI, its manifest made from the pinned one.
                  # `uv run python .github/publish/mcpb/build.py
                  # --sync-manifest` writes the manifest's tools and prompts
                  # from the server, after a changed docstring or prompt
  workflows/
    ci.yml        # brand, lint, test (coverage on 3.15 alone, and the
                  # badge), coverage-badge, lowest-versions (the oldest
                  # allowed dependencies, audited), audit (the locked
                  # versions), codeql (security and quality queries) and
                  # dockerfile-lint (hadolint), all the organisation's
                  # reusable workflows, and this project's own fresh-install
                  # and docker (the image over HTTP and over stdio)
    publish.yml   # a published release -> PyPI, the container image, the
                  # Claude Desktop bundles, and the MCP Registry entry,
                  # behind ci-passed, each through the organisation's
                  # actions. A manual run tries PyPI and pushes edge
    freshness.yml # daily and after every run of publish.yml: what is
                  # pinned and what is newer, and whether the newest
                  # versions allowed and the published package still work,
                  # two issues through the organisation's reusable workflow
    codeql.yml    # weekly: the codeql job of ci.yml once more, for the
                  # queries GitHub adds in between
glama.json        # names the maintainers who may claim the Glama listing
.githooks/
  pre-commit      # refuses keys, configuration, records and local paths
```

Keep the layers separate: **tools stay thin** and delegate to `api/`. A new
endpoint is a method on `api/client.py`, the request mechanics stay in
`api/connection.py`, and neither lives in a tool function. Which layer may
import which is a table in `tests/test_layers.py`, see docs/ARCHITECTURE.md:
a new module or subpackage needs a row there, and an import against the
order fails the suite.

## How to add or change a tool

1. Add the endpoint to `api/client.py`, using `request()` so the shared limiter and
   the retry rules apply automatically. Never retry a POST yourself. A
   refused answer becomes a `ToolError` in `api/refusal.py`, so a new
   status or a new body shape is taught there, not in the client. Pass the
   page parameters through rather than walking every page.
2. Normalize the response in `formatting.py`. Drop null and empty fields, keep
   monetary values exactly as the API returned them, and always carry the
   currency. A paged list goes through `formatting.page`, so every list tool
   answers with the same envelope. A tool that **writes** builds its request
   body in `payloads.py`, never inline: an update has to read the record and
   merge, because the API replaces rather than patches.
3. Expose it in the matching `tools/` module, then write the docstring by the
   rule below. It writes no log line of its own: the wrapper
   `register_tool` puts around every tool writes one per call. Return a
   plain `dict`: it is answered as text and as structured content, and no
   output schema is published for it, since the only one the SDK could
   derive says nothing. A tool that answers with content blocks returns a
   `CallToolResult` and names its model, as the file tools do, see
   docs/concept/tools.md section 8. A new tool or a changed docstring
   changes the Claude Desktop manifest too: `uv run python
   .github/publish/mcpb/build.py --sync-manifest` writes it, and
   `tests/test_mcpb.py` fails until it has. So does the table of what
   every tool costs: `uv run python scripts/sync_tool_sizes.py` writes
   docs/TOOL-SIZES.md, and `tests/test_tool_sizes.py` fails until it has.
4. Give every parameter an `Annotated[type, Field(description=...)]`, use
   `Literal` for enums and `ge`/`le` for numeric bounds. A named `Literal`
   or an argument model goes in `records/types.py`, not in the tool module.
5. Classify it with `@classify(access, domain)` — `read` or `write`, plus
   the group it belongs to, `effect` for a write tool, and `permanence` when
   what it writes cannot be removed through the API: `"app"` when only the
   web app can delete it, `"books"` when it is a bookkeeping record that can
   later be bound by a Festschreibung. Neither says the record is permanent
   at the moment it is written, see docs/concept/permissions.md section 9.2.
   All of it is metadata for whoever writes the policy file, never a
   permission: the file alone decides. A new tool is **off** until the file
   names it, so run `--tools` after adding one, or it will not appear.

   **The MCP annotations follow from this and are not written per tool.**
   `tools/_base.py` derives `readOnlyHint`, `destructiveHint` and
   `idempotentHint` from what you declare here, so a tool cannot tell the
   policy file one thing and a client another. The exception is a tool that
   answers without reaching the API: add it to `_CLOSED_WORLD` there.

   **Give it a title with `@titled("...")` beside `@classify`**: the name a
   person reads in a client's tool list, a verb and its object in sentence
   case, such as "Create a contact". `register_tool` refuses a tool without
   one.
6. Record its API call cost in the tool table in docs/concept/tools.md
   section 8.
7. Add offline tests. Never hit the network in the suite.

Prefer grouping related endpoints behind one tool with an enum parameter over
one tool per path. Descriptions and schemas are sent on every request, so a
wide tool surface is paid for continuously.

## Writing a tool description

The **docstring becomes the tool description** the model reads, and it is sent
on **every** request for the life of the server. It is not documentation. It
is a briefing for a caller deciding, right now, whether to call this tool and
with what.

**Put in only what changes a decision:**

- what the tool does, in one line
- what it costs in API calls
- when to use it instead of a neighbouring tool, and what to fetch first
- how to read the result where that is not obvious from the schema
- what the API cannot take back, which is not the same as what cannot be
  undone: this server speaks for one interface, and the web app usually has
  a way. Say what this tool's caller can and cannot reach.

**Leave out:**

- **why** it is built this way. Design reasoning belongs in docs/. A caller
  cannot act on it and pays for it every time.
- behaviour the caller has no choice about. That a download never overwrites
  is true and worth documenting — in the README, not here.
- anything the schema already says. Types, defaults and enum values are in the
  schema, so repeating them in prose buys nothing.

**Budget: under 700 characters.** Not a style rule but a ceiling that a
rewrite into explanation will cross. When one grows past it, the fix is
usually to move a paragraph into docs/ rather than to compress the wording.

Nothing enforces this automatically, deliberately: a character count is a poor
judge of whether a sentence earns its place, and a test would turn the
judgement into a number to be gamed. The table in docs/TOOL-SIZES.md shows
every length, and its test checks that the table is current, never a length.
Look at the lengths when you touch a docstring:

```
uv run python scripts/sync_tool_sizes.py
```

It measures every tool, whatever the policy file switches on, and writes
each one's description, the prose in its schema and its whole definition
into the table, with a total for the list. That total is what a description
is spent against - schemas included, and they are the larger half.

Section 8, in docs/concept/tools.md, records the same rule, and what was
measured once, with its date.

## Verifying

- Tests: `uv run pytest -q` (must stay green, offline). Among them are
  guards that read the README: no relative link, since PyPI renders it without
  the repository around it, the tool tables against what is registered, and
  every quoted version against the package.
- Lint and format: `uv run ruff check .` and `uv run ruff format .`
  (CI checks `ruff format --check`).
- Types: `uv run mypy`.
- Lockfile in step with `pyproject.toml`: `uv lock --check`.
- The coverage badge in the README follows main by itself: the coverage run
  of `test` writes it, and `coverage-badge` publishes it on the `badges`
  branch after a push.
- Coverage floor 80%:
  `uv run pytest --cov=benethos_lexware_office_mcp --cov-fail-under=80`.
  Add `--no-sync` while a client is running this server from the checkout:
  `--cov` reinstalls the package first, and a running server holds the console
  script open, so the run fails on a locked file rather than on a test.
- Inspect what the client actually sends to the model:
  ```
  uv run python -c "import asyncio,json;from benethos_lexware_office_mcp.server import mcp;print(json.dumps([t.model_dump() for t in asyncio.run(mcp.list_tools())],indent=2,default=str))"
  ```
- After changing tool signatures or docstrings, **fully restart Claude
  Desktop** (quit from the tray, not just close the window) to reload the tools.
- The configuration interface renders without a browser, so a change to a
  page can be read as text:
  ```
  uv run benethos-lexware-office-mcp setup --no-browser --port 8790 --env-file scratch/.env --tools-file scratch/tools.json
  ```
  Point it at scratch files rather than at your own configuration - it
  writes what it is told to write. Every page asks for the start code, so
  open the address it prints, code included, or fetch that address with a
  cookie jar before the page you want. Its tests cover the pages and the
  routes, so a rendering change that matters should fail one of them first.

**The gates above do not cover the upstream API changing.** The suite mocks
HTTP completely and stays green through any change in Lexware's field names or
response shapes. Verify anything new against the live API with a read-only
call before building on it, and mark unverified assumptions **(to verify)** in
docs/ rather than stating them as fact.

**Nor do they cover the SDK changing under the server.** The suite calls
`MCPServer.call_tool`. A client does not: it speaks JSON-RPC over stdio and
is answered by `_handle_call_tool`, which turns a return value into a result
and an exception into an `is_error` result. The suite exercises the success
path of that conversion in `tests/test_stdio.py` and nothing else.
`tests/stdio_check.py` asserts the rest without a key: the tool list with its
annotations, that a disabled tool and an unknown argument each come back as an
error result carrying this server's sentence, and that an argument of the
wrong type comes back as an error result naming the field rather than as a
crash. `uv run python tests/stdio_check.py` runs it on the checkout, and
`freshness.yml` runs it daily and after every run of Publish on the newest
versions the ranges allow and on the published package. When `mcp` moves,
drive the server the same way by hand as well - send `initialize`,
`tools/list` and `tools/call` and diff the answers against the same run on
the old version, since a byte diff sees what no fixed assertion asks for. The
recipe and what to capture are in docs/concept/testing.md section 14.3. The
2.0.0 to 2.1.1 bump is why it is written down: the tool list came back
byte-identical while every error message this server sends had silently
stopped reaching the model.

**One rule follows from that and is easy to undo by accident.** Every class in
`errors.py` derives from the SDK's `ToolError`, because that type is what
marks a failure as anticipated and gets its message delivered. Raise a plain
`Exception` subclass and the model is told only which tool failed. See
docs/concept/errors-and-output.md section 12.1.

**A live check is always a manual run, never a gate.** No key ships with the
repository and none goes into CI, so anything automated has to pass with no
key, no network and no account. Never write a test that reaches the API, and
never write one that skips itself when no key is present — that reports green
while checking nothing. Live verification belongs in `live/`, which sits
outside `testpaths` so pytest cannot reach it whatever a file is called:

```
uv run python live/smoke.py
```

It is read-only, builds its server with the `read-only` preset so a writing
tool is not there to be called, and reports a check it could not run as
skipped rather than as passed. Add to it whenever a live measurement is worth
repeating. See docs/concept/testing.md section 14.1.

**It asks whether the calls still work, not whether the answers still look the
same.** Null and empty fields are dropped on the way to the client, so a field
that vanished upstream looks identical downstream and a new one is invisible.
For that there is a second manual run:

```
uv run python live/api_shape.py
```

It writes one timestamped file per run into `live/shapes/`, and comparing
two of them is a `diff`. Take one before touching anything that depends on a
response shape, and after any suspicion that the API moved. **A capture holds
field names and types, never a record** - no id, name, address, amount or
date, which `tests/test_api_shapes.py` checks. See docs/concept/testing.md
section 14.2.

## Releasing

A release is its own `release/X.Y.Z` branch and pull request, and every
step of it waits for the owner's word: never tag or publish one without
being asked.

The steps in order, from the pins to what is checked after the publish:
[docs/RELEASING.md](docs/RELEASING.md). Read it before any work on a
release.

## Conventions

- Type hints everywhere, `from __future__ import annotations` at the top.
- Surface expected failures as `ToolError` subclasses with concise messages.
  Never leak a raw traceback to the client.
- Keep responses small. The client's token budget is a real constraint.
- **Log through `logbook/` and nowhere else.** Every line is a function in
  one of its catalogue modules, with parameters drawn from the vocabulary in
  `tests/test_logbook_catalog.py`, and no other module imports `logging`. A
  line never carries an argument, an answer, a query string or the text of
  one of this server's own errors. The package docstring says what it may
  carry.
- **No semicolons in prose** — README, docstrings, commit messages, docs. Code
  is unaffected.
- **The concept moves with the code.** `docs/CONCEPT.md` is the overview,
  and `docs/concept/` holds one file per topic. A change that departs from
  them changes them in the same commit.
- **A document is named for its subject.** One that stands directly in
  `docs/` is written in capitals: `CONCEPT.md`, `ARCHITECTURE.md`. One that
  grows too long becomes an overview, and its parts go into a folder of the
  same name in lowercase beside it: `CONCEPT.md` and `concept/`. A part is
  named in lowercase with hyphens. It starts with the name of its document,
  as in `# Concept: tools and prompts`, and a line that leads back to the
  overview. The overview lists every part in a table. A section keeps its
  number wherever it moves, and a reference names the file that holds it,
  as in `docs/concept/permissions.md section 9.2`. `tests/test_docs.py`
  checks the links, the table and that no number is used twice.
- `CHANGELOG.md` gets an entry under `[Unreleased]` in the same commit as the
  change it describes, never in a later pass. It records what changed **for
  someone using this server** — tools, parameters, output, configuration,
  behaviour, dependencies, packaging. It is not a work log. Conversations,
  research, decisions that were considered and dropped, and edits to the
  development guidelines do **not** get an entry. Where such a thing matters,
  it belongs in `docs/` as a design decision or in `README.md` as something
  a user needs to know, and if it belongs in neither it does not belong in the
  repository at all.

## Git and commits

- Commit only when the user asks. Clear, descriptive messages.
- The commit identity is configured repo-locally. Verify it survives a
  re-clone or re-init, because a global identity would otherwise be used
  instead.
- End commit messages with a `Co-Authored-By` line naming the Claude model
  that did the work, as the session reports it, for example
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- The pre-commit hook in `.githooks/` refuses a staged settings or policy
  file, a download, a PDF, and an added line that looks like a key, names
  a path of a machine or holds an e-mail address. It reports the file and
  the line, never the text. It is enabled once per clone with
  `git config core.hooksPath .githooks`. A line that has to show such a
  form, a made-up key in a test for one, ends with
  `pragma: allowlist secret` or follows a comment line saying only that,
  which is the form that survives `ruff format`. `tests/test_repo_content.py`
  holds every tracked file to the same rules, so CI catches what a clone
  without the hook let through. A change to the patterns of one changes the
  other.
- Ship changes on a branch. One work stream, one branch — a branch covers the
  piece of work being done including the fixes found along the way, not one
  branch per file. Open the next branch when the *topic* changes, not when the
  file does.
- **A branch carries as many commits as the work needs.** Commit whenever
  something is worth recording, but do not treat every commit as the end of the
  work stream. Corrections, review findings and documentation about the work
  itself — a changelog entry, a README the branch just made wrong — belong on
  the same branch. What does not is a **new subject**: specifying a feature this
  branch is not building is its own work stream, even though it is only a
  document. Say so before writing it, rather than adding it quietly.
- **While the project has no remote**, merge into `main` yourself once the work
  stream is genuinely finished — the feature works, the gates are green, and
  nothing about it is still open. Then delete the branch. Merging after each
  commit defeats the point of branching. Once a remote exists, the merge goes
  through a pull request instead and `main` is no longer written directly.
- **Every CI job has to pass before a merge**, and each one is a required
  check on `main`, but for `coverage-badge`, which runs after a push to
  `main` alone, and `codeql` and `dockerfile-lint`, which report to
  Security, Code scanning, so that a merge does not wait for what they find.
  A job calling a reusable workflow is named after both, as in
  `lint / lint`, `test / Python 3.11` and so on, and a renamed check has to
  be swapped in the branch protection before the pull request that renames
  it can merge. When `lowest-versions` goes red, a lower bound has become
  untrue or allows a version with a known vulnerability: raise it on a
  branch of its own, and merge that first. When `audit` goes red, a locked
  version has one: refresh the lockfile, or waive the ID with
  `ignore-vulns` in both jobs while no fixed version exists. When `brand`
  goes red, render the PNGs again with `uv run assets/render_icon.py` and
  commit them with the SVG.
