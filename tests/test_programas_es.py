"""Los programas de ejemplo de la carpeta ejemplos/ funcionan de verdad."""

import builtins
import glob
import os

import pytest

from transpilador.python_es import SesionPython, ejecutar_archivo

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROGRAMAS = sorted(glob.glob(os.path.join(RAIZ, "ejemplos", "*.es")))


def _con_respuestas(monkeypatch, respuestas):
    pendientes = list(respuestas)

    def responder(_mensaje=""):
        if not pendientes:
            raise EOFError
        return pendientes.pop(0)

    monkeypatch.setattr(builtins, "input", responder)


def test_hay_programas():
    assert len(PROGRAMAS) >= 2


@pytest.mark.parametrize("ruta", PROGRAMAS, ids=os.path.basename)
def test_se_entienden_enteros(ruta):
    with open(ruta, encoding="utf-8") as archivo:
        traduccion = SesionPython().traducir(archivo.read())
    assert traduccion.codigo.strip()
    assert not traduccion.pendiente


def test_tabla(monkeypatch, capsys):
    _con_respuestas(monkeypatch, ["3"])
    assert ejecutar_archivo(os.path.join(RAIZ, "ejemplos", "tabla.es")) == 0
    salida = capsys.readouterr().out
    assert "3 x 1 = 3" in salida
    assert "3 x 10 = 30" in salida


def test_adivina(monkeypatch, capsys):
    # Diciendo todos los números del 1 al 10, alguno es el bueno.
    _con_respuestas(monkeypatch, [str(n) for n in range(1, 11)])
    assert ejecutar_archivo(os.path.join(RAIZ, "ejemplos", "adivina.es")) == 0
    assert "¡Acertaste en" in capsys.readouterr().out
