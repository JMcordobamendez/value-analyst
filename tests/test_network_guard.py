"""The guard that keeps every test on this machine (``netguard``): each way out it closes, tried."""

import asyncio
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# names and addresses that lead nowhere: a reserved domain and the documentation network (RFC 5737)
NAME, ADDRESS = "nothing.invalid", "192.0.2.1"
BLOCKED = "a test reached the network"


def udp():
    return socket.socket(socket.AF_INET, socket.SOCK_DGRAM)


def blocked(call):
    with pytest.raises(pytest.fail.Exception, match=BLOCKED):
        call()


# ------------------------------------------------------------------------------------- this process


@pytest.mark.parametrize("call", [
    lambda: socket.getaddrinfo(NAME, 443),
    lambda: socket.getaddrinfo(NAME.encode(), 443),
    lambda: socket.gethostbyname(NAME),
    lambda: socket.gethostbyname_ex(NAME),
    lambda: socket.gethostbyaddr(ADDRESS),
    lambda: socket.getnameinfo((ADDRESS, 443), 0),
    lambda: socket.create_connection((NAME, 443), timeout=1)],
    ids=["getaddrinfo", "getaddrinfo-bytes", "gethostbyname", "gethostbyname_ex", "gethostbyaddr",
         "getnameinfo", "create_connection"])
def test_no_name_but_localhost_is_resolved(call):
    blocked(call)


def test_no_datagram_leaves_the_machine():
    with udp() as sock:
        sock.settimeout(1)
        blocked(lambda: sock.sendto(b"x", (ADDRESS, 9)))
        blocked(lambda: sock.sendto(b"x", 0, (ADDRESS, 9)))
        blocked(lambda: sock.sendmsg([b"x"], [], 0, (ADDRESS, 9)))
        blocked(lambda: sock.connect((ADDRESS, 9)))


@pytest.mark.parametrize("call", ["connect", "connect_ex", "sendto"])
def test_a_name_in_an_address_is_refused_before_it_is_looked_up(call):
    with udp() as sock:
        args = (b"x", (NAME, 9)) if call == "sendto" else ((NAME, 9),)
        blocked(lambda: getattr(sock, call)(*args))


def test_the_socket_under_the_socket_module_is_guarded_too():
    import _socket

    blocked(lambda: _socket.getaddrinfo(NAME, 443))
    sock = _socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        blocked(lambda: sock.sendto(b"x", (ADDRESS, 9)))
    finally:
        sock.close()


def test_no_connection_leaves_the_machine():
    with socket.socket() as sock:
        sock.settimeout(1)
        blocked(lambda: sock.connect((ADDRESS, 443)))
        blocked(lambda: sock.connect_ex((ADDRESS, 443)))


def test_loopback_goes_on_working():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        with socket.create_connection(("localhost", server.getsockname()[1]), timeout=5) as client:
            peer, _ = server.accept()
            client.sendall(b"ok")
            with peer:
                assert peer.recv(2) == b"ok"
    with udp() as inbox, udp() as outbox:
        inbox.bind(("127.0.0.1", 0))
        inbox.settimeout(5)
        outbox.sendto(b"ok", inbox.getsockname())
        assert inbox.recv(2) == b"ok"
    assert socket.gethostbyname("localhost").startswith("127.")
    assert socket.getaddrinfo(None, 0) and socket.getaddrinfo("::1", 80) and socket.getaddrinfo(ADDRESS, 80)


def test_no_proxy_variable_reaches_a_test():
    found = {k: v for k, v in os.environ.items() if k.lower().endswith("_proxy")}
    assert found == {}


