"""Where downloaded files land on the local disk, and what leaves it.

Its own module because two things here are easy to get wrong and worth testing
on their own: the filename comes from the **server**, so it is treated as
untrusted input rather than as a path, and an existing file is never
overwritten. A download that silently replaces last month's invoice with this
month's is worse than one that fails.

The other direction lives here too: a file the model names for upload is
read under the one rule that bounds it, ``LXO_MCP_UPLOAD_DIRS``, and whatever
an upload sends - read here or fetched from a URL by ``fetch`` - passes the
one check :func:`accepted` makes.
"""

from __future__ import annotations

import contextlib
import os
import re
import stat
from collections.abc import Iterator
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import NamedTuple
from urllib.parse import unquote

from .. import logbook
from ..errors import ConfigError, LocalFileError, ValidationError
from ..settings import Settings
from ..settings.locations import PROFILE_FILE_NAME, TOOL_POLICY_NAME

__all__ = [
    "CONTENT_TYPES",
    "MAX_UPLOAD",
    "UPLOAD_TYPES",
    "Upload",
    "accepted",
    "content_type_for",
    "directory_for",
    "newest",
    "not_accepted",
    "on_disk",
    "read_upload",
    "resolve",
    "save",
    "suggested_name",
    "too_large",
    "upload_name",
]

# Anything outside this set is replaced. Deliberately narrow: a filename that
# reaches the disk should be boring.
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")

_FILENAME = re.compile(r'filename\s*=\s*"?([^";]+)"?', re.IGNORECASE)
# RFC 6266: `filename*=charset'language'percent-encoded`, which wins over a
# plain `filename` beside it.
_FILENAME_STAR = re.compile(
    r"filename\*\s*=\s*([\w!#$&+.^`|~-]+)'[^']*'([^;]+)", re.IGNORECASE
)

MAX_NAME = 120

