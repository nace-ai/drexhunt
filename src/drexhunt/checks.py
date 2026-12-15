"""What a search is given, checked before any System 1 ask: a question that is one, and a folder of code.

A command or a bare path given as the question has nothing to search for by meaning: in Callosum such a line walked
the whole tree, 200 to 300 System 1 asks, and found nothing the agent used (`not_a_question`). A folder of documents
(PDFs, Word, spreadsheets, Parquet) indexes none of them, so a search there finds nothing (`mostly_documents`). A
folder that is not a repository but holds some is searched one repository at a time, since a plain walk would index
what each one's `.gitignore` keeps out (`beside`).
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from drexhunt.conventions import IMAGE_SUFFIXES
from drexhunt.locate.index import DOCUMENT_SUFFIXES, sample

#: A question that is a shell command: a program the agent runs, then no question mark.
COMMAND = re.compile(r"(?:git|ls|cd|cat|grep|rg|pytest|python3?|pip)\s[^?]*")


def not_a_question(question: str, cwd: Path) -> tuple[str, str] | None:
    """What failed and what to do instead, for a question with nothing to search for by meaning: a command, or one
    word that is a path (`..`, `src/app.py`); None for a question."""
    q = question.strip()
    if COMMAND.fullmatch(q):
        return f"`{q[:200]}` is a command", "run it with bash; give this tool a question in words."
    if not q or any(c.isspace() for c in q):
        return None
    path, shown = cwd / q, q[:200]
    try:
        folder, there = path.is_dir(), path.exists()
    except OSError:  # a name too long to be a file
        folder = there = False
    if folder:
        return f"`{shown}` is a folder, not a question", "give it as scope, with a question of what to find there."
    if there:
        return f"`{shown}` is a file, not a question", "open it with read, or give it as scope with a question."
    if "/" in q:
        return f"`{shown}` does not exist here", "ask in words what you are looking for."
    return None


def mostly_documents(path: Path) -> bool:
    """Whether ``path`` is a document, or a folder whose files (`sample`) are more documents than code and text; an
    image counts as neither."""
    if path.is_file():
        return path.suffix.lower() in DOCUMENT_SUFFIXES
    suffixes = [Path(rel).suffix.lower() for rel in sample(path)]
    documents = sum(s in DOCUMENT_SUFFIXES for s in suffixes)
    return documents > sum(s not in DOCUMENT_SUFFIXES and s not in IMAGE_SUFFIXES for s in suffixes)


def in_git_work_tree(path: Path) -> bool:
    return work_tree(path) is not None


def work_tree(path: Path) -> Path | None:
    """The top of the git work tree ``path`` (a folder or a file) is in, or None outside one."""
    folder = path if path.is_dir() else path.parent
    try:
        done = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=folder, capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return Path(os.fsdecode(done.stdout.strip())) if done.returncode == 0 else None


def repositories(path: Path) -> list[str]:
    """The folders right under ``path`` that are git repositories, by name. One level down only, so a folder whose
    repositories sit deeper is searched whole."""
    try:
        return sorted(c.name for c in path.iterdir() if not c.name.startswith(".") and (c / ".git").exists())
    except OSError:
        return []


def beside(path: Path) -> tuple[Path, list[str] | None]:
    """``path`` resolved, and the repositories right under it when it is not in a git work tree (None in one)."""
    return path.resolve(), None if in_git_work_tree(path) else repositories(path)
