"""The walk's judgments: an opened folder's children and the entered groups' files share states, none of which the
client would cut."""

from __future__ import annotations

import re
from pathlib import Path

from drexhunt.locate.questions import CODE
from drexhunt.locate.search import CARDS_PER_STATE, CHARS_PER_TOKEN, search
from drexhunt.standalone import fresh_index
from drexhunt.systemone import SystemOne

from .conftest import Endpoint

#: Small enough that a folder's files take several states.
STATE_TOKENS = 400
JUDGED = ("Candidate files", "Candidate folders or groups of files")


def cards(state: str) -> dict[str, str]:
    parts = re.split(r"^\[(\w+)\] ", state.partition("\n\n")[2], flags=re.M)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}


async def test_cards_share_states_and_no_state_is_cut_past_a_card(tmp_path: Path, endpoint: Endpoint):
    root = tmp_path / "repo"
    for part in ("orders", "shipping", "accounts"):
        (root / part).mkdir(parents=True)
        for n in range(12):
            (root / part / f"step{n}.py").write_text(f"def {part}_step_{n}(x):\n    '''Step {n} of {part}.'''\n")
    (root / "accounts" / "billing.py").write_text(
        "def invoice_total(lines):\n    '''The invoice total: every line's amount, with tax.'''\n"
    )
    index = fresh_index(root, quiet=True)
    url, transport = "https://system1.example/v1", endpoint.transport()
    decider = SystemOne.on_its_own(url, "key", ["drex-latest"], max_state_tokens=STATE_TOKENS, transport=transport)
    result = await search(index, root, "where is the invoice total computed with tax", decider, CODE)
    assert result.files[0][0] == "accounts/billing.py"

    judged = [r for r in endpoint.requests if r["state"].split("\n\n", 2)[1].split(":\n")[0] in JUDGED]
    assert judged and any(len(r["questions"]) > 1 for r in judged)
    for r in judged:
        assert len(r["questions"]) <= CARDS_PER_STATE
        assert set(cards(r["state"])) == set(r["questions"])  # every card asked about is in its state
        assert len(r["questions"]) == 1 or len(r["state"]) <= STATE_TOKENS * CHARS_PER_TOKEN
