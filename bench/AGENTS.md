# Running the benchmark (for coding agents)

The task: measure the two tables in the README's Track record again, and report how your run compares with the
scores they were made from (`bench/scores.jsonl`). `bench/README.md` says what the benchmark is; this file says how
to run it and what each step prints.

## Rules

- Work from the repository's root. Run the scripts as written: do not change the questions, the scripts, the models,
  the versions or the settings, or the run no longer measures what the README does. If a step fails, report it and
  what it printed; do not work around it by changing the setup.
- The question text comes from the datasets, never from this repository: `bench/prep.py` fetches it and checks it.
- Never print or log the keys.
- Do not run two copies of the same script on the same set at once: they append to the same file. Different methods,
  or the two sets, can run at the same time.
- Long steps resume: if one is stopped, run the same command again.

## Before you start

| Need | Check | Why |
|---|---|---|
| uv, git | `uv --version`, `git --version` | Every step |
| ripgrep | `rg --version` | The grep baseline |
| Node 22 or later, npm | `node --version`, `npm --version` | jevgrep (`@dzhng/jevgrep` 0.8.5) |
| About 25 GB free | `df -h .` | Checkouts (10 GB) and indexes (12 GB), under `bench/work/` |
| `DREX_API_KEY` | set in the environment | drexhunt. Get one by signing in at https://console.nace.ai/dashboard and creating it under **API Keys**. About $1 for both sets |
| `OPENROUTER_API_KEY` | set in the environment | jevgrep, about $16 for both sets |

Without a key, leave its method out (see the end of the next section).

## Steps

`bench/reproduce.sh` runs steps 1 to 4 in order. To run them one by one:

1. **Questions and checkouts**: `uv run bench/prep.py` (about 10 minutes). It downloads SWE-bench Verified from
   Hugging Face and CodeScaleBench's task folders from GitHub, both at pinned revisions, and checks out every
   repository from GitHub. It must end with these four lines, and exit 0:

   ```
   swe-verified: 100 questions, the ones measured
   csb: 54 questions, the ones measured
   swe-verified: 100 of 100 questions ready
   csb: 54 of 54 questions ready
   ```

   `NOT the ones measured` means a source changed: stop and report it.

2. **The searches**, for `SET` in `swe-verified` and `csb`. Run bm25 first: it builds each checkout's index (about
   10 minutes a set), and grep and drexhunt reuse it.

   ```bash
   uv run bench/run.py SET bm25
   uv run bench/run.py SET grep
   uv run bench/run.py SET drexhunt               # about 15 minutes a set
   uv run bench/run_semble.py SET                 # its own locked environment; installs Semble 0.7.3 the first time
   python3 bench/run_jevgrep.py SET --jobs 3      # about 10 minutes a set
   ```

   Each prints one line per question (`<id> | @1 <0|1> @10 <0|1> | <seconds> ...`, with an error at the end if the
   search failed) and ends with `DONE <set> <method> <file>`. The rows go to
   `bench/work/results/<set>/<method>.jsonl`.

3. **Errors, once more**: run every command of step 2 again. Only the searches that ended in an error are asked
   again. A search that fails twice stays an error, and scores as a miss.

4. **The tables**: `python3 bench/score.py --results bench/work/results --against bench/scores.jsonl`. It prints the
   README's two tables from your rows, the notes under each, drexhunt against each method question by question, and
   then one line per set and method: how many questions score otherwise than in `bench/scores.jsonl`, with the
   first few ids.

To leave a method out, skip its command, or pass the ones you want: `bench/reproduce.sh drexhunt bm25 grep semble`.
For a quick trial first, any command of step 2 takes `--limit N` (the first N questions) or `--only ID ...`.

## What to expect

- BM25, grep and Semble call no model. Each should show `0 score otherwise`. Anything else means the checkouts or
  the tools differ: report the ids.
- drexhunt asks `drex-max-v2`. Across three runs, at most one question a set scored otherwise, and no number in the
  tables moved by more than 0.01. A few questions scoring otherwise is variation; many is worth reporting.
- jevgrep's answers vary from run to run: some questions score otherwise, and its numbers in the tables stay within
  about 0.02 of the README's.

## What to report

The two tables as `bench/score.py` printed them, the notes under each, its `score otherwise` lines, any search that
stayed an error, and what the run cost. The notes give the input tokens a search, and the Nace console and
OpenRouter show what was billed.