# Names Windows reserves for devices, with or without an extension.
_DEVICES = frozenset(
    {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    | {f"COM{n}" for n in range(10)}
    | {f"LPT{n}" for n in range(10)}
)


@contextlib.contextmanager
def on_disk(action: str) -> Iterator[None]:
    """Turn a failure of this machine's filesystem into an answer.

    A full disk, a directory somebody else owns, a file locked by another
    program: none of them is the caller's mistake, and none of them should
    reach the model as a bare "Error executing tool".
    """
    try:
        yield
    except OSError as exc:
        raise LocalFileError(action, exc) from None


def directory_for(settings: Settings) -> Path:
    """Where this server writes downloads, created if it is not there yet."""
    target = settings.download_directory()
    target.mkdir(parents=True, exist_ok=True)
    return target


def prune(directory: Path, keep: int) -> int:
    """Delete all but the newest ``keep`` downloads, and say how many went.

    Newest by modification time, which a reused download renews. Only plain
    files: a subdirectory or a symbolic link was put there by someone else. A
    file that cannot be deleted - on Windows, one open in a viewer - is left
    for the next time rather than failing the call that triggered this.

    **Only what could be a download** is counted or deleted, see
    :func:`_could_be_a_download`. The directory can be named in the
    configuration interface, and a folder of somebody's own is not a cache.
    """
    try:
        if keep <= 0 or not directory.is_dir():
            return 0
    except OSError:
        # Before Python 3.14 a refused look raises, and pruning is no reason
        # to fail the call or the start that asked for it.
        return 0
    removed = 0
    for path in newest(directory, downloads_only=True)[keep:]:
        try:
            path.unlink()
        except OSError:
            continue
        removed += 1
    return removed


def newest(directory: Path, *, downloads_only: bool = False) -> list[Path]:
    """The plain files in ``directory``, newest first.

    Newest by modification time, which a reused download renews, and by name
    where two share one, so the order is the same on every call. A symbolic
    link or a subdirectory was put there by someone else and is skipped, and
    so is a file that goes between listing the directory and looking at it.

    One scan for the clean-up and the resource list, so the two cannot come
    to disagree about which files are the newest. They do differ in one
    thing, deliberately: ``downloads_only`` leaves out a file this server
    could not have written, which the clean-up must never delete and the
    list still names.

    Neither ever sees a file :func:`_never_served` names.

    A directory that cannot be listed has nothing in it to offer or to
    clean, rather than ending ``resources/list`` in an internal error.
    """
    try:
        entries = list(directory.iterdir())
    except OSError:
        return []
    found: list[tuple[float, str, Path]] = []
    for path in entries:
        try:
            if _never_served(path.name):
                continue
            if path.is_symlink() or not path.is_file():
                continue
            if downloads_only and not _could_be_a_download(path):
                continue
            found.append((path.stat().st_mtime, path.name, path))
        except OSError:
            continue
    found.sort(key=lambda entry: (-entry[0], entry[1]))
    return [path for _, _, path in found]


def _never_served(name: str) -> bool:
    """Whether ``name`` is a file the download tools never list or hand out.

    A dot-file, such as ``.env``, the policy file and the tool profiles saved
    beside it. The download directory can be any directory, the one the
    settings live in included, and this server never saves a download under
    any of these names.
    """
    return name.startswith(".") or name.casefold() in (
        TOOL_POLICY_NAME,
        PROFILE_FILE_NAME,
    )


def _could_be_a_download(path: Path) -> bool:
    """Whether this server could have saved a download under this name.

    Every name it writes has been through :func:`_safe_name`, so it comes out
    unchanged, and a document has one of the extensions in
    :data:`CONTENT_TYPES`. ``Urlaub 2025.jpg`` and ``notes.docx`` fail one or
    the other and are left alone. ``report.pdf`` passes: a name alone cannot
    tell a download from a file of the same shape, which is why a directory
    named by hand is cleaned only when the bound is set as well.
    """
    return _safe_name(path.name) == path.name and path.suffix.lower() in CONTENT_TYPES


def prune_for(settings: Settings) -> int:
    """Clean the download directory these settings name, where they allow it.

    The directory is not created here, and no home to find it in is not an
    error: there is then nothing to clean.
    """
    keep = settings.downloads_kept()
    if keep is None:
        return 0
    try:
        directory = settings.download_directory()
    except ConfigError:
        return 0
    removed = prune(directory, keep)
    if removed:
        logbook.files.pruned(removed, keep)
    return removed


def suggested_name(disposition: str, fallback: str) -> str:
    """The filename to save a download under, made safe first.

    ``Content-Disposition`` is written by the API, so it is sanitized the way
    any other remote input would be: the directory part is discarded, unusual
    characters are replaced, and a name that survives none of that falls back
    to the caller's own.
    """
    cleaned = _safe_name(_header_name(disposition))
    if cleaned:
        return cleaned
    return _safe_name(fallback) or "download"


def _header_name(header: str) -> str:
    """The filename a ``Content-Disposition`` suggests, not yet made safe.

    The encoded form is decoded: read as it stands, `Rechnung%20M%C3%A4rz`
    reached the disk as `Rechnung_20M_C3_A4rz`. A charset Python does not
    know is read as UTF-8, and a byte that is no character in it is
    replaced, which the sanitizing then replaces again.

    A charset Python knows but cannot decode with replacement is read as
    UTF-8 too: ``idna`` is a codec, and raises ``UnicodeError`` rather than
    replace a byte. The header comes from another server, so it may name
    anything.
    """
    star = _FILENAME_STAR.search(header)
    if star:
        charset, encoded = star.group(1), star.group(2).strip()
        try:
            return unquote(encoded, encoding=charset, errors="replace")
        except (LookupError, UnicodeError):
            return unquote(encoded, errors="replace")
    plain = _FILENAME.search(header)
    return plain.group(1) if plain else ""


def _safe_name(raw: str) -> str:
    """One path component, or an empty string if nothing usable is left.

    Both separators are stripped, not just the platform's own: a name written
    on a server elsewhere can carry either, and ``..\\..\\`` is a traversal on
    Windows whatever produced it.
    """
    without_path = PureWindowsPath(PurePosixPath(raw.strip()).name).name
    cleaned = _UNSAFE.sub("_", without_path).strip("._")
    if cleaned in {"", ".", ".."}:
        return ""
    if len(cleaned) > MAX_NAME:
        # Shortened before the extension, which decides the content type a
        # download is listed and read back with, and whether it is pruned.
        stem, dot, suffix = cleaned.rpartition(".")
        if dot and stem and len(suffix) <= 10:
            cleaned = f"{stem[: MAX_NAME - len(suffix) - 1]}.{suffix}"
        else:
            cleaned = cleaned[:MAX_NAME]
    # On Windows `CON.pdf` is the console, whatever the extension, and
    # writing to it writes nowhere a file can be found again.
    if cleaned.split(".")[0].upper() in _DEVICES:
        cleaned = f"_{cleaned}"[:MAX_NAME]
    return cleaned


def save(content: bytes, name: str, directory: Path) -> Path:
    """Write ``content`` under ``name``, replacing nothing and repeating nothing.

    Two rules that pull in opposite directions, so both are stated:

    - A file whose contents differ is never overwritten. Replacing last
      month's invoice with this month's is worse than failing.
    - A file whose contents are **identical** is reused rather than copied.
      Downloading the same unchanged document four times used to leave four
      copies numbered up to ``-4``, which is not caution, it is litter.

    A reused file has its modification time renewed, because the resource
    list names the newest downloads and this one was just fetched.
    """
    for candidate in _candidates(name, directory):
        # Created exclusively rather than checked and then written: two
        # downloads at once - the tools run concurrently - could otherwise
        # both find a name free and the second overwrite the first.
        try:
            out = candidate.open("xb")
        except FileExistsError:
            pass
        else:
            # A name holds the whole file or nothing. Half a file under it
            # would be listed, read back broken, and keep the next download
            # of the same bytes from ever reusing the name.
            try:
                with out:
                    out.write(content)
            except OSError:
                candidate.unlink(missing_ok=True)
                raise
            return candidate
        if candidate.is_file() and candidate.read_bytes() == content:
            logbook.files.reused(len(content))
            candidate.touch()
            return candidate
    # Without the directory: this message can reach the client, and where
    # downloads land on somebody's disk is not the caller's business. The
    # filename is theirs already - it came from the document they asked for.
    raise FileExistsError(
        f"Too many files already named like {name!r} in the download directory."
    )


def _candidates(name: str, directory: Path) -> Iterator[Path]:
    """The plain name first, then the same name with a counter."""
    target = directory / name
    yield target
    stem, suffix = target.stem, target.suffix
    for counter in range(2, 1000):
        yield directory / f"{stem}-{counter}{suffix}"


def resolve(name: str, directory: Path) -> Path | None:
    """The downloaded file called ``name``, or ``None``.

    Used instead of an in-memory registry so a link keeps working after the
    server restarts: the file is on disk either way, and only the registration
    was ever tied to a process. The result is checked to be inside
    ``directory``, because the name arrives from the caller.

    The name is tried as given first, then percent-decoded. A file this
    server saved has a sanitized name already, and the directory is listed
    as it is, so a file put there by hand - ``my invoice.pdf`` - is found
    under the name it was listed with. Nothing else is tried: a near match
    would answer for a file the link does not name.

    A file :func:`_never_served` names is not found, whichever spelling
    reached it.
    """
    base = directory.resolve()
    for attempt in dict.fromkeys((_one_component(name), _one_component(unquote(name)))):
        if not attempt or _never_served(attempt):
            continue
        # A name the file system cannot take, too long for one, raises
        # rather than being absent. It is not a download either way.
        try:
            candidate = (directory / attempt).resolve()
            candidate.relative_to(base)
            if _never_served(candidate.name) or not candidate.is_file():
                continue
        except (OSError, ValueError):
            continue
        return candidate
    return None


def _one_component(name: str) -> str:
    """``name`` if it is a single path component as it stands, else empty.

    On Windows a colon names a stream of a file or a drive, and a trailing
    dot or space is dropped by the file system, so each reaches a file the
    listing calls by another name.
    """
    if name in ("", ".", "..") or any(c in name for c in "/\\\x00"):
        return ""
    if os.name == "nt" and (":" in name or name.endswith((".", " "))):
        return ""
    return name


# Enough to tell a client what it is holding. Anything unlisted is handed over
# as an opaque download rather than guessed at.
CONTENT_TYPES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".xml": "application/xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".txt": "text/plain",
    ".json": "application/json",
    ".csv": "text/csv",
}


