"""drexbite on its own, for the command line and the MCP server: a repository's index kept fresh, searched with a
`Decider`, the ranking as Intern's code search shows it.

The index is where Intern keeps it (`<root>/.intern/`), so Intern and another agent working in one repository share
it. A search first brings the index up to date (only files that changed are read again), then walks it, asking the
Decider.
"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Callable
from pathlib import Path

from drexbite.checks import mostly_documents, not_a_question
from drexbite.conventions import PROJECT_DIR
from drexbite.decisions import Decider
from drexbite.locate import index as wi
from drexbite.locate.questions import CODE
from drexbite.locate.report import report

#: As Intern's code search shows a ranking: no `Files:` line, no place's text inline.
INLINE: tuple[int, ...] = ()


def home_of(root: Path) -> Path:
    return root / PROJECT_DIR


def fresh_index(root: Path, *, quiet: bool = False, clean: bool = False) -> wi.Index:
    """``root``'s index, built when missing and refreshed when its files changed; a progress bar on a terminal unless
    ``quiet``. Raises TooManyFiles past the limit."""
    home = home_of(root)
    processors = wi.default_processors
    if clean:
        (home / wi.INDEX_FILE).unlink(missing_ok=True)
    index = wi.load(home)
    if index is not None and not wi.stale(root, index, processors):
        return index
    report_line: Callable[[str], None] = (lambda line: None) if quiet else (lambda line: print(line, file=sys.stderr))
    progress = None if quiet else wi.Progress(f"drexbite: indexing {root.name}")
    try:
        return wi.build(root, home, processors=processors, report=report_line, progress=progress)
    finally:
        if progress is not None:
            progress.close()


async def search_code(
    question: str, root: Path, decider: Decider, *, scope: str | None = None, quiet: bool = False
) -> str:
    """Where in the repository at ``root`` a question's subject is defined or would be changed, ranked; what to do
    instead, with no System 1 ask, for a question that is a command or a path (`checks.not_a_question`) or a folder
    of documents (`checks.mostly_documents`)."""
    from drexbite.locate.search import search

    root = await asyncio.to_thread(root.resolve)
    if refused := not_a_question(question, root):
        return f"Not searched: {refused[0]}; {refused[1]}"
    where = root / scope if scope else root
    if await asyncio.to_thread(mostly_documents, where):
        return (
            f"Not searched: {scope or root.name} holds mostly documents (PDFs, Word, spreadsheets, Parquet), which "
            "drexbite cannot read; it searches code and text only."
        )
    index = await asyncio.to_thread(fresh_index, root, quiet=quiet)
    asked = decider.usage.asks
    result = await search(index, root, question, decider, CODE, scope=scope, lexical=True)
    return report(question, scope, result, index, root, root, decider.usage.asks - asked, INLINE, 0)
