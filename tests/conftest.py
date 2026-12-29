import pytest


@pytest.fixture(autouse=True)
def _own_folder(tmp_path, monkeypatch):
    """Every test writes to a temporary folder and never sees real keys."""
    monkeypatch.setenv("SMM_ROOT", str(tmp_path))
    for name in (
        "SEC_EDGAR_USER_AGENT", "ANTHROPIC_API_KEY", "SMM_USE_PLAN", "SMM_ALERT_URL", "SMM_ANSWER_URL", "SMM_N8N_KEY",
    ):  # fmt: skip
        monkeypatch.delenv(name, raising=False)
