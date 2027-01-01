import socket

import pytest

CONECTAR = socket.socket.connect


@pytest.fixture(autouse=True)
def sem_rede(monkeypatch):
    """Teste não sai da máquina: só loopback e socket Unix."""

    def conectar(self, endereco):
        if isinstance(endereco, tuple) and endereco[0] not in ("127.0.0.1", "::1"):
            raise RuntimeError(f"rede bloqueada nos testes: {endereco[0]}")
        return CONECTAR(self, endereco)

    monkeypatch.setattr(socket.socket, "connect", conectar)
