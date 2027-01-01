# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

Every user-facing change gets an entry under `[Unreleased]` in the same commit
that makes the change, never in a later cleanup pass. Entries describe what
changed for someone using this server. Development process and internal
housekeeping are out of scope here — design decisions live in
[docs/](docs/CONCEPT.md).

## [Unreleased]

## [0.13.4] - 2027-01-01

A maintenance release: the dependencies brought up to date, one fix to
how a server over stdio ends, and a README that points to Lexware's own
MCP server. The tool list, every answer and every setting are those of
0.13.3. anyio, which comes with mcp, closes an advisory that this server
does not reach, so this is not a security release for it. While
Lexware's answer on its API terms is open, no new feature is released.

### Changed

- **The README points to Lexware's own MCP server**, with a link in the
  notice at the top and a paragraph under the introduction, for whoever
  is looking for the official one.
- **The lockfile refreshed**, for the image and the pinned extension. An
  installation from the index resolves these versions already.
  - anyio 4.17.0 comes with mcp and runs its streams and threads. It
    closes GHSA-rj4j-hmqp-rh3q, a race in the access mode of UNIX
    sockets. This server opens none, it listens on a host and a port or
    speaks over stdio.
  - sse-starlette 5.0.1, attrs 26.2.0 and pycparser 3.13, smaller fixes
    in packages that come with mcp.

  typer 0.35.0 moves in the development environment only.

### Fixed

- **Ctrl+C ends a server over stdio while its input is open.** The
  interrupt stopped everything but the read of the next line, which
  cannot be cancelled, so the process stayed until the input was closed.
  It now waits one second at most, writes `Stopped by an interrupt` and
  exits with 130, as it does over HTTP. A client that closes the input
  or sends SIGTERM ended the server at once before, and still does.

## [0.13.3] - 2026-12-28

A maintenance release: the dependencies brought up to date, and one fix
to how the HTTP server ends. The tool list, every answer and every
setting are those of 0.13.2, and over stdio nothing changes. It fixes no
known vulnerability, so this is not a security release. While Lexware's
answer on its API terms is open, no new feature is released.

### Changed

- **The lockfile refreshed**, for the image and the pinned extension. An
  installation from the index resolves these versions already.
  - sse-starlette 5.0.0 comes with mcp and writes event streams of the
    HTTP transports. It refuses a line break in the name or the id of an
    event, which this server never sends, and notices a shutdown in
    another way. With streams open over SSE, the server ends as fast as
    before.
  - httpx2 and httpcore2 2.18.4 come with mcp, whose client side uses
    them. This server reaches Lexware through httpx, which stays.
  - annotated-types 0.9.0 comes with pydantic and drops Python 3.10,
    which this server does not support either.

  typer 0.30.3 moves in the development environment only.

### Fixed

- **The HTTP server ends without delay while a client listens for
  changes.** A client of protocol version 2026-07-28 keeps a
  `subscriptions/listen` stream open. When the server was asked to end,
  by a changed `.env`, Ctrl+C or `docker stop`, it waited five seconds
  for that stream, cancelled it and wrote tracebacks to the log. It now
  ends each such stream first, with the closing answer the protocol
  has for it, so the client knows that it was closed on purpose.

## [0.13.2] - 2026-12-27

A maintenance release: the dependencies brought up to date, with no
change to what the server does. The tool list, every answer and every
setting are those of 0.13.1. It fixes no known vulnerability in the
package or the image, so this is not a security release. While Lexware's
answer on its API terms is open, nothing new is released but security
fixes and dependency updates, as the notice at the top of the README
says.

### Changed

- **The lockfile refreshed**, for the image and the pinned extension. An
  installation from the index resolves these versions already.
  - sse-starlette 4.0.3 comes with mcp and writes the event streams of
    the HTTP transports. A heartbeat now waits until the headers of the
    answer are sent.
  - httpx2 and httpcore2 2.18.2 come with mcp, whose client side uses
    them. This server reaches Lexware through httpx, which stays.
  - pypdfium2 5.16.1 repairs builds from source and renders the same
    pictures.
  - rpds-py 2026.12.2 on Python 3.12 and newer. It dropped Python 3.11,
    where 2026.9.1 stays.

  In the development environment only, typer moves to 0.30.1, coverage to
  7.18.1 and python-dotenv to 1.2.5, which closes GHSA-3f4c-pq79-c39p in
  its command line. Neither the package nor the image installs it.
- **The image names the newest digest of `python:3.15-slim`.** It changed
  for riscv64 alone. This project builds for amd64 and arm64, where the
  base stays the same, with Python 3.15.3 and OpenSSL 3.5.10.

## [0.13.1] - 2026-12-23

A maintenance release: the dependencies brought up to date, with no
change to what the server does. The tool list, every answer and every
setting are those of 0.13.0. It fixes no known vulnerability, so this is
not a security release. The image keeps the base of 0.13.0. While
Lexware's answer on its API terms is open, nothing new is released but
security fixes and dependency updates, as the notice at the top of the
README says.

### Changed

- **pypdfium2 5.16.0**, which renders the pages of a PDF for
  `read_download`, for every installation: its window moves to
  `~=5.16.0`, instead of `~=5.15.0`. It carries PDFium 8216 instead of
  8149, which bounds the size of JPEG 2000 images and embedded font data
  in a PDF and fixes several number overflows. No advisory names them.
  Rendered with either version, test pages with a table, a stamp, a scan
  and a transparent image are the same pictures, and a damaged PDF is
  refused with the same sentence.
- **mcp 2.4.1 in the lockfile**, for the image and the pinned extension,
  instead of 2.4.0. Over streamable HTTP, a request of protocol version
  2026-07-28 nested several hundred levels deep is now refused while it
  is read, as one of an older version already was. The tool list, the
  prompts and the answers over stdio are the same as before. An
  installation from the index resolves this version already. pygments
  2.21.1 moves in the development environment only.

## [0.13.0] - 2026-12-19

A minor release, for a new setting and because an installation can trip
over it: `LXO_MCP_SETUP_PORT` sets the port of the configuration
interface, and a download directory that holds the policy file named
with `--tools-file` now ends the start, as one named in the settings
already did. Every tool has a title. mcp 2.4.0 answers a record as
compact JSON and takes a text argument as text, and the download fences
close the gaps a review found.

### Added

- **Every tool has a title**, the name a client shows a person in its tool
  list, such as "Create a contact" for `create_contact`. Only
  `server_status` had one. The tool names, their arguments and every answer
  are unchanged, and the tool list grows by 839 characters, to 44,619.
- **`LXO_MCP_SETUP_PORT`** sets the port of the configuration interface,
  for `setup` and for the prompt that opens it over stdio. It defaults to
  `8771` as before. `--port` still wins for a `setup` started by hand.

### Changed

- **The `find_document` prompt counts its API calls right**: three after
  the search, which costs one per page. It said four at most, plus one per
  page, which counted the first page of the search twice.
- **mcp 2.4.0**, the MCP SDK, for every installation: its window moves
  to `~=2.4.0`, instead of `~=2.3.0`. Driven over stdio before and
  after, the tool list, the prompts and every sentence this server
  writes in an error come back byte for byte the same. An argument the
  schema rejects is still refused as an error result, and the message
  no longer repeats the value that was sent.
- **The text `null` in an optional text argument is sent as that
  text**, since mcp 2.4.0 takes text as text. Before, the SDK read it
  as JSON first: `null` counted as leaving the argument out, and a text
  such as `{"a":1}` was refused. Now `search_contacts` with the name
  `null` searches for it, and a write such as `update_contact` with the
  note `null` stores the four letters where it left the note alone. To
  leave an argument out, omit it.
- **The `Host` check of the HTTP transport ignores case and refuses a
  malformed port**, as mcp 2.4.0 compares it. An entry of
  `LXO_MCP_ALLOWED_HOSTS` written with capitals, such as
  `Proxy.Example:*`, now accepts `proxy.example:443`, which it refused
  before, and `LOCALHOST:<port>` is accepted like `localhost:<port>`.
  A `Host` such as `localhost:80a` or `localhost:`, accepted before, is
  now answered 421.
- **A record is answered as compact JSON**, as mcp 2.4.0 writes it,
  instead of indented two spaces. The text a client reads is the same
  JSON without the whitespace, a flat record such as the profile 15%
  shorter, and the structured content is unchanged.
- **platformdirs 4.16.0**, which resolves the per-user configuration
  and cache directories, for every installation: its window moves to
  `~=4.16.0`, instead of `~=4.15.1`. It refuses a null byte in an
  application name and fixes a Windows fallback for the public share,
  neither of which this server uses. The directories this server uses
  resolve to the same paths as before, on Windows and on Linux, the
  image included.
- **uv 0.14.0 builds the image**, instead of 0.13.17. Built from one
  lockfile with either, the packages in the image are the same files.
  Only uv's own records differ: a package is marked as requested only
  when this server names it directly. An installation from the index
  is not affected.
- **ruff 0.17.8** in the development environment only. The image
  installs without the development extra, and an installation from the
  index resolves as before.
- **starlette 1.11.2 and python-multipart 0.0.37**, both brought in by
  `mcp`, in the image and the pinned bundle. starlette serves the HTTP
  transport behind the bearer guard: a path ending in an encoded line
  break no longer matches the endpoint. Form parsing changed, a route
  with two parameters in one path segment no longer backtracks, and
  static files refuse a path with a colon on Windows, none of which this
  server uses. python-multipart parses multipart forms
  more strictly, and only the SDK's OAuth routes reach it, which this
  server does not mount. Over stdio nothing changes, and an
  installation from the index already resolves to both. typer 0.29.5
  moves in the development environment only.
- **The image is built on the newest `python:3.15-slim`**, still
  Python 3.15.3, rebuilt with Debian's `passwd` 4.17.5, which fixes
  CVE-2026-135901 and CVE-2026-150246 in the account tools. The server
  runs as an unprivileged user and calls none of them. The packages in
  the image are the same files.

### Fixed

- **A new download is announced once.** A tool call that saved a
  download sends `notifications/resources/list_changed`, and the
  watcher of the download directory does when the directory changes
  under another hand. When a watcher turn fell into the moment the call
  was still looking at the directory, both announced the same download,
  so a client was told twice and could list the resources twice. Now
  whichever looks second finds the download already announced.
- **A prompt argument the prompt does not declare is refused by its
  name.** A request for `open_items` with an argument it does not take
  was answered with an internal error, and the log carried a traceback
  holding the value that was sent. It is now answered as invalid
  parameters, naming the argument and never its value, and nothing is
  logged.
- **A download directory that holds the policy file named with
  `--tools-file` ends the start**, as one named in the settings already
  did. The option is applied after the settings are read, so the check
  never saw that file: the download tools could hand it out, and the
  clean-up of old downloads could delete it. The Claude Desktop extension
  names its policy file this way. The tool profiles saved beside the
  policy file are now never listed, handed out or deleted by the download
  tools either, like `tools.json`.
- **The settings page refuses a download directory where the settings
  live**, as the next start does. It wrote one in the folder of the
  `.env` it edits or of the policy file, said so, and the server then
  refused to start.
- **On Windows, a download link finds only the file it names.** A name
  with a colon reached a stream of a file or a path on a drive, and a
  name ending in a dot or a space reached the file without that ending.
  Each now answers that no such download exists.
- **A download link with a name too long for the file system** answers
  that no such download exists. It failed with an unexpected error.
- **Moving the older upload setting keeps a `~` as written.** When the
  settings page joined `LXO_MCP_UPLOAD_DIR` into `LXO_MCP_UPLOAD_DIRS`, it
  wrote each directory with the home directory spelled out, which tied a
  copied `.env` to one account.

## [0.12.7] - 2026-12-17

A maintenance release: the dependencies brought up to date, with no
change to what the server does. The tool list, every answer and every
setting are those of 0.12.6. python-multipart, which comes with mcp,
closes three advisories published on 2026-12-17, and this server
reaches none of them, so this is not a security release for it. The
image keeps the base of 0.12.6 with OpenSSL 3.5.10. While Lexware's
answer on its API terms is open, nothing new is released but security
fixes and dependency updates, as the notice at the top of the README
says.

### Changed

- **python-multipart 0.0.36 in the lockfile** for the image and the
  pinned extension, instead of 0.0.34. It comes with mcp and parses
  HTML forms. It closes three advisories published on 2026-12-17:
  GHSA-qj86-fwff-p8c8, a denial of service on crafted multipart
  bodies, GHSA-v2qr-c7qm-5hwr, a path out of the upload directory on
  Windows, and GHSA-2mhv-3mch-9wvq, smuggled parameters in a
  `Content-Disposition` header. This server reaches none of them: mcp
  parses forms only in its OAuth routes, which this server does not
  mount, and it reads no form itself. An installation from the index
  resolves this version already.
- **opentelemetry-api 1.46.2 in the lockfile** for the image and the
  pinned extension, instead of 1.46.1. It comes with mcp, and bounds
  how far it scans a baggage header. An installation from the index
  resolves this version already.
- **uvicorn 0.58.0 in the lockfile** for the image and the pinned
  extension, instead of 0.57.0. It comes with mcp and serves the HTTP
  transports. Its one change is that `--http auto` and `--loop auto`
  prefer `zttp` and `zuvloop` when they are installed, and neither is
  installed here, so a request is served as before. Over stdio nothing
  changes. An installation from the index resolves this version
  already.
- **uv 0.13.17 builds the image**, instead of 0.13.15. Built from one
  lockfile with either, the packages in the image are the same files.
  An installation from the index is not affected.
- **mypy 2.5.0, typer 0.29.4 and markdown-it-py 4.4.0** in the
  development environment only. The image installs without the
  development extra, and an installation from the index resolves as
  before.
- **platformdirs 4.15.1**, which resolves the per-user configuration
  and cache directories, for every installation: its window moves to
  `~=4.15.1`, instead of `~=4.14.5`. The directories this server uses
  resolve to the same paths as before, on Windows and on Linux, the
  image included. Its changes concern functions the server does not
  call.
- **sse-starlette 4.0.1 in the lockfile** for the image and the pinned
  extension, instead of 3.8.0. It comes with mcp and writes the event
  streams of the HTTP transports. Its new major version changes how a
  handler for a closed connection runs, which neither mcp nor this
  server passes, and a stream cancelled on a disconnect sends nothing
  more. Over HTTP a stop takes as long as before, about a second in
  the image with a stream held open, and a client holding one sees it
  end cleanly, over `streamable-http` and `sse` alike. Over stdio
  nothing changes. An installation from the index resolves this
  version already.

## [0.12.6] - 2026-12-14

A maintenance release: the dependencies brought up to date, and the
`sse` transport marked deprecated, with no change to what the server
does. The tool list, every answer and every setting are those of
0.12.5, and `sse` serves as before, with a warning at start. No known
vulnerability is fixed here, and the image keeps the base of 0.12.5
with OpenSSL 3.5.10. While Lexware's answer on its API terms is open,
nothing new is released but security fixes and dependency updates, as
the notice at the top of the README says.

### Changed

- **sse-starlette 3.8.0 in the lockfile** for the image and the pinned
  extension, instead of 3.7.1. It comes with mcp and writes the event
  streams of the HTTP transports. It closes what feeds a stream once
  the stream ends, also when the client goes away or the server stops,
  and it refuses an event id with a NUL character, which this server
  never sends since it keeps no event store. Over HTTP a stop takes as
  long as before, about a second in the image with a stream held open,
  and a client holding one sees it end cleanly, over `streamable-http`
  and `sse` alike. Over stdio nothing changes. An installation from
  the index resolves this version already.
- **uvicorn 0.57.0 in the lockfile** for the image and the pinned
  extension, instead of 0.56.0. It comes with mcp and serves both HTTP
  transports. Its one change is an optional pause before a shutdown,
  which this server leaves off, so a stop over HTTP takes as long as
  before. Over stdio nothing changes. An installation from the index
  resolves this version already.
- **uv 0.13.15 builds the image**, instead of 0.13.14. Built from one
  lockfile with either, the packages in the image are the same files.
  An installation from the index is not affected.

### Deprecated

- **The `sse` transport.** MCP has deprecated the HTTP+SSE transport
  since protocol version 2025-03-26, and the specification of
  2026-07-28 lists it as Deprecated, to be removed in a later version.
  `--transport sse` and `LXO_MCP_TRANSPORT=sse` still serve it as
  before, and a warning at start now says that it is deprecated and
  names `--transport streamable-http`, which clients reach at the same
  path. No date is set for its removal here.

## [0.12.5] - 2026-12-12

A maintenance release: the dependencies brought up to date, with no
change to what the server does. The tool list, every answer and every
setting are those of 0.12.4. The one package with new code on a
request of this server is idna, which now checks host names more
strictly. No known vulnerability is fixed here, and the image keeps
the base of 0.12.4 with OpenSSL 3.5.10. While Lexware's answer on its
API terms is open, nothing new is released but security fixes and
dependency updates, as the notice at the top of the README says.

### Changed

- **The notice at the top of the README** says that, until Lexware's
  answer is settled, dependency updates are released as well as
  security fixes, and no new feature.
