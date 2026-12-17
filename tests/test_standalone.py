"""drexhunt on its own: a repository searched through the standalone System 1 client, on the command line and as a
library, its index kept where Intern keeps it and refreshed after an edit."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

from drexhunt import cli
from drexhunt.standalone import search_code
from drexhunt.systemone import SystemOne

from .conftest import Endpoint


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "billing.py").write_text(
        "def invoice_total(lines):\n    '''The invoice total: every line's amount, with tax.'''\n"
        "    return sum(line.amount * 1.2 for line in lines)\n"
    )
    (root / "pkg" / "weather.py").write_text("def forecast(city):\n    '''Tomorrow's weather.'''\n    return 'rain'\n")
    (root / "README.md").write_text("# Demo\n\nA small package.\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    return root


def client(endpoint: Endpoint) -> SystemOne:
    return SystemOne.on_its_own("https://system1.example/v1", "key", ["drex-latest"], transport=endpoint.transport())


async def test_a_search_finds_where_the_question_s_subject_lives_and_finds_an_edit_after_it(
    repo: Path, endpoint: Endpoint
):
    decider = client(endpoint)
    found = await search_code("where is the invoice total computed with tax", repo, decider, quiet=True)
    assert found.splitlines()[1].startswith("1. pkg/billing.py") and "read pkg/billing.py" in found
    assert (repo / ".intern" / "index.json").is_file()  # where Intern keeps it, so the two share one index
    assert endpoint.requests and decider.usage.asks > 0 and decider.usage.cost_usd > 0

    (repo / "pkg" / "refunds.py").write_text("def refund_voucher(order):\n    '''A refund voucher for the order.'''\n")
    again = await search_code("where is a refund voucher issued", repo, decider, quiet=True)
    assert again.splitlines()[1].startswith("1. pkg/refunds.py")


@pytest.mark.parametrize("scope", ["repo", "repo/pkg"])
async def test_a_scope_in_a_repository_below_the_root_searches_that_repository_with_its_own_index(
    repo: Path, endpoint: Endpoint, scope: str
):
    question = "where is the invoice total computed"
    found = await search_code(question, repo.parent, client(endpoint), scope=scope, quiet=True)
    assert found.splitlines()[1].startswith("1. repo/pkg/billing.py") and "read repo/pkg/billing.py" in found
    assert (repo / ".intern" / "index.json").is_file() and not (repo.parent / ".intern").exists()


def test_the_command_line_prints_the_ranking_and_says_what_to_set_without_a_key(
    repo: Path, endpoint: Endpoint, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.delenv("SYSTEM1_API_KEY", raising=False)
    monkeypatch.delenv("DREX_API_KEY", raising=False)
    assert cli.main(["search", "where is the invoice total computed", "--root", str(repo)]) == cli.EXIT_USAGE
    assert "SYSTEM1_API_KEY" in capsys.readouterr().err

    monkeypatch.setenv("SYSTEM1_API_KEY", "key")
    monkeypatch.setattr(SystemOne, "from_env", classmethod(lambda cls, env=None, **kw: client(endpoint)))
    assert cli.main(["search", "where is the invoice total computed", "--root", str(repo)]) == cli.EXIT_OK
    out = capsys.readouterr().out
    assert out.startswith("Places for: where is the invoice total computed\n1. pkg/billing.py")


def test_a_sandbox_without_network_or_writes_is_named_rather_than_waited_on(
    repo: Path, endpoint: Endpoint, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setenv("SYSTEM1_API_KEY", "key")
    monkeypatch.setattr(SystemOne, "from_env", classmethod(lambda cls, env=None, **kw: client(endpoint)))
    question = ["search", "where is the invoice total computed", "--root", str(repo)]
    monkeypatch.setenv("CODEX_SANDBOX_NETWORK_DISABLED", "1")
    assert cli.main(question) == cli.EXIT_USAGE and not endpoint.requests
    assert "network_access = true" in capsys.readouterr().err

    monkeypatch.delenv("CODEX_SANDBOX_NETWORK_DISABLED")
    assert cli.main(question) == cli.EXIT_OK
    home = repo / ".intern"
    kept = [home, *home.iterdir()]
    try:
        for path in kept:
            path.chmod(0o555 if path.is_dir() else 0o444)
        assert cli.main(question) == cli.EXIT_USAGE
        assert "cannot write the index" in capsys.readouterr().err
    finally:
        for path in kept:
            path.chmod(0o755 if path.is_dir() else 0o644)


def test_nothing_in_the_package_imports_intern_or_decision_search():
    # Run apart, so nothing another test imported counts.
    code = (
        "import importlib, pkgutil, sys, drexhunt\n"
        "names = [m.name for m in pkgutil.walk_packages(drexhunt.__path__, 'drexhunt.')]\n"
        "for name in names: importlib.import_module(name)\n"
        "print(sorted(m for m in sys.modules if m.split('.')[0] in ('intern', 'decision_search')))\n"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout.strip().splitlines()[-1] == "[]"  # after mini-swe-agent's banner, when drexhunt.mini imports it


@pytest.mark.parametrize(
    ("question", "said"),
    [
        ("git log --oneline", "is a command"),
        ("pkg", "is a folder, not a question"),
        ("pkg/billing.py", "is a file, not a question"),
        ("pkg/missing.py", "does not exist here"),
    ],
)
async def test_a_command_or_a_path_given_as_the_question_is_refused_without_asking(
    repo: Path, endpoint: Endpoint, question: str, said: str
):
    found = await search_code(question, repo, client(endpoint), quiet=True)
    assert found.startswith("Not searched: ") and said in found
    assert not endpoint.requests and not (repo / ".intern").exists()


async def test_a_folder_of_documents_is_not_searched(tmp_path: Path, endpoint: Endpoint):
    root = tmp_path / "client"
    root.mkdir()
    for name in ("invoice.pdf", "budget.xlsx", "contract.docx"):
        (root / name).write_bytes(b"\0")
    (root / "notes.md").write_text("# Notes\n")
    found = await search_code("what is the total due in March", root, client(endpoint), quiet=True)
    assert found.startswith("Not searched: ") and "documents" in found and not endpoint.requests


def test_a_folder_of_repositories_names_them_and_a_repository_does_not(tmp_path: Path):
    from drexhunt.checks import beside

    for name in ("api", "web"):
        subprocess.run(["git", "init", "-q", str(tmp_path / name)], check=True)
    (tmp_path / "notes").mkdir()
    assert beside(tmp_path) == (tmp_path.resolve(), ["api", "web"])
    assert beside(tmp_path / "api") == ((tmp_path / "api").resolve(), None)


def test_an_ask_system_1_never_answers_leaves_the_ranking_marked_incomplete_and_exits_1(
    repo: Path, endpoint: Endpoint, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """The rest of the walk still counts: the ranking is printed, with how many asks went unanswered and why."""
    monkeypatch.setenv("SYSTEM1_API_KEY", "key")
    monkeypatch.setattr(SystemOne, "from_env", classmethod(lambda cls, env=None, **kw: client(endpoint)))
    endpoint.failing["workspace.leaf"] = 422
    assert cli.main(["search", "where is the invoice total computed", "--root", str(repo)]) == cli.EXIT_UNANSWERED
    out, err = capsys.readouterr()
    assert out.startswith("Places for: where is the invoice total computed\n1. pkg/billing.py")
    assert "Incomplete: System 1 did not answer" in out and "HTTP 422" in out
    assert "failed requests:" in err and "HTTP 422" in err


async def test_a_search_none_of_whose_asks_is_answered_fails_rather_than_finding_nothing(
    repo: Path, endpoint: Endpoint
):
    from drexhunt.decisions import Unavailable

    endpoint.failing["*"] = 422
    with pytest.raises(Unavailable, match="did not answer"):
        await search_code("where is the invoice total computed", repo, client(endpoint), quiet=True)


def test_jsonl_streams_the_index_and_the_walk_then_ends_with_the_result(
    repo: Path, endpoint: Endpoint, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    import json

    monkeypatch.setenv("SYSTEM1_API_KEY", "key")
    monkeypatch.setattr(SystemOne, "from_env", classmethod(lambda cls, env=None, **kw: client(endpoint)))
    assert cli.main(["search", "where is the invoice total computed", "--root", str(repo), "--jsonl"]) == 0
    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    kinds = [e["type"] for e in events]
    assert kinds[0] == "index" and "trace" in kinds and kinds[-1] == "result" and kinds.count("result") == 1
    traces = [e for e in events if e["type"] == "trace"]
    assert traces[-1]["finished"] and traces[-1]["ranking"][0]["path"] == "pkg/billing.py"
    assert events[-1]["text"].startswith("Places for:") and events[-1]["exit"] == 0 and events[-1]["asks"] > 0


def test_files_counts_what_a_search_can_send_without_a_key_or_a_request(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.delenv("SYSTEM1_API_KEY", raising=False)
    monkeypatch.delenv("DREX_API_KEY", raising=False)
    (repo / ".gitignore").write_text("build/\n")
    (repo / "build").mkdir()
    (repo / "build" / "out.py").write_text("x = 1\n")
    (repo / "pkg" / "logo.png").write_bytes(b"\x89PNG\0\0\0")
    (repo / "pkg" / "empty.py").write_text("")
    assert cli.main(["files", str(repo), "--list"]) == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "Indexed, what a search can judge: 3 files" in out and "a git work tree" in out
    assert "- pkg/ 2 files" in out
    assert "- 1 git-ignored" in out and "- 1 binary" in out and "- 1 empty" in out and "- 1 hidden" in out
    listed = ["Indexed files:", "- README.md", "- pkg/billing.py", "- pkg/weather.py", "End files."]
    assert out.splitlines()[-5:] == listed
    assert not (repo / ".intern").exists()  # nothing written either

    assert cli.main(["files", str(repo), "--scope", "pkg"]) == cli.EXIT_OK
    assert "Indexed, what a search can judge: 2 files" in capsys.readouterr().out


@pytest.fixture
def tested(repo: Path) -> Path:
    (repo / "tests").mkdir()
    (repo / "tests" / "test_billing.py").write_text("def test_invoice_total():\n    '''The invoice total.'''\n")
    (repo / "pkg" / "AGENTS.md").write_text("# Billing\n\nRound money with Decimal.\n")
    return repo


async def test_results_are_labelled_by_path_and_name_the_agents_md_over_them(tested: Path, endpoint: Endpoint):
    from drexhunt.locate.report import label

    found = await search_code("where is the invoice total computed", tested, client(endpoint), quiet=True)
    entries = {line.split()[1]: line for line in found.splitlines() if re.match(r"\d+\. ", line)}
    assert re.search(r"\[\d\.\d\d\]$", entries["pkg/billing.py"])  # source: no label
    assert re.search(r"\[\d\.\d\d, test\]$", entries["tests/test_billing.py"])
    assert "AGENTS.md over these files, to read before changing them: pkg/AGENTS.md" in found
    assert [label(p) for p in ("src/app.py", "tests/fixtures/a.json", "web/x.test.ts", "docs/api.md", "app.yaml")] == [
        "",
        "fixture",
        "test",
        "docs",
        "config",
    ]


def test_every_manifest_names_the_package_s_version_and_ships_the_skill():
    import json
    import tomllib

    here = Path(__file__).resolve().parents[1]
    version = tomllib.loads((here / "pyproject.toml").read_text())["project"]["version"]
    manifests = ("package.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "gemini-extension.json")
    for manifest in (*manifests, ".antigravity-plugin/plugin.json"):
        assert json.loads((here / manifest).read_text())["version"] == version, manifest
    # The MCP Registry lists the PyPI package only while its README names the server.
    server = json.loads((here / "server.json").read_text())
    assert [server["version"], server["packages"][0]["version"]] == [version, version]
    assert f"<!-- mcp-name: {server['name']} -->" in (here / "README.md").read_text()
    skill = (here / "skills" / "drexhunt" / "SKILL.md").read_text()
    assert skill.startswith("---\nname: drexhunt\ndescription: ")
    assert cli.skills_dir() == here / "skills"


def test_codex_s_plugin_serves_the_tool_and_its_hook_points_to_it():
    import json

    here = Path(__file__).resolve().parents[1]
    plugin = json.loads((here / ".codex-plugin" / "plugin.json").read_text())
    assert plugin["mcpServers"]["drexhunt"]["args"] == ["mcp"]
    assert "SYSTEM1_API_KEY" in plugin["mcpServers"]["drexhunt"]["env_vars"]
    hooks = json.loads((here / plugin["hooks"]).read_text())["hooks"]["SessionStart"][0]["hooks"]
    printed = subprocess.run(["sh", "-c", hooks[0]["command"]], capture_output=True, text=True, check=True).stdout
    context = json.loads(printed)["hookSpecificOutput"]
    assert context["hookEventName"] == "SessionStart"
    assert "mcp__drexhunt" in context["additionalContext"]


def test_skill_installs_the_shipped_copy_with_the_pinned_skills_cli(monkeypatch: pytest.MonkeyPatch):
    ran: list[list[str]] = []

    def run(command: list[str], check: bool) -> subprocess.CompletedProcess[str]:
        ran.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(cli.shutil, "which", lambda name: "/bin/npx")
    monkeypatch.setattr(cli.subprocess, "run", run)
    assert cli.main(["skill", "--agent", "claude-code", "--agent", "codex", "--yes"]) == 0
    installs = ["/bin/npx", "--yes", "--ignore-scripts", cli.SKILLS_CLI, "add", str(cli.skills_dir()), "--skill"]
    assert ran == [[*installs, "drexhunt", "--copy", "--agent", "claude-code", "--agent", "codex", "--yes"]]
    monkeypatch.setattr(cli.shutil, "which", lambda name: None)
    assert cli.main(["skill"]) == cli.EXIT_USAGE


def test_skill_copies_itself_for_the_agents_the_skills_cli_does_not_know(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("PRIME_AGENT_CODING_AGENT_DIR", str(tmp_path / "prime"))
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k: pytest.fail("no skills CLI for these agents"))
    assert cli.main(["skill", "--agent", "freehand", "--agent", "prime-agent"]) == 0
    assert cli.main(["skill", "--agent", "freehand", "--agent", "prime-agent", "--global"]) == 0
    shipped = (cli.skills_dir() / "drexhunt" / "SKILL.md").read_text()
    for copy in (".agents/skills", ".prime/agent/skills", "home/.freehand/skills", "prime/skills"):
        assert (tmp_path / copy / "drexhunt" / "SKILL.md").read_text() == shipped, copy
