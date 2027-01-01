"""The stdio transport: the client owns the process.

A client such as Claude Desktop starts this server as its own child and
speaks JSON-RPC over its stdin and stdout. Nothing else can reach it, so
none of the guards in :mod:`.http` apply - and stdout carries the stream,
so nothing but the SDK may write there. See docs/concept/transport.md section 6.
"""

from __future__ import annotations

import asyncio
import os
import sys
from typing import TYPE_CHECKING

from .. import logbook

if TYPE_CHECKING:  # pragma: no cover - imported for typing only
    from mcp.server.mcpserver import MCPServer

__all__ = ["run_stdio"]

# How long an interrupt waits for the server to wind down before it ends the
# process. Whatever can be cancelled is done long before that.
INTERRUPT_GRACE_SECONDS = 1.0


def run_stdio(server: MCPServer) -> None:
    """Serve over stdin and stdout until the client closes them."""
    asyncio.run(_serve(server))


async def _serve(server: MCPServer) -> None:
    """Serve, and end on an interrupt even while stdin stays open.

    The SDK reads stdin in a worker thread, and a read that waits for the
    next line cannot be cancelled. So Ctrl+C cancelled everything else and
    then waited for that thread, for as long as the client kept stdin open.
    Serving in a task of its own lets this one notice the interrupt.
    """
    serving = asyncio.create_task(server.run_stdio_async())
    try:
        await asyncio.shield(serving)
    except asyncio.CancelledError:
        serving.cancel()
        try:
            await asyncio.wait({serving}, timeout=INTERRUPT_GRACE_SECONDS)
        finally:
            # In a finally, since a second Ctrl+C cancels the wait as well.
            if not serving.done():
                _end_interrupted()
        raise


def _end_interrupted() -> None:
    """End the process as ``cli.main`` ends an interrupted one: a line and 130.

    Not by an exception: leaving the event loop, and the interpreter after
    it, would wait for the very thread that does not come back.
    """
    logbook.lifecycle.interrupted()
    sys.stderr.flush()
    os._exit(130)  # 128 + SIGINT
