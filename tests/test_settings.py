"""Settings resolution. No real environment and no config directory involved."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from benethos_lexware_office_mcp import settings as C
from benethos_lexware_office_mcp.errors import ConfigError
from benethos_lexware_office_mcp.settings import (
    DEFAULT_APP_BASE_URL,
    DEFAULT_BASE_URL,
    DEFAULT_BURST,
    DEFAULT_HTTP_PORT,
    DEFAULT_PAGE_SIZE,
    DEFAULT_RATE,
    MAX_PAGE_SIZE,
    Settings,
    load_settings,
    new_bearer_token,
)
from benethos_lexware_office_mcp.settings import locations as L


def test_defaults_are_safe() -> None:
    settings = load_settings({})
    assert settings.api_key is None
    assert settings.tool_policy_path is None
    assert settings.base_url == DEFAULT_BASE_URL
    assert settings.app_base_url == DEFAULT_APP_BASE_URL
    assert settings.page_size == DEFAULT_PAGE_SIZE


def test_rate_default_stays_below_the_documented_ceiling() -> None:
    """The API allows 2 per second and warns against aiming exactly at it."""
    settings = load_settings({})
    assert settings.rate < 2.0
    assert settings.rate == DEFAULT_RATE
    assert settings.burst == DEFAULT_BURST


def test_environment_overrides_defaults() -> None:
    settings = load_settings(
        {
            # pragma: allowlist secret
            "LXO_MCP_API_KEY": "key-0123456789",
            "LXO_MCP_TOOL_POLICY": "/somewhere/tools.json",
            "LXO_MCP_BASE_URL": "https://example.invalid/",
            "LXO_MCP_RATE": "0.5",
            "LXO_MCP_BURST": "4",
            "LXO_MCP_PAGE_SIZE": "10",
            "LXO_MCP_TIMEOUT": "5",
        }
    )
    assert settings.api_key == "key-0123456789"
    assert settings.tool_policy_path == Path("/somewhere/tools.json")
    assert settings.rate == 0.5
    assert settings.burst == 4
    assert settings.page_size == 10
    assert settings.timeout == 5.0


def test_a_download_directory_under_home_is_expanded() -> None:
    """The policy path always was. `~/Belege` stayed a literal `~` folder."""
    settings = load_settings({"LXO_MCP_DOWNLOAD_DIR": "~/Belege"})

    assert settings.download_path == Path("~/Belege").expanduser()
    assert "~" not in str(settings.download_path)


def test_trailing_slash_is_stripped_from_urls() -> None:
    """So that joining a path never produces a double slash."""
    settings = load_settings({"LXO_MCP_BASE_URL": "https://example.invalid/"})
    assert settings.base_url == "https://example.invalid"


@pytest.mark.parametrize(
    "env",
    [
        {"LXO_MCP_RATE": "not-a-number"},
        {"LXO_MCP_RATE": "0"},
        {"LXO_MCP_BURST": "0"},
        {"LXO_MCP_TIMEOUT": "-1"},
        {"LXO_MCP_PAGE_SIZE": "251"},
        # float() accepts both. nan never lets a request through, inf
        # switches the limiter off.
        {"LXO_MCP_RATE": "nan"},
        {"LXO_MCP_RATE": "inf"},
        {"LXO_MCP_TIMEOUT": "inf"},
        {"LXO_MCP_PDF_PAGES": "101"},
        {"LXO_MCP_KEPT_DOWNLOADS": "-1"},
        {"LXO_MCP_KEPT_DOWNLOADS": "many"},
        # The key travels to this address, so never in the clear.
        {"LXO_MCP_BASE_URL": "http://api.lexware.io"},
        {"LXO_MCP_BASE_URL": "api.lexware.io"},
        {"LXO_MCP_APP_BASE_URL": "http://app.lexware.de"},
        # urlsplit raises on this rather than answering.
        {"LXO_MCP_BASE_URL": "https://[::1"},
        {"LXO_MCP_APP_BASE_URL": "https://[::1]:x"},
    ],
)
def test_invalid_values_are_rejected(env: dict[str, str]) -> None:
    with pytest.raises(ConfigError):
        load_settings(env)


@pytest.mark.parametrize(
    "key",
    [
        "LXO_MCP_DOWNLOAD_DIR",
        "LXO_MCP_UPLOAD_DIR",
        "LXO_MCP_UPLOAD_DIRS",
        "LXO_MCP_TOOL_POLICY",
    ],
)
def test_a_tilde_without_a_home_names_the_setting(
    monkeypatch: pytest.MonkeyPatch, key: str
) -> None:
    """Path.expanduser raises RuntimeError when no home resolves."""
    monkeypatch.setattr(C.os.path, "expanduser", lambda path: path)

    with pytest.raises(ConfigError, match=key):
        load_settings({key: "~/lexware"})


@pytest.mark.parametrize("value", ["inbox", "./inbox", "../inbox", "Belege/2026"])
def test_a_relative_upload_directory_stops_the_start(value: str) -> None:
    """It was resolved against wherever the process was started, at every
    call, so the fence stood somewhere else in every client."""
    with pytest.raises(ConfigError, match="LXO_MCP_UPLOAD_DIR must be a full path"):
        load_settings({"LXO_MCP_UPLOAD_DIR": value})


@pytest.mark.parametrize("character", ["\t", "\n", "\r", "\x00", "\x1b", "\x7f"])
@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("LXO_MCP_UPLOAD_DIR", "~/Bel{}ege"),
        ("LXO_MCP_UPLOAD_DIRS", "~/inbox, ~/Bel{}ege"),
        ("LXO_MCP_UPLOAD_URLS", "https://files.exa{}mple.com/inbox/"),
        ("LXO_MCP_UPLOAD_URLS", "https://files.example.com/in{}box/"),
        ("LXO_MCP_UPLOAD_URLS", "https://a.example/,{}https://b.example/"),
    ],
)
def test_a_control_character_in_an_upload_setting_stops_the_start(
    key: str, value: str, character: str
) -> None:
    """urlsplit drops a tab or a line break without a word, so a prefix with
    one in its host allowed the host without it."""
    with pytest.raises(ConfigError) as excinfo:
        load_settings({key: value.format(character)})

    assert str(excinfo.value).startswith(f"{key} contains a tab, a line break")
    assert character not in str(excinfo.value)


def test_an_upload_setting_is_stripped_at_its_ends_as_every_setting_is(
    tmp_path: Path,
) -> None:
    """A line break after the value is no part of it."""
    settings = load_settings(
        {
            "LXO_MCP_UPLOAD_DIR": f" {tmp_path}\n",
            "LXO_MCP_UPLOAD_URLS": "\thttps://files.example.com/inbox/\r\n",
        }
    )

    assert settings.upload_paths == (tmp_path,)
    assert settings.upload_urls == ("https://files.example.com/inbox/",)


def test_a_full_upload_directory_is_taken_and_so_is_one_under_home(
    tmp_path: Path,
) -> None:
    assert load_settings({"LXO_MCP_UPLOAD_DIR": str(tmp_path)}).upload_paths == (
        tmp_path,
    )
    (under_home,) = load_settings({"LXO_MCP_UPLOAD_DIR": "~/Belege"}).upload_paths
    assert under_home == Path("~/Belege").expanduser()


def upload_paths(**env: str) -> tuple[Path, ...]:
    return load_settings({f"LXO_MCP_{k}": v for k, v in env.items()}).upload_paths


def test_a_list_of_upload_directories_is_read_in_order(tmp_path: Path) -> None:
    a, b = tmp_path / "a", tmp_path / "b"

    assert upload_paths(UPLOAD_DIRS=f"{b},{a}") == (b, a)
    # Blanks around an entry are no part of it, and an empty one is nothing.
    assert upload_paths(UPLOAD_DIRS=f"  {a} ,  {b}  ,, ") == (a, b)


def test_an_entry_with_a_comma_is_quoted(tmp_path: Path) -> None:
    named = tmp_path / "Belege, 2026"
    other = tmp_path / "other"

    assert upload_paths(UPLOAD_DIRS=f'"{named}"') == (named,)
    assert upload_paths(UPLOAD_DIRS=f'{other}, "{named}"') == (other, named)


def test_a_double_quote_inside_a_quoted_entry_is_doubled(tmp_path: Path) -> None:
    """Only text is read here, so the name need not be one a disk allows."""
    named = tmp_path / 'the "good" ones, kept'

    written = f'"{tmp_path}{os.sep}the ""good"" ones, kept"'

    assert upload_paths(UPLOAD_DIRS=written) == (named,)


def test_the_older_name_is_one_directory_never_split(tmp_path: Path) -> None:
    named = tmp_path / "Belege, 2026"

    assert upload_paths(UPLOAD_DIR=str(named)) == (named,)


def test_both_names_add_up_the_list_first(tmp_path: Path) -> None:
    a, b, old = tmp_path / "a", tmp_path / "b", tmp_path / "old"

    assert upload_paths(UPLOAD_DIRS=f"{a},{b}", UPLOAD_DIR=str(old)) == (a, b, old)


def test_a_directory_named_twice_counts_once(tmp_path: Path) -> None:
    a, b = tmp_path / "a", tmp_path / "b"

    assert upload_paths(UPLOAD_DIRS=f"{a},{b},{a}") == (a, b)
    assert upload_paths(UPLOAD_DIRS=f"{a},{b}", UPLOAD_DIR=str(b)) == (a, b)


@pytest.mark.skipif(os.name != "nt", reason="case and separators matter elsewhere")
def test_on_windows_two_spellings_of_one_directory_count_once(tmp_path: Path) -> None:
    a = tmp_path / "Belege"
    other = str(a).upper() + "\\"

    assert upload_paths(UPLOAD_DIRS=f"{a},{other}") == (a,)


def test_the_older_upload_name_is_noticed_when_the_settings_load(
    tmp_path: Path,
) -> None:
    assert load_settings({"LXO_MCP_UPLOAD_DIR": str(tmp_path)}).upload_dir_legacy
    assert not load_settings({"LXO_MCP_UPLOAD_DIRS": str(tmp_path)}).upload_dir_legacy


def test_a_relative_entry_in_the_list_stops_the_start(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="LXO_MCP_UPLOAD_DIRS must be a full path"):
        upload_paths(UPLOAD_DIRS=f"{tmp_path},inbox")


def test_a_port_past_the_last_one_is_refused_as_a_setting() -> None:
    """The socket would raise OverflowError, which nothing turns into a line."""
    with pytest.raises(ConfigError, match="LXO_MCP_HTTP_PORT must be at most 65535"):
        load_settings({"LXO_MCP_HTTP_PORT": "70000"})
    assert load_settings({"LXO_MCP_HTTP_PORT": "65535"}).http_port == 65535


def test_the_setup_port_is_a_setting_one_above_the_transport_by_default() -> None:
    assert load_settings({}).setup_port == DEFAULT_HTTP_PORT + 1
    assert load_settings({"LXO_MCP_SETUP_PORT": "8899"}).setup_port == 8899
    with pytest.raises(ConfigError, match="LXO_MCP_SETUP_PORT must be at most 65535"):
        load_settings({"LXO_MCP_SETUP_PORT": "70000"})


def test_unknown_log_level_falls_back_rather_than_failing() -> None:
    """A bad log level must not stop the server from starting."""
    assert load_settings({"LXO_MCP_LOG_LEVEL": "LOUD"}).log_level == "INFO"


def test_missing_api_key_explains_where_to_get_one() -> None:
    with pytest.raises(ConfigError) as excinfo:
        Settings().require_api_key()
    assert "LXO_MCP_API_KEY" in str(excinfo.value)


def test_env_file_is_read_but_real_environment_wins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both halves of the claim, against a controlled environment.

    The real ``os.environ`` is replaced rather than read. A developer with
    ``LXO_MCP_MODE`` set in their own shell would otherwise flip the answer,
    and the assertion would be about their machine instead of about the
    precedence rule. The second half was missing entirely: the name promised
    that the environment wins and only the file was ever checked.
    """
    (tmp_path / ".env").write_text(
        # pragma: allowlist secret
        "# a comment\nLXO_MCP_API_KEY='from-file-123456'\nexport LXO_MCP_MODE=write\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(L, "_project_config_dir", lambda: None)
    monkeypatch.setattr(L, "config_dir", lambda: tmp_path / "absent")

    monkeypatch.setattr(C.os, "environ", {})
    from_file = C._env_lookup(cwd=tmp_path)
    assert from_file["LXO_MCP_API_KEY"] == "from-file-123456"
    assert from_file["LXO_MCP_MODE"] == "write"

    monkeypatch.setattr(C.os, "environ", {"LXO_MCP_MODE": "read"})
    overridden = C._env_lookup(cwd=tmp_path)
    assert overridden["LXO_MCP_MODE"] == "read", "the file beat the environment"
    assert overridden["LXO_MCP_API_KEY"] == "from-file-123456"


def test_malformed_env_file_lines_are_ignored(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(
        "this line has no equals sign\nLXO_MCP_PAGE_SIZE=5\n", encoding="utf-8"
    )
    from benethos_lexware_office_mcp.settings.envfile import read_env_file

    assert read_env_file(tmp_path / ".env") == {"LXO_MCP_PAGE_SIZE": "5"}


def test_missing_env_file_is_not_an_error(tmp_path: Path) -> None:
    from benethos_lexware_office_mcp.settings.envfile import read_env_file

    assert read_env_file(tmp_path / "absent.env") == {}


def test_page_size_may_go_up_to_the_upstream_maximum() -> None:
    """251 is rejected by the API itself, so 250 must still be accepted here."""
    assert load_settings({"LXO_MCP_PAGE_SIZE": "250"}).page_size == MAX_PAGE_SIZE


def test_the_pdf_page_default_is_configurable() -> None:
    assert load_settings({"LXO_MCP_PDF_PAGES": "3"}).pdf_pages == 3


def test_the_pdf_page_default_is_not_the_list_page_size() -> None:
    """Two settings about pages, and confusing them would be easy.

    `LXO_MCP_PAGE_SIZE` is rows per page of a search result.
    `LXO_MCP_PDF_PAGES` is how much of a document gets rendered. Neither may
    quietly answer for the other.
    """
    settings = load_settings({"LXO_MCP_PAGE_SIZE": "50", "LXO_MCP_PDF_PAGES": "3"})
    assert settings.page_size == 50
    assert settings.pdf_pages == 3


def test_the_cache_directory_keeps_a_hundred_downloads_unless_told() -> None:
    settings = load_settings({})
    assert settings.kept_downloads is None
    assert settings.downloads_kept() == 100
    assert settings.downloads_listed() == 100


def test_a_directory_named_by_hand_is_not_cleaned_unless_asked(
    tmp_path: Path,
) -> None:
    """It may be somebody's own folder."""
    own = load_settings({"LXO_MCP_DOWNLOAD_DIR": str(tmp_path)})
    assert own.downloads_kept() is None
    assert own.downloads_listed() == 100

    asked = load_settings(
        {"LXO_MCP_DOWNLOAD_DIR": str(tmp_path), "LXO_MCP_KEPT_DOWNLOADS": "25"}
    )
    assert asked.downloads_kept() == 25
    assert asked.downloads_listed() == 25


def test_zero_keeps_every_download_and_the_list_stays_bounded() -> None:
    settings = load_settings({"LXO_MCP_KEPT_DOWNLOADS": "0"})
    assert settings.downloads_kept() is None
    assert settings.downloads_listed() == 100


def test_a_nonsense_pdf_page_count_is_refused_at_startup() -> None:
    with pytest.raises(ConfigError) as excinfo:
        load_settings({"LXO_MCP_PDF_PAGES": "nope"})
    assert "LXO_MCP_PDF_PAGES" in str(excinfo.value)


# -- a .env named on the command line --------------------------------------


def test_a_named_env_file_is_read(tmp_path: Path) -> None:
    named = tmp_path / "test.env"
    named.write_text("LXO_MCP_PAGE_SIZE=7\n", encoding="utf-8")

    settings = C.load_settings(env=None, cwd=tmp_path, env_file=named)

    assert settings.page_size == 7


def test_a_named_env_file_beats_every_file_that_was_merely_found(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Naming one is more deliberate than leaving one lying around."""
    found = tmp_path / "config"
    found.mkdir()
    (found / ".env").write_text("LXO_MCP_PAGE_SIZE=11\n", encoding="utf-8")
    named = tmp_path / "named.env"
    named.write_text("LXO_MCP_PAGE_SIZE=22\n", encoding="utf-8")
    monkeypatch.setattr(L, "config_dir", lambda: tmp_path / "absent")
    monkeypatch.setattr(L, "_project_config_dir", lambda: None)
    monkeypatch.setattr(C.os, "environ", {})

    settings = C.load_settings(cwd=tmp_path, env_file=named)

    assert settings.page_size == 22


def test_a_real_environment_variable_still_wins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The order Docker and uvicorn use for the same flag.

    A client can then override one value in the entry that starts the server,
    without editing the file the entry points at.
    """
    named = tmp_path / "named.env"
    named.write_text("LXO_MCP_PAGE_SIZE=22\n", encoding="utf-8")
    monkeypatch.setattr(L, "config_dir", lambda: tmp_path / "absent")
    monkeypatch.setattr(L, "_project_config_dir", lambda: None)
    monkeypatch.setattr(C.os, "environ", {"LXO_MCP_PAGE_SIZE": "33"})

    settings = C.load_settings(cwd=tmp_path, env_file=named)

    assert settings.page_size == 33


@pytest.mark.parametrize("empty", ["", "  "])
def test_an_empty_environment_variable_does_not_outrank_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, empty: str
) -> None:
    """Compose writes `${FOO}` as an empty string when FOO is undefined.

    Counted as set, it replaced the file's value with the default, while the
    configuration interface named the file as the source.
    """
    named = tmp_path / "named.env"
    named.write_text("LXO_MCP_PAGE_SIZE=22\n", encoding="utf-8")
    monkeypatch.setattr(L, "config_dir", lambda: tmp_path / "absent")
    monkeypatch.setattr(L, "_project_config_dir", lambda: None)
    monkeypatch.setattr(C.os, "environ", {"LXO_MCP_PAGE_SIZE": empty})

    settings = C.load_settings(cwd=tmp_path, env_file=named)

    assert settings.page_size == 22


def test_a_named_env_file_replaces_the_search_rather_than_joining_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The point of naming a file: nothing else is read.

    The found file sets a value the named one is silent about. Merging would
    let it through, and a setting would then come from a file nobody pointed
    at - invisible on the command line that appears to decide everything.
    """
    found = tmp_path / "config"
    found.mkdir()
    (found / ".env").write_text(
        "LXO_MCP_PAGE_SIZE=11\nLXO_MCP_TIMEOUT=99\n", encoding="utf-8"
    )
    named = tmp_path / "named.env"
    named.write_text("LXO_MCP_PAGE_SIZE=22\n", encoding="utf-8")
    monkeypatch.setattr(L, "config_dir", lambda: tmp_path / "absent")
    monkeypatch.setattr(L, "_project_config_dir", lambda: None)
    monkeypatch.setattr(C.os, "environ", {})

    settings = C.load_settings(cwd=tmp_path, env_file=named)

    assert settings.page_size == 22
    assert settings.timeout == C.DEFAULT_TIMEOUT


def test_only_the_highest_found_file_applies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two files in the search, one answer. The lower one is not consulted."""
    lower = tmp_path / "config"
    lower.mkdir()
    (lower / ".env").write_text(
        "LXO_MCP_PAGE_SIZE=11\nLXO_MCP_TIMEOUT=99\n", encoding="utf-8"
    )
    (tmp_path / ".env").write_text("LXO_MCP_PAGE_SIZE=22\n", encoding="utf-8")
    monkeypatch.setattr(L, "config_dir", lambda: tmp_path / "absent")
    monkeypatch.setattr(L, "_project_config_dir", lambda: None)
    monkeypatch.setattr(C.os, "environ", {})

    settings = C.load_settings(cwd=tmp_path)

    assert settings.page_size == 22
    assert settings.timeout == C.DEFAULT_TIMEOUT


def test_the_environment_fills_in_what_the_one_file_does_not_say(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Files do not combine. The environment is a different layer and does.

    This is how the container is configured: the transport settings arrive as
    real variables while the key lives in the mounted file, so the two have to
    be readable together.
    """
    named = tmp_path / "named.env"
    named.write_text("LXO_MCP_PAGE_SIZE=22\n", encoding="utf-8")
    monkeypatch.setattr(L, "config_dir", lambda: tmp_path / "absent")
    monkeypatch.setattr(L, "_project_config_dir", lambda: None)
    monkeypatch.setattr(C.os, "environ", {"LXO_MCP_TIMEOUT": "44"})

    settings = C.load_settings(cwd=tmp_path, env_file=named)

    assert settings.page_size == 22
    assert settings.timeout == 44


def test_which_file_is_in_effect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The question the settings watch and the interface both ask."""
    monkeypatch.setattr(L, "config_dir", lambda: tmp_path / "absent")
    monkeypatch.setattr(L, "_project_config_dir", lambda: None)
    named = tmp_path / "named.env"

    assert L.env_file_in_effect(cwd=tmp_path) is None
    assert L.env_file_in_effect(cwd=tmp_path, named=named) == named

    lower = tmp_path / "config"
    lower.mkdir()
    (lower / ".env").write_text("", encoding="utf-8")
    assert L.env_file_in_effect(cwd=tmp_path) == lower / ".env"

    (tmp_path / ".env").write_text("", encoding="utf-8")
    assert L.env_file_in_effect(cwd=tmp_path) == tmp_path / ".env"


def test_the_missing_key_message_names_no_path() -> None:
    """It reaches the client, and from there a model's context.

    Where the .env would go is a directory layout with a user name in it,
    and nothing the caller can act on. The command names the file for the
    person at the machine, who can.
    """
    from benethos_lexware_office_mcp.errors import ConfigError
    from benethos_lexware_office_mcp.settings import Settings

    with pytest.raises(ConfigError) as excinfo:
        Settings().require_api_key()

    message = str(excinfo.value)
    assert "LXO_MCP_API_KEY" in message
    assert "setup" in message
    assert "/" not in message.replace("`", "")
    assert "\\" not in message


@pytest.mark.parametrize("name", ["LXO_MCP_API_KEY", "LXO_MCP_BEARER_TOKEN"])
@pytest.mark.parametrize(
    "pasted",
    ["secret-key-with​a-zero-width-space", "secret-key-with a-space", "secret\x00key"],
)
def test_a_credential_no_header_can_carry_is_refused(name: str, pasted: str) -> None:
    """Every request would have failed to encode it. The value is never quoted."""
    with pytest.raises(ConfigError, match=name) as refused:
        load_settings(env={name: pasted})

    assert "secret" not in str(refused.value)


# -- a key saved after the server started --------------------------------------

LATE = "late-key-saved-in-setup"


def _started_without_key(tmp_path: Path) -> tuple[Settings, Path]:
    """A server started before the configuration interface wrote anything."""
    env_file = tmp_path / ".env"
    return load_settings(env_file=env_file), env_file


@pytest.mark.usefixtures("no_configuration_from_this_machine")
def test_a_key_saved_after_startup_is_used_without_a_restart(tmp_path: Path) -> None:
    """The permissions saved beside it apply at once, so the key does too."""
    settings, env_file = _started_without_key(tmp_path)
    env_file.write_text(f"LXO_MCP_API_KEY={LATE}\n", encoding="utf-8")

    assert settings.api_key is None
    assert settings.require_api_key() == LATE


@pytest.mark.usefixtures("no_configuration_from_this_machine")
def test_a_key_read_late_is_redacted_like_any_other(tmp_path: Path) -> None:
    from benethos_lexware_office_mcp.errors import redact

    settings, env_file = _started_without_key(tmp_path)
    env_file.write_text(f"LXO_MCP_API_KEY={LATE}\n", encoding="utf-8")
    settings.require_api_key()

    assert LATE not in redact(f"refused {LATE}")


@pytest.mark.usefixtures("no_configuration_from_this_machine")
def test_a_key_read_late_is_checked_like_any_other(tmp_path: Path) -> None:
    settings, env_file = _started_without_key(tmp_path)
    env_file.write_text("LXO_MCP_API_KEY=two words\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="LXO_MCP_API_KEY contains"):
        settings.require_api_key()


@pytest.mark.usefixtures("no_configuration_from_this_machine")
def test_a_late_key_file_not_in_utf8_is_named_on_stderr_alone(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The refusal reaches the model, so it carries no path of this machine."""
    settings, env_file = _started_without_key(tmp_path)
    env_file.write_bytes(b"# Gr\xfc\xdfe\nLXO_MCP_API_KEY=x\n")

    with pytest.raises(ConfigError) as refused:
        settings.require_api_key()

    assert "could not be read" in str(refused.value)
    assert str(tmp_path) not in str(refused.value)
    assert str(env_file) in caplog.text


@pytest.mark.usefixtures("no_configuration_from_this_machine")
def test_a_late_key_file_that_cannot_be_read_is_not_called_the_wrong_encoding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Locked or not permitted, the file is no encoding question."""
    settings, env_file = _started_without_key(tmp_path)
    env_file.write_text(f"LXO_MCP_API_KEY={LATE}\n", encoding="utf-8")

    def refused_by_the_system(path: Path) -> dict[str, str]:
        raise ConfigError(f"{path} could not be read: Permission denied.")

    monkeypatch.setattr(C, "read_env_file", refused_by_the_system)

    with pytest.raises(ConfigError) as refused:
        settings.require_api_key()

    message = str(refused.value)
    assert "could not be read" in message
    assert "UTF-8" not in message
    assert str(tmp_path) not in message
    assert tmp_path.as_posix() not in message
    # Nor on stderr, where the file is named.
    assert str(env_file) in caplog.text
    assert "is not UTF-8" not in caplog.text


@pytest.mark.usefixtures("no_configuration_from_this_machine")
def test_without_a_saved_key_the_message_is_the_usual_one(tmp_path: Path) -> None:
    settings, _ = _started_without_key(tmp_path)

    with pytest.raises(ConfigError, match="No API key configured"):
        settings.require_api_key()


@pytest.mark.usefixtures("no_configuration_from_this_machine")
def test_a_key_the_process_was_given_is_never_replaced(tmp_path: Path) -> None:
    """Only a missing key is looked for: a changed one waits for a restart."""
    env_file = tmp_path / ".env"
    env_file.write_text("LXO_MCP_API_KEY=first-key\n", encoding="utf-8")
    settings = load_settings(env_file=env_file)
    env_file.write_text(f"LXO_MCP_API_KEY={LATE}\n", encoding="utf-8")

    assert settings.late_key_file is None
    assert settings.require_api_key() == "first-key"


@pytest.mark.usefixtures("no_configuration_from_this_machine")
def test_a_key_from_the_environment_is_never_replaced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LXO_MCP_API_KEY", "from-the-client")
    settings, env_file = _started_without_key(tmp_path)
    env_file.write_text(f"LXO_MCP_API_KEY={LATE}\n", encoding="utf-8")

    assert settings.late_key_file is None
    assert settings.require_api_key() == "from-the-client"


@pytest.mark.usefixtures("no_configuration_from_this_machine")
def test_without_a_named_file_the_key_is_looked_for_where_setup_writes_it(
    tmp_path: Path,
) -> None:
    """The search's answer to where a file would go, as setup writes it."""
    settings = load_settings()

    assert settings.late_key_file == L.resolve_config_file(".env")


def test_injected_settings_look_nowhere() -> None:
    """The suite's own settings never read a file behind its back."""
    assert load_settings({}).late_key_file is None


# -- a download directory that holds the settings ------------------------------


@pytest.mark.usefixtures("no_configuration_from_this_machine")
@pytest.mark.parametrize("same", [True, False])
def test_a_download_directory_that_holds_the_env_ends_the_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, same: bool
) -> None:
    """The clean-up deletes what looks like a download, and tools.json does."""
    monkeypatch.setattr(C.os, "environ", {})
    downloads = tmp_path if same else tmp_path / "downloads"
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"LXO_MCP_DOWNLOAD_DIR={downloads.as_posix()}\n", encoding="utf-8"
    )

    if not same:
        assert load_settings(env_file=env_file).download_path == downloads
        return
    with pytest.raises(ConfigError, match="LXO_MCP_DOWNLOAD_DIR names") as refused:
        load_settings(env_file=env_file)
    assert str(tmp_path) not in str(refused.value)
    assert tmp_path.as_posix() not in str(refused.value)


def test_a_download_directory_that_holds_the_policy_file_ends_the_start(
    tmp_path: Path,
) -> None:
    policy = tmp_path / "tools.json"

    with pytest.raises(ConfigError, match="LXO_MCP_DOWNLOAD_DIR names"):
        load_settings(
            {"LXO_MCP_DOWNLOAD_DIR": str(tmp_path), "LXO_MCP_TOOL_POLICY": str(policy)}
        )


@pytest.mark.usefixtures("no_configuration_from_this_machine")
@pytest.mark.parametrize("beside", [True, False])
def test_a_policy_file_named_on_the_command_line_is_checked_as_well(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    beside: bool,
) -> None:
    """--tools-file is applied after the settings are read, and checked then.

    The Claude Desktop extension names its policy file this way, every start.
    """
    from benethos_lexware_office_mcp.cli import main

    monkeypatch.setattr(C.os, "environ", {})
    monkeypatch.setattr(L, "config_dir", lambda: tmp_path / "absent")
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    env_file = tmp_path / "settings" / ".env"
    env_file.parent.mkdir()
    env_file.write_text(
        f"LXO_MCP_DOWNLOAD_DIR={downloads.as_posix()}\n", encoding="utf-8"
    )
    policy = (downloads if beside else tmp_path) / "policy.json"
    argv = ["--env-file", str(env_file), "--tools-file", str(policy)]

    if not beside:
        main([*argv, "--tools", "read-only"])
        assert policy.is_file()
        return
    with pytest.raises(SystemExit) as ended:
        main([*argv, "--tools", "read-only"])
    assert ended.value.code == 2
    said = capsys.readouterr().err
    assert "LXO_MCP_DOWNLOAD_DIR names the directory the settings live in" in said
    assert str(tmp_path) not in said
    assert tmp_path.as_posix() not in said
    assert not policy.exists()


def test_the_check_leaves_the_configuration_of_this_machine_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Injected settings never look for the .env or the policy file."""

    def searched(*args: object, **kwargs: object) -> Path:
        raise AssertionError("the configuration of this machine was searched")

    monkeypatch.setattr(L, "env_file_in_effect", searched)
    monkeypatch.setattr(L, "tool_policy_file", searched)

    settings = load_settings({"LXO_MCP_DOWNLOAD_DIR": str(tmp_path)})

    assert settings.download_path == tmp_path


def test_a_generated_bearer_token_is_64_url_safe_characters() -> None:
    tokens = {new_bearer_token() for _ in range(20)}

    assert len(tokens) == 20
    for token in tokens:
        assert len(token) == 64
        assert set(token) <= set(
            "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
        )
        settings = load_settings(
            {"LXO_MCP_TRANSPORT": "streamable-http", "LXO_MCP_BEARER_TOKEN": token}
        )
        assert settings.bearer_token == token
