"""The settings of one server process, resolved once at startup.

Every setting is an ``LXO_MCP_`` variable, read from the one ``.env`` that
applies and then from the real environment, which has the last word. Which
file applies is ``locations``, how one value is read is ``parse``, and
reading and writing a ``.env`` itself is ``envfile``.
"""

from __future__ import annotations

import contextlib
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from .. import logbook
from ..errors import ConfigError, opened_by, register_secret
from . import locations
from .envfile import read_env_file
from .parse import (
    as_float,
    as_int,
    credential,
    csv_tuple,
    flag,
    https_url,
    plain_path,
    upload_directories,
    url_prefixes,
    user_path,
)

__all__ = [
    "DEFAULT_APP_BASE_URL",
    "DEFAULT_BASE_URL",
    "DEFAULT_PAGE_SIZE",
    "DEFAULT_KEPT_DOWNLOADS",
    "DEFAULT_PDF_PAGES",
    "LOG_LEVELS",
    "LOOPBACK_NAMES",
    "MAX_PAGE_SIZE",
    "MAX_PDF_PAGES",
    "TRANSPORTS",
    "Settings",
    "load_settings",
    "new_bearer_token",
    "plain_path",
    "refuse_settings_directory",
]


def new_bearer_token() -> str:
    """A bearer token as this server generates one: 64 URL-safe characters.

    48 random bytes, 384 bits. The first start over HTTP and the
    configuration interface both make one here, so they are alike. A token
    a person set keeps working whatever its length.
    """
    return secrets.token_urlsafe(48)


LOG_LEVELS: tuple[str, ...] = (
    "DEBUG",
    "INFO",
    "WARNING",
    "ERROR",
    "CRITICAL",
)

DEFAULT_BASE_URL = "https://api.lexware.io"
DEFAULT_APP_BASE_URL = "https://app.lexware.de"

# Deliberately below the documented ceiling of 2 requests per second. The API
# documentation warns that enforcing the limit without a buffer commonly
# produces 429s once network jitter shifts the arrival times.
DEFAULT_RATE = 1.5
DEFAULT_BURST = 2
DEFAULT_TIMEOUT = 30.0
DEFAULT_PAGE_SIZE = 25
# Verified against the live API on 2026-08-20: `size=251` is rejected with
# "parameter 'size' must be equal or lower than 250". The 25 the documentation
# mentions is the upstream default, not the ceiling.
MAX_PAGE_SIZE = 250

# How many pages of a PDF `read_download` renders when the caller does not
# say. Deliberately *not* called a page size: `LXO_MCP_PAGE_SIZE` above is
# rows per page of a list, and confusing the two would be easy. A rendered
# page costs roughly two thousand tokens whatever it weighs in bytes, so ten
# is already a substantial answer. No ceiling is imposed, because unlike the
# page size there is no upstream limit to derive one from, and a caller can
# still override it per call.
DEFAULT_PDF_PAGES = 10

# The most pages one read_download renders, whatever the call asks for. At
# roughly two thousand tokens a page this is already far past any context
# worth spending, and it bounds the CPU a single call can take.
MAX_PDF_PAGES = 100

# The download directory is a cache of the newest downloads: every document is
# in Lexware Office and one API call away, so a file past the bound is fetched
# again rather than kept. The same number bounds `resources/list`, which the
# SDK sends whole. See `Settings.downloads_kept` for where it applies.
DEFAULT_KEPT_DOWNLOADS = 100

DEFAULT_LOG_LEVEL = "INFO"

# The HTTP transport. Loopback by default because a bind address is the one
# setting where a careless default is a security hole rather than an
# inconvenience. A container overrides it, and whoever changes it elsewhere is
# saying they mean to.
DEFAULT_HTTP_HOST = "127.0.0.1"
DEFAULT_HTTP_PORT = 8770
# The configuration interface, one above the transport, as the Compose files
# publish the two, so a server already listening on its port does not end
# `setup` with "in use".
DEFAULT_SETUP_PORT = DEFAULT_HTTP_PORT + 1
# The names under which a bind reaches this machine only. Checked wherever a
# bind address or a Host header decides whether somebody else could be on
# the other end.
LOOPBACK_NAMES: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})
DEFAULT_HTTP_PATH = "/mcp"
TRANSPORTS: tuple[str, ...] = ("stdio", "streamable-http", "sse")
DEFAULT_TRANSPORT = "stdio"


