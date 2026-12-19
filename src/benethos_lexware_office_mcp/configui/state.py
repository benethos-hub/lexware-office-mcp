"""What this installation currently is, gathered in one place.

Every page asks the same questions — which file is being written, which value
won, what the permissions say — so they are answered once, here, rather than
four times with four slightly different ideas of precedence.

Read fresh rather than cached. The interface exists to change these files, and
a browser tab left open while somebody edits ``tools.json`` in an editor
should not go on showing what was true when the tab was opened.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ..errors import ConfigError
from ..policy import ToolPolicy
from ..settings import Settings, load_settings
from ..settings.envfile import read_env_file
from ..settings.locations import env_file_in_effect
from ..settings.parse import (
    csv_tuple,
    directories_text,
    directory_entries,
    upload_directories,
    user_path,
)
from .profiles import ProfileStore, profile_file

__all__ = [
    "CLI_SOURCE",
    "DEFAULT_SOURCE",
    "EDITABLE_KEYS",
    "ENV_SOURCE",
    "FILE_SOURCE",
    "LABELS",
    "LIST_KEYS",
    "NOT_ON_THE_PAGE",
    "SEARCH_SOURCE",
    "Installation",
    "defaults",
    "file_fields",
    "if_emptied",
    "list_items",
    "list_text",
    "downloads_dir",
    "resolved",
]

# The three settings with a role of their own, which the settings page
# leaves out: see SHOWN.
API_KEY = "LXO_MCP_API_KEY"
POLICY_KEY = "LXO_MCP_TOOL_POLICY"
BEARER_KEY = "LXO_MCP_BEARER_TOKEN"
# The one setting the settings page offers as a choice rather than a field,
# and the one the server does not refuse, so the page refuses it instead.
LOG_LEVEL_KEY = "LXO_MCP_LOG_LEVEL"
# A switch, offered as a choice too: on, off, or the default, which is on.
SETUP_PROMPT_KEY = "LXO_MCP_SETUP_PROMPT"
# The upload directories, one field for two names: the list, and the older
# name for one directory, which a save moves into the list. See file_fields.
UPLOAD_DIRS_KEY = "LXO_MCP_UPLOAD_DIRS"
OLD_UPLOAD_DIR_KEY = "LXO_MCP_UPLOAD_DIR"
UPLOAD_URLS_KEY = "LXO_MCP_UPLOAD_URLS"
# The settings the page shows as a list, one row per entry. See list_items.
LIST_KEYS = (UPLOAD_DIRS_KEY, UPLOAD_URLS_KEY)

# Where a setting actually comes from. Showing the file alone would be
# misleading exactly when it matters most: a real environment variable
# outranks it, and that is how a client starts this server with its own
# account. See settings/locations.py for the full precedence.
ENV_SOURCE = "Umgebung"
CLI_SOURCE = "Aufruf"
# Nobody named this file: the search of docs/concept/configuration.md
# section 7 found it when the process started, and it has been held since.
# Not a built-in default, which is the name of a file rather than a path to
# one.
SEARCH_SOURCE = "Suche"
FILE_SOURCE = "Datei"
DEFAULT_SOURCE = "Default"


@dataclass
class Installation:
    """The files this interface acts on, and the settings they produce."""

    settings: Settings
    env_path: Path
    cwd: Path = field(default_factory=Path.cwd)
    # Whether --tools-file named the policy file. The settings cannot say:
    # the path lands in them whichever named it, and the flag outranks the
    # variable, so the badge has to be told.
    tools_file_named: bool = False

    def __post_init__(self) -> None:
        # **Pinned once, at start**, exactly as the server pins its own: the
        # search of docs/concept/configuration.md section 7 can answer
        # differently the moment a file appears somewhere, and a process that
        # quietly changed which policy file it obeys - or edits - is the harder
        # thing to reason about. Deleting the pinned file therefore disables
        # everything rather than promoting the next candidate, which is the
        # safer failure.
        #
        # It also survives `reload`, which resolves only files and the
        # environment and would otherwise lose a path named on the command
        # line.
        self._policy_path = self.settings.policy_file()
        # Whether something named it, for the same reason: `reload` reads
        # files and the environment, and a --tools-file is in neither.
        self._policy_named = self.settings.tool_policy_path is not None

    @property
    def policy_path(self) -> Path:
        """The policy file this interface works on, fixed at start."""
        return self._policy_path

    @property
    def policy(self) -> ToolPolicy:
        """That file's flags, re-read on every question."""
        return ToolPolicy(self._policy_path)

    @property
    def profiles(self) -> ProfileStore:
        """The saved profiles that belong to that policy file."""
        return ProfileStore(profile_file(self._policy_path))

    def reload(self) -> None:
        """Resolve the settings again, after something was written.

        The policy file does not move with it: it was pinned at start and
        stays there for the life of the process, so saving a key cannot
        change which permissions this interface is editing.
        """
        self.settings = load_settings(env_file=self.env_path, cwd=self.cwd)

    # --- where a value comes from ------------------------------------------
    # In the order that decides: a real environment variable, then the command
    # line for the one setting it can name, then the .env, then the built-in
    # default. One .env, not several - `outranked_by` answers the case where
    # it is not the one a server would read, which is a statement about the
    # whole file rather than about a value.

    def file_env(self) -> dict[str, str]:
        """What the file this interface writes to holds right now."""
        return read_env_file(self.env_path)

    def outranked_by(self) -> Path | None:
        """A file a server would read *instead of* the one being edited.

        One ``.env`` applies and the others are not consulted, so a higher
        candidate does not shade a value here - it replaces the whole file.
        Editing then works, saves, and changes nothing about the server. The
        answer is on the overview beside the paths.

        ``None`` when this interface is already working on the file the search
        would pick, which is the ordinary case.
        """
        applies = env_file_in_effect(self.cwd)
        if applies is None or applies == self.env_path:
            return None
        return applies

    def source(self, key: str, env: dict[str, str] | None = None) -> tuple[str, str]:
        """Where this value comes from, in the order that decides, and a
        tooltip for its badge: which file, or which variable.

        A file is asked before the command line for one reason: the policy
        path lands in the settings whether it came from ``--tools-file`` or
        from ``LXO_MCP_TOOL_POLICY`` in a file, and calling the second one
        "Aufruf" would be wrong. When nothing names it at all, the search
        found it - which is not the same as a built-in default either.

        ``env`` is the file's content as :meth:`file_env` read it, for a page
        that asks about every setting in one go and wants the file read once
        rather than once per row. Left out, the file is read here.

        ``--tools-file`` is asked first of all for the policy file, because it
        outranks the environment: with both set, the path is the flag's.
        """
        named = "Mit --tools-file auf der Kommandozeile benannt."
        if key == POLICY_KEY and self.tools_file_named:
            return CLI_SOURCE, named
        if self.shadowed(key):
            return ENV_SOURCE, f"Umgebungsvariable {key}"
        supplier = self.source_file(key, env)
        if supplier is not None:
            return FILE_SOURCE, str(supplier)
        if key == POLICY_KEY:
            if self._policy_named:
                return CLI_SOURCE, named
            return SEARCH_SOURCE, "Beim Start gesucht und seitdem festgehalten."
        return DEFAULT_SOURCE, ""

    def source_file(self, key: str, env: dict[str, str] | None = None) -> Path | None:
        """The ``.env`` that supplies this value, if a file does.

        There is only one it can be. The settings this page reports were
        loaded from ``env_path`` alone, so a key it does not carry came from
        the environment or from nowhere - never from a neighbouring file.
        """
        if self.shadowed(key):
            return None
        if env is None:
            env = self.file_env()
        if env.get(key, "").strip():
            return self.env_path
        return None

    def shadowed(self, key: str) -> bool:
        """Whether writing this key here would have no effect.

        True when a real environment variable sets it, which outranks every
        file. Worth saying before somebody types a value into a form and
        wonders why the server ignores it.
        """
        return bool(os.environ.get(key, "").strip())

    def has_api_key(self) -> bool:
        return bool(self.settings.api_key)