def content_type_for(path: Path) -> str:
    """The content type of a saved file, from its extension."""
    return CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream")


# -- uploads --------------------------------------------------------------

# Exactly what the API takes, measured on 2026-08-20 rather than assumed:
# `.gif` is refused with `inacceptable_file_extension`, and `.xml` is accepted
# and parsed as an XRechnung — a file that is not one comes back as
# `invalid_xrechnung`. The web app states the same four types.
#
# A file on disk is typed by its extension rather than sniffed. The API
# validates the content anyway and rejects a mislabelled or damaged file, so a
# second opinion here would only be a second way to be wrong. A fetched file
# that arrives saying only "bytes" has no other evidence, and is the one case
# its first bytes decide, see `fetch._sniffed`.
#
# A subset of CONTENT_TYPES, taken from it rather than spelled again: an
# extension has one content type here, whether it arrives or leaves.
UPLOAD_TYPES: dict[str, str] = {
    extension: CONTENT_TYPES[extension]
    for extension in (".pdf", ".png", ".jpg", ".jpeg", ".xml")
}

# Verified 2026-08-20: 5 MiB exactly is still accepted, one byte more is
# refused with `max_file_size_exceeded`. Checked here so a caller finds out
# before spending a request on it.
MAX_UPLOAD = 5 * 1024 * 1024


