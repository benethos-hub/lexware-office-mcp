"""The command line: the console script and ``python -m``.

``benethos-lexware-office-mcp`` starts the server over **stdio**, which is what
Claude Desktop and comparable local clients use, or with ``--transport
streamable-http`` over HTTP behind a bearer token that is required rather than
offered (docs/concept/transport.md section 6). ``sse`` still serves the older
HTTP transport, which MCP has deprecated. The same entry point
writes the policy file with ``--tools``, prints the settings sample, and serves
the configuration interface with ``setup``.

Everything a command prints goes to stderr, but for ``--settings-sample``,
``--help`` and ``--version``, which print what was asked for to stdout. Under
stdio stdout is the JSON-RPC stream, and a command that shares an entry point
with the server does not learn a different habit.
"""

from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path
from typing import cast

from . import __version__, configui, logbook
from .errors import ConfigError
from .files import storage
from .policy import Preset, ToolPolicy, known_tools, preset, writing
from .server import build_server
from .settings import (
    LOG_LEVELS,
    LOOPBACK_NAMES,
    TRANSPORTS,
    Settings,
    load_settings,
    refuse_settings_directory,
)
from .settings.locations import (
    env_file_in_effect,
    env_file_to_write,
    settings_sample,
)
from .settings.parse import csv_tuple, user_path
from .transport.http import bearer_ready, run_http
from .transport.setup_prompt import offer_setup
from .transport.stdio import run_stdio
from .transport.watch import Snapshot, snapshot

__all__ = ["main"]


# Written for someone reading it in a terminal for the first time. The
# options say what they are in one line each, and everything that needs a
# paragraph is a worked example underneath, where argparse will not reflow it.
_DESCRIPTION = """\
Gives an AI assistant access to a Lexware Office account.

It speaks MCP over stdio, so you do not run it yourself: a client such as
Claude Desktop starts it. What you do run is --tools, to say which of its
tools that client may use."""

_EPILOG = """\
the configuration interface:

  benethos-lexware-office-mcp setup

  Serves four pages on 127.0.0.1 and opens a browser: where the
  installation stands, the API key and the connection test, one checkbox
  per tool with what it costs the model in context, and the settings with
  where each comes from. It writes the same files this command line does,
  so the two can be used interchangeably.

  Binds 127.0.0.1, answers only when a browser addresses it as 127.0.0.1 or
  localhost, and asks for the start code it writes to stderr with the
  address, so no other program or user of this machine opens the pages.
  --host exists for a container, where the loopback of the host publishes
  the port.

  --port, --public-port and --no-browser belong to it, --public-port for a
  container published under another port than the one it binds.
  --env-file and --tools-file say which files it edits, and unlike
  everywhere else the .env does not have to exist yet - creating one is
  part of what the interface is for.

choosing the tools:

  The server offers only what its policy file allows, and nothing at all
  when there is no file. Write a starting point, then edit it by hand.

    benethos-lexware-office-mcp --tools read-only
        reading only: search, look up, download

    benethos-lexware-office-mcp --tools write
        the above, and creating and changing records

    benethos-lexware-office-mcp --tools irreversible
        the above, and deleting an article, the one thing this
        API can delete

    benethos-lexware-office-mcp --tools show
        change nothing, just list what is on

    benethos-lexware-office-mcp --tools sync
        add the tools the file does not mention yet, all off,
        and leave every flag already in it alone

  'write' does not mean undoable. Nothing in it deletes a record, but the
  API cannot delete a bookkeeping voucher at all, so a voucher created by
  create_voucher or by upload_file has to be corrected in the web app.

  The file is JSON, one line per tool:

    {
     "search_contacts": true,
     "create_contact": false
    }

  Changes take effect at once, in both directions - the file is read as the
  tool list is built and again on every call. What lags is the client: most
  ask for the list once, when they start, and go on showing what they were
  told then. Claude Desktop is quit from the tray to make it ask again.

  A preset overwrites the whole file, so edits made by hand are lost. Use one
  to start a file, not to update one. That is what sync is for: after an
  upgrade brings new tools, it writes them in as off and touches nothing else.
  Sync never switches anything on.

where the file goes:

  Without --tools-file, tools.json is looked for in these places, and the
  last one found is the one that counts:

    1. the per-user configuration directory
    2. config/ of the source checkout, if you are running from the sources
    3. ./config/tools.json, then ./tools.json

  --tools-file overrides that, and works two ways. With --tools it says
  where to write:

    benethos-lexware-office-mcp --tools write --tools-file ./tools.json

  On its own it says which file the running server obeys, so it belongs in
  the client's configuration next to the command it starts:

    "args": ["--tools-file", "/path/to/tools.json"]

  One account per file, then, if you run this server more than once.

settings and the API key:

  Everything else is configuration, read from a .env file found the same way
  the policy file is, or from real environment variables, which win.
  --settings-sample prints a commented list of every setting.

  --env-file names one instead of searching, and pairs with --tools-file so
  that one client entry has its own account and its own permissions:

    "args": ["--env-file", "/path/to/test.env",
             "--tools-file", "/path/to/test-tools.json"]

  Put your API key in it as LXO_MCP_API_KEY. Create one in Lexware Office
  under Extensions, Public API. A real environment variable still overrides
  the file, so a client can change one value without editing anything."""


