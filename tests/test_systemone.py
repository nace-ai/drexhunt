"""The standalone client: every request names drexhunt as its manifest does, a refused key ends the ask at once, a
rate limit is waited out."""

from __future__ import annotations

import json
import re
import time
from importlib.metadata import metadata

import httpx
import pytest

from drexhunt.decisions import NoulAnswer, NoulQuestion, Question
from drexhunt.systemone import SystemOne, Unavailable

from .conftest import answers

QUESTIONS: dict[str, Question] = {"q": NoulQuestion(instructions="Does the card name the invoice total?")}


def client(statuses: list[int], sent: list[str], models: list[str]) -> SystemOne:
    """A client whose endpoint answers with ``statuses`` in turn, then as the conftest endpoint does."""

    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append(body["model"])
        if statuses:
            return httpx.Response(statuses.pop(0), headers={"retry-after": "0"}, json={"error": "no"})
        return httpx.Response(200, json={"answers": answers(body["state"], body["questions"]), "usage": {}})

    url, transport = "https://system1.example/v1", httpx.MockTransport(handle)
    return SystemOne.on_its_own(url, "key", models, retry_window_s=5, transport=transport)


async def test_every_request_names_drexhunt_and_its_version_as_its_manifest_has_them():
    """Drex attributes traffic by `X-Nace-Client` (the part before the slash) and drops a malformed one."""
    seen: list[httpx.Headers] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers)
        body = json.loads(request.content)
        return httpx.Response(200, json={"answers": answers(body["state"], body["questions"]), "usage": {}})

    url, transport = "https://system1.example/v1", httpx.MockTransport(handle)
    decider = SystemOne.on_its_own(url, "key", ["drex-latest"], transport=transport)
    await decider.ask("test", "invoice total\n\ncard", QUESTIONS)
    await decider.aclose()
    manifest = metadata("drexhunt")
    declared = f"{manifest['Name']}/{manifest['Version']}"
    assert seen and all(h["x-nace-client"] == declared for h in seen)
    assert all(h["user-agent"].split()[-1] == declared for h in seen)
    assert len(declared) <= 64 and re.fullmatch(r"[A-Za-z0-9 ._@+/-]+", declared)


@pytest.mark.parametrize("status", [401, 403])
async def test_a_key_every_model_refuses_ends_the_ask_at_once(status: int):
    sent: list[str] = []
    decider = client([status] * 4, sent, ["drex-latest", "fallback"])
    started = time.monotonic()
    with pytest.raises(Unavailable, match="refused the key"):
        await decider.ask("test", "invoice total\n\ncard", QUESTIONS)
    assert sent == ["drex-latest", "fallback"] and time.monotonic() - started < 1
    assert decider.usage.failed == 1


async def test_a_rate_limit_or_one_model_refusing_is_still_answered():
    sent: list[str] = []
    decider = client([429, 403], sent, ["drex-latest", "fallback"])
    answered = await decider.ask("test", "invoice total\n\ncard", QUESTIONS)
    assert isinstance(answered["q"], NoulAnswer) and sent == ["drex-latest", "drex-latest", "fallback"]


async def test_the_coding_agent_it_runs_under_is_named_for_drex_s_agent_column():
    from drexhunt.systemone import agent_of

    assert agent_of({}) is None
    assert agent_of({"CLAUDECODE": "1"}) == "claude" and agent_of({"CODEX_THREAD_ID": "t"}) == "codex"
    assert agent_of({"AI_AGENT": "pi", "CLAUDECODE": "1"}) == "pi"  # pi sets AI_AGENT, which comes first
    assert agent_of({"AI_AGENT": "claude-code 2.1/agent\n"}) == "claude-code2.1agent"
    assert agent_of({"GOOSE_TERMINAL": "1"}) == "goose" and agent_of({"FREEHAND_SESSION": "/s"}) == "freehand"
    seen: list[httpx.Headers] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers)
        body = json.loads(request.content)
        return httpx.Response(200, json={"answers": answers(body["state"], body["questions"]), "usage": {}})

    env = {"SYSTEM1_API_KEY": "key", "CODEX_SANDBOX": "seatbelt"}
    decider = SystemOne.from_env(env, transport=httpx.MockTransport(handle))
    await decider.ask("test", "invoice total\n\ncard", QUESTIONS)
    await decider.aclose()
    assert seen[0]["x-nace-agent"] == "codex" and seen[0]["x-nace-client"].startswith("drexhunt/")


async def test_a_failed_ask_says_how_it_failed():
    sent: list[str] = []
    decider = client([422], sent, ["drex-latest"])
    with pytest.raises(Unavailable) as failed:
        await decider.ask("test", "invoice total\n\ncard", QUESTIONS)
    assert failed.value.kind == "HTTP 422" and decider.usage.errors == {"HTTP 422": 1}
