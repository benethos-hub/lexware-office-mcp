"""A downloaded file as content a client can use.

Four shapes, because the same bytes are worth different things: text a model
can read, an image it can see, a PDF turned into pictures of its pages so
that it can be seen at all, and a blob only the client can do anything with.
A PDF can go as that blob too, the file itself, for a client that takes it.
``read_download`` decides *whether* a file goes into the answer and how many
pages of it, this module decides *how* it goes in.

A download that stays on disk is an answer too, built by :func:`saved`: a
line to read and a link to follow, both naming the same file. :func:`deliver`
saves one and answers with it, :func:`load_inline` reads one back for
``read_download`` - the disk and the answer together, so the tools that
offer them stay thin.
"""

from __future__ import annotations

import asyncio
import base64
from pathlib import Path
from typing import Any

from mcp.types import (
    BlobResourceContents,
    CallToolResult,
    ContentBlock,
    EmbeddedResource,
    ImageContent,
    ResourceLink,
    TextContent,
)

from ..errors import NotFoundError, ValidationError
from ..settings import Settings
from . import rendering, resources, storage

__all__ = ["deliver", "load_inline", "saved"]

# Types a model can actually read. XML is the one that matters: an XRechnung
# is an invoice in text form.
TEXT_TYPES = ("application/xml", "text/xml", "application/json")


async def deliver(
    content: bytes,
    *,
    content_type: str,
    disposition: str,
    settings: Settings,
    fallback: str,
) -> CallToolResult:
    """Save a download and hand it to the client both ways.

    The response comes apart in the tool, which holds it: what is read of it
    is the body and two headers, and nothing in ``files`` but the fetch of
    an upload speaks HTTP.
    """
    name = storage.suggested_name(disposition, fallback)
    with storage.on_disk("save the download"):
        written = await asyncio.to_thread(_save, content, name, settings)
        link = resources.link(written, content_type)
    return saved(written, link, len(content))


def _save(content: bytes, name: str, settings: Settings) -> Path:
    """Write a download to disk, then keep the directory at its bound.

    Blocking, run in a thread. The file just written is the newest, so the
    clean-up that follows never takes it.
    """
    written = storage.save(content, name, storage.directory_for(settings))
    storage.prune_for(settings)
    return written


def load_inline(
    uri: str, settings: Settings, max_pages: int, *, whole_pdf: bool = False
) -> CallToolResult:
    """Find a download, read it and build the answer. Blocking, run in a thread."""
    with storage.on_disk("read the download"):
        found = storage.resolve(
            resources.name_of(uri) or "", storage.directory_for(settings)
        )
        if found is None:
            raise NotFoundError(
                "download", uri, hint=resources.gone(settings.downloads_kept())
            )
        # Measured before it is read, as resources/read does: a file in the
        # directory may be any size, and reading it whole to refuse it is
        # the cost the ceiling is there to spare.
        size = found.stat().st_size
        if size > resources.MAX_INLINE:
            raise ValidationError(resources.too_large_to_inline(uri, size))
        payload = found.read_bytes()
    mime = storage.content_type_for(found)
    return _inline(uri, payload, mime, max_pages, whole_pdf=whole_pdf)


def saved(written: Path, link: ResourceLink, size: int) -> CallToolResult:
    """The answer to a download: where the file is, and the link to it.

    The structured half is what a model reads, the resource link is what a
    client acts on. Both name the same file, so neither has to be guessed at
    from the other.
    """
    summary = (
        f"Saved {written.name} ({size} bytes). Readable as the resource {link.uri}."
    )
    return CallToolResult(
        content=[TextContent(type="text", text=summary), link],
        structured_content={
            "path": str(written),
            "uri": link.uri,
            "mimeType": link.mime_type,
            "size": size,
        },
    )


def _inline(
    uri: str, payload: bytes, mime: str, max_pages: int, *, whole_pdf: bool
) -> CallToolResult:
    """The content block that makes this file usable, by its type.

    A PDF is rendered to pages unless ``whole_pdf`` asks for the file itself.
    """
    summary = {"uri": uri, "mimeType": mime, "size": len(payload)}

    if mime == "application/pdf":
        if whole_pdf:
            return _embedded(uri, payload, mime, summary, "file")
        return _rendered(uri, payload, summary, max_pages)

    if mime.startswith("text/") or mime in TEXT_TYPES:
        text = payload.decode("utf-8", errors="replace")
        return CallToolResult(
            content=[TextContent(type="text", text=text)],
            structured_content={**summary, "deliveredAs": "text"},
        )

    if mime.startswith("image/"):
        encoded = base64.b64encode(payload).decode("ascii")
        return CallToolResult(
            content=[ImageContent(type="image", data=encoded, mime_type=mime)],
            structured_content={**summary, "deliveredAs": "image"},
        )

    return _embedded(uri, payload, mime, summary, "binary")


def _embedded(
    uri: str, payload: bytes, mime: str, summary: dict[str, Any], delivered_as: str
) -> CallToolResult:
    """The file itself, as an embedded resource."""
    encoded = base64.b64encode(payload).decode("ascii")
    return CallToolResult(
        content=[
            EmbeddedResource(
                type="resource",
                resource=BlobResourceContents(uri=uri, mime_type=mime, blob=encoded),
            )
        ],
        structured_content={**summary, "deliveredAs": delivered_as},
    )


def _rendered(
    uri: str, payload: bytes, summary: dict[str, Any], max_pages: int | None
) -> CallToolResult:
    """A PDF as pictures of its pages."""
    try:
        pages, total = rendering.pdf_pages_as_png(payload, max_pages=max_pages)
    except rendering.RenderError as exc:
        # Its messages end in a full stop of their own.
        reason = str(exc).rstrip(".")
        raise ValidationError(
            f"{uri} could not be rendered: {reason}. It may be encrypted or "
            "damaged. The file itself is on disk either way."
        ) from exc

    if not pages:
        raise ValidationError(f"{uri} has no pages to show.")

    blocks: list[ContentBlock] = [
        TextContent(
            type="text",
            text=(
                f"{total} page{'s' if total != 1 else ''}, all rendered."
                if len(pages) == total
                else f"{total} pages, showing the first {len(pages)}."
            ),
        )
    ]
    blocks += [
        ImageContent(
            type="image",
            data=base64.b64encode(page.png).decode("ascii"),
            mime_type="image/png",
        )
        for page in pages
    ]
    return CallToolResult(
        content=blocks,
        structured_content={
            **summary,
            "deliveredAs": "pages",
            "pages": total,
            "pagesShown": len(pages),
        },
    )
