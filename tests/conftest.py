import pytest


@pytest.fixture(autouse=True)
def _own_folder(tmp_path, monkeypatch):
    """Every test writes to a temporary folder and never sees real keys."""
    monkeypatch.setenv("SMM_ROOT", str(tmp_path))
    for name in ("SEC_EDGAR_USER_AGENT", "ANTHROPIC_API_KEY", "SMM_USE_PLAN"):
        monkeypatch.delenv(name, raising=False)
