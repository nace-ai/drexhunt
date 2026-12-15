"""drexhunt on its own, for the command line and the MCP server: a repository's index kept fresh, searched with a
`Decider`, the ranking as Intern's code search shows it.

The index is where Intern keeps it (`<root>/.intern/`), so Intern and another agent working in one repository share
it. A search first brings the index up to date (only files that changed are read again), then walks it, asking the
Decider.
"""

from __future__ import annotations

import asyncio
import sys
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from drexhunt.checks import mostly_documents, not_a_question, work_tree
from drexhunt.conventions import PROJECT_DIR
from drexhunt.decisions import Decider
from drexhunt.locate import index as wi
from drexhunt.locate.questions import CODE
from drexhunt.locate.report import report

if TYPE_CHECKING:
    from drexhunt.locate.trace import TraceSink

#: As Intern's code search shows a ranking: no `Files:` line, no place's text inline.
INLINE: tuple[int, ...] = ()


def home_of(root: Path) -> Path:
    return root / PROJECT_DIR


def fresh_index(
    root: Path, *, quiet: bool = False, clean: bool = False, progress: wi.ProgressFn | None = None
) -> wi.Index:
    """``root``'s index, built when missing and refreshed when its files changed; a progress bar on a terminal unless
    ``quiet``, or the build's (done, total) told to ``progress``. Raises TooManyFiles past the limit."""
    home = home_of(root)
    processors = wi.default_processors
    if clean:
        (home / wi.INDEX_FILE).unlink(missing_ok=True)
    index = wi.load(home)
    if index is not None and not wi.stale(root, index, processors):
        return index
    quiet = quiet or progress is not None
    report_line: Callable[[str], None] = (lambda line: None) if quiet else (lambda line: print(line, file=sys.stderr))
    bar = None if quiet else wi.Progress(f"drexhunt: indexing {root.name}")
    try:
        return wi.build(root, home, processors=processors, report=report_line, progress=progress or bar)
    finally:
        if bar is not None:
            bar.close()


async def search_code(
    question: str,
    root: Path,
    decider: Decider,
    *,
    scope: str | None = None,
    quiet: bool = False,
    trace: TraceSink | None = None,
    progress: wi.ProgressFn | None = None,
) -> str:
    """Where in the repository at ``root`` a question's subject is defined or would be changed, ranked; what to do
    instead, with no System 1 ask, for a question that is a command or a path (`checks.not_a_question`) or a folder
    of documents (`checks.mostly_documents`). ``trace`` gets the search as it runs (`locate/trace.py`), ``progress``
    the index's build. A ``scope`` in a git repository below ``root`` searches that repository with its own index, its
    paths still as seen from ``root``."""
    from drexhunt.locate.search import search

    root = await asyncio.to_thread(root.resolve)
    if refused := not_a_question(question, root):
        return f"Not searched: {refused[0]}; {refused[1]}"
    where = root / scope if scope else root
    if await asyncio.to_thread(mostly_documents, where):
        return (
            f"Not searched: {scope or root.name} holds mostly documents (PDFs, Word, spreadsheets, Parquet), which "
            "drexhunt cannot read; it searches code and text only."
        )
    searched, within = root, scope
    if scope and (top := await asyncio.to_thread(work_tree, where)) and top != root and top.is_relative_to(root):
        inside = where.resolve().relative_to(top)
        searched, within = top, inside.as_posix() if inside.parts else None
    index = await asyncio.to_thread(fresh_index, searched, quiet=quiet, progress=progress)
    asked = decider.usage.asks
    result = await search(index, searched, question, decider, CODE, scope=within, trace=trace, lexical=True)
    return report(question, scope, result, index, searched, root, decider.usage.asks - asked, INLINE, 0, code=True)


#: The folders `files_text` totals, largest first.
FOLDERS_SHOWN = 12


def files_text(root: Path, scope: str | None = None, *, listed: bool = False) -> str:
    """What a search of ``root`` (within ``scope``) can send, before any is: the files the index holds, their bytes
    by top folder, and how many paths each filter leaves out; with ``listed``, every file. No key, no request."""
    found = wi.inventory(root, scope)
    total = sum(size for _, size in found.files)
    where = f"{root}" + (f", scope {scope}" if scope else "")
    walked = "a git work tree: the files git sees" if found.git else "not a git work tree: every file under it"
    lines = [
        f"Files for: {where} ({walked})",
        f"Indexed, what a search can judge: {count(len(found.files), 'file')}, {size(total)}. A search sends System 1 "
        "the question and, of these, only the cards it judges (folder and file summaries, names of classes and "
        "functions) and the text of the parts it opens. Nothing was sent to make this list.",
    ]
    if found.walked > wi.MAX_FILES and not scope:
        lines.append(f"Over the limit: more than {wi.MAX_FILES:,} files, which the index refuses; search a subfolder.")
    by_folder: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    depth = scope.strip("/").count("/") + 1 if scope and scope.strip("/") not in ("", ".") else 0
    for path, bytes_ in found.files:
        parts = path.split("/")
        folder = "/".join(parts[: depth + 1]) + "/" if len(parts) > depth + 1 else "(not in a subfolder)"
        by_folder[folder][0] += 1
        by_folder[folder][1] += bytes_
    if by_folder:
        lines.append("By folder:")
        ranked = sorted(by_folder.items(), key=lambda x: (-x[1][1], x[0]))
        lines += [f"- {folder} {count(n, 'file')}, {size(b)}" for folder, (n, b) in ranked[:FOLDERS_SHOWN]]
        if len(ranked) > FOLDERS_SHOWN:
            lines.append(f"- {count(len(ranked) - FOLDERS_SHOWN, 'more folder')}")
    if any(found.skipped.values()):
        lines.append("Left out:")
        lines += [f"- {n:,} {why}" for why, n in sorted(found.skipped.items(), key=lambda x: (-x[1], x[0])) if n]
    if listed:
        lines.append("Indexed files:")
        lines += [f"- {path}" for path, _ in sorted(found.files)] or ["- none"]
    return "\n".join(lines) + "\nEnd files."


def count(n: int, one: str) -> str:
    return f"{n:,} {one}" + ("" if n == 1 else "s")


def size(n: int) -> str:
    if n < 1024:
        return f"{n} bytes"
    value, unit = n / 1024, "KiB"
    for bigger in ("MiB", "GiB"):
        if value < 1024:
            break
        value, unit = value / 1024, bigger
    return f"{value:.1f} {unit}"
