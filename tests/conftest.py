import pytest


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path_factory, monkeypatch):
    """No test may ever reach the real ~/.config/valor/config.toml."""
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    for name in ("VALOR_SEC_USER_AGENT", "VALOR_DATA_DIR", "VALOR_OFFLINE",
                 "VALOR_ALPHAVANTAGE_KEY"):
        monkeypatch.delenv(name, raising=False)
