# bench: the README's Track record, run again

This folder measures the two tables in the [README's Track record](../README.md#-track-record) again: it builds the
questions from the two public datasets, checks out the repositories they search, runs the five searches, and prints
the tables. `bench/scores.jsonl` holds the per-question scores the README's tables were made from, so a new run can
be compared with them question by question.

```bash
bench/reproduce.sh          # everything; needs the tools and keys below, about an hour, about $17
```

[`AGENTS.md`](AGENTS.md) gives the same run step by step, with what each step prints, for a person or a coding
agent.

| File | What it is |
|---|---|
| `reproduce.sh` | Every step in order, then the tables beside the README's scores |
| `prep.py` | Builds the question files from the datasets, checks they are the ones measured, and checks out every repository |
| `questions.py`, `pins.txt` | How the questions are made from each dataset, and the revisions, commits and checksums pinned |
| `csb-tasks.txt` | The 42 CodeScaleBench tasks |
| `run.py` | drexhunt, BM25 and grep |
| `run_semble.py` | Semble 0.7.3, in its own locked environment (`run_semble.py.lock`) |
| `run_jevgrep.py` | jevgrep 0.8.5, through OpenRouter |
| `score.py` | The README's tables from a run's rows, and how they compare with `scores.jsonl` question by question |
| `scores.jsonl` | The README's measurement: one line per question and method, with its scores, tokens, cost and time |
| `semble_grep.json` | The file globs and stop words of Semble's own grep baseline, which `grep` uses |

## What you need

- [uv](https://docs.astral.sh/uv/), git, [ripgrep](https://github.com/BurntSushi/ripgrep) (`rg`), and Node 22 or
  later with npm for jevgrep.
- About 25 GB of disk under `bench/work/`: 10 GB of checkouts and 12 GB of indexes (set `DREXHUNT_BENCH_WORK` to
  put them elsewhere).
- For drexhunt, a Nace key: sign in at https://console.nace.ai/dashboard and create one under **API Keys**, then
  `export DREX_API_KEY=nace_sk_...`. The two sets cost about $1 together.
- For jevgrep, an OpenRouter key: `export OPENROUTER_API_KEY=...`. The two sets cost about $16 together.

`bench/reproduce.sh drexhunt bm25 grep semble` leaves jevgrep out. Every step resumes when run again.

## The data

Neither dataset's text is in this repository. `prep.py` fetches both at pinned revisions and checks each question
file against the SHA-256 of the one the README was measured on.

**SWE-bench Verified**, from Hugging Face:
[princeton-nlp/SWE-bench_Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified) at revision
`c104f840`, test split.
- **The issues:** 100, sampled with `random.Random(20261117).sample(sorted(ids), 100)`.
- **Question:** the issue.
- **Answer:** the files the fix changes.
- **The right function:** the lines the fix edits pick it out, and a place is right when it holds one of them. The
  lines are numbered as before the fix: each line it removes, and the line an addition follows.
- **Checkouts:** each issue's repository at its base commit, from GitHub.

**CodeScaleBench**, from GitHub:
[sourcegraph/CodeScaleBench](https://github.com/sourcegraph/CodeScaleBench) at `21f6e82`. Its Hugging Face split
lacks five of these tasks and withholds the oracles, so it can't build these questions.
- **The tasks:** the 42 in `csb-tasks.txt`, a seeded draw of four from each of its 11 org suites. Only tasks whose
  repositories still clone and hold at most 100,000 files were drawn.
- **Question:** the task statement: its title, "Your Task" and "Context", without the output format.
- **Answer:** the oracle's list of files.
- **Searches:** a task's files can sit in more than one repository, so there is one search for each repository that
  holds some. drexhunt searches one repository at a time.
- **Checkouts:** each repository is the task's snapshot on [github.com/sg-evals](https://github.com/sg-evals), at the
  commit `pins.txt` pins.

Every search gets the question cut at 4,000 characters.

## What to expect

- **BM25, grep and Semble** call no model. They rank the same on every run, so you get the README's numbers
  exactly.
- **drexhunt** asks System 1 on `drex-max-v2`, named outright because the `drex-latest` alias that the command uses
  moves to newer models (`SYSTEM1_MODEL` picks another).
  - Run three times on 15 December 2026, no number in the tables moved by more than 0.01.
  - Question by question, the runs differed on one SWE-bench issue, found in one run and missed in two, and on one
    CodeScaleBench search whose NDCG@10 moved by 0.01.
- **jevgrep** asks its model through OpenRouter, and its answers vary a little.
  - Run twice on 15 December 2026, no number in the tables moved by more than 0.02.
  - Each search starts with an empty jg cache. A cache kept across questions would answer some asks from earlier
    searches and make a search look cheaper than it is.

## The rows and the scores

A run's rows go to `bench/work/results/<set>/<method>.jsonl`, one JSON line per search, appended as it ends:
- **All methods:** `{id, attempt, files, places, secs, ...}`.
  - `files` is the ranking, best first, up to 100.
  - `places` holds up to 30 `[path, start line, end line, key]` entries, in the method's order.
- **Retries:** a question asked twice has two lines, and its clean one counts.
- **drexhunt rows** add the model, its asks, tokens, and `unanswered`, the asks that got no answer.
- **jevgrep rows** add:
  - `exit` and `issues`: exit 2, with what jg reported, when a search ended incomplete;
  - its requests and tokens;
  - `usd`, as OpenRouter billed it.

A drexhunt search's cost is its input tokens at `drex-max-v2`'s $0.04 per 1M, with output free.
`python3 bench/score.py --results DIR --save FILE` writes a run's scores in the form of `scores.jsonl`.

## Sources

The questions are made from [SWE-bench Verified](https://github.com/SWE-bench/SWE-bench) (MIT) and
[CodeScaleBench](https://github.com/sourcegraph/CodeScaleBench) (Apache-2.0). `semble_grep.json` is from
[Semble](https://github.com/MinishLab/semble)'s `benchmarks/token_efficiency.py`. The repositories checked out stay
under their own licenses.

For questions or support, reach out in the Nace Discord: https://discord.com/invite/nace-ai
