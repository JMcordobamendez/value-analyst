"""The guard that keeps the tests on this machine: in the pytest process (``conftest``) and in every Python
child of it (``sitecustomize``, found through ``PYTHONPATH``). It is for the tests alone.

It stops name resolution of anything but localhost, and a connection or a datagram to anything but loopback,
and it takes the proxy variables out of the environment: a proxy at loopback would carry a request out. A
child that is not Python has the clean environment and nothing else."""

import ipaddress
import os
import socket
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


class NetworkReached(BaseException):  # no `except Exception` hides it
    pass


def _raise(message):
    raise NetworkReached(message)


fail = _raise  # conftest puts pytest's own in its place
_installed = False


def _address(host):
    try:
        return ipaddress.ip_address(host.split("%")[0])
    except ValueError:
        return None


def _text(host):
    return host.decode("ascii", "replace") if isinstance(host, (bytes, bytearray)) else host


def _loopback(host) -> bool:
    host = _text(host)
    if host == "localhost":
        return True
    address = _address(host)
    return address is not None and address.is_loopback


def _refuse(what):
    fail(f"a test reached the network: {what}")


def _check_target(sock, address):
    """A connection or a datagram: only to loopback, on an internet socket."""
    if sock.family in (socket.AF_INET, socket.AF_INET6) and not _loopback(address[0]):
        _refuse(address)


def _audit(event, args):
    """The backstop, for whoever calls ``_socket`` itself or kept a function from before."""
    if event == "socket.getaddrinfo":  # an address in figures, or none, asks no name server
        host = _text(args[0])
        if host and host != "localhost" and _address(host) is None:
            _refuse(f"the name {host}")
    elif event == "socket.gethostbyname":
        host = _text(args[0])
        if host != "localhost" and _address(host) is None:
            _refuse(f"the name {host}")
    elif event == "socket.gethostbyaddr":
        if not _loopback(args[0]):
            _refuse(f"the name of {_text(args[0])}")
    elif event == "socket.getnameinfo":
        if not _loopback(args[0][0]):
            _refuse(f"the name of {args[0]}")
    elif event in ("socket.connect", "socket.sendto", "socket.sendmsg") and args[1] is not None:
        _check_target(args[0], args[1])


def _guard_methods():
    """A name given to ``connect`` or ``sendto`` is looked up before the audit event is raised, so these are
    checked before the call."""
    def guarded(name, address_of):
        call = getattr(socket.socket, name)

        def method(sock, *args):
            address = address_of(args)
            if address is not None:
                _check_target(sock, address)
            return call(sock, *args)
        setattr(socket.socket, name, method)

    guarded("connect", lambda args: args[0])
    guarded("connect_ex", lambda args: args[0])
    guarded("sendto", lambda args: args[-1] if len(args) > 1 else None)
    guarded("sendmsg", lambda args: args[3] if len(args) > 3 else None)


def clean(env) -> dict:
    """``env`` for a child: no proxy, and this guard first in its ``PYTHONPATH``."""
    out = {k: v for k, v in env.items() if not os.fsdecode(k).lower().endswith("_proxy")}
    path = [p for p in os.fsdecode(out.get("PYTHONPATH", "")).split(os.pathsep) if p and p != HERE]
    out["PYTHONPATH"] = os.pathsep.join([HERE, *path])
    return out


def _guard_children():
    """A child may be given an environment of its own (the MCP tests): it is cleaned all the same.
    ``asyncio`` starts its processes through ``Popen`` too."""
    start = subprocess.Popen.__init__
    position = start.__code__.co_varnames.index("env") - 1  # without self

    def __init__(self, *args, **kwargs):
        args = list(args)
        if len(args) > position:
            args[position] = clean(os.environ if args[position] is None else args[position])
        else:
            given = kwargs.get("env")
            kwargs["env"] = clean(os.environ if given is None else given)
        start(self, *args, **kwargs)

    __init__.unguarded = start
    subprocess.Popen.__init__ = __init__


def install():
    global _installed
    if _installed:
        return
    _installed = True
    mine = clean(os.environ)
    for name in [n for n in os.environ if n not in mine]:
        del os.environ[name]
    os.environ["PYTHONPATH"] = mine["PYTHONPATH"]  # for what starts a child without Popen
    _guard_methods()
    _guard_children()
    sys.addaudithook(_audit)
