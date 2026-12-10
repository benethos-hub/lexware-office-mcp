"""Reading one setting's raw text into the value it stands for.

Every parser refuses what it cannot read with a :class:`ConfigError` naming
the setting, rather than falling back to a default nobody asked for.

Also the one path rule a setting and a fetched URL share, ``plain_path``:
``files`` may import ``settings`` and not the other way round, so the rule
lives here for both.
"""

from __future__ import annotations

import csv
import io
import math
import os
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import unquote, urlsplit

from ..errors import ConfigError

__all__ = [
    "as_float",
    "as_int",
    "credential",
    "csv_tuple",
    "directories_text",
    "directory_entries",
    "flag",
    "https_url",
    "plain_path",
    "upload_directories",
    "upload_directory",
    "url_prefixes",
    "user_path",
]


def csv_tuple(raw: str | None) -> tuple[str, ...]:
    """A comma-separated list from the environment or the command line.

    Blanks are dropped, so a trailing comma or a stray space is not an
    entry, and nothing means an empty tuple rather than a tuple of nothing.
    """
    if not raw:
        return ()
    return tuple(part for part in (piece.strip() for piece in raw.split(",")) if part)


def flag(raw: str | None) -> bool:
    """A switch from the environment. Absent is off, and so is anything odd."""
    return (raw or "").strip().lower() in ("1", "true", "yes", "on")


