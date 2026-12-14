<a href="https://nace.ai"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/drexbite-hero-dark.gif">
  <img src="docs/assets/drexbite-hero-light.gif" alt="Drexbite, by Nace.AI: drexbite your code so your agent doesn't have to. Drex, a pixel T-rex, sits by the Drexbite wordmark while drexbite searches its own repository for where a search decides which branches to keep and which to close unopened. The search walks from the repository to folders, groups, files and functions. Along each level Drex hops over the branches that were kept, which stay whole, and devours the ones that were closed, a bite at a time. It hands the agent six line ranges: survivors, Cascade.open_node, Cascade.descend and Cascade.chunks in search.py, build in tree.py and search_code in standalone.py, after 23 asks. The walk is scripted; the places are the ones a real search returned. On SWE-bench Verified, drexbite puts the right file first for 0.86 of issues, at $0.006 a search.">
</picture></a>

[![Discord: nace-ai](https://img.shields.io/badge/-nace--ai-0c9c78?labelColor=12120f&style=flat-square&logo=discord&logoColor=white)](https://discord.com/invite/nace-ai)
[![X: @NaceAI](https://img.shields.io/badge/-%40NaceAI-0c9c78?labelColor=12120f&style=flat-square&logo=x&logoColor=white)](https://x.com/NaceAI)
[![LinkedIn: Nace AI](https://img.shields.io/badge/-Nace_AI-0c9c78?labelColor=12120f&style=flat-square&logo=data:image/svg%2Bxml;base64,PHN2ZyByb2xlPSJpbWciIHZpZXdCb3g9IjAgMCAyNCAyNCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48dGl0bGU%2BTGlua2VkSW48L3RpdGxlPjxwYXRoIGZpbGw9IndoaXRlIiBkPSJNMjAuNDQ3IDIwLjQ1MmgtMy41NTR2LTUuNTY5YzAtMS4zMjgtLjAyNy0zLjAzNy0xLjg1Mi0zLjAzNy0xLjg1MyAwLTIuMTM2IDEuNDQ1LTIuMTM2IDIuOTM5djUuNjY3SDkuMzUxVjloMy40MTR2MS41NjFoLjA0NmMuNDc3LS45IDEuNjM3LTEuODUgMy4zNy0xLjg1IDMuNjAxIDAgNC4yNjcgMi4zNyA0LjI2NyA1LjQ1NXY2LjI4NnpNNS4zMzcgNy40MzNjLTEuMTQ0IDAtMi4wNjMtLjkyNi0yLjA2My0yLjA2NSAwLTEuMTM4LjkyLTIuMDYzIDIuMDYzLTIuMDYzIDEuMTQgMCAyLjA2NC45MjUgMi4wNjQgMi4wNjMgMCAxLjEzOS0uOTI1IDIuMDY1LTIuMDY0IDIuMDY1em0xLjc4MiAxMy4wMTlIMy41NTVWOWgzLjU2NHYxMS40NTJ6TTIyLjIyNSAwSDEuNzcxQy43OTIgMCAwIC43NzQgMCAxLjcyOXYyMC41NDJDMCAyMy4yMjcuNzkyIDI0IDEuNzcxIDI0aDIwLjQ1MUMyMy4yIDI0IDI0IDIzLjIyNyAyNCAyMi4yNzFWMS43MjlDMjQgLjc3NCAyMy4yIDAgMjIuMjIyIDBoLjAwM3oiLz48L3N2Zz4%3D)](https://www.linkedin.com/company/nace-ai/)

[How it bites](#-how-it-bites) · [Bite force](#-bite-force) · [Quick start](#-feed-it) ·
[Give your agent teeth](#-give-your-agent-teeth) · [Support](#-support)

Ask an agent where something happens in a repository, and it usually starts with `grep`. That can return hundreds of
hits, so it opens a dozen files and spends tens of thousands of tokens on code it didn't need. drexbite skips that:
ask it in words, and it returns the few places that answer, each with the exact lines to read.

## 🦷 How it bites

drexbite turns a repository into a tree of cards: folders, groups of files that import each other, files, and then
their classes and functions. A search walks that tree from the top, a bite at a time. At each level, a small, fast
decision model (System 1) is asked which cards hold what the question is about. Only those are opened, and everything
else stays closed. At the bottom, drexbite ranks the places it found and gives each one the `read` call that opens it.

- **Ask in words.** The question's words don't need to appear in the code. The search below finds `survivors`, a
  name the question never uses.
- **It finds where things live**: where something is defined or done, or where you'd change it. Symbols, sections
  and config keys, not every file that mentions them.
- **The index is free.** Building it calls no model. Each search refreshes it first, and rereads only the files that
  changed.
- **It doesn't bite what it can't chew.** A command (`git log -5`), a path (`src/app.py`) or a folder of PDFs is
  refused with a hint, before any model is asked.

Here is the real run behind the animation at the top, on this repository (41 files, 23 asks). The animation's walk
and scores are scripted; the places it hands over are these:

```console
$ drexbite search "Where does a search decide which branches to keep and which to close unopened?"
Places for: Where does a search decide which branches to keep and which to close unopened?
1. src/drexbite/locate/search.py  def survivors(scored: list[tuple[str, float]], gap: float, keep_max: int) -> list[tuple[str, float]] (187-194); 5 more here: async def Cascade.open_node(self, node: Node, within: set[str]) -> list[tuple[Node, float]] (366-379), async def Cascade.descend(self, within: set[str], hits: list[Hit] | None=None) -> None (393-463), async def Cascade.chunks(self, within: set[str], scope: str | None) -> tuple[list[tuple[str, Chunk, float]], dict[tuple[str, str], float], list[tuple[str, Chunk, float]]] (605-637)  [0.92]
   read src/drexbite/locate/search.py offset=172 limit=38
2. src/drexbite/locate/tree.py  def build(paths: list[str], adj: Affinity) -> dict[str, Node] (316-485)  [0.28]
   read src/drexbite/locate/tree.py offset=301 limit=200
3. src/drexbite/standalone.py  async def search_code(question: str, root: Path, decider: Decider, *, scope: str | None=None, quiet: bool=False, trace: TraceSink | None=None, progress: wi.ProgressFn | None=None) -> str (58-86)  [0.23]
   read src/drexbite/standalone.py offset=43 limit=59
```

## 📊 Bite force

How often the first result, or one of the first few, is the right place. drexbite is measured against
[jevgrep](https://github.com/dzhng/jevgrep), which also asks a decision model, and three searches that call no
model: [Semble](https://github.com/MinishLab/semble), BM25 and grep. No agent is in the loop. Each search gets a
question, and the files it ranks are checked against the known answer.

**[SWE-bench Verified](https://www.swebench.com/), 100 issues across 11 Python repositories.** The question is the
issue. The answer is the files the fix changed, and the right function is one that holds a changed line.

| | drexbite | jevgrep | Semble | BM25 | grep |
|---|---|---|---|---|---|
| **Right file first** | **0.86** | 0.80 | 0.37 | 0.18 | 0.10 |
| Right file in the top 3 | 0.89 | 0.90 | 0.60 | 0.37 | 0.22 |
| Right file in the top 5 | 0.89 | 0.91 | 0.70 | 0.49 | 0.27 |
| Right file in the top 10 | 0.92 | 0.94 | 0.78 | 0.57 | 0.40 |
| Every changed file in the top 10 | 0.85 | 0.87 | 0.71 | 0.50 | 0.31 |
| NDCG@10 | 0.86 | 0.85 | 0.55 | 0.35 | 0.21 |
| **Right function first** | **0.63** | 0.35 | 0.12 | 0.13 | 0.13 |
| Right function in the top 5 | 0.82 | 0.78 | 0.20 | 0.30 | 0.22 |
| Right function in the top 10 | 0.85 | 0.81 | 0.28 | 0.36 | 0.30 |
| Model cost a search | $0.006 | $0.09 | none | none | none |

**[CodeScaleBench](https://github.com/sourcegraph/CodeScaleBench), 54 searches over 42 of its tasks**, one search for
each repository that holds files of a task's oracle. The question is the task statement. The answer is the oracle's
list of files, six a search on average.

| | drexbite | jevgrep | Semble | BM25 | grep |
|---|---|---|---|---|---|
| **An oracle file first** | **0.65** | 0.54 | 0.28 | 0.30 | 0.11 |
| An oracle file in the top 5 | 0.78 | 0.80 | 0.65 | 0.52 | 0.39 |
| An oracle file in the top 10 | 0.81 | 0.83 | 0.72 | 0.69 | 0.46 |
| Share of the oracle's files in the top 10 | 0.54 | 0.52 | 0.39 | 0.36 | 0.20 |
| NDCG@10 | 0.56 | 0.52 | 0.35 | 0.30 | 0.16 |
| Model cost a search | $0.006 | $0.11 | none | none | none |

A drexbite search sent its decision model (`drex-latest`) about 160k input tokens, $0.006 at $0.04 per 1M input
tokens with output free. A jevgrep search sent its model (`typesafe/jev-1.13`) 2.2M input tokens on SWE-bench
and 2.7M on CodeScaleBench, as OpenRouter billed them. Semble, BM25 and grep run locally and free.

- drexbite is 0.2.0 and jevgrep 0.8.5, both measured on 10 December 2026. Semble, BM25 and grep were measured on
  17 November 2026, on the same questions and checkouts.
- jevgrep is `jg "question" root` with its defaults, through OpenRouter. Its ranking is the file list it prints
  first, and its functions are the source excerpts it hands over. Seven of its 54 CodeScaleBench searches stopped at
  one of its own default limits and are scored on what they printed.
- Semble is 0.7.3 with its defaults, over source code.
- BM25 is drexbite's own keyword stage, before the decision model judges anything.
- grep is the question's keywords through ripgrep, files ranked by how many of them they contain, as Semble's own
  benchmark runs it.
- Every search gets the question cut at 4,000 characters.

## 🍖 Feed it

The quick start, in three steps.

**1. Get a Nace API key.** Sign in at [console.nace.ai/dashboard](https://console.nace.ai/dashboard), open
**API Keys** and click **Create key**. The key is shown once, so copy it then. Signing in creates your account,
and a new account gets $5 of signup balance, as the [Quickstart](https://console.nace.ai/docs/drex/quickstart)
explains.

**2. Install drexbite and give it the key:**

```bash
uv tool install "drexbite[mcp] @ git+https://github.com/nace-ai/drexbite"
export SYSTEM1_API_KEY="nace_sk_..."   # the key from step 1; DREX_API_KEY also works
```

**3. Ask, from inside a repository:**

```bash
drexbite search "where are failed tool calls retried"
```

System 1 can be any `/systemone` endpoint. By default it's the Nace console's `drex-latest`. To use another one, set:

- `SYSTEM1_BASE_URL`, such as `https://openrouter.ai/api/v1` for OpenRouter's Decisions API;
- `SYSTEM1_MODEL`, with fallback models after commas.

Other commands:

- `drexbite search "…" --scope src/billing` searches one folder or file.
- `drexbite search "…" --jsonl` prints the walk as JSON lines as it goes, then the result, for a harness that draws
  the search.
- `drexbite files` shows what a search can send, without a key or a request (below).
- `drexbite index` builds or refreshes the index ahead of time, and `drexbite index --clean` rebuilds it from
  nothing.
- `drexbite skill` installs the agent skill (see [Give your agent teeth](#-give-your-agent-teeth)).

The index lives in `.intern/` at the repository's root, where Intern keeps its own, so Intern and any other agent
working in the same repository share one index.

### Reading a ranking

```text
Places for: where is the invoice total computed
1. pkg/billing.py  def invoice_total(lines) (1-3)  [0.91]
   read pkg/billing.py offset=1 limit=18
2. tests/test_billing.py  def test_invoice_total() (4-9)  [0.40, test]
   read tests/test_billing.py offset=1 limit=20
Files: pkg/billing.py 0.91, tests/test_billing.py 0.40
AGENTS.md over these files, to read before changing them: AGENTS.md, pkg/AGENTS.md
```

- The number in brackets is System 1's estimate that the place holds what the question asks for.
- A label after it says what the file is, by its path: `test`, `fixture`, `example`, `docs` or `config`. Source code
  has no label.
- The last line names the `AGENTS.md` files in the root and in the folders above the returned files.
- When System 1 did not answer some asks (an HTTP error, a timeout, a lost connection), the ranking still prints and
  ends with `Incomplete: System 1 did not answer 3 of 41 asks (2 timeout, 1 HTTP 503); …`, followed by the first
  error. The cards in those asks went unjudged, so a place may be missing.

Exit codes:

| Code | Meaning |
|---|---|
| 0 | The search finished: places found, or nothing found and the output says so. A walk that stopped at its budgets still exits 0. |
| 1 | System 1 did not answer some asks (the ranking says `Incomplete`), or answered none (no ranking; the error is on stderr). |
| 2 | A usage or setup problem: no key, not a directory, too many files. |

The cost goes to stderr as `(<asks> asks, $<cost>)`, followed by any failed requests by kind.

### What leaves your machine

The index stays on your machine. A search sends the decision model the question, plus the cards and passages it
judges along the way: folder and file summaries, names of classes and functions, and the text of the parts it
opens. Point `SYSTEM1_BASE_URL` at an endpoint you trust with your code.

To see what a search can draw from before it runs, use `drexbite files`. It needs no key and sends nothing:

```console
$ drexbite files
Files for: /home/me/drexbite (a git work tree: the files git sees)
Indexed, what a search can judge: 38 files, 522.6 KiB. A search sends System 1 the question and, of these, only the cards it judges (folder and file summaries, names of classes and functions) and the text of the parts it opens. Nothing was sent to make this list.
By folder:
- (not in a subfolder) 5 files, 259.6 KiB
- src/ 20 files, 215.2 KiB
- pi/ 3 files, 20.2 KiB
- tests/ 4 files, 20.1 KiB
- skills/ 1 file, 4.5 KiB
- .codex-plugin/ 1 file, 1.2 KiB
- .claude-plugin/ 2 files, 1.0 KiB
- .github/ 1 file, 534 bytes
- .agents/ 1 file, 340 bytes
Left out:
- 7 git-ignored (a folder counts once)
- 2 binary (images, PDFs, archives, ...): no text to read
- 1 empty, or not a regular file
- 1 hidden (the name starts with a dot)
End files.
```

`--scope src` counts one folder, and `--list` lists every file indexed.

Every request names drexbite and its version in `X-Nace-Client` and `User-Agent`. When drexbite runs under a coding
agent, `X-Nace-Agent` also names that agent (from `AI_AGENT`, or the variable the agent sets, such as `CLAUDECODE` or
`CODEX_THREAD_ID`).

## 🔌 Give your agent teeth

Install the command first ([Feed it](#-feed-it)), with `SYSTEM1_API_KEY` set where the agent runs. Then give the
agent the skill. The skill tells the agent when to search, to read the returned places before searching again, and
what to do with an incomplete result.

| Agent | Install | What it adds |
|---|---|---|
| pi | `pi install git:github.com/nace-ai/drexbite` | A `drexbite` tool that draws the walk under the call as it runs, plus the skill |
| Claude Code | `claude plugin marketplace add nace-ai/drexbite`, then `claude plugin install drexbite@drexbite` | The skill; the agent runs `drexbite search` |
| Codex | `codex plugin marketplace add nace-ai/drexbite`, then `codex plugin add drexbite@drexbite` | The skill; the agent runs `drexbite search` |
| Any other agent with skills (OpenCode, Cursor, Gemini CLI, ...) | `drexbite skill` | The skill, through the [skills CLI](https://github.com/vercel-labs/skills) (needs Node.js 22.20+) |

`drexbite skill` installs the skill that ships with the installed command, so the two always match. It asks which
agents to install for. Pass `--agent claude-code` (repeatable) to choose them, `--global` to install for your user
instead of this project, and `--yes` to skip the questions.

One repository serves every agent: `skills/drexbite/SKILL.md` is the skill, `.claude-plugin/` and `.codex-plugin/`
(with `.agents/plugins/`) are the Claude Code and Codex plugin manifests, and `package.json` with `pi/` is the pi
package. Only pi gets its own code, because only pi lets a tool draw its own output. Claude Code and Codex show the
command's text.

### Over MCP

`drexbite mcp` serves a `drexbite` tool over stdio, for the repository it starts in. The tool takes a `question` and an
optional `scope`. It needs the `mcp` extra (`drexbite[mcp]`). For example, in Claude Code:

```bash
claude mcp add drexbite -e SYSTEM1_API_KEY=$SYSTEM1_API_KEY -- drexbite mcp
```

Codex, Cursor and any other MCP client add it the same way.

### As a library

```python
import asyncio
from pathlib import Path

from drexbite.standalone import search_code
from drexbite.systemone import SystemOne

print(asyncio.run(search_code("where is the invoice total computed", Path("."), SystemOne.from_env())))
```

The engine asks System 1 through `drexbite.decisions.Decider`, which has `name`, `max_state_tokens`, `usage` and
`ask(purpose, state, questions)`. Pass your own Decider to use another client.

## 🛠️ Development

```bash
uv sync --all-extras
uv run ruff check && uv run ruff format --check && uv run pyright && uv run pytest
npm test    # the pi view
```

To try the pi extension from a checkout, run `pi -e ./pi/index.ts` with `DREXBITE_BIN=.venv/bin/drexbite`.

## 💬 Support

For questions or support, reach out in the Nace Discord: https://discord.com/invite/nace-ai

For releases and news, follow Nace on [X](https://x.com/NaceAI) and [LinkedIn](https://www.linkedin.com/company/nace-ai/).

[![Discord: join the chat](https://img.shields.io/badge/Discord-join_the_chat-0c9c78?labelColor=12120f&style=for-the-badge&logo=discord&logoColor=white)](https://discord.com/invite/nace-ai)
[![Follow @NaceAI on X](https://img.shields.io/badge/Follow-%40NaceAI-0c9c78?labelColor=12120f&style=for-the-badge&logo=x&logoColor=white)](https://x.com/NaceAI)
[![Follow Nace AI on LinkedIn](https://img.shields.io/badge/Follow-Nace_AI-0c9c78?labelColor=12120f&style=for-the-badge&logo=data:image/svg%2Bxml;base64,PHN2ZyByb2xlPSJpbWciIHZpZXdCb3g9IjAgMCAyNCAyNCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48dGl0bGU%2BTGlua2VkSW48L3RpdGxlPjxwYXRoIGZpbGw9IndoaXRlIiBkPSJNMjAuNDQ3IDIwLjQ1MmgtMy41NTR2LTUuNTY5YzAtMS4zMjgtLjAyNy0zLjAzNy0xLjg1Mi0zLjAzNy0xLjg1MyAwLTIuMTM2IDEuNDQ1LTIuMTM2IDIuOTM5djUuNjY3SDkuMzUxVjloMy40MTR2MS41NjFoLjA0NmMuNDc3LS45IDEuNjM3LTEuODUgMy4zNy0xLjg1IDMuNjAxIDAgNC4yNjcgMi4zNyA0LjI2NyA1LjQ1NXY2LjI4NnpNNS4zMzcgNy40MzNjLTEuMTQ0IDAtMi4wNjMtLjkyNi0yLjA2My0yLjA2NSAwLTEuMTM4LjkyLTIuMDYzIDIuMDYzLTIuMDYzIDEuMTQgMCAyLjA2NC45MjUgMi4wNjQgMi4wNjMgMCAxLjEzOS0uOTI1IDIuMDY1LTIuMDY0IDIuMDY1em0xLjc4MiAxMy4wMTlIMy41NTVWOWgzLjU2NHYxMS40NTJ6TTIyLjIyNSAwSDEuNzcxQy43OTIgMCAwIC43NzQgMCAxLjcyOXYyMC41NDJDMCAyMy4yMjcuNzkyIDI0IDEuNzcxIDI0aDIwLjQ1MUMyMy4yIDI0IDI0IDIzLjIyNyAyNCAyMi4yNzFWMS43MjlDMjQgLjc3NCAyMy4yIDAgMjIuMjIyIDBoLjAwM3oiLz48L3N2Zz4%3D)](https://www.linkedin.com/company/nace-ai/)

## 📜 License

The Nace AI Open RAIL-M license: see [LICENSE](LICENSE).
