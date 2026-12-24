<a href="https://nace.ai"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/nace-ai/drexhunt/main/docs/assets/drexhunt-hero-dark.gif">
  <img src="https://raw.githubusercontent.com/nace-ai/drexhunt/main/docs/assets/drexhunt-hero-light.gif" alt="Drexhunt, by Nace.AI: Drex hunts your code, so your agent doesn't have to. A real drexhunt search, replayed: asked of psf/requests where the password is dropped when a redirect goes to another site. On the left, the tree the search walks, grown a level at a time: folders open onto files and files onto their parts, and each closed branch stays one dimmed row, with a tile for each file under it that is never opened. On the right, what Drex, the decision model, is asked at each step, on a track a pixel T-rex runs along. 1, which folders hold the answer: src/requests 0.96 and docs 0.27 are kept, tests, .github and the root files are closed, 68 files. 2, which files: sessions.py 0.97, authentication.rst 0.94, faq.rst 0.92, utils.py 0.41 and auth.py 0.41 are kept, 5 files still in play. 3, which parts of those files: rebuild_auth 0.97, urldefragauth 0.95, should_strip_auth 0.76 and three more. 4, the best parts' text is read, which moves their scores: should_strip_auth rises to 0.91, send falls to 0.41. 5, three votes compare the top files, and all put sessions.py first, near 0.9. 6, four places for the agent: rebuild_auth in src/requests/sessions.py, lines 282 to 300, 0.96, with its read call and line 295, del headers Authorization; then urldefragauth 0.82, Basic Authentication 0.77 and handle_redirect 0.57. 28 asks, 170 cards judged, 4 of 111 files opened, 3.2 seconds, 45 thousand tokens, about $0.002. rebuild_auth never says password; grep for password, redirect and site returns 326 lines in 21 files.">
</picture></a>