- **idna 3.22 in the lockfile** for the image and the pinned extension,
  which comes with anyio and the HTTP clients and encodes host names.
  A name with a right-to-left label is now held to the Bidi rule in
  every one of its labels, so such a name with a label of digits alone
  is refused as the standard asks. Lexware's host and every ASCII host
  encode as before. An installation from the index resolves this
  version already.
- **uv 0.13.14 builds the image**, instead of 0.13.13. Built from one
  lockfile with either, the packages in the image are the same files.
  `python:3.15-slim` moves to the digest its tag names now, a rebuild
  for riscv64 alone, so the amd64 and arm64 images keep their base. An
  installation from the index is not affected.

## [0.12.4] - 2026-12-10

A security release for the container image. Its base carries OpenSSL
3.5.10, which closes several vulnerabilities, and fixes in zstd and
glibc, so whoever runs the image should pull this version, or `:0.12`
or `:latest` again. An installation through `uvx` or the Claude Desktop
extension uses the Python and OpenSSL of its own environment and gains
nothing from that part. The tool list, every answer and every setting
are those of 0.12.3. While Lexware's answer on its API terms is open,
as the notice at the top of the README says, nothing new is released,
and a security fix to what is published already is the one exception.

### Security

- **The image's base rebuilt**, `python:3.15-slim` on a new digest with
  Python 3.15.3 instead of 3.15.2. OpenSSL moves to 3.5.10 with fixes
  for several vulnerabilities, among them an out-of-bounds read in TLS
  1.3 key share processing, and zstd and glibc come with fixes as well.
  The image speaks TLS with this OpenSSL to the Lexware API, and to any
  address an upload is fetched from. The packages of the server inside
  are those of the lockfile.

### Changed

- **The notice at the top of the README** says that, until Lexware's
  answer is settled, security fixes to what is published already are
  still released, and nothing else new.
- **httpx2 and httpcore2 2.18.1 in the lockfile** for the image and the
  pinned extension, which come with mcp. Their one change on a request
  of this server is httpcore2's, which maps a TLS stream failing in the
  middle of a read or a write to the error httpx raises for it, and
  leaves the default SSL context on Python 3.13 to 3.15 as strict as
  the standard library's own, a change 2.18.0 had briefly made on every
  Python. This server follows no redirect to another origin and uses no
  `iter_lines`, the two other moves of 2.18.0.
- **uvicorn 0.56.0 and opentelemetry-api 1.46.1 in the lockfile** for
  the image and the pinned extension, which come with mcp. uvicorn
  serves the HTTP transports and 0.56.0 fixes what a shutdown closes
  and keeps a response from being truncated, none of it on a request
  this server answers. Its new option for a connection's maximum age is
  off by default and the server passes uvicorn a config of its own.
- **platformdirs 4.14.10 in the lockfile** for the image and the pinned
  extension, instead of 4.14.9. The configuration and cache directories
  this server uses resolve to the same paths as before, on Windows and
  in the image. On Linux, an account whose entry in the password
  database names no home directory, started without an absolute
  `HOME` and without its files named, now ends the start with the
  server's message to set `HOME`, where it used to look for them below
  `/`. The image's own user has a home and starts as before. An
  installation from the index resolves this version already.

## [0.12.3] - 2026-12-04

A documentation release: the README, which is also the page on PyPI,
opens with what Lexware answered about its API terms and what follows
for this project. The tool list, every answer and every setting are
those of 0.12.2.

### Changed

- **The notice at the top of the README reports Lexware's answer.**
  Lexware's support answered on 4 December 2026 that Lexware offers an
  MCP server of its own and that the REST API may not be turned into
  MCP by others. The author has asked Lexware to confirm this as its
  decision, and nothing new is released until that is settled. If
  Lexware confirms, the distribution of this project ends, and the
  notice will name the date first.
- **httpx2 and httpcore2 2.17.2 in the lockfile** for the image and the
  pinned extension, which come with mcp. The one fix concerns how many
  HTTP/2 requests share one connection, and this server's calls go over
  HTTP/1.1, so nothing it answers changes.

## [0.12.2] - 2026-12-04

A patch release: the tool list, every answer and every setting are
those of 0.12.1. The image and the pinned extension carry newer
versions of four packages that come with mcp.

### Changed

- **httpx2 and httpcore2 2.17.1 in the lockfile** for the image and the
  pinned extension, which come with mcp. The one fix concerns an import
  under `PYTHON_LAZY_IMPORTS=all` on Python 3.15, which this server does
  not set, and nothing the server answers changes.
- **cryptography 51.0.1 and idna 3.21 in the lockfile** for the image
  and the pinned extension. cryptography's fixes concern Fernet, which
  neither mcp nor this server uses, and a state sealed under 51.0.0
  still opens. idna, which the HTTP clients use for host names, handles
  overlong input better.

## [0.12.1] - 2026-12-02

A patch release: the tool list and every answer are those of 0.12.0,
and no setting is new or gone. A bearer token the server generates is
longer, and the configuration interface shows the two upload lists as
rows, one entry each, so a comma typed in a row now belongs to that
entry. The image and the pinned extension carry cryptography 51.0.0,
and uv 0.13.12 builds the image.

### Changed

- **A generated bearer token has 64 characters**, instead of 43. That is
  the token the configuration interface makes on *Neu erzeugen* and the
  one the server writes at its first start over HTTP. A token set by
  hand keeps working whatever its length, and one generated before
  stays valid.
- **The upload directories and addresses are lists in the
  configuration interface.** One row per entry and an empty row for
  another, a button to add a row and one to remove it. A directory with
  a comma in its name is typed as it is, and the page writes the quotes.
  Emptying a row removes its entry, which works without JavaScript.
- **cryptography 51.0.0 in the lockfile** for the image and the pinned
  extension, which comes with mcp and seals the request state of a
  call. Its wheels carry OpenSSL 4.1.1. A state sealed under 50.0.2
  opens under 51.0.0, and nothing the server answers changes.
- **uv 0.13.12 builds the image**, instead of 0.13.10. It installs the
  same lockfile the same way: built from one lockfile with either, the
  packages in the image are byte for byte the same, file modes
  included. An installation from the index is not affected.

## [0.12.0] - 2026-12-01

A minor release for a new setting and a deprecated one: uploads can
come from several directories, named in `LXO_MCP_UPLOAD_DIRS`, and
`LXO_MCP_UPLOAD_DIR` is deprecated but still read. An upload reads the
very file it checked, and takes a full path only. An upload directory
has to be a full path as well, and an upload setting may hold no tab or
line break, or the start ends in one line that names the setting. The
auto-update extension takes this release with a restart.

### Added

- **Several upload directories, `LXO_MCP_UPLOAD_DIRS`.** A comma
  separated list of the directories `upload_file` and
  `attach_file_to_voucher` may read from, each a full path, a file
  passing when it lies in any of them. An entry with a comma in its name
  goes in double quotes, `"~/Belege, 2026"`, with a double quote inside
  it doubled. `LXO_MCP_UPLOAD_DIR` is still read as one directory and
  adds to the list, and a directory named twice counts once. In a `.env`
  file a list that starts and ends with the same quote mark goes inside
  the other one, `LXO_MCP_UPLOAD_DIRS='"~/Belege, 2026"'`, since the
  file reader takes off one pair of quotes around a whole value. A
  refusal now names `LXO_MCP_UPLOAD_DIRS`, and still no directory.

### Changed

- **One field for the upload directories in the configuration
  interface.** The settings page edits `LXO_MCP_UPLOAD_DIRS` and shows
  what the file holds under both names as one list. Saving the page
  moves a value under `LXO_MCP_UPLOAD_DIR` into the list and deletes
  its line, and the answer says so, so a directory removed in the field
  does not come back from the older line.
- **An upload takes a full path only.** `upload_file` and
  `attach_file_to_voucher` refuse a relative `source` such as
  `receipt.pdf`, and say to give the whole path. It was read from the
  directory the server was started in, which over stdio the client
  chooses. A path starting with `~` still works. The description of
  `source` says a full path too.
- **An upload directory has to be a full path.** A relative
  `LXO_MCP_UPLOAD_DIR`, such as `inbox`, ends the start in one line, and
  so does a relative entry in `LXO_MCP_UPLOAD_DIRS`. The configuration
  interface refuses one before the file is written. It was resolved at
  every call against the directory the server was started in, so the
  directory uploads were held to depended on the client. A value
  starting with `~` still works. **If yours is relative, write it out
  in full before updating.**
- **No tab or line break inside the upload settings.** A control
  character in `LXO_MCP_UPLOAD_DIRS`, `LXO_MCP_UPLOAD_DIR` or
  `LXO_MCP_UPLOAD_URLS` ends the start in one line, and the
  configuration interface refuses it before the file is written. In an
  address it was dropped without a word, so the setting allowed another
  host than it showed. Blanks and line breaks at the ends of a value
  are ignored as before.
- **httpx2 2.17.0 in the lockfile** for the image and the pinned
  extension, which comes with mcp. The server sends no request through
  it, so nothing it answers or logs changes. httpcore2 moves to 2.17.0
  with it, and opentelemetry-api to 1.45.3, which changes its version
  number alone.

### Deprecated

- **`LXO_MCP_UPLOAD_DIR`**, the older name for one upload directory. It
  is still read, as one directory added to `LXO_MCP_UPLOAD_DIRS`, and no
  date is set for its removal. Where it is set, a warning at start says
  so, naming both settings and no directory. **A version before this
  one does not know `LXO_MCP_UPLOAD_DIRS`** and reads any path again
  where only the new name is set, so set it only where every
  installation reading the file runs this version or a later one.

### Fixed

- **An upload reads the file it checked.** With an upload directory set,
  a path was checked with its links followed and then read as given, so a
  link exchanged between the two was followed out of the directory. That
  took write access to the directory. The path is resolved once now and
  that file is opened, and its size and bytes come from the one open
  file, so a file that grows while it is read is refused at 5 MiB instead
  of being loaded whole.

## [0.11.0] - 2026-11-30

A minor release, because an installation can trip over it: a download
directory that is the directory the settings live in now ends the start
in one line. Four new prompts join the three, `read_download` can hand
over a PDF whole, the tool descriptions name their neighbours, and the
tool list is lighter by what its schemas said twice. The auto-update
extension takes the new prompts with a restart.

### Added

- **`read_download` can hand over a PDF whole.** With `pdf_as` set to
  `"file"` the PDF goes into the answer as itself, an embedded resource
  with `application/pdf`, instead of as pictures of its pages, and
  `deliveredAs` says `file`. Nothing is rendered, the 5 MiB ceiling still
  applies, and pictures of the pages stay the default. The description
  suggests it for a long PDF or its exact wording, to a model that can
  open files. Claude Desktop saves the file in the chat's sandbox, where
  a model without code execution cannot reach it.
- **A prompt, Duplicate contacts.** Contacts that may be the same
  customer or vendor twice, found by fixed rules on the name and the
  email address, with how many documents hang on each and a link. Lexware
  allows a second contact of the same name, and a later document may
  attach to either. It reads and merges nothing.
- **A prompt, Due dates ahead.** What falls due in the coming weeks,
  six unless the person says how many, owed to the company and owed by
  it, week by week from the Monday of this week. What is overdue already
  stands on top, and the invoices the recurring templates will issue
  count as expected, up to ten of them read. It reads and never writes.
- **A prompt, Receipts to check.** The uploaded receipts not yet booked,
  ten unless the person says how many, oldest first. Each receipt is
  read and compared with what its voucher records: what matches, what
  differs and what the voucher still lacks, with a link to fix it in the
  web app. The first recipe that reads a file. It changes nothing.
- **A prompt, Find a document.** Everything about one document by its
  number: type, status, dates, the contact, the lines and totals, what is
  paid and open with each payment, the files, and the documents it led
  to, with a link. A number in use more than once is listed and asked
  about.

### Changed

- **`create_sales_document` points to `create_voucher`.** Its description
  now sends a purchase or a receipt to `create_voucher` and says the
  answer is the new id and `version`, not the document. What each kind of
  document requires is left to the field descriptions, which already say
  it.
- **`server_status` points to `get_profile`.** Its description now sends
  a question about the account itself to `get_profile`, and reads as
  three short paragraphs rather than one long sentence.
- **`upload_file` names its two neighbours.** Its description now sends
  a file for a voucher that already exists to `attach_file_to_voucher`,
  and a booking without a receipt to `create_voucher`.
- **`delete_article` points to `update_article`** for an article that is
  to be changed rather than removed.
- **`get_master_data` names its four lists** in its first line:
  countries, payment conditions, posting categories and print layouts.
- **`search_articles` points to `get_article`** for the record behind an
  id, and leaves the matching of its filters to their field descriptions.
- **`create_voucher` says what it answers**, the new id and `version`.
  The posting category field of a line, in `create_voucher` and
  `update_voucher`, now says only that it takes the id rather than the
  name. Where the id comes from stays in `create_voucher`'s description.
- **`get_profile`, `get_payments` and `get_recurring_templates` name their
  neighbours.** `get_profile` points to `server_status` for a connection
  check that reads nothing of the account, `get_payments` to `get_voucher`
  and `get_sales_document` for the document itself, and
  `get_recurring_templates` says plainly that a row leaves out the lines
  and tax, which a read by id shows.
- **`read_download` says how to get more pages in a sentence of its
  own**, rather than after a dash.
- **The tool list is lighter by what its schemas said twice.** The input
  and output schemas no longer carry the `title` the schema generator
  gives every field and model, such as "Voucher Date". A tool's own
  title stays. An optional argument is published as its type with a
  null default rather than as an `anyOf` of that type and null, and an
  explicit null is still accepted. An argument whose null means something
  else than leaving it out, `read_download`'s `max_pages`, keeps its null.
  With every tool on, the list shrinks by about 6,900 characters.
- **A download directory that is where the settings live ends the
  start** in one line. `LXO_MCP_DOWNLOAD_DIR` set to the configuration
  directory, or to the directory of the `.env` or the policy file in
  effect, put both in reach of the clean-up, which would delete
  `tools.json` like an old download.

### Fixed

