import json
import subprocess

import pytest

from stock_market_model import llm, trace


def test_json_is_found_in_prose_and_fences():
    assert llm.extract_json('Sure:\n```json\n[{"a": 1}]\n```') == [{"a": 1}]
    assert llm.extract_json('Here: {"p": 0.9, "votes": ["target"]} done') == {"p": 0.9, "votes": ["target"]}
    with pytest.raises(llm.LLMError):
        llm.extract_json("no json here")


def test_a_failed_call_is_retried_and_both_are_traced():
    replies = iter([{"is_error": True, "result": "overloaded"}, {"result": '{"p": 0.5}', "total_cost_usd": 0.01}])
    assert llm.ask("read", "x", runner=lambda *_: next(replies)) == {"p": 0.5}
    assert [r["status"] for r in trace.load()] == ["error", "ok"]
    assert trace.summary() == {}  # replayed answers are not a cost
    assert trace.summary(trace.load())["read/sonnet"] | {"p50_seconds": 0, "p95_seconds": 0} == {
        "calls": 2, "ok_rate": 0.5, "p50_seconds": 0, "p95_seconds": 0, "cost_usd": 0.01}  # fmt: skip


def test_it_gives_up_with_a_clear_error():
    with pytest.raises(llm.LLMError, match="failed 2 times"):
        llm.ask("read", "x", runner=lambda *_: {"result": "sorry"})


def test_the_real_call_has_no_tools_no_stray_key_and_a_short_command(monkeypatch):
    seen = {}

    def fake(cmd, **kw):
        seen.update(cmd=cmd, **kw)
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({"result": "{}"}), stderr="")

    monkeypatch.setattr(llm.subprocess, "run", fake)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    llm.cli_runner("x" * 100_000, "haiku", 10)
    assert seen["cmd"][seen["cmd"].index("--tools") + 1] == "" and "--strict-mcp-config" in seen["cmd"]
    assert "ANTHROPIC_API_KEY" not in seen["env"]
    assert len(seen["input"]) == 100_000 and len(" ".join(seen["cmd"])) < 2_000  # Windows' command limit


def test_a_broken_answer_is_not_replaced_by_a_list_inside_it():
    with pytest.raises(llm.LLMError):
        llm.extract_json('{"approvals": ["HSR", "EU"], "price": 1.0.0}')
    assert llm.extract_json('{"quote": "two\nlines", "votes": ["target"]}') == {
        "quote": "two\nlines",
        "votes": ["target"],
    }
