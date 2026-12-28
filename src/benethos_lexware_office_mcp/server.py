"""The server: an ``MCPServer`` that answers to the policy file.

:class:`PolicyServer` lists only what the file allows and, through the guard
every tool is registered with, calls only that. :func:`build_server` makes
one from the settings, and importing this module is what fills the tool
registry. The command line that starts a server is :mod:`.cli`.

Logging always goes to stderr, so that under stdio stdout stays reserved for
the JSON-RPC stream.
"""

from __future__ import annotations

import asyncio
import contextlib
import functools
import re
import weakref
from collections.abc import Callable, Container, Iterable, Mapping
from pathlib import Path
from typing import Any

from mcp.server.connection import Connection, NotifyOnlyOutbound
from mcp.server.lowlevel.server import NotificationOptions
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ResourceNotFoundError
from mcp.server.mcpserver.exceptions import ToolError as SDKToolError
from mcp.server.subscriptions import (
    ListenHandler,
    ResourcesListChanged,
    ServerEvent,
    ToolsListChanged,
)
from mcp.shared.exceptions import MCPError
from mcp.types import (
    INVALID_PARAMS,
    CallToolResult,
    Icon,
    Resource,
    SubscriptionsListenRequestParams,
    Tool,
)
from pydantic import ValidationError as ArgumentError

from . import __version__, logbook
from .api.client import ClientProvider
from .errors import SETUP_PROMPT_TITLE, ConfigError, ToolError
from .files import resources
from .policy import ToolPolicy, known_tools, withheld
from .prompts import register_prompts
from .settings import DEFAULT_KEPT_DOWNLOADS, Settings, load_settings
from .tools import ALWAYS_OFFERED, DOWNLOAD_TOOLS, register_tools


def _links_a_download(result: Any) -> bool:
    """Whether a tool's answer carries a link to a download of this server.

    The download tools answer with one and nothing else does. The answer
    decides rather than the tool's name, so a tool added later that saves a
    file is covered by the shape of what it returns.
    """
    if not isinstance(result, CallToolResult):
        return False
    return any(
        block.type == "resource_link" and resources.name_of(str(block.uri)) is not None
        for block in result.content
    )


# The keys of a JSON schema whose value is a schema, and those whose value is a
# list or a mapping of schemas. Nothing else is walked: a `default`, an `enum`
# or a `const` is data, and a property may well be called "title".
_SUBSCHEMA = ("items", "additionalProperties", "not")
_SUBSCHEMA_LISTS = ("anyOf", "oneOf", "allOf", "prefixItems")
_SUBSCHEMA_MAPS = ("properties", "$defs")


def _walk(schema: Any, step: Callable[[dict[str, Any]], dict[str, Any]]) -> Any:
    """A copy of ``schema`` with ``step`` applied to it and to every subschema.

    ``step`` sees a node before its subschemas are walked, so what it puts in
    place is walked as well.
    """
    if not isinstance(schema, dict):
        return schema
    walked: dict[str, Any] = {}
    for key, value in step(schema).items():
        if key in _SUBSCHEMA:
            value = _walk(value, step)
        elif key in _SUBSCHEMA_LISTS and isinstance(value, list):
            value = [_walk(item, step) for item in value]
        elif key in _SUBSCHEMA_MAPS and isinstance(value, dict):
            value = {name: _walk(item, step) for name, item in value.items()}
        walked[key] = value
    return walked


def _untitled(node: dict[str, Any]) -> dict[str, Any]:
    """``node`` without the `title` pydantic gives every model and field.

    "Voucher Date" for `voucher_date`, "create_voucherArguments" for the
    arguments: nothing a model or a client acts on, and 8% of the tool list.
    """
    return {
        key: value
        for key, value in node.items()
        if not (key == "title" and isinstance(value, str))
    }


_NULL = {"type": "null"}


