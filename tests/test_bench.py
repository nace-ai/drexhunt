"""The README's Track record tables are the ones bench/score.py prints from the rows in bench/results."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = re.compile(r"^\| \| drexhunt \|.*?(?=\n\n)", re.M | re.S)


def test_the_readme_tables_are_the_ones_the_bench_results_give():
    printed = subprocess.run(
        [sys.executable, ROOT / "bench" / "score.py"], capture_output=True, text=True, check=True
    ).stdout
    readme = (ROOT / "README.md").read_text()
    assert TABLE.findall(readme) == TABLE.findall(printed)
    assert len(TABLE.findall(printed)) == 2
