"""The README's two tables, then each method against drexhunt question by question.

    python3 bench/score.py                                   # from bench/scores.jsonl, the README's measurement
    python3 bench/score.py --results bench/work/results      # from your runs' rows
    python3 bench/score.py --results bench/work/results --against bench/scores.jsonl
    python3 bench/score.py --results DIR --save bench/scores.jsonl

bench/scores.jsonl holds each search's scores, one line a question and method, with its tokens, cost and time: what
the tables are made of, without the rankings. --against lists the questions where your run scores otherwise than the
scores given.
Questions every method has a row for are scored, and a question whose row is an error (after its one retry) counts
as a miss.

File metrics, a question: whether an answer file is first, or in the top k; every answer file in the top 10; the share
of answer files in the top 10; NDCG@10 with binary relevance. Function metrics, where the answer has lines (SWE-bench
Verified): whether one of the first k places a method returns holds a line the fix edits. The model cost of a
drexhunt search is its input tokens at drex-max-v2's $0.04 per 1M (output is free); jevgrep's is what OpenRouter
billed.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics as st
from collections import Counter
from pathlib import Path

from common import BENCH, SETS, questions

METHODS = [("drexhunt", "drexhunt"), ("jevgrep", "jevgrep"), ("semble", "Semble"), ("bm25", "BM25"), ("grep", "grep")]
DREX_USD_PER_TOKEN = 0.04 / 1e6
SCORES = BENCH / "scores.jsonl"
KEPT = ("in_tokens", "usd", "secs", "exit", "issues")  # beside the scores, what the notes under a table use
TABLES = {
    "swe-verified": [
        ("hit@1", "**Right file first**"), ("hit@3", "Right file in the top 3"), ("hit@5", "Right file in the top 5"),
        ("hit@10", "Right file in the top 10"), ("all@10", "Every changed file in the top 10"), ("ndcg@10", "NDCG@10"),
        ("func@1", "**Right function first**"), ("func@5", "Right function in the top 5"),
        ("func@10", "Right function in the top 10"),
    ],
    "csb": [
        ("hit@1", "**An oracle file first**"), ("hit@5", "An oracle file in the top 5"),
        ("hit@10", "An oracle file in the top 10"), ("recall@10", "Share of the oracle's files in the top 10"),
        ("ndcg@10", "NDCG@10"),
    ],
}  # fmt: skip


def rows(path: Path) -> dict[str, dict]:
    """A question's clean row, else its last (an error)."""
    out: dict[str, dict] = {}
    for line in path.read_text().splitlines() if path.exists() else []:
        r = json.loads(line)
        if r["id"] not in out or "error" in out[r["id"]]:
            out[r["id"]] = r
    return out


def metrics(q: dict, r: dict) -> dict[str, float]:
    gold, ranked = set(q["gold"]), r.get("files") or []
    hits = [p in gold for p in ranked]
    found = lambda k: len(gold & set(ranked[:k]))  # noqa: E731
    ideal = sum(1 / math.log2(n + 1) for n in range(1, min(len(gold), 10) + 1))
    m = {f"hit@{k}": float(found(k) > 0) for k in (1, 3, 5, 10)}
    m |= {"all@10": float(found(10) == len(gold)), "recall@10": found(10) / len(gold),
          "ndcg@10": sum(1 / math.log2(n + 1) for n, h in enumerate(hits[:10], 1) if h) / ideal}  # fmt: skip
    if q["lines"]:
        inside = [any(a <= n <= b for n in q["lines"].get(p, ())) for p, a, b, *_ in r.get("places") or []]
        m |= {f"func@{k}": float(any(inside[:k])) for k in (1, 5, 10)}
    return {k: round(v, 6) for k, v in m.items()}


def scored(results: Path) -> dict:
    """{set: {method: {"version", "model", "questions": {id: scores and KEPT}}}} from the rows under results."""
    out: dict = {}
    for name in SETS:
        for m, _ in METHODS:
            got = rows(results / name / f"{m}.jsonl")
            if not got:
                continue
            qs = {q["id"]: q for q in questions(name)}
            first = next(iter(got.values()))
            out.setdefault(name, {})[m] = {
                "version": first.get("version"), "model": first.get("model"),
                "questions": {i: metrics(qs[i], r) | {k: r[k] for k in KEPT if k in r} | {"error": "error" in r}
                              for i, r in got.items()},
            }  # fmt: skip
    return out


def save(data: dict, path: Path) -> None:
    def compact(x: dict) -> dict:  # 1 for 1.0, and `error` only where there was one
        return {k: int(v) if isinstance(v, float) and v.is_integer() else v for k, v in x.items() if k != "error" or v}

    lines = [
        {"set": name, "method": m, "id": i, "version": by["version"], "model": by["model"]} | compact(x)
        for name, methods in data.items()
        for m, by in methods.items()
        for i, x in by["questions"].items()
    ]
    path.write_text("".join(json.dumps(line, separators=(",", ":")) + "\n" for line in lines))


