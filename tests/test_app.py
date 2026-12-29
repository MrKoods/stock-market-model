import asyncio
import json
import shutil
from pathlib import Path

import pytest

from stock_market_model import cli, config, mcp_server, pipeline, sec

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def sample(tmp_path):
    shutil.copytree(REPO / "data" / "sample", tmp_path / "data" / "sample")


def test_demo_matches_the_filing(sample):
    r = cli.demo()
    assert r["status"] == "verified" and r["terms"]["outside_date"] == "2027-02-26"
    assert r["market"]["offer"] == pytest.approx(46.49, abs=0.01)  # the filing prints this value itself
    assert r["market"]["odds"] == pytest.approx(0.717, abs=0.001)


def test_demo_prints_plain_words(sample, capsys):
    assert cli.main(["demo"]) == 0
    assert "The market's odds that it closes: 72%" in capsys.readouterr().out


def test_no_odds_when_the_readings_disagree(sample):
    d = json.loads((REPO / "data/sample/atleos.json").read_text(encoding="utf-8"))
    replies = iter([d["reading_a"], d["reading_b"] | {"cash_per_share": 31}])
    r = pipeline.assess("X", "DEFM14A", d["text"], lambda t: pytest.fail("no price needed"), "NATL",
                        runner=lambda *_: {"result": json.dumps(next(replies, {}))})  # fmt: skip
    assert r["market"] is None and "check out" in r["refused"]


def test_an_empty_record_is_intact(capsys):
    assert cli.main(["record"]) == 0
    assert mcp_server.record_status()["forecasts"] == 0


def test_tools_are_marked_read_only():
    pytest.importorskip("mcp")
    tools = asyncio.run(mcp_server.build().list_tools())
    assert len(tools) == 3 and all(t.annotations.read_only_hint for t in tools)


def test_sec_needs_a_contact_and_reads_only_sec():
    with pytest.raises(RuntimeError, match="SEC_EDGAR_USER_AGENT"):
        sec.get("https://www.sec.gov/")
    with pytest.raises(ValueError, match="only sec.gov"):
        sec.text_of("https://www.sec.gov.example.com/")


def test_filing_pages_become_text():
    page = "<head><title>x</title></head><p>Price&nbsp;<b>$36.00</b></p><div style='display:none'>hidden</div>"
    assert sec.to_text(page) == "Price $36.00"


def test_settings_come_from_the_environment_then_the_file(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text('A="from file"\nEMPTY=\n', encoding="utf-8")
    assert config.setting("A") == "from file" and config.setting("EMPTY", "default") == "default"
    monkeypatch.setenv("A", "from env")
    assert config.setting("A") == "from env"