def downloads_dir(settings: Settings) -> str:
    """The download directory, or why there is none.

    Without a home and without ``LXO_MCP_DOWNLOAD_DIR`` nothing resolves, and
    the page says so in the server's own words rather than failing to render.
    """
    try:
        return str(settings.download_directory())
    except ConfigError as exc:
        return str(exc)


@dataclass(frozen=True, slots=True)
class Shown:
    """One setting as the settings page shows it.

    The key, the label a person reads beside it, and how a value in effect
    reads - not what a file says, but what the process resolved. A setting
    added to the server is added here once, and the page, the labels and
    the placeholders follow.
    """

    key: str
    label: str
    show: Callable[[Settings], str]


# The settings the settings page offers, in the order the settings sample
# introduces them. Not the key and the token, which have forms of their own,
# one because it is never shown back and one because it must never be
# blank. Not `LXO_MCP_TOOL_POLICY` either: it decides which policy file this
# interface is editing, and changing that from inside would swap the page's
# own subject out under it. The command line says which one to work on, and
# the overview shows which one won.
SHOWN: tuple[Shown, ...] = (
    Shown("LXO_MCP_BASE_URL", "API-Adresse", lambda s: s.base_url),
    Shown(
        "LXO_MCP_APP_BASE_URL",
        "Web-App für Deeplinks",
        lambda s: s.app_base_url,
    ),
    Shown("LXO_MCP_DOWNLOAD_DIR", "Downloads", downloads_dir),
    Shown(
        "LXO_MCP_KEPT_DOWNLOADS",
        "Downloads im Cache (die neuesten)",
        lambda s: str(s.downloads_kept() or "alle"),
    ),
    Shown(
        UPLOAD_DIRS_KEY,
        "Uploads nur aus",
        lambda s: directories_text(s.upload_paths) or "überall",
    ),
    Shown(
        UPLOAD_URLS_KEY,
        "Uploads von Adressen",
        lambda s: ", ".join(s.upload_urls) or "keine",
    ),
    Shown(
        "LXO_MCP_TIMEOUT",
        "Zeitlimit je Anfrage (s)",
        lambda s: f"{s.timeout:g}",
    ),
    Shown("LXO_MCP_RATE", "Anfragen pro Sekunde", lambda s: f"{s.rate:g}"),
    Shown("LXO_MCP_BURST", "Burst", lambda s: str(s.burst)),
    Shown("LXO_MCP_PAGE_SIZE", "Zeilen je Seite", lambda s: str(s.page_size)),
    Shown(
        "LXO_MCP_PDF_PAGES",
        "PDF-Seiten je Ansicht",
        lambda s: str(s.pdf_pages),
    ),
    Shown(LOG_LEVEL_KEY, "Protokollstufe", lambda s: s.log_level),
    Shown(
        SETUP_PROMPT_KEY,
        "Prompt „Set up Lexware Office“",
        lambda s: "an" if s.setup_prompt else "aus",
    ),
)

