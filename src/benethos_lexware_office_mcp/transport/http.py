"""The HTTP transport, and the two things standing in front of it.

stdio needs none of this, see :mod:`.stdio`. A port can be reached by
anything that can route to it, so the same tools need two guards before they
are served over HTTP.

**A bearer token, which is required.** Whoever reaches the endpoint can spend
the account owner's API key on real accounting records, so the server refuses
to start an HTTP transport without one. It is a single shared secret compared
in constant time, not an OAuth flow — the server speaks for one account and
has no user to authorize.

**The SDK's DNS-rebinding guard**, which checks the `Host` and `Origin`
headers against an allowlist. Its default is the loopback names, which is
right for a local process and wrong the moment a container or a proxy puts
another name in front: those add themselves through ``allowed_hosts``. The
loopback entries are always kept, so extending the list can never lock out
local access.

Neither guard makes the port safe to publish on a network. They make it
survivable on a machine shared with other processes, which is what a
container on a loopback-published port is.

Around the SSE app alone sits one more wrapper, which is no guard:
``single_response`` keeps the SDK's endpoint from answering a request twice.
"""

from __future__ import annotations

import dataclasses
import hmac
import threading
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .. import logbook
from ..errors import ConfigError, register_secret
from ..settings import Settings, new_bearer_token
from ..settings.envfile import update_env_file
from .watch import Snapshot, watch_for_change

if TYPE_CHECKING:  # pragma: no cover - imported for typing only
    import socket

    from mcp.server.mcpserver import MCPServer
    from starlette.types import ASGIApp, Message, Receive, Scope, Send

__all__ = [
    "bearer_middleware",
    "bearer_ready",
    "http_server",
    "run_http",
    "single_response",
    "transport_security",
    "uvicorn_config",
]

# What the SDK allows by default. Kept and only extended, so naming a
# container host never removes local access.
LOOPBACK_HOSTS = ("127.0.0.1:*", "localhost:*", "[::1]:*")
LOOPBACK_ORIGINS = ("http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*")

# How long a shutdown waits for open connections before it closes them. A
# client's stream does not end because the server would like it to, and
# without a bound the process waited for as long as the client stayed.
SHUTDOWN_GRACE_SECONDS = 5