[![On pi.dev, with its downloads a month](https://img.shields.io/npm/dm/%40nace-ai%2Fdrexhunt?label=pi.dev&labelColor=12120f&color=0c9c78&style=flat-square)](https://pi.dev/packages/@nace-ai/drexhunt)
[![Discord: nace-ai](https://img.shields.io/badge/-nace--ai-0c9c78?labelColor=12120f&style=flat-square&logo=discord&logoColor=white)](https://discord.com/invite/nace-ai)
[![X: @NaceAI](https://img.shields.io/badge/-%40NaceAI-0c9c78?labelColor=12120f&style=flat-square&logo=x&logoColor=white)](https://x.com/NaceAI)
[![LinkedIn: Nace AI](https://img.shields.io/badge/-Nace_AI-0c9c78?labelColor=12120f&style=flat-square&logo=data:image/svg%2Bxml;base64,PHN2ZyByb2xlPSJpbWciIHZpZXdCb3g9IjAgMCAyNCAyNCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48dGl0bGU%2BTGlua2VkSW48L3RpdGxlPjxwYXRoIGZpbGw9IndoaXRlIiBkPSJNMjAuNDQ3IDIwLjQ1MmgtMy41NTR2LTUuNTY5YzAtMS4zMjgtLjAyNy0zLjAzNy0xLjg1Mi0zLjAzNy0xLjg1MyAwLTIuMTM2IDEuNDQ1LTIuMTM2IDIuOTM5djUuNjY3SDkuMzUxVjloMy40MTR2MS41NjFoLjA0NmMuNDc3LS45IDEuNjM3LTEuODUgMy4zNy0xLjg1IDMuNjAxIDAgNC4yNjcgMi4zNyA0LjI2NyA1LjQ1NXY2LjI4NnpNNS4zMzcgNy40MzNjLTEuMTQ0IDAtMi4wNjMtLjkyNi0yLjA2My0yLjA2NSAwLTEuMTM4LjkyLTIuMDYzIDIuMDYzLTIuMDYzIDEuMTQgMCAyLjA2NC45MjUgMi4wNjQgMi4wNjMgMCAxLjEzOS0uOTI1IDIuMDY1LTIuMDY0IDIuMDY1em0xLjc4MiAxMy4wMTlIMy41NTVWOWgzLjU2NHYxMS40NTJ6TTIyLjIyNSAwSDEuNzcxQy43OTIgMCAwIC43NzQgMCAxLjcyOXYyMC41NDJDMCAyMy4yMjcuNzkyIDI0IDEuNzcxIDI0aDIwLjQ1MUMyMy4yIDI0IDI0IDIzLjIyNyAyNCAyMi4yNzFWMS43MjlDMjQgLjc3NCAyMy4yIDAgMjIuMjIyIDBoLjAwM3oiLz48L3N2Zz4%3D)](https://www.linkedin.com/company/nace-ai/)

[How it hunts](#-how-it-hunts) · [Track record](#-track-record) · [Quick start](#-set-it-loose) ·
[Take your agent hunting](#-take-your-agent-hunting) · [Support](#-support)

Ask an agent where something happens in a repository, and it usually starts with `grep`. That can return hundreds of
hits, so it opens a dozen files and spends tens of thousands of tokens on code it didn't need. drexhunt skips that:
ask it in words, and it returns the few places that answer, each with the exact lines to read.

<img src="https://raw.githubusercontent.com/nace-ai/drexhunt/main/docs/assets/drexhunt-pi-demo.gif" width="100%" alt="A live run of drexhunt in pi, on psf/requests. The user asks where the password is dropped when a redirect goes to another site, in one or two sentences. The agent calls the drexhunt tool, which draws its search as it walks: the repository's folders, files and functions, each scored by Drex, through the descend, parts, read and compare phases. It is ranked in 3.5 seconds after 47 asks, with SessionRedirectMixin.rebuild_auth in src/requests/sessions.py first at 0.97. The agent reads lines 127-157 and 282-300 of that file and answers: rebuild_auth deletes the Authorization header when should_strip_auth says the redirect goes to a different host, or to a different scheme or port other than an http to https upgrade on the default ports.">

A real run in [pi](https://pi.dev) on [psf/requests](https://github.com/psf/requests) 2.32.3. The search plays at its
real speed; the waits for the agent's own model are cut short.

## 🐾 How it hunts

drexhunt turns a repository into a tree of cards: folders, groups of files that import each other, files, and then
their classes and functions. A search tracks its way down that tree from the top, one level at a time. At each level, a small, fast
decision model (System 1) is asked which cards hold what the question is about. Only those are opened, and everything
else stays closed. At the bottom, drexhunt ranks the places it found and gives each one the `read` call that opens it.
By default System 1 is Drex (`drex-latest`, now Drex Max v2), Nace's decision model and a top-3 decision model in the
world right now, as [Artificial Analysis](https://x.com/ArtificialAnlys/status/2132500597731676480) ranks it.

- **Ask in words.** The question's words don't need to appear in the code. The search below finds `rebuild_auth`,
  which never says "password".
- **It finds where things live**: where something is defined or done, or where you'd change it. Symbols, sections
  and config keys, not every file that mentions them.
- **The index is free.** Building it calls no model. Each search refreshes it first, and rereads only the files that
  changed.
- **It doesn't chase what it can't catch.** A command (`git log -5`), a path (`src/app.py`) or a folder of PDFs is
  refused with a hint, before any model is asked.

The animation at the top replays a real run, on [psf/requests](https://github.com/psf/requests) 2.32.3 (111 files,
28 asks, 3.2 s): its tree, probabilities, cuts and votes are the run's own trace (`drexhunt search --jsonl`), and
these are the places it printed:

```console
$ drexhunt search "Where is the password dropped when a redirect goes to another site?"
Places for: Where is the password dropped when a redirect goes to another site?
1. src/requests/sessions.py  def SessionRedirectMixin.rebuild_auth(self, prepared_request, response) (282-300); 2 more here: def SessionRedirectMixin.should_strip_auth(self, old_url, new_url) (127-157), def Session.send(self, request, **kwargs) (673-748)  [0.96]
   read src/requests/sessions.py offset=267 limit=49
2. src/requests/utils.py  def urldefragauth(url) (1064-1078)  [0.82]
   read src/requests/utils.py offset=1049 limit=45
3. docs/user/authentication.rst  Basic Authentication (13-145); 1 more here: Authentication (3-145)  [0.77, docs]
   read docs/user/authentication.rst offset=1 limit=160
4. src/requests/auth.py  def HTTPDigestAuth.handle_redirect(self, r, **kwargs) (236-239); 2 more here: class HTTPDigestAuth(AuthBase) (107-314), def HTTPDigestAuth.__call__(self, r) (285-303)  [0.57]
   read src/requests/auth.py offset=221 limit=34
```

## 📊 Track record

How often the first result, or one of the first few, is the right place. drexhunt is measured against
[jevgrep](https://github.com/dzhng/jevgrep), which also asks a decision model, and three searches that call no
model: [Semble](https://github.com/MinishLab/semble), BM25 and grep. No agent is in the loop. Each search gets a
question, and the files it ranks are checked against the known answer.

> **Run it yourself.** Everything behind these tables is in [`bench/`](bench/README.md): the scripts, the dataset
> revisions they pin and the per-question scores. `bench/reproduce.sh` runs the whole benchmark from the public datasets and
> compares your run with these tables question by question. [`bench/AGENTS.md`](bench/AGENTS.md) has the full
> instructions for a complete reproduction, step by step, for you or your coding agent.

**[SWE-bench Verified](https://www.swebench.com/), 100 issues across 11 Python repositories.** The question is the
issue. The answer is the files the fix changed, and the right function is one that holds a changed line.

| | drexhunt | jevgrep | Semble | BM25 | grep |
|---|---|---|---|---|---|
| **Right file first** | **0.87** | 0.79 | 0.37 | 0.18 | 0.10 |
| Right file in the top 3 | 0.91 | 0.91 | 0.60 | 0.37 | 0.22 |
| Right file in the top 5 | 0.91 | 0.92 | 0.70 | 0.49 | 0.27 |
| Right file in the top 10 | 0.93 | 0.94 | 0.78 | 0.57 | 0.40 |
| Every changed file in the top 10 | 0.86 | 0.86 | 0.71 | 0.50 | 0.31 |
| NDCG@10 | 0.87 | 0.84 | 0.55 | 0.35 | 0.21 |
| **Right function first** | **0.64** | 0.34 | 0.12 | 0.13 | 0.13 |
| Right function in the top 5 | 0.83 | 0.78 | 0.20 | 0.30 | 0.22 |
| Right function in the top 10 | 0.89 | 0.80 | 0.28 | 0.36 | 0.30 |
| Model cost a search | $0.006 | $0.09 | none | none | none |

**[CodeScaleBench](https://github.com/sourcegraph/CodeScaleBench), 54 searches over 42 of its tasks**, one search for
each repository that holds files of a task's oracle. The question is the task statement. The answer is the oracle's
list of files, six a search on average.

| | drexhunt | jevgrep | Semble | BM25 | grep |
|---|---|---|---|---|---|
| **An oracle file first** | **0.65** | 0.56 | 0.28 | 0.30 | 0.11 |
| An oracle file in the top 5 | 0.80 | 0.78 | 0.65 | 0.52 | 0.39 |
| An oracle file in the top 10 | 0.87 | 0.83 | 0.72 | 0.69 | 0.46 |
| Share of the oracle's files in the top 10 | 0.58 | 0.51 | 0.39 | 0.36 | 0.20 |
| NDCG@10 | 0.58 | 0.52 | 0.35 | 0.30 | 0.16 |
| Model cost a search | $0.006 | $0.11 | none | none | none |

A drexhunt search sent its decision model (`drex-max-v2`) about 150k input tokens, $0.006 at $0.04 per 1M input
tokens with output free. A jevgrep search sent its model (`typesafe/jev-1.13`) 2.2M input tokens on SWE-bench
and 2.7M on CodeScaleBench, as OpenRouter billed them. Semble, BM25 and grep run locally and free.

- All five were measured on 15 December 2026: drexhunt 0.4.0 on `drex-max-v2`, the model `drex-latest` serves, and
  jevgrep 0.8.5. Run three times, drexhunt's numbers moved by 0.01 at most. Semble, BM25 and grep call no model and
  rank the same every run.
- jevgrep is `jg "question" root` with its defaults, through OpenRouter. Its ranking is the file list it prints
  first, and its functions are the source excerpts it hands over. Each search starts with an empty cache. Ten of its
  54 CodeScaleBench searches ended incomplete: four at its limit of 1,000 requests, three with no confident match
  within its navigation budget, and three that skipped files over 1 MB. They are scored on what they printed.
- Semble is 0.7.3 with its defaults, over source code.
- BM25 is drexhunt's own keyword stage, before the decision model judges anything.
- grep is the question's keywords through ripgrep, files ranked by how many of them they contain, as Semble's own
  benchmark runs it.
- Every search gets the question cut at 4,000 characters.

## 🦖 Set it loose

The quick start, in three steps.

**1. Get a Nace API key.** Sign in at [console.nace.ai/dashboard](https://console.nace.ai/dashboard), open
**API Keys** and click **Create key**. The key is shown once, so copy it then. Signing in creates your account,
and a new account gets $5 of signup balance, as the [Quickstart](https://console.nace.ai/docs/drex/quickstart)
explains.

**2. Install drexhunt and give it the key:**

```bash
uv tool install "drexhunt[mcp]"
export SYSTEM1_API_KEY="nace_sk_..."   # the key from step 1; DREX_API_KEY also works
```

drexhunt was named drexbite until 0.4.0. If you installed it then, run `uv tool uninstall drexbite` first, and
reinstall the agent skill or plugin under the new name.

**3. Ask, from inside a repository:**

```bash
drexhunt search "where are failed tool calls retried"
```

System 1 can be any `/systemone` endpoint. By default it's the Nace console's `drex-latest`. To use another one, set:

- `SYSTEM1_BASE_URL`, such as `https://openrouter.ai/api/v1` for OpenRouter's Decisions API;
- `SYSTEM1_MODEL`, with fallback models after commas.

Other commands:

- `drexhunt search "…" --scope src/billing` searches one folder or file.
- `drexhunt search "…" --jsonl` prints the walk as JSON lines as it goes, then the result, for a harness that draws
  the search.
- `drexhunt files` shows what a search can send, without a key or a request (below).
- `drexhunt index` builds or refreshes the index ahead of time, and `drexhunt index --clean` rebuilds it from
  nothing.
- `drexhunt skill` installs the agent skill (see [Take your agent hunting](#-take-your-agent-hunting)).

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

To see what a search can draw from before it runs, use `drexhunt files`. It needs no key and sends nothing:

```console
$ drexhunt files
Files for: /home/me/drexhunt (a git work tree: the files git sees)
Indexed, what a search can judge: 42 files, 569.9 KiB. A search sends System 1 the question and, of these, only the cards it judges (folder and file summaries, names of classes and functions) and the text of the parts it opens. Nothing was sent to make this list.
By folder:
- (not in a subfolder) 5 files, 263.2 KiB
- src/ 20 files, 216.2 KiB
- docs/ 4 files, 41.5 KiB
- tests/ 4 files, 20.7 KiB
- pi/ 3 files, 20.6 KiB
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

Every request names drexhunt and its version in `X-Nace-Client` and `User-Agent`. When drexhunt runs under a coding
agent, `X-Nace-Agent` also names that agent (from `AI_AGENT`, or the variable the agent sets, such as `CLAUDECODE`,
`CODEX_THREAD_ID`, `GOOSE_TERMINAL` or `FREEHAND_SESSION`).

## 🔌 Take your agent hunting

Install the command first ([Set it loose](#-set-it-loose)), with `SYSTEM1_API_KEY` set where the agent runs. Then add
drexhunt to the agent with the line from the table. The skill tells the agent when to search, to read the returned
places before searching again, and what to do with an incomplete result. Where an agent would leave a skill unread,
it gets a `drexhunt` tool and the same guidance in its prompt instead. In every agent below, the agent searched with
drexhunt on its own, without being told to.

| Agent | Install | What it adds |
|---|---|---|
| [pi](https://pi.dev) | `pi install npm:@nace-ai/drexhunt` ([pi.dev](https://pi.dev/packages/@nace-ai/drexhunt)) | A `drexhunt` tool that draws the walk under the call as it runs, plus the skill |
| [OpenCode](https://opencode.ai) | OpenCode 2: `opencode plugin add @nace-ai/drexhunt`, or `"plugins": ["@nace-ai/drexhunt"]` in `opencode.json`. OpenCode 1: `"plugin": [...]` | A `drexhunt` tool, for the explore subagent too |
| Claude Code | `claude plugin marketplace add nace-ai/drexhunt`, then `claude plugin install drexhunt@drexhunt` | The skill |
| Codex | `codex plugin marketplace add nace-ai/drexhunt`, then `codex plugin add drexhunt@drexhunt` | A `drexhunt` tool (MCP), a hook that points Codex to it, and the skill |
| Grok Build | `grok plugin install nace-ai/drexhunt --trust` | The skill |
| Antigravity CLI | `agy plugin install https://github.com/nace-ai/drexhunt` | The skill |
| Gemini CLI | `gemini extensions install https://github.com/nace-ai/drexhunt` | The skill |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent) | `hermes plugins install drexhunt --enable` ([Hermes Marketplace](https://hermesagent.com/marketplace/drexhunt)) | A `drexhunt` tool |
| [Goose](https://github.com/block/goose) | `drexhunt skill --agent goose --global` | The skill |
| [OpenHands](https://github.com/OpenHands/OpenHands) | `openhands mcp add drexhunt --transport stdio --env "SYSTEM1_API_KEY=$SYSTEM1_API_KEY" --env AI_AGENT=openhands drexhunt -- mcp` | A `drexhunt` tool (MCP) |
| Freehand | `drexhunt skill --agent freehand --global` | The skill, in `~/.freehand/skills/` |
| [Prime Agent](https://www.primeintellect.ai) | `drexhunt skill --agent prime-agent --global`, then `prime-agent mcp add drexhunt --env SYSTEM1_API_KEY=SYSTEM1_API_KEY -- drexhunt mcp` | The skill, and a `drexhunt` tool (MCP) its kernel calls |
| [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent) | `uv tool install mini-swe-agent --with drexhunt`, then `mini --agent-class drexhunt.mini.DrexhuntAgent` | The skill, in the agent's system message |
| Any other agent with skills (Cursor, GitHub Copilot, Windsurf, ...) | `drexhunt skill`, or `npx skills add nace-ai/drexhunt` | The skill, through the [skills CLI](https://github.com/vercel-labs/skills) (needs Node.js 22.20+) |

Codex lists skills by name only, so the plugin also gives it the `drexhunt` tool, and a hook that tells it to start
code discovery with the tool. The first time, Codex asks you to review the hook: trust it. Codex then asks before
it calls the tool, which sends your code to System 1: choose **Always allow** to stop the question. The tool runs
outside Codex's sandbox. Running `drexhunt search` in Codex's shell needs the network, which the sandbox turns off unless you
set `network_access = true` under `[sandbox_workspace_write]` in `~/.codex/config.toml`. Without it, the command stops
at once with exit 2 and says so.

`drexhunt skill` installs the skill that ships with the installed command, so the two always match. It asks which
agents to install for. Pass `--agent claude-code` (repeatable) to choose them, `--global` to install for your user
instead of this project, and `--yes` to skip the questions. The skills CLI doesn't know Freehand or Prime Agent, so
for them the skill is copied into their own folders. In a folder you trust, Freehand also reads the project's
`.agents/skills/`, where `drexhunt skill --agent freehand` puts it without `--global`.

mini-swe-agent's agent has only a shell. `drexhunt.mini.DrexhuntAgent` is its interactive agent with the skill added
to its system message. When no `drexhunt` is on the shell's PATH, the one installed beside mini-swe-agent is added at
the end of it.

One repository serves every agent:

- `skills/drexhunt/SKILL.md` is the skill.
- `.claude-plugin/` is the Claude Code plugin and marketplace, which Grok Build also reads.
- `.codex-plugin/`, with `.agents/plugins/`, is the Codex plugin and marketplace: the skill, `drexhunt mcp` and the hook.
- `.antigravity-plugin/` is the Antigravity plugin, and `gemini-extension.json` the Gemini CLI extension.
- `package.json`, with `pi/` and `opencode/`, is the npm package for pi and OpenCode.
- `hermes/` is the Hermes Agent plugin.

The tools in pi, OpenCode and Hermes run the command; pi's draws the walk as it goes. Over MCP the tool is
`drexhunt mcp` (below).

### Over MCP

`drexhunt mcp` serves a `drexhunt` tool over stdio, for the repository it starts in. The tool takes a `question` and an
optional `scope`. For example, in Claude Code:

```bash
claude mcp add drexhunt -e SYSTEM1_API_KEY=$SYSTEM1_API_KEY -- drexhunt mcp
```

Codex, Cursor and any other MCP client add it the same way. Without the command installed, `uvx drexhunt mcp`
runs it. The [MCP Registry](https://registry.modelcontextprotocol.io) lists it as `ai.nace/drexhunt`.

<!-- mcp-name: ai.nace/drexhunt -->

### As a library

```python
import asyncio
from pathlib import Path

from drexhunt.standalone import search_code
from drexhunt.systemone import SystemOne

print(asyncio.run(search_code("where is the invoice total computed", Path("."), SystemOne.from_env())))
```

The engine asks System 1 through `drexhunt.decisions.Decider`, which has `name`, `max_state_tokens`, `usage` and
`ask(purpose, state, questions)`. Pass your own Decider to use another client.

## 🛠️ Development

```bash
uv sync --all-extras
uv run ruff check && uv run ruff format --check && uv run pyright && uv run pytest
npm test    # the pi view and the OpenCode tool
```

To try the pi extension from a checkout, run `pi -e ./pi/index.ts` with `DREXHUNT_BIN=.venv/bin/drexhunt`.

To release, set the version in `pyproject.toml`, every plugin manifest and `server.json` (a test checks they match),
then push a `v<version>` tag: it publishes PyPI and npm. Then `mcp-publisher publish` updates the MCP Registry entry,
after `mcp-publisher login dns --domain nace.ai` with the key behind nace.ai's `v=MCPv1` record.

## 💬 Support

For questions or support, reach out in the Nace Discord: https://discord.com/invite/nace-ai

For releases and news, follow Nace on [X](https://x.com/NaceAI) and [LinkedIn](https://www.linkedin.com/company/nace-ai/).

[![Discord: join the chat](https://img.shields.io/badge/Discord-join_the_chat-0c9c78?labelColor=12120f&style=for-the-badge&logo=discord&logoColor=white)](https://discord.com/invite/nace-ai)
[![Follow @NaceAI on X](https://img.shields.io/badge/Follow-%40NaceAI-0c9c78?labelColor=12120f&style=for-the-badge&logo=x&logoColor=white)](https://x.com/NaceAI)
[![Follow Nace AI on LinkedIn](https://img.shields.io/badge/Follow-Nace_AI-0c9c78?labelColor=12120f&style=for-the-badge&logo=data:image/svg%2Bxml;base64,PHN2ZyByb2xlPSJpbWciIHZpZXdCb3g9IjAgMCAyNCAyNCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48dGl0bGU%2BTGlua2VkSW48L3RpdGxlPjxwYXRoIGZpbGw9IndoaXRlIiBkPSJNMjAuNDQ3IDIwLjQ1MmgtMy41NTR2LTUuNTY5YzAtMS4zMjgtLjAyNy0zLjAzNy0xLjg1Mi0zLjAzNy0xLjg1MyAwLTIuMTM2IDEuNDQ1LTIuMTM2IDIuOTM5djUuNjY3SDkuMzUxVjloMy40MTR2MS41NjFoLjA0NmMuNDc3LS45IDEuNjM3LTEuODUgMy4zNy0xLjg1IDMuNjAxIDAgNC4yNjcgMi4zNyA0LjI2NyA1LjQ1NXY2LjI4NnpNNS4zMzcgNy40MzNjLTEuMTQ0IDAtMi4wNjMtLjkyNi0yLjA2My0yLjA2NSAwLTEuMTM4LjkyLTIuMDYzIDIuMDYzLTIuMDYzIDEuMTQgMCAyLjA2NC45MjUgMi4wNjQgMi4wNjMgMCAxLjEzOS0uOTI1IDIuMDY1LTIuMDY0IDIuMDY1em0xLjc4MiAxMy4wMTlIMy41NTVWOWgzLjU2NHYxMS40NTJ6TTIyLjIyNSAwSDEuNzcxQy43OTIgMCAwIC43NzQgMCAxLjcyOXYyMC41NDJDMCAyMy4yMjcuNzkyIDI0IDEuNzcxIDI0aDIwLjQ1MUMyMy4yIDI0IDI0IDIzLjIyNyAyNCAyMi4yNzFWMS43MjlDMjQgLjc3NCAyMy4yIDAgMjIuMjIyIDBoLjAwM3oiLz48L3N2Zz4%3D)](https://www.linkedin.com/company/nace-ai/)

## 📜 License

drexhunt is source-available under the Nace AI Open RAIL-M license. It is not an OSI open-source license. In short:

- Personal use and research are allowed.
- An organization with more than $1M in revenue in the last 12 months, or more than $1M raised, needs a
  commercial license for any other use.
- A provider of a product or service that competes with Nace's may not use it.

[LICENSE](LICENSE) has the full terms, and they are what applies. For a commercial license, use the contact at
its end.
