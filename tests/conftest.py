import ipaddress
import socket

import pytest

_connect, _connect_ex = socket.socket.connect, socket.socket.connect_ex


def _local(sock, address) -> bool:
    if sock.family == socket.AF_UNIX:
        return True
    host = address[0]
    try:
        return host == "localhost" or ipaddress.ip_address(host.split("%")[0]).is_loopback
    except ValueError:
        return False


def _guarded(call):
    def connect(sock, address):
        if not _local(sock, address):  # pytest.fail is a BaseException: no `except Exception` hides it
            pytest.fail(f"a test reached the network: {address}", pytrace=True)
        return call(sock, address)
    return connect


@pytest.fixture(scope="session", autouse=True)
def _no_network():
    """No test leaves the machine: not the SEC, not Alpha Vantage. A cache seeded with a date goes
    stale as real days pass, and then an online test would go and ask the real site."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(socket.socket, "connect", _guarded(_connect))
        patch.setattr(socket.socket, "connect_ex", _guarded(_connect_ex))
        yield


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