LABELS: dict[str, str] = {shown.key: shown.label for shown in SHOWN}
EDITABLE_KEYS: tuple[str, ...] = tuple(shown.key for shown in SHOWN)

# The settings the server reads that no page offers: how the server is
# reached, which a container or the command line decides, and the port this
# interface is served on, which a page could not move under itself. Named
# here so a setting added to the server is placed or left out on purpose.
NOT_ON_THE_PAGE: tuple[str, ...] = (
    "LXO_MCP_TRANSPORT",
    "LXO_MCP_GENERATE_BEARER_TOKEN",
    "LXO_MCP_HTTP_HOST",
    "LXO_MCP_HTTP_PORT",
    "LXO_MCP_HTTP_PATH",
    "LXO_MCP_ALLOWED_HOSTS",
    "LXO_MCP_EXIT_ON_CONFIG_CHANGE",
    "LXO_MCP_SETUP_PORT",
)


def resolved(inst: Installation) -> dict[str, str]:
    """What each setting actually is in this process, not what a file says."""
    return {shown.key: shown.show(inst.settings) for shown in SHOWN}


def defaults() -> dict[str, str]:
    """What each editable setting is when nothing sets it, read the same way."""
    settings = Settings()
    return {shown.key: shown.show(settings) for shown in SHOWN}


