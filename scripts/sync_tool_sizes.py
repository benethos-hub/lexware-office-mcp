"""Write the table of what every tool costs into docs/TOOL-SIZES.md.

Run it after a change to a docstring, a parameter or a schema, and commit the
result with the change:

    uv run python scripts/sync_tool_sizes.py

Every tool is measured, whatever the policy file of this machine switches on,
since a tool's cost has to be seen before it is switched on. Nothing is read
from the settings or the policy file of the person running it, and no key or
network is needed. `tests/test_tool_sizes.py` fails while the table is stale.

A size is counted as `tools/list` sends it: compact JSON, aliases applied,
empty fields dropped, as docs/concept/tools.md section 8 counts. Tokens are
the estimate the configuration interface shows beside each checkbox, not a
count.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from benethos_lexware_office_mcp.configui.cost import estimate_tokens
from benethos_lexware_office_mcp.policy import preset
from benethos_lexware_office_mcp.server import build_server
from benethos_lexware_office_mcp.settings import Settings
from benethos_lexware_office_mcp.tools import ALWAYS_OFFERED

DOCUMENT = Path(__file__).resolve().parent.parent / "docs" / "TOOL-SIZES.md"
START = "<!-- tool-sizes:start -->"
END = "<!-- tool-sizes:end -->"


def _size(item: Any) -> int:
    """Characters of ``item`` as the list sends it."""
    return len(
        json.dumps(
            item.model_dump(exclude_none=True, by_alias=True),
            separators=(",", ":"),
            default=str,
        )
    )


def _argument_prose(schema: Any) -> int:
    """Characters of every ``description`` inside a schema, at any depth.

    A parameter that is itself called ``description`` is a mapping under
    ``properties``, not text, so it is walked rather than counted.
    """
    if isinstance(schema, dict):
        return sum(
            len(value)
            if key == "description" and isinstance(value, str)
            else _argument_prose(value)
            for key, value in schema.items()
        )
    if isinstance(schema, list):
        return sum(_argument_prose(value) for value in schema)
    return 0


async def _measure() -> tuple[list[Any], list[Any]]:
    server = build_server(Settings())
    return await server.every_tool(), await server.list_prompts()


def _row(*cells: str) -> str:
    return "| " + " | ".join(cells) + " |"


def _number(value: int) -> str:
    return f"{value:,}"


def render() -> str:
    """The block between the markers, markers included."""
    tools, prompts = asyncio.run(_measure())
    lines = [
        START,
        "",
        _row(
            "Tool",
            "Description",
            "Argument descriptions",
            "Definition",
            "Tokens, estimated",
        ),
        _row("---", "---:", "---:", "---:", "---:"),
    ]
    totals = [0, 0, 0]
    for tool in tools:
        figures = [
            len(tool.description or ""),
            _argument_prose(tool.input_schema),
            _size(tool),
        ]
        totals = [total + figure for total, figure in zip(totals, figures, strict=True)]
        lines.append(
            _row(
                f"`{tool.name}`",
                *(_number(figure) for figure in figures),
                _number(estimate_tokens(figures[2])),
            )
        )
    lines.append(
        _row(
            f"**All {len(tools)} tools**",
            *(f"**{_number(total)}**" for total in totals),
            f"**{_number(estimate_tokens(totals[2]))}**",
        )
    )
    read_only = preset("read-only")
    offered = [t for t in tools if t.name in ALWAYS_OFFERED or read_only.get(t.name)]
    read_only_size = sum(_size(tool) for tool in offered)
    prompt_size = sum(_size(prompt) for prompt in prompts)
    lines += [
        "",
        f"The `read-only` preset sends {len(offered)} tools, `server_status` "
        f"included: {_number(read_only_size)} characters, about "
        f"{_number(estimate_tokens(read_only_size))} tokens.",
        "",
        f"The {len(prompts)} prompts come to {_number(prompt_size)} characters "
        f"in `prompts/list`, about {_number(estimate_tokens(prompt_size))} "
        "tokens, offered whatever the policy file says.",
        "",
        END,
    ]
    return "\n".join(lines)


def sync(text: str) -> str:
    """``text`` with the block between the markers written anew."""
    for marker in (START, END):
        if text.count(marker) != 1:
            raise ValueError(f"{DOCUMENT.name} needs the line {marker} exactly once")
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    return head + render() + tail


def main() -> int:
    text = DOCUMENT.read_text(encoding="utf-8")
    try:
        updated = sync(text)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    if updated == text:
        print(f"{DOCUMENT.name} is current", file=sys.stderr)
        return 0
    DOCUMENT.write_text(updated, encoding="utf-8", newline="\n")
    print(f"{DOCUMENT.name} written", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