def as_float(raw: str | None, fallback: float, *, name: str) -> float:
    if raw is None or raw.strip() == "":
        return fallback
    try:
        value = float(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a number, got {raw!r}.") from None
    # float() takes "nan" and "inf". A nan rate makes every wait nan, so no
    # request is ever let through, and an infinite one switches the limiter
    # off - neither is a number anybody meant.
    if not math.isfinite(value):
        raise ConfigError(f"{name} must be a finite number, got {raw!r}.")
    if value <= 0:
        raise ConfigError(f"{name} must be greater than zero, got {value}.")
    return value


def credential(raw: str | None, *, name: str) -> str | None:
    """A key or a token, which travels in an HTTP header, or ``None``.

    Visible ASCII only. A header cannot carry anything else: a character
    outside ASCII - a zero-width space pasted along with the key - made
    every request fail to encode, and a control character had the HTTP
    library refuse the header and quote it. Neither is ever part of a key.
    The message never quotes the value, which is a secret.
    """
    if not raw:
        return None
    if not all("!" <= char <= "~" for char in raw):
        raise ConfigError(
            f"{name} contains a character a key never has, such as a space or "
            "an invisible one copied along with it. Copy the value again."
        )
    return raw


def https_url(raw: str | None, fallback: str, *, name: str) -> str:
    """A base URL, which has to be ``https://``.

    The API key travels to ``LXO_MCP_BASE_URL`` in a header on every request,
    so a plain ``http://`` address would send it in the clear, and one that is
    no URL at all would send it wherever the client makes of it.
    """
    value = (raw or fallback).rstrip("/")
    refused = ConfigError(f"{name} must be an https:// address, got {value!r}.")
    # urlsplit raises rather than answering for some text, an unclosed
    # `[::1` among it, and that was a traceback rather than this sentence.
    # The port is read for the same reason: one that is no number raises
    # only when asked for, which would otherwise be the first request.
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        parsed.port  # noqa: B018 - read for the ValueError it may raise
    except ValueError:
        raise refused from None
    if parsed.scheme != "https" or not host:
        raise refused
    return value


def _one_line(raw: str | None, *, name: str) -> None:
    """Refuse a tab, a line break or any other control character in ``raw``.

    For the two settings that decide what an upload may read. Neither a
    directory nor an address is written with one, and the value then
    means something other than it shows: ``urlsplit`` drops a tab and a
    line break without a word, so a prefix with one in its host allowed
    the host without it. The ends are no concern, a setting is stripped
    before it gets here. The message does not quote the value, since
    what is wrong with it cannot be seen.
    """
    if raw and any(ord(char) < 32 or ord(char) == 127 for char in raw):
        raise ConfigError(
            f"{name} contains a tab, a line break or another character that "
            "cannot be seen. Write the value again, on one line."
        )


def url_prefixes(
    raw: str | None, *, name: str, loopback: frozenset[str]
) -> tuple[str, ...]:
    """The addresses a fetched URL has to start with, comma separated.

    Each is a scheme, a host, and optionally a port and the start of a path.
    Nothing else: a query or a fragment is no part of an address, and a user
    name before the host is the oldest way to make one URL read as another.
    A path that is not plain is refused too, see :func:`plain_path`: a
    prefix that climbs out of its own path names some other one, and one
    that no URL can be plain under would match nothing.

    ``https://`` is the rule. ``http://`` carries the file in the clear, so
    it is taken for a service on this machine alone, a host in ``loopback``,
    and refused for any other: a setting that would send an upload across a
    network unencrypted is a mistake to stop at startup, not at the first
    call. A control character anywhere in the setting is refused before
    it is split, see :func:`_one_line`.
    """
    _one_line(raw, name=name)
    prefixes: list[str] = []
    for entry in csv_tuple(raw):
        refused = ConfigError(
            f"{name} takes addresses such as https://files.example.com/inbox/, "
            f"got {entry!r}: a scheme and a host, and optionally a port and the "
            "start of a path, without a user name, a query or a fragment."
        )
        try:
            parsed = urlsplit(entry)
            host = parsed.hostname
            parsed.port  # noqa: B018 - read for the ValueError it may raise
        except ValueError:
            raise refused from None
        if (
            parsed.scheme not in ("https", "http")
            or not host
            or "@" in parsed.netloc
            or "?" in entry
            or "#" in entry
            or not plain_path(parsed.path)
        ):
            raise refused
        if parsed.scheme == "http" and host not in loopback:
            *others, last = sorted(loopback)
            raise ConfigError(
                f"{name} allows http:// only for a service on this machine - "
                f"{', '.join(others)} or {last} - since it carries the file "
                f"unencrypted. Use https:// for {host}."
            )
        prefixes.append(entry)
    return tuple(prefixes)


def plain_path(path: str) -> bool:
    """Whether a URL's ``path`` names the place it seems to, however it is read.

    The one rule for an upload's URL and for the prefixes that allow it.
    Decoded once, as every server decodes it: no backslash, which some read
    as a separator, and no ``.`` or ``..`` segment, which steps sideways or
    up. A segment's ``;`` parameters are left out of that comparison, since
    a server in the Tomcat tradition drops them before it normalises, and
    ``..;`` steps up there. And no ``%`` left after the one decoding, since
    a server that decodes twice reads ``%252e%252e`` as ``..``.
    """
    decoded = unquote(path)
    if "\\" in decoded or "%" in decoded:
        return False
    return not any(
        segment.split(";")[0] in (".", "..") for segment in decoded.split("/")
    )


def user_path(raw: str | None, *, name: str) -> Path | None:
    """A path a person wrote, ``~`` expanded, or ``None`` when unset.

    Without a home directory there is nothing to expand ``~`` to, and
    ``Path.expanduser`` raises ``RuntimeError`` - a traceback, where a
    setting this process cannot use should be one line naming it.
    """
    if not raw:
        return None
    try:
        return Path(raw).expanduser()
    except RuntimeError:
        raise ConfigError(
            f"{name} starts with ~, but there is no home directory to expand "
            "it to. Name the directory in full."
        ) from None


def upload_directory(raw: str | None, *, name: str) -> Path | None:
    """The directory uploads are read from, which has to be a full path.

    A relative one was resolved at every call against the directory the
    process was started in, which over stdio the client chooses. The fence
    then stood somewhere else in every client, and nowhere anybody chose.
    ``~`` is expanded first, so a directory under home is a full path. On
    Windows a path from the root without a drive is relative in the same
    way, since the drive is the one the process happens to be on. A
    control character is refused before either, see :func:`_one_line`.
    """
    _one_line(raw, name=name)
    path = user_path(raw, name=name)
    if path is not None and not path.is_absolute():
        raise ConfigError(
            f"{name} must be a full path, from the drive or the root, got "
            f"{raw!r}. A relative one names another directory wherever the "
            "server is started."
        )
    return path


def _list_entries(raw: str) -> list[str]:
    """The entries of a comma separated list of directories, read as csv.

    Entries between commas, an entry with a comma in its name in double
    quotes, a double quote inside one doubled, blanks around each taken
    off and an empty one left out, so a trailing comma is nothing. The
    reader is lenient with odd quoting, and what it makes of such a value
    is a path that matches no file, which fails closed.
    """
    rows = list(csv.reader([raw], skipinitialspace=True))
    return [each.strip() for each in (rows[0] if rows else []) if each.strip()]


def directory_entries(raw: str) -> list[str]:
    """The entries of a list of directories as written, unchecked."""
    return _list_entries(raw)


def directories_text(paths: Iterable[Path | str]) -> str:
    """``paths`` as the list text :func:`upload_directories` reads back.

    The inverse of :func:`_list_entries`: csv with its minimal quoting, so
    only an entry with a comma or a double quote in it is quoted.
    """
    out = io.StringIO()
    csv.writer(out, lineterminator="").writerow([str(path) for path in paths])
    return out.getvalue()


def upload_directories(
    listed: str | None, single: str | None, *, list_name: str, single_name: str
) -> tuple[Path, ...]:
    """The directories uploads are read from: the list, then the older name.

    ``listed`` is a comma separated list, see :func:`_list_entries`.
    ``single`` is the older setting for one directory, taken whole and never
    split, so a comma in a value written for it keeps working. Every entry
    has to be a full path, see :func:`upload_directory`, and a refusal
    names the setting it came from. A directory named twice, under either
    name, counts once. Two are the same when their text is, after case and
    separators are made alike where the platform makes them alike. Nothing
    asks the file system: a directory on a share would connect to its host
    at every start.
    """
    _one_line(listed, name=list_name)
    found = [
        path
        for entry in _list_entries(listed or "")
        if (path := upload_directory(entry, name=list_name)) is not None
    ]
    older = upload_directory(single, name=single_name)
    if older is not None:
        found.append(older)
    unique: dict[str, Path] = {}
    for path in found:
        unique.setdefault(os.path.normcase(os.path.normpath(path)), path)
    return tuple(unique.values())


def as_int(
    raw: str | None,
    fallback: int,
    *,
    name: str,
    minimum: int = 1,
    maximum: int | None = None,
) -> int:
    if raw is None or raw.strip() == "":
        return fallback
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a whole number, got {raw!r}.") from None
    if value < minimum:
        raise ConfigError(f"{name} must be at least {minimum}, got {value}.")
    if maximum is not None and value > maximum:
        raise ConfigError(f"{name} must be at most {maximum}, got {value}.")
    return value
