"""Downloads: the file on disk, the resource link, and both surviving a restart."""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from urllib.parse import quote

import pytest
from mcp.server.mcpserver.exceptions import (
    ResourceError,
    ResourceNotFoundError,
    ToolError,
)

from benethos_lexware_office_mcp.files import resources, storage
from benethos_lexware_office_mcp.policy import known_tools
from benethos_lexware_office_mcp.server import build_server
from benethos_lexware_office_mcp.settings import Settings
from benethos_lexware_office_mcp.settings import locations as L
from benethos_lexware_office_mcp.tools import DOWNLOAD_TOOLS
from helpers import (
    API_KEY,
    FILE_ID,
    PDF,
    capture_lines,
    recorder,
    server_with,
)


async def test_download_file_writes_the_bytes_and_reports_the_path(
    tmp_path: Path,
) -> None:
    handler = recorder(headers={"content-type": "application/pdf"})
    server, provider = server_with(handler, download_path=tmp_path)

    result = await server.call_tool("download_file", {"file_id": FILE_ID})

    payload = result.structured_content
    assert payload is not None
    written = Path(payload["path"])
    assert written.read_bytes() == PDF
    assert payload["mimeType"] == "application/pdf"
    assert payload["size"] == len(PDF)


async def test_the_bytes_do_not_come_back_in_the_answer(tmp_path: Path) -> None:
    """Base64 in a tool result costs context and nothing can read it."""
    handler = recorder()
    server, provider = server_with(handler, download_path=tmp_path)

    result = await server.call_tool("download_file", {"file_id": FILE_ID})

    blocks = {b.type for b in result.content}
    assert "resource_link" in blocks
    assert not any(getattr(b, "data", None) for b in result.content)
    assert "blob" not in str(result.structured_content)


