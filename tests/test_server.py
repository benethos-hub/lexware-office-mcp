"""The server builds, identifies itself, and offers what the file allows."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from benethos_lexware_office_mcp import __version__
from benethos_lexware_office_mcp.cli import main
from benethos_lexware_office_mcp.policy import ToolPolicy, known_tools
from benethos_lexware_office_mcp.server import (
    _INSTRUCTIONS,
    _SETUP_HINT,
    build_server,
)
from benethos_lexware_office_mcp.settings import Settings
from benethos_lexware_office_mcp.settings.locations import settings_sample
from benethos_lexware_office_mcp.tools import ALWAYS_OFFERED
from helpers import server_obeying


def test_server_identifies_itself() -> None:
    server = build_server(Settings())
    assert server.name == "benethos-lexware-office-mcp"
    assert server.version == __version__


def test_the_handshake_carries_what_the_registry_entry_carries() -> None:
    """Description, website and icons, sent once and shown by a client.

    Taken from the registry entry rather than written a second time, so a
    person who found the server in the registry and one who connected a
    client to it are told the same thing.
    """
    entry = json.loads(
        (
            Path(__file__).resolve().parents[1]
            / ".github"
            / "publish"
            / "mcp-registry"
            / "server.json"
        ).read_text(encoding="utf-8")
    )
    server = build_server(Settings())

    assert server.description == entry["description"]
    assert server.website_url == entry["repository"]["url"]
    icons = [i.model_dump(by_alias=True, exclude_none=True) for i in server.icons or []]
    assert icons == entry["icons"]


def test_a_server_answers_to_its_own_policy(tmp_path: Path) -> None:
    target = tmp_path / "tools.json"

    server = build_server(Settings(tool_policy_path=target))

    assert server.policy.path == target


async def test_a_second_server_does_not_change_what_the_first_enforces(
    tmp_path: Path,
) -> None:
    """There was one process-wide policy, set by whichever server was built
    last, and every call guard read that one. The configuration interface
    builds a server of its own to measure costs."""
    allows = tmp_path / "allows.json"
    allows.write_text('{"get_deeplink": true}', encoding="utf-8")
    refuses = tmp_path / "refuses.json"
    refuses.write_text('{"get_deeplink": false}', encoding="utf-8")

    first = build_server(Settings(tool_policy_path=allows))
    build_server(Settings(tool_policy_path=refuses))

    result = await first.call_tool(
        "get_deeplink", {"target": "invoice", "target_id": "PLACEHOLDER-DOC-1"}
    )
    assert "permalink" in (result.structured_content or {})["url"]


@pytest.mark.parametrize("args", [["--version"], ["--help"]])
def test_a_bad_setting_does_not_break_version_or_help(args: list[str]) -> None:
    """The server used to be built on import, from the real environment, so
    one bad value killed even `--version` with a traceback."""
    env = {**os.environ, "LXO_MCP_RATE": "not-a-number"}

    done = subprocess.run(
        [sys.executable, "-m", "benethos_lexware_office_mcp", *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert done.returncode == 0, done.stderr
    assert "Traceback" not in done.stderr


def test_a_bad_setting_ends_the_server_in_one_line(tmp_path: Path) -> None:
    env = {**os.environ, "LXO_MCP_RATE": "not-a-number"}

    done = subprocess.run(
        [sys.executable, "-m", "benethos_lexware_office_mcp"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        stdin=subprocess.DEVNULL,
    )

    assert done.returncode == 2
    assert "LXO_MCP_RATE" in done.stderr
    assert "Traceback" not in done.stderr


async def test_a_server_without_a_policy_file_offers_nothing(
    tmp_path: Path,
) -> None:
    """The state to be in when nobody has said what this server may touch.

    A tool list of the status alone is a strange thing to ship, and it is
    the point: the file is the only gate now, so its absence has to mean no,
    not yes.
    """
    server = build_server(Settings(tool_policy_path=tmp_path / "absent.json"))

    assert [t.name for t in await server.list_tools()] == ["server_status"]


async def test_a_server_offers_exactly_what_the_file_names(tmp_path: Path) -> None:
    server = server_obeying(tmp_path, {"get_profile": True, "search_contacts": False})

    assert [t.name for t in await server.list_tools()] == [
        "server_status",
        "get_profile",
    ]


def test_starting_the_server_reports_what_is_enabled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A client shows an empty tool list without explaining why. stderr does."""
    started: list[bool] = []
    started_cli(
        monkeypatch, Settings(tool_policy_path=tmp_path / "absent.json"), started
    )

    with caplog.at_level("WARNING"):
        main(["--log-level", "WARNING"])

    assert started == [True]
    assert "so only the status tool is offered" in caplog.text
    assert '"Set up Lexware Office"' in caplog.text
    assert "`benethos-lexware-office-mcp setup`" in caplog.text


