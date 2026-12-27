import pytest
from backend import discovery


@pytest.fixture(autouse=True)
def allow_temp_folders(monkeypatch):
    # Windows temp folders live in AppData, which is normally protected
    monkeypatch.setattr(discovery, "protected_roots", lambda: [])