async def test_a_download_is_answered_when_the_clients_cannot_be_told(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The file is written, so the answer has to say where, not the error."""
    handler = recorder(headers={"content-type": "application/pdf"})
    server, provider = server_with(handler, download_path=tmp_path)

    def refused(directory: Path, limit: int) -> tuple[str, ...]:
        raise PermissionError(13, "Permission denied", str(directory))

    monkeypatch.setattr(resources, "names", refused)

    with caplog.at_level(logging.WARNING):
        result = await server.call_tool("download_file", {"file_id": FILE_ID})

    assert "lexware://download/" in str(result.content)
    assert result.structured_content is not None
    assert Path(result.structured_content["path"]).read_bytes() == PDF
    assert "could not be told" in caplog.text
    assert str(tmp_path) not in caplog.text


async def test_a_download_asks_for_the_format_rather_than_for_json(
    tmp_path: Path,
) -> None:
    """The client defaults to Accept: application/json, which is wrong here."""
    handler = recorder()
    server, provider = server_with(handler, download_path=tmp_path)

    await server.call_tool("download_file", {"file_id": FILE_ID})

    assert handler.last.headers["Accept"] == "application/pdf"


async def test_xml_is_asked_for_when_it_is_wanted(tmp_path: Path) -> None:
    handler = recorder()
    server, provider = server_with(handler, download_path=tmp_path)

    await server.call_tool("download_file", {"file_id": FILE_ID, "file_format": "xml"})

    assert handler.last.headers["Accept"] == "application/xml"


async def test_a_document_is_fetched_from_its_own_resource_path(
    tmp_path: Path,
) -> None:
    handler = recorder()
    server, provider = server_with(handler, download_path=tmp_path)

    await server.call_tool(
        "download_document",
        {"document_type": "credit-note", "document_id": "PLACEHOLDER-DOC-1"},
    )

    assert handler.last.url.path == "/v1/credit-notes/PLACEHOLDER-DOC-1/file"


async def test_the_result_names_the_file_both_ways(tmp_path: Path) -> None:
    """A path serves a client on this machine, a URI serves every other one."""
    handler = recorder(headers={"content-type": "application/pdf"})
    server, provider = server_with(handler, download_path=tmp_path)

    result = await server.call_tool("download_file", {"file_id": FILE_ID})

    payload = result.structured_content
    assert payload is not None
    assert set(payload) == {"path", "uri", "mimeType", "size"}
    assert Path(payload["path"]).name in payload["uri"]
    assert payload["uri"].startswith("lexware://download/")


async def test_a_resource_link_comes_back_with_the_result(tmp_path: Path) -> None:
    handler = recorder(headers={"content-type": "application/pdf"})
    server, provider = server_with(handler, download_path=tmp_path)

    result = await server.call_tool("download_file", {"file_id": FILE_ID})

    links = [b for b in result.content if b.type == "resource_link"]
    assert len(links) == 1
    assert links[0].mime_type == "application/pdf"
    assert links[0].size == len(PDF)


async def test_the_downloaded_file_can_be_read_back_as_a_resource(
    tmp_path: Path,
) -> None:
    """The whole point: the client asks the server for the bytes, by URI."""
    handler = recorder(headers={"content-type": "application/pdf"})
    server, provider = server_with(handler, download_path=tmp_path)

    result = await server.call_tool("download_file", {"file_id": FILE_ID})
    uri = (result.structured_content or {})["uri"]

    contents = list(await server.read_resource(uri))
    assert len(contents) == 1
    assert contents[0].content == PDF
    assert contents[0].mime_type == "application/pdf"


async def test_nothing_is_published_before_a_download(tmp_path: Path) -> None:
    """Only what this server actually fetched is reachable."""
    handler = recorder()
    server, provider = server_with(handler, download_path=tmp_path)

    assert await server.list_resources() == []

    await server.call_tool("download_file", {"file_id": FILE_ID})

    listed = await server.list_resources()
    assert [r.name for r in listed] == [f"{FILE_ID}.pdf"]


async def test_the_same_document_twice_is_stored_once(tmp_path: Path) -> None:
    """Four downloads of one unchanged invoice used to leave four copies."""
    handler = recorder(headers={"content-type": "application/pdf"})
    server, provider = server_with(handler, download_path=tmp_path)

    results = [
        await server.call_tool("download_file", {"file_id": FILE_ID}) for _ in range(4)
    ]

    uris = {(r.structured_content or {})["uri"] for r in results}
    assert len(uris) == 1
    assert len(list(tmp_path.iterdir())) == 1


def test_a_reused_download_is_noted_without_its_name(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    storage.save(b"january", "Rechnung_Mustermann.pdf", tmp_path)

    with caplog.at_level(logging.DEBUG, logger="benethos_lexware_office_mcp"):
        storage.save(b"january", "Rechnung_Mustermann.pdf", tmp_path)

    assert "An identical download of 7 bytes was on disk, reused it" in caplog.text
    assert "Mustermann" not in caplog.text


async def test_a_document_fetched_again_rises_to_the_top_of_the_list(
    tmp_path: Path,
) -> None:
    """The list names the newest downloads, and this one was just fetched."""
    _aged(tmp_path, [f"{FILE_ID}.pdf", "later.pdf"])
    (tmp_path / f"{FILE_ID}.pdf").write_bytes(PDF)
    stamp = 1_600_000_000
    os.utime(tmp_path / f"{FILE_ID}.pdf", (stamp, stamp))
    handler = recorder(headers={"content-type": "application/pdf"})
    server, provider = server_with(handler, download_path=tmp_path)
    assert [r.name for r in await server.list_resources()][0] == "later.pdf"

    await server.call_tool("download_file", {"file_id": FILE_ID})

    assert [r.name for r in await server.list_resources()][0] == f"{FILE_ID}.pdf"
    assert len(list(tmp_path.iterdir())) == 2, "reused, not copied"


async def test_a_document_that_changed_gets_its_own_file(tmp_path: Path) -> None:
    """The other half of the rule: nothing is ever overwritten."""
    directory = tmp_path
    first = storage.save(b"january", "invoice.pdf", directory)
    second = storage.save(b"february", "invoice.pdf", directory)

    assert first.name == "invoice.pdf"
    assert second.name == "invoice-2.pdf"
    assert first.read_bytes() == b"january"


async def test_a_content_type_with_parameters_is_reduced_to_the_type(
    tmp_path: Path,
) -> None:
    handler = recorder(headers={"content-type": "application/pdf;charset=UTF-8"})
    server, provider = server_with(handler, download_path=tmp_path)

    result = await server.call_tool("download_file", {"file_id": FILE_ID})

    assert (result.structured_content or {})["mimeType"] == "application/pdf"


async def test_a_downloaded_xml_is_published_as_xml(tmp_path: Path) -> None:
    """An XRechnung is not a PDF, and a client deciding what to do needs to know."""
    handler = recorder(
        content=b"<Invoice/>", headers={"content-type": "application/xml"}
    )
    server, provider = server_with(handler, download_path=tmp_path)

    result = await server.call_tool(
        "download_file", {"file_id": FILE_ID, "file_format": "xml"}
    )

    listed = await server.list_resources()
    assert listed[0].mime_type == "application/xml"
    assert (result.structured_content or {})["mimeType"] == "application/xml"


async def test_the_download_tools_declare_what_they_return(tmp_path: Path) -> None:
    """A generic object schema tells the model nothing about path versus uri."""
    server = build_server(Settings(api_key=API_KEY))
    tool = next(t for t in await server.list_tools() if t.name == "download_file")

    assert tool.output_schema is not None
    assert set(tool.output_schema["properties"]) == {
        "path",
        "uri",
        "mimeType",
        "size",
    }


async def test_a_link_still_works_after_the_server_restarted(tmp_path: Path) -> None:
    """A process ends, the file does not.

    Measured over stdio on 2026-08-21: a freshly started server answered
    `resources/list` with an empty list and `resources/read` with "Unknown
    resource" for a file in its own download directory, while `read_download`
    read the same file without trouble. Every URI a previous run handed out
    died with that run.
    """
    (tmp_path / "invoice.pdf").write_bytes(PDF)
    handler = recorder()
    fresh, provider = server_with(handler, download_path=tmp_path)

    listed = await fresh.list_resources()
    assert [r.name for r in listed] == ["invoice.pdf"]
    assert listed[0].mime_type == "application/pdf"

    contents = list(await fresh.read_resource("lexware://download/invoice.pdf"))
    assert contents[0].content == PDF

    result = await fresh.call_tool(
        "read_download", {"uri": "lexware://download/invoice.pdf"}
    )

    assert (result.structured_content or {})["deliveredAs"] == "pages"
    assert any(b.type == "image" for b in result.content)


@pytest.mark.parametrize(
    "uri",
    ["lexware://download/my invoice.pdf", "lexware://download/my%20invoice.pdf"],
)
async def test_a_file_put_there_by_hand_is_readable_under_the_name_listed(
    tmp_path: Path, uri: str
) -> None:
    """Listed under its own name, it has to be found under that name too."""
    (tmp_path / "my invoice.pdf").write_bytes(PDF)
    handler = recorder()
    server, provider = server_with(handler, download_path=tmp_path)

    listed = await server.list_resources()
    assert [str(r.uri) for r in listed] == ["lexware://download/my invoice.pdf"]

    result = await server.call_tool("read_download", {"uri": uri})

    assert (result.structured_content or {})["deliveredAs"] == "pages"


@pytest.mark.parametrize("name", ["a b.txt", "a&b.txt", "..a_b.txt"])
async def test_a_link_reads_only_the_file_it_names(tmp_path: Path, name: str) -> None:
    """A name that only sanitizes to a file's name is not that file."""
    (tmp_path / "a_b.txt").write_text("not the one asked for", encoding="utf-8")
    server, provider = server_with(recorder(), download_path=tmp_path)
    uri = f"lexware://download/{name}"

    with pytest.raises(ToolError, match="No download with"):
        await server.call_tool("read_download", {"uri": uri})
    with pytest.raises(ResourceNotFoundError):
        await server.read_resource(uri)


@pytest.mark.skipif(os.name != "nt", reason="Windows spellings of a file name")
@pytest.mark.parametrize(
    "name",
    [
        "report.pdf:Zone.Identifier",
        "report.pdf::$DATA",
        "C:report.pdf",
        "report.pdf.",
        "report.pdf ",
    ],
)
def test_a_windows_spelling_of_another_name_finds_nothing(
    tmp_path: Path, name: str
) -> None:
    """A stream, a drive or a trimmed ending reached a file under a new name."""
    (tmp_path / "report.pdf").write_bytes(PDF)
    (tmp_path / "report.pdf:Zone.Identifier").write_text("[ZoneTransfer]")

    assert storage.resolve(name, tmp_path) is None
    assert storage.resolve("REPORT.PDF", tmp_path) is not None


async def test_a_name_the_file_system_refuses_is_no_download(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Too long a name raised from the check and left as an unknown error."""

    long_name = "a" * 300 + ".pdf"
    is_file = Path.is_file

    def refuse(self: Path) -> bool:
        if self.name == long_name:
            raise OSError(36, "File name too long")
        return is_file(self)

    server, provider = server_with(recorder(), download_path=tmp_path)
    capture_lines(caplog, "DEBUG")
    monkeypatch.setattr(Path, "is_file", refuse)
    uri = "lexware://download/" + long_name

    with pytest.raises(ResourceNotFoundError):
        await server.read_resource(uri)
    with pytest.raises(ToolError, match="No download with"):
        await server.call_tool("read_download", {"uri": uri})
    assert str(tmp_path) not in caplog.text
    assert tmp_path.name not in caplog.text


async def test_a_resource_is_read_off_the_event_loop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A slow directory held up every other client while a file was read."""
    (tmp_path / "invoice.pdf").write_bytes(PDF)
    server, provider = server_with(recorder(), download_path=tmp_path)
    read = resources.read
    threads: list[int] = []

    def recording(*args: object) -> object:
        threads.append(threading.get_ident())
        return read(*args)  # type: ignore[arg-type]

    monkeypatch.setattr(resources, "read", recording)

    contents = list(await server.read_resource("lexware://download/invoice.pdf"))

    assert contents[0].content == PDF
    assert threads and threads[0] != threading.get_ident()


def _climbs(secret: Path) -> list[str]:
    return [
        "inbox/../../secret.pdf",
        "inbox%2F..%2F..%2Fsecret.pdf",
        "inbox\\..\\..\\secret.pdf",
        secret.as_posix(),
        quote(secret.as_posix(), safe=""),
    ]


@pytest.mark.parametrize("index", range(5))
async def test_a_name_without_a_leading_dot_cannot_climb_out(
    tmp_path: Path, index: int
) -> None:
    """Every name that climbed out before started with a dot.

    The rule for dot-files refused those first, so neither the check for
    one path component nor the one for the directory was ever reached.
    """
    downloads = tmp_path / "downloads"
    (downloads / "inbox").mkdir(parents=True)
    secret = tmp_path / "secret.pdf"
    secret.write_bytes(PDF)
    name = _climbs(secret)[index]
    server, provider = server_with(recorder(), download_path=downloads)
    uri = f"lexware://download/{name}"

    assert storage.resolve(name, downloads) is None
    with pytest.raises(ToolError, match="No download with"):
        await server.call_tool("read_download", {"uri": uri, "pdf_as": "file"})
    with pytest.raises(ResourceNotFoundError):
        await server.read_resource(uri)


async def test_downloads_are_not_resources_while_no_download_tool_is_on(
    tmp_path: Path,
) -> None:
    """The policy file decides the resources too, not only the tools.

    Before, every file in the download directory was listed and readable even
    with a policy that enabled nothing at all.
    """
    (tmp_path / "invoice.pdf").write_bytes(PDF)
    policy = tmp_path.parent / f"{tmp_path.name}-only-profile.json"
    policy.write_text('{"get_profile": true}', encoding="utf-8")
    settings = Settings(
        api_key=API_KEY, download_path=tmp_path, tool_policy_path=policy
    )
    server = build_server(settings)

    assert await server.list_resources() == []
    with pytest.raises(ResourceNotFoundError):
        await server.read_resource("lexware://download/invoice.pdf")

    policy.write_text('{"read_download": true}', encoding="utf-8")

    assert [r.name for r in await server.list_resources()] == ["invoice.pdf"]


def test_every_gating_tool_is_a_tool() -> None:
    """A misspelt name here would quietly keep the resources off for good."""
    assert set(DOWNLOAD_TOOLS) <= set(known_tools())


def test_the_names_are_the_list_in_its_order(tmp_path: Path) -> None:
    """What the watcher compares is exactly what the list would answer."""
    for name, age in (("old.pdf", 30), ("new.pdf", 10), ("middle.xml", 20)):
        path = tmp_path / name
        path.write_bytes(b"x")
        stamp = path.stat().st_mtime - age
        os.utime(path, (stamp, stamp))

    assert resources.names(tmp_path, 2) == ("new.pdf", "middle.xml")
    assert resources.names(tmp_path, 2) == tuple(
        r.name for r in resources.listed(tmp_path, 2)
    )
    assert resources.names(tmp_path, 0) == ()
    assert resources.names(None, 2) == ()
    assert resources.names(tmp_path / "absent", 2) == ()


def test_a_listed_download_carries_its_size_and_one_name(tmp_path: Path) -> None:
    """`size` lets a client weigh a file before reading it.

    A `title` repeating `name` was sent for nothing: a client shows the name
    when there is no title, and the list goes out whole, every entry of it.
    """
    path = tmp_path / "invoice.pdf"
    path.write_bytes(PDF)

    entry = resources.listed(tmp_path, 100)[0]
    link = resources.link(path, "application/pdf")

    assert entry.size == len(PDF)
    assert link.size == len(PDF)
    assert entry.title is None
    assert link.title is None
    assert entry.name == link.name == "invoice.pdf"


def test_a_symbolic_link_in_the_download_directory_is_not_published(
    tmp_path: Path,
) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-outside.txt"
    outside.write_text("not a download", encoding="utf-8")
    try:
        (tmp_path / "link.pdf").symlink_to(outside)
    except OSError:
        pytest.skip("this account may not create symbolic links")
    (tmp_path / "invoice.pdf").write_bytes(PDF)

    assert [r.name for r in resources.listed(tmp_path, 100)] == ["invoice.pdf"]


@pytest.mark.parametrize(
    "failure",
    [
        # pragma: allowlist secret
        PermissionError(13, "Permission denied", "/home/someone/cache/x.pdf"),
        OSError(28, "No space left on device"),
        FileExistsError("Too many files already named like 'x.pdf'."),
    ],
    ids=["denied", "full", "collisions"],
)
async def test_a_download_that_cannot_be_saved_says_why(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: OSError
) -> None:
    """A tool error with the system's reason, not a crash and never the path."""

    def refuse(*_args: object) -> Path:
        raise failure

    monkeypatch.setattr(storage, "save", refuse)
    handler = recorder(headers={"content-type": "application/pdf"})
    server, provider = server_with(handler, download_path=tmp_path)

    with pytest.raises(ToolError, match="Could not save the download") as excinfo:
        await server.call_tool("download_file", {"file_id": FILE_ID})

    message = str(excinfo.value)
    assert (failure.strerror or str(failure)) in message
    assert "someone" not in message


async def test_building_a_server_does_not_create_a_download_directory(
    tmp_path: Path,
) -> None:
    """Listing the tool surface should leave nothing behind."""
    empty = tmp_path / "never-used"
    build_server(Settings(api_key=API_KEY, download_path=empty))

    assert not empty.exists()


async def test_the_content_type_comes_from_the_name_on_disk(tmp_path: Path) -> None:
    """Which is the name the API itself chose, in its Content-Disposition."""
    (tmp_path / "e-rechnung.xml").write_bytes(b"<Invoice/>")
    handler = recorder()
    server, provider = server_with(handler, download_path=tmp_path)

    result = await server.call_tool(
        "read_download", {"uri": "lexware://download/e-rechnung.xml"}
    )

    assert (result.structured_content or {})["mimeType"] == "application/xml"
    assert (result.structured_content or {})["deliveredAs"] == "text"


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("download_file", {"file_id": FILE_ID}),
        (
            "download_document",
            {"document_type": "invoice", "document_id": "PLACEHOLDER-DOC-1"},
        ),
    ],
)
async def test_a_download_says_where_the_bytes_are_and_nothing_else(
    tool: str, args: dict[str, str], tmp_path: Path
) -> None:
    """A download answers one question, and a link into the web app is another.

    They were joined once and the join is what let a broken link ride along
    with a working download for two days.
    """
    handler = recorder(headers={"content-type": "application/pdf"})
    server, provider = server_with(handler, download_path=tmp_path)

    result = await server.call_tool(tool, args)

    assert "deeplink" not in (result.structured_content or {})
    assert "permalink" not in result.content[0].text


