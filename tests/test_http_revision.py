"""A 2026-07-28 client over streamable HTTP, as a client reaches a container.

The revision drops the initialize handshake and the session: every request
carries its protocol version, and a change notification travels on a
``subscriptions/listen`` stream the client opens. The SDK serves it beside
the handshake on the same app. The other suites reach the server in memory,
so these drive the whole HTTP app - bearer guard, host check and all - on a
loopback port, the way a client in another process does.
"""

from __future__ import annotations

import asyncio
import socket
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import anyio
import httpx2
import pytest
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.client.subscriptions import ToolsListChanged, listen
from mcp.types import TextContent

from benethos_lexware_office_mcp.policy import known_tools
from benethos_lexware_office_mcp.server import build_server
from benethos_lexware_office_mcp.settings import Settings
from benethos_lexware_office_mcp.transport import http as transport
from helpers import write_policy

REVISION = "2026-07-28"
TOKEN = "t" * 64  # pragma: allowlist secret
PATH = "/mcp"


pytestmark = pytest.mark.usefixtures("quick_poll")


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


@asynccontextmanager
async def served(read_only_policy: Path) -> AsyncIterator[str]:
    """The HTTP app as `serve` builds it, on a loopback port, for one test.

    Answers the address of its MCP endpoint.
    """
    settings = Settings(
        api_key="k",
        transport="streamable-http",
        bearer_token=TOKEN,
        tool_policy_path=read_only_policy,
        http_host="127.0.0.1",
        http_port=_free_port(),
        http_path=PATH,
    )
    mcp = build_server(settings)
    server = transport.http_server(
        transport.http_app(mcp, settings), settings, on_shutdown=mcp.end_listening
    )
    task = asyncio.create_task(server.serve())
    try:
        with anyio.fail_after(10):
            while not server.started:
                await asyncio.sleep(0.01)
        yield f"http://127.0.0.1:{settings.http_port}{PATH}"
    finally:
        server.should_exit = True
        await task
        await mcp.stop_watching()


@asynccontextmanager
async def connected(url: str) -> AsyncIterator[Client]:
    """A client that adopts the revision directly, without a handshake."""
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {TOKEN}"}) as http:
        async with Client(
            streamable_http_client(url, http_client=http), mode=REVISION
        ) as client:
            yield client


async def test_a_client_of_the_new_revision_lists_and_calls(
    read_only_policy: Path,
) -> None:
    async with served(read_only_policy) as url, connected(url) as client:
        listed = await client.list_tools()
        names = [tool.name for tool in listed.tools]
        result = await client.call_tool("server_status", {})
        version = client.session.protocol_version

    assert version == REVISION
    assert "server_status" in names
    assert result.is_error is not True
    assert isinstance(result.content[0], TextContent)
    assert "transport: streamable-http" in result.content[0].text


async def test_the_tool_list_is_not_to_be_kept(read_only_policy: Path) -> None:
    """It follows the policy file, so a client may not cache it, nor share it."""
    async with served(read_only_policy) as url, connected(url) as client:
        listed = await client.list_tools()

    assert listed.ttl_ms == 0
    assert listed.cache_scope == "private"


async def test_the_tool_list_keeps_its_order(read_only_policy: Path) -> None:
    """The same order each time, and a tool switched on moves none of the rest."""
    async with served(read_only_policy) as url, connected(url) as client:
        first = [tool.name for tool in (await client.list_tools()).tools]
        again = [tool.name for tool in (await client.list_tools()).tools]
        write_policy(read_only_policy, dict.fromkeys(known_tools(), True))
        wider = [tool.name for tool in (await client.list_tools()).tools]

    assert again == first
    assert len(wider) > len(first)
    assert [name for name in wider if name in first] == first


async def test_a_changed_policy_reaches_a_listen_stream_over_http(
    read_only_policy: Path,
) -> None:
    async with served(read_only_policy) as url, connected(url) as client:
        await client.list_tools()
        async with listen(client.session, tools_list_changed=True) as subscription:
            write_policy(read_only_policy, dict.fromkeys(known_tools(), True))

            with anyio.fail_after(5):
                event = await anext(aiter(subscription))

    assert isinstance(event, ToolsListChanged)


async def test_a_shutdown_ends_an_open_listen_stream_with_its_last_answer(
    read_only_policy: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Not after the grace period, by cancelling the request.

    The stream is a request that stays open until somebody ends it, and the
    client learns that it was ended on purpose, so the loop below runs out
    rather than raising.
    """

    async def listen_to_the_end(url: str, ready: anyio.Event) -> str:
        async with (
            connected(url) as client,
            listen(client.session, tools_list_changed=True) as subscription,
        ):
            ready.set()
            async for _ in subscription:
                pass
            return "ended on purpose"

    ready = [anyio.Event(), anyio.Event()]
    async with served(read_only_policy) as url:
        clients = [asyncio.create_task(listen_to_the_end(url, each)) for each in ready]
        with anyio.fail_after(5):
            for each in ready:
                await each.wait()
        asked = time.monotonic()
    took = time.monotonic() - asked

    with anyio.fail_after(5):
        assert await asyncio.gather(*clients) == ["ended on purpose"] * 2
    assert took < transport.SHUTDOWN_GRACE_SECONDS - 1
    assert "timeout graceful shutdown exceeded" not in caplog.text


async def test_without_the_token_the_new_revision_is_refused(
    read_only_policy: Path,
) -> None:
    async with served(read_only_policy) as url, httpx2.AsyncClient() as http:
        answer = await http.post(
            url,
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
            headers={"MCP-Protocol-Version": REVISION},
        )

    assert answer.status_code == 401


async def test_a_foreign_host_is_refused_under_the_new_revision(
    read_only_policy: Path,
) -> None:
    async with served(read_only_policy) as url, httpx2.AsyncClient() as http:
        answer = await http.post(
            url,
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
            headers={
                "Authorization": f"Bearer {TOKEN}",
                "Host": "attacker.example",
                "MCP-Protocol-Version": REVISION,
            },
        )

    assert answer.status_code in (403, 421)
