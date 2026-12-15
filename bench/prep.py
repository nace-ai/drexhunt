# /// script
# requires-python = ">=3.12"
# dependencies = ["pyarrow"]
# ///
"""Everything the searches need, from public sources, checked: the two question files (bench/questions.py, from
SWE-bench Verified on Hugging Face and CodeScaleBench on GitHub) and the checkouts they search.

- swe-verified: each issue's repository at its base commit. One bare repository per GitHub repository holds a depth-1
  fetch of each base commit it needs, and each question gets a worktree of its commit.
- csb: the CodeScaleBench snapshots the searches run in (github.com/sg-evals), each at its pinned commit.

    uv run bench/prep.py [--jobs 4]

About 10 GB and 10 minutes, most of it the large CodeScaleBench repositories. It ends by checking that each question
file is the one measured (its SHA-256), that each checkout is at its commit and that every answer file is in it; it
exits 1 if not. Run it again to resume: what is already there is kept.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import questions as made
from common import SETS, WORK, checkout, questions, tool

FETCH_BATCH = 16  # base commits a fetch asks for
GIT = tool("git")


def git(*args: str | Path, cwd: Path | None = None) -> str:
    done = subprocess.run([GIT, *map(str, args)], cwd=cwd, capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"git {' '.join(map(str, args))}: {done.stderr.strip()[-400:]}")
    return done.stdout.strip()


def has(repo: Path, commit: str) -> bool:
    found = subprocess.run([GIT, "-C", repo, "cat-file", "-e", f"{commit}^{{commit}}"], capture_output=True)
    return found.returncode == 0


def swe_repo(repo: str, qs: list[dict]) -> str:
    bare = WORK / "repos" / (repo.replace("/", "__") + ".git")
    if not bare.exists():
        git("init", "-q", "--bare", bare)
    missing = sorted({q["commit"] for q in qs if not has(bare, q["commit"])})
    for n in range(0, len(missing), FETCH_BATCH):
        git("-C", bare, "fetch", "-q", "--depth", "1", f"https://github.com/{repo}", *missing[n : n + FETCH_BATCH])
    for q in qs:
        dest = checkout("swe-verified", q)
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            git("-C", bare, "worktree", "add", "-q", "--detach", dest, q["commit"])
    return f"{repo}: {len(qs)} checkouts, {len(missing)} commits fetched"


def snapshot(repo: str, commit: str) -> str:
    dest = checkout("csb", {"repo": repo})
    if dest.exists():
        return f"{repo}: there"
    partial = dest.with_name(dest.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    git("init", "-q", cwd=partial)
    git("fetch", "-q", "--depth", "1", f"https://github.com/{repo}", commit, cwd=partial)
    git("checkout", "-q", "--detach", commit, cwd=partial)
    partial.rename(dest)
    return f"{repo}: fetched"


def check(name: str) -> int:
    """Each checkout at its pinned commit, and every answer file in it."""
    bad = 0
    for q in questions(name):
        root = checkout(name, q)
        head = git("rev-parse", "HEAD", cwd=root) if root.exists() else "none"
        missing = [g for g in q["gold"] if not (root / g).is_file()]
        if head != q["commit"] or missing:
            bad += 1
            print(f"  {q['id']}: HEAD {head[:12]} (want {q['commit'][:12]}), answer files missing {missing[:3]}")
    print(f"{name}: {len(questions(name)) - bad} of {len(questions(name))} questions ready", flush=True)
    return bad


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--jobs", type=int, default=4, help="repositories fetched at once")
    a = ap.parse_args()
    bad = not made.write("swe-verified", made.swe())
    by: dict[str, list[dict]] = defaultdict(list)
    for q in questions("swe-verified"):
        by[q["repo"]].append(q)
    jobs = [lambda r=r, qs=qs: swe_repo(r, qs) for r, qs in sorted(by.items(), key=lambda kv: -len(kv[1]))]
    jobs += [lambda r=r, c=c: snapshot(r, c) for r, c in made.CSB_SNAPSHOTS.items()]
    with ThreadPoolExecutor(a.jobs) as pool:
        for line in pool.map(lambda job: job(), jobs):
            print(line, flush=True)
    bad |= not made.write("csb", made.csb(WORK / "checkouts" / "csb"))
    bad |= bool(sum(check(name) for name in SETS))
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