async def test_the_description_sends_the_model_to_the_tool_that_links() -> None:
    """The routes only help if the description names them and says when.

    A result carrying `path` and `uri` is useless if the model has to guess
    which one its client can act on, and neither download carries a link any
    more, so both have to name the tool that does.
    """
    server = build_server(Settings(api_key=API_KEY))
    tools = {t.name: t for t in await server.list_tools()}

    stored = tools["download_file"].description or ""
    for route in ("`path`", "`uri`", "read_download"):
        assert route in stored, route
    for name in ("download_file", "download_document"):
        assert "get_deeplink" in (tools[name].description or ""), name


# -- the list is bounded, the directory is not ------------------------------


def _aged(directory: Path, names: list[str]) -> None:
    """One file per name, each a minute younger than the one before."""
    for age, name in enumerate(reversed(names)):
        path = directory / name
        path.write_bytes(PDF)
        stamp = 1_700_000_000 - age * 60
        os.utime(path, (stamp, stamp))


async def test_the_list_names_the_newest_downloads_first_and_no_more(
    tmp_path: Path,
) -> None:
    """The directory grows with every document, and the SDK sends it whole."""
    _aged(tmp_path, ["a.pdf", "b.pdf", "c.pdf", "d.pdf", "e.pdf"])
    server, provider = server_with(recorder(), download_path=tmp_path, kept_downloads=3)

    listed = await server.list_resources()

    assert [r.name for r in listed] == ["e.pdf", "d.pdf", "c.pdf"]


