import pytest

from transpilador.citar import citar_bash, citar_lista, citar_ruta
from transpilador.motor import Arg


@pytest.mark.parametrize(
    "valor, esperado",
    [
        ("fotos", "fotos"),
        ("mi_script.py", "mi_script.py"),
        ("Música", "Música"),
        ("~/Descargas", "~/Descargas"),
        ("*.txt", "*.txt"),
        ("../otra/carpeta", "../otra/carpeta"),
        ("mis fotos", "'mis fotos'"),
        ("a;rm -rf /", "'a;rm -rf /'"),
        ("$(reboot)", "'$(reboot)'"),
        ("$HOME/x", '"$HOME/x"'),
        ("~/$USER", "~/$USER"),
        ("", "''"),
        ("it's", "'it'\"'\"'s'"),
    ],
)
def test_citar_bash(valor, esperado):
    assert citar_bash(valor) == esperado


def test_lo_citado_por_el_usuario_es_literal():
    assert citar_bash(Arg("*.txt", citado=True)) == "'*.txt'"
    assert citar_bash(Arg("~/x", citado=True)) == "'~/x'"


def test_citar_lista():
    assert citar_lista(["a.txt", "mi foto.png"]) == "a.txt 'mi foto.png'"


def test_citar_ruta_evita_opciones():
    assert citar_ruta("-rf") == "./-rf"
    assert citar_ruta("normal.txt") == "normal.txt"
