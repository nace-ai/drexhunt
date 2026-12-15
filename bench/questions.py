"""The two question files, made from the public datasets (bench/prep.py calls this): neither dataset's text is kept in
this repository. Each file is checked against the SHA-256 of the one the README was measured on.

swe-verified   SWE-bench Verified's test split, from Hugging Face (princeton-nlp/SWE-bench_Verified at the
               revision in pins.txt): a seeded sample of 100 issues, `random.Random(20261117).sample(sorted(ids),
               100)`. The issue is the question, the files the fix changes are the answer, and the lines it edits
               (numbered as before the fix: each line it removes, and the line an addition follows) say which
               function.
csb            CodeScaleBench, from GitHub (sourcegraph/CodeScaleBench at the commit in pins.txt; its Hugging Face
               split lacks five of these tasks and withholds the oracles): the tasks in csb-tasks.txt, a seeded draw
               of four from each of its 11 org suites among the tasks whose repositories still clone and hold at most
               100,000 files. The task statement (its title, "Your Task" and "Context", without the output format)
               is the question, and the oracle's files are the answer. One search a repository that holds oracle
               files, as drexhunt searches one repository at a time: one question a (task, repository). Which
               repository holds a file is read from the snapshots checked out, at the commits in pins.txt.
"""

from __future__ import annotations

import collections
import hashlib
import json
import random
import re
import subprocess
import urllib.request
from pathlib import Path

from common import BENCH, WORK, tool

#: The revisions, commits and checksums the README was measured with, by what they pin (pins.txt).
_LINES = (BENCH / "pins.txt").read_text().splitlines()
PINS = {name: pin for pin, name in (line.split() for line in _LINES if not line.startswith("#"))}
SWE_REVISION = PINS["swe-bench-verified"]
SWE_DATA = (
    "https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/resolve/"
    f"{SWE_REVISION}/data/test-00000-of-00001.parquet"
)
CSB_COMMIT = PINS["codescalebench"]
#: The CodeScaleBench snapshots the searches run in (github.com/sg-evals), at the commits measured.
CSB_SNAPSHOTS = {name: pin for name, pin in PINS.items() if name.startswith("sg-evals/")}
#: The question files the README was measured on.
SHA256 = {name: PINS[f"questions/{name}.jsonl"] for name in ("swe-verified", "csb")}
CLONE = re.compile(r"git clone --depth 1 https://github\.com/(\S+) /workspace/(\S+)")


def write(name: str, rows: list[dict]) -> bool:
    """The question file, written; whether it is the one measured."""
    text = "".join(json.dumps(q) + "\n" for q in rows)
    path = WORK / "questions" / f"{name}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    same = hashlib.sha256(text.encode()).hexdigest() == SHA256[name]
    print(f"{name}: {len(rows)} questions, {'the ones measured' if same else 'NOT the ones measured'}", flush=True)
    return same


def edited(patch: str) -> dict[str, list[int]]:
    """The lines a patch edits, by file, numbered as before the patch."""
    out: dict[str, set[int]] = {}
    path, n = "", 0
    for line in patch.splitlines():
        if line.startswith("diff --git a/"):
            path = line[len("diff --git a/") :].split(" b/")[0]
        elif (hunk := re.match(r"@@ -(\d+)", line)) is not None:
            n = int(hunk[1])
        elif line.startswith(("---", "+++")) or not path:
            continue
        elif line.startswith("-"):
            out.setdefault(path, set()).add(n)
            n += 1
        elif line.startswith("+"):
            out.setdefault(path, set()).add(max(n - 1, 1))
        else:
            n += 1
    return {p: sorted(v) for p, v in out.items()}