def list_items(key: str, text: str) -> list[str]:
    """A list setting's text as the rows the page shows, one entry each.

    The directories are read as the server reads them, so an entry with a
    comma in its name is one row. An address has no such form: a comma in
    one is written ``%2C``, so the text is split at every comma.
    """
    if key == UPLOAD_DIRS_KEY:
        return directory_entries(text)
    return list(csv_tuple(text))


def list_text(key: str, rows: list[str]) -> str:
    """The rows a form sent for a list setting, as the text the file holds.

    The inverse of :func:`list_items`. A blank row is no entry, so a row
    emptied in the form is a row removed. A directory with a comma in its
    name is quoted here, so the person types none of that.
    """
    entries = [row.strip() for row in rows if row.strip()]
    if key == UPLOAD_DIRS_KEY:
        return directories_text(entries)
    return ",".join(entries)


def file_fields(env: dict[str, str]) -> dict[str, str]:
    """The file's settings as the settings page shows them in its fields.

    One difference from the file: the upload directories it holds under
    both names are one list, in the field of the new name, as the server
    reads them. Each entry keeps its spelling, ``~`` included, so a file
    copied to another account still means that account's home. A list it
    cannot read is shown as written, the older name behind it, so the page
    can say what is wrong rather than hide it.
    """
    listed = env.get(UPLOAD_DIRS_KEY, "").strip()
    older = env.get(OLD_UPLOAD_DIR_KEY, "").strip()
    fields = {key: value for key, value in env.items() if key != OLD_UPLOAD_DIR_KEY}
    if not older:
        return fields
    try:
        upload_directories(
            listed,
            older,
            list_name=UPLOAD_DIRS_KEY,
            single_name=OLD_UPLOAD_DIR_KEY,
        )
    except ConfigError:
        text = ", ".join(part for part in (listed, directories_text([older])) if part)
    else:
        text = directories_text(_as_written(listed, older))
    fields[UPLOAD_DIRS_KEY] = text
    return fields


def _as_written(listed: str, older: str) -> list[str]:
    """The entries of both names as written, a directory named twice once.

    Two entries are the same directory by the rule the server reads them
    with, and the first spelling is kept.
    """
    unique: dict[str, str] = {}
    for entry in [*directory_entries(listed), older]:
        path = user_path(entry, name=UPLOAD_DIRS_KEY)
        if path is not None:
            unique.setdefault(os.path.normcase(os.path.normpath(path)), entry)
    return list(unique.values())


def if_emptied(inst: Installation) -> dict[str, str]:
    """What each editable setting would be with its field left empty.

    The placeholder of an empty field, which is what leaving it empty means:
    the built-in default, unless another setting changes it. A download
    directory a person named is cleaned only when the count says so too, so
    there an empty count keeps every download. Read the way a save would
    read it, the file as it is with this one field emptied, and the built-in
    default where the rest is something the server refuses.
    """
    present = {
        key: value
        for key, value in os.environ.items()
        if key.startswith("LXO_MCP_") and value.strip()
    }
    current = {**inst.file_env(), **present}
    fallback = defaults()
    found: dict[str, str] = {}
    for shown in SHOWN:
        empty = {shown.key: ""}
        if shown.key == UPLOAD_DIRS_KEY:
            # The field stands for both names, and a save moves the older one.
            empty[OLD_UPLOAD_DIR_KEY] = ""
        try:
            emptied = load_settings(env={**current, **empty})
        except ConfigError:
            found[shown.key] = fallback[shown.key]
        else:
            found[shown.key] = shown.show(emptied)
    return found