async def test_a_file_too_old_to_be_listed_is_still_readable(tmp_path: Path) -> None:
    """Unlisted is not deleted: until the directory is cleaned, a link works."""
    _aged(tmp_path, ["old.pdf", "new.pdf"])
    server, provider = server_with(recorder(), download_path=tmp_path, kept_downloads=1)

    assert [r.name for r in await server.list_resources()] == ["new.pdf"]
    contents = list(await server.read_resource("lexware://download/old.pdf"))
    assert contents[0].content == PDF
    result = await server.call_tool(
        "read_download", {"uri": "lexware://download/old.pdf"}
    )
    assert (result.structured_content or {})["deliveredAs"] == "pages"


async def test_zero_keeps_every_download_through_a_download(tmp_path: Path) -> None:
    _aged(tmp_path, ["a.pdf", "b.pdf", "c.pdf"])
    server, provider = server_with(recorder(), download_path=tmp_path, kept_downloads=0)

    await server.call_tool("download_file", {"file_id": FILE_ID})

    assert len(list(tmp_path.iterdir())) == 4
    assert len(await server.list_resources()) == 4


async def test_a_file_removed_from_disk_is_gone_from_the_list_and_the_link(
    tmp_path: Path,
) -> None:
    """Answered from the disk, so a deleted download leaves no entry behind."""
    (tmp_path / "invoice.pdf").write_bytes(PDF)
    server, provider = server_with(recorder(), download_path=tmp_path)
    assert [r.name for r in await server.list_resources()] == ["invoice.pdf"]

    (tmp_path / "invoice.pdf").unlink()

    assert await server.list_resources() == []
    with pytest.raises(ResourceNotFoundError):
        await server.read_resource("lexware://download/invoice.pdf")