# The extension a fetched file is given when its name has none the API takes,
# one per type: the first that names it, so a JPEG becomes `.jpg`.
_EXTENSION: dict[str, str] = {
    content_type: extension
    for extension, content_type in reversed(UPLOAD_TYPES.items())
}


class Upload(NamedTuple):
    """What an upload sends: the bytes, the name they go under, their type."""

    content: bytes
    name: str
    content_type: str


def too_large(label: str, size: int | None = None) -> ValidationError:
    """The refusal of a file above the ceiling, measured or only known to be."""
    ceiling = f"{MAX_UPLOAD / 1024 / 1024:g} MiB"
    measured = (
        f"is larger than {ceiling}"
        if size is None
        else f"is {size / 1024 / 1024:.1f} MiB"
    )
    return ValidationError(
        f"{label} {measured}. The API accepts at most {ceiling}, so this was not sent."
    )


def not_accepted(found: str) -> ValidationError:
    """The refusal of a type the API does not take, by extension or content type."""
    accepted_types = ", ".join(sorted(UPLOAD_TYPES))
    return ValidationError(
        f"The API does not accept {found}. It takes: {accepted_types}."
    )


def accepted(content: bytes, name: str, content_type: str, *, label: str) -> Upload:
    """The one check every upload passes, wherever its bytes came from.

    Something at all, the size, the type, and a name whose extension says
    that type. An empty file is no receipt whatever the API makes of it.
    The API is sent a file as what it is called, and a PNG named `.pdf` is
    refused by it only after it has arrived. Each source checks what it can earlier
    as well - a file's size before it is read, a response's before it is
    streamed - so nothing is read that this would refuse, but this is the
    check that holds, written once. ``label`` is what a refusal calls the
    file: its name, or where it was fetched from.
    """
    if not content:
        raise ValidationError(f"{label} is empty, so it was not sent.")
    if len(content) > MAX_UPLOAD:
        raise too_large(label, len(content))
    if content_type not in _EXTENSION:
        raise not_accepted(content_type or "a file without a content type")
    if UPLOAD_TYPES.get(PurePosixPath(name).suffix.lower()) != content_type:
        raise ValidationError(
            f"{name} arrived as {content_type}, which its extension does not "
            "say, so it was not sent."
        )
    return Upload(content, name, content_type)


def upload_name(disposition: str, url_path: str, content_type: str) -> str:
    """The name a fetched file is uploaded under, made safe and given its type.

    ``Content-Disposition`` first, then the last part of the URL's path,
    then a name of the type alone - each sanitized as a download's name is,
    because a server elsewhere wrote it. A name without an extension the API
    takes is given the type's: the end of a signed link is a key more often
    than a filename. One whose extension names another type keeps it, and
    :func:`accepted` refuses it.
    """
    name = (
        _safe_name(_header_name(disposition))
        # The last part as written: `/inbox/` ends in nothing, where a path
        # object would answer `inbox`.
        or _safe_name(unquote(url_path.rsplit("/", 1)[-1]))
        or "receipt"
    )
    if PurePosixPath(name).suffix.lower() in UPLOAD_TYPES:
        return name
    extension = _EXTENSION[content_type]
    return name[: MAX_NAME - len(extension)] + extension


def read_upload(raw_path: str, allowed: tuple[Path, ...]) -> Upload:
    """Read a local file for upload, the file system's refusals turned into answers."""
    with on_disk("read the file to upload"):
        return _read_upload(raw_path, allowed)


def _share(text: str) -> str:
    """The share a path names, as text and lowercased, or ``""`` for none."""
    return PureWindowsPath(text).drive.rstrip("\\").lower()