def _env_lookup(
    cwd: Path | None = None, env_file: Path | None = None
) -> dict[str, str]:
    """One file, then the real environment, which has the last word.

    **The files do not combine.** The ``.env`` that applies is the one
    :func:`.locations.env_file_in_effect` picks, exactly as the policy file is one file
    rather than a merge of several, and for the same reason: a setting has to
    be traceable to the file a person edited, and a value arriving from a file
    they did not name is one they cannot see.

    The environment is a different layer and does merge over the top. A
    container passes its transport settings that way while the key lives in
    the mounted file, so the two have to be readable together.

    **An empty variable is not set.** Compose writes ``${FOO}`` as an empty
    string when ``FOO`` is undefined, and an empty value winning over the
    file would put the default in place of what the file says, while the
    configuration interface - which asks the same question - names the file
    as the source.
    """
    merged: dict[str, str] = {}
    applies = locations.env_file_in_effect(cwd, env_file)
    if applies is not None:
        merged.update(read_env_file(applies))
    merged.update((key, value) for key, value in os.environ.items() if value.strip())
    return merged


@dataclass(frozen=True, slots=True)
class Settings:
    """Resolved configuration for one server process."""

    api_key: str | None = None
    base_url: str = DEFAULT_BASE_URL
    app_base_url: str = DEFAULT_APP_BASE_URL
    download_path: Path | None = None
    # The directories an upload may be read from. None set, any path is read.
    upload_paths: tuple[Path, ...] = ()
    # Whether LXO_MCP_UPLOAD_DIR, the older name, holds one of them.
    upload_dir_legacy: bool = False
    # The addresses an upload may be fetched from. None set, none is fetched.
    upload_urls: tuple[str, ...] = ()
    timeout: float = DEFAULT_TIMEOUT
    rate: float = DEFAULT_RATE
    burst: int = DEFAULT_BURST
    page_size: int = DEFAULT_PAGE_SIZE
    pdf_pages: int = DEFAULT_PDF_PAGES
    # None when not set, which is not the same as any number: see below.
    kept_downloads: int | None = None
    log_level: str = DEFAULT_LOG_LEVEL
    tool_policy_path: Path | None = None
    transport: str = DEFAULT_TRANSPORT
    http_host: str = DEFAULT_HTTP_HOST
    http_port: int = DEFAULT_HTTP_PORT
    setup_port: int = DEFAULT_SETUP_PORT
    http_path: str = DEFAULT_HTTP_PATH
    bearer_token: str | None = None
    allowed_hosts: tuple[str, ...] = ()
    exit_on_config_change: bool = False
    generate_bearer_token: bool = False
    # Whether a client over stdio is offered the prompt that opens the
    # configuration interface, see offers_setup_prompt.
    setup_prompt: bool = True
    # Where a key saved after startup is looked for, see require_api_key.
    # Set only when there was no key to start with, from the file or from a
    # variable, so it never stands in for a key this process was given.
    late_key_file: Path | None = None

    def downloads_kept(self) -> int | None:
        """How many downloads the directory keeps, or ``None`` for all of them.

        The cache directory of this user is cleaned by default, since that is
        what a cache directory is for. A directory named by
        ``LXO_MCP_DOWNLOAD_DIR`` may be somebody's own folder, so nothing is
        deleted there unless ``LXO_MCP_KEPT_DOWNLOADS`` says so as well. Zero
        keeps everything, anywhere.
        """
        if self.kept_downloads is not None:
            return self.kept_downloads or None
        return DEFAULT_KEPT_DOWNLOADS if self.download_path is None else None

    def downloads_listed(self) -> int:
        """How many downloads ``resources/list`` names. Always a bound."""
        return self.kept_downloads or DEFAULT_KEPT_DOWNLOADS

    def offers_setup_prompt(self) -> bool:
        """Whether the client is offered the prompt that opens ``setup``.

        Over stdio alone, where the server runs on the machine the person
        sits at, and unless ``LXO_MCP_SETUP_PROMPT`` withholds it. A prompt
        is the person's to pick by convention only: a client that hands its
        prompts to the model lets the model open the interface, so whoever
        runs such a client switches it off. Everything that names the prompt
        asks here, so nothing points to one that is not there.
        """
        return self.transport == "stdio" and self.setup_prompt

    def policy_file(self) -> Path:
        """Where this process reads and writes its per-tool policy."""
        return self.tool_policy_path or locations.tool_policy_file()

    def download_directory(self) -> Path:
        """Where downloads go: ``LXO_MCP_DOWNLOAD_DIR``, or this user's cache.

        Raises :class:`ConfigError` when neither resolves, which is no home
        and no setting. What that means is the caller's to decide - a
        download says what to set, a clean-up has nothing to clean - so it
        is raised here rather than answered.
        """
        return self.download_path or locations.download_dir()

    def require_api_key(self) -> str:
        """Return the API key, or explain how to supply one.

        Settings resolve without a key on purpose, so that the server starts,
        lists its tools and runs its tests without credentials. Only a call
        that actually reaches the API needs one.
        """
        if self.api_key:
            return self.api_key
        late = self._key_saved_since_startup()
        if late:
            return late
        # Deliberately without the path of the .env: this message reaches
        # the client and a model's context, where a directory layout is
        # nothing anybody can act on. The command names the file on the
        # machine, which is where somebody can.
        raise ConfigError(
            "No API key configured for this server. Save one in the "
            f"configuration interface, {opened_by(self.offers_setup_prompt())}"
            "`benethos-lexware-office-mcp setup` on the machine the server "
            "runs on, and it is used from the next call on. Setting "
            "LXO_MCP_API_KEY works as well."
        )

    def _key_saved_since_startup(self) -> str | None:
        """A key written into the settings file after this process started.

        The first thing anybody does with a new installation is save a key,
        and a server that read its settings before that would refuse every
        call until its client restarted it - which a person has no reason
        to expect, since the permissions saved beside it apply at once. So
        the file is read again for the key alone, and only while there is
        none: a key this process was given is never replaced under it.
        """
        if self.late_key_file is None or not self.late_key_file.is_file():
            return None
        try:
            saved = read_env_file(self.late_key_file)
        except ConfigError:
            # The reader's message names the file, and this one reaches the
            # model. The file is named on stderr instead.
            logbook.lifecycle.late_key_unreadable(self.late_key_file)
            raise ConfigError(
                "No API key could be read: the settings file a key is saved to "
                "could not be read. The server's log names the file."
            ) from None
        raw = saved.get("LXO_MCP_API_KEY", "").strip()
        key = credential(raw or None, name="LXO_MCP_API_KEY")
        register_secret(key)
        return key