async def test_a_name_that_leaves_the_directory_is_not_read(tmp_path: Path) -> None:
    """The URI arrives from the client, so its name is not trusted."""
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    (tmp_path / "secret.pdf").write_bytes(PDF)
    server, provider = server_with(recorder(), download_path=downloads)

    with pytest.raises(ResourceNotFoundError):
        await server.read_resource("lexware://download/../secret.pdf")
    with pytest.raises(ResourceNotFoundError):
        await server.read_resource("lexware://download/..%2Fsecret.pdf")


@pytest.mark.parametrize(
    "name",
    [
        ".env",
        ".hidden.pdf",
        "tools.json",
        "%2Eenv",
        "TOOLS.JSON",
        "tool_profiles.json",
        "TOOL_PROFILES.JSON",
    ],
)
async def test_a_settings_file_beside_the_downloads_is_never_handed_out(
    tmp_path: Path, name: str
) -> None:
    """The download directory may be the one the settings live in.

    Then ``.env`` holds the API key, the policy file says what is on, and the
    saved tool profiles sit beside it. None is listed, read by
    ``read_download`` or read as a resource, under any spelling that reaches
    it.
    """
    (tmp_path / "a.pdf").write_bytes(PDF)
    (tmp_path / ".env").write_text("LXO_MCP_API_KEY=x\n", encoding="utf-8")
    (tmp_path / ".hidden.pdf").write_bytes(PDF)
    (tmp_path / "tools.json").write_text('{"read_download": true}', encoding="utf-8")
    (tmp_path / "tool_profiles.json").write_text("{}", encoding="utf-8")
    server, provider = server_with(recorder(), download_path=tmp_path)

    assert [r.name for r in await server.list_resources()] == ["a.pdf"]
    uri = f"lexware://download/{name}"
    with pytest.raises(ToolError, match="No download with"):
        await server.call_tool("read_download", {"uri": uri, "pdf_as": "file"})
    with pytest.raises(ResourceNotFoundError):
        await server.read_resource(uri)


