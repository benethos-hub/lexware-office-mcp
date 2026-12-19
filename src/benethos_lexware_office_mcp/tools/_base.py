"""What the tool modules share, and how each tool is registered.

- the parameter aliases more than one tool module uses
- ``titled``, the name a person reads for a tool, and ``register_tool``,
  which tidies a docstring into a description, derives the MCP hints from a
  tool's classification, passes the title on and wraps the tool
- ``as_result``, which answers a record as text and structured content
- ``logged``, the one line written per call
- ``require_version`` and ``require_finalize_confirmed``, the checks a
  writing tool runs before it reaches the API

Its own module rather than ``tools/__init__``, because the package init
imports every tool module and those modules need this one — importing it
from the init would close the circle.
"""

from __future__ import annotations

import functools
import inspect
import re
import time
from collections.abc import Awaitable, Callable
from typing import Annotated, Any, NamedTuple, TypeVar, get_origin, get_type_hints

import pydantic_core
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import Field

from .. import logbook
from ..errors import ConflictError, ToolError, ValidationError
from ..policy import ToolPolicy, guarded, known_tools
from ..records.types import DocumentTypeSpelling
from ..settings import MAX_PAGE_SIZE

__all__ = [
    "DocumentIdField",
    "DocumentTypeField",
    "FinalizeConfirm",
    "PageNumber",
    "PageSize",
    "UploadSource",
    "VersionField",
    "as_result",
    "policy_of",
    "register_tool",
    "require_finalize_confirmed",
    "require_version",
    "tidy",
    "titled",
]

F = TypeVar("F", bound=Callable[..., Any])

# Every list tool takes the same two parameters, and every parameter
# description is sent to the model on every request. Declaring them once keeps
# the wording identical across tools and pays for it once.
PageNumber = Annotated[
    int,
    Field(
        description=(
            "Zero-based page number. Read the `page` block of the previous "
            "result before asking for another one, rather than paging blindly."
        ),
        ge=0,
    ),
]

PageSize = Annotated[
    int,
    Field(
        description=(
            "Rows per page. A larger page costs the same single API call but "
            "more of the answer's token budget, so raise it only when the "
            "whole list is genuinely needed."
        ),
        ge=1,
        le=MAX_PAGE_SIZE,
    ),
]

# The sales document tools and `download_document` address the same seven
# documents, so they share these two as well, for the same reason.
DocumentTypeField = Annotated[
    DocumentTypeSpelling,
    Field(
        description=(
            "Which kind of document this is. Take it from the `voucherType` "
            "search_vouchers reported, where a sales invoice is 'invoice'. "
            "Either spelling works, 'creditnote' or 'credit-note'."
        )
    ),
]

DocumentIdField = Annotated[
    str,
    Field(description="The document's Lexware id, as returned by search_vouchers."),
]


# Two tools answer without reaching the API at all: `get_deeplink` builds a
# URL out of ids the caller already holds, and `read_download` reads a file
# this server put on disk earlier. Everything else talks to Lexware, and the
# two upload tools may fetch from another server first - open world twice.
_CLOSED_WORLD = frozenset({"get_deeplink", "read_download"})

# What a person reads for each tool in a client's list, stated beside
# `@classify` where the tool is defined.
_TITLES: dict[str, str] = {}


def titled(title: str) -> Callable[[F], F]:
    """Give a tool the name a person reads in a client's tool list.

    The tool's own ``title``, the field the protocol keeps for display. The
    function comes back unchanged.
    """

    def decorate(func: F) -> F:
        _TITLES[func.__name__] = title
        return func

    return decorate


def _annotations(name: str) -> ToolAnnotations | None:
    """The MCP hints for one tool, derived from what `classify` recorded.

    Derived rather than declared per tool, so a tool cannot end up saying one
    thing to the policy file and another to the client. The protocol calls
    these hints and warns that a client must not trust them from an untrusted
    server, which is why nothing here enforces anything: the policy file
    decides what may be called, see :mod:`..policy`.
    """
    meta = known_tools().get(name)
    if meta is None:  # pragma: no cover - every tool is classified
        return None
    # `open_world_hint` is only stated where it is *not* what the protocol
    # already assumes, which saves it being repeated on two dozen tools. The
    # three hints below are stated either way: a client that skips a default
    # would then read "deletes things" as nothing at all, and this list is sent
    # often enough that the difference was worth measuring - see
    # docs/concept/tools.md section 8.
    if meta.access == "read":
        return ToolAnnotations(
            read_only_hint=True,
            open_world_hint=False if name in _CLOSED_WORLD else None,
        )
    return ToolAnnotations(
        read_only_hint=False,
        # A create only adds. An update replaces the record, because this API
        # has no patch, and a delete removes it - both destroy what was there.
        destructive_hint=meta.effect != "create",
        # A second create makes a second record: the API offers no
        # idempotency key, measured 2026-08-21, see docs/ROADMAP.md section 16. A
        # repeat of an update or a delete leaves the books as they already
        # are - the update spends a version it no longer has and is refused,
        # the delete finds nothing left to remove.
        idempotent_hint=meta.effect != "create",
    )


