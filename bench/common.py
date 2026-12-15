"""What the bench's scripts share: where things live, the questions, and the rows a method writes. Standard library
only, so the Semble and jevgrep scripts can use it from their own environments."""

from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path

BENCH = Path(__file__).resolve().parent
#: Checkouts, indexes, tools and your runs' rows: about 25 GB. `DREXHUNT_BENCH_WORK` puts them elsewhere.
WORK = Path(os.environ.get("DREXHUNT_BENCH_WORK") or BENCH / "work").resolve()
SETS = ("swe-verified", "csb")
#: Every method gets the question cut at this many characters.
QUESTION_CHARS = 4000
#: The most files and places kept from a method's answer; the scores look at the first 10.
FILES_KEPT, PLACES_KEPT = 100, 30


def tool(name: str) -> str:
    """The full path of a command the scripts run, so none is started by a bare name."""
    path = shutil.which(name)
    if path is None:
        raise SystemExit(f"{name} is not on PATH: bench/README.md lists what the bench needs")
    return path


def questions(name: str) -> list[dict]:
    """A set's questions, as bench/prep.py made them from the dataset."""
    path = WORK / "questions" / f"{name}.jsonl"
    if not path.exists():
        raise SystemExit(f"no {path}: run `uv run bench/prep.py` first")
    return [json.loads(line) for line in path.read_text().splitlines()]


def checkout(name: str, q: dict) -> Path:
    """The folder a question searches: an issue's repository at its base commit, or a CodeScaleBench snapshot."""
    return WORK / "checkouts" / name / (q["id"] if name == "swe-verified" else q["repo"].split("/")[1])


def parser(method: str) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=f"{method} over one question set")
    ap.add_argument("set", choices=SETS)
    ap.add_argument("--limit", type=int, help="only the first N questions")
    ap.add_argument("--only", nargs="*", metavar="ID", help="only these questions")
    ap.add_argument("--out", type=Path, default=WORK / "results", help="where the rows go (default: %(default)s)")
    return ap


class Rows:
    """A method's rows for one set: one JSON line a question, appended as each search ends. A question whose row is an
    error is asked once more on the next run; a second error stays, and scores as a miss."""

    def __init__(self, a: argparse.Namespace, method: str) -> None:
        self.set, self.method = a.set, method
        self.path = a.out / a.set / f"{method}.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.seen: dict[str, list[dict]] = {}
        for line in self.path.read_text().splitlines() if self.path.exists() else []:
            row = json.loads(line)
            self.seen.setdefault(row["id"], []).append(row)
        qs = questions(a.set)
        qs = [q for q in qs if not a.only or q["id"] in a.only][: a.limit]
        self.todo = [q for q in qs if not self.done(q["id"])]
        print(json.dumps({"set": a.set, "method": method, "questions": len(qs), "todo": len(self.todo)}), flush=True)

    def done(self, qid: str) -> bool:
        rows = self.seen.get(qid, [])
        return any("error" not in r for r in rows) or len(rows) >= 2

    def row(self, q: dict) -> dict:
        return {"id": q["id"], "attempt": len(self.seen.get(q["id"], [])) + 1}

    def write(self, q: dict, row: dict, note: str = "") -> None:
        with self.path.open("a") as f:
            f.write(json.dumps(row) + "\n")
        gold, top = set(q["gold"]), row.get("files") or []
        print(f"{q['id'][-44:]:>44} | @1 {int(bool(top) and top[0] in gold)} @10 {int(bool(gold & set(top[:10])))} "
              f"| {row.get('secs', 0):6.1f}s {note} {row.get('error', '')[:120]}", flush=True)  # fmt: skip

    def finish(self) -> None:
        print("DONE", self.set, self.method, self.path, flush=True)