@pytest.mark.parametrize(
    "settings", ["tools.json", "TOOLS.JSON", ".env", "tool_profiles.json"]
)
def test_the_clean_up_leaves_the_settings_alone(tmp_path: Path, settings: str) -> None:
    """A policy file has a clean name ending in .json, which a download could
    have, and only the rule for files never served keeps it from the count.
    Each case alone, since a disk may not tell the two spellings apart."""
    _aged(tmp_path, [settings, "a.pdf", "b.pdf"])

    storage.prune(tmp_path, 1)

    assert {p.name for p in tmp_path.iterdir()} == {settings, "b.pdf"}


async def test_a_directory_not_made_yet_lists_nothing_and_reads_nothing(
    tmp_path: Path,
) -> None:
    """A server that has never downloaded anything, and no error for it."""
    server = build_server(Settings(api_key=API_KEY, download_path=tmp_path / "none"))

    assert await server.list_resources() == []
    with pytest.raises(ResourceNotFoundError):
        await server.read_resource("lexware://download/invoice.pdf")


# -- the directory is a cache of the newest downloads -----------------------


def test_the_clean_up_keeps_the_newest_and_deletes_the_rest(tmp_path: Path) -> None:
    _aged(tmp_path, ["a.pdf", "b.pdf", "c.pdf", "d.pdf"])

    assert storage.prune(tmp_path, 2) == 2

    assert sorted(p.name for p in tmp_path.iterdir()) == ["c.pdf", "d.pdf"]


