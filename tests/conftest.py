import pytest

@pytest.fixture(autouse=True)
def disable_external_history(monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_AUTO_HISTORY','0')