def _port(raw: str) -> int:
    """A port number, refused by argparse rather than by the socket.

    Past 65535 the bind raises OverflowError, which is neither the OSError
    a taken port is caught as nor a ConfigError, so it ended in a traceback.
    """
    try:
        value = int(raw)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a whole number: {raw!r}") from None
    if not 1 <= value <= 65535:
        raise argparse.ArgumentTypeError(f"not a port from 1 to 65535: {value}")
    return value


def _parse_args(argv: list[str] | None, defaults: Settings) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="benethos-lexware-office-mcp",
        description=_DESCRIPTION,
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version", action="version", version=__version__, help="print the version"
    )
    parser.add_argument(
        "--settings-sample",
        action="store_true",
        help="print the commented settings sample and exit",
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=("setup",),
        metavar="COMMAND",
        help=(
            "setup: open the configuration interface in a browser instead of "
            "starting the server (see below)"
        ),
    )
    parser.add_argument(
        "--log-level",
        choices=LOG_LEVELS,
        default=defaults.log_level,
        metavar="LEVEL",
        help=(
            "how much to report on stderr: "
            + ", ".join(LOG_LEVELS).lower()
            + " (default: %(default)s)"
        ),
    )
    parser.add_argument(
        "--tools",
        choices=("show", "sync", "read-only", "write", "irreversible"),
        metavar="WHICH",
        help=(
            "list or rewrite the policy file instead of starting the server: "
            "show, sync, read-only, write, irreversible (see below)"
        ),
    )
    parser.add_argument(
        "--env-file",
        metavar="PATH",
        help=(
            "which .env to read instead of looking for one - the settings, "
            "including the API key (see below)"
        ),
    )
    parser.add_argument(
        "--tools-file",
        metavar="PATH",
        help=(
            "which policy file to use instead of looking for one - both for "
            "--tools and for the server itself (see below)"
        ),
    )
    parser.add_argument(
        "--transport",
        choices=TRANSPORTS,
        default=defaults.transport,
        help="how a client reaches this server, sse is deprecated "
        "(default: %(default)s)",
    )
    # --host and --port serve whichever of the two things this process is:
    # the HTTP transport, or the configuration interface. A process is never
    # both, and one pair of names is easier to remember than two.
    parser.add_argument(
        "--host",
        metavar="ADDR",
        help=(
            "address to bind, for an HTTP transport or for setup. Anything "
            "but a loopback address is reachable from outside this machine"
        ),
    )
    parser.add_argument(
        "--port",
        type=_port,
        metavar="N",
        help=(
            f"port to bind (default: {defaults.http_port} for a transport, "
            f"{defaults.setup_port} for setup)"
        ),
    )
    parser.add_argument(
        "--path",
        metavar="PATH",
        default=defaults.http_path,
        help="URL path the HTTP transport serves on (default: %(default)s)",
    )
    parser.add_argument(
        "--allowed-hosts",
        metavar="LIST",
        help=(
            "comma-separated Host values to accept besides loopback, for a "
            "container or a proxy, for example benethos-lexware-office-mcp:8770"
        ),
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="setup only: do not open a browser, just print the address",
    )
    parser.add_argument(
        "--exit-when-idle",
        type=float,
        metavar="MINUTES",
        help=(
            "setup only: end after this many minutes without a request, as "
            "the client's prompt starts it (default: run until ended)"
        ),
    )
    parser.add_argument(
        "--public-port",
        type=_port,
        help=(
            "setup only: the port the address it prints and opens names, "
            "where a container publishes setup under another one "
            "(default: the port it binds)"
        ),
    )
    return parser.parse_args(argv)


