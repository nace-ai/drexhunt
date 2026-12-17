"""The Hermes Agent plugin (`hermes/`): what it registers, how it runs a search, and that its text is the tool's."""

from __future__ import annotations

import importlib.util
import json
import re
import stat
import sys
from pathlib import Path
from types import ModuleType

import pytest
import yaml

from drexhunt import __version__

ROOT = Path(__file__).resolve().parents[1]


def _plugin() -> ModuleType:
    spec = importlib.util.spec_from_file_location("drexhunt_hermes", ROOT / "hermes" / "__init__.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _ts_strings(name: str) -> list[str]:
    """The string literals of `export const <name>` in shared/tool.ts, in order."""
    source = (ROOT / "shared" / "tool.ts").read_text()
    body = re.search(rf"export const {name} =(.*?);\n", source, re.S)
    assert body, name
    return [json.loads(f'"{s}"') for s in re.findall(r'"((?:[^"\\]|\\.)*)"', body.group(1))]


def test_its_text_is_the_tool_s_in_pi_and_opencode():
    hermes = _plugin()
    assert "".join(_ts_strings("DESCRIPTION")) == hermes.DESCRIPTION
    assert _ts_strings("GUIDELINES") == list(hermes.GUIDELINES)
    assert "".join(_ts_strings("QUESTION")) == hermes.QUESTION
    assert "".join(_ts_strings("SCOPE")) == hermes.SCOPE
    assert f"export const INSTALL = '{hermes.INSTALL}';" in (ROOT / "shared" / "tool.ts").read_text()


def test_it_registers_the_tool_and_the_first_turn_hook_its_manifest_names():
    manifest = yaml.safe_load((ROOT / "hermes" / "plugin.yaml").read_text())
    assert manifest["version"] == __version__
    registered: dict[str, list[str]] = {"tool": [], "hook": []}

    class Ctx:
        def register_tool(self, *, name: str, schema: dict, **_: object) -> None:
            assert schema["name"] == name
            registered["tool"].append(name)

        def register_hook(self, hook: str, _callback: object) -> None:
            registered["hook"].append(hook)

    _plugin().register(Ctx())
    assert registered == {"tool": manifest["provides_tools"], "hook": manifest["provides_hooks"]}
    assert _plugin().first_turn(is_first_turn=False) is None
    assert _plugin().first_turn(is_first_turn=True)["context"].startswith("- Use drexhunt to start code discovery")


def test_a_search_runs_in_the_workspace_and_names_hermes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    fake = tmp_path / "drexhunt"
    fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@"; echo "cwd $(pwd -P)"; echo "agent $AI_AGENT"\n')
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    repo = (tmp_path / "repo").resolve()
    repo.mkdir()
    monkeypatch.setenv("DREXHUNT_BIN", str(fake))
    monkeypatch.setenv("TERMINAL_CWD", str(repo))
    monkeypatch.delenv("AI_AGENT", raising=False)
    places = json.loads(_plugin().search({"question": "where is X", "scope": "@src "}))["places"].splitlines()
    assert places == ["search", "where is X", "--root", str(repo), "--scope", "src", f"cwd {repo}", "agent hermes"]


@pytest.mark.skipif(sys.platform == "win32", reason="a shell script stands in for the command")
def test_without_a_ranking_the_error_is_stderr_and_a_missing_command_says_how_to_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    fake = tmp_path / "drexhunt"
    fake.write_text('#!/bin/sh\necho "drexhunt: no key: set SYSTEM1_API_KEY" >&2; exit 2\n')
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("DREXHUNT_BIN", str(fake))
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("TERMINAL_CWD", raising=False)
    assert json.loads(_plugin().search({"question": "q"})) == {"error": "drexhunt: no key: set SYSTEM1_API_KEY"}
    monkeypatch.delenv("DREXHUNT_BIN")
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert "install it with uv tool install" in json.loads(_plugin().search({"question": "q"}))["error"]


@pytest.mark.skipif(sys.platform == "win32", reason="a shell script stands in for the command")
def test_the_key_comes_from_the_hermes_profile_not_the_process_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    fake = tmp_path / "drexhunt"
    fake.write_text('#!/bin/sh\necho "key ${SYSTEM1_API_KEY:-none} drex ${DREX_API_KEY:-none} ${PYTHONPATH:-own}"\n')
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("DREXHUNT_BIN", str(fake))
    monkeypatch.setenv("DREX_API_KEY", "another profile's")
    monkeypatch.setenv("PYTHONPATH", "hermes's site-packages")
    plugin = _plugin()
    monkeypatch.setattr(plugin, "secret", {"SYSTEM1_API_KEY": "this profile's"}.get)
    assert json.loads(plugin.search({"question": "q"}))["places"] == "key this profile's drex none own\n"

    def unscoped(name: str) -> str:
        raise RuntimeError(f"get_secret({name!r}) called with no profile secret scope active")

    monkeypatch.setattr(plugin, "secret", unscoped)
    assert "no profile secret scope" in json.loads(plugin.search({"question": "q"}))["error"]