def test_starting_with_write_tools_on_says_which_ones(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Naming them is the point: this server can change real records."""
    target = tmp_path / "tools.json"
    target.write_text(
        json.dumps({"get_profile": True, "upload_file": True}), encoding="utf-8"
    )
    started_cli(monkeypatch, Settings(tool_policy_path=target))

    with caplog.at_level("WARNING"):
        main(["--log-level", "WARNING"])

    assert "upload_file" in caplog.text
    assert "change real accounting records" in caplog.text


def test_starting_says_which_version_over_which_transport(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    started_cli(monkeypatch, Settings(tool_policy_path=tmp_path / "absent.json"))

    with caplog.at_level("INFO"):
        main([])

    assert f"{__version__} started over stdio" in caplog.text


def test_starting_names_the_env_file_it_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    env = tmp_path / ".env"
    env.write_text("LXO_MCP_PAGE_SIZE=40\n", encoding="utf-8")
    started_cli(monkeypatch, Settings(tool_policy_path=tmp_path / "absent.json"))

    with caplog.at_level("INFO"):
        main(["--env-file", str(env)])

    assert f"Settings from {env}" in caplog.text


@pytest.mark.parametrize("older", [True, False])
def test_starting_with_the_older_upload_name_says_so_without_the_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    older: bool,
) -> None:
    inbox = tmp_path / "inbox"
    started_cli(
        monkeypatch,
        Settings(
            tool_policy_path=tmp_path / "absent.json",
            upload_paths=(inbox,),
            upload_dir_legacy=older,
        ),
    )

    with caplog.at_level("WARNING"):
        main(["--log-level", "WARNING"])

    line = "LXO_MCP_UPLOAD_DIR is the older name and still read."
    assert (line in caplog.text) is older
    assert str(inbox) not in caplog.text


@pytest.mark.usefixtures("no_configuration_from_this_machine")
def test_starting_says_when_no_env_file_was_found(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    started_cli(monkeypatch, Settings(tool_policy_path=tmp_path / "absent.json"))

    with caplog.at_level("INFO"):
        main([])

    assert "No .env file found" in caplog.text


def test_starting_the_server_cleans_the_download_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    for name in ("a.pdf", "b.pdf", "c.pdf"):
        (downloads / name).write_bytes(b"%PDF")
    started_cli(
        monkeypatch,
        Settings(
            tool_policy_path=tmp_path / "absent.json",
            download_path=downloads,
            kept_downloads=1,
        ),
    )

    main(["--log-level", "ERROR"])

    assert len(list(downloads.iterdir())) == 1


def test_writing_the_policy_file_cleans_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    for name in ("a.pdf", "b.pdf", "c.pdf"):
        (downloads / name).write_bytes(b"%PDF")
    monkeypatch.setattr(
        "benethos_lexware_office_mcp.cli.load_settings",
        lambda **_: Settings(
            tool_policy_path=tmp_path / "tools.json",
            download_path=downloads,
            kept_downloads=1,
        ),
    )

    main(["--tools", "show", "--log-level", "ERROR"])

    assert len(list(downloads.iterdir())) == 3


def started_cli(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    started: list[bool] | None = None,
) -> None:
    """The command line on ``settings``, with a server that never opens stdio.

    ``started`` collects whether the server was run over stdio.
    """
    monkeypatch.setattr(
        "benethos_lexware_office_mcp.cli.load_settings", lambda **_: settings
    )
    monkeypatch.setattr(
        "benethos_lexware_office_mcp.cli.build_server",
        lambda settings: _FakeServer([] if started is None else started, settings),
    )


class _FakeServer:
    """Stands in for MCPServer so the test never opens stdio."""

    def __init__(self, started: list[bool], settings: Settings) -> None:
        self._started = started
        # What the real one reports on at startup.
        self.policy = ToolPolicy(settings.policy_file())

    def run(self, transport: str = "stdio") -> None:
        self._started.append(transport == "stdio")

    def prompt(self, **_: object) -> Callable[[Callable[[], str]], Callable[[], str]]:
        """Over stdio the command line offers the setup prompt on it."""
        return lambda function: function


def test_a_named_env_file_that_is_not_there_stops_the_server(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Falling back to the search would be the worst of both.

    The server would start, read some other file, and behave in a way the
    command line appears to rule out. A typo has to be a refusal.
    """
    with pytest.raises(SystemExit) as excinfo:
        main(["--env-file", str(tmp_path / "typo.env")])

    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == "", "stdout carries the JSON-RPC stream"
    assert "typo.env" in captured.err


@pytest.mark.parametrize("argv", [[], ["--version"]], ids=["start", "version"])
def test_an_env_file_in_another_encoding_is_one_line_not_a_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    """Saved as Windows-1252 by an editor, it ended even `--version`."""
    env_file = tmp_path / "cp1252.env"
    # pragma: allowlist secret
    env_file.write_bytes("LXO_MCP_DOWNLOAD_DIR=C:/Jürgen\n".encode("cp1252"))

    with pytest.raises(SystemExit) as excinfo:
        main(["--env-file", str(env_file), *argv])

    captured = capsys.readouterr()
    if argv:
        assert excinfo.value.code == 0, "--version needs no settings"
        return
    assert excinfo.value.code == 2
    assert captured.out == "", "stdout carries the JSON-RPC stream"
    assert "not UTF-8" in captured.err
    assert "Traceback" not in captured.err


def test_a_named_env_file_configures_the_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The whole point: one client entry, its own account and its own file."""
    env_file = tmp_path / "test.env"
    env_file.write_text("LXO_MCP_PAGE_SIZE=13\n", encoding="utf-8")
    seen: list[Settings] = []
    monkeypatch.setattr(
        "benethos_lexware_office_mcp.cli.build_server",
        lambda settings: seen.append(settings) or _FakeServer([], settings),
    )

    main(["--env-file", str(env_file), "--log-level", "ERROR"])

    assert seen[0].page_size == 13


def test_the_settings_sample_can_be_printed_without_any_configuration(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An installed copy has no `config/` beside it, so this is how it is read."""
    main(["--settings-sample"])

    printed = capsys.readouterr().out
    assert printed == settings_sample()
    assert "LXO_MCP_API_KEY" in printed


def test_printing_the_sample_starts_no_server(monkeypatch: pytest.MonkeyPatch) -> None:
    """It is an action, like --version, not a way to configure a run."""
    monkeypatch.setattr(
        "benethos_lexware_office_mcp.cli.build_server",
        lambda settings: pytest.fail("the server was built"),
    )

    main(["--settings-sample"])


def test_every_tool_the_server_texts_name_exists() -> None:
    """The instructions and the setup hint name tools as plain text.

    Nothing else holds them to the registry, so a renamed tool would leave
    a model told to call one that is not there. A setting name is upper
    case and does not match.
    """
    build_server(Settings())  # fills the registry known_tools reads
    tools = known_tools().keys() | ALWAYS_OFFERED
    for text in (_INSTRUCTIONS, _SETUP_HINT):
        named = set(re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", text))
        assert named, "the pattern found no tool name"
        assert named <= tools, named - tools
