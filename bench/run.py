"""drexhunt over one question set, and the two baselines that read its index and call no model.

    uv run bench/run.py swe-verified|csb drexhunt|bm25|grep [--limit N] [--only ID ...]

drexhunt   The search as the command runs it: the code questions, the keyword stage steering the walk, System 1 on
           `drex-max-v2`, named outright because the `drex-latest` alias the command uses moves to newer models
           (SYSTEM1_MODEL picks another; the key from SYSTEM1_API_KEY or DREX_API_KEY). One question at a time.
bm25       drexhunt's own keyword stage alone (SQLite FTS5 over the index's passages), before the decision model
           judges anything.
grep       The question's keywords through ripgrep, files ranked by how many of them they contain, as Semble's
           benchmark runs it (benchmarks/token_efficiency.py; its file globs and stop words in semble_grep.json).

Each checkout's index is built once, before its searches, under <work>/indexes. One JSON line a question goes to
<work>/results/<set>/<method>.jsonl:

    {id, attempt, files: [ranked paths], places: [[path, start, end, key], ...], secs, ...}

and for drexhunt also model, asks, failed, unanswered, in_tokens, out_tokens and usd, as System 1 reported them.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version
from pathlib import Path

from common import BENCH, FILES_KEPT, PLACES_KEPT, QUESTION_CHARS, WORK, Rows, checkout, parser

from drexhunt.locate import index as wi
from drexhunt.locate import lexical
from drexhunt.locate.questions import CODE
from drexhunt.locate.search import search
from drexhunt.systemone import SystemOne

METHODS = ("drexhunt", "bm25", "grep")
MODEL = os.environ.get("SYSTEM1_MODEL") or "drex-max-v2"
GREP = json.loads((BENCH / "semble_grep.json").read_text())


def index_of(name: str, root: Path) -> tuple[wi.Index, lexical.Lexical]:
    """The checkout's index and its keyword table, built the first time."""
    home = WORK / "indexes" / name / root.name
    index = wi.load(home)
    if index is None:
        t = time.perf_counter()
        index = wi.build(root, home, processors=wi.default_processors, report=lambda line: None)
        print(f"indexed {root.name}: {len(index.files)} files in {time.perf_counter() - t:.0f}s", flush=True)
    table = lexical.Lexical(index, root)
    table.open().close()  # the keyword table, written once outside the timed searches
    return index, table


def keywords(question: str) -> list[str]:
    """Semble's `_keywords`: the distinct words of three letters or more that are not stop words."""
    stop = frozenset(GREP["stopwords"])
    found = [w.lower() for w in re.findall(r"[a-zA-Z][a-zA-Z0-9]*", question)]
    return list(dict.fromkeys(w for w in found if len(w) >= 3 and w not in stop))


def grep(root: Path, index: wi.Index, question: str, places: bool) -> tuple[list[str], list[list]]:
    """Files by the number of the question's keywords they contain, then by matching lines (`rg -i -F -c` a keyword).
    Places, where the answer has lines: the functions and classes of the 30 best files (as the index cuts them), by
    the number of keywords in their own text."""
    words = keywords(question)
    globs = [x for g in (*GREP["exclude"], *GREP["include"]) for x in ("--glob", g)]

    def count(term: str) -> dict[str, int]:
        out = subprocess.run(
            ["rg", "-j", "1", "-i", "-F", "-c", "--no-messages", *globs, "--", term, "."],
            cwd=root, capture_output=True, text=True, check=False,
        ).stdout  # fmt: skip
        return {p.removeprefix("./"): int(n) for p, _, n in (line.rpartition(":") for line in out.splitlines())}

    with ThreadPoolExecutor(4) as pool:
        counts = list(pool.map(count, words))
    distinct: dict[str, int] = {}
    total: dict[str, int] = {}
    for c in counts:
        for p, n in c.items():
            distinct[p] = distinct.get(p, 0) + 1
            total[p] = total.get(p, 0) + n
    files = sorted(distinct, key=lambda p: (-distinct[p], -total[p], p))
    scored = []
    for rank, path in enumerate(files[:30] if places else []):
        entry = index.files.get(path)
        if entry is None or not entry.chunks:
            continue
        try:
            lines = (root / path).read_text(errors="replace").lower().splitlines()
        except OSError:
            continue
        for c in entry.chunks:
            text = "\n".join(lines[c.start - 1 : c.end])
            hits = [text.count(w) for w in words]
            if any(hits):
                scored.append((-sum(h > 0 for h in hits), -sum(hits), rank, [path, c.start, c.end, c.key]))
    return files, [p for *_, p in sorted(scored, key=lambda s: s[:3])]


async def main() -> None:
    ap = parser("drexhunt, bm25 or grep")
    ap.add_argument("method", choices=METHODS)
    a = ap.parse_args()
    keys = ("SYSTEM1_API_KEY", "DREX_API_KEY", "NACE_API_KEY")  # the ones SystemOne.from_env reads
    if a.method == "drexhunt" and not any(os.environ.get(k) for k in keys):
        ap.error("set DREX_API_KEY: a key from https://console.nace.ai/dashboard, under API Keys")
    if a.method == "grep" and not shutil.which("rg"):
        ap.error("grep needs ripgrep (rg) on PATH")
    rows = Rows(a, a.method)
    loaded: tuple[Path, wi.Index, lexical.Lexical] | None = None
    for q in sorted(rows.todo, key=lambda q: checkout(a.set, q)):  # one index in memory at a time
        root = checkout(a.set, q)
        if loaded is None or loaded[0] != root:
            loaded = (root, *await asyncio.to_thread(index_of, a.set, root))
        _, index, table = loaded
        text = q["text"][:QUESTION_CHARS]
        row = rows.row(q) | {"version": version("drexhunt")}
        note = ""
        t = time.perf_counter()
        try:
            if a.method == "drexhunt":
                decider = SystemOne.from_env(os.environ | {"SYSTEM1_MODEL": MODEL})
                row["model"] = MODEL
                try:
                    res = await search(index, root, text, decider, CODE, lexical=True)
                finally:
                    await decider.aclose()
                u = decider.usage
                row["files"] = [p for p, s in res.files if s > 0][:FILES_KEPT]
                row["places"] = [[p.path, p.start, p.end, p.key] for p in res.places if p.key][:PLACES_KEPT]
                row |= {"asks": u.asks, "failed": u.failed, "unanswered": res.failed, "in_tokens": u.input_tokens,
                        "out_tokens": u.output_tokens, "usd": round(u.cost_usd, 6)}  # fmt: skip
                note = f"{u.asks:3d} asks {u.input_tokens / 1e3:4.0f}k tokens ${u.cost_usd:.4f}"
            elif a.method == "bm25":
                hits = table.hits(text, None, 300)
                row["files"] = list(dict.fromkeys(h.path for h in hits))[:FILES_KEPT]
                chunks = [(h.path, index.chunk(h.path, h.key)) for h in hits if h.key]
                row["places"] = [[p, c.start, c.end, c.key] for p, c in chunks if c is not None][:PLACES_KEPT]
            else:
                files, places = await asyncio.to_thread(grep, root, index, text, bool(q["lines"]))
                row["files"], row["places"] = files[:FILES_KEPT], places[:PLACES_KEPT]
        except Exception as e:  # the row keeps the error; the question is asked once more
            row["error"] = f"{type(e).__name__}: {e}"[:300]
        row["secs"] = round(time.perf_counter() - t, 2)
        rows.write(q, row, note)
    rows.finish()


if __name__ == "__main__":
    asyncio.run(main())