def _collapsed(node: dict[str, Any]) -> dict[str, Any]:
    """``node`` as its type, where it is an `anyOf` of one type and null.

    Pydantic writes ``X | None = None`` as ``{"anyOf": [X, {"type": "null"}],
    "default": null}``, and the default already says the field may be left
    out. Only the published schema loses the null branch: a call is validated
    against the argument model, which still takes an explicit null.

    **Only where the default is null.** Where it is something else, null is
    a value of its own - ``max_pages`` reads it as every page - and a field
    without a default is required, so in both the pair stays.
    """
    branches = node.get("anyOf")
    if (
        isinstance(branches, list)
        and len(branches) == 2
        and _NULL in branches
        and "default" in node
        and node["default"] is None
    ):
        other = branches[1] if branches[0] == _NULL else branches[0]
        if isinstance(other, dict):
            rest = {key: value for key, value in node.items() if key != "anyOf"}
            return {**other, **rest}
    return node


def published(tool: Tool) -> Tool:
    """``tool`` as the list sends it, its schemas without what nobody reads.

    A copy: the SDK keeps the original, and validates a call against the
    argument model rather than against either schema. The tool's own `title`
    is not a schema title and stays. An output schema keeps its null
    branches, since there they say what an answer may hold.
    """
    return tool.model_copy(
        update={
            "input_schema": _walk(_walk(tool.input_schema, _untitled), _collapsed),
            "output_schema": _walk(tool.output_schema, _untitled),
        }
    )


def _reaches(connection: Connection) -> bool:
    """Whether a list notification sent on ``connection``'s channel arrives.

    Only on a handshake-era connection with a channel of its own. A
    2026-07-28 connection drops one by design, since that era delivers it
    on a ``subscriptions/listen`` stream alone, and one without a channel -
    streamable HTTP with no GET stream open - drops it for want of one.
    Neither raises, so both used to be counted as told.
    """
    return connection.has_standalone_channel and not isinstance(
        connection.outbound, NotifyOnlyOutbound
    )


# How often the watcher looks at the policy file. Short enough that a change
# made in the browser feels immediate, long enough that reading a few hundred
# bytes of JSON at that rate is nothing.
POLICY_POLL_SECONDS = 2.0

# What an argument's name may look like to be repeated in a refusal.
_ARGUMENT_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")


def _undeclared(given: Iterable[str], declared: Container[str]) -> list[str]:
    """The names in ``given`` that ``declared`` lacks, sorted.

    Each is shown by its name when it looks like one and as ``?``
    otherwise: a name is what the caller typed, and a line on stderr or a
    message back is no place for an arbitrary string.
    """
    return sorted(
        key if _ARGUMENT_NAME.fullmatch(key) else "?"
        for key in given
        if key not in declared
    )


# Sent once, when a session starts, rather than with every request the way a
# tool description is. That is the whole reason there is room here for what
# holds across tools instead of inside one of them.
_INSTRUCTIONS = """\
Access to a Lexware Office account through its public API. The account owner
decides which of these tools exist, so the list is the whole of what is
permitted - a tool that is missing was withheld deliberately, not forgotten.

Identifiers are Lexware UUIDs and are never invented. To act on a document or
a contact, find it first with search_vouchers or search_contacts and use the
id from the result. search_vouchers is the only way to find a document at all,
so a question about invoices, credit notes or what is still unpaid starts
there. Monetary values are returned exactly as the API reports them, always
with their currency.

These are somebody's books, and a tool without readOnlyHint changes them for
real. Before the first such call in a session, call get_profile and name the
company you are about to write to. Most of what this API creates it cannot
remove again, so say what a call will leave behind before making it, and make
it once - there is no idempotency key, and a repeated create is a second
record rather than the same one.

Every call spends from one budget of two requests per second, shared across
all endpoints. One search with the right filter is worth several fetches, and
a list answers in pages: read the page block of a result before asking for
another one.
"""

# What a client may show beside the name, sent once in the handshake and
# never to the model: the same description, address and icons the MCP
# Registry entry carries, so a client shows what the registry shows.
# `tests/test_server.py` keeps the two in step.
DESCRIPTION = (
    "Unofficial MCP server for the Lexware Office accounting API — runs over "
    "stdio or HTTP."
)
WEBSITE = "https://github.com/benethos-hub/lexware-office-mcp"
_RAW = "https://raw.githubusercontent.com/benethos-hub/lexware-office-mcp/main/assets/brand/"
ICONS = [
    Icon(src=_RAW + "icon.svg", mime_type="image/svg+xml", sizes=["any"]),
    Icon(src=_RAW + "icon.png", mime_type="image/png", sizes=["512x512"]),
]

