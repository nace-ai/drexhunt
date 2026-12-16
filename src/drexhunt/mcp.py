"""drexhunt as an MCP server over stdio (`drexhunt mcp`, the `mcp` extra): the `drexhunt` tool over one repository, for
any agent that speaks MCP (Claude Code, Codex, Cursor, pi). System 1 as the command line takes it
(`drexhunt.systemone`). Each call brings the repository's index up to date first, so an edit the agent made is
searched; one client is kept for the server's life, so a repeated ask is answered from its cache.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from pydantic import Field

from drexhunt import NAME

if TYPE_CHECKING:
    from mcp.server.fastmcp import FastMCP

DESCRIPTION = (
    "Find the places in this repository where a question's subject is defined, done or would be changed (symbols, "
    "sections, config keys), ranked, each with the read call that opens it. The decision model judges the code, so the "
    "question's words need not be in it. Use it to find code before you browse or grep; grep is for an exact name. "
    "Read the places it returns before searching again. A result that ends with 'Incomplete:' had asks System 1 did "
    "not answer: what it did not judge is unknown, not absent."
)
Scope = Annotated[str | None, Field(description="Only under this folder or file, relative to the repository.")]


def server(root: Path) -> FastMCP:
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations

    from drexhunt.standalone import search_code
    from drexhunt.systemone import SystemOne

    app = FastMCP(NAME, instructions=DESCRIPTION)  # what a client that defers tools, as Codex does, shows of them
    decider = SystemOne.from_env()

    # Read-only to the agent's work, as clients such as Codex ask before calling a tool that may change it: a search
    # only writes its own index.
    @app.tool(name=NAME, description=DESCRIPTION, annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
    async def drexhunt(question: str, scope: Scope = None) -> str:
        return await search_code(question, root, decider, scope=scope, quiet=True)

    return app


def serve(root: Path) -> int:
    import logging

    logging.getLogger("httpx").setLevel(logging.WARNING)  # a line per System 1 request would flood the client's log
    try:
        app = server(root)
    except ImportError:
        import sys

        print(f"{NAME}: the MCP server needs the mcp extra: {NAME}[mcp]", file=sys.stderr)
        return 2
    app.run("stdio")
    return 0
