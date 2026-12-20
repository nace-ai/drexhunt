"""The Hermes Agent plugin (`hermes/`): what it registers, how it runs a search, and that its text is the tool's."""

from __future__ import annotations

import importlib.util
import json
import re
import stat
import sys
from collections.abc import Callable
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


def _registered(workspace: str = "") -> tuple[dict[str, list[str]], dict[str, Callable[..., str]]]:
    """What the plugin registers, through a context whose session works in `workspace`."""
    registered: dict[str, list[str]] = {"tool": [], "hook": []}
    handlers: dict[str, Callable[..., str]] = {}

    class Ctx:
        def register_tool(self, *, name: str, schema: dict, handler: Callable[..., str], **_: object) -> None:
            assert schema["name"] == name
            registered["tool"].append(name)
            handlers[name] = handler

        def register_hook(self, hook: str, _callback: object) -> None:
            registered["hook"].append(hook)

        def session_cwd(self) -> str:
            return workspace

    _plugin().register(Ctx())
    return registered, handlers


def _fake(tmp_path: Path, script: str) -> Path:
    fake = tmp_path / "drexhunt"
    fake.write_text(f"#!/bin/sh\n{script}\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    return fake


def test_it_registers_the_tool_and_the_first_turn_hook_its_manifest_names():
    manifest = yaml.safe_load((ROOT / "hermes" / "plugin.yaml").read_text())
    assert manifest["version"] == __version__
    registered, _ = _registered()
    assert registered == {"tool": manifest["provides_tools"], "hook": manifest["provides_hooks"]}
    assert _plugin().first_turn(is_first_turn=False) is None
    assert _plugin().first_turn(is_first_turn=True)["context"].startswith("- Use drexhunt to start code discovery")


@pytest.mark.skipif(sys.platform == "win32", reason="a shell script stands in for the command")
def test_a_search_runs_in_the_session_s_workspace_not_the_launch_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    fake = _fake(tmp_path, 'printf "%s\\n" "$@"; echo "cwd $(pwd -P)"; echo "agent $AI_AGENT"')
    repo = (tmp_path / "repo").resolve()
    repo.mkdir()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.setenv("DREXHUNT_BIN", str(fake))
    monkeypatch.setenv("TERMINAL_CWD", str(elsewhere))  # the process's, not the session's
    monkeypatch.setenv("AI_AGENT", "something else")
    monkeypatch.chdir(elsewhere)
    scope = ModuleType("agent.secret_scope")
    scope.get_secret = lambda name: None  # pyright: ignore[reportAttributeAccessIssue]
    monkeypatch.setitem(sys.modules, "agent", ModuleType("agent"))
    monkeypatch.setitem(sys.modules, "agent.secret_scope", scope)
    _, handlers = _registered(str(repo))
    out = json.loads(handlers["drexhunt"]({"question": "where is X", "scope": "@src "}, task_id="t1"))
    assert out["places"].splitlines() == [
        "search", "where is X", "--root", str(repo), "--scope", "src", f"cwd {repo}", "agent hermes",
    ]  # fmt: skip
    for workspace in ("", str(tmp_path / "gone"), "/workspace-in-a-container"):
        _, handlers = _registered(workspace)
        error = json.loads(handlers["drexhunt"]({"question": "q"}))["error"]
        assert error.startswith("drexhunt: this session has no local workspace to search")


@pytest.mark.skipif(sys.platform == "win32", reason="a shell script stands in for the command")
def test_without_a_ranking_the_error_is_stderr_and_a_missing_command_says_how_to_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    fake = _fake(tmp_path, 'echo "drexhunt: no key: set SYSTEM1_API_KEY" >&2; exit 2')
    monkeypatch.setenv("DREXHUNT_BIN", str(fake))
    plugin = _plugin()
    monkeypatch.setattr(plugin, "secret", lambda name: None)
    assert json.loads(plugin.search({"question": "q"}, str(tmp_path))) == {
        "error": "drexhunt: no key: set SYSTEM1_API_KEY"
    }
    monkeypatch.delenv("DREXHUNT_BIN")
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert "install it with uv tool install" in json.loads(plugin.search({"question": "q"}, str(tmp_path)))["error"]


@pytest.mark.skipif(sys.platform == "win32", reason="a shell script stands in for the command")
def test_the_command_gets_the_profile_s_key_and_only_the_variables_it_needs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    fake = _fake(tmp_path, "env | sort")
    monkeypatch.setenv("DREXHUNT_BIN", str(fake))
    monkeypatch.setenv("DREX_API_KEY", "another profile's")
    monkeypatch.setenv("OPENROUTER_API_KEY", "hermes's own")
    monkeypatch.setenv("PYTHONPATH", "hermes's site-packages")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy:3128")
    monkeypatch.setenv("LC_ALL", "C.UTF-8")
    plugin = _plugin()
    monkeypatch.setattr(plugin, "secret", {"SYSTEM1_API_KEY": "this profile's"}.get)
    env = dict(
        line.split("=", 1)
        for line in json.loads(plugin.search({"question": "q"}, str(tmp_path)))["places"].splitlines()
    )
    assert env["SYSTEM1_API_KEY"] == "this profile's"
    assert env["AI_AGENT"] == "hermes"
    assert env["HTTPS_PROXY"] == "http://proxy:3128" and env["LC_ALL"] == "C.UTF-8" and "PATH" in env
    assert not {"DREX_API_KEY", "OPENROUTER_API_KEY", "PYTHONPATH"} & env.keys()
    assert set(env) - {"SYSTEM1_API_KEY", "AI_AGENT", "PWD", "SHLVL", "_", "OLDPWD"} <= {
        *plugin.PASSED,
        *(k for k in env if k.startswith("LC_")),
    }


def test_outside_hermes_there_is_no_key_not_the_process_environment_s(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    fake = _fake(tmp_path, 'echo "ran with ${SYSTEM1_API_KEY:-none}"')
    monkeypatch.setenv("DREXHUNT_BIN", str(fake))
    monkeypatch.setenv("SYSTEM1_API_KEY", "from the shell")
    monkeypatch.delitem(sys.modules, "agent.secret_scope", raising=False)
    monkeypatch.setitem(sys.modules, "agent", None)  # no Hermes to import
    error = json.loads(_plugin().search({"question": "q"}, str(tmp_path)))["error"]
    assert error.startswith("Hermes gave no drexhunt key for this profile")

    def unscoped(name: str) -> str:
        raise RuntimeError(f"get_secret({name!r}) called with no profile secret scope active")

    plugin = _plugin()
    monkeypatch.setattr(plugin, "secret", unscoped)
    assert "no profile secret scope" in json.loads(plugin.search({"question": "q"}, str(tmp_path)))["error"]
