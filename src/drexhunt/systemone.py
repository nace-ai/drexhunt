"""The `Decider` drexhunt asks System 1 through, over nace-sdk's client (`nace_sdk.AsyncNaceClient`), in Intern
and on its own alike: only the client differs.

On its own it is `AsyncNaceClient` for any `/systemone` endpoint (the Nace console's drex models, OpenRouter's
Decisions API, a server of your own), from the environment (`from_env`): `SYSTEM1_BASE_URL` (default the console),
`SYSTEM1_API_KEY` (else `DREX_API_KEY`, else `NACE_API_KEY`), `SYSTEM1_MODEL` (default `drex-latest`; a
comma-separated list for fallbacks). In Intern it is the session's (`ctx.decisions.nace()`), which Intern answers with
its own System 1, so each ask is journalled, priced and counted as Intern's own asks are.

Either way an ask is sent the same: the state cut to its head and tail past the limit, embedded media replaced by a
note, at most 16 questions a request (the rest in requests of their own, side by side), the purpose and what is
judged in `X-Nace-Purpose` and `X-Nace-Subject`, the turn it belongs to in `X-Nace-Turn`. Answers are cached and
checked against their question, and a score comes back on the engine's scale, 0 to 1. On its own the client also
retries a failing endpoint for up to `retry_window_s`, spaces its requests once the endpoint refused some, and fails
at once when every model refused the key; in Intern those are Intern's.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import re
import time
from collections import OrderedDict
from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import quote

import httpx
import nace_sdk
from nace_sdk import AsyncNaceClient, RetryPolicy
from pydantic import BaseModel, TypeAdapter

from drexhunt import NAME, __version__
from drexhunt.decisions import Answer, ChoiceAnswer, ChoiceQuestion, Question, ScoreQuestion, Unavailable

DEFAULT_BASE_URL = "https://console.nace.ai"
DEFAULT_MODEL = "drex-latest"
CLIENT = f"{NAME}/{__version__}"
"""Who asks, as Drex records it (`X-Nace-Client`, and appended to `User-Agent`): the package's name and version."""
AGENT_HEADER = "X-Nace-Agent"
"""The coding agent the command runs under, for Drex's Agent column (`agent_of`): the channel stays drexhunt."""
#: The variables coding agents set, as `@vercel/detect-agent` reads them after `AI_AGENT` (which pi and Claude Code
#: set), then Goose's, Grok Build's and Freehand's, which it does not know.
AGENT_ENV: tuple[tuple[str, str], ...] = (
    ("CURSOR_TRACE_ID", "cursor"),
    ("CURSOR_AGENT", "cursor-cli"),
    ("GEMINI_CLI", "gemini"),
    ("CODEX_SANDBOX", "codex"),
    ("CODEX_CI", "codex"),
    ("CODEX_THREAD_ID", "codex"),
    ("ANTIGRAVITY_AGENT", "antigravity"),
    ("AUGMENT_AGENT", "augment-cli"),
    ("OPENCODE_CLIENT", "opencode"),
    ("CLAUDECODE", "claude"),
    ("CLAUDE_CODE", "claude"),
    ("COPILOT_CLI", "github-copilot"),
    ("COPILOT_AGENT_SESSION_ID", "github-copilot"),
    ("GOOSE_TERMINAL", "goose"),
    ("GROK_AGENT", "grok"),
    ("FREEHAND_SESSION", "freehand"),
)
PURPOSE_HEADER = "X-Nace-Purpose"
SUBJECT_HEADER = "X-Nace-Subject"
TURN_HEADER = "X-Nace-Turn"
# The values Intern's client uses (`intern.system1.decisions`): what one request may hold and how requests are paced.
MAX_QUESTIONS_PER_CALL = 16
MAX_CONCURRENCY = 64
# A key that is wrong, revoked or not allowed the model: no wait or retry changes it.
REFUSED_STATUSES = (401, 403)
PACED_STATUSES = (429, 529)
PACE_S = 1 / 15
PACED_S = 300.0
CACHE_SIZE = 500
ATTEMPTS = 3
"""How many times an ask is sent while some of its answers are missing or do not fit their question."""
RETRY_WINDOW_S = 120.0
"""Intern waits up to half an hour for a System 1 that is down, since a run cannot go on without it; a command line
gives up sooner."""
CHARS_PER_TOKEN = 3.0
BOUNDED_HEAD_SHARE = 0.3
MEDIA_DATA_URL = re.compile(
    r"data:(?!text/)([\w.+-]+/[\w.+-]+)(?:;[\w.+-]+=[^;,\s]*)*;base64,([A-Za-z0-9+/=_-]*)", re.IGNORECASE
)
_ANSWER: TypeAdapter[Answer] = TypeAdapter(Answer)


