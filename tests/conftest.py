"""Test-wide setup.

Fake Onshape keys when the machine has none. Measured 2026-12-17 on a fresh
clone with no `.env`, which is what a cloud session gets: 5 tests failed.
They build a client (`OnshapeApiClient.from_env`) only to be refused before
any request is sent, so the keys are never used. Real keys, from `.env` or
the environment, are left alone: `load_dotenv` does not override a variable
that is already set, so these are set only when neither exists.

No test may leave the machine. Measured 2026-12-21: "keys are never used" was
false for `test_an_unknown_name_explains_itself`, which built the real client
and sent ~20 `GET .../elements` reads (the agent proxy refused them with 403
here). With a real `.env` those are signed requests that spend the annual
allocation on every `pytest` run, and `TabIndex._load` swallows the failure, so
the test still passed. `_no_network` below turns any such attempt into a
failure of the test that made it.
"""

from __future__ import annotations

import os
import socket
from pathlib import Path
from urllib.parse import urlparse

import pytest

_REPO = Path(__file__).resolve().parent.parent

if not (_REPO / ".env").exists():
    for name in ("ONSHAPE_ACCESS_KEY", "ONSHAPE_SECRET_KEY"):
        os.environ.setdefault(name, "offline-test-key-not-real")


def _proxy_port() -> int | None:
    """The agent proxy listens on loopback, so "loopback is safe" would let
    every request out through it (measured 2026-12-21)."""
    for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        port = urlparse(os.environ.get(name, "")).port
        if port:
            return port
    return None


def _leaves_the_machine(address: object, proxy_port: int | None) -> bool:
    if not (isinstance(address, tuple) and len(address) >= 2):
        return False  # AF_UNIX path, socketpair
    host, port = str(address[0]), address[1]
    if port == proxy_port:
        return True
    return host not in ("", "localhost", "::1") and not host.startswith("127.")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """Refuse every connection that would leave the machine, and fail the test
    that tried. Raising alone is not enough: code that catches `Exception`
    (TabIndex._load does) would hide it."""
    attempts: list[object] = []
    proxy_port = _proxy_port()
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex

    def connect(self, address):
        if _leaves_the_machine(address, proxy_port):
            attempts.append(address)
            raise OSError(f"tests must not use the network: {address!r}")
        return real_connect(self, address)

    def connect_ex(self, address):
        if _leaves_the_machine(address, proxy_port):
            attempts.append(address)
            return 111  # ECONNREFUSED
        return real_connect_ex(self, address)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    yield attempts
    assert not attempts, f"this test tried to reach the network: {attempts}"
