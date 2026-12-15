# /// script
# requires-python = ">=3.12"
# dependencies = ["semble==0.7.3"]
#
# [tool.uv]
# exclude-newer = "2026-11-17T00:00:00Z"  # what Semble 0.7.3 was measured with; a later tokenizers breaks it
# ///
"""Semble (github.com/MinishLab/semble) over one question set: its Python API as its README shows it, with its default
model and settings, over source code (its default content type). Semble returns chunks, and a file ranks where its
first chunk does.

    uv run bench/run_semble.py swe-verified|csb [--limit N] [--only ID ...]

Runs in its own environment (the header above), so `uv run` installs Semble 0.7.3 the first time. Rows go to
<work>/results/<set>/semble.jsonl, with each checkout's index time beside the question's.
"""

from __future__ import annotations

import time

from common import FILES_KEPT, PLACES_KEPT, QUESTION_CHARS, Rows, checkout, parser
from semble import SembleIndex

CHUNKS = 300


def main() -> None:
    a = parser("Semble").parse_args()
    rows = Rows(a, "semble")
    root, index, index_secs = None, None, 0.0
    for q in sorted(rows.todo, key=lambda q: checkout(a.set, q)):
        if checkout(a.set, q) != root:
            root = checkout(a.set, q)
            t = time.perf_counter()
            index = SembleIndex.from_path(str(root))
            index_secs = round(time.perf_counter() - t, 1)
        assert index is not None
        row = rows.row(q) | {"version": "0.7.3"}
        t = time.perf_counter()
        try:
            found = index.search(q["text"][:QUESTION_CHARS], top_k=CHUNKS)
            row["files"] = list(dict.fromkeys(str(r.chunk.file_path) for r in found))[:FILES_KEPT]
            row["places"] = [[str(r.chunk.file_path), r.chunk.start_line, r.chunk.end_line, None] for r in found][
                :PLACES_KEPT
            ]
        except Exception as e:  # the row keeps the error; the question is asked once more
            row["error"] = f"{type(e).__name__}: {e}"[:300]
        row |= {"secs": round(time.perf_counter() - t, 3), "index_secs": index_secs}
        rows.write(q, row, f"index {index_secs:.1f}s")
    rows.finish()


if __name__ == "__main__":
    main()
