# Security

Please report a vulnerability privately to **security@nace.ai**. **Please don't open a public GitHub issue, pull
request or discussion for a vulnerability**: that makes it public before it is fixed. Include what you found, how to
reproduce it, and the version it affects (`drexhunt --version`, or the plugin's version in your agent). We will
acknowledge your report and keep you informed until it is fixed.

Do not include real API keys or private code in a report. If a log shows the problem, remove anything private from it
first, or describe it instead.

## Scope

In scope:

- **The command** (`drexhunt search`, `drexhunt files`): sending System 1 anything beyond the question and the cards and
  passages a search judges, reading files outside the directory it searches, or writing anywhere but its index in
  `.intern/`.
- **The MCP server** (`drexhunt mcp`) and the agent plugins (pi, OpenCode, Hermes, Claude Code, Codex, Grok Build,
  Gemini CLI, Antigravity): anything that lets a repository's content, or another program, make drexhunt run a command
  or change the agent's work.
- **Keys**: anything that leaks `SYSTEM1_API_KEY`, `DREX_API_KEY` or `NACE_API_KEY` into a log, an index or a request
  to another host than `SYSTEM1_BASE_URL`.
- **Release builds**: a package on PyPI or npm that ships keys, local paths or code that is not in this repository.

Out of scope here:

- The Drex API itself (`console.nace.ai`): report it to the same address, and we will route it.
- Prompt injection that only makes a search rank the wrong places.

## Supported versions

Security fixes go to the latest release, on PyPI (`drexhunt`) and npm (`@nace-ai/drexhunt`).
