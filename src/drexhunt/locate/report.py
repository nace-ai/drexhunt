"""What a search's ranking reads as: one entry per file, its best place, the call that opens it and, for the first
ones, its text; a file that is not source is labelled by its path (`test`, `fixture`, `example`, `docs`, `config`),
the AGENTS.md files over the returned files are named, and a search some of whose asks went unanswered says so.
`decision_code`, `decision_files` and the command line show a ranking this way."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

from drexhunt.locate.search import GAP, MIN_PROB, survivors

if TYPE_CHECKING:
    from drexhunt.locate.index import Index
    from drexhunt.locate.search import Place, SearchResult, Walk

PLACES_SHOWN = 10
FILES_SHOWN = 8
#: What a place's hint opens: the best place with READ_MARGIN lines above and below (the class line and imports
#: a fix needs; a symbol-tight slice had the agent paging up for them), at most READ_LIMIT lines; a file of up to
#: WHOLE_FILE lines whole. The file's other places are named on the entry, not opened.
WHOLE_FILE = 60
READ_MARGIN = 15
READ_LIMIT = 200
MORE_SHOWN = 3
ERROR_CHARS = 300
GUIDE = "AGENTS.md"
#: Path rules for what a file is, first match wins; source code gets no label. Names, not contents: a guess an agent
#: can check at a glance, so it can skip what it does not need.
LABELS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("fixture", re.compile(r"(^|/)(fixtures?|__fixtures__|testdata|test_data|__snapshots__|snapshots)/")),
    (
        "test",
        re.compile(
            r"(^|/)(tests?|__tests__|spec)/|(^|/)(test_[^/]*|conftest\.py)$"
            r"|_test\.(py|go)$|_spec\.rb$|\.(test|spec)\.[cm]?[jt]sx?$|Tests?\.(java|kt|cs)$"
        ),
    ),
    ("example", re.compile(r"(^|/)(examples?|samples?|demos?)/")),
    ("docs", re.compile(r"(^|/)(docs?|documentation)/|\.(md|mdx|rst|adoc)$|(^|/)(README|CHANGELOG|LICENSE)[^/]*$")),
    ("config", re.compile(r"\.(toml|ya?ml|json|ini|cfg|conf|lock)$|(^|/)(Dockerfile|Makefile|\.env[^/]*)$")),
)


def report(
    question: str,
    scope: str | None,
    result: SearchResult,
    index: Index,
    root: Path,
    cwd: Path,
    asks: int,
    inline: tuple[int, ...] = (),
    files_shown: int = FILES_SHOWN,
    *,
    code: bool = False,
) -> str:
    """The ranking of ``question`` (searched within ``scope``, as given) over ``root``'s index, paths as seen from
    ``cwd``; ``asks``: what the search asked System 1, said when it found nothing. With ``code`` (a code search), each
    place carries its file's `label` and the ranking names the AGENTS.md files over it (`guides`); in a corpus of
    documents both would be noise."""
    kept = survivors([(str(n), p.score) for n, p in enumerate(result.places) if p.score > 0], GAP, PLACES_SHOWN)
    places = [result.places[int(n)] for n, _ in kept]
    files = [(p, s) for p, s in result.files if s > 0][:files_shown]
    unanswered = incomplete(result)
    if not places and not files:
        where = f"under {scope}" if scope else "in the working directory"
        walked = walked_text(result.walk, asks)
        return f"Nothing {where} looks related. {walked} Try grep or find." + unanswered
    weak = (
        f"\n(No folder scored {MIN_PROB} or more for this question; the walk entered the best ones anyway, so "
        "these places are weak.)"
        if result.walk is not None and result.walk.forced
        else ""
    )
    prefix = relative(root, cwd)  # the index's paths, as the agent's read sees them
    prefix = "" if prefix == "." else prefix + "/"
    lines = [f"Places for: {question}"]
    firsts = {}
    for place in places:
        firsts.setdefault((place.path, place.table), place)
    for n, ((where, score, hint), best) in enumerate(zip(entries(places, index), firsts.values(), strict=True), 1):
        tag = f", {kind}" if code and (kind := label(best.path)) else ""
        lines.append(f"{n}. {prefix}{where}  [{score:.2f}{tag}]\n   {hint.replace('read ', 'read ' + prefix, 1)}")
        if n <= len(inline) and (text := excerpt(index, best, inline[n - 1])):
            lines.append(text)
    if files:
        lines.append("Files: " + ", ".join(f"{prefix}{p} {s:.2f}" for p, s in files))
    if code and (found := guides([p.path for p in places] + [p for p, _ in files], index)):
        lines.append(f"{GUIDE} over these files, to read before changing them: " + ", ".join(prefix + g for g in found))
    return "\n".join(lines) + weak + unanswered


def label(path: str) -> str:
    """What a file is by its path (`LABELS`), or "" for source code."""
    return next((name for name, rule in LABELS if rule.search(path)), "")


def guides(paths: list[str], index: Index) -> list[str]:
    """The indexed AGENTS.md files in the root and in every folder above a returned file, shallowest first."""
    folders = {""}
    for path in paths:
        parts = path.split("/")[:-1]
        folders.update("/".join(parts[:n]) + "/" for n in range(1, len(parts) + 1))
    found = [f"{folder}{GUIDE}" for folder in folders if f"{folder}{GUIDE}" in index.files]
    return sorted(found, key=lambda g: (g.count("/"), g))


def incomplete(result: SearchResult) -> str:
    """The line a search some of whose asks System 1 never answered ends with: how many, of which kind, and the
    first error, so a missing place reads as unknown rather than as a no; "" for a complete search."""
    if not result.failed:
        return ""
    failed = sum(result.failed.values())
    kinds = ", ".join(f"{n} {kind}" for kind, n in sorted(result.failed.items(), key=lambda x: (-x[1], x[0])))
    error = result.error if len(result.error) <= ERROR_CHARS else result.error[:ERROR_CHARS] + "..."
    return (
        f"\nIncomplete: System 1 did not answer {failed} of {failed + result.asked} asks ({kinds}); the cards in them "
        f"went unjudged, so a place may be missing. First error: {error}"
    )


def walked_text(walk: Walk | None, asks: int) -> str:
    """How far an empty search got, so a walk that stopped at its first level reads differently from one that judged
    its files and found nothing."""
    if walk is None or not walk.in_scope:
        return "The index holds no file there (what git ignores is not indexed)."
    said = (
        f"The walk started at {walk.start}, opened {count(walk.opened, 'folder or group', 'folders or groups')} "
        f"down {count(walk.depth, 'level', 'levels')} and judged {count(walk.files, 'file', 'files')}, in "
        f"{count(asks, 'ask', 'asks')}"
    )
    if walk.left is not None:
        said += f"; the best folder it did not enter was {walk.left.label} ({walk.left.score:.2f})"
    return said + "."


def count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def excerpt(index: Index, place: Place, chars: int) -> str:
    """The text of ``place`` (its pages, or its lines) as the index derived it, or a table's rows and column profile,
    cut at ``chars``, indented."""
    from drexhunt.locate.index import DERIVED_DIR, pages_of

    entry = index.files.get(place.path)
    if entry is not None and place.table:  # a table: its columns, as a page shows its text
        info = next((t for t in entry.tables if t.name == place.table), None)
        if info is None or not info.profile:
            return ""
        text = f"{info.rows:,} rows × {len(info.columns)} columns:\n{info.profile}"
        cut = text[:chars] + (f"\n[... {len(text) - chars} more characters: DESCRIBE it]" if len(text) > chars else "")
        return "\n".join("   | " + line for line in cut.splitlines())
    if entry is None or place.key is None or not entry.derived:
        return ""
    try:
        derived = (index.home / DERIVED_DIR / entry.derived).read_text(errors="replace")
    except OSError:
        return ""
    if entry.unit == "page":
        text = "\n".join(pages_of(derived)[place.start - 1 : place.end])
    else:
        text = "\n".join(derived.splitlines()[place.start - 1 : place.end])
    text = text.strip()
    if not text:
        return ""
    cut = text[:chars] + (f"\n[... {len(text) - chars} more characters: read it]" if len(text) > chars else "")
    return "\n".join("   | " + line for line in cut.splitlines())


def relative(path: Path, cwd: Path) -> str:
    """``path`` as the agent names it from ``cwd`` (pure path arithmetic, no filesystem)."""
    try:
        return path.resolve().relative_to(cwd.resolve()).as_posix() or "."
    except ValueError:
        return str(path)


def entries(places: list[Place], index: Index) -> list[tuple[str, float, str]]:
    """The places as one entry per file (or table): the best place, where, with the file's other places named;
    the score; one hint that opens the best place with margin, or a tiny file whole."""
    groups: dict[tuple[str, str | None], list[Place]] = {}
    for place in places:  # in rank order, so a group's first place is its best
        groups.setdefault((place.path, place.table), []).append(place)
    out: list[tuple[str, float, str]] = []
    for (path, table), group in groups.items():
        best, score = group[0], group[0].score
        if table or best.key is None:
            out.append((best.where, score, best.hint))
            continue
        others = [p for p in group[1:] if p.key is not None]
        more = f"; {len(others)} more here: " + ", ".join(span(p) for p in others[:MORE_SHOWN]) if others else ""
        if best.unit == "page":
            out.append((f"{path}  {span(best)}{more}", score, best.hint))
            continue
        entry = index.files.get(path)
        if entry is not None and entry.units <= WHOLE_FILE:
            hint = f"read {path}"
        else:
            offset = max(1, best.start - READ_MARGIN)
            hint = f"read {path} offset={offset} limit={min(best.end + READ_MARGIN - offset + 1, READ_LIMIT)}"
        out.append((f"{path}  {span(best)}{more}", score, hint))
    return out


def span(place: Place) -> str:
    if place.unit == "page":
        return f"page {place.start}" if place.start == place.end else f"pages {place.start}-{place.end}"
    return f"{place.title} ({place.start}-{place.end})"