- **An upload path starting with `\??\` is refused** like any other
  network path. On Windows that prefix reaches a share as well, as in
  `\??\UNC\host\share\receipt.pdf`, and got past the check that keeps
  the server from connecting to a host the path names.
- **The download tools never list or hand out a dot-file or a
  `tools.json`.** With `LXO_MCP_DOWNLOAD_DIR` set to the directory the
  settings live in, `read_download` and the resource list offered the
  `.env` with the API key, and the policy file, like any download.
- **The permissions page shows what a tool costs as the list sends it.**
  It measured each tool with the schema titles and null pairs the list
  no longer sends, about 6,900 characters too many with every tool on.
- **A download link reads only the file it names.** A name that only
  came out the same once made safe, such as `Rechnung Maerz.txt` for
  `Rechnung_Maerz.txt`, was answered with that file under the name
  asked for.
- **A key saved to a settings file that cannot be read** is no longer
  answered as a file that is not UTF-8. The answer says the file could
  not be read, and the log names it, with both things to check: that it
  is UTF-8 text and that the user the server runs as may read it.

## [0.10.9] - 2026-11-30

A patch release for the container image and the pinned extension,
whose lockfile moves. The tool list is that of 0.10.8, and the
package changes in its version alone. An installation from the
index resolved these versions already.

### Changed

- **uvicorn 0.55.0 in the lockfile** for the image and the pinned
  extension, which comes with mcp and serves the HTTP transports. A
  request line in the log shows the path as the client sent it, so
  `/one%2Ftwo` stays `/one%2Ftwo` where it used to read `/one/two`. The
  query string is still left out. platformdirs moves to 4.14.9 with it,
  a fix for Android alone.

## [0.10.8] - 2026-11-27

`server_status` names the tools on offer, httpx moves to 0.29.0,
and uv 0.13.10 builds the image. The tool names and their
parameters are those of 0.10.7.

### Added

- **`server_status` names the tools on offer.** With `details`, the
  `policy` block ends in `tools_offered`, the names the tool list holds
  at that moment, `server_status` always among them. A model missing a
  tool can tell whether the policy file withholds it or the client hides
  it, and the tool's description says that a client may hide some.

### Changed

- **httpx 0.29.0**, which carries every request to Lexware and every
  upload fetched from a URL, for every installation: its window moves to
  `~=0.29.0`. It needs Python 3.10 or newer, and this package needs 3.11
  anyway.
- **uv 0.13.10 builds the image**, instead of 0.13.9. It rejects a wheel
  whose ZIP entries disagree on their size (GHSA-vjvj-3m3f-fgmm). The
  installed files are the same as before.

## [0.10.7] - 2026-11-24

A patch release for the container image. The tool list is that
of 0.10.6, and the package and the bundles change in their version
alone.

### Changed

- **The image's base rebuilt**, `python:3.15-slim` on a new digest with
  Debian 13.8. glibc and zlib come with security fixes, OpenSSL moves
  to 3.5.9, and Python stays at 3.15.2.

## [0.10.6] - 2026-11-23

A patch release for the HTTP transports. The tool list is that of
0.10.5. Over `--transport sse`, stopping the server no longer
leaves a traceback in the log, and the lockfile carries
sse-starlette 3.7.1, which ends an open event stream cleanly when
the server stops. Over stdio nothing changes.

### Changed

- **sse-starlette 3.7.1 in the lockfile** for the image and the pinned
  extension, instead of 3.7.0. Over HTTP, a client holding an event
  stream open while the server stops now sees the stream end cleanly,
  where it used to see the connection cut mid-response and the server
  logged `ASGI callable returned without completing response`. A
  container stopped with `docker stop` is the usual case. Over stdio
  nothing changes. An installation from the index resolves this version
  already.

### Fixed

- **Over `--transport sse`, stopping the server no longer leaves a
  traceback in the log** for each open stream. The SDK's SSE endpoint
  answered once more after its stream had ended, which uvicorn logged as
  a `RuntimeError`. The second answer is now dropped before it reaches
  uvicorn. Clients were not affected and see no change.

## [0.10.5] - 2026-11-21

A patch release for the container image and the pinned extension.
The tool list is that of 0.10.4. The lockfile carries certifi
2026.11.20, whose bundle trusts five root certificates fewer. An
installation from the index resolved it already.

### Changed

- **certifi 2026.11.20 in the lockfile** for the image and the pinned
  extension, instead of 2026.10.23. Its bundle drops five root
  certificates and adds none: Buypass Class 2 and Class 3, Certigna, and
  QuoVadis Root CA 1 G3 and 3 G3. Lexware's API chains to a root that
  stays. An upload fetched from a URL `LXO_MCP_UPLOAD_URLS` allows is
  refused when that server's chain ends at one of the five. An
  installation from the index resolves this version already.

## [0.10.4] - 2026-11-20

A patch release for the container image and the pinned extension.
Nothing a client receives changed: the tool list and every answer are
those of 0.10.3. The lockfile carries platformdirs 4.14.8. An
installation from the index resolved it already.

### Changed

- **platformdirs 4.14.8 in the lockfile** for the image and the pinned
  extension, instead of 4.14.7. It checks the parents of the directories
  it creates on Unix and ignores a Windows folder override that names no
  server or share. The configuration and cache directories this server
  uses resolve to the same paths as before, on Windows and in the image.
  An installation from the index resolves this version already.

## [0.10.3] - 2026-11-19

A patch release for the documentation and the container image.
Nothing a client receives changed: the tool list and every answer are
those of 0.10.2. The specification moved into `docs/`, and the README
links there. The image and the pinned extension carry pydantic 2.14.4.

### Changed

- **The specification is in `docs/` now**, split by topic instead of one
  file of four thousand lines. `docs/CONCEPT.md` is the overview and
  lists every section, each topic has a file of its own in
  `docs/concept/`, and the architecture, the log and the roadmap stand
  beside it. The sections keep their numbers, so "section 9.2" still
  names the same thing, and the README links to the new places.
- **pydantic 2.14.4 in the lockfile**, instead of 2.14.3, with
  pydantic-core 2.50.5: fixes in JSON schemas and validation, and the
  memory use of its JSON parser back to normal. The tool list a client
  receives is byte for byte the same. It reaches the container image and
  the pinned extension, an installation from the index resolves it
  already.
- **The project page on PyPI links to the documentation and the
  changelog** as well, beside the repository and the issues.

## [0.10.2] - 2026-11-18

A patch release for the container image and the pinned extension.
Nothing a client receives changed: the tool list and every answer are
those of 0.10.1. The image is built with uv 0.13.9, and the lockfile
carries platformdirs 4.14.7. An installation from the index resolved
the same Python packages already.

### Changed

- **uv 0.13.9 builds the image**, instead of 0.13.8. It installs the
  same lockfile the same way: built from the lockfile of 0.10.1 with
  either, the packages in the image are byte for byte the same. An
  installation from the index is not affected.
- **platformdirs 4.14.7 in the lockfile** for the image and the pinned
  extension, instead of 4.14.5. It fixes how folder names are read from
  `user-dirs.dirs` and from the `WIN_PD_OVERRIDE_*` variables. The
  configuration and cache directories this server uses resolve to the
  same paths as before, on Windows and in the image. An installation
  from the index resolves this version already.

## [0.10.1] - 2026-11-17

A patch release for the container image and the pinned extension, and
for the log. Nothing a client receives changed: the tool list and every
answer are those of 0.10.0. The image is built with uv 0.13.8 from a
refreshed lockfile, and the SDK's HTTP client is held at WARNING by its
own name. An installation from the index resolved the same Python
packages already.

### Fixed

- **The SDK's HTTP client is held at WARNING by name.** The log holds
  the libraries whose INFO lines carry request URLs at WARNING, and the
  list named httpx and httpcore, the client this server talks to Lexware
  with, but not httpx2 and httpcore2, which the SDK uses. Nothing leaked,
  since every library not named stays at WARNING too, but the list is
  what holds them whatever else changes. It names all four now, and a
  test fails on a held name that is not installed and on an HTTP client
  in the process the list misses.

### Changed

- **uv 0.13.8 builds the image**, instead of 0.13.7. It installs the
  same lockfile the same way: built from the lockfile of 0.10.0 with
  either, the packages in the image are byte for byte the same. An
  installation from the index is not affected.
- **A refreshed lockfile for the image and the pinned extension**: httpx2
  and httpcore2 2.16.2, the HTTP client under the SDK, with fixes for
  redirects without a valid `Location`, `NO_PROXY` wildcards and HTTP/2
  uploads that could stall, and python-multipart 0.0.34. Neither reaches
  a request to Lexware, which goes through httpx. An installation from
  the index resolves these versions already.

## [0.10.0] - 2026-11-11

**Action needed for the auto-update extension.** Installed from 0.9.1 or
earlier, it lists the new prompts but Claude Desktop refuses to attach
them. Open the auto-update file of this release once to install it anew.
The tools and Set up Lexware Office keep working either way, and later
prompts arrive with a restart.

A minor release. Three prompts a person picks in the client, and both
Claude Desktop extensions leave their tools and prompts to the server. The
tool names, their parameters and every answer are those of 0.9.1. The
image and the pinned extension move to pypdfium2 5.15.2, which an
installation from the index resolved already.

### Added

- **Three prompts: Open items, Missing receipts and Contact overview.**
  Picked in the client, each sends the model a recipe of which tools to
  call and what to mind. Open items lists what is unpaid both ways,
  overdue first. Missing receipts reads the monthly, quarterly and yearly
  rhythm of the twelve months before a period and lists where the period
  breaks it, with the drafts and unchecked vouchers of the period. Contact
  overview shows one customer or vendor with the latest documents and what
  is open. They read and never write, are offered whatever `tools.json`
  says, and a step whose tool is not enabled is named and left out. Both
  Claude Desktop extensions leave the list of tools and prompts to the
  server, so the one that updates itself takes a new or changed prompt or
  tool with a restart, and Claude Desktop no longer compares a prompt with
  the text the extension was installed with. A request for a prompt that
  does not exist, or without the argument it requires, is answered as
  invalid parameters rather than as a failure of the server, and leaves no
  traceback on stderr.

### Changed

- **pypdfium2 5.15.2 in the lockfile, for the image and the pinned
  extension.** It fixes how PDFium's objects are closed when the
  interpreter shuts down, which 5.15.1 had broken. PDFium itself stays at
  8149. An installation from the index resolves it already. A rendered
  page comes out byte for byte as before.

## [0.9.1] - 2026-11-09

A patch release. The tool names, their parameters and every answer are
those of 0.9.0. Two descriptions say more about how to use the tool,
`server_status` and `get_article`, which adds 329 characters to the tool
list. The image and the pinned Claude Desktop extension move to pypdfium2
5.15.1, which an installation from the index resolved already.

### Changed

- **`server_status` says how to read its answer.** Its description now
  tells the model that no other tool is offered while the policy file is
  not loaded, and that an answer from before a settings change no longer
  holds, so it asks again. The tool list grows by 133 characters.
- **`get_article` says when to use it.** Its description now points to
  `search_articles` for an article number or a barcode, says that
  `update_article` needs the `version` it reports, and that an unknown id
  answers with an error rather than an empty record. The tool list grows
  by 196 characters.
- **pypdfium2 5.15.1 in the lockfile, for the image and the pinned
  extension**, with PDFium 8149 and its fixes in decoding JPEG images, ICC
  colour profiles and font name tables. An installation from the
  index resolves it already. A rendered page comes out byte for byte as
  before.

## [0.9.0] - 2026-11-07

A minor release, because an installation can trip over it: every runtime
dependency now sits in a patch window. Nothing in the source changed, so the
tool list and every answer are those of 0.8.2. The Claude Desktop extension
can be pointed at your own files, a second extension updates itself from
PyPI, and pypdfium2 5.15.0 brings a PDFium with fixes for several CVEs.

### Added

- **The Claude Desktop extension can be pointed at your own files.** Its page
  under *Settings → Extensions* asks for a settings file and a tool policy
  file, both optional. Left empty, the extension reads the per-user files as
  before. A file picked there restarts the server on it at once, and Claude
  Desktop shows the new tools once it is quit from the tray and started again.
- **A second Claude Desktop extension on every release**,
  `benethos-lexware-office-mcp-auto-update.mcpb`. It runs the newest release on
  PyPI through `uv tool run`, so a new release arrives with a restart of Claude
  Desktop instead of a new download. It takes the newest dependency versions
  the release allows, not the locked ones, and nothing rolls back on its own. A
  tool you enabled can gain abilities under its name with a release. The README
  says how and when it updates, and that the way out is the pinned extension of
  a release that worked. The pinned extension stays as it is.

### Changed

- **The dependencies stay inside patch windows.** `mcp`, `httpx`, `pydantic`,
  `platformdirs`, `pypdfium2` and `jinja2` are declared as `~=` at the versions
  tested last, so an installation with `uvx` or `pip` and the auto-update
  extension take a patch of them by themselves and a new minor only with a
  release of this server. `pydantic`, which the server imports directly, is
  declared now. The lowest allowed `mcp` is 2.3.0. A `pip install` into an
  environment that needs another minor of one of the six no longer resolves.
- **A refreshed lockfile for the image and the pinned extension**:
  sse-starlette 3.7.0, which mcp serves the SSE transport through and which
  now ends a stuck clean-up after 30 seconds instead of holding the response
  open, and click 8.5.1, a patch under uvicorn. An installation from the index
  resolves these versions already.
- **pypdfium2 5.15.0**, with PDFium 159 and its fixes for several CVEs, for
  every installation: its window moves to `~=5.15.0`. A rendered page comes out
  byte for byte as before.

## [0.8.2] - 2026-11-05

A patch release for the container image. Nothing a client receives
changed: the tool list and every answer are those of 0.8.1. The image
moves to a refreshed lockfile and a rebuilt base, its health check runs
without a shell, and it names its user by id. An installation from the
index resolved the same Python packages already.

### Changed

- **A refreshed lockfile for the image**: platformdirs 4.14.5, pydantic 2.14.3
  with pydantic-core 2.50.4, and typing-inspection 0.4.5, all patches. What a
  client receives stays byte for byte the same. An installation from the index
  resolves these versions already.
- **The image's base rebuilt**, `python:3.15-slim` on a new digest. Python stays
  at 3.15.2, and apt 3.0.4 and tzdata 2026f come with it.
- **The image's health check runs without a shell.** It asks the same as
  before, whether the transport port answers.
- **The image names its user by id**, 10001, the same user `appuser` as
  before, so nothing changes for the volumes.

## [0.8.1] - 2026-11-03

A patch release for the container image. Nothing a client receives
changed: the tool list and every answer are those of 0.8.0. The image is
built with uv 0.13.7 from a refreshed lockfile, pydantic 2.14.2 with its
two security fixes among it. An installation from the index resolved the
same Python packages already.

### Changed

- **pydantic 2.14.2 in the lockfile the image is built from**, with the
  fixes for GHSA-qpmf-fgh3-ff25 and GHSA-3r8g-cqwr-jr29. Neither concerns
  a model this server or the SDK fills from a client's request, but a
  scanner reading the packages of the 0.8.0 image would report both.
  With it pydantic-core 2.50.2, anyio 4.16.0 under the SDK's transports,
  which fixes how a cancellation reaches a task and how a socket closes,
  platformdirs 4.14.3, python-multipart 0.0.33 and opentelemetry-api
  1.45.2. The tool list and every answer over stdio are byte for byte
  those of 0.8.0.
- **uv 0.13.7 builds the image**, instead of 0.13.6. It installs the
  same lockfile the same way. An installation from the index is not
  affected.

## [0.8.0] - 2026-10-29

A minor release, because an installation can trip over it: a server
without a policy file now lists `server_status` where it listed no tool at
all, so anything that checked for an empty tool list sees one. Every other
tool and every answer are those of 0.7.0. An image that follows the minor
line `0.7` stays on 0.7.0, so the new tool takes a move to `0.8`.

### Added

- **`server_status`**, a tool that says which server is running: its name,
  version, transport, the Python and MCP library versions and its uptime,
  answered without an API call. With `details: true` it also says whether
  Lexware answers and accepts the key, from one API call at most every 60
  seconds that is never retried and waits a second for the rate limit at
  most, and whether the tool policy file is loaded. It is offered whatever
  the policy file says, so a server is never without a tool, and neither
  the policy file nor the configuration interface switches it off, and
  what the interface says the tools cost includes it. It reads no record,
  writes nothing and writes no log line at `INFO`.

### Changed

- **Without a policy file, the start line says** that only the status tool
  is offered, rather than that no tool is.
- **platformdirs 4.14.0 in the lockfile the image is built from**, which
  treats a relative `HOME` as no home rather than resolving the
  configuration directory against the working directory. An installation
  from the index resolved it already.

## [0.7.0] - 2026-10-28

A minor release, because an installation can trip over it: `upload_file`
and `attach_file_to_voucher` refuse a network path unless
`LXO_MCP_UPLOAD_DIR` names the same share, and a settings file that is
there but cannot be read stops the start instead of being read as empty.
The other findings of the review of 2026-10-28 show in edge cases: the
tool list and every ordinary answer are those of 0.6.2. The image runs
Python 3.15.2, the expedited security release. An image that follows the
minor line `0.6` stays on 0.6.2, so the Python fix takes a move to
`0.7`.

### Changed

- **The image on Python 3.15.2**, the expedited security release, from
  the current build of `python:3.15-slim`. Its `ssl` module refuses the
  compromised eMudhra intermediate CA keys (CVE-2026-115557), and
  `tarfile` rejects a link that replaces its own destination
  (CVE-2026-114583). Debian 13.7 stays, with tzdata 2026e. An HTTP session
  answers as before, the bearer check and a TLS connection to Lexware
  included. An installation from the index runs on its own Python and is
  not affected.
- **uv 0.13.6 builds the image**, instead of 0.13.5. It installs the
  same lockfile the same way. An installation from the index is not
  affected.
- **A refreshed lockfile for the image**: starlette 1.10.0 and
  sse-starlette 3.6.0 under the HTTP transports, the latter closing an
  event stream whose send was interrupted and no longer streaming in
  answer to a `HEAD` request, platformdirs 4.13.7, and certifi
  2026.10.23, which removes `emSign ECC Root CA - C3` and
  `emSign Root CA - C1` from the CA bundle for the connection to Lexware.
  An installation from the index resolved them already.

### Security

- **A network path is no longer an upload source of its own.**
  `upload_file` and `attach_file_to_voucher` refuse a path such as
  `\\host\share\receipt.pdf` or `//host/share/receipt.pdf` unless
  `LXO_MCP_UPLOAD_DIR` names the same share. On Windows the first look at
  such a path connects to the host with the signed-in user's credentials,
  before any check could refuse it, so a path in a prompt could send the
  server to a host of its choosing, which `LXO_MCP_UPLOAD_URLS` exists to
  prevent. The refusal now comes before anything reaches the file system.
  Whoever uploads from a share today sets `LXO_MCP_UPLOAD_DIR` to a folder
  on it. A drive letter mapped to a share is a local path and works as
  before.

### Fixed

- **The settings file in the image is readable by its owner alone.**
  `/config/.env` was created world-readable, and a save keeps the mode of
  the file it replaces, so the bearer token and an API key saved through
  the configuration interface stayed readable to every user in the
  container. A new volume starts with mode 600. An existing one keeps the
  mode it has until it is changed once:
  `docker compose exec benethos-lexware-office-mcp chmod 600 /config/.env`.
- **A tool policy file the server may not look at no longer reaches the
  model with its path.** On Python 3.11 to 3.13, a policy file in a
  directory without the right to look into it, or on a share that went
  away, made every tool call answer with the operating system's error and
  the file's full path. Such a file now enables nothing, like an unreadable
  one, and stderr names it once. Any other failure to check a call against
  the file refuses that call with one sentence, and stderr says why.
- **A download directory the server may not look at no longer ends the
  start in a traceback.** On Python 3.11 to 3.13 the cleanup at the start
  failed on such a directory, and the resource list failed with it. Now
  nothing is pruned and the list is empty, as for a directory that is not
  there.
