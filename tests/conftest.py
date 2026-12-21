"""Configuración común de las pruebas."""

import os
import sys

# Permite ejecutar las pruebas sin instalar el paquete (también con pytest < 7).
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(RAIZ, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

# Las pruebas no tocan lo que la persona le haya enseñado al transpilador de
# verdad: aquí la memoria de la conversación no se guarda en ningún archivo
# (las pruebas que la guardan dicen ellas dónde).
os.environ["TRANSPILADOR_MEMORIA"] = ""

import socket  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _sin_red(monkeypatch):
    """Ninguna prueba sale del ordenador: si algo intenta conectarse, la prueba falla.

    El transpilador es solo código: nada de lo que se prueba aquí (traducir,
    ejecutar, conversar, recordar) puede depender de internet ni de un
    servicio de nadie.
    """
    intentos = []

    def prohibido(*args, **kwargs):
        intentos.append(args[1:2] or args[:1])
        raise OSError("las pruebas no tienen red")

    monkeypatch.setattr(socket.socket, "connect", prohibido)
    monkeypatch.setattr(socket.socket, "connect_ex", prohibido)
    monkeypatch.setattr(socket, "create_connection", prohibido)
    monkeypatch.setattr(socket, "getaddrinfo", prohibido)
    yield
    assert not intentos, "esta prueba ha intentado conectarse a: %r" % intentos
