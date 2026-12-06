"""Air-gap enforcement pytest fixtures.

Provides the `enforce_air_gap` fixture which intercepts outbound socket connections
and DNS resolution calls, and sets offline environment flags per D-09 and AIR-01.

Note: Socket/DNS monkeypatching is a testing safeguard, not an OS-level kernel sandbox.
"""

from __future__ import annotations

import socket
import pytest
from dharanex.core.airgap import AirGapViolationError


@pytest.fixture
def enforce_air_gap(monkeypatch: pytest.MonkeyPatch) -> None:
    """Block all outbound socket connections and DNS resolution during offline tests."""

    def _blocked_connect(self, address, *args, **kwargs):
        raise AirGapViolationError(
            f"Air-gap violation: outbound socket.connect attempted to {address!r}"
        )

    def _blocked_create_connection(address, *args, **kwargs):
        raise AirGapViolationError(
            f"Air-gap violation: outbound socket.create_connection attempted to {address!r}"
        )

    def _blocked_getaddrinfo(host, port, *args, **kwargs):
        raise AirGapViolationError(
            f"Air-gap violation: DNS lookup socket.getaddrinfo attempted for {host!r}:{port!r}"
        )

    def _blocked_gethostbyname(hostname, *args, **kwargs):
        raise AirGapViolationError(
            f"Air-gap violation: DNS lookup socket.gethostbyname attempted for {hostname!r}"
        )

    monkeypatch.setattr(socket.socket, "connect", _blocked_connect)
    monkeypatch.setattr(socket, "create_connection", _blocked_create_connection)
    monkeypatch.setattr(socket, "getaddrinfo", _blocked_getaddrinfo)
    monkeypatch.setattr(socket, "gethostbyname", _blocked_gethostbyname)

    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    monkeypatch.setenv("DO_NOT_TRACK", "1")


@pytest.fixture
def enforce_air_gap_allow_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    """Allow local loopback (127.0.0.1 / ::1) for local API/asyncio while blocking all outbound connections and DNS."""
    orig_connect = socket.socket.connect
    orig_create_conn = socket.create_connection

    def _is_loopback(address) -> bool:
        if isinstance(address, tuple) and len(address) >= 1:
            return address[0] in ("127.0.0.1", "::1", "localhost")
        return False

    def _guarded_connect(self, address, *args, **kwargs):
        if _is_loopback(address):
            return orig_connect(self, address, *args, **kwargs)
        raise AirGapViolationError(
            f"Air-gap violation: outbound socket.connect attempted to {address!r}"
        )

    def _guarded_create_connection(address, *args, **kwargs):
        if _is_loopback(address):
            return orig_create_conn(address, *args, **kwargs)
        raise AirGapViolationError(
            f"Air-gap violation: outbound socket.create_connection attempted to {address!r}"
        )

    def _blocked_getaddrinfo(host, port, *args, **kwargs):
        if host in ("127.0.0.1", "::1"):
            return socket.getaddrinfo(host, port, *args, **kwargs)
        raise AirGapViolationError(
            f"Air-gap violation: DNS lookup socket.getaddrinfo attempted for {host!r}:{port!r}"
        )

    def _blocked_gethostbyname(hostname, *args, **kwargs):
        if hostname in ("127.0.0.1",):
            return "127.0.0.1"
        raise AirGapViolationError(
            f"Air-gap violation: DNS lookup socket.gethostbyname attempted for {hostname!r}"
        )

    monkeypatch.setattr(socket.socket, "connect", _guarded_connect)
    monkeypatch.setattr(socket, "create_connection", _guarded_create_connection)
    monkeypatch.setattr(socket, "getaddrinfo", _blocked_getaddrinfo)
    monkeypatch.setattr(socket, "gethostbyname", _blocked_gethostbyname)

    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    monkeypatch.setenv("DO_NOT_TRACK", "1")
