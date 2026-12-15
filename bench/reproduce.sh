#!/usr/bin/env bash
# The README's Track record from nothing: the questions and checkouts, the searches over both sets (each twice, so a
# search that ended in an error is asked once more), then the tables, compared question by question with the scores
# behind the README.
#
#     bench/reproduce.sh                          # all five: needs DREX_API_KEY and OPENROUTER_API_KEY
#     bench/reproduce.sh drexhunt bm25 grep semble   # some of them (jevgrep needs the OpenRouter key)
#
# Run it again to resume: every step keeps what it has done. bench/AGENTS.md says what each step prints.
set -euo pipefail
cd "$(dirname "$0")/.."
methods=" ${*:-drexhunt bm25 grep semble jevgrep} "
for m in $methods; do
  [[ " drexhunt bm25 grep semble jevgrep " == *" $m "* ]] || { echo "no method $m" >&2; exit 2; }
done

uv run bench/prep.py
for pass in 1 2; do
  for set in swe-verified csb; do
    for method in bm25 grep drexhunt semble jevgrep; do  # bm25 first: it builds the indexes the others reuse
      [[ $methods == *" $method "* ]] || continue
      case $method in
        semble) uv run -q bench/run_semble.py "$set" ;;
        jevgrep) python3 bench/run_jevgrep.py "$set" --jobs 3 ;;
        *) uv run bench/run.py "$set" "$method" ;;
      esac
    done
  done
done
python3 bench/score.py --results "${DREXHUNT_BENCH_WORK:-bench/work}/results" --against bench/scores.jsonl
