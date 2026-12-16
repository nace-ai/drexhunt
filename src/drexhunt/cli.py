"""`drexhunt`: code search on the command line.

    drexhunt search "where are failed tool calls retried" [--root DIR] [--scope SUBDIR] [--jsonl]
    drexhunt files [DIR] [--scope SUBDIR] [--list]   what a search can send; no key, no request
    drexhunt index [DIR] [--clean]
    drexhunt mcp [--root DIR]          an MCP server over stdio (the `mcp` extra)
    drexhunt skill [--agent NAME] [--global] [--yes]   the agent skill, into Claude Code, Codex, pi and others

System 1 is any `/systemone` endpoint (`drexhunt.systemone`): `SYSTEM1_API_KEY` (or `DREX_API_KEY`), and optionally
`SYSTEM1_BASE_URL` (default the Nace console) and `SYSTEM1_MODEL` (default `drex-latest`; fallbacks after commas).
Exit codes: 0 found (or nothing found, said so); 1 System 1 did not answer some asks (the ranking printed says it is
incomplete) or any; 2 a usage or setup problem. A walk that stopped at its budgets is complete: it exits 0.

With `--jsonl`, stdout is one JSON object a line, for a harness that draws the search: `{"type": "index"}` while the
index builds, `{"type": "trace"}` as the walk goes (`locate/trace.py`), then `{"type": "result"}` with the text an
agent reads, or `{"type": "error"}`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from drexhunt import NAME, __version__

EXIT_OK, EXIT_UNANSWERED, EXIT_USAGE = 0, 1, 2
NO_KEY = (
    f"{NAME}: System 1 needs a key: set SYSTEM1_API_KEY (or DREX_API_KEY) for SYSTEM1_BASE_URL "
    "(default https://console.nace.ai/v1)"
)
# Codex sets it when its sandbox has no network; a search would retry the endpoint for minutes and then fail.
NO_NETWORK = (
    f"{NAME}: a search asks System 1 over the network, and this Codex sandbox has none "
    "(CODEX_SANDBOX_NETWORK_DISABLED=1). Run the command outside the sandbox (ask for escalated permissions), "
    "or set `network_access = true` under `[sandbox_workspace_write]` in ~/.codex/config.toml"
)
#: `drexhunt skill` installs the skill this package ships (`skills/`, in the wheel as `drexhunt/skills`) with the
#: skills CLI (vercel-labs/skills), pinned, its npm lifecycle scripts off: it knows where each agent keeps its skills.
#: The skill is copied, not linked, so it outlives an upgrade or removal of the package.
SKILLS_CLI = "skills@1.10.1"
#: Agents the skills CLI does not know: where each reads skills in a project, and for the user; the skill is copied.
OWN_FOLDERS: dict[str, tuple[str, Callable[[], Path]]] = {
    "freehand": (".agents/skills", lambda: Path.home() / ".freehand" / "skills"),
    "prime-agent": (
        ".prime/agent/skills",
        lambda: Path(os.environ.get("PRIME_AGENT_CODING_AGENT_DIR") or Path.home() / ".prime" / "agent") / "skills",
    ),
}
#: Index progress lines in `--jsonl`: about this many a build.
INDEX_EVENTS = 50


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=NAME, description="Search a repository with System 1.")
    parser.add_argument("--version", action="version", version=f"{NAME} {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    what = "where in a repository a question's subject is defined or would be changed"
    search = commands.add_parser("search", help=what, description=f"Find {what}, ranked.")
    search.add_argument("question")
    search.add_argument("--root", type=Path, default=Path.cwd(), help="The repository searched (default: cwd).")
    search.add_argument(
        "--scope",
        help="Only under this folder or file, relative to the root (a repository below it is searched on its own).",
    )
    search.add_argument("--jsonl", action="store_true", help="JSON lines on stdout: the walk as it goes, the result.")
    files = commands.add_parser(
        "files",
        help="what a search can send: the files indexed and what is left out (no key, no request)",
        description="Count the files a search can judge and the paths each filter leaves out. Sends nothing.",
    )
    files.add_argument("path", nargs="?", type=Path, default=Path.cwd())
    files.add_argument("--scope", help="Only under this folder, relative to the root.")
    files.add_argument("--list", action="store_true", help="List every file indexed.")
    index = commands.add_parser("index", help="build or refresh a repository's index", description="Build or refresh.")
    index.add_argument("path", nargs="?", type=Path, default=Path.cwd())
    index.add_argument("--clean", action="store_true", help="Delete the index first and build from nothing.")
    mcp = commands.add_parser("mcp", help=f"serve the {NAME} tool over MCP (stdio)")
    mcp.add_argument("--root", type=Path, default=Path.cwd(), help="The repository searched (default: cwd).")
    skill = commands.add_parser(
        "skill",
        help="install the agent skill (Claude Code, Codex, pi, OpenCode, Cursor, ...)",
        description=f"Install the {NAME} skill with the skills CLI ({SKILLS_CLI}, through npx; Node.js 22.20+).",
    )
    skill.add_argument(
        "--agent",
        action="append",
        default=[],
        help="Only this agent (repeatable), e.g. claude-code; freehand and prime-agent get a copy.",
    )
    skill.add_argument("--global", dest="everywhere", action="store_true", help="For the user, not this project.")
    skill.add_argument("--yes", action="store_true", help="Ask nothing.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    from drexhunt.locate.index import TooManyFiles

    if args.command == "skill":
        return _skill(args.agent, args.everywhere, args.yes)
    if args.command in ("index", "files"):
        root = args.path.resolve()
        if not root.is_dir():
            print(f"{NAME}: {args.path} is not a directory", file=sys.stderr)
            return EXIT_USAGE
        if args.command == "files":
            from drexhunt.standalone import files_text

            if args.scope and not (root / args.scope).is_dir():
                print(f"{NAME}: {args.scope} is not a folder under {root}", file=sys.stderr)
                return EXIT_USAGE
            print(files_text(root, args.scope, listed=args.list))
            return EXIT_OK
        from drexhunt.standalone import fresh_index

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
        from drexhunt.mcp import serve

        return serve(root)
    if os.environ.get("CODEX_SANDBOX_NETWORK_DISABLED") == "1":
        print(NO_NETWORK, file=sys.stderr)
        return EXIT_USAGE
    return asyncio.run(_search(args.question, root, args.scope, args.jsonl))


async def _search(question: str, root: Path, scope: str | None, jsonl: bool) -> int:
    from drexhunt.locate.index import TooManyFiles
    from drexhunt.standalone import search_code
    from drexhunt.systemone import SystemOne, Unavailable

    emit = _emitter() if jsonl else None
    decider = SystemOne.from_env()
    try:
        found = await search_code(
            question,
            root,
            decider,
            scope=scope,
            trace=(lambda t: emit({"type": "trace", **t.model_dump(mode="json")})) if emit else None,
            progress=_index_events(emit) if emit else None,
        )
    except Unavailable as e:
        return _failed(emit, f"{NAME}: {e}", EXIT_UNANSWERED)
    except TooManyFiles as e:
        return _failed(emit, f"{NAME}: {e}; search a subfolder as --root, or git-ignore what is not worth searching",
                       EXIT_USAGE)  # fmt: skip
    except (PermissionError, sqlite3.OperationalError) as e:
        # A read-only sandbox (Codex's `read-only`): the index in `.intern/` is refreshed on every search.
        return _failed(emit, f"{NAME}: cannot write the index in .intern/ ({e}); allow writes to the repository",
                       EXIT_USAGE)  # fmt: skip
    finally:
        await decider.aclose()
    usage = decider.usage
    code = EXIT_UNANSWERED if usage.failed else EXIT_OK
    if emit:
        emit({"type": "result", "text": found, "exit": code, **usage.model_dump()})
    else:
        print(found)
    failures = f"; failed requests: {kinds(usage.errors)}" if usage.errors else ""
    print(f"({usage.asks} asks, ${usage.cost_usd:.4f}{failures})", file=sys.stderr)
    return code


def kinds(counts: dict[str, int]) -> str:
    """`2 timeout, 1 HTTP 503`: the commonest first."""
    return ", ".join(f"{n} {kind}" for kind, n in sorted(counts.items(), key=lambda x: (-x[1], x[0])))


def _emitter() -> Callable[[dict[str, Any]], None]:
    def emit(event: dict[str, Any]) -> None:
        print(json.dumps(event), flush=True)

    return emit


def _index_events(emit: Callable[[dict[str, Any]], None]) -> Callable[[int, int], None]:
    def progress(done: int, total: int) -> None:
        if done == total or done % max(1, total // INDEX_EVENTS) == 0:
            emit({"type": "index", "done": done, "total": total})

    return progress


def _failed(emit: Callable[[dict[str, Any]], None] | None, message: str, code: int) -> int:
    if emit:
        emit({"type": "error", "text": message, "exit": code})
    print(message, file=sys.stderr)
    return code


def skills_dir() -> Path:
    """The folder holding the skill: in the installed package, or the checkout's `skills/` in a development install."""
    here = Path(__file__).resolve().parent
    return next(d for d in (here / "skills", here.parents[1] / "skills") if (d / NAME / "SKILL.md").is_file())


def _skill(agents: list[str], everywhere: bool, yes: bool) -> int:
    source = skills_dir()
    own = [a for a in agents if a in OWN_FOLDERS]
    for agent in own:
        project, user = OWN_FOLDERS[agent]
        dest = (user() if everywhere else Path.cwd() / project) / NAME
        shutil.copytree(source / NAME, dest, dirs_exist_ok=True)
        print(f"{NAME}: the skill is in {dest}, for {agent}")
    agents = [a for a in agents if a not in OWN_FOLDERS]
    if own and not agents:
        return 0
    npx = shutil.which("npx")
    if npx is None:
        print(
            f"{NAME}: installing the skill needs npx (Node.js 22.20 or newer). Without it, copy {source / NAME} into "
            "your agent's skills folder (.claude/skills/ for Claude Code, .agents/skills/ for Codex and pi).",
            file=sys.stderr,
        )
        return EXIT_USAGE
    command = [npx, "--yes", "--ignore-scripts", SKILLS_CLI, "add", str(source), "--skill", NAME, "--copy"]
    for agent in agents:
        command += ["--agent", agent]
    if everywhere:
        command.append("--global")
    if yes:
        command.append("--yes")
    try:
        return subprocess.run(command, check=False).returncode
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