def load(path: Path) -> dict:
    data: dict = {}
    for line in path.read_text().splitlines():
        x = json.loads(line)
        name, m, i = x.pop("set"), x.pop("method"), x.pop("id")
        by = data.setdefault(name, {}).setdefault(m, {"version": x.pop("version"), "model": x.pop("model")})
        x.pop("version", None), x.pop("model", None)
        by.setdefault("questions", {})[i] = {"error": False} | x
    return data


def sign_p(wins: int, losses: int) -> float:
    """Two-sided sign test."""
    n, k = wins + losses, min(wins, losses)
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n)


def usd(x: float) -> str:
    return f"${x:.3f}" if x < 0.01 else f"${x:.2f}"


def table(name: str, by: dict) -> None:
    if not by:
        print(f"## {name}: no rows\n")
        return
    names = [(m, n) for m, n in METHODS if m in by]
    total = {i for m, _ in names for i in by[m]["questions"]}
    done = sorted(i for i in total if all(i in by[m]["questions"] for m, _ in names))
    print(f"## {name}: {len(done)} of {len(total)} questions have a row from every method\n")
    per = {m: [by[m]["questions"][i] for i in done] for m, _ in names}
    keys = [k for k, _ in TABLES[name]]
    mean = {m: {k: st.mean(x[k] for x in xs) for k in keys} for m, xs in per.items()}
    print("| | " + " | ".join(n for _, n in names) + " |\n|---" + "|---" * len(names) + "|")
    for k, label in TABLES[name]:
        best = max(round(mean[m][k], 2) for m, _ in names)
        cells = [f"{mean[m][k]:.2f}" for m, _ in names]
        if label.startswith("**"):
            cells = [f"**{c}**" if float(c) == best else c for c in cells]
        print(f"| {label} | " + " | ".join(cells) + " |")
    cost = []
    for m, _ in names:
        if m == "drexhunt":
            cost.append(usd(st.mean(x.get("in_tokens", 0) for x in per[m]) * DREX_USD_PER_TOKEN))
        elif m == "jevgrep":
            cost.append(usd(st.mean(x.get("usd", 0.0) for x in per[m])))
        else:
            cost.append("none")
    print("| Model cost a search | " + " | ".join(cost) + " |\n")
    for m, n in names:
        xs, v = per[m], by[m]["version"]
        notes = [f"{sum(x['error'] for x in xs)} errors", f"{st.median(x['secs'] for x in xs):.1f} s median"]
        if "in_tokens" in xs[0]:
            notes.append(f"{st.mean(x.get('in_tokens', 0) for x in xs) / 1e6:.2f}M input tokens a search")
        if m == "jevgrep":
            kinds = Counter(k for x in xs for k in x.get("issues") or {})
            notes.append(f"{sum(x.get('exit') == 2 for x in xs)} incomplete (exit 2)")
            notes += [f"issue {k} in {c}" for k, c in kinds.most_common()]
        named = f"{n} {v}" if m in ("drexhunt", "jevgrep", "semble") else f"{n} (drexhunt {v})"
        model = f" on {by[m]['model']}" if by[m].get("model") else ""
        print(f"- {named}{model}: " + ", ".join(notes))
    if "drexhunt" in by:
        print("\ndrexhunt against each, question by question (drexhunt better / the other better, sign test p):")
        for m, n in names[1:]:
            parts = []
            for k in [k for k in ("hit@1", "hit@10", "recall@10", "func@1") if k in per[m][0]]:
                w = sum(x[k] > y[k] for x, y in zip(per["drexhunt"], per[m], strict=True))
                lo = sum(x[k] < y[k] for x, y in zip(per["drexhunt"], per[m], strict=True))
                parts.append(f"{k} {w}/{lo} (p={sign_p(w, lo):.2g})")
            print(f"- {n}: " + ", ".join(parts))
    print()


def against(mine: dict, theirs: dict) -> None:
    """The questions where one run scores otherwise than the other, on the table's metrics."""
    print("Against the scores given, question by question:")
    for name in SETS:
        for m, n in METHODS:
            a, b = mine.get(name, {}).get(m), theirs.get(name, {}).get(m)
            if not a or not b:
                continue
            both = sorted(set(a["questions"]) & set(b["questions"]))
            keys = [k for k, _ in TABLES[name]]
            differ = [i for i in both if any(a["questions"][i][k] != b["questions"][i][k] for k in keys)]
            print(f"- {name} {n}: {len(both)} questions in both, {len(differ)} score otherwise {differ[:4]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--results", type=Path, help="rows to score (default: bench/scores.jsonl)")
    ap.add_argument("--against", type=Path, metavar="SCORES", help="compare with these scores, question by question")
    ap.add_argument("--save", type=Path, metavar="SCORES", help="write the scores of --results here")
    a = ap.parse_args()
    data = scored(a.results) if a.results else load(SCORES)
    if a.save:
        save(data, a.save)
    for name in SETS:
        table(name, data.get(name, {}))
    if a.against:
        against(data, load(a.against))


if __name__ == "__main__":
    main()