def test_the_clean_up_leaves_what_it_did_not_write(tmp_path: Path) -> None:
    """A subdirectory was put there by someone else, and so was a link."""
    _aged(tmp_path, ["old.pdf", "new.pdf"])
    (tmp_path / "kept-by-hand").mkdir()
    outside = tmp_path.parent / f"{tmp_path.name}-outside.pdf"
    outside.write_bytes(PDF)
    try:
        (tmp_path / "link.pdf").symlink_to(outside)
        linked = True
    except OSError:
        linked = False  # this account may not create symbolic links

    storage.prune(tmp_path, 1)

    left = {p.name for p in tmp_path.iterdir()}
    assert left >= {"new.pdf", "kept-by-hand"}
    assert "old.pdf" not in left
    assert ("link.pdf" in left) is linked
    assert outside.is_file()


def test_the_clean_up_leaves_a_name_no_download_could_have(tmp_path: Path) -> None:
    """A folder of somebody's own, named as the download directory.

    A space or an umlaut never survives the sanitizing a download's name goes
    through, and a word processor's file is no document the API hands out.
    Neither is counted against the bound either.
    """
    _aged(
        tmp_path,
        ["Urlaub 2025.jpg", "Übersicht.pdf", "notes.docx", "old.pdf", "new.pdf"],
    )

    assert storage.prune(tmp_path, 1) == 1

    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "Urlaub 2025.jpg",
        "new.pdf",
        "notes.docx",
        "Übersicht.pdf",
    ]


def test_a_file_that_cannot_be_deleted_waits_for_the_next_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On Windows a PDF open in a viewer cannot be deleted. No error for it."""
    _aged(tmp_path, ["locked.pdf", "old.pdf", "new.pdf"])
    unlink = Path.unlink

    def refuse(self: Path, missing_ok: bool = False) -> None:
        if self.name == "locked.pdf":
            raise PermissionError(13, "The process cannot access the file")
        unlink(self, missing_ok)

    monkeypatch.setattr(Path, "unlink", refuse)

    assert storage.prune(tmp_path, 1) == 1

    assert sorted(p.name for p in tmp_path.iterdir()) == ["locked.pdf", "new.pdf"]


def test_the_cache_directory_is_cleaned_to_its_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Not named by hand, so the default of a hundred applies."""
    monkeypatch.setattr(L, "download_dir", lambda: tmp_path)
    _aged(tmp_path, [f"{n:03d}.pdf" for n in range(102)])

    with caplog.at_level(logging.INFO, logger="benethos_lexware_office_mcp"):
        assert storage.prune_for(Settings(api_key=API_KEY)) == 2

    assert len(list(tmp_path.iterdir())) == 100
    assert not (tmp_path / "000.pdf").exists()
    assert "Deleted 2 older downloads, the newest 100 are kept" in caplog.text
    assert "000.pdf" not in caplog.text