# The parameters several write tools share, declared once so that their
# wording cannot drift apart - the version field had already said "it" in one
# tool and "the record" in the other two.
VersionField = Annotated[
    int,
    Field(
        description=(
            "The `version` from the record as you last read it. If the record "
            "has changed since, the update is refused instead of overwriting "
            "that change."
        ),
        ge=0,
    ),
]

FinalizeConfirm = Annotated[
    bool,
    Field(description="Required only for finalize. Ignored otherwise."),
]

UploadSource = Annotated[
    str,
    Field(
        description=(
            "The file: a full path on this machine, or a URL to fetch it from. "
            "A URL works only for addresses the account owner allowed."
        )
    ),
]


def require_finalize_confirmed(
    finalize: bool, confirm: bool, *, does: str, asked: str, otherwise: str
) -> None:
    """Refuse ``finalize`` without ``confirm``, before anything is read.

    ``does`` says what finalizing does, ``asked`` what the user has to have
    asked for, and ``otherwise`` what the call does without it - three
    clauses, because the rule is one and the record it applies to is not.
    """
    if finalize and not confirm:
        raise ValidationError(
            f"finalize {does} and the API cannot take it back. Use it only "
            f"when the user asked to {asked}, and pass confirm=true as well. "
            f"Leaving finalize unset {otherwise}."
        )


def require_version(
    current: dict[str, Any], version: int, *, noun: str, reader: str
) -> None:
    """Refuse an update written against a version the record has moved past.

    Every update reads the record first and merges into it, so the version
    the caller quotes is checked here, before anything is sent. The API
    would refuse it too, but its wording for this is ``version:
    invalid_value`` behind a 406, and a caller told to read the record again
    with the tool that reads it can act on that.
    """
    found = current.get("version")
    if found == version:
        return
    raise ConflictError(
        f"This {noun} is at version {found}, but the update was written "
        f"against version {version}. Somebody changed it in between. Read it "
        f"again with {reader}, check whether your change still applies, then "
        "retry."
    )


def register_tool(server: MCPServer, func: Callable[..., Awaitable[Any]]) -> None:
    """Register one tool, with its description tidied first.

    Every tool is registered, whatever the policy says. What the policy
    decides is what gets **listed**, in :class:`~..server.PolicyServer`, and
    what may be **called**, in the :func:`~..policy.guarded` wrapper put
    around the function here - with the policy of *this* server, which a
    server without one does not have, and then nothing may be called.
    Deciding more here would freeze the answer at startup: a tool enabled
    afterwards was never registered, and no amount of re-reading the file
    would bring it back.

    The docstring becomes the description the model reads, and descriptions
    are sent on **every** request. Python keeps the source indentation on
    every line after the first, so registering a docstring as written pays for
    that whitespace forever. The docstring is tidied first, see :func:`tidy`.
    """
    tidy(func)
    title = _TITLES.get(func.__name__)
    if title is None:
        raise TypeError(f"{func.__name__} has no title, give it @titled")
    tool = logged(guarded(func, policy_of(server)))
    record = _returns_record(func)
    server.tool(
        title=title,
        annotations=_annotations(func.__name__),
        structured_output=False if record else None,
    )(as_result(tool) if record else tool)


def policy_of(server: MCPServer) -> ToolPolicy:
    """The policy ``server`` carries, or one without a file, which enables nothing.

    A ``PolicyServer`` carries the one its settings name. A plain
    ``MCPServer`` a test builds carries none.
    """
    policy = getattr(server, "policy", None)
    return policy if isinstance(policy, ToolPolicy) else ToolPolicy()


def tidy(func: Callable[..., Any]) -> None:
    """Make ``func``'s docstring, which is sent, read as the model reads it.

    The source indentation goes, and so do the line breaks the source wraps
    at: a paragraph reaches the client as one line, so a sentence is not cut
    in two. A blank line still separates paragraphs, and a line starting with
    ``- `` still starts an item of its own.
    """
    if func.__doc__:
        func.__doc__ = unwrap(inspect.cleandoc(func.__doc__))


