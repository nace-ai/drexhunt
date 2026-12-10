"""`drexbite`: code search on the command line.

    drexbite search "where are failed tool calls retried" [--root DIR] [--scope SUBDIR]
    drexbite index [DIR] [--clean]
    drexbite mcp [--root DIR]          an MCP server over stdio (the `mcp` extra)

System 1 is any `/systemone` endpoint (`drexbite.systemone`): `SYSTEM1_API_KEY` (or `DREX_API_KEY`), and optionally
`SYSTEM1_BASE_URL` (default the Nace console) and `SYSTEM1_MODEL` (default `drex-latest`; fallbacks after commas).
Exit codes: 0 found (or nothing found, said so), 1 System 1 did not answer, 2 a usage or setup problem.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

from drexbite import NAME, __version__

EXIT_OK, EXIT_UNANSWERED, EXIT_USAGE = 0, 1, 2
NO_KEY = (
    f"{NAME}: System 1 needs a key: set SYSTEM1_API_KEY (or DREX_API_KEY) for SYSTEM1_BASE_URL "
    "(default https://console.nace.ai/v1)"
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=NAME, description="Search a repository with System 1.")
    parser.add_argument("--version", action="version", version=f"{NAME} {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    what = "where in a repository a question's subject is defined or would be changed"
    search = commands.add_parser("search", help=what, description=f"Find {what}, ranked.")
    search.add_argument("question")
    search.add_argument("--root", type=Path, default=Path.cwd(), help="The repository searched (default: cwd).")
    search.add_argument("--scope", help="Only under this folder or file, relative to the root.")
    index = commands.add_parser("index", help="build or refresh a repository's index", description="Build or refresh.")
    index.add_argument("path", nargs="?", type=Path, default=Path.cwd())
    index.add_argument("--clean", action="store_true", help="Delete the index first and build from nothing.")
    mcp = commands.add_parser("mcp", help=f"serve the {NAME} tool over MCP (stdio)")
    mcp.add_argument("--root", type=Path, default=Path.cwd(), help="The repository searched (default: cwd).")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    from drexbite.locate.index import TooManyFiles

    if args.command == "index":
        from drexbite.standalone import fresh_index

        root = args.path.resolve()
        if not root.is_dir():
            print(f"{NAME}: {args.path} is not a directory", file=sys.stderr)
            return EXIT_USAGE
        try:
            built = fresh_index(root, clean=args.clean)
        except TooManyFiles as e:
            print(f"{NAME}: {e}; index a subfolder, or git-ignore what is not worth searching", file=sys.stderr)
            return EXIT_USAGE
        chunks = sum(len(f.chunks) for f in built.files.values())
        print(f"{len(built.files)} files, {chunks} chunks, {len(built.leaves)} groups -> {built.home}")
        return EXIT_OK
    if not (os.environ.get("SYSTEM1_API_KEY") or os.environ.get("DREX_API_KEY")):
        print(NO_KEY, file=sys.stderr)
        return EXIT_USAGE
    root = args.root.resolve()
    if not root.is_dir():
        print(f"{NAME}: {args.root} is not a directory", file=sys.stderr)
        return EXIT_USAGE
    if args.command == "mcp":
        from drexbite.mcp import serve

        return serve(root)
    return asyncio.run(_search(args.question, root, args.scope))


async def _search(question: str, root: Path, scope: str | None) -> int:
    from drexbite.locate.index import TooManyFiles
    from drexbite.standalone import search_code
    from drexbite.systemone import SystemOne, Unavailable

    decider = SystemOne.from_env()
    try:
        found = await search_code(question, root, decider, scope=scope)
    except Unavailable as e:
        print(f"{NAME}: {e}", file=sys.stderr)
        return EXIT_UNANSWERED
    except TooManyFiles as e:
        print(f"{NAME}: {e}; give a --scope with fewer files, or git-ignore what is not worth searching",
              file=sys.stderr)  # fmt: skip
        return EXIT_USAGE
    finally:
        await decider.aclose()
    print(found)
    print(f"({decider.usage.asks} asks, ${decider.usage.cost_usd:.4f})", file=sys.stderr)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
