"""The helpers every tool module shares."""

from __future__ import annotations

import json
import re

import pytest
from mcp.types import TextContent

from benethos_lexware_office_mcp.errors import ConflictError
from benethos_lexware_office_mcp.server import _collapsed, _walk, build_server
from benethos_lexware_office_mcp.settings import Settings
from benethos_lexware_office_mcp.tools._base import require_version, unwrap


async def test_a_tool_answering_with_a_record_publishes_no_schema_for_it() -> None:
    """The SDK's schema for `dict[str, Any]` says nothing, so it is not sent.

    What a call answers with stays as it was: the record as the structured
    half, and the same JSON as text for a client that reads content alone.
    Only the file tools declare an output schema, see `test_files.py`.
    """
    # Private to the SDK, so imported here: a rename fails this test alone,
    # not every test of the module at collection.
    from mcp.server.mcpserver.utilities.func_metadata import _convert_to_content

    server = build_server(Settings())
    tools = {tool.name: tool for tool in await server.list_tools()}

    with_schema = {name for name, tool in tools.items() if tool.output_schema}
    assert with_schema == {"download_file", "download_document", "read_download"}

    result = await server.call_tool(
        "get_deeplink", {"target": "invoice", "target_id": "PLACEHOLDER-ID"}
    )

    assert result.structured_content == {
        "url": "https://app.lexware.de/permalink/invoices/view/PLACEHOLDER-ID"
    }
    assert len(result.content) == 1
    assert isinstance(result.content[0], TextContent)
    assert json.loads(result.content[0].text) == result.structured_content
    sdk = _convert_to_content(result.structured_content)
    assert result.content[0].text == sdk[0].text, "the text the SDK writes"


def test_a_matching_version_passes_silently() -> None:
    require_version({"version": 3}, 3, noun="contact", reader="get_contact")


def test_a_stale_version_names_the_record_and_the_tool_that_reads_it() -> None:
    """The advice has to be actionable: which record, and how to re-read it."""
    with pytest.raises(ConflictError) as excinfo:
        require_version({"version": 4}, 3, noun="voucher", reader="get_voucher")

    text = str(excinfo.value)
    assert "This voucher is at version 4" in text
    assert "written against version 3" in text
    assert "get_voucher" in text


def test_a_record_without_a_version_is_a_conflict_too() -> None:
    """None is not the version the caller quoted, so nothing is sent."""
    with pytest.raises(ConflictError):
        require_version({}, 0, noun="article", reader="get_article")


async def test_a_description_breaks_a_line_only_between_paragraphs() -> None:
    """The source wraps at 88 columns, and a sentence cut there reads choppy.

    A line break is left only where a paragraph ends or a ``- `` item starts.
    """
    server = build_server(Settings())
    for tool in await server.list_tools():
        assert tool.description is not None
        assert not re.search(r"(?<!\n)\n(?!\n|- )", tool.description), tool.name


def test_unwrap_keeps_paragraphs_and_list_items() -> None:
    text = "One line\nand its rest.\n\nA list:\n- first\n  item\n- second"
    assert unwrap(text) == "One line and its rest.\n\nA list:\n- first item\n- second"


def _schema_titles(schema: object, where: str = "") -> list[str]:
    """Every `title` keyword in ``schema``, found wherever it is nested."""
    found: list[str] = []
    if isinstance(schema, dict):
        for key, value in schema.items():
            if key == "title" and isinstance(value, str):
                found.append(where or "/")
            found.extend(_schema_titles(value, f"{where}/{key}"))
    elif isinstance(schema, list):
        for index, item in enumerate(schema):
            found.extend(_schema_titles(item, f"{where}/{index}"))
    return found


async def test_the_list_sends_no_generated_schema_title() -> None:
    """Pydantic titles every model and field, and nothing reads them.

    The tool's own title is not a schema title, and a parameter that is
    called `title` keeps its place among the properties.
    """
    server = build_server(Settings())
    tools = {tool.name: tool for tool in await server.list_tools()}
    for tool in tools.values():
        assert not _schema_titles(tool.input_schema), tool.name
        assert not _schema_titles(tool.output_schema), tool.name
    assert tools["server_status"].title == "Server status"
    assert "title" in tools["create_sales_document"].input_schema["properties"]


def _null_pairs(schema: object) -> int:
    """How many two-branch `anyOf` with a null branch and a null default."""
    if isinstance(schema, dict):
        branches = schema.get("anyOf")
        own = int(
            isinstance(branches, list)
            and len(branches) == 2
            and {"type": "null"} in branches
            and "default" in schema
            and schema["default"] is None
        )
        return own + sum(_null_pairs(value) for value in schema.values())
    if isinstance(schema, list):
        return sum(_null_pairs(item) for item in schema)
    return 0


async def test_an_optional_argument_is_published_as_its_type() -> None:
    """`X | None = None` is sent as X with a null default, not as a pair.

    Only where the default is null: elsewhere null means something else
    than leaving the field out, see ``test_a_null_that_means_something_stays``.
    """
    server = build_server(Settings())
    tools = {tool.name: tool for tool in await server.list_tools()}
    for tool in tools.values():
        assert not _null_pairs(tool.input_schema), tool.name
    email = tools["search_contacts"].input_schema["properties"]["email"]
    assert email["type"] == "string"
    assert email["default"] is None
    assert email["description"]


@pytest.mark.parametrize(
    "schema",
    [
        {"anyOf": [{"type": "integer"}, {"type": "null"}], "default": 5},
        {"anyOf": [{"type": "integer"}, {"type": "null"}]},
    ],
)
def test_a_null_that_means_something_stays(schema: dict[str, object]) -> None:
    """A default other than null, or none at all: the pair is the meaning."""
    assert _walk(schema, _collapsed) == schema


async def test_a_call_is_still_checked_against_the_full_argument_model() -> None:
    """The published schema is a copy, so validation does not depend on it."""
    server = build_server(Settings())
    listed = {tool.name: tool for tool in await server.list_tools()}
    tool = server._tool_manager.get_tool("search_contacts")
    assert tool is not None
    assert '{"type": "null"}' in json.dumps(tool.parameters)
    assert '"null"' not in json.dumps(listed["search_contacts"].input_schema)