def bearer_middleware(app: ASGIApp, token: str) -> ASGIApp:
    """Wrap an ASGI app so every HTTP request must carry the bearer token.

    The lifespan scope passes through untouched, or the wrapped app's
    lifespan would never run and the session manager would never start.
    **Only that one.** A websocket scope is closed before it is accepted, and
    anything else is dropped: nothing here serves either today, and a scope
    that passed unguarded would be a way in the day something did.
    """
    expected = f"Bearer {token}".encode()

    async def guarded(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        if scope["type"] != "http":
            return

        headers = dict(scope.get("headers") or [])
        provided = headers.get(b"authorization", b"")
        if not hmac.compare_digest(provided, expected):
            await _unauthorized(send)
            return

        await app(scope, receive, send)

    return guarded


async def _unauthorized(send: Send) -> None:
    """A 401 that says how to authenticate and nothing else.

    No hint about whether a token was sent, whether it was close, or what the
    server is. An unauthenticated caller learns only that it needs a token.
    """
    await send(
        {
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json"),
                (b"www-authenticate", b"Bearer"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": b'{"error":"unauthorized"}'})


def single_response(app: ASGIApp) -> ASGIApp:
    """Wrap an ASGI app so each request is answered once and only once.

    The SDK's SSE endpoint returns a ``Response()`` once its stream has
    ended, and Starlette sends it as a second answer to the same request.
    uvicorn refuses that with a ``RuntimeError`` and logs its traceback,
    every time the server ends an open stream, on Ctrl+C, ``docker stop``
    or a restart after the settings changed. The client has its answer by
    then and is not affected.

    So whatever arrives after the answer is complete is dropped, and so is a
    second start. Every other scope passes through untouched. Upstream this
    is https://github.com/modelcontextprotocol/python-sdk/issues/883, and
    this goes once the SSE endpoint stops answering twice.
    """

    async def guarded(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await app(scope, receive, send)
            return
        started = finished = False

        async def send_once(message: Message) -> None:
            nonlocal started, finished
            if finished:
                return
            if message["type"] == "http.response.start":
                if started:
                    return
                started = True
            elif message["type"] == "http.response.body" and not message.get(
                "more_body", False
            ):
                finished = True
            await send(message)

        await app(scope, receive, send_once)

    return guarded


def transport_security(allowed_hosts: tuple[str, ...]) -> Any:
    """The DNS-rebinding policy: the loopback defaults plus what was named."""
    from mcp.server.transport_security import TransportSecuritySettings

    # Both schemes: a browser behind a proxy that ends TLS sends an https
    # Origin for the same Host, and was refused with http alone.
    origins = tuple(
        f"{scheme}://{host}" for host in allowed_hosts for scheme in ("http", "https")
    )
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[*LOOPBACK_HOSTS, *allowed_hosts],
        allowed_origins=[*LOOPBACK_ORIGINS, *origins],
    )


def require_bearer(settings: Settings) -> str:
    """The token, or a refusal to serve HTTP at all.

    Checked before anything is built, so the process stops with one line
    instead of starting, reporting its tools and then failing.
    """
    if not settings.bearer_token:
        raise ConfigError(
            "An HTTP transport needs a bearer token. Set LXO_MCP_BEARER_TOKEN "
            "to a long random string: anything that can reach the port can "
            "otherwise use this server's API key against real accounting "
            "records. stdio needs none of this, the client owns the process."
        )
    return settings.bearer_token


def bearer_ready(settings: Settings, env_path: Path) -> Settings:
    """The settings with a bearer token in them, or a refusal to serve.

    A generated one is written into the settings file first, where that was
    asked for. A container has no one to type a secret before it starts, and
    refusing to run would only invite a memorable one. Forty-eight random
    bytes, see ``new_bearer_token``, beat any of those, so where something
    is deployed rather than launched by hand the server makes one and keeps
    it in the file it reads.

    Nowhere else, and never silently: writing into a file a person maintains
    is not something to do unasked, and the value never reaches the log. The
    configuration interface shows it, because it has to be copied into a
    client to be of any use.
    """
    if not settings.bearer_token and settings.generate_bearer_token:
        token = new_bearer_token()
        update_env_file(env_path, {"LXO_MCP_BEARER_TOKEN": token})
        register_secret(token)
        logbook.lifecycle.token_generated(env_path.name)
        settings = dataclasses.replace(settings, bearer_token=token)
    require_bearer(settings)
    return settings


def http_app(server: MCPServer, settings: Settings) -> ASGIApp:
    """The ASGI app to serve, with the bearer guard already in front."""
    token = require_bearer(settings)

    security = transport_security(settings.allowed_hosts)
    if settings.transport == "sse":
        app = single_response(
            server.sse_app(
                sse_path=settings.http_path,
                transport_security=security,
                host=settings.http_host,
            )
        )
    else:
        app = server.streamable_http_app(
            streamable_http_path=settings.http_path,
            transport_security=security,
            host=settings.http_host,
        )
    return bearer_middleware(app, token)


def uvicorn_config(app: ASGIApp, settings: Settings) -> Any:
    """How uvicorn serves ``app``, with its logging left to :mod:`.logbook`.

    uvicorn configures logging of its own unless told not to: a handler on
    stdout for its request lines, and levels that follow whatever it was
    given. ``log_config=None`` and no ``log_level`` leave both alone, so its
    lines reach the one handler on stderr, through the filter that takes the
    query string out and keeps only refused requests below DEBUG.
    """
    import uvicorn

    return uvicorn.Config(
        app,
        host=settings.http_host,
        port=settings.http_port,
        log_config=None,
        timeout_graceful_shutdown=SHUTDOWN_GRACE_SECONDS,
    )


def http_server(
    app: ASGIApp, settings: Settings, *, on_shutdown: Callable[[], None]
) -> Any:
    """The uvicorn server for ``app``, which calls ``on_shutdown`` as it ends.

    Before anything else, whatever asked it to end: the settings watch, Ctrl+C
    or a signal. uvicorn waits for open requests first and tells the app of
    the shutdown last, so a stream the app would end on that word is held
    open until the grace period runs out.
    """
    import uvicorn

    class Server(uvicorn.Server):
        async def shutdown(self, sockets: list[socket.socket] | None = None) -> None:
            on_shutdown()
            await super().shutdown(sockets)

    return Server(uvicorn_config(app, settings))


def run_http(
    server: MCPServer,
    settings: Settings,
    *,
    on_shutdown: Callable[[], None],
    watch: Path | None = None,
    since: Snapshot | None = None,
) -> None:  # pragma: no cover - a socket and a signal, driven by hand
    """Serve over HTTP until interrupted, or until ``watch`` changes.

    The .env is read once, at startup. Where something restarts this process
    - a container, a service manager - it can be told to end when that file
    changes, so a key saved in the browser takes effect without anyone
    opening a terminal. Nowhere else, since ending would be the whole of it.
    ``since`` is that file as the settings were read from it.

    ``on_shutdown`` ends the streams the server holds open itself, see
    :func:`http_server`.
    """
    running = http_server(http_app(server, settings), settings, on_shutdown=on_shutdown)

    stop = threading.Event()
    if watch is not None:
        logbook.lifecycle.ending_on_change(watch.name)
        threading.Thread(
            target=watch_for_change,
            args=(watch, lambda: setattr(running, "should_exit", True)),
            kwargs={"stop": stop, "since": since},
            name="settings-watch",
            daemon=True,
        ).start()

    try:
        running.run()
    finally:
        stop.set()