def _refuse_another_share(raw_path: str, allowed: tuple[Path, ...]) -> None:
    """Refuse a network path unless one of ``allowed`` names the same share.

    On Windows ``\\\\host\\share\\x.pdf`` is a path like any other, and the
    first call that touches it - ``resolve()`` and ``is_file()`` included -
    connects to ``host`` with the signed-in user's credentials. The path
    comes from the model, so that would send this server to a host of the
    prompt's choosing, which ``LXO_MCP_UPLOAD_URLS`` exists to prevent. So
    the share is compared as text, before anything reaches the file system.
    Any two separators open one on Windows, and the rule holds on every
    platform, so a path is answered the same wherever the server runs.

    The NT object prefix ``\\??\\`` reaches the same hosts in another
    spelling, ``\\??\\UNC\\host\\share``, and is never a way an upload has to
    be written, so it is refused whatever ``allowed`` says.
    """
    text = raw_path.lstrip()
    if _NT_PREFIX.match(text):
        raise _network_path_refused()
    if len(text) < 2 or text[0] not in "\\/" or text[1] not in "\\/":
        return
    share = _share(text)
    if not share or not any(_share(str(each)) == share for each in allowed):
        raise _network_path_refused()


_NT_PREFIX = re.compile(r"[\\/]\?\?[\\/]")


def _network_path_refused() -> ValidationError:
    return ValidationError(
        "A network path is read only when LXO_MCP_UPLOAD_DIRS names a "
        "directory on the same share. Give a path on this machine, or ask the "
        "account owner."
    )


def _inside(found: Path, directory: Path) -> bool:
    """Whether ``found``, resolved already, lies in ``directory``.

    A directory that cannot be resolved matches nothing.
    """
    try:
        found.relative_to(directory.expanduser().resolve())
    except (OSError, ValueError, RuntimeError):
        return False
    return True


def _read_upload(raw_path: str, allowed: tuple[Path, ...]) -> Upload:
    """Read a local file for upload, refusing what the API would refuse.

    ``allowed`` is ``LXO_MCP_UPLOAD_DIRS``, and empty when none is set. The
    path comes from the model, so where a directory is set, the file has to
    resolve inside one of them - links followed first, so one placed in a
    directory cannot point out of it. What the
    operating system refuses is left to the caller to turn into an answer.

    **The directory is checked before the file is looked for.** The other
    way round, a path outside it was answered "no file" or "outside the
    directory" depending on whether it existed - which tells the model what
    is on the disk where it may not upload from.

    **The file that was checked is the file that is read.** The path is
    resolved once, and the check, the look and the opening all go to what
    it resolved to. Checked resolved and read as given, a link swapped in
    between was followed out of the directory. The size and the bytes come
    from the one open file, and no more than the ceiling and one byte is
    read, so a file that grew after it was measured is refused without
    being loaded whole. The name and the type stay those of the path as
    given, which is what the caller called the file.

    **A relative path is refused.** It would be read from the directory
    the process was started in, which over stdio the client chooses, so
    the same words named one file here and another there. A path on a
    Windows drive without its root, or from the root without a drive, is
    relative in the same way.
    """
    _refuse_another_share(raw_path, allowed)
    missing = ValidationError(
        f"No file at {raw_path}. Give the path to an existing receipt."
    )
    try:
        path = Path(raw_path).expanduser()
    except RuntimeError:
        # `~` with no home directory to expand it to.
        raise missing from None
    if not path.is_absolute():
        raise ValidationError(
            f"{raw_path} is not a full path. Give the whole path of the file, "
            "from the drive or the root."
        )
    try:
        found: Path | None = path.resolve()
    except (OSError, RuntimeError):
        # A loop of links, or a part the file system will not look at.
        found = None
    if allowed and (found is None or not any(_inside(found, d) for d in allowed)):
        # Without the directory: it describes this machine, and the
        # person who can change it knows where it is.
        raise ValidationError(
            f"{path.name} is outside the directories this server may upload "
            "from. Move the file into one of them, or ask the account owner "
            "about LXO_MCP_UPLOAD_DIRS."
        )
    # Asked first for the plain answer: a directory cannot be opened on
    # Windows, and what refuses it there reads like a locked file.
    if found is None or not found.is_file():
        raise missing

    try:
        handle = found.open("rb")
    except FileNotFoundError:
        raise missing from None
    with handle:
        status = os.fstat(handle.fileno())
        if not stat.S_ISREG(status.st_mode):
            raise missing
        if status.st_size > MAX_UPLOAD:
            raise too_large(path.name, status.st_size)
        content_type = UPLOAD_TYPES.get(path.suffix.lower())
        if content_type is None:
            raise not_accepted(path.suffix or "no extension")
        content = handle.read(MAX_UPLOAD + 1)
    if len(content) > MAX_UPLOAD:
        raise too_large(path.name)
    return accepted(content, path.name, content_type, label=path.name)