def load_settings(
    env: dict[str, str] | None = None,
    *,
    cwd: Path | None = None,
    env_file: Path | None = None,
) -> Settings:
    """Resolve settings from the environment.

    ``env`` is injectable so the test suite never touches the real
    environment or the user's config directory. ``env_file`` is a file named
    on the command line, read after the search and before the environment.
    """
    source = env if env is not None else _env_lookup(cwd, env_file)

    def get(name: str) -> str | None:
        value = source.get(f"LXO_MCP_{name}")
        return value.strip() if isinstance(value, str) else None

    api_key = get("API_KEY") or None
    register_secret(api_key)
    credential(api_key, name="LXO_MCP_API_KEY")
    late_key_file = (
        _file_a_key_is_saved_to(cwd, env_file)
        if api_key is None and env is None
        else None
    )

    log_level = (get("LOG_LEVEL") or DEFAULT_LOG_LEVEL).upper()
    if log_level not in LOG_LEVELS:
        log_level = DEFAULT_LOG_LEVEL

    transport = (get("TRANSPORT") or DEFAULT_TRANSPORT).lower()
    if transport not in TRANSPORTS:
        transport = DEFAULT_TRANSPORT

    bearer_token = get("BEARER_TOKEN") or None
    register_secret(bearer_token)
    credential(bearer_token, name="LXO_MCP_BEARER_TOKEN")

    # Only something that restarts the process may ask for this, so it is
    # off unless said otherwise. The container image says otherwise.
    exit_on_change = flag(get("EXIT_ON_CONFIG_CHANGE"))
    generate_token = flag(get("GENERATE_BEARER_TOKEN"))
    # On unless said otherwise, and then off for anything but a yes, the
    # way every other switch reads an odd value.
    prompt_raw = get("SETUP_PROMPT")
    setup_prompt = flag(prompt_raw) if prompt_raw else True

    allowed_hosts = csv_tuple(get("ALLOWED_HOSTS"))

    settings = Settings(
        api_key=api_key,
        base_url=https_url(get("BASE_URL"), DEFAULT_BASE_URL, name="LXO_MCP_BASE_URL"),
        app_base_url=https_url(
            get("APP_BASE_URL"), DEFAULT_APP_BASE_URL, name="LXO_MCP_APP_BASE_URL"
        ),
        download_path=user_path(get("DOWNLOAD_DIR"), name="LXO_MCP_DOWNLOAD_DIR"),
        # The list, and the older name for one directory, read beside it.
        upload_paths=upload_directories(
            get("UPLOAD_DIRS"),
            get("UPLOAD_DIR"),
            list_name="LXO_MCP_UPLOAD_DIRS",
            single_name="LXO_MCP_UPLOAD_DIR",
        ),
        upload_dir_legacy=bool(get("UPLOAD_DIR")),
        upload_urls=url_prefixes(
            get("UPLOAD_URLS"), name="LXO_MCP_UPLOAD_URLS", loopback=LOOPBACK_NAMES
        ),
        timeout=as_float(get("TIMEOUT"), DEFAULT_TIMEOUT, name="LXO_MCP_TIMEOUT"),
        rate=as_float(get("RATE"), DEFAULT_RATE, name="LXO_MCP_RATE"),
        burst=as_int(get("BURST"), DEFAULT_BURST, name="LXO_MCP_BURST"),
        page_size=as_int(
            get("PAGE_SIZE"),
            DEFAULT_PAGE_SIZE,
            name="LXO_MCP_PAGE_SIZE",
            maximum=MAX_PAGE_SIZE,
        ),
        pdf_pages=as_int(
            get("PDF_PAGES"),
            DEFAULT_PDF_PAGES,
            name="LXO_MCP_PDF_PAGES",
            maximum=MAX_PDF_PAGES,
        ),
        kept_downloads=(
            as_int(kept_raw, 0, name="LXO_MCP_KEPT_DOWNLOADS", minimum=0)
            if (kept_raw := get("KEPT_DOWNLOADS"))
            else None
        ),
        tool_policy_path=user_path(get("TOOL_POLICY"), name="LXO_MCP_TOOL_POLICY"),
        log_level=log_level,
        transport=transport,
        http_host=get("HTTP_HOST") or DEFAULT_HTTP_HOST,
        http_port=as_int(
            get("HTTP_PORT"), DEFAULT_HTTP_PORT, name="LXO_MCP_HTTP_PORT", maximum=65535
        ),
        setup_port=as_int(
            get("SETUP_PORT"),
            DEFAULT_SETUP_PORT,
            name="LXO_MCP_SETUP_PORT",
            maximum=65535,
        ),
        http_path=get("HTTP_PATH") or DEFAULT_HTTP_PATH,
        bearer_token=bearer_token,
        allowed_hosts=allowed_hosts,
        exit_on_config_change=exit_on_change,
        generate_bearer_token=generate_token,
        setup_prompt=setup_prompt,
        late_key_file=late_key_file,
    )
    refuse_settings_directory(
        settings, cwd, env_file, real=env is None, named=env_file is not None
    )
    return settings