- **A download is answered with its link even when the clients cannot be
  told about it.** When telling them that the list of downloads changed
  failed, the file was on disk, but the answer was replaced by an error
  carrying the directory's path. The answer now arrives as usual, and
  stderr says the clients were not told.
- **One failed look no longer stops the notifications.** The server looks
  every two seconds for a changed tool policy or a new download, and a
  single error on the way ended that for good, until a client happened to
  list again. Now the error is named on stderr and the next look follows
  as usual.
- **A download that fails while it is written leaves nothing behind.** A
  full disk or a share that went away left half a file under the
  document's name, offered as a download, read back broken, and the next
  download of the same document went to a new name every time. Now the
  name holds the whole file or no file.
- **A long document name keeps its extension.** A name over 120
  characters was cut at the end, so a PDF lost its `.pdf`, came back from
  `read_download` as an opaque blob instead of pages, and was never
  cleaned up. It is now shortened before the extension. Every name up to
  120 characters is saved exactly as before.
- **`get_voucher` by number says when the API answers in an unexpected
  shape**, as every other list does, rather than failing without a reason.
- **A port past 65535 is refused with one line.** `LXO_MCP_HTTP_PORT`,
  `--port` and `--public-port` accepted any number, and one too large
  ended the start in a traceback from the socket.
- **A settings file that is there but cannot be read stops the start with
  one line.** It was read as empty, so the server started without its key
  and its settings, and the configuration interface could have saved the
  new values alone over the rest. A file that is not there is still no
  error.

## [0.6.2] - 2026-10-22

A patch release for the container image. Nothing a client receives
changed: the tool list and every answer are those of 0.6.1. The image runs
Python 3.15.1, the security release, and is built with uv 0.13.5 from a
refreshed lockfile. An installation from the index resolved the same Python
packages already.

### Changed

- **The image on Python 3.15.1**, the security release, from the current
  build of `python:3.15-slim`. Debian 13.7 stays, and its
  `ca-certificates` 20250419+deb13u1 drops `emSign ECC Root CA - G3` from
  the system store as certifi does. An HTTP session answers as before, the
  bearer check and a TLS connection to Lexware included. An installation
  from the index is not affected.
- **A refreshed lockfile for the image**: certifi 2026.10.19 for the
  connection to Lexware, which trusts three emSign roots again that
  2026.10.18 had removed along with the compromised
  `emSign ECC Root CA - G3`. That one stays out. httpx2 and httpcore2
  2.16.0 under the SDK, with a faster cookie lookup. An installation from
  the index resolved them already. The read-only live check answers as
  before. ruff 0.17.2 moved in the development environment only.
- **uv 0.13.5 builds the image**, instead of 0.13.1. It installs the
  same lockfile the same way. An installation from the index is not
  affected.

## [0.6.1] - 2026-10-19

A patch release. Nothing a client receives changed: the tool list and every
answer are those of 0.6.0. The image is built from a refreshed lockfile on
the current build of `python:3.15-slim`, and the lowest allowed `mcp` closes
a vulnerability for an environment that pins an older one.

### Changed

- **A refreshed lockfile for the image**: starlette 1.9.0 under the HTTP
  transports, httpx2 and httpcore2 2.14.0 under the SDK, certifi
  2026.10.18 with the current CA bundle for the connection to Lexware,
  and platformdirs 4.13.5. An installation from the index resolved them
  already. A session over streamable HTTP answers as before, the bearer
  and host checks included.
- **The image on the current build of `python:3.15-slim`.** The tag was
  rebuilt with the same Debian 13.7, Python 3.15.0 and OpenSSL 3.5.7, and
  one package more, `libmpdec4`: Python's `decimal` now runs on Debian's
  libmpdec 4.0.1 instead of the copy it carried, with the same results.
  This server does not use `decimal`. An installation from the index is
  not affected.

### Security

- **The lowest allowed `mcp` is 2.2.0 instead of 2.0.0**, for the runtime
  and for `mcp[cli]` in `dev`. Before 2.2.0 a stateful Streamable HTTP
  server never reclaimed its sessions, so a client holding the bearer
  token could grow its memory without bound (GHSA-84m7-p3x7-pcfv), and
  `--transport streamable-http` serves exactly that. The container image
  and every fresh install already had a fixed version, 2.3.0. Only an
  environment that pins an older `mcp` was affected. Found by a
  vulnerability audit of the lowest versions, and the tests pass against
  them.

## [0.6.0] - 2026-10-16

A minor release, because an installation can trip over it: the two
upload tools take `source` instead of `path`, and a client that passes
`path` by name is refused until it lists the tools again. New: an
upload fetched from a URL another server issued, under the addresses
`LXO_MCP_UPLOAD_URLS` allows, and a client told when a download was
added. The tool list notification reaches clients again, one of the
2026-07-28 protocol included.

### Added

- **A client is told when a download was added.** The server announces
  `resources.listChanged` and sends `notifications/resources/list_changed`
  to every client after `download_file` or `download_document` saved a
  file, and within a few seconds of the download directory changing in
  any other way, so a client that listed the downloads once can ask again
  and offer the new one. Nothing depends on it: the link and
  `read_download` work as before.
- **An upload from a URL.** `upload_file` and `attach_file_to_voucher`
  fetch the file from a URL when the source starts with `https://` or
  `http://`, so a link another server issued - a mailbox server for an
  attachment, say - goes from that server to Lexware without passing
  through the model. Only from the addresses `LXO_MCP_UPLOAD_URLS` names,
  comma separated, and without that setting no URL is fetched. A link
  outside it is refused before anything is sent, no redirect is followed,
  the fetch gets 30 seconds, the file is cut off at 5 MiB whether its size
  was declared or not, and is asked for uncompressed, a response that
  compressed it anyway refused unread. Its type has to be one the API
  takes. A file served as `application/octet-stream` or without a type, as
  a mail attachment often is, is known by its first bytes instead. The
  Lexware key is never sent along, and the log names the scheme and the
  host of a link and nothing after them. A link outside the setting is a
  log line by its scheme alone, since the model chose its host. `http://`
  is taken for `127.0.0.1`, `::1` and `localhost` alone: any other host
  stops the start. Those three are fetched directly, past a proxy
  `HTTP_PROXY` names, which is used for every other host. A field on the
  settings page, beside the upload directory.

### Changed

- **Breaking: the two upload tools take `source` instead of `path`.** A
  path works as it did, under the same name. A client that passed `path`
  by name is refused until it lists the tools again, and a policy file
  needs no change: no tool is new. A `file:` URL is refused with the
  advice to give the path itself.
- **platformdirs 4.13.3 in the lockfile the image is built from**, with
  fixes for quoted user directories on Linux and a buffer freed on a
  failed lookup on Windows. An installation from the index resolved it
  already. The configuration is found in the same directories.
- **An empty file is refused before it is uploaded**, read from disk or
  fetched. It is no receipt whatever the API makes of it, and a request
  was spent on it. The answer says the file is empty and that nothing was
  sent.

### Fixed

- **`notifications/tools/list_changed` reached nobody.** The server
  remembered the session a listing arrived on, and the SDK builds one
  per request and discards it with the answer, so a permission changed
  in the configuration interface was announced to zero clients. It now
  remembers the connection, which lasts as long as the client does, and
  keeps one from a call as well as from a listing.
- **A file name in a charset that cannot be decoded with replacement no
  longer ends the call in a bare error.** A `Content-Disposition` naming
  `idna`, which Python knows and which refuses to replace a byte, failed
  a download and a fetched upload with a message that named only the
  tool. The name is read as UTF-8 then, as it is for a charset Python
  does not know.
- **A client of the 2026-07-28 protocol is told when a list changes.**
  It was promised the tool and the download list notifications, and they
  were sent where that protocol drops them without an error, while the
  log counted it as told. They now go out on the `subscriptions/listen`
  stream such a client opens, and the log counts only the clients a
  notification reached on their own channel.

## [0.5.4] - 2026-10-15

A patch release from the review of 2026-10-15. An installation that
runs as before sees nothing new: the tool list and every answer are
the same. What changed shows in edge cases, and one setting is new,
which nobody has to set.

### Added

- **`LXO_MCP_SETUP_PROMPT`, to withhold the prompt "Set up Lexware
  Office".** A prompt is the person's to pick only where the client keeps
  it so. A client that hands its prompts to the model lets the model open
  the configuration interface, signed in. Set to `0`, the prompt is not
  offered, and neither the instructions nor the refusal of a call without
  a key name it. On by default, and a choice on the settings page.

### Changed

- **The browser `setup` opens signs in with a code that works once.** On
  Linux and macOS its address stays in the browser's command line, which
  other users of the machine can read, and the start code in it was good
  for the whole run. The printed address keeps the start code.

### Fixed

- **A settings file that is not UTF-8 no longer puts its path in a tool's
  answer.** A server started without a key looks for one saved since, and
  when that file could not be decoded the model was told where it lies on
  the machine. It is now told only what to do, and the server's log names
  the file.
- **A redirect from the API is an error, not a result.** The client
  follows none, so a 3xx answer counted as success: a download saved the
  redirect's page under the document's name, and a read reported a
  malformed body. Both now say which status came back, and a write adds
  that its outcome is unknown.
- **A list whose rows are not records says the API answered in an
  unexpected shape**, as a single record already did. It ended in a bare
  failure that named only the tool.
- **A mistake in the policy file is named on stderr once**, not on every
  read. The server reads the file every two seconds and on every call, so
  a flag written as `"false"` filled the log, a container's included, for
  as long as the process ran. It is named again once the file changes what
  it says.
- **A tool the policy does not enable is refused before its arguments are
  checked.** Called with invalid arguments, it answered with the fields it
  requires and the values sent, which is the schema the policy keeps from
  the caller. It now says only that it is not enabled.
- **A client session that ended is forgotten with it.** The server kept
  every session that had listed its tools until a policy change failed to
  reach it, so over HTTP many short sessions added up.
- **A download read as a resource is held to the 5 MiB `read_download`
  keeps**, with the same answer: it is too much for one message, and the
  file is on disk already. A larger file in the download directory was
  encoded into one message whole. **A download directory that cannot be
  listed lists no resources** instead of failing the request.

## [0.5.3] - 2026-10-14

A patch release for the container image, which moves to Python 3.15.
A client receives the same answers as before, and the icons it is
pointed to come from a new address while the old one keeps working.

### Changed

- **The icons the handshake and the MCP Registry entry name** are served
  from `assets/brand/` on `main`. The old addresses keep working, so a
  client of an earlier version still finds them.
- **starlette 1.8.0 and truststore 0.10.5 in the lockfile the image is
  built from**, starlette under the HTTP transport, truststore under the
  SDK's HTTP client. An installation from the index resolved them already.
  Over stdio and over HTTP a client receives the same answers as before.
- **The container image runs on Python 3.15.0**, built from
  `python:3.15-slim` and with uv 0.13.1. The package has been tested on 3.15
  since 0.5.1, and every compiled dependency installs as a wheel for it.

## [0.5.2] - 2026-10-12

A patch release, because no installation trips over it: a client
receives a shorter tool list and a fuller handshake, every tool answers
as before, only a download's link no longer repeats its name as a title,
and the container image moves to current dependencies.

### Added

- **The handshake names the project.** A client that shows what it is
  connected to now receives the server's description, its website and its
  two icons, the same ones the MCP Registry entry carries. Sent once, when
  the session starts, and never to the model.

### Changed

- **A listed download carries its size**, in bytes, so a client can weigh a
  file before reading it, as the link in a download's answer already did.
  The title that repeated the file name is gone from both: a client shows
  the name when there is no title.
- **The tool list is 1,773 characters shorter.** The twenty-two tools that
  answer with a record no longer publish an output schema, since the only
  one the SDK could derive for them, an object of anything, said nothing.
  What a call answers with is unchanged, the record and the same JSON as
  text. The three file tools keep the schema they declare.
- **platformdirs 4.13.0 and pydantic 2.14.1 in the lockfile the image is
  built from**, with pydantic-core 2.50.1 under it. An installation from the
  index resolved them already. On their own they change nothing a client
  receives, and the configuration is found in the same directories.

## [0.5.1] - 2026-10-10

A patch release, because no installation trips over it: everything new
is added beside what was there, and the two flags `search_vouchers`
loses never filtered anything. New are a Claude Desktop extension, an
entry in the MCP Registry, a prompt that opens `setup` from the client,
and Python 3.15 among the tested versions.

### Added

- **Python 3.15**, in the classifiers and in the tests every change runs
  through. The package installs and the suite passes on 3.15.0, and a
  client receives the same tool list as on 3.14. The container image stays
  on 3.14 for now.
- **A prompt that opens the configuration interface**, "Set up Lexware
  Office", offered over stdio. Picking it in the client starts `setup` and
  opens the browser, which is the way in where the server runs out of reach
  of a terminal, such as a Claude Desktop extension. Only a person can pick
  it, and it does nothing but open the pages. Over stdio the server's
  instructions name it, and so does the warning when no policy file exists,
  in place of `--tools read-only`. The interface it opens ends itself after
  30 minutes without a request, through the new `setup` option
  `--exit-when-idle`.
- **A Claude Desktop extension**, `benethos-lexware-office-mcp.mcpb`,
  attached to every release. Dragged into Claude Desktop it installs the
  server with no configuration file to edit and no uv or Python to install
  first, since Claude Desktop brings both. Nothing is enabled after
  installing: the prompt "Set up Lexware Office" opens the configuration
  interface, where the key and the tools are set.
- **An entry in the official MCP Registry**,
  `io.github.benethos-hub/benethos-lexware-office-mcp`, published with
  this release and with every one after it. It offers the PyPI package, the
  container image and the Claude Desktop extension, all over stdio. Should
  the registry refuse the extension, the version is listed with the other
  two. The image is started with the
  named volumes `lxo-config` and `lxo-downloads`, the ones the README's
  `setup` command for a single container uses, so what is configured there
  is what a client's container reads. The image carries the label the
  registry checks ownership by. The entry shows the project's icon, which
  the README now carries beside its title as well.

### Fixed

