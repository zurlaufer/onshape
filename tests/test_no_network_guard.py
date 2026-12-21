"""The guard in conftest.py: a test that reaches for the network must fail."""

from __future__ import annotations

import socket

import pytest

from tests.conftest import _leaves_the_machine


def test_a_connection_off_the_machine_is_refused_and_recorded(_no_network):
    with socket.socket() as sock:
        with pytest.raises(OSError, match="must not use the network"):
            sock.connect(("cad.onshape.com", 443))
    assert _no_network == [("cad.onshape.com", 443)]
    _no_network.clear()  # this test provoked it on purpose


def test_connect_ex_is_refused_too(_no_network):
    with socket.socket() as sock:
        assert sock.connect_ex(("203.0.113.7", 443)) != 0
    assert _no_network == [("203.0.113.7", 443)]
    _no_network.clear()


def test_the_loopback_proxy_counts_as_leaving_the_machine():
    """The agent proxy is on 127.0.0.1; letting loopback through let every
    request out (measured 2026-12-21)."""
    assert _leaves_the_machine(("127.0.0.1", 46795), proxy_port=46795)
    assert not _leaves_the_machine(("127.0.0.1", 8000), proxy_port=46795)
    assert not _leaves_the_machine("/tmp/some.sock", proxy_port=46795)
    assert _leaves_the_machine(("10.0.0.5", 80), proxy_port=None)
