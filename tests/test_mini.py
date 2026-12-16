"""mini-swe-agent's agent class: the system message carries the skill, and the shell can find `drexhunt`."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
import yaml
from minisweagent.config import get_config_path
from minisweagent.environments.local import LocalEnvironment
from minisweagent.models.test_models import DeterministicModel

from drexhunt import mini


def _agent() -> mini.DrexhuntAgent:
    agent = yaml.safe_load(get_config_path("mini").read_text())["agent"]
    return mini.DrexhuntAgent(DeterministicModel(outputs=[]), LocalEnvironment(), **agent)


def test_the_system_message_is_mini_s_own_then_the_skill():
    system = _agent()._render_template(_agent().config.system_template)
    assert system.startswith("You are a helpful assistant that can interact with a computer.")
    assert "drexhunt search" in system and "Incomplete" in system and "name: drexhunt" not in system
    assert _agent().config.instance_template.endswith(mini.REMINDER)


def test_a_shell_without_drexhunt_gets_the_one_beside_mini_last(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.delenv("AI_AGENT", raising=False)
    _agent()
    assert os.environ["AI_AGENT"] == "mini-swe-agent"
    assert os.environ["PATH"] == f"/usr/bin:/bin:{Path(sys.executable).parent}"
    found = LocalEnvironment().execute({"command": "command -v drexhunt"})
    assert found["output"].strip() == str(Path(sys.executable).parent / "drexhunt")
