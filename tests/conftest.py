"""Los tests offline fallan ante cualquier intento de abrir un socket."""

from __future__ import annotations

import socket

import pytest


@pytest.fixture(autouse=True)
def block_network(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch):
    if request.node.get_closest_marker("live") or request.node.get_closest_marker("vendor"):
        return

    def blocked(*args, **kwargs):
        raise RuntimeError("El gate offline bloqueó una llamada de red")

    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)