def refuse_settings_directory(
    settings: Settings,
    cwd: Path | None,
    env_file: Path | None,
    *,
    real: bool,
    named: bool,
) -> None:
    """Refuse a download directory that is where the settings live.

    The configuration directory, the directory of the ``.env`` in effect,
    or that of the policy file. The download tools never list, hand out or
    delete a dot-file, ``tools.json`` or ``tool_profiles.json``, see
    ``files.storage``. This is the second line: a directory that holds the
    settings is never used as a download directory at all.

    An injected ``env`` never touches the user's configuration directory,
    so the ``.env`` in effect is looked for only in the real environment or
    when a file is named, and the policy file only in the real environment
    unless a setting names it. A directory that cannot be found or resolved
    is not compared.

    ``load_settings`` calls it, and the command line again once
    ``--tools-file`` has named a policy file the settings did not.
    """
    if settings.download_path is None:
        return
    places: list[Path] = []
    with contextlib.suppress(ConfigError):
        places.append(locations.config_dir())
    if real or named:
        found = locations.env_file_in_effect(cwd, env_file)
        if found is not None:
            places.append(found.parent)
    if settings.tool_policy_path is not None:
        places.append(settings.tool_policy_path.parent)
    elif real:
        with contextlib.suppress(ConfigError):
            places.append(locations.tool_policy_file().parent)
    try:
        downloads = settings.download_path.resolve()
    except OSError:
        return
    for place in places:
        try:
            same = place.resolve() == downloads
        except OSError:
            continue
        if same:
            raise ConfigError(
                "LXO_MCP_DOWNLOAD_DIR names the directory the settings live "
                "in. Choose a directory of its own."
            )


def _file_a_key_is_saved_to(cwd: Path | None, env_file: Path | None) -> Path | None:
    """The ``.env`` the configuration interface would write the key into.

    No home and no file named: nowhere.
    """
    try:
        return locations.env_file_to_write(env_file, cwd)
    except ConfigError:
        return None