def test_a_directory_named_by_hand_is_left_alone(tmp_path: Path) -> None:
    _aged(tmp_path, [f"{n:03d}.pdf" for n in range(102)])

    assert storage.prune_for(Settings(api_key=API_KEY, download_path=tmp_path)) == 0

    assert len(list(tmp_path.iterdir())) == 102


async def test_a_download_keeps_the_directory_at_its_bound(tmp_path: Path) -> None:
    """The file just written is the newest, so the clean-up never takes it."""
    _aged(tmp_path, ["a.pdf", "b.pdf", "c.pdf"])
    handler = recorder(headers={"content-type": "application/pdf"})
    server, provider = server_with(handler, download_path=tmp_path, kept_downloads=2)

    result = await server.call_tool("download_file", {"file_id": FILE_ID})

    assert {p.name for p in tmp_path.iterdir()} == {"c.pdf", f"{FILE_ID}.pdf"}
    uri = (result.structured_content or {})["uri"]
    assert list(await server.read_resource(uri))[0].content == PDF


def test_building_a_server_to_look_at_it_deletes_nothing(tmp_path: Path) -> None:
    """`--tools`, `setup` and the cost measurement all build one."""
    _aged(tmp_path, ["a.pdf", "b.pdf", "c.pdf"])

    build_server(Settings(api_key=API_KEY, download_path=tmp_path, kept_downloads=1))

    assert len(list(tmp_path.iterdir())) == 3


async def test_a_download_that_is_gone_says_to_fetch_it_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The likeliest reason is the bound, and the remedy is one call away."""
    monkeypatch.setattr(L, "download_dir", lambda: tmp_path)
    server, provider = server_with(recorder())
    uri = "lexware://download/gone.pdf"

    with pytest.raises(ToolError) as refused:
        await server.call_tool("read_download", {"uri": uri})
    said = str(refused.value)

    assert "keeps the newest 100 downloads" in said
    assert "Download the document again." in said
    assert str(tmp_path) not in said

    with pytest.raises(ResourceNotFoundError) as excinfo:
        await server.read_resource(uri)
    assert "keeps the newest 100 downloads" in str(excinfo.value)


async def test_where_nothing_is_deleted_the_advice_is_only_to_fetch_it(
    tmp_path: Path,
) -> None:
    server, provider = server_with(recorder(), download_path=tmp_path)

    with pytest.raises(ToolError) as refused:
        await server.call_tool("read_download", {"uri": "lexware://download/gone.pdf"})
    said = str(refused.value)

    assert "Download the document again." in said
    assert "keeps the newest" not in said


async def test_a_resource_too_large_for_an_answer_is_refused_unread(
    tmp_path: Path,
) -> None:
    """The ceiling read_download keeps, so the resource is no way round it."""
    big = tmp_path / "big.pdf"
    with big.open("wb") as handle:
        handle.truncate(resources.MAX_INLINE + 1)
    uri = resources.uri_for("big.pdf")

    with pytest.raises(ResourceError, match=r"5\.0 MiB, too much"):
        resources.read(tmp_path, uri)


def test_a_directory_that_cannot_be_listed_lists_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An empty list, where resources/list ended in an internal error."""

    def refused(self: Path) -> None:
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(Path, "iterdir", refused)

    assert storage.newest(tmp_path) == []
    assert resources.listed(tmp_path, 10) == []


def test_a_directory_that_cannot_even_be_looked_at_lists_and_prunes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Before 3.14 ``is_dir`` raises that, and a list is no reason to fail."""
    (tmp_path / "invoice.pdf").write_bytes(PDF)

    def refused(self: Path, *args: object, **kwargs: object) -> bool:
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(Path, "is_dir", refused)

    assert resources.listed(tmp_path, 10) == []
    assert resources.names(tmp_path, 10) == ()
    assert storage.prune(tmp_path, 1) == 0