- **`search_vouchers` no longer pretends to filter what is outstanding.**
  Its `only_open` and `only_overdue` were sent to an endpoint that ignores
  them, so paid vouchers came back as if they were open (#95). Both are
  gone: `voucher_status` "open" lists everything unpaid, overdue included,
  and "overdue" only what is past due, as its description now says.
- **An argument a tool does not take is refused** rather than dropped. The
  call used to run without it and answer as if it had been applied, so a
  client holding an older tool list got unfiltered results.

### Changed

- **A key saved after the server started is used at once**, when the server
  had none. The first setup no longer needs the client to restart the
  server for the key, as it never did for the permissions. A key the
  server was given still applies until it is restarted, as every other
  setting does.
- **The messages for a missing and a rejected key say what to do next.**
  A missing key names the prompt "Set up Lexware Office" over stdio and
  `setup` everywhere, and that a key saved there is used from the next
  call. A rejected key adds that a changed key is used once the client
  starts the server again, Claude Desktop by being quit from the tray.
- **The container image is built with uv 0.13.0.** uv installs the
  locked dependencies in the build stage and is not part of the image
  itself, so what runs is the same.
- **pycparser 3.11 in the lockfile the image is built from**, which cffi
  under cryptography uses. An installation from the index resolved it
  already. ruff 0.17.0 moved in the development environment only.

## [0.5.0] - 2026-10-08

A minor release, because an installation can trip over three of these:
the image is no longer published under its old name, `setup` listens on
port 8771 and asks for a start code, and its address `/export` is gone.
The pages of `setup` are rebuilt, the production folder can put HTTPS in
front of the server for clients on the local network, and two reviews'
findings are fixed. No tool is added or removed.

### Added

- **HTTPS for clients on the local network**: `containers/production/`
  has Caddy behind the profile `https`, with a `Caddyfile` beside
  `compose.yaml`. `COMPOSE_PROFILES=https` and a name in `LXO_DOMAIN`, and
  clients reach `https://<name>/mcp` on port 443, `LXO_HTTPS_PORT` if that
  is taken. The certificate comes from Caddy's own CA unless `LXO_TLS`
  says `files` or `acme`, and the folder's README shows how a client trusts
  its root. Caddy passes on the MCP path alone and refuses a request
  without a token itself, the configuration interface stays on the
  loopback, and the server's log names the machine behind a request. It is
  not meant for a public address. Downloading the folder now takes the
  `Caddyfile` as well.
- **`setup --public-port N`** names the port the address it prints and
  opens should carry, where a container is published under another port
  than the one it binds. Both Compose folders pass `LXO_SETUP_PORT` in, so
  the line in `docker compose logs setup` is the address to open on this
  machine, `8781` in the development folder rather than the `8771` inside.

### Security

- **Every answer of `setup` carries its security headers**, the HTTP
  server's own refusals included: a `HEAD` or `OPTIONS`, which no page
  has, and a request with more headers than it reads. Those came without
  `Content-Security-Policy`, `X-Frame-Options`, `nosniff` and `no-store`.
- **`setup` keeps at most 100 sessions that never gave the start code.**
  Every request without a known cookie made one, so a program sending
  requests in a loop grew its memory for as long as it ran. The oldest go
  first, a signed-in session stays.
- **A link from another site no longer signs `setup` out.** The browser
  withholds the session cookie from such a request, and the answer set a
  new one in its place, so any page could end the session, and the forms
  of an open tab were refused from then on. Such a request now gets a page
  with a link to the same address and no new cookie.

### Fixed

- **`read_download` no longer suggests that null renders every page.** Its
  description said to pass null if the rest of a PDF matters, and null
  renders at most 100 pages, as its parameter already said.
- **`update_voucher` refuses `use_collective_contact=false` without a
  `contact_id` before reading the voucher.** It names no contact, and the
  API refuses a voucher without one, measured, so the call spent a read and
  a write on a refusal.
- **`create_sales_document` refuses an `article_id` on a `custom` or `text`
  line before sending anything.** The API refuses it with 406, measured,
  so the call spent its one POST on a refusal - and a `text` line dropped
  the id without a word.
- **`get_voucher` by a number that matches nothing says so plainly**: "No
  voucher with the number RE-1." instead of "No voucher carrying the number
  with ID RE-1.".
- **A PDF that cannot be rendered no longer ends its reason with two full
  stops.** PDFium's message brings one of its own.
- **A download named in the encoded form of `Content-Disposition` keeps its
  name.** `filename*=UTF-8''Rechnung%20M%C3%A4rz.pdf` was saved with the
  percent signs replaced, as `Rechnung_20M_C3_A4rz.pdf`, and a plain
  `filename` beside it won although the encoded one is meant to.
- **An upload outside `LXO_MCP_UPLOAD_DIR` is refused the same way
  whether the file exists or not.** The file was looked for first, so the
  answer told the model what is on the disk where it may not upload from.
- **An update or a delete that runs out of retries says its outcome is
  unknown.** After three attempts ending in a timeout, a lost connection or
  a 5xx, any of them may have been carried out, but the error read like a
  plain failure, and sending the change again ran into a stale version or a
  404. It now says what a failed create says: check the record first.
- **A download retried into a conflict is no longer blamed on itself.** A
  read whose first attempt got no answer and whose retry got a 409, such as
  the file of a draft, was answered with "the first attempt was most likely
  carried out", which only an update can be. It now says why it was refused.
- **The log names the 429 behind every rate limit.** The breaker and a
  `Retry-After` too long to wait raised their error without a status, so
  their log line said less than the one for retries running out.
- **An empty environment variable no longer outranks the `.env`.** A
  Compose file passing `${LXO_MCP_PAGE_SIZE}` with nothing defined set it to
  an empty string, which replaced the file's value with the default while
  `setup` showed the file as the source. An empty variable now counts as
  not set.
- **A `.env` that is not UTF-8 is refused in one line.** One saved as
  Windows-1252 ended the server, `--version` and `setup` in a traceback,
  and the page of `setup` stayed empty. The server now names the file and
  asks for UTF-8, and `setup` shows the same sentence on its page.
- **Two more settings that cannot work end in one line, not a traceback.**
  A base URL that cannot even be parsed, such as `https://[::1` or one
  with a port that is no number, and a directory starting with `~` in a
  process without a home directory.
- **A `tools.json` saved with a byte order mark is read.** Windows editors
  put one in front, and the policy file then read as broken JSON: every
  tool off, and the saved profiles gone from `setup`. The `.env` was read
  that way already. Importing such a file on the permissions page works
  too.
- **`setup` keeps `export` in front of a setting it rewrites.** A `.env`
  that a shell sources as well, with `export LXO_MCP_PAGE_SIZE=25`, lost the
  word on the first save, although the server reads that form.
- **A relative `--env-file` or `--tools-file` is made absolute at start.**
  `setup` compared it with the absolute paths of the search and warned
  about "another file" that was the same one, and the client arguments it
  shows carried the relative path, which a client resolves against its own
  working directory.
- **A host named in `--allowed-hosts` is allowed behind TLS as well.** Its
  origin was derived as `http://` only, so a browser behind a proxy ending
  TLS, whose `Origin` is `https://`, was refused by the DNS-rebinding guard.
- **`--help` names the Compose service as it is called now**,
  `benethos-lexware-office-mcp:8770`, in its example for `--allowed-hosts`.
- **A setting can be emptied in `setup` again.** The page says an empty
  field means the default, but the empty field was dropped before it was
  saved: the old value stayed, and the page reported success.
- **The account shown in `setup` changes only once a new key is saved.**
  It was taken from the check that runs before saving, so a key that could
  not be written still put its account on every page, beside permissions
  that belong to the old one.
- **The permissions page no longer says the reading tools are ticked
  when a loaded profile or an imported file ticked others.** Without a
  policy file, the note about the suggestion stood above every form.
- **`setup` refuses a log level the server does not know.** `verbose` was
  saved, shown as `INFO` and never took effect, since the server falls back
  to the default rather than refusing to start over a log level.
- **The policy download says what it is.** The page called it exactly the
  file the server reads. It is what the server makes of that file, one flag
  for every tool it knows, which differs from a file edited by hand.
- **A profile name over 60 characters, edited into the file by hand, is
  kept.** Names were cut to 60 on reading, so two that began alike became
  one, and the next save in `setup` kept only the last of them.
- **Two tabs of `setup` saving at once no longer lose one save.** Each
  request reads a file, changes it and writes it back, and two at the same
  time each wrote what they had read. Saves now run one after the other.
- **`setup` names `--tools-file` as the source of the policy file whenever
  it was given.** With `LXO_MCP_TOOL_POLICY` set as well, the badge said
  the environment beside the path the flag had named.
- **Another program's cookie no longer locks `setup` out.** Cookies ignore
  the port, so whatever else runs on `localhost` adds its own, and one with
  a space in its value made `setup` drop the whole header: every request
  got a new session, and every save was refused for a token that did not
  match. The header is read by hand now, and a cookie of the same name
  planted beside the real one no longer wins either.
- **Enter in the name of a new profile creates the profile.** A form sends
  itself with its first button on Enter, which on the permissions page is
  "Rechte speichern", so the policy file was written instead and no
  profile made. Without JavaScript it still is.
- **`setup` shows the HTTP token an environment variable sets.** With
  `LXO_MCP_BEARER_TOKEN` in the environment, the credentials page showed
  the token from the `.env` under the badge "aus: Umgebung", the one a
  client would be refused with. It now shows the token in force and no
  field, as the settings page does for a value the environment holds.
- **Saving the settings of `setup` writes only what changed.** The form
  sends every field, and each was written back and counted, so a save
  that changed nothing rewrote the `.env` and reported settings written.
  It now says that nothing changed, and one setting is "1 Einstellung".
- **A refused key keeps the tick "Ohne Prüfung speichern".** The form
  came back with what was typed and the box cleared, so sending it again
  checked the key against the account after all.

### Changed

- **The pages of `setup` have a frame of their own**: a sidebar, cards, a
  light palette and a dark one that follows the system setting, every text
  colour at 4.5:1 or better. The stylesheet and the script are files now,
  and every answer carries `Content-Security-Policy: default-src 'self'`,
  so no inline style or script runs on these pages. The texts, the
  addresses and the forms are the same. Installing pulls in Jinja2 for
  them, the server never loads it.
- **A form on `setup` that went through answers with a redirect**, and the
  next page shows its message once, so a reload repeats nothing. A refused
  form comes back at once with what was typed, the key excepted, and the
  reason at the top, as a 400. Deleting or overwriting a profile and
  making a new HTTP token ask first.
- **The settings of `setup` have a page of their own**, `Einstellungen` at
  `/settings`, in three cards: the connection, the output, the files. The
  placeholder of an empty field is what leaving it empty means, the
  built-in default unless another setting changes it, rather than the
  value in effect, the log level is a choice rather than free text, and a
  setting an environment variable holds is shown as such and offered as no
  field. The credentials page keeps the key and the HTTP token.
- **The connection test of `setup` sits beside the key** on the credentials
  page and says which account the last test found. The HTTP token is folded
  underneath, open when the server is set to an HTTP transport.
- **The overview of `setup` says where the installation stands** rather
  than listing fourteen settings: the key, the permissions with what they
  cost, the last connection test, each with a tag in a state colour, and
  the first red one as the next step at the top right. The client entry and
  the three files follow, each file by its name, with the full path folded.
- **`setup` asks for a start code.** Every start makes one, and the
  address it prints and opens carries it, so the browser it opens is
  signed in at once. Without it every page shows one field, so another
  program or user on the same machine cannot open the pages through the
  loopback port. After five wrong codes each further wrong one waits, and
  a right one never waits behind them. In a container the address is in
  the log, `docker compose logs setup`.
- **`setup` writes its lines on stderr in the log format, in English**,
  with the time and the level like the server's: the address with the
  start code, the three files it edits, a bind beyond loopback, a port it
  could not open, and how it stopped. They were German lines without either.
  The address is at `WARNING`, so no log level hides it.
- **`setup` can be ended from the page**: *Beenden* in the sidebar, with
  a question first, ends the process as Ctrl+C does. It waits for a save
  in progress, and in a container leaves the `setup` service stopped.
- **The permissions page of `setup` saves from the top right**, beside the
  count and what the ticked tools cost, which used to sit at the end of
  twenty-five rows. The presets come first, then the groups, and the
  legend, the profiles and the policy file follow folded. Each group
  offers the same four choices for itself, beside its heading, where three
  of them used to sit at the far edge of the card.
- **The `version` parameter reads the same in all three update tools.**
  One said "it has changed", two "the record has changed", and each named
  its own record. It is declared once now.
- **`get_sales_document` and `download_document` take a document type as
  `search_vouchers` spells it.** Their description says to copy the
  `voucherType`, which is `creditnote`, `orderconfirmation`,
  `deliverynote` or `downpaymentinvoice` for four of the seven types, and
  the schema took only `credit-note` and the like, so four of seven were
  refused. Both spellings are accepted now, which adds four values to each
  schema.
- **`setup` listens on port `8771` by default**, one above the HTTP
  transport's `8770`, as the Compose files already publish the two. Both
  used `8770`, so `setup` beside a server on its default port ended with
  "in use". `--port` still picks another.
- **The documentation and `containers/production/` name the image
  `ghcr.io/benethos-hub/benethos-lexware-office-mcp`**, which 0.4.2
  introduced and which alone carries this release. Downloading the
  production folder again moves an installation over, and its volumes stay.
- **Every release from 0.2.0 is under the new image name**: 0.2.0 to
  0.4.1 and their minor lines were copied over with the same digest, so a
  pinned tag can move to the new name without pulling different bytes.
- **The container image is built on current dependencies**: pydantic
  2.14.0 with pydantic-core 2.50.0, opentelemetry-api 1.45.1,
  platformdirs 4.12.4 and pycparser 3.1 in the lockfile the image is built
  from. An installation from the index resolved them already. The tool
  list and a refused call reach a client byte for byte as before, over
  both protocol versions, and an argument the schema rejects now links
  pydantic's 2.14 documentation. typer, tomli and iniconfig moved in the
  development environment only.
- **The container image is built on the current `python:3.14-slim`
  base**, rebuilt upstream on 2026-10-06 with its system packages of that
  day. Python stays at 3.14.8.

### Removed

- **The image is no longer published as
  `ghcr.io/benethos-hub/lexware-office-mcp`**, as 0.4.2 announced. Its
  tags up to 0.4.2 stay, `:0.4` and `:latest` included, and no release
  after 0.4 reaches them. `ghcr.io/benethos-hub/benethos-lexware-office-mcp`
  carries every release from 0.2.0 on.
- **The address `/export` of `setup` is gone.** No page linked it, and
  without a policy file it answered a download with every tool off, which
  reads like a file somebody wrote. *Rechtedatei herunterladen* on the
  permissions page is the download.

## [0.4.2] - 2026-10-08

The container files move into `containers/`, where the production folder
runs the published image without a clone of the repository, and the
restart on a changed `.env` that the image relies on loses nothing any
more. No change to any tool, parameter or answer. **If you run the
Compose file from the repository root**, it is gone: see the Compose
entry below, the volumes carry over.

### Fixed

- **A setting saved in the first seconds after a start reaches the
  server.** With `LXO_MCP_EXIT_ON_CONFIG_CHANGE`, as in the image, the
  watch took the `.env` as it found it two polls into the start, so a save
  in those two to four seconds - a key entered while the container was
  coming up - was taken as the starting state and never ended the process,
  which kept running without it. The watch now compares with the file as
  the settings were read from it.
- **An open stream no longer keeps an HTTP server running indefinitely**
  once it was asked to end, by a changed `.env`, Ctrl+C or `docker stop`.
  It waits five seconds for open connections, then closes them, and a
  client reconnects to the new process. Over `sse` a client holding its
  stream open had kept the old process, and the old settings, alive.

### Changed

- **The image is published under the package's name as well**:
  `ghcr.io/benethos-hub/benethos-lexware-office-mcp`, beside
  `ghcr.io/benethos-hub/lexware-office-mcp`. Both carry the same image.
  The old name gets the 0.4 patch releases and none from 0.5.0 on, its
  `:latest` included, so move to the new one at your next update.
- **The Dockerfile moved to `containers/images/lexware-office-mcp/`.** A
  build of your own names it, still from the repository root:
  `docker build -f containers/images/lexware-office-mcp/Dockerfile .`
  The image it builds is the same.
- **Compose moved into `containers/`, in two folders, and the root
  `compose.yaml` is gone.** `containers/production/` runs the published
  image at the version `LXO_VERSION` names in an `.env` beside it, made
  from `.env.example`, and needs nothing else from the repository. It
  keeps the project name of the root file, so its volumes carry over with
  the key, the token and the tools: `docker compose up -d` there replaces
  the container and keeps them. `containers/development/` builds from the
  checkout under a project of its own, on `127.0.0.1:8780` and `8781`,
  with volumes of its own. Switching to the published image by commenting
  lines is no longer needed.
- **The container runs hardened under Compose**: a read-only root file
  system, `/tmp` in memory, no Linux capabilities and `no-new-privileges`.
  It writes nothing but its volumes and `/tmp`, so nothing it does changes.
  The README's `docker run` examples carry the same flags.

## [0.4.1] - 2026-10-05

A patch release for the container image, which is built from the
lockfile and had fallen behind it. No change to any tool, parameter or
answer. An installation from the index resolved most of this already.

### Changed

- **The container image is built on current dependencies**:
  cryptography 50.0.2, whose wheels carry OpenSSL 4.0.3, pypdfium2
  5.14.0 with PDFium 156, platformdirs 4.12.3 and rpds-py 2026.9.1 in
  the lockfile the image is built from. An installation from the index
  resolved them already. mypy, ruff and python-dotenv moved in the
  development environment only.

- **MCP SDK 2.3.0.** The tool list, a refused call, an argument the
  schema rejects and an unknown tool reach a client byte for byte as
  before, over both protocol versions. The answer to `initialize` no
  longer carries an empty `experimental` capability.

- **The container image runs Python 3.14.8**, on the current
  `python:3.14-slim` base with its system packages, and is built with
  uv 0.12.23. Both are pinned by digest, so the image moves only when
  that pin does.

## [0.4.0] - 2026-09-30

A minor release, because an existing installation can trip over four of
these: the download directory is cut down to its newest 100 files on the
first start, an API key or bearer token with a character no HTTP header can
carry now stops the start, `create_contact` and `update_contact` refuse a
field the contact's kind has no place for, and every log line has a new
time format and shorter source names, which anything parsing the log will
notice. Each of them says what happened, on stderr or in the tool's answer.

### Security

- **A key the configuration interface is checking is never shown back.**
  A key typed into the form was tried before it was known as a secret, and
  one with a line break or a NUL in it made the HTTP library refuse the
  header and quote it, so the page showed `Bearer` and the key. It is
  registered before it is tried, and a secret is also redacted where a
  message quotes it escaped, as bytes.
- **The configuration interface no longer claims a `0.0.0.0` bind is
  safe.** The warning at its start said the pages answer only when called
  as `127.0.0.1` or `localhost`, and the 0.3.0 entry said such a bind does
  not answer the network. The check reads the `Host` header, which the
  caller writes, so it stops DNS rebinding in a browser and nothing more.
  The warning now says that whoever reaches the port can open the pages
  and change the key, and to use `--host 127.0.0.1` outside a container.

### Changed

- **The download directory keeps the last 100 documents.** Older downloads
  are deleted when the server starts and after each download. Every document
  is still in Lexware Office, so one that is needed again is downloaded
  again. Nothing was ever deleted before, so an existing directory is cut
  down to its newest 100 files on the first start. `LXO_MCP_KEPT_DOWNLOADS`
  sets the number, and `0` keeps everything. It applies to the default cache
  directory, and to a directory named by `LXO_MCP_DOWNLOAD_DIR` only when it
  is set as well. Only a file named the way a download is named is counted
  or deleted, so a space, an umlaut or an extension such as `.docx` keeps a
  file of your own out of it. The configuration interface shows and edits
  it beside the download directory. The container image sets it to 100 for
  its `/downloads` volume. `read_download` and a resource read for a download
  that is gone say that it may have been removed and to download it again.
- **The resource list names the same newest downloads**, newest first, where
  it named every file in the directory in name order. It is read from the
  directory at the moment a client asks, so a file that is gone is gone from
  the list at once, and a server start no longer reads the whole directory.
  A download that finds its unchanged file already on disk counts as new.
- **`compose.yaml` caps what Docker keeps of the logs**: five files of 10 MB
  per service, the oldest dropped first. The server wrote a line for every
  HTTP request, refused ones included, and at `DEBUG` still does, see below.
  Docker kept all of it for as long as the container existed, restarts
  included. The README's `docker run` example sets the same cap.
- **A search term no longer reaches the log.** At `INFO` httpx wrote every
  API request with its whole URL, so a `search_contacts` left the name or
  email address it looked for on stderr, and in a container's log for as
  long as Docker kept it. `LXO_MCP_LOG_LEVEL` now sets the level of this
  server's own lines only. httpx, httpcore and the MCP SDK stay at
  `WARNING` whatever it says, and there is no setting to lower them.
- **Over HTTP, uvicorn's line per request moved from stdout to stderr**, and
  lost its query string. At `INFO` it appears only for a refused request,
  one answered with 400 or above, which carries the client address that
  tried. `DEBUG` shows every request.
- **uvicorn's lines are named `uvicorn`, and its request line `http`**,
  where they carried the logger names `uvicorn.error` and `uvicorn.access`.
  The first made an ordinary start read like a failure.
- **A line's time is ISO 8601 with milliseconds and the offset**,
  `2026-09-30T13:58:50.597+02:00` where it was `2026-09-30 13:58:50,597`
  without saying which zone, and the level is padded to eight characters so
  the sources line up.
- **At a terminal a line is coloured**: the time dimmed, the level in a
  colour of its own, the source in cyan. Only when stderr is a terminal and
  `NO_COLOR` is not set, so a client's log, a container log and a file get
  the plain line as before. uvicorn's request line reads `POST /mcp 401
  Unauthorized 10.0.0.7:5555` there, the status in the colour of its class
  and the client dimmed.
- **The start names the `.env` it read**, `Settings from <path>`, or says
  that none was found and the settings come from the environment and the
  defaults. Only the policy file was named before, so which of the
  searched places had supplied the settings was not to be seen.
- **The first line says which version started over which transport**, and a
  line at `INFO` says when the tool list changed and how many clients were
  told. A broken policy or profile file is named with the reason it could
  not be read - the error's class, and the system's reason or the position
  in the JSON - rather than with the error's whole text.
- **Every API call is a line of this server's own at `DEBUG`**, in place of
  the one httpx wrote: method, path, status, milliseconds, which attempt,
  and how long it waited for the rate limiter. The path shows resource names
  and ids and nothing else. A retry, the circuit breaker holding requests
  back and a rejected API key are each a `WARNING`.
- **Every tool call is a line at `INFO`**: what it read or wrote, how many
  API calls it made and how long it took - `search_contacts read 12 rows in
  1 API call, 230 ms`, `create_contact wrote <id> (version 0) in 1 API
  call`, `create_sales_document wrote <id> (version 1, finalized)`. A line
  names the record by its id, a list by its count of rows and a download by
  its size, and never carries an argument, an answer or a file name. A call
  that was refused or failed is a `WARNING` naming the error's class, and
  for a refusal by the API its status and error codes: `update_voucher
  refused: ConflictError 406 version: invalid_value`. Arguments that do not
  match a tool's schema are named by field.
- **The configuration interface leaves a trace of what it changed.** Saving
  the API key, the bearer token, a setting, the tool policy or a profile is
  a line on stderr, and switching on a tool that can write is a `WARNING`
  that names it. So is a request one of its guards refused, and a file it
  could not write. The key, the token and a setting's value are never in a
  line, only which setting changed. The pages keep no request log.
- **The container image is built on current dependencies**: sse-starlette
  3.5.0, PyJWT 2.15.1 and platformdirs 4.12.2 in the lockfile the image is
  built from. An installation from the index resolved these already.

### Fixed

- **An API key or a bearer token with a character no header can carry is
  refused where it is set.** A zero-width space or a space copied along with
  the key made every request fail to encode, which reached the model as a
  crash, and the configuration interface's check ended without an answer.
  The server now refuses such a value at start, naming the setting and never
  the value, and the interface refuses it before trying or writing it.
- **A policy file named with `--tools-file` stays marked as named** in the
  configuration interface after a save. Saving anything read the settings
  again, and the badge switched to "Suche" although the file had not
  changed.
- **JSON nested deeper than Python's stack is an unreadable file**, not a
  crash: an imported policy in the configuration interface, the policy file
  a server reads, which then enables nothing as for any broken file, and
  the saved profiles.
- **A security token with a character outside ASCII is refused** by the
  configuration interface like any other wrong token, where it ended the
  request without an answer.
- **Deleting a profile the configuration interface cannot write is
  reported** on the page, as saving and overwriting one already were, where
  the browser got a dropped connection.
- **An update retried after a lost answer no longer blames somebody
  else.** When the first attempt went through and only its answer was
  lost, the retry was refused as stale and the model was told the record
  had changed since it was read - which invites applying the same change
  again. It now says the first attempt was most likely carried out, and to
  check the record before sending the change again.
- **The tool policy and the saved profiles are written whole or not at
  all**, the way the `.env` already was. They were written in place, and a
  running server that reads the policy the moment it changes could catch it
  half-written, fall back to nothing enabled and tell its clients twice. A
  new policy or profiles file is readable by its owner only.
- **A text line in `create_sales_document` needs only its text.** The
  schema demanded a quantity, a unit, a price and a tax rate for every
  line, and a text line then dropped all four, so the model had to invent
  values that went nowhere. They are optional in the schema now, and a
  priced line without one of them is refused before any request, naming
  what is missing.
- **`create_contact` and `update_contact` refuse a field the contact has
  no place for.** A VAT id or a tax number on a person, or a first name or
  a salutation on a company, was left out of the request, and the call
  reported success with nothing of it stored. It is now a validation error
  naming the field, before any request.
- **An answer that cannot be decoded is a clean failure.** A response
  announcing a compression its body did not have escaped as a crash, so
  the model was told only which tool failed, and after a write not that its
  outcome was unknown. It is now handled like a lost connection: a read is
  retried, and a create says the record may or may not exist.
- **A `Retry-After` is waited out in full.** The random spread that keeps
  retries apart was applied after it, so `Retry-After: 7` could be retried
  after three and a half seconds, early enough to be refused again. The
  spread now shortens only the server's own backoff.
- **Saving in the configuration interface no longer ends without an
  answer** when the `.env` already held a value the server refuses. The key
  or the token was written, reading the settings back failed on the other
  value, and the browser got a dropped connection. The page now says it was
  written and quotes why the server would refuse the file.
- **On Windows, `setup` no longer starts on a port already in use.** It
  bound the port anyway, and the browser kept talking to whatever had it
  first - an interface started earlier, or another program - which then
  received the key typed in. A taken port now ends `setup` with one line
  that says so and suggests `--port`.
- **Ctrl+C ends in one line and exit code 130, not a traceback.** Over
  HTTP, uvicorn shut down cleanly and then raised the interrupt again, and
  stdio ended in it as well, so stopping the server by hand printed a
  `KeyboardInterrupt` traceback that read like a crash. It now writes
  `Stopped by an interrupt` and exits with 130. `docker stop` and systemd
  were never affected.
- **`LXO_MCP_LOG_LEVEL` and `--log-level` take effect.** They were ignored:
  the MCP SDK put a handler of its own on the root logger when the server
  module was imported, before the setting was read, so the level stayed at
  the SDK's `INFO` whatever it said, and every line was wrapped to the width
  of a console. That handler is no longer left in place, whichever kind the
  SDK installed, and each line appears once, on one line.

## [0.3.0] - 2026-09-27

A minor release, because an existing installation can trip over four of
these: a policy file with `"true"` as a string, an `http://` base URL, a
`LXO_MCP_PDF_PAGES` above 100, and a configuration interface reached under a
name other than `127.0.0.1`, `localhost` or `::1`. None of them fails
silently: each is named on stderr or refused with a message that says what
to change.

### Security

- **Only JSON `true` enables a tool in the policy file.** A value was read
  with `bool()`, so `"create_voucher": "false"` - a non-empty string -
  switched the tool on. Anything but `true` is now off, and a value that is
  not a boolean is named on stderr. The configuration interface reads an
  imported file by the same rule.
- **Downloads are resources only while a download tool is enabled.** Every
  file in the download directory was listed and readable over
  `resources/list` and `resources/read` even with a policy that enabled
  nothing. Now they answer only while `download_file`, `download_document`
  or `read_download` is on, and a symbolic link in the directory is never
  published.
- **The configuration interface checks the port and issues its own tokens.**
  A form post was accepted from any loopback page, and the session cookie was
  accepted whatever its value. Because cookies are not scoped by port, a page
  served by another local program could set the cookie, submit a form, point
  the API base URL at its own host and have the connection test send the key
  there. Now `Origin` has to name this page's host and port, and only a token
  this process issued counts.
- **The configuration interface answers only to a loopback name.** A page
  whose `Host` is not `127.0.0.1`, `localhost` or `::1` is refused, so DNS
  rebinding cannot read the pages - bearer token included - and a `--host
  0.0.0.0` bind outside a container does not answer the network. Every
  response carries `Cache-Control: no-store`.
- **A line break in a setting is refused rather than written.** A value
  carrying `%0A` from a form ended its line in the `.env`, and what followed
  became a setting of its own - `LXO_MCP_API_KEY` included, unchecked. The
  `.env` is now written to a temporary file and moved into place, and a new
  one is created readable by its owner only. An existing file keeps its
  permissions.
- **New setting `LXO_MCP_UPLOAD_DIR`: the one directory the upload tools may
  read from.** `upload_file` and `attach_file_to_voucher` take a path from
  the model and read any file the process can read with an accepted
  extension. With the setting, a file has to resolve inside that directory
  or is refused before any request. Unset, nothing changes, and the README
  now says so plainly.
- **Smaller hardening.** The configuration interface refuses a form body over
  1 MiB or with a nonsense `Content-Length` without reading it, and sends
  headers that keep its pages out of frames and out of `Referer`.
  `get_deeplink` encodes the id, so a slash or `?` in it can no longer point
  the link at another page of the web app. The HTTP transport closes a
  websocket before accepting it and passes no scope but `lifespan` unguarded.
- **An id can no longer steer a request to another endpoint.** Ids were put
  into request paths as the model sent them, so `x/../../articles/y` could
  turn an update of a contact into one of an article, and the same for a
  delete. Every id is now percent-encoded into its own path segment, and
  `.`, `..` or an empty id is refused before any request.
- **`LXO_MCP_BASE_URL` and `LXO_MCP_APP_BASE_URL` must be `https://`.** The
  server refuses to start otherwise, and the configuration interface refuses
  to save one.

### Fixed

- **`read_download` rendered PDF pages with red and blue swapped.** PDFium
  hands out BGR and the PNG declared RGB, so the red stamp on a dunning
  letter came out blue.
- **A write whose answer cannot be read is reported as an unknown outcome.**
  An empty, HTML or non-object body on a successful create, update or upload
  escaped as a plain exception, so the model was told only that the tool
  failed - an invitation to try again and make a second record. It now says
  the request may have been carried out and to check before retrying.
- **A `Retry-After` longer than eight seconds ends the call instead of
  stalling it.** The header was honoured without a limit, inside the tool
  call: `86400` held it for a day and `inf` for ever. Up to eight seconds it
  is still honoured, beyond that the call answers that it was rate limited.
- **A `.env` saved with a byte order mark is read correctly.** Windows
  editors write one, and it became part of the first key, so an
  `LXO_MCP_API_KEY` on line one was not found. A rewrite through the
  configuration interface drops the mark.
- **A setting that appears twice in the `.env` is rewritten everywhere.** The
  configuration interface replaced the first occurrence while the server
  reads the last, so a key reported as checked and saved was never used.
- **A missing `version` is no longer reported as a changed record.** In the
  `IssueList` shape the API names it `missing_entity`, and the model was
  told to read the record again - which does not help when the request
  simply did not carry one.
- **A file that cannot be written or read is an answer, not a crash.** A full
  disk, a download directory owned by someone else, a locked receipt or too
  many files of one name reached the model as a bare tool failure. The
  download and upload tools now say what the system refused, without a path.
- **`LXO_MCP_DOWNLOAD_DIR` expands `~`**, as `LXO_MCP_TOOL_POLICY` always
  did. `~/Belege` created a folder literally named `~`.
- **`nan` and `inf` are refused as numbers.** `LXO_MCP_RATE=nan` let no
  request through ever, and `inf` switched the rate limiter off. The server
  now refuses to start with either, as it does with any other bad number.
- **A bad setting no longer breaks `--version`, `--help` or `setup`.** The
  server was built from the environment the moment its module was imported,
  so one bad value ended every command with a traceback. Starting the server
  with one now ends in a single line naming it.
- **Each server answers to its own policy file.** There was one policy per
  process, set by whichever server was built last, and every call guard read
  that one.
- **Downloading an unchanged document again no longer logs a warning** on
  stderr every time.
- **A timeout ends a run of rate limits.** The breaker that pauses after three
  429s in a row counted across a network failure, so two 429s either side of
  a timeout paused the server for thirty seconds.
- **`delete_article` no longer reports a deletion it made as not found.**
  When the first attempt's answer was lost and the retry found nothing, the
  404 was passed on - as if the article had never existed.
- **`read_download` finds a file under the name it is listed by.** A file
  put into the download directory by hand, such as `my invoice.pdf`, was
  offered as a resource under its own name and then looked up under a
  sanitized one, so it could be listed but not read. A percent-encoded name
  is found too.
- **A download named like a Windows device is saved under another name.**
  `CON.pdf` or `LPT1.pdf` from the API is the console or a printer port on
  Windows, not a file, and is now saved as `_CON.pdf`.
- **Two downloads at once can no longer overwrite each other.** A name was
  checked and then written, so two downloads could both find it free. The
  file is now created exclusively.
- **Rendering a PDF no longer holds up every other call.** `read_download`
  rendered on the event loop, so a long document stalled the whole server
  for as long as it took. Rendering and file access now run in a worker
  thread.
- **`read_download` renders at most 100 pages.** `max_pages` accepts up to
  100, `null` means every page up to that, and `LXO_MCP_PDF_PAGES` above 100
  is refused. `pages` and `pagesShown` still say what was left out.
- **A process with no home directory says what to set.** With `HOME` unset
  and no password database entry for the uid, platformdirs 4.12 raises
  instead of answering a relative `~/.config/...`, and the server ended in a
  traceback. Now a configuration file in the working directory or a checkout
  is still found, and where none exists the server says in one line to set
  `HOME` or to name the files with `--env-file` and `--tools-file`. A
  download asks for `LXO_MCP_DOWNLOAD_DIR` in the same case.
- **`update_contact` replaces the email address and the phone number.** The
  new value was filed under `business` or `private` beside the old one, so a
  contact whose address sat under `office` ended up with two. It now replaces
  what the contact had, and a contact that used one category keeps it.
- **`update_voucher` keeps the totals when no line changes.** They were
  added up again from the lines on every update, which for a voucher made
  from an upload, holding no lines yet, meant a total of zero. Now they are
  worked out only when `items` is passed, and otherwise sent as read.
- **`search_articles` and `get_recurring_templates` follow
  `LXO_MCP_PAGE_SIZE`.** Both asked for 25 rows whatever it said. Articles
  still ask for at least 25, the least that endpoint accepts.

### Changed

- **Dependencies refreshed**: httpx2 and httpcore2 2.13.1, starlette 1.7.0,
  uvicorn 0.54.0, pyjwt 2.15.0, platformdirs 4.12.0, idna 3.20,
  opentelemetry-api 1.45.0 and ruff 0.16.9. No change to any tool, parameter
  or answer.
- **`get_sales_document` tells a draft by `voucherStatus`.** Its description
  pointed at the missing `files.documentFileId`, which Lexware has marked for
  removal on every sales document type. The answer itself is unchanged.

### Added

- **`update_voucher` takes `use_collective_contact`.** A voucher could be
  moved to a named contact but not back to the collective one, which only
  `create_voucher` could choose. Passing it together with `contact_id` is
  refused before anything is sent.
- **`search_vouchers` takes `voucher_number`.** It finds a document by its
  number in one call, sales documents included, which until now only
  `get_voucher` could do and only for bookkeeping vouchers. The number is
  matched in full, ignoring case.
- **`search_vouchers` sorts by number, creation and last change too.** Its
  description said the API sorts on the voucher date and nothing else, and
  `sort` offered only that. The API honours `voucherNumber`, `createdDate`
  and `updatedDate` as well, each way round.
- **`update_voucher` can book an unchecked voucher.** A receipt sent with
  `upload_file` arrives `unchecked`, and could be filled in but never
  booked: the update left it unchecked. `finalize`, together with `confirm`,
  now moves it to `open`. It is refused for a voucher in any other state
  before anything is written.

## [0.2.4] - 2026-09-14

### Changed

- **MCP SDK raised to 2.2.0**, from 2.1.1. Over stdio nothing a client sees
  moves: the tool list, the `initialize` answer, a delivered error message and
  a rejected argument were captured on both versions and are byte-identical.

  **Over HTTP, an idle session now expires after 30 minutes.** The SDK closes a
  streamable-HTTP session with nothing in flight for that long, and the
  client's next request is answered 404 and has to initialize again. A client
  that keeps its GET stream open is not affected, and neither is stdio, which
  has no sessions. This is the SDK's new default and it is kept: a session a
  crashed client left behind no longer lives until the server does.

- **Dependencies refreshed**: uvicorn 0.53.0, anyio 4.15.1 and sse-starlette
  3.4.11 in the HTTP transport, pyjwt 2.14.0, plus coverage and ruff to their
  current releases. No change to any tool, parameter or answer, and the tool
  list a client receives is byte-identical.

## [0.2.3] - 2026-09-02

### Fixed

- **Error messages reach the model again on MCP SDK 2.1.** The SDK sorts a
  failing tool call by the type of what was raised: its own `ToolError` is a
  failure the server anticipated and its message is handed to the model, while
  anything else counts as a crash and the model is told only `Error executing
  tool <name>`. This server's error classes derived from plain `Exception`, so
  on 2.1 every message it sends - no API key configured, key rejected, record
  not found, rate limit, tool not enabled for this installation - was replaced
  by that one sentence. They now derive from the SDK's class.

  This affected installations of 0.2.2 and earlier, not only this checkout:
  the declared range is `mcp>=2.0.0,<3`, so anyone installing after the SDK's
  2.1.0 release resolved to it and lost the messages. Measured over real stdio
  against 2.1.1, both before and after.

### Changed

- **MCP SDK raised to 2.1.1**, from 2.0.0. The tool list a client receives is
  byte-for-byte unchanged, and so is its size. Two behaviour changes come with
  it: the error sorting above, and a crash inside a tool no longer puts the
  exception's own text on the wire.

- **Dependencies refreshed**: cryptography 50.0.1, platformdirs 4.11.7,
  pydantic 2.13.5, and click, coverage, ruff and typer to their current
  releases. No change to any tool, parameter or answer.

## [0.2.2] - 2026-08-23

### Removed

- **`create_voucher` no longer takes `unchecked`.** The API stopped accepting
  it. It worked on 2026-08-20 and on 2026-08-23 the same call is refused with
  `voucherStatus: invalid_value`, across three voucher types - so every call
  setting the flag now fails. A voucher is booked as it is created and no
  status can be asked for.

  To record a receipt for review rather than book it, use `upload_file`: it
  files the document as an unchecked purchase invoice, which still works.

### Changed

- **`create_voucher` requires `voucher_number`.** The API refuses a voucher
  without one, for all four types, with `voucherNumber: missing_entity`. It
  was optional, so a call that omitted it spent an API request to be told no.
  Requiring it in the schema means the caller finds out before anything is
  sent.

- **The package now says Beta rather than Alpha** on the package index. What
  it claims is that the surface has stopped moving: twenty-five tools built
  and each exercised against a live account, two transports, a container
  image, and every release so far additive or a correction. It is not a claim
  that this is an official Lexware product, which it is not, or that a
  release cannot break something.

### Fixed

- **`--env-file` now reads that file and no other.** Its help has always said
  "instead of looking for one", and it did not: the named file was read
  *after* every file the search found, so a setting missing from it was still
  supplied by whatever else happened to be on the machine. Pointing at a file
  is now what it appears to be.

  The search behind it follows the same rule: the highest-precedence `.env`
  that exists is the file, and the ones below it are not read. That half was
  deliberate before and is a decision rather than a defect - one rule for both
  configuration files, since `--tools-file` and the policy search never
  combined anything either.

  A real environment variable still beats whatever the file says, so a
  container can pass its transport settings while the key lives in the mounted
  file.

  **This can change what your server reads.** If a setting of yours lives in a
  lower-precedence file - a per-user `.env` under a checkout that has its own,
  or anything alongside `--env-file` - it no longer applies. Put every setting
  you need into the one file that wins. The configuration interface names that
  file on the overview, and now says so explicitly when it is editing a `.env`
  that a server would not read.

## [0.2.1] - 2026-08-23

### Changed

- **The container image runs Python 3.14** instead of 3.13, which is the
  newest version this package supports and is tested against. It reaches the
  image only — an installation from the package index uses whatever Python it
  is installed into, unchanged at 3.11 or newer.
- **Locked dependencies refreshed** — one patch release, `ruff` 0.16.3 to
  0.16.4. It reaches the development environment and CI only: the declared
  ranges in `pyproject.toml` are unchanged, so an installation from the
  package index resolves exactly as before, and the container image installs
  without the development extra.

## [0.2.0] - 2026-08-22

### Added

- **Every tool now carries the MCP annotations**, so a client can tell a
  reading tool from a writing one without parsing prose: `readOnlyHint` on
  every read tool, `destructiveHint` false for a create and true for an update
  or a delete, `idempotentHint` saying that a second create is a second record
  while a repeated update or delete is not, and `openWorldHint` false on the
  two tools that answer without reaching the API. They are derived from the
  same classification the policy file is written against, and they decide
  nothing: the file remains the only gate.
- **An HTTP transport**, `--transport streamable-http` or `sse`, beside the
  stdio one that stays the default. `--host`, `--port`, `--path` and
  `--allowed-hosts` configure it, or `LXO_MCP_TRANSPORT`, `LXO_MCP_HTTP_HOST`,
  `LXO_MCP_HTTP_PORT`, `LXO_MCP_HTTP_PATH` and `LXO_MCP_ALLOWED_HOSTS`.
- **A bearer token in front of it, which is not optional.** Every HTTP request
  must carry `Authorization: Bearer <token>` from `LXO_MCP_BEARER_TOKEN`, and
  without one the server refuses to start an HTTP transport at all. stdio is
  untouched: there the client owns the process and nothing else can reach it.
  The SDK's DNS-rebinding guard checks `Host` and `Origin` on top, with the
  loopback names always allowed and `--allowed-hosts` adding a container or a
  proxy name.
- **A container image and a Compose file.** `docker compose up -d` serves the
  streamable-HTTP transport on `127.0.0.1:8770`, with the `.env`, the policy
  file and the saved profiles in a `config` volume and downloads in another.
  The image binds `0.0.0.0` because a process on the container's own loopback
  cannot be reached through a published port at all — who may reach it is
  decided by the host-side publish.
- **The configuration interface as a second container, behind a profile.**
  `docker compose --profile setup up -d` puts it on `127.0.0.1:8771` against
  the same volume, and a plain `up` leaves it out. It has no login and it
  takes an API key, so it is meant to be started for the minutes it is needed
  and stopped again.
- **`LXO_MCP_EXIT_ON_CONFIG_CHANGE`**, which ends the process when the
  settings file changes so that whatever started it starts it again. Settings
  are read once, at startup, and this is what lets a key saved in the browser
  reach a running server without anyone opening a terminal. Off unless asked
  for, since ending is the whole of it where nothing restarts it. The image
  switches it on.
- **The HTTP token is generated and managed where it is used.** A server
  told to (`LXO_MCP_GENERATE_BEARER_TOKEN`, which the image sets) makes one
  on first start — thirty-two random bytes into the settings file — so a
  container needs no secret typed before it runs, and none is baked into the
  image where every copy would share it. The configuration interface shows
  it, saves a typed one and generates a fresh one on request. It refuses an
  empty one: blank means unchanged for the API key, whose field is blank by
  design, but the token field shows what is in force, so blank there could
  only mean a server that stops serving.
- **The package declares its types** (PEP 561). Code that imports this
  package now gets its annotations checked instead of skipped - a type
  checker ignores every annotation in an installed package that carries no
  `py.typed` marker, however completely it is annotated.
- **The image is published**, so a container no longer means cloning this
  repository and building one. A release pushes
  `ghcr.io/benethos-hub/lexware-office-mcp` for `linux/amd64` and
  `linux/arm64`, tagged with the version, the major.minor line and `latest`.
  `compose.yaml` carries the two commented lines that switch it from building
  to pulling, and that file is then all you need from here.
- **`setup` can bind an address other than loopback**, with `--host`. A
  container has to: a process on the container's own loopback cannot be
  reached through a published port. It says on stderr when it binds anything
  else, because the pages still have no login.

### Changed

- **The server's instructions** now say what holds across tools rather than
  only how to find an id: that a tool without `readOnlyHint` changes real
  books, that `get_profile` names the company before the first write of a
  session, that a create cannot be repeated safely, and that every call spends
  from one budget shared by all endpoints. They are sent once per session
  rather than with every request, which is what makes the room affordable.

## [0.1.0] - 2026-08-22

The first release. Everything below is what it contains.

### Added

- **`get_profile`** — the first tool. Shows which Lexware Office account the
  server is connected to: organization, company name, tax setup, small-business
  status and the enabled business features. Doubles as the connection check,
  and costs one API call. The email address of the user who created the
  account, which the API returns alongside, is dropped rather than handed on.
- **`search_contacts`** — find customers and vendors by part of their name,
  part of an email address, their customer or vendor number, or their role.
  Returns one page of short rows with the contact id, name, customer and vendor
  numbers and one way to get in touch, plus the page information needed to ask
  for the next page. `page` and `size` are the caller's to set, and one call
  fetches one page: walking every page would spend a rate limit that covers the
  whole account. Costs one API call.
- **`get_contact`** — one contact in full by id, including billing and shipping
  addresses, all email addresses and phone numbers, the roles with their
  numbers and the `version` an update will have to send back. Costs one API
  call.
- **`create_contact`** — create a customer or vendor. Takes the name, the
  roles, and optionally an email address, a phone number, a billing and a
  shipping address, tax details and a note. Returns the new id and version.
  The customer and vendor numbers are assigned by Lexware, so read the contact
  back if you need them. Costs one API call
  that is never retried: a repeated create is a second contact nobody asked
  for.
- **`update_contact`** — change an existing contact. Only the fields you name
  are changed, everything else stays as it was. This costs two API calls
  rather than one, because the API replaces a record instead of patching it,
  so the current contact is read first and the change is laid on top. Without
  that, an update naming only a new email address would empty out the
  addresses, the note and everything else. It needs the `version` from your
  last read, and if the record changed in between the update is refused before
  anything is sent. Enable it in `tools.json` first.
- **`search_vouchers`** — the way into the books. Filter invoices, credit
  notes, quotations, delivery notes and bookkeeping vouchers by type, status,
  contact, date range, and by whether anything is still open or overdue.
  Returns short rows with the id, number, dates, contact, total and open
  amount. Costs one API call per page. This is the only way to find a document
  at all, so any question about what a customer owes starts here.
- **`get_voucher`** — one bookkeeping voucher in full, with its lines, posting
  categories, tax type and `version`. Takes either the Lexware id or the
  number printed on the document, because the voucher list cannot search by
  number. A number matching several vouchers is reported with their ids rather
  than guessed at. Costs one API call.
- **`get_payments`** — whether a voucher has been paid, what is still
  outstanding, and the individual payments recorded against it. An open amount
  of 0 is reported rather than dropped, because it is the answer. Costs one
  API call. Vouchers that have not been booked yet have no payment
  information, and the API says so rather than returning zeros.
- **`create_voucher`** — record a bookkeeping voucher. Takes the type, date,
  tax type and lines, each line naming the posting category it books to. The
  totals are added up from the lines unless you state them. Pass `unchecked`
  to record an entry that still needs review instead of booking it straight
  away. Costs one API call that is never retried, and **the API cannot take
  it back**: there is no call here that deletes a voucher, so correcting one
  is a job for the web app.
- **`update_voucher`** — change a recorded voucher. As with `update_contact`,
  only the fields you name change and the rest is carried over, at the cost of
  a second API call. Enable it in `tools.json` first.
- **`download_file`** — save a stored file, such as an uploaded receipt, to
  the download directory on the machine the server runs on. Reports it two
  ways: the **path** it was written to, which is what you want when the client
  shares that machine, and a **resource URI**, which the client can read to
  get the bytes wherever the server is. The file itself never travels inside
  the tool result — base64 costs roughly 1.37 times the file size in context,
  is spent whether or not anyone wanted the file, and no model can read a PDF
  anyway. An existing file is never replaced: a second download of the same
  document is saved beside the first with a counter in its name. Costs one API
  call.
- **A link into the web app is `get_deeplink`'s job alone.** A download
  reports where the bytes are and nothing else. The link is one tool call
  away, costs no API call, and is the route that works when a client can
  display neither the file itself nor a resource link: hand it to a person and
  they open it in a browser.
- **Downloaded files are offered as MCP resources.** Every download this
  server performs is registered under a `lexware://download/...` URI and
  appears in the resource list, so a client that does not share a filesystem
  with the server can still fetch the bytes. Registered per file, so each
  carries its own content type and only what was actually downloaded is
  reachable.
- **A download URI keeps working after the server restarts.** The resource
  list is filled from the download directory as the server starts, so a URI
  from an earlier session still resolves. Previously only the running process
  knew about its own downloads, and every other URI answered "Unknown
  resource" even with the file sitting on disk. Note that a download made
  *during* a session still cannot be announced: the server has no way to tell
  a client its resource list changed, which is what `read_download` is for.
- **The same file is never downloaded twice into two copies.** Saving still
  refuses to overwrite a file whose contents differ, but a file whose contents
  are identical is reused instead of being written again beside the first.
- **A download link survives a restart of the server.** `read_download`
  resolves the file from the download directory rather than from a registry
  that only lives as long as the process, so a URI handed out earlier keeps
  working.
- **`read_download`** — put a downloaded file into the answer, for clients
  that do not follow resource links. Claude Desktop is one of them, so this is
  the route that always works. What comes back depends on the file: **XML
  arrives as text**, which makes an XRechnung readable and its amounts usable,
  **a PDF arrives as pictures of its pages** since no client will display an
  embedded PDF, images arrive as images, and anything else as an embedded
  binary for the client to handle. A PDF is rendered to its first ten
  pages by default, which `max_pages` raises, lowers, or lifts entirely by
  being set to null. The answer reports how many pages the document has beside
  how many were rendered, so a limited read never looks complete.
- **`LXO_MCP_PDF_PAGES`** sets that default for an installation, for a machine
  on a tighter context budget. It is named apart from `LXO_MCP_PAGE_SIZE` on
  purpose: that one counts rows of a search result, this one counts sheets of
  a document. The value in force is reported in the tool's schema and in its
  description, so a client never plans around a number that is not the one
  applied.
- **New dependency: `pypdfium2`**, which renders those pages. PDFium under
  BSD-3-Clause and Apache-2.0, a 3.7 MiB wheel. The better known PyMuPDF is
  AGPL-3.0 or a commercial licence, which this MIT project cannot take. Costs **no** API call, since the file is already on the
  server. Only files this server downloaded can be read, and nothing above
  5 MiB, because base64 of a large file would swallow the answer.
- **`get_sales_document`** — read an invoice, quotation, credit note, order
  confirmation, delivery note, dunning or down payment invoice in full: who it
  is addressed to, every line with its unit price and discount, the totals,
  the tax breakdown, the payment and shipping conditions, and the `version`.
  Costs one API call. The type is part of the address rather than a filter, so
  it has to match the id — a mismatch answers "not found", exactly as a wrong
  id does. Take it from the `voucherType` that `search_vouchers` reported. A
  draft reads in full even though it cannot be downloaded, and says so by
  carrying no `files.documentFileId`.
- **`search_articles` now says the page floor in its schema.** That endpoint
  refuses a page size below 25 with `size: MIN`, alone among the lists, and
  the parameter had allowed 1 — so a small page failed upstream instead of
  being caught here. The minimum is now 25.
- **`create_sales_document`** — write an invoice, quotation, credit note,
  order confirmation, delivery note or dunning. A down payment invoice cannot
  be created through the API at all, so it is not offered. Costs one API call
  that is never retried. Line items carry the price on the side the
  document's tax type names, may quote an article by id, and a `text` line
  carries no price. The totals are left to the API, which adds the document
  up from its lines. It writes a **draft** unless `finalize` is set, and the
  tool tells the assistant to set that **only when you asked for the document
  to be issued** — never on its own initiative. Finalizing assigns the
  consecutive number, and the API cannot take that back.
- **`preceding_sales_voucher_id` follows an existing document** along the
  quotation to invoice chain, and a dunning needs one.
- **What each kind needs is checked before a request is spent**, and the
  message names the field: `shipping_date` for an invoice, order
  confirmation and delivery note, `expiration_date` for a quotation,
  `preceding_sales_voucher_id` for a dunning.
- **A date is given as YYYY-MM-DD**, as everywhere else in this server. These
  endpoints demand a full timestamp with milliseconds and an offset, unlike
  the voucher endpoint, and the conversion happens here.
- **`attach_file_to_voucher`** — hang a scan on a voucher that is already
  there. `upload_file` cannot do this: it creates a **new** voucher for every
  file, and a voucher cannot be deleted through the API, so picking the wrong
  one of the two leaves a voucher behind that the API cannot remove. Same four file types and
  the same 5 MiB ceiling, checked before a request is spent. The answer is
  the new file id, which `download_file` reads back. Costs one API call that
  is never retried, and an attachment cannot be removed either.
- **`get_recurring_templates`** — read the templates that issue invoices on a
  schedule. A row is shorter than the record behind it, so what a template
  will actually invoice is only visible when you read it by id. Costs one API call. With a `template_id` it answers with that one
  template, without one with a page of them, because the endpoint offers
  nothing to search by and two tools would have cost two descriptions for the
  same call. `sort` takes the four dates the API accepts. Reading is all
  there is: a template cannot be created, changed or run through the API.
- **The article catalogue, all five tools.** `search_articles` lists them,
  `get_article` reads one in full, `create_article` adds one,
  `update_article` changes one, and `delete_article` removes one — the API
  cannot bring it back.
- **`search_articles` has no search by title**, deliberately. The endpoint
  filters on article number, barcode and kind, matches both strings in full,
  and **ignores** any other parameter instead of refusing it — so a `query`
  parameter would have answered with the whole catalogue while looking like
  it had searched. Finding an article by name means paging the list.
- **A price is one number and a side.** `create_article` and `update_article`
  take the price with `leading_price` saying whether it is net or gross, and
  the API computes the other figure. An update replaces the side you name and
  drops the other, so a new net price is never sent beside a stale gross one.
  `update_article` costs two API calls and needs the `version`, like the
  other updates.
- **`delete_article` is the first tool that destroys a record.** It takes
  `confirm: true` and sends nothing without it, and the article is removed
  rather than archived — the API cannot bring it back. It is the only member
  of the `--tools irreversible` step, and the only thing this API can delete
  at all.
- **`--tools sync`** — complete the policy file without deciding anything.
  Every tool the file does not mention is added as `false`, every flag already
  there is written back unchanged, and **nothing is ever switched on**. That
  is what a preset cannot do: presets overwrite, so hand edits are lost, which
  is right for starting a file and wrong for keeping one after an upgrade
  brings tools it has never heard of. A name in the file that matches no tool
  is reported and dropped, since it had no effect either way. Safe to run
  unattended, unlike everything else under `--tools`.
- **A refused request now names the fields it refused.** The API answers a
  bad body with a `details` list of field and violation, a different shape
  from the `IssueList` it uses elsewhere, and only the second one was read.
  A refusal that said "validation failed, please see details list" and then
  showed no details now reads `price: NOTNULL type: NOTNULL unitName:
  NOTEMPTY`. A stale `version` reported in that shape is recognized as a
  conflict too.
- **`get_master_data`** — read one of the four lists an account is configured
  with: countries, payment conditions, posting categories or print layouts.
  Costs one API call. Two of them are long — a live account holds 257
  countries and 231 posting categories, and none of these endpoints pages, so
  the whole list arrives however little of it was wanted. `search` narrows it,
  matching every text a row carries except its id, so one term filters by
  name, by group, by country code or by category type. `limit` caps what comes
  back at 25 rows by default, and the answer reports `total` beside `shown`,
  so a trimmed list never looks complete. A posting category id is what
  `create_voucher` books against.
- **`download_document`** — the same for the rendered PDF of an invoice,
  quotation, credit note, order confirmation, delivery note, dunning or down
  payment invoice. `xml` is available for an XRechnung. A document still in
  draft has not been rendered and has nothing to download. Costs one API call.
- **`get_deeplink`** — a link that opens a record in the Lexware Office web
  app, for sales documents, contacts and vouchers. Costs **no** API call,
  since the link is built from ids you already have. A contact opens on its
  one page whichever action is asked for.
- **`upload_file`** — upload a receipt from a path on the machine the server
  runs on. This does more than store a file: the API also creates the
  bookkeeping voucher that goes with it, and that voucher cannot be deleted
  afterwards. PDF, JPEG, PNG and XML up to 5 MiB are accepted, which is
  what the API takes, and an XML file is treated as an XRechnung and rejected
  if it is not one. A file that is missing, too large or of any other type is
  rejected before a request is spent on it. Costs one API call that is
  never retried.
- **`LXO_MCP_DOWNLOAD_DIR` and `LXO_MCP_APP_BASE_URL` now do something.** Both
  were read and validated before but no tool consumed them. Downloads go to
  the download directory, deeplinks are built against the app base URL.
- **The same page shape for every list.** A search result is
  `{records: [...], "page": {number, size, totalElements, totalPages, last}}`,
  so paging works the same way across tools as they are added. The API's
  ordering block is dropped: it repeats on every response and says nothing a
  caller can act on.
- **The server itself** — installable as `benethos-lexware-office-mcp`, started
  through the console script of the same name or
  `python -m benethos_lexware_office_mcp`. Speaks **stdio**, which is what
  Claude Desktop and comparable local clients use. `--log-level` and `--version` on the
  command line, plus `--tools` and `--tools-file` to write and inspect the
  policy file instead of serving.
- **Nothing is enabled by default.** Which tools this server offers is one
  flag per tool in `tools.json`, and a tool the file does not name is off — so
  an installation without the file offers nothing at all, and what a server
  may do is always something somebody decided. Enforced twice: a disabled tool
  is never registered, so it does not appear in the tool list, and the file is
  checked again when a call arrives, so a client holding a stale list cannot
  get one through. Each tool also declares what it is (reading or writing, and
  its group), which is what `--tools read-only` selects on. That
  classification never decides a call.
- **`--env-file PATH`** names the `.env` to read instead of searching for
  one, and is refused rather than ignored when the path does not exist.
  Together with `--tools-file` it lets one entry in a client's configuration
  carry its own account and its own permissions. A real environment variable
  still wins over the named file, which is what lets a client override a
  single value without editing anything.
- **Configuration** from a real environment variable, a `.env` in the working
  directory, `config/.env` in the working directory, `config/.env` of the clone
  the server runs from, or a `.env` in the per-user config directory, in that
  order of precedence. The fourth rule means a clone configures itself no
  matter which directory it is started from, which is what a client such as
  Claude Desktop needs. Settings: `LXO_MCP_API_KEY`, `LXO_MCP_TOOL_POLICY`,
  `LXO_MCP_BASE_URL`, `LXO_MCP_APP_BASE_URL`, `LXO_MCP_DOWNLOAD_DIR`,
  `LXO_MCP_TIMEOUT`, `LXO_MCP_RATE`, `LXO_MCP_BURST`, `LXO_MCP_PAGE_SIZE` and
  `LXO_MCP_LOG_LEVEL`. Values are validated when they are read, so a page size
  the API would refuse fails at startup rather than mid-conversation.
- **A settings sample that ships with the package** — a commented list of
  every setting with its default and the reasoning behind it. It is installed
  with the code rather than left beside it, so a copy from PyPI documents its
  own settings, and **`--settings-sample`** prints it:
  `benethos-lexware-office-mcp --settings-sample > config/.env`. The copy is
  gitignored, the sample holds no key.
- **Rate limiting that matches the account, not the endpoint.** The Lexware
  limit of two requests per second covers the whole API at once, so the server
  keeps a single token bucket that every request passes, retries included. It
  refills slightly below the documented rate by default, because the API
  documentation warns that aiming exactly at the limit still produces 429s once
  network jitter shifts the timing. Repeated rate limiting holds the bucket
  shut for a cool-down instead of hammering a limit that can block a key
  permanently.
- **Retries that cannot duplicate a document.** A failed `POST` is never
  repeated: a 5xx or a timeout does not say whether the invoice was created,
  and a duplicate with a consecutive number is not something the caller can
  undo. It is reported with its outcome marked unknown instead. A 429 is safe
  to repeat for any method, because the documentation states the call was not
  performed.
- **Errors written for the caller**, not stack traces: the key was rejected,
  the record changed since it was read, the resource does not exist. When the
  API refuses a parameter it sometimes sends no message at all, only a list of
  issues naming the field and what was wrong with it, so that list is folded
  into the message rather than dropped. An update rejected because somebody
  else changed the record first is reported as a conflict telling you to read
  it again, rather than as a validation error telling you to fix input that
  was never wrong. A not-found names the path that was asked for instead of
  guessing a record id out of it. The API key is redacted from every
  message, and monetary values are passed through exactly as the API reported
  them, always with their currency.
- **A refusal that is not about a version no longer claims to be.** Asking
  for the PDF of a sales document that is still a draft is refused with a
  conflict, and the message used to tell you to read the record again for a
  fresher version — advice for a problem you did not have. It now states what
  the API said: the document is a draft and has not been rendered. A genuine
  stale-version conflict still says so.
- **Which tools exist is one flag per tool, in `tools.json`.** A tool set to
  `false` is neither listed nor callable, and so is a tool the file does not
  mention — silence is a refusal, so a tool arriving with an upgrade waits to
  be enabled rather than appearing on its own. Without the file the server
  offers nothing at all.
- **Writing that file:** `--tools read-only` enables the reading tools,
  `--tools write` adds creating and changing, `--tools irreversible` adds
  deleting, `--tools sync` writes in tools an upgrade brought without
  switching any of them on, and `--tools show` only reports. **`write` does
  not mean undoable**: nothing in it deletes a record, but `create_voucher`,
  `upload_file`, `attach_file_to_voucher` and `create_sales_document` all
  leave records the API cannot remove afterwards.
  `--tools-file` says which file, and works with every preset. A preset
  overwrites, so it starts a file rather than updating one, and a target that
  is a directory or cannot be written is refused with a message rather than a
  traceback.
- **An edit takes effect in both directions without a restart.** The file is
  read as the tool list is built and again on every call, so a tool switched
  on is offered from the next listing and one switched off stops being
  offered.
- **And the client is told, so it can fetch the list again by itself.** The
  server announces `tools.listChanged` and sends
  `notifications/tools/list_changed` when the set of enabled tools actually
  changes — not when the file is merely rewritten, which the configuration
  interface does on every save. Claude Desktop picks the change up without
  being restarted, checked against the running client. Nothing depends on it
  either way: a tool that has been switched off cannot be called whatever
  list is still on screen.
- **Where that file lives:** found the same way the `.env` is — per-user
  configuration directory, then `config/` of a checkout, then the working
  directory, last one found winning — so a `config/tools.json` in a clone
  overrides an installed one. `LXO_MCP_TOOL_POLICY` overrides the search and
  `--tools-file` overrides both.
- **A configuration interface in the browser.**
  `benethos-lexware-office-mcp setup` serves three pages on `127.0.0.1` and
  opens a browser: an overview of which files are in effect and where every
  setting actually comes from, a page for the API key and the settings, and
  one checkbox per tool. It writes the same `.env` and `tools.json` the command line does, so the
  two are interchangeable. It is a separate command and never part of the MCP
  server, which speaks stdio. Loopback only, with no option to bind anything
  else, and every state-changing request is guarded against being triggered
  from another page. German throughout, since Lexware Office is sold for
  German companies only. `--port` and `--no-browser` belong to it, and unlike
  everywhere else `--env-file` may name a file that does not exist yet.
- **A fresh installation opens on a proposal rather than on a blank form.**
  With no policy file yet, the permissions page comes with the reading tools
  ticked and says plainly that nothing is active until you save. No file
  still means no tools, exactly as before — what changed is the starting
  point of the form, not what the server offers.
- **Both processes fix their files at startup and say which.** The server
  and the interface each resolve the `.env` and the policy file once, when
  they start, and hold them — the contents still take effect without a
  restart, only the identity of the file is fixed. Deleting it disables
  everything rather than falling back to another file somewhere. Since
  neither process can see how the other was started, the overview prints the
  `"args"` entry that makes your client use the same files, and says that
  giving `setup` the same arguments does the job too.
- **What a tool costs the assistant is shown next to it.** Every enabled tool
  is sent to the model on every single request, so the permissions page puts
  the character count on each row and totals it live as boxes are ticked. The
  overview repeats the total for what is currently on.
- **Destruction and permanence are marked as two different things.**
  `delete_article` destroys a record and is the one tool that can, while
  `create_contact`, `create_voucher`, `create_sales_document`, `upload_file`
  and `attach_file_to_voucher` leave records the API cannot take back. Those
  carry a mark of their own — `nur App` for a record only the web app
  deletes, `nur App · Buchhaltung` for one that enters the books — and a
  legend above the list says what each mark means. Neither claims a record is
  gone forever or bound from the start: nothing is festgeschrieben when it is
  created, and the web app deletes it unless it is festgeschrieben, has a
  payment assigned, has follow-on documents, or has been exported.
- **Permission profiles.** A named selection can be saved, loaded and
  deleted, so that "nur lesend für den Steuerberater" and "voller Zugriff auf
  dem Testkonto" are one click apart. A profile is a convenience and never a
  second policy: loading one fills in the checkboxes, and nothing reaches
  `tools.json` until save is pressed. Profiles live in `tool_profiles.json`
  beside the policy file they belong to. Creating one under a name that is
  already taken is refused — case and spacing do not make a second profile —
  and replacing one is its own button beside the list. The profile block and
  the import and export block are both folded away by default, so the tool
  list stays the page, and a block unfolds itself when it has something to
  answer.
- **A policy file can be downloaded and read back in.** The download is
  `tools.json` as it stands, with no wrapper around it, so it works on
  another installation with or without this interface — and a file written
  by `--tools` reads here. Reading one only ticks the boxes: saving is still
  a separate press. A tool the file does not mention stays **off** and the
  page says how many those are, which is what `--tools sync` does on the
  command line. Nothing else travels: not the settings, not the profiles,
  and not the API key.
- **The API key can be entered without a text editor**, checked against the
  API before it is written, and never displayed, logged or exported. The
  interface says which file it writes to, creating it and its directory if
  needed, and warns when a real environment variable is set that would
  override whatever gets saved.
- **No message hands the client a path from the server's machine.** A refusal
  used to read "Set it to true in <the full path of the file>" and a missing
  key named the directory the `.env` would go in. Both reach a model's
  context, both carry a user name and a directory layout, and neither is
  something the caller can act on. They now name the tool and the setting,
  and leave the file to stderr and the configuration interface, which is
  where somebody can actually change it. A download still answers with the
  path it wrote to, since that is what the call was for.
- **The setup instructions no longer put the API key in your client's
  configuration.** They showed it in an `env` block, which works and is the
  worse of the two places: that file belongs to another program, is readable
  in the client's own settings view, travels to the next machine with the
  rest of that configuration, and is the one people paste into a forum when
  something will not start. The key belongs in the `.env`, which the
  configuration interface writes without ever showing it back to you.
- `README.md` and `LICENSE` (MIT).

### Not yet

Every documented endpoint this API offers is covered except event
subscriptions — see the roadmap in [SPECS.md](SPECS.md) section 16, along with
the questions still open against the live API. The HTTP transport is planned
for 0.2.0 and will ship with its own authentication in front of the API key.

[Unreleased]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.13.4...HEAD
[0.13.4]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.13.3...v0.13.4
[0.13.3]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.13.2...v0.13.3
[0.13.2]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.13.1...v0.13.2
[0.13.1]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.13.0...v0.13.1
[0.13.0]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.12.7...v0.13.0
[0.12.7]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.12.6...v0.12.7
[0.12.6]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.12.5...v0.12.6
[0.12.5]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.12.4...v0.12.5
[0.12.4]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.12.3...v0.12.4
[0.12.3]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.12.2...v0.12.3
[0.12.2]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.12.1...v0.12.2
[0.12.1]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.12.0...v0.12.1
[0.12.0]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.10.9...v0.11.0
[0.10.9]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.10.8...v0.10.9
[0.10.8]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.10.7...v0.10.8
[0.10.7]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.10.6...v0.10.7
[0.10.6]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.10.5...v0.10.6
[0.10.5]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.10.4...v0.10.5
[0.10.4]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.10.3...v0.10.4
[0.10.3]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.10.2...v0.10.3
[0.10.2]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.10.1...v0.10.2
[0.10.1]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.10.0...v0.10.1
[0.10.0]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.9.1...v0.10.0
[0.9.1]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.9.0...v0.9.1
[0.9.0]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.8.2...v0.9.0
[0.8.2]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.8.1...v0.8.2
[0.8.1]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.6.2...v0.7.0
[0.6.2]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.6.1...v0.6.2
[0.6.1]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.5.4...v0.6.0
[0.5.4]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.5.3...v0.5.4
[0.5.3]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.5.2...v0.5.3
[0.5.2]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.5.1...v0.5.2
[0.5.1]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.4.2...v0.5.0
[0.4.2]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.4.1...v0.4.2
[0.4.1]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.2.4...v0.3.0
[0.2.4]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.2.3...v0.2.4
[0.2.3]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/benethos-hub/lexware-office-mcp/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/benethos-hub/lexware-office-mcp/releases/tag/v0.1.0
