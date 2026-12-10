# drexbite

Search a repository by asking a decision model.

A repository becomes a tree of cards: folders, groups of files that import each other, files, and their functions and
classes. A search walks the tree from the top. At each level it asks System 1, a small, fast decision model, which
cards hold the question's subject, and it opens only those. It returns the places ranked, each with the `read` call
that opens it. The question's words need not appear in the code.

drexbite finds where a repository defines or changes something: symbols, sections and config keys. There is no folder
listing and no grep, and the agent gets the exact line ranges to read.

Building an index calls no model. Each search refreshes the index first, rereading only the files that changed.

A question that is a command or a path, or a folder that holds mostly documents, is refused before System 1 is asked.

## Install

```bash
uv tool install "drexbite[mcp] @ git+https://github.com/nace-ai/drexbite"
export SYSTEM1_API_KEY=...           # a key for the Nace console, or DREX_API_KEY
drexbite search "where are failed tool calls retried"
```

System 1 can be any `/systemone` endpoint. The defaults are the Nace console's `drex-latest`. To use another one, set:

- `SYSTEM1_BASE_URL`, such as `https://openrouter.ai/api/v1` for OpenRouter's Decisions API;
- `SYSTEM1_MODEL`, with fallback models after commas.

Every request names drexbite and its version in `X-Nace-Client` and `User-Agent`.

The index goes where Intern keeps it, in `.intern/`, so Intern and another agent working in the same repository share
one index.

### As an MCP server

`drexbite mcp` serves the `drexbite` tool over stdio for the repository it starts in. For example, in Claude Code:

```bash
claude mcp add drexbite -e SYSTEM1_API_KEY=$SYSTEM1_API_KEY -- drexbite mcp
```

pi, Codex, Cursor and any other MCP client add it the same way. An agent without MCP can run the command line instead.

### As a library

```python
from pathlib import Path

from drexbite.standalone import search_code
from drexbite.systemone import SystemOne

print(await search_code("where is the invoice total computed", Path("."), SystemOne.from_env()))
```

The engine asks through `drexbite.decisions.Decider`: `name`, `max_state_tokens`, `usage` and
`ask(purpose, state, questions)`. Pass your own Decider to use another client.

## Layout

| Module | What it is |
|---|---|
| `locate/` | The engine: the index (`index`, `cards`, `grouping`, `tree`, `symbols`, `processors`, `lexical`), the walk (`search`), the questions it asks (`questions`) and how a ranking reads (`report`) |
| `decisions.py` | The `/systemone` questions and answers, and the `Decider` protocol |
| `systemone.py` | A Decider for any `/systemone` endpoint |
| `checks.py` | What a search is given, checked before any ask: a question, and a folder of code; where the repositories are |
| `standalone.py`, `cli.py`, `mcp.py` | The command line and the MCP server |

Nothing in the package imports Intern; a test checks this.

## Development

```bash
uv sync --all-extras
uv run ruff check && uv run ruff format --check && uv run pyright && uv run pytest
```

## License

The Nace AI Open RAIL-M license: see [LICENSE](LICENSE).