def swe() -> list[dict]:
    import pyarrow.parquet as pq  # bench/prep.py's environment has it

    data = WORK / "swe-bench-verified.parquet"
    if not data.exists():
        data.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(SWE_DATA, data)
    rows = {r["instance_id"]: r for r in pq.read_table(data).to_pylist()}
    out = []
    for tid in sorted(random.Random(20261117).sample(sorted(rows), 100)):
        r = rows[tid]
        heads = [ln for ln in r["patch"].splitlines() if ln.startswith("diff --git a/")]
        gold = [ln[len("diff --git a/") :].split(" b/")[0] for ln in heads]
        lines = edited(r["patch"])
        out.append({"id": tid, "repo": r["repo"], "commit": r["base_commit"], "text": r["problem_statement"],
                    "gold": gold, "lines": {p: lines[p] for p in gold if p in lines},
                    "group": tid.rsplit("-", 1)[0]})  # fmt: skip
    return out


def statement(text: str) -> str:
    """A task's instruction without what is not the question: the output format, the contract, the scoring."""
    text = "\n".join(line.strip() for line in text.strip().splitlines())
    if "## Function Description" in text:
        body = text.split("## Function Description", 1)[1].split("\n## ", 1)[0]
        return body.replace("```", "").strip()
    return re.split(r"\n## (?:Available Resources|Output Format|Evaluation|Task Contract)", text, maxsplit=1)[0].strip()


def tasks() -> list[str]:
    return (BENCH / "csb-tasks.txt").read_text().split()


def codescalebench() -> Path:
    """The task folders of csb-tasks.txt at CSB_COMMIT, fetched once (a few MB)."""
    repo = WORK / "CodeScaleBench"
    if not (repo / "benchmarks").exists():
        repo.mkdir(parents=True, exist_ok=True)
        git = [tool("git"), "-C", str(repo)]
        subprocess.run([*git, "init", "-q"], check=True)
        subprocess.run([*git, "sparse-checkout", "set", "--no-cone", *(f"/benchmarks/*/{t}/" for t in tasks())],
                       check=True)  # fmt: skip
        subprocess.run([*git, "fetch", "-q", "--depth", "1", "--filter=blob:none",
                        "https://github.com/sourcegraph/CodeScaleBench", CSB_COMMIT], check=True)  # fmt: skip
        subprocess.run([*git, "checkout", "-q", CSB_COMMIT], check=True)
    return repo / "benchmarks"


def csb(snapshots: Path) -> list[dict]:
    bench = codescalebench()
    out = []
    for task in tasks():
        d = next(bench.glob(f"*/{task}"))
        docker = next(p for p in [d / "environment/Dockerfile", *d.rglob("Dockerfile*")] if p.exists())
        repos = {Path(origin).name.removesuffix(".git"): name for origin, name in CLONE.findall(docker.read_text())}
        spec = d / "tests/task_spec.json"
        if spec.exists():
            files = json.loads(spec.read_text())["artifacts"]["oracle"].get("required_files") or []
            gold = [(f["repo"].split("/")[-1], f["path"]) for f in files]
        else:
            gold = [(next(iter(repos)), json.loads((d / "tests/ground_truth.json").read_text())["canonical_path"])]
        by: dict[str, list[str]] = collections.defaultdict(list)
        for named, path in gold:
            # The oracle names a repository as the task does (kubernetes--v1.32.0) or by its upstream name
            # (kubernetes): the task's repository of that name, else the only one that holds the path.
            match = [k for k in repos if k == named or k.split("--")[0] == named]
            there = [k for k in repos if (snapshots / k / path).exists()]
            holds = match if match and (snapshots / match[0] / path).exists() else there
            if len(holds) == 1:
                by[holds[0]].append(path)
        for key, paths in by.items():
            repo = f"sg-evals/{key}"
            out.append({"id": f"{task}@{key}", "repo": repo, "commit": CSB_SNAPSHOTS[repo],
                        "text": statement((d / "instruction.md").read_text()), "gold": list(dict.fromkeys(paths)),
                        "lines": {}, "group": d.parent.name})  # fmt: skip
    return out
