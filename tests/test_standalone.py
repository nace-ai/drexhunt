"""drexbite on its own: a repository searched through the standalone System 1 client, on the command line and as a
library, its index kept where Intern keeps it and refreshed after an edit."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from drexbite import cli
from drexbite.standalone import search_code
from drexbite.systemone import SystemOne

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


def test_nothing_in_the_package_imports_intern_or_decision_search():
    # Run apart, so nothing another test imported counts.
    code = (
        "import importlib, pkgutil, sys, drexbite\n"
        "names = [m.name for m in pkgutil.walk_packages(drexbite.__path__, 'drexbite.')]\n"
        "for name in names: importlib.import_module(name)\n"
        "print(sorted(m for m in sys.modules if m.split('.')[0] in ('intern', 'decision_search')))\n"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "[]"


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
    from drexbite.checks import beside

    for name in ("api", "web"):
        subprocess.run(["git", "init", "-q", str(tmp_path / name)], check=True)
    (tmp_path / "notes").mkdir()
    assert beside(tmp_path) == (tmp_path.resolve(), ["api", "web"])
    assert beside(tmp_path / "api") == ((tmp_path / "api").resolve(), None)
