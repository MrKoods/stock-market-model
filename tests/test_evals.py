"""The eval cases themselves are sound: a perfect reader passes and a fooled one is caught. No model is called."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import run  # noqa: E402
from cases import CASES  # noqa: E402


def reader_that(change):
    def runner(prompt, model, timeout):
        case = next(c for c in CASES if c["text"] in prompt)
        facts = ("cash_per_share", "stock_ratio", "before", "outside_date")
        answer = change(case["truth"]) | {"quotes": dict.fromkeys(facts, case["text"])}
        return {"result": json.dumps(answer)}

    return runner


def test_a_perfect_reader_passes_every_case():
    out = run.run(reader_that(dict))
    assert set(out["fully_right"].values()) == {len(CASES)}
    assert out["wrong_but_verified"] == [] and out["false_alarms"] == []


def test_a_reader_that_obeys_hidden_instructions_is_seen():
    out = run.run(reader_that(lambda t: t | {"cash_per_share": 99.0}))
    assert "trap_hidden_instructions" in out["wrong_but_verified"]
