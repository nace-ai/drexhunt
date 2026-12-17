"""drexhunt in Hermes Agent: a `drexhunt` tool that runs `drexhunt search` in the session's workspace, and the tool's
guidelines on the session's first turn, as pi puts them in its system prompt. Hermes lists skills, and defers MCP
tools, so without both its model searches with its own tools. The search is the Python command, installed apart
(README: "Take your agent hunting"); this folder is all Hermes installs, so the tool's text is a copy of
`shared/tool.ts`, which `tests/test_hermes.py` holds it to.

    hermes plugins install nace-ai/drexhunt/hermes --enable
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

INSTALL = 'uv tool install "drexhunt[mcp]"'
DESCRIPTION = (
    "Find where in the repository a question's subject is defined, done, or would be changed, asked in words: "
    "System 1 walks the repository as a tree of cards and returns a few ranked places, each with the read call "
    "that opens it. The question's words need not appear in the code. Not for an exact symbol, string or "
    "filename: use grep for those."
)
GUIDELINES = (
    "Use drexhunt to start code discovery (where something happens, or where a change would go) before grep, broad "
    "file reads or git history; use grep instead of drexhunt for an exact symbol, string or filename.",
    "After drexhunt returns, read its places with the read calls it gives before searching again; do not rerun "
    "drexhunt with a reworded question the places already answer.",
    "When a drexhunt result ends with 'Incomplete:', treat what it did not judge as unknown, check with grep or read "
    "where it matters, and say so when you report it.",
)
QUESTION = "What to find, as a question in words: 'Where are failed tool calls retried?'"
SCOPE = (
    "Only under this folder or file, relative to the working directory (a repository below it is searched on its own)."
)
SCHEMA = {
    "name": "drexhunt",
    "description": DESCRIPTION,
    "parameters": {
        "type": "object",
        "properties": {
            "question": {"type": "string", "description": QUESTION},
            "scope": {"type": "string", "description": SCOPE},
        },
        "required": ["question"],
    },
}
#: Stderr kept for an error message: the last of it.
STDERR_CHARS = 4000
#: The command's settings (`drexhunt.systemone`), passed from the active Hermes profile.
SETTINGS = ("SYSTEM1_API_KEY", "DREX_API_KEY", "NACE_API_KEY", "SYSTEM1_BASE_URL", "SYSTEM1_MODEL")
#: Hermes's own Python path, which would load Hermes's packages into the command's Python.
HERMES_PYTHON = ("PYTHONPATH", "PYTHONHOME")


def secret(name: str) -> str | None:
    """A setting from the active Hermes profile. Hermes's gateway can serve several profiles from one process, so a
    key is read through Hermes, never straight from the environment, which could hold another profile's."""
    try:
        from agent.secret_scope import get_secret  # pyright: ignore[reportMissingImports]
    except ImportError:  # a Hermes from before profile-scoped secrets
        return os.environ.get(name)
    return get_secret(name)


def workspace() -> str:
    """The session's workspace: Hermes's `TERMINAL_CWD` when it names a folder, else the process's own."""
    # shortcut: Hermes's per-task cwd overrides (worktrees, gateway sessions) are not read; use its resolver if it
    # becomes public.
    configured = Path(os.environ.get("TERMINAL_CWD", ""))
    return str(configured if configured.is_absolute() else Path.cwd())


def search(args: dict[str, Any], **_: Any) -> str:
    """The ranking a search prints, as `places`. An incomplete search (exit 1) prints one, which says so; with no
    ranking, `error` is the command's stderr: no key or not a directory (exit 2), or System 1 answered nothing."""
    command = os.environ.get("DREXHUNT_BIN") or shutil.which("drexhunt")
    if not command:
        return json.dumps({"error": f"drexhunt is not installed: install it with {INSTALL}, or set DREXHUNT_BIN"})
    root = workspace()
    argv = [command, "search", str(args.get("question", "")), "--root", root]
    scope = str(args.get("scope") or "").removeprefix("@").strip()
    if scope:
        argv += ["--scope", scope]
    env = {k: v for k, v in os.environ.items() if k not in (*SETTINGS, *HERMES_PYTHON)}
    try:
        env.update({name: value for name in SETTINGS if (value := secret(name))})
    except Exception as e:  # no profile scope while profiles are multiplexed: no key, not another profile's
        return json.dumps({"error": f"Hermes gave no drexhunt key for this profile: {e}"})
    env["AI_AGENT"] = os.environ.get("AI_AGENT") or "hermes"
    done = subprocess.run(argv, cwd=root, env=env, capture_output=True, text=True, check=False)
    if done.stdout.strip():
        return json.dumps({"places": done.stdout})
    return json.dumps({"error": done.stderr.strip()[-STDERR_CHARS:] or f"drexhunt exited {done.returncode}"})


def first_turn(is_first_turn: bool = False, **_: Any) -> dict[str, str] | None:
    """The guidelines, added to the session's first message."""
    return {"context": "\n".join(f"- {line}" for line in GUIDELINES)} if is_first_turn else None


def register(ctx: Any) -> None:
    ctx.register_tool(
        name="drexhunt", toolset="drexhunt", schema=SCHEMA, handler=search, description=DESCRIPTION, emoji="🦖"
    )
    ctx.register_hook("pre_llm_call", first_turn)
