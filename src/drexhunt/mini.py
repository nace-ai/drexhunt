"""drexhunt in mini-swe-agent, whose agent has only a shell: its system message gets the skill, so it starts code
discovery with `drexhunt search` as the skill tells other agents to, and the task's message ends with a reminder,
since mini-swe-agent's own steps start with finding files.

    uv tool install mini-swe-agent --with drexhunt
    mini --agent-class drexhunt.mini.DrexhuntAgent

The search runs in the agent's shell. When no `drexhunt` is on its PATH, the one installed beside mini-swe-agent is
added at the end of it, so the shell's own `python` and other commands still come first. `AI_AGENT` names
mini-swe-agent for the search's `X-Nace-Agent`, which mini-swe-agent sets no variable for."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import Any

from minisweagent.agents.interactive import InteractiveAgent

from drexhunt import NAME
from drexhunt.cli import skills_dir


def instructions() -> str:
    """The skill without its frontmatter, kept from Jinja, which renders the system message."""
    body = (skills_dir() / NAME / "SKILL.md").read_text().split("\n---\n", 1)[1].strip()
    return "{% raw %}" + body + "{% endraw %}"


#: The end of the task's message.
REMINDER = (
    'To find where something is in the codebase, start with `drexhunt search "<question in words>"`, as the system '
    "message explains, before grep or find."
)


class DrexhuntAgent(InteractiveAgent):
    """mini-swe-agent's own agent, told how to search with drexhunt."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.config.system_template += "\n\n" + instructions()
        self.config.instance_template += "\n\n" + REMINDER
        os.environ.setdefault("AI_AGENT", "mini-swe-agent")
        if shutil.which(NAME) is None:
            os.environ["PATH"] = os.pathsep.join(
                p for p in (os.environ.get("PATH"), str(Path(sys.executable).parent)) if p
            )
