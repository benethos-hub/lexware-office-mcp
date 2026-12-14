"""Starting, listening and ending: what the process is and may do.

The first lines anyone reads, and the ones that explain a bare tool list,
which a client shows without saying why.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path

from ..errors import opened_by
from ._describe import describe
from .output import PACKAGE

__all__ = [
    "ending_on_change",
    "interrupted",
    "late_key_unreadable",
    "listening",
    "no_policy",
    "older_upload_dir",
    "reachable_from_outside",
    "settings_changed",
    "settings_from",
    "setup_already_open",
    "setup_not_started",
    "setup_started",
    "sse_deprecated",
    "started",
    "token_generated",
    "tools_enabled",
]

_log = logging.getLogger(f"{PACKAGE}.server")


def started(version: str, transport: str) -> None:
    _log.info("%s started over %s", version, transport)


def settings_from(path: Path | None) -> None:
    """The one ``.env`` this process read, or that it read none.

    A real environment variable still wins over what the file says, see
    ``settings.locations``.
    """
    if path is None:
        _log.info(
            "No .env file found, so the settings come from the environment "
            "and the defaults"
        )
    else:
        _log.info("Settings from %s", path)


def late_key_unreadable(path: Path) -> None:
    """The file a call looked for a newly saved key in, which it cannot read.

    The model is told only that the file could not be read, so it is named
    here. Not why: a file that is not UTF-8 and one the system refuses end
    in the same error, and its text may not travel into a log line.
    """
    _log.warning(
        "%s could not be read, so a key saved to it cannot be. Check that it "
        "is UTF-8 text and that this user may read it.",
        path,
    )


def older_upload_dir() -> None:
    """``LXO_MCP_UPLOAD_DIR`` holds a value: the older name, still read.

    Once per start, and naming both settings alone, never the directory.
    """
    _log.warning(
        "LXO_MCP_UPLOAD_DIR is the older name and still read. Name the "
        "directories in LXO_MCP_UPLOAD_DIRS."
    )


def sse_deprecated() -> None:
    """The process serves the SSE transport, which MCP has deprecated.

    Once per start. It still works, and the line names what to move to.
    """
    _log.warning(
        "The SSE transport is deprecated in MCP and may be removed in a later "
        "release. Use --transport streamable-http, which clients reach at "
        "the same path."
    )


def no_policy(path: Path | None, prompt: bool) -> None:
    """Where the client offers a prompt that opens the interface, it is named."""
    _log.warning(
        "No tool policy at %s, so only the status tool is offered. Choose the "
        "others in the configuration interface: "
        "%s`benethos-lexware-office-mcp setup`.",
        path,
        opened_by(prompt),
    )


def setup_started(port: int) -> None:
    """The prompt started the configuration interface as a process of its own.

    Its own lines go nowhere, since it was started without a terminal, so
    this is where a person looking for it learns which port it took.
    """
    _log.info(
        "Configuration interface started at the client's prompt, on port %s", port
    )


def setup_already_open(port: int) -> None:
    _log.info(
        "Configuration interface already answers on port %s, not started again", port
    )


def setup_not_started(error: BaseException) -> None:
    _log.warning("Configuration interface could not be started: %s", describe(error))


def tools_enabled(enabled: int, total: int, writers: Sequence[str], path: Path) -> None:
    """What this process may do. A warning as soon as it may write."""
    if writers:
        _log.warning(
            "%d of %d tools enabled, %d of them able to change real accounting "
            "records: %s. Per %s.",
            enabled,
            total,
            len(writers),
            ", ".join(sorted(writers)),
            path,
        )
    else:
        _log.info(
            "%d of %d tools enabled, all read-only. Per %s.", enabled, total, path
        )


def listening(transport: str, host: str, port: int, route: str) -> None:
    _log.info(
        "%s on http://%s:%s%s, bearer token required", transport, host, port, route
    )


def reachable_from_outside(host: str) -> None:
    _log.warning(
        "Bound to %s, so this port is reachable from outside this machine. "
        "In a container that is what the published port is for. Anywhere "
        "else, the bearer token is the only thing in the way.",
        host,
    )


def token_generated(file: str) -> None:
    """The token itself never: the configuration interface shows it."""
    _log.warning(
        "No bearer token was set, so one was generated and written to %s. "
        "The configuration interface shows it - a client needs it to connect.",
        file,
    )


def ending_on_change(file: str) -> None:
    _log.info("Ending on a change to %s", file)


def settings_changed(file: str) -> None:
    _log.info("%s changed, ending this process so it is started again", file)


def interrupted() -> None:
    """Ctrl+C, in place of the traceback it would otherwise end in."""
    _log.info("Stopped by an interrupt")