class Usage(BaseModel):
    """What this client's asks have added up to: answered asks, failed ones, the requests that failed by kind
    (`failure_kind`; after the client's own retries, whether a later model or attempt answered the ask or not), and
    the tokens and cost the endpoint reported."""

    asks: int = 0
    failed: int = 0
    errors: dict[str, int] = {}
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class Reply(BaseModel):
    """A `/systemone` reply as this client reads it: the answers as sent, checked here against their questions, and
    the usage with its cost, which nace-sdk's own response leaves out."""

    answers: dict[str, Any] = {}
    usage: dict[str, Any] = {}


def bound(text: str, limit: int) -> str:
    """`text` within `limit` characters: its head and, with priority, its tail, at line breaks (Intern's cut). The
    marker counts toward the limit, so a client that cuts again to the same limit leaves it as it is."""
    if len(text) <= limit:
        return text
    room = max(limit - len("\n[... 0000000000 characters omitted ...]\n"), 0)
    head_size = int(room * BOUNDED_HEAD_SHARE)
    head = text[:head_size].rsplit("\n", 1)[0]
    tail = text[len(text) - (room - head_size) :]
    tail = tail.split("\n", 1)[1] if "\n" in tail else tail
    omitted = len(text) - len(head) - len(tail)
    return f"{head}\n[... {omitted} characters omitted ...]\n{tail}"


def without_media(text: str) -> str:
    return MEDIA_DATA_URL.sub(lambda m: f"[base64 data URL of type {m[1]}, {len(m[2])} characters]", text)


def failure_kind(error: BaseException) -> str:
    """How a request failed, as a count reads it: `HTTP 503`, `timeout`, `connection` or `unusable answer`."""
    if isinstance(error, nace_sdk.NaceAPITimeoutError):
        return "timeout"
    if isinstance(error, nace_sdk.NaceAPIConnectionError):
        return "connection"
    if isinstance(error, nace_sdk.NaceAPIError) and not isinstance(error, nace_sdk.NaceAPIResponseValidationError):
        return f"HTTP {error.status}"
    return "unusable answer"  # a reply that did not parse, or did not answer its questions


def fits(question: Question, answer: Answer) -> bool:
    if isinstance(question, ChoiceQuestion):
        return (
            isinstance(answer, ChoiceAnswer)
            and answer.choice in question.criteria
            and all(
                option in question.criteria and math.isfinite(p) and 0 <= p <= 1
                for option, p in answer.probabilities.items()
            )
        )
    return answer.type == question.type


def reported_cost(usage: Mapping[str, Any]) -> float:
    """What the reply's `usage` says the call cost (OpenRouter's `cost`, the upstream charge too over a BYOK key)."""

    def dollars(value: object) -> float:
        return float(value) if isinstance(value, int | float) and math.isfinite(value) and value >= 0 else 0.0

    cost = dollars(usage.get("cost"))
    details = usage.get("cost_details")
    if usage.get("is_byok") is True and isinstance(details, Mapping):
        cost += dollars(details.get("upstream_inference_cost"))
    return cost


def agent_of(env: Mapping[str, str]) -> str | None:
    """The coding agent ``env`` is a process of, by `AI_AGENT` or the variable it sets; None outside one."""
    name = env.get("AI_AGENT", "").strip() or next((agent for var, agent in AGENT_ENV if env.get(var)), "")
    if env.get("OPENCODE") == "1" and not name:
        name = "opencode"
    name = re.sub(r"[^A-Za-z0-9._@+-]", "", name)[:64]  # a header value Drex keeps
    return name or None


def api_root(base_url: str) -> str:
    """The API root nace-sdk takes: a base URL given with its `/v1` (`https://openrouter.ai/api/v1`) without it."""
    root = base_url.rstrip("/")
    return root.removesuffix("/v1")


class _Pacer:
    """Requests leave PACE_S apart, in the order they came, for PACED_S after the endpoint refused one (429, 529);
    at once otherwise. The console refuses requests that arrive together, so a search's waves are spaced once it
    has refused some (Intern's `DecisionsApiBackend.pace`)."""

    def __init__(self) -> None:
        self._paced_until = 0.0
        self._next_request = 0.0

    async def request(self, request: httpx.Request) -> None:
        now = time.monotonic()
        if now >= self._paced_until:
            return
        at = max(self._next_request, now)
        self._next_request = at + PACE_S
        await asyncio.sleep(at - now)

    async def response(self, response: httpx.Response) -> None:
        if response.status_code in PACED_STATUSES:
            self._paced_until = time.monotonic() + PACED_S