# Wherever the prompt exists, see `Settings.offers_setup_prompt`. Without it
# a client that lists no tool leaves the model guessing at a broken
# connection, which is what happened the first time this was tried in Claude
# Desktop.
_SETUP_HINT = f"""
The person can open the configuration interface, where the API key is set and
the tools are chosen, by picking the prompt "{SETUP_PROMPT_TITLE}" in the
client. When server_status is the only tool listed, or the one a request needs
is missing, say so and point to that prompt rather than guessing at a fault.
"""


class PolicyServer(MCPServer):
    """An ``MCPServer`` that lists only what the policy file allows.

    And ``server_status``, which it lists and calls whatever the file says:
    it reads no record, and it is what a model can ask when nothing else is
    there. See docs/concept/permissions.md section 9.2.

    The filter sits here rather than at registration so that both directions
    take effect the same way: the file is read as the list is built, so a tool
    switched on is offered from the next listing, exactly as one switched off
    stops being offered. Registering the decision instead would have frozen it
    at startup.

    A client is told when that happens, so it can ask again: the server
    announces ``tools.listChanged`` and a watcher sends
    ``notifications/tools/list_changed`` when the set of enabled tools
    actually differs. Whether a given client acts on it is the client's
    business - enforcement never relies on it, because the file is read again
    on every call.

    The downloads it offers as resources are announced the same way:
    ``resources.listChanged`` is promised beside it, and every client is
    told after a tool answered with a link to a download, and by the same
    watcher when the directory moved under another hand, since the process
    that downloaded is not always the one that lists.

    What is told is the **connection**, never the session a request arrived on:
    the SDK builds a ``ServerSession`` for each request and lets it go with the
    answer, so a set of sessions is empty by the time there is something to
    say. Measured 2026-10-16, see docs/concept/permissions.md section 9.2. A
    2026-07-28 client has no such channel and is told on the listen stream it
    opened, through the bus the SDK serves those from.
    """

    def __init__(
        self,
        *args: Any,
        policy: ToolPolicy,
        downloads: Path | None = None,
        listed_downloads: int = DEFAULT_KEPT_DOWNLOADS,
        kept_downloads: int | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._policy = policy
        # Where the download resources are read from, and how many are listed.
        # None when no directory resolves, which lists nothing and reads
        # nothing - a download says what to set when one is asked for.
        self._downloads = downloads
        self._listed_downloads = listed_downloads
        self._kept_downloads = kept_downloads
        # Held weakly: a connection that ended is gone from here with it.
        # Over streamable HTTP every client opens one, and a plain set kept
        # each until a policy change failed to reach it.
        self._connections: weakref.WeakSet[Connection] = weakref.WeakSet()
        self._watcher: asyncio.Task[None] | None = None
        self._seen: dict[str, bool] | None = None
        self._seen_downloads: tuple[str, ...] = ()
        # The download list as last told, which the watcher's first look does
        # not set: it only notes what is there. None until the first telling.
        self._told_downloads: tuple[str, ...] | None = None
        # Held from a scan of the download directory until the list it found
        # is remembered and told. A call and the watcher both scan, off the
        # event loop, and without it each could tell the same download.
        self._downloads_lock = asyncio.Lock()
        # Bound once, here, rather than per transport: `run_stdio_async` and
        # its two HTTP siblings all call this same method with no arguments,
        # and its default leaves every listChanged flag false. Announcing the
        # capability is what makes the notification mean anything - a client
        # is entitled to ignore one it was never promised. Prompts are the
        # one list that never changes.
        low = self._lowlevel_server
        low.create_initialization_options = functools.partial(  # type: ignore[method-assign]
            low.create_initialization_options,
            NotificationOptions(tools_changed=True, resources_changed=True),
        )
        # The handler the SDK would register itself, held here because it is
        # the one that can end its streams, see `end_listening`.
        self._listening = ListenHandler(self._subscriptions)
        low.add_request_handler(
            "subscriptions/listen", SubscriptionsListenRequestParams, self._listening
        )

    async def every_tool(self) -> list[Tool]:
        """Every registered tool as the list sends it, enabled or not.

        For what has to be seen before a tool is switched on, such as its
        cost on the permissions page. :meth:`list_tools` filters this.
        """
        return [published(tool) for tool in await super().list_tools()]

    async def list_tools(self) -> list[Tool]:
        # One reading of the file for the whole list. Asking `enabled` per
        # tool would open and parse it once per tool, for an answer that
        # has to be consistent anyway - a file edited halfway through would
        # otherwise produce a list that never existed.
        allowed = self._policy.as_map()
        return [
            tool
            for tool in await self.every_tool()
            if tool.name in ALWAYS_OFFERED or allowed.get(tool.name, False)
        ]

    async def call_tool(
        self, name: str, arguments: dict[str, Any], context: Any = None
    ) -> Any:
        """Call a tool, and note a call whose arguments never reached it.

        Every other outcome is noted by the wrapper each tool is registered
        with, see ``tools._base.logged``. Arguments that fail the schema are
        refused before the tool runs, so that wrapper never hears of them,
        and the SDK's own line for them is held back with the rest of its
        INFO. The line names the fields, never what was in them.

        **An argument the tool does not take is refused, not dropped.** The
        SDK builds each tool's argument model to ignore what it does not
        know, so a call with a filter that is not there ran without it and
        answered as if it had: `search_vouchers(only_open=True)` from a
        client holding a tool list older than the removal of that flag
        would have listed every paid voucher as before. Only for a tool the
        policy allows, so a withheld one still says nothing about itself.

        **A withheld tool is refused first**, before the SDK checks the
        arguments: its refusal of an invalid call names the fields the tool
        requires, which is the schema the policy keeps from the caller. The
        answer is the one the guard each tool is wrapped in gives a valid
        call.

        **``server_status`` is never asked about**, so neither a policy file
        that names it nor one that cannot be read stands in its way.
        """
        try:
            enabled = name in ALWAYS_OFFERED or self._policy.enabled(name)
        except SDKToolError:
            raise
        except Exception as exc:
            # Outside any tool, so the SDK would answer with the error's own
            # text, and an error about a file names its path.
            if self._policy.path is not None:
                logbook.policy.unreadable(self._policy.path, exc)
            raise ToolError(
                f"{name} could not be checked against the tool policy. The "
                "server's log says why."
            ) from None
        if not enabled and name in known_tools():
            refused = withheld(name)
            logbook.calls.ended(name, refused, 0, 0.0)
            # Worded as the SDK words a refusal raised inside a tool, which is
            # where the guard raises it for a valid call, so a client reads
            # the same answer whatever the arguments were.
            raise SDKToolError(f"Error executing tool {name}: {refused}") from refused
        unknown = await self._unknown_arguments(name, arguments) if enabled else []
        if unknown:
            logbook.calls.arguments_refused(name, unknown)
            raise ToolError(
                f"{name} takes no argument {', '.join(unknown)}, so nothing "
                "was sent. The tool list says which arguments it takes."
            )
        try:
            result = await super().call_tool(name, arguments, context)
        except SDKToolError as exc:
            cause = exc.__cause__
            if isinstance(cause, ArgumentError):
                fields = sorted(
                    {".".join(str(part) for part in e["loc"]) for e in cause.errors()}
                )
                logbook.calls.arguments_refused(name, fields)
            raise
        if _links_a_download(result):
            # The file is on disk and the answer names it. Telling the clients
            # is a courtesy on top, and its failure must not replace the
            # answer with an error that carries the directory's path.
            try:
                await self._downloads_changed(written=True)
            except Exception as exc:
                logbook.files.not_announced(exc)
        return result

    async def _unknown_arguments(
        self, name: str, arguments: dict[str, Any]
    ) -> list[str]:
        """The arguments of a call that the tool's schema does not name,
        as :func:`_undeclared` shows them."""
        if not arguments:
            return []
        tool = next((t for t in await super().list_tools() if t.name == name), None)
        if tool is None:
            return []
        return _undeclared(arguments, set(tool.input_schema.get("properties", {})))

    async def get_prompt(
        self, name: str, arguments: dict[str, Any] | None = None, context: Any = None
    ) -> Any:
        """Render a prompt, and refuse a request for one as the client's mistake.

        The SDK answers a name it does not know and a required argument left
        out as invalid parameters too, but repeats the name as it was sent
        and counts an empty string as given. Both are checked here first and
        answered as invalid parameters, without a log line. An empty string
        counts as left out. The name is not repeated: it is whatever the
        client sent, and the list says what there is.

        An argument the prompt does not declare is refused the same way, by
        its name and never its value, as ``_unknown_arguments`` shows one
        for a tool. Passed on, it failed inside the SDK, which logged a
        traceback holding the value and answered with an internal error.
        """
        listed = {prompt.name: prompt for prompt in await super().list_prompts()}
        prompt = listed.get(name)
        if prompt is None:
            raise MCPError(
                INVALID_PARAMS, "There is no such prompt. prompts/list names them."
            )
        given = arguments or {}
        missing = [
            argument.name
            for argument in prompt.arguments or []
            if argument.required and not given.get(argument.name)
        ]
        if missing:
            raise MCPError(
                INVALID_PARAMS,
                f"{name} needs the argument {', '.join(missing)}, so nothing "
                "was rendered.",
            )
        declared = {argument.name for argument in prompt.arguments or []}
        unknown = _undeclared(given, declared)
        if unknown:
            raise MCPError(
                INVALID_PARAMS,
                f"{name} takes no argument {', '.join(unknown)}, so nothing "
                "was rendered. prompts/list says which arguments it takes.",
            )
        return await super().get_prompt(name, arguments, context)

    @property
    def policy(self) -> ToolPolicy:
        """The file this server answers to, for listing and for every call."""
        return self._policy

    def _resources_enabled(self, allowed: Mapping[str, bool] | None = None) -> bool:
        """Whether any tool a download resource belongs to is enabled.

        ``allowed`` is a reading of the policy file the caller holds already,
        which spares the watcher a second one on every turn.
        """
        if allowed is None:
            allowed = self._policy.as_map()
        return any(allowed.get(name, False) for name in DOWNLOAD_TOOLS)

    async def list_resources(self) -> list[Resource]:
        # Read from the download directory as it is now, but offered only
        # under the same file that decides the tools: with every download
        # tool off, the files they left behind are not a way around that.
        if not self._resources_enabled():
            return []
        registered = await super().list_resources()
        # Off the event loop, as the watcher's scan of the same directory.
        listed = await asyncio.to_thread(
            resources.listed, self._downloads, self._listed_downloads
        )
        return [*registered, *listed]

    async def read_resource(self, uri: Any, context: Any = None) -> Any:
        if not self._resources_enabled():
            raise ResourceNotFoundError(f"Unknown resource: {uri}")
        if resources.name_of(str(uri)) is not None:
            # Up to a whole file, off the loop like every other look at
            # the directory, so a slow one holds up no other client.
            found = await asyncio.to_thread(resources.read, self._downloads, str(uri))
            if found is None:
                raise ResourceNotFoundError(
                    f"Unknown resource: {uri}. " + resources.gone(self._kept_downloads)
                )
            return found
        return await super().read_resource(uri, context)

    async def _handle_list_tools(self, ctx: Any, params: Any) -> Any:
        """Answer the request, and keep the connection it arrived on.

        The private hooks rather than `list_tools` and its siblings,
        because they are the only place the request context is offered:
        `_handle_list_tools` receives it and calls `list_tools()` without
        it.
        """
        self._keep(ctx)
        return await super()._handle_list_tools(ctx, params)

    async def _handle_list_resources(self, ctx: Any, params: Any) -> Any:
        """Answer the request, and keep this connection as well.

        A client that listed the downloads is one to tell when the next is
        added, whichever process adds it.
        """
        self._keep(ctx)
        return await super()._handle_list_resources(ctx, params)

    async def _handle_call_tool(self, ctx: Any, params: Any) -> Any:
        """Answer the call, and keep this connection too.

        A client may call without ever having listed: Claude Desktop runs
        a second process for its calls, seen 2026-10-16, and that one is
        told through here or not at all.
        """
        self._keep(ctx)
        return await super()._handle_call_tool(ctx, params)

    def _keep(self, ctx: Any) -> None:
        """Remember the connection behind a request, and start watching.

        The connection and not `ctx.session`: the SDK builds that session
        for the one request and lets it go with the answer, so a weak set
        of sessions was empty whenever there was something to tell -
        every notification went to zero sessions, measured 2026-10-16
        over stdio. The connection underneath is the client, and its own
        channel is where a notification outside any request goes. The
        attribute is the SDK's private one, so `tests/test_list_changed.py`
        drives a real client through the SDK and holds it to that.
        """
        self._connections.add(ctx.session._connection)
        self._start_watching()

    def _start_watching(self) -> None:
        """Begin polling, once there is somebody to tell.

        Deliberately not started at construction. Without a client there is
        nobody to notify, and a task that outlives every test in a suite that
        never connects a client is a nuisance nobody asked for.
        """
        if self._watcher is not None and not self._watcher.done():
            return
        self._seen = self._policy.as_map()
        self._watcher = asyncio.create_task(self._watch())

    async def _download_names(
        self, allowed: Mapping[str, bool] | None = None
    ) -> tuple[str, ...]:
        """The download list as the watcher remembers it: names, in order.

        Off the event loop. The scan looks at every file in the directory,
        13 ms for a thousand and 68 ms for five thousand, measured
        2026-10-16, every two seconds, and the directory may be a folder on
        a network drive. ``allowed`` is as for :meth:`_resources_enabled`.
        """
        if not self._resources_enabled(allowed):
            return ()
        return await asyncio.to_thread(
            resources.names, self._downloads, self._listed_downloads
        )

    async def _watch(self) -> None:
        """Notice a changed tool list or download list and say so.

        **The comparison is the visible set, not the file.** The
        configuration interface rewrites the whole policy file on every save,
        so watching its timestamp would announce a change on every click that
        changed nothing. The download list is compared by the names it
        would answer with, which is one scan of the directory and no stat
        beyond what the list itself takes.
        """
        async with self._downloads_lock:
            self._seen_downloads = await self._download_names(self._seen)
        while True:
            await asyncio.sleep(POLICY_POLL_SECONDS)
            # A failed turn costs that turn. Unguarded it ended the task,
            # with nobody waiting on it to hear why, and nothing was told
            # until a client happened to list again.
            try:
                await self._turn()
            except Exception as exc:
                logbook.policy.watch_failed(exc)

    async def _turn(self) -> None:
        """One look at the policy file and the download directory."""
        # One reading of the file and one scan of the directory a turn,
        # each handed on rather than taken again.
        current = self._policy.as_map()
        if current != self._seen:
            self._seen = current
            await self._announce()
        await self._downloads_changed(current)

    async def _announce(self) -> None:
        """The tool list is not what it was: tell every live connection."""
        told = await self._tell("notifications/tools/list_changed", ToolsListChanged())
        logbook.policy.list_changed(told)

    async def _downloads_changed(
        self, allowed: Mapping[str, bool] | None = None, *, written: bool = False
    ) -> None:
        """Tell every live connection, if the download list is not what it was.

        From the call that wrote a download, at once, and from the watcher
        when the directory moved under another hand: Claude Desktop sends
        its calls to a second server process, seen 2026-10-16, and the one
        answering the listing learns of a download only from the disk. The
        list seen last is refreshed here, so a download told at once is not
        told again two seconds later. The scan, the comparison and the
        telling happen under one lock, so whichever of the two looks second
        finds the list already remembered and keeps quiet. A call that
        wrote a download, ``written``, compares with the list as last told
        rather than as last seen: the watcher's first look may already have
        noted the new file without telling anyone. ``allowed`` is the policy
        the watcher has just read, as for :meth:`_download_names`.
        """
        async with self._downloads_lock:
            names = await self._download_names(allowed)
            last = self._told_downloads if written else self._seen_downloads
            if names == last:
                return
            self._seen_downloads = self._told_downloads = names
            told = await self._tell(
                "notifications/resources/list_changed", ResourcesListChanged()
            )
        logbook.files.list_changed(told)

    async def _tell(self, method: str, event: ServerEvent) -> int:
        """Tell every client, in the way its protocol era listens.

        A 2026-07-28 client opens a ``subscriptions/listen`` stream for the
        kinds it wants, and is told through the bus the SDK serves those
        streams from, which delivers to the ones that asked. A handshake-era
        client is told on its connection's own channel, the one a server
        speaks on when no request is open: stdout over stdio, the standalone
        stream over streamable HTTP. One that fails there is dropped.

        Answers how many were told on a channel. What the bus delivers it
        does not count, and a connection the notification cannot reach is
        not counted either, see :func:`_reaches`.

        Not the SDK's ``send_tool_list_changed``: that goes through
        ``Connection.notify``, which never raises, so a client that went
        away would never be dropped.
        """
        await self._subscriptions.publish(event)
        told = 0
        for connection in list(self._connections):
            if not _reaches(connection):
                continue
            try:
                await connection.outbound.notify(method, None)
            except Exception as exc:  # noqa: BLE001 - a dead client is normal
                # On stderr rather than swallowed: a client that never
                # refreshes is a thing to be able to look into, and this is
                # the only trace it would leave.
                logbook.policy.client_dropped(exc)
                self._connections.discard(connection)
            else:
                told += 1
        return told

    def end_listening(self) -> None:
        """End every open ``subscriptions/listen`` stream, with its last answer.

        For a shutdown over HTTP. Such a stream is a request that stays open
        until somebody ends it, so the process waited out the grace period
        for it and then cancelled it. Ended here, each stream sends its
        result, which tells the client that the server closed it on purpose.
        """
        self._listening.close()

    async def stop_watching(self) -> None:
        """Cancel the watcher. For tests, which run many servers in one loop.

        Nothing calls it on shutdown, and nothing has to: the watcher is a
        task of the event loop, and ``asyncio.run`` cancels every task left
        when the transport returns.
        """
        task, self._watcher = self._watcher, None
        if task is None:
            return
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def build_server(
    settings: Settings, provider: ClientProvider | None = None
) -> PolicyServer:
    """Create a server that answers to the policy file ``settings`` name.

    ``provider`` is injectable for tests. Left out, the server builds the one
    client it is allowed to have, and every tool shares it — and with it the
    one rate limiter.

    The policy belongs to the server and to nothing else. Every tool's call
    guard is bound to it, so a second server in the same process - the
    configuration interface measures costs with one - cannot change what the
    first one enforces.
    """
    policy = ToolPolicy(settings.policy_file())
    try:
        downloads: Path | None = settings.download_directory()
    except ConfigError:
        # No home and no LXO_MCP_DOWNLOAD_DIR: nothing to offer, and a
        # download says what to set when one is asked for.
        downloads = None
    server = PolicyServer(
        name="benethos-lexware-office-mcp",
        title="Unofficial Lexware Office MCP Server",
        description=DESCRIPTION,
        website_url=WEBSITE,
        icons=ICONS,
        version=__version__,
        instructions=_INSTRUCTIONS
        + (_SETUP_HINT if settings.offers_setup_prompt() else ""),
        policy=policy,
        downloads=downloads,
        listed_downloads=settings.downloads_listed(),
        kept_downloads=settings.downloads_kept(),
    )
    register_tools(server, settings, provider or ClientProvider(settings))
    register_prompts(server)
    return server


# Importing this module fills the tool registry, which the policy file, the
# presets and the configuration interface are all written against. Tools
# classify themselves as they are defined, and they are defined by being
# registered - so they are registered once here, on a server that serves
# nothing, with default settings. Default on purpose: this runs on import,
# before `--version` or `setup` has been parsed, and a bad value in somebody's
# environment must not stop either of them.
#
# The SDK configures logging whenever it builds a server, and this is the one
# built before the command line is read, so what it put on the root logger is
# taken off again, see `logbook.output.untouched_root`.
with logbook.output.untouched_root():
    _registry = MCPServer(name="registry")
register_tools(_registry, Settings(), ClientProvider(Settings()))

_inspected: PolicyServer | None = None


def __getattr__(name: str) -> Any:
    """``server.mcp``: a server as configured here, built on first use.

    For the inspect commands in CLAUDE.md, which want the tool list as this
    machine's settings and policy file produce it. Built only when asked for,
    since building it reads the environment.
    """
    if name == "mcp":
        global _inspected
        if _inspected is None:
            _inspected = build_server(load_settings())
        return _inspected
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