def test_a_proxy_of_the_shell_that_runs_the_tests_hears_nothing():
    """The reviewer's hole: with ``HTTPS_PROXY`` at loopback, a test sent the false proxy ``CONNECT
    nothing.invalid:443``. Here the whole of pytest is started with such a shell."""
    heard = []
    with socket.socket() as proxy:
        proxy.bind(("127.0.0.1", 0))
        proxy.listen(1)

        def listen():
            try:
                peer, _ = proxy.accept()
            except OSError:
                return  # closed: nobody came
            with peer:
                heard.append(peer.recv(200))

        thread = threading.Thread(target=listen, daemon=True)
        thread.start()
        address = f"http://127.0.0.1:{proxy.getsockname()[1]}"
        env = {**os.environ, "HTTPS_PROXY": address, "https_proxy": address, "ALL_PROXY": address}
        done = _pytest_in_a_child(env, "test_a_request_through_the_shell_s_proxy_probe",
                                  "test_no_proxy_variable_reaches_a_test")
        proxy.shutdown(socket.SHUT_RDWR)
    thread.join(5)
    assert heard == []
    assert done.returncode == 0, done.stdout + done.stderr


def test_a_request_through_the_shell_s_proxy_probe():
    """Run by the test above under a proxy; alone it says that a request out fails the test."""
    import httpx

    blocked(lambda: httpx.get(f"https://{NAME}/", timeout=2))


def _pytest_in_a_child(env, *names):
    """A new pytest with ``env``, as a shell would start it: the guard of this one, which cleans the
    environment of every child and puts itself in its path, is stepped round, so ``conftest`` alone acts."""
    argv = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
            *(f"{Path(__file__)}::{name}" for name in names)]
    env = {**env, "PYTHONPATH": str(ROOT / "src")}
    start = getattr(subprocess.Popen.__init__, "unguarded", subprocess.Popen.__init__)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(subprocess.Popen, "__init__", start)
        return subprocess.run(argv, env=env, cwd=ROOT, capture_output=True, text=True, timeout=120)


# ------------------------------------------------------------------------------------- child processes

REACH = {
    "dns": f"import socket; socket.getaddrinfo({NAME!r}, 443)",
    "udp": f"import socket; socket.socket(type=socket.SOCK_DGRAM).sendto(b'x', ({ADDRESS!r}, 9))",
    "tcp": f"import socket; s = socket.socket(); s.settimeout(1); s.connect(({ADDRESS!r}, 443))",
}


def child(code, **more):
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60, **more)


@pytest.mark.parametrize("how", REACH)
def test_a_child_does_not_reach_out(how):
    done = child(REACH[how])
    assert done.returncode != 0 and BLOCKED in done.stderr, done.stderr


def test_a_child_given_an_environment_of_its_own_does_not_reach_out():
    """As the MCP tests start the server: a bare environment with its own PYTHONPATH and a proxy."""
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT / "src"),
           "HTTPS_PROXY": "http://127.0.0.1:9"}
    done = child(REACH["dns"], env=env)
    assert BLOCKED in done.stderr, done.stderr
    done = child("import os, valor; print(os.environ.get('HTTPS_PROXY'), valor.__file__)", env=env)
    assert done.stdout.split() == ["None", str(ROOT / "src" / "valor" / "__init__.py")], done.stderr


def test_a_child_with_its_environment_given_by_position_does_not_reach_out():
    nothing = [-1, None, None, None, subprocess.PIPE, None, True, False, None, {}]  # up to ``env``
    with subprocess.Popen([sys.executable, "-c", REACH["dns"]], *nothing) as process:
        assert BLOCKED in process.stderr.read().decode()


def test_a_child_started_without_popen_does_not_reach_out(tmp_path):
    log = tmp_path / "log"
    assert os.system(f'"{sys.executable}" -c "{REACH["dns"]}" 2> "{log}"') != 0
    assert BLOCKED in log.read_text()


def test_a_grandchild_does_not_reach_out():
    code = ("import subprocess, sys\n"
            f"sys.exit(subprocess.run([sys.executable, '-c', {REACH['dns']!r}], env={{}}).returncode)")
    done = child(code)
    assert done.returncode != 0 and BLOCKED in done.stderr, done.stderr


def test_a_child_started_by_asyncio_does_not_reach_out():
    async def start():
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-c", REACH["dns"], env={}, stderr=asyncio.subprocess.PIPE)
        _, errors = await process.communicate()
        return errors.decode()

    assert BLOCKED in asyncio.run(start())


def test_a_child_reaches_loopback():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        done = child("import socket; socket.create_connection(('localhost', "
                     f"{server.getsockname()[1]}), timeout=5); print('ok')")
    assert done.stdout == "ok\n", done.stderr
