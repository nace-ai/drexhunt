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
#: The command's settings (`drexhunt.systemone`), read from the active Hermes profile.
SETTINGS = ("SYSTEM1_API_KEY", "DREX_API_KEY", "NACE_API_KEY", "SYSTEM1_BASE_URL", "SYSTEM1_MODEL")
#: All the command takes from Hermes's own environment: what git and its HTTPS client run on (the user's tools,
#: home, locale, temporary folder, certificates and proxy). Every other variable stays in Hermes.
PASSED = (
    "PATH", "HOME", "USER", "LOGNAME", "LANG", "TZ", "TMPDIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
    "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE",
    "HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "NO_PROXY", "https_proxy", "http_proxy", "all_proxy", "no_proxy",
)  # fmt: skip


def secret(name: str) -> str | None:
    """A setting from the active Hermes profile, read only through Hermes: its gateway can serve several profiles
    from one process, so the environment could hold another profile's key. Outside Hermes this raises."""
    from agent.secret_scope import get_secret  # pyright: ignore[reportMissingImports]

    return get_secret(name)


def child_env() -> dict[str, str]:
    """The command's environment: `PASSED` from Hermes's, the drexhunt settings from the profile, and `AI_AGENT`."""
    env = {k: v for k, v in os.environ.items() if k in PASSED or k.startswith("LC_")}
    env.update({name: value for name in SETTINGS if (value := secret(name))})
    env["AI_AGENT"] = "hermes"
    return env


def search(args: dict[str, Any], workspace: str) -> str:
    """The ranking a search of `workspace` prints, as `places`. An incomplete search (exit 1) prints one, which says
    so; with no ranking, `error` is the command's stderr: no key or not a directory (exit 2), or System 1 answered
    nothing."""
    root = Path(workspace).expanduser() if workspace else None
    if not (root and root.is_absolute() and root.is_dir()):
        where = f" ({workspace} is not a folder on this machine)" if workspace else ""
        return json.dumps({"error": f"drexhunt: this session has no local workspace to search{where}"})
    command = os.environ.get("DREXHUNT_BIN") or shutil.which("drexhunt")
    if not command:
        return json.dumps({"error": f"drexhunt is not installed: install it with {INSTALL}, or set DREXHUNT_BIN"})
    argv = [command, "search", str(args.get("question", "")), "--root", str(root)]
    scope = str(args.get("scope") or "").removeprefix("@").strip()
    if scope:
        argv += ["--scope", scope]
    try:
        env = child_env()
    except Exception as e:  # no profile scope while profiles are multiplexed: no key, not another profile's
        return json.dumps({"error": f"Hermes gave no drexhunt key for this profile: {e}"})
    done = subprocess.run(argv, cwd=root, env=env, capture_output=True, text=True, check=False)
    if done.stdout.strip():
        return json.dumps({"places": done.stdout})
    return json.dumps({"error": done.stderr.strip()[-STDERR_CHARS:] or f"drexhunt exited {done.returncode}"})


def first_turn(is_first_turn: bool = False, **_: Any) -> dict[str, str] | None:
    """The guidelines, added to the session's first message."""
    return {"context": "\n".join(f"- {line}" for line in GUIDELINES)} if is_first_turn else None


def register(ctx: Any) -> None:
    def drexhunt(args: dict[str, Any], **_: Any) -> str:
        # The calling session's workspace, which Hermes's docs say to pass to subprocesses as their cwd: never the
        # gateway's own directory, and "" when the session has none.
        return search(args, ctx.session_cwd())

    ctx.register_tool(
        name="drexhunt", toolset="drexhunt", schema=SCHEMA, handler=drexhunt, description=DESCRIPTION, emoji="🦖"
    )
    ctx.register_hook("pre_llm_call", first_turn)