def connect(
    base_url: str,
    api_key: str,
    *,
    timeout_s: float = 10.0,
    retry_window_s: float = RETRY_WINDOW_S,
    transport: httpx.AsyncBaseTransport | None = None,
    agent: str | None = None,
) -> AsyncNaceClient:
    """nace-sdk's client for an endpoint of its own: it retries a failing request for up to `retry_window_s` and
    spaces its requests once the endpoint refused some; ``agent`` names the coding agent it runs under."""
    pacer = _Pacer()
    http = httpx.AsyncClient(
        transport=transport,
        # An attempt's limit, when the ask gives none of its own.
        timeout=httpx.Timeout(timeout_s),
        limits=httpx.Limits(max_connections=None, max_keepalive_connections=MAX_CONCURRENCY),
        event_hooks={"request": [pacer.request], "response": [pacer.response]},
    )
    return AsyncNaceClient(
        api_key=api_key,
        base_url=api_root(base_url),
        http_client=http,
        timeout=httpx.Timeout(timeout_s),
        retry=RetryPolicy(max_retries=1_000, backoff_initial=1.0, backoff_max=30.0, timeout=retry_window_s),
        client_info=CLIENT,
        headers={AGENT_HEADER: agent} if agent else None,
    )


class SystemOne:
    """A `Decider` over nace-sdk's client: `connect`'s, or Intern's (`ctx.decisions.nace()`).

    Args:
        client: Who answers `system_one`.
        name: The backend, for logs and errors.
        models: Asked in order, each after the one before failed; `[None]` asks the client's own (in Intern, the
            session's System 1, which has failover of its own).
        max_state_tokens: The longest state sent whole, or how to read it live (Intern's lowers to the model's
            window).

    An ask's `timeout_s` limits each of its attempts; without one the client's own limit does (Intern's is
    `[system1] timeout_s`).
    """

    def __init__(
        self,
        client: AsyncNaceClient,
        *,
        name: str,
        models: list[str | None] | None = None,
        max_state_tokens: int | Callable[[], int] = 32_768,
        max_concurrency: int = MAX_CONCURRENCY,
    ) -> None:
        self.name = name
        self.client = client
        self._models = models or [None]
        self._max_state_tokens = max_state_tokens
        self._slots = asyncio.Semaphore(max_concurrency)
        self._cache: OrderedDict[str, dict[str, Answer]] = OrderedDict()
        self.usage = Usage()

    @property
    def max_state_tokens(self) -> int:
        limit = self._max_state_tokens
        return limit() if callable(limit) else limit

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None, **kwargs: Any) -> SystemOne:
        env = os.environ if env is None else env
        key = env.get("SYSTEM1_API_KEY") or env.get("DREX_API_KEY") or env.get("NACE_API_KEY") or ""
        models = [m.strip() for m in env.get("SYSTEM1_MODEL", DEFAULT_MODEL).split(",") if m.strip()]
        kwargs.setdefault("agent", agent_of(env))
        return cls.on_its_own(env.get("SYSTEM1_BASE_URL") or DEFAULT_BASE_URL, key, models, **kwargs)

    @classmethod
    def on_its_own(
        cls,
        base_url: str,
        api_key: str,
        models: list[str],
        *,
        timeout_s: float = 10.0,
        max_state_tokens: int = 32_768,
        retry_window_s: float = RETRY_WINDOW_S,
        transport: httpx.AsyncBaseTransport | None = None,
        agent: str | None = None,
    ) -> SystemOne:
        """For any `/systemone` endpoint, by base URL, key and models (the first, then its fallbacks). A missing key
        fails at the first ask, so a command line can still say what to set."""
        if not models:
            raise ValueError("name at least one decision model")
        client = connect(
            base_url,
            api_key or "unset",
            timeout_s=timeout_s,
            retry_window_s=retry_window_s,
            transport=transport,
            agent=agent,
        )
        return cls(
            client,
            name=f"systemone:{models[0]}",
            models=list(models),
            max_state_tokens=max_state_tokens,
        )

    async def aclose(self) -> None:
        await self.client.aclose()

    async def _request(
        self, purpose: str, state: str, questions: dict[str, Question], at: dict[str, str], timeout_s: float | None
    ) -> dict[str, Answer]:
        """One request's answers, the models tried in order; what they cost goes into `usage`."""
        payload: dict[str, Any] = {
            name: q.model_copy(update={"instructions": without_media(q.instructions)}).model_dump()
            for name, q in questions.items()
        }
        error: Exception | None = None
        refusals = 0
        for n, model in enumerate(self._models):
            last = n == len(self._models) - 1
            try:
                reply = await self.client.system_one(
                    state, payload, model=model, timeout=timeout_s, extra_headers=at, response_model=Reply
                )  # a `timeout` of None is the client's own
                self.usage.cost_usd += reported_cost(reply.usage)
                self.usage.input_tokens += int(reply.usage.get("input_tokens") or reply.usage.get("prompt_tokens") or 0)
                self.usage.output_tokens += int(
                    reply.usage.get("output_tokens") or reply.usage.get("completion_tokens") or 0
                )
                answers = {
                    name: _ANSWER.validate_python(_scaled(questions.get(name), a)) for name, a in reply.answers.items()
                }
                if not last and any(n not in answers or not fits(q, answers[n]) for n, q in questions.items()):
                    raise ValueError(f"{model} gave no usable answer for every question")
                return answers
            except (nace_sdk.NaceError, ValueError, TypeError, KeyError) as e:
                error = e
                kind = failure_kind(e)
                self.usage.errors[kind] = self.usage.errors.get(kind, 0) + 1
                refusals += isinstance(e, nace_sdk.NaceAPIError) and e.status in REFUSED_STATUSES
        if refusals == len(self._models):
            raise Unavailable(f"System 1 ({self.name}) refused the key: {error}", kind="refused")
        raise Unavailable(
            f"System 1 ({self.name}) did not answer {purpose}: {type(error).__name__}: {error}",
            kind=failure_kind(error) if error is not None else "error",
        )

    async def _decide(
        self, purpose: str, state: str, questions: dict[str, Question], at: dict[str, str], timeout_s: float | None
    ) -> dict[str, Answer]:
        items = list(questions.items())
        if len(items) <= MAX_QUESTIONS_PER_CALL:
            return await self._request(purpose, state, questions, at, timeout_s)
        batches = [dict(items[i : i + MAX_QUESTIONS_PER_CALL]) for i in range(0, len(items), MAX_QUESTIONS_PER_CALL)]
        outcomes = await asyncio.gather(
            *(self._request(purpose, state, batch, at, timeout_s) for batch in batches), return_exceptions=True
        )
        results = [r for r in outcomes if isinstance(r, dict)]
        if not results:
            error = next(r for r in outcomes if isinstance(r, BaseException))
            raise error
        return {name: answer for r in results for name, answer in r.items()}

    async def ask(
        self,
        purpose: str,
        state: str,
        questions: dict[str, Question],
        *,
        turn: int | None = None,
        subject: str | None = None,
        timeout_s: float | None = None,
    ) -> dict[str, Answer]:
        sent = without_media(bound(state, int(self.max_state_tokens * CHARS_PER_TOKEN)))
        key = hashlib.sha256(
            json.dumps([self.name, state, {k: q.model_dump() for k, q in questions.items()}]).encode()
        ).hexdigest()
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        # Who asks, about what and in which turn, for Intern's `decision` events; headers an endpoint ignores.
        at = {PURPOSE_HEADER: purpose}
        if subject:
            at[SUBJECT_HEADER] = quote(subject)
        if turn is not None:
            at[TURN_HEADER] = str(turn)
        kept: dict[str, Answer] = {}
        try:
            for _ in range(ATTEMPTS):
                asking = {n: q for n, q in questions.items() if n not in kept}
                async with self._slots:
                    result = await self._decide(purpose, sent, asking, at, timeout_s)
                kept |= {n: a for n, a in result.items() if n in asking and fits(asking[n], a)}
                if not set(questions) - set(kept):
                    break
            else:
                missing = ", ".join(sorted(set(questions) - set(kept)))
                raise Unavailable(
                    f"System 1 ({self.name}) gave no usable answer for {missing} to {purpose}", kind="unusable answer"
                )
        except Unavailable:
            self.usage.failed += 1
            raise
        answers = {n: kept[n] for n in questions}
        self.usage.asks += 1
        self._cache[key] = answers
        if len(self._cache) > CACHE_SIZE:
            self._cache.popitem(last=False)
        return answers


def _scaled(question: Question | None, answer: object) -> object:
    """A score as `/systemone` sends it (the expected level, 0 to levels - 1, its probabilities by level) on the
    engine's scale: 0 to 1, the probabilities a list in level order, the levels as the legend."""
    if not isinstance(question, ScoreQuestion) or not isinstance(answer, dict) or "score" not in answer:
        return answer
    levels = len(question.criteria)
    p = answer.get("probabilities")
    return {
        **answer,
        "score": min(max(float(answer["score"]) / (levels - 1), 0.0), 1.0),
        "probabilities": [float(p.get(str(i), 0.0)) for i in range(levels)] if isinstance(p, dict) else [],
        "legend": question.criteria,
    }
