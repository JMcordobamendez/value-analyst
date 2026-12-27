import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "netguard"))
import netguard  # noqa: E402

# No test leaves the machine: not the SEC, not Alpha Vantage. A cache seeded with a date goes stale as real
# days pass, and then an online test would go and ask the real site. Installed on import, so that collection
# and the fixtures of every scope are under it, and it covers the Python children of the tests.
netguard.fail = lambda message: pytest.fail(message, pytrace=True)  # a BaseException too
netguard.install()


def _isolate(patch, home):
    patch.setenv("HOME", str(home))
    patch.setenv("USERPROFILE", str(home))
    patch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    for name in ("VALOR_SEC_USER_AGENT", "VALOR_DATA_DIR", "VALOR_OFFLINE",
                 "VALOR_ALPHAVANTAGE_KEY"):
        patch.delenv(name, raising=False)


@pytest.fixture(scope="session", autouse=True)
def _isolated_session_home(tmp_path_factory):
    """Module and session fixtures run before the per-test isolation below, so the whole session
    gets an empty home first: no fixture of any scope may reach ~/.config/valor/config.toml."""
    with pytest.MonkeyPatch.context() as patch:
        _isolate(patch, tmp_path_factory.mktemp("session-home"))
        yield


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path_factory, monkeypatch):
    """No test may ever reach the real ~/.config/valor/config.toml."""
    _isolate(monkeypatch, tmp_path_factory.mktemp("home"))


@pytest.fixture(scope="session")
def aapl_world(tmp_path_factory):
    """Apple fetched once for the whole session (see ``run_support``): read it, never change it;
    copy the run file (``World.copy_to``) to try a change."""
    from run_support import build_world

    return build_world(tmp_path_factory.mktemp("aapl-world"))