def _tools_command(action: str, settings: Settings) -> None:
    """Show or rewrite the policy file, then return without serving.

    Everything here goes to **stderr**. stdout carries the JSON-RPC stream,
    and a command that shares an entry point with the server has no business
    learning a different habit.
    """
    # Building a server imports the tool modules, which is what fills the
    # registry the policy is written against. The registry is filled as the
    # tools are *defined*, so it is complete even when the file enables none
    # of them - which is the state this command exists to get out of.
    policy = build_server(settings).policy

    if action != "show":
        existed = policy.exists()
        try:
            if action == "sync":
                added, stale = policy.sync()
            else:
                policy.save(preset(cast(Preset, action)))
        except OSError as exc:
            # A path that is a directory, a read-only disk, a folder somebody
            # else owns. All of them are the caller's typo or the machine's
            # business, and none of them deserve a traceback.
            print(
                f"Could not write {policy.path}: {exc.strerror or exc}", file=sys.stderr
            )
            raise SystemExit(2) from None
        if action == "sync":
            _report_sync(policy.path, existed, added, stale)
        else:
            print(f"Wrote the '{action}' preset to {policy.path}", file=sys.stderr)

    flags = policy.as_map()
    width = max(len(name) for name in flags)
    for name, on in flags.items():
        print(f"  {name:<{width}}  {'on' if on else 'off'}", file=sys.stderr)
    print(
        f"{sum(flags.values())} of {len(flags)} tools on, per {policy.path}",
        file=sys.stderr,
    )


def _report_sync(
    path: Path | None, existed: bool, added: list[str], stale: list[str]
) -> None:
    """Say what a sync changed, in the terms somebody would ask about.

    Which tools appeared matters, because each is a decision waiting to be
    made. That nothing was switched on is worth saying out loud, since that is
    the whole reason this action is safe to run unattended.
    """
    if not existed:
        print(f"Wrote a new policy file at {path}, everything off.", file=sys.stderr)
    elif added:
        listed = ", ".join(added)
        print(
            f"Added {len(added)} tool{'s' if len(added) != 1 else ''} to {path}, "
            f"off: {listed}",
            file=sys.stderr,
        )
    else:
        print(f"{path} already lists every tool. Nothing added.", file=sys.stderr)
    if stale:
        print(
            f"Dropped {len(stale)} name{'s' if len(stale) != 1 else ''} that is no "
            f"longer a tool: {', '.join(stale)}",
            file=sys.stderr,
        )
    print("Nothing was switched on.", file=sys.stderr)


def _named_env_file(argv: list[str] | None, *, must_exist: bool = True) -> Path | None:
    """``--env-file`` before anything else reads configuration.

    Its own miniature parse, because the real one takes its defaults from the
    settings, and the settings are what this argument decides.

    ``must_exist`` is false for the setup command, which exists in part to
    create the file the rest of the program insists on finding.
    """
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--env-file")
    known, _ = pre.parse_known_args(argv)
    if not known.env_file:
        return None
    try:
        named = _absolute(known.env_file, name="--env-file")
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from None
    if not named.is_file() and must_exist:
        # Falling back to the search here would be the worst of both: the
        # server would start, read something else, and behave in a way the
        # command line appears to rule out.
        print(f"No .env file at {named}", file=sys.stderr)
        raise SystemExit(2)
    return named


def _absolute(raw: str, *, name: str) -> Path:
    """A file named on the command line, made absolute here and now.

    Relative, it would be read against whatever directory is current when
    it is used. The configuration interface compares it with the files the
    search finds, which are absolute, and hands it on in the arguments for a
    client - which starts the server from a working directory of its own.
    """
    path = user_path(raw, name=name)
    assert path is not None, "only called with a value"
    return path.absolute()


def main(argv: list[str] | None = None) -> None:
    """Console script entry point."""
    wants_setup = "setup" in (argv if argv is not None else sys.argv[1:])
    named_env = _named_env_file(argv, must_exist=not wants_setup)
    # A bad setting ends the server, in one line rather than a traceback. Not
    # before argparse has had its turn, though: `--version` and `--help` have
    # nothing to do with the settings, and `setup` is where one is repaired.
    broken: ConfigError | None = None
    # The file as the settings are about to be read from it, which is what a
    # watch for a change compares with. No file is a state as well.
    in_effect = env_file_in_effect(named=named_env)
    loaded = snapshot(in_effect) if in_effect is not None else Snapshot(None)
    try:
        settings = load_settings(env_file=named_env)
    except ConfigError as exc:
        settings, broken = Settings(), exc
    args = _parse_args(argv, settings)
    if broken is not None and args.command != "setup":
        print(str(broken), file=sys.stderr)
        raise SystemExit(2)
    # The same for one found later, such as no home to find a file in.
    try:
        _run(args, settings, named_env, loaded)
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from None
    except KeyboardInterrupt:
        # uvicorn shuts down cleanly on Ctrl+C and then raises the signal
        # again, so the process ends as interrupted - which, uncaught, is a
        # traceback that reads like a crash. stdio ends the same way. SIGTERM
        # from docker stop or systemd never gets here: Python turns only
        # SIGINT into an exception.
        logbook.lifecycle.interrupted()
        raise SystemExit(130) from None  # 128 + SIGINT


