"""The questions drexhunt asks System 1, the answers it gets, and who answers them (`Decider`).

The three question types and their answers are the `/systemone` wire format, field for field as Intern sends them
(`intern.ext.decisions`): choice (pick one named option), score (a place on an ordered scale) and noul (the
probability a statement about the state is true). The engine asks through a `Decider` and never answers a question
itself. There is one, `drexhunt.systemone.SystemOne`, over nace-sdk's client: on its own the client of any
`/systemone` endpoint, and inside Intern the session's, with its model, failover, prices and cost total.
"""

from __future__ import annotations

from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, Field


class ChoiceQuestion(BaseModel):
    type: Literal["choice"] = "choice"
    instructions: str
    criteria: dict[str, str] = Field(description="Option name to what it means.", min_length=2)


class ScoreQuestion(BaseModel):
    type: Literal["score"] = "score"
    instructions: str
    criteria: list[str] = Field(description="Scale anchors, low first.", min_length=2)


class NoulQuestion(BaseModel):
    type: Literal["noul"] = "noul"
    instructions: str


Question = Annotated[ChoiceQuestion | ScoreQuestion | NoulQuestion, Field(discriminator="type")]


class Unavailable(Exception):
    """System 1 did not answer an ask, or every model refused the key. ``kind`` says how, for a count an agent can
    read: `HTTP 503`, `timeout`, `connection`, `unusable answer`, or `refused` (the key: no other ask can succeed)."""

    def __init__(self, message: str, kind: str = "error") -> None:
        super().__init__(message)
        self.kind = kind


class ChoiceAnswer(BaseModel):
    type: Literal["choice"] = "choice"
    choice: str
    probabilities: dict[str, float] = Field(default_factory=dict)
    confidence: float | None = None


class ScoreAnswer(BaseModel):
    type: Literal["score"] = "score"
    score: float = Field(ge=0, le=1, description="Expected position on the scale: 0 is the first level, 1 the last.")
    probabilities: list[float] = Field(
        default_factory=list, description="Each level's probability, lowest first; empty when the backend gives none."
    )
    legend: list[str] = Field(default_factory=list, description="The question's levels, lowest first.")
    confidence: float | None = None


class NoulAnswer(BaseModel):
    type: Literal["noul"] = "noul"
    noul: float = Field(ge=0, le=1)


Answer = Annotated[ChoiceAnswer | ScoreAnswer | NoulAnswer, Field(discriminator="type")]


class Usage(Protocol):
    """What a Decider's asks have added up to so far, as a search's trace reports it."""

    @property
    def asks(self) -> int: ...

    @property
    def cost_usd(self) -> float: ...


class Decider(Protocol):
    """Answers the engine's questions: one ask is one state and the questions about it, answered by System 1 or not
    at all (an error, once its client has retried as it does). `purpose` names the caller in the client's events
    (`workspace.files`); `turn` and `subject` (what is judged, such as a path) go with them, and `timeout_s` replaces
    the client's own limit for this ask."""

    @property
    def name(self) -> str:
        """The backend that answers, for logs and errors."""
        ...

    @property
    def max_state_tokens(self) -> int:
        """The longest state the client sends: a longer one is cut to its head and tail first."""
        ...

    @property
    def usage(self) -> Usage: ...

    async def ask(
        self,
        purpose: str,
        state: str,
        questions: dict[str, Question],
        *,
        turn: int | None = None,
        subject: str | None = None,
        timeout_s: float | None = None,
    ) -> dict[str, Answer]: ...