def unwrap(text: str) -> str:
    """``text`` with each paragraph and each ``- `` item joined onto one line."""
    paragraphs = []
    for paragraph in re.split(r"\n\s*\n", text):
        lines: list[str] = []
        for line in paragraph.splitlines():
            line = line.strip()
            if lines and not line.startswith("- "):
                lines[-1] = f"{lines[-1]} {line}"
            else:
                lines.append(line)
        paragraphs.append("\n".join(lines))
    return "\n\n".join(paragraphs)


def _returns_record(func: Callable[..., Any]) -> bool:
    """Whether the tool answers with a plain ``dict``, as all but the file tools do."""
    return get_origin(get_type_hints(func, include_extras=True).get("return")) is dict


def as_result(func: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
    """``func``, its record answered as the SDK would answer it, minus one schema.

    Left to itself, the SDK reads ``-> dict[str, Any]`` as a structured tool
    and publishes an output schema for it: ``{"type": "object",
    "additionalProperties": true}`` with a generated title, seventy-odd
    characters that say nothing and are sent with every request, see
    docs/concept/tools.md section 8. The result it builds from the record is
    kept exactly, the JSON text for a client that reads content and the record
    itself as the structured half, by making it here with the same serializer,
    and the tool is registered as unstructured so no schema is published. The
    file tools build their own result and declare a schema worth sending.
    """

    @functools.wraps(func)
    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        record = await func(*args, **kwargs)
        text = pydantic_core.to_json(record, fallback=str).decode()
        return CallToolResult(
            content=[TextContent(type="text", text=text)], structured_content=record
        )

    return wrapper


def logged(func: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
    """``func``, writing one line on stderr for every call.

    Outside the policy guard, so a call the policy refuses is a line too. The
    line is given the tool's name, the time it took, how many API calls it
    made, and from the result the id, version, rows or size of what it read
    or wrote - see :func:`_outcome` - and never an argument's value or the
    answer itself. One of this server's errors is noted and passed on.
    Anything else passes untouched, and the SDK writes it as an error with
    its traceback.
    """
    name = func.__name__

    @functools.wraps(func)
    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        started = time.perf_counter()
        with logbook.tally.counting() as tally:
            try:
                result = await func(*args, **kwargs)
            except ToolError as exc:
                logbook.calls.ended(
                    name, exc, tally.calls, logbook.tally.ms_since(started)
                )
                raise
        _report(name, result, kwargs, tally.calls, logbook.tally.ms_since(started))
        return result

    return wrapper


class _Outcome(NamedTuple):
    """What a line may say about a result, and nothing more."""

    record_id: str = ""
    version: int | None = None
    voucher: str = ""
    rows: int | None = None
    size: int | None = None


def _report(
    name: str, result: Any, kwargs: dict[str, Any], calls: int, ms: float
) -> None:
    """The line for a call that returned, by what the tool is."""
    meta = known_tools().get(name)
    out = _outcome(result, kwargs)
    if meta is None or meta.access == "read":
        logbook.calls.read(name, out.record_id, out.rows, out.size, calls, ms)
    elif meta.effect == "delete":
        logbook.calls.removed(name, out.record_id, calls, ms)
    else:
        finalized = kwargs.get("finalize") is True
        logbook.calls.wrote(
            name, out.record_id, out.version, out.voucher, finalized, calls, ms
        )


def _outcome(result: Any, kwargs: dict[str, Any]) -> _Outcome:
    """The id, version, voucher, rows or size of what a tool returned.

    A list is a count of its rows. Anything else is the record's own id
    where the result carries one - an update, a creation, a record read -
    and ``deleted`` for a delete. A download carries none, so its id is the
    one it was asked for: an argument, but a line shows only a UUID, see
    ``logbook``.
    """
    payload = (
        result.structured_content if isinstance(result, CallToolResult) else result
    )
    if not isinstance(payload, dict):
        return _Outcome()
    if "page" in payload:
        lists = [value for value in payload.values() if isinstance(value, list)]
        return _Outcome(rows=len(lists[0]) if lists else 0)
    found = payload.get("id") or payload.get("deleted")
    if found is None:
        asked = [value for key, value in kwargs.items() if key.endswith("_id")]
        found = next((value for value in asked if value), "")
    version = payload.get("version")
    size = payload.get("size")
    return _Outcome(
        record_id=str(found),
        version=version if isinstance(version, int) else None,
        voucher=str(payload.get("voucherId") or ""),
        size=size if isinstance(size, int) else None,
    )
