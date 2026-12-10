# Drexbite 🦖

**Drexbite your code so your agent doesn't have to.**

Ask an agent where something happens in a repository, and it usually starts with `grep`. That can return hundreds of
hits, so it opens a dozen files and spends tens of thousands of tokens on code it didn't need. drexbite skips that:
ask it in words, and it returns the few places that answer, each with the exact lines to read.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/drexbite-search-dark.gif">
  <img src="docs/assets/drexbite-search-light.gif" alt="drexbite searches its own repository for where a search decides which branches to keep and which to close unopened. It walks from the repository to folders, groups, files and functions; the branches that don't hold the answer close without being opened. It hands the agent five line ranges: survivors, Cascade.open_node and Cascade.descend in search.py, and build and Node in tree.py.">
</picture>

_drexbite searching its own source. The animation and its scores are scripted, but the five places it hands over are
the ones a real `drexbite search` returned for this question._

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

Here is the real run behind the animation, on this repository (29 files, 23 asks, about 3 seconds):

```console
$ drexbite search "Where does a search decide which branches to keep and which to close unopened?"
Places for: Where does a search decide which branches to keep and which to close unopened?
1. src/drexbite/locate/search.py  def survivors(scored: list[tuple[str, float]], gap: float, keep_max: int) -> list[tuple[str, float]] (171-178); 7 more here: async def Cascade.open_node(self, node: Node, within: set[str]) -> list[tuple[Node, float]] (334-347), async def Cascade.descend(self, within: set[str], hits: list[Hit] | None=None) -> None (361-431), class Cascade (188-681)  [0.91]
   read src/drexbite/locate/search.py offset=156 limit=38
2. src/drexbite/locate/tree.py  def build(paths: list[str], adj: Affinity) -> dict[str, Node] (316-485); 1 more here: class Node(BaseModel) (78-87)  [0.30]
   read src/drexbite/locate/tree.py offset=301 limit=200
```

## 🍖 Feed it

```bash
uv tool install "drexbite[mcp] @ git+https://github.com/nace-ai/drexbite"
export SYSTEM1_API_KEY=...           # a key for the Nace console, or DREX_API_KEY
drexbite search "where are failed tool calls retried"
```

System 1 can be any `/systemone` endpoint. By default it's the Nace console's `drex-latest`. To use another one, set:

- `SYSTEM1_BASE_URL`, such as `https://openrouter.ai/api/v1` for OpenRouter's Decisions API;
- `SYSTEM1_MODEL`, with fallback models after commas.

Other commands:

- `drexbite search "…" --scope src/billing` searches one folder or file.
- `drexbite index` builds or refreshes the index ahead of time, and `drexbite index --clean` rebuilds it from
  nothing.

The index lives in `.intern/` at the repository's root, where Intern keeps its own, so Intern and any other agent
working in the same repository share one index.

### What leaves your machine

The index stays on your machine. A search sends the decision model the question, plus the cards and passages it
judges along the way: folder and file summaries, names of classes and functions, and the text of the parts it
opens. Every request names drexbite and its version in `X-Nace-Client` and `User-Agent`. Point `SYSTEM1_BASE_URL` at
an endpoint you trust with your code.

## 🔌 Give your agent teeth

`drexbite mcp` serves a `drexbite` tool over stdio, for the repository it starts in. The tool takes a `question` and an
optional `scope`. For example, in Claude Code:

```bash
claude mcp add drexbite -e SYSTEM1_API_KEY=$SYSTEM1_API_KEY -- drexbite mcp
```

pi, Codex, Cursor and any other MCP client add it the same way. An agent without MCP can run `drexbite search`
instead.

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

## 🦴 Inside the jaw

| Module | What it is |
|---|---|
| `locate/` | The engine: the index (`index`, `cards`, `grouping`, `tree`, `symbols`, `processors`, `lexical`), the walk (`search`), the questions it asks (`questions`) and how a ranking reads (`report`) |
| `decisions.py` | The `/systemone` questions and answers, and the `Decider` protocol |
| `systemone.py` | A Decider for any `/systemone` endpoint |
| `checks.py` | What a search is given, checked before any ask: a question, and a folder of code; where the repositories are |
| `standalone.py`, `cli.py`, `mcp.py` | The command line and the MCP server |

Nothing in the package imports Intern, and a test checks this.

## 🛠️ Development

```bash
uv sync --all-extras
uv run ruff check && uv run ruff format --check && uv run pyright && uv run pytest
```

## 📜 License

The Nace AI Open RAIL-M license: see [LICENSE](LICENSE).
