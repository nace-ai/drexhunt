"""A fake `/systemone` endpoint for the tests: each question is answered from how many of the search's words the card,
part or passage it shows holds, so a search finds what holds its question's words."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx
import pytest

WORDS = re.compile(r"[a-z][a-z0-9_]{3,}")


def words(text: str) -> set[str]:
    return set(WORDS.findall(text.lower()))


def answers(state: str, questions: dict[str, Any]) -> dict[str, Any]:
    question, _, body = state.partition("\n\n")
    want = words(question)
    parts = re.split(r"^\[(\w+)\] ", body, flags=re.M)
    blocks = {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}

    def share(text: str) -> float:
        return len(want & words(text)) / max(len(want), 1)

    out: dict[str, Any] = {}
    for name, q in questions.items():
        if q["type"] == "choice":
            options = list(q["criteria"])
            none = next((o for o in options if q["criteria"][o] == "none of these"), options[-1])
            scored = {o: share(blocks.get(o, "")) for o in options if o != none}
            best = max(scored, key=lambda o: scored[o]) if any(scored.values()) else none
            out[name] = {"type": "choice", "choice": best, "probabilities": {o: float(o == best) for o in options}}
        elif q["type"] == "score":
            out[name] = {"type": "score", "score": 0}
        else:
            text = (
                q["instructions"].split("\nPassage [", 1)[1]
                if "\nPassage [" in q["instructions"]
                else blocks.get(name, body)
            )
            out[name] = {"type": "noul", "noul": min(1.0, 0.05 + 0.9 * share(text))}
    return out


class Endpoint:
    """The requests it was sent, and an httpx transport that answers them."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.failing: dict[str, int] = {}
        """The status a request with this `X-Nace-Purpose` (or any, for `*`) is answered with instead."""

    def transport(self) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content)
            self.requests.append(body)
            purpose = request.headers.get("x-nace-purpose", "")
            if status := self.failing.get(purpose) or self.failing.get("*"):
                return httpx.Response(status, json={"error": {"message": f"no answer to {purpose}"}})
            usage = {"cost": 0.0001 * len(body["questions"])}
            return httpx.Response(200, json={"answers": answers(body["state"], body["questions"]), "usage": usage})

        return httpx.MockTransport(handle)


@pytest.fixture
def endpoint() -> Endpoint:
    return Endpoint()