def _run(
    args: argparse.Namespace,
    settings: Settings,
    named_env: Path | None,
    loaded: Snapshot,
) -> None:
    """What the command line asked for, once the settings have been read.

    ``loaded`` is the settings file as they were read from it.
    """
    # The command line wins over the environment, which wins over the search.
    # Left unset it stays None, so the search decides - and no absolute path
    # from this machine has to appear in --help to explain that.
    if args.tools_file:
        named = _absolute(args.tools_file, name="--tools-file")
        if named.exists() and not named.is_file():
            print(f"Not a file: {named}", file=sys.stderr)
            raise SystemExit(2)
        settings = dataclasses.replace(settings, tool_policy_path=named)
        # The settings were checked before this file was known. `setup` is
        # where such a directory is put right, so it still starts.
        if args.command != "setup":
            refuse_settings_directory(
                settings, None, named_env, real=True, named=named_env is not None
            )

    logbook.configure(args.log_level)

    if args.settings_sample:
        print(settings_sample(), end="")
        return

    if args.command == "setup":
        configui.start(
            settings,
            env_file_to_write(named_env),
            host=args.host or configui.DEFAULT_HOST,
            port=args.port or settings.setup_port,
            open_browser=not args.no_browser,
            tools_file_named=bool(args.tools_file),
            public_port=args.public_port,
            idle_minutes=args.exit_when_idle,
        )
        return

    if args.tools:
        _tools_command(args.tools, settings)
        return

    # The command line outranks the environment for the transport, the same
    # way --tools-file does: each is a decision about this one run.
    settings = dataclasses.replace(
        settings,
        transport=args.transport,
        http_host=args.host or settings.http_host,
        http_port=args.port or settings.http_port,
        http_path=args.path,
        allowed_hosts=csv_tuple(args.allowed_hosts) or settings.allowed_hosts,
    )

    if settings.transport != "stdio":
        generating = not settings.bearer_token
        settings = bearer_ready(settings, env_file_to_write(named_env))
        if generating:
            # This process wrote that, so the file now says what it holds.
            loaded = snapshot(env_file_to_write(named_env))

    server = build_server(settings)
    logbook.lifecycle.started(__version__, settings.transport)
    logbook.lifecycle.settings_from(env_file_in_effect(named=named_env))
    if settings.upload_dir_legacy:
        logbook.lifecycle.older_upload_dir()
    if settings.transport == "sse":
        logbook.lifecycle.sse_deprecated()
    _report_what_is_enabled(server.policy, settings.offers_setup_prompt())
    # Here and after each download, and nowhere else: `--tools`, `setup` and
    # anything else that builds a server to look at it deletes nothing.
    storage.prune_for(settings)

    if settings.transport == "stdio":
        if settings.offers_setup_prompt():
            offer_setup(
                server,
                port=settings.setup_port,
                env_file=named_env,
                tools_file=settings.tool_policy_path if args.tools_file else None,
            )
        run_stdio(server)
        return

    _report_where_it_listens(settings)
    # Pinned here, as the policy file is: the identity of the file is decided
    # once, and only its contents are read again. One `.env` applies, so
    # watching the place it belongs watches for one appearing as well.
    watch = env_file_to_write(named_env) if settings.exit_on_config_change else None
    run_http(server, settings, watch=watch, since=loaded)


def _report_where_it_listens(settings: Settings) -> None:
    """Say on stderr what is being served and to whom.

    A bind address is the one setting where being told what happened matters
    more than being told what to type: 0.0.0.0 in a container is right, and
    on a laptop it is a mistake nobody meant to make.
    """
    logbook.lifecycle.listening(
        settings.transport, settings.http_host, settings.http_port, settings.http_path
    )
    if settings.http_host not in LOOPBACK_NAMES:
        logbook.lifecycle.reachable_from_outside(settings.http_host)


def _report_what_is_enabled(policy: ToolPolicy, prompt: bool) -> None:
    """Say on stderr what this process may do, and how to change it.

    A server offering nothing looks broken from the client, where the tool
    list is simply empty. Naming the file and the command turns that into
    something a person can act on.
    """
    if not policy.exists():
        logbook.lifecycle.no_policy(policy.path, prompt)
        return
    assert policy.path is not None
    enabled = [name for name, on in policy.as_map().items() if on]
    writers = writing(enabled)
    logbook.lifecycle.tools_enabled(
        len(enabled), len(known_tools()), writers, policy.path
    )
