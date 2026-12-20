"""Lo que no se puede deshacer se avisa antes (en español, sin código)."""

import pytest

from transpilador.python_es import SesionPython
from transpilador.python_es.peligros import peligros


@pytest.mark.parametrize(
    "frase, aviso",
    [
        ("borra el archivo notas.txt", "borrar el archivo «notas.txt»"),
        ("borra notas.txt", "borrar el archivo «notas.txt»"),
        ("borra la carpeta fotos", "borrar la carpeta «fotos»"),
        ("vacía el archivo notas.txt", "vaciar el archivo «notas.txt»"),
        ("para cada n de 1 a 3 borra el archivo viejo.txt", "borrar el archivo «viejo.txt»"),
        ("si existe el archivo a.txt borra el archivo a.txt", "borrar el archivo «a.txt»"),
    ],
)
def test_frases_que_borran(frase, aviso):
    assert peligros(SesionPython().traducir(frase).codigo) == [aviso]


@pytest.mark.parametrize(
    "frase",
    [
        "muestra hola",
        "crea la carpeta fotos",
        "escribe hola en el archivo notas.txt",
        "quita 3 de lista",
        "lista vale lista vacía",
        "copia notas.txt a copia.txt",
    ],
)
def test_frases_que_no_borran(frase):
    sesion = SesionPython()
    sesion.ejecutar("lista vale lista con 1, 2 y 3")
    assert peligros(sesion.traducir(frase).codigo) == []


@pytest.mark.parametrize(
    "codigo, aviso",
    [
        ("import os\nos.remove(ruta)", "borrar el archivo"),
        ("import os\nos.unlink('a.txt')", "borrar el archivo «a.txt»"),
        ("import shutil\nshutil.rmtree('fotos')", "borrar la carpeta «fotos» con todo lo que tiene dentro"),
        ("import pathlib\npathlib.Path('a.txt').unlink()", "borrar el archivo «a.txt»"),
        ("open('a.txt', 'w').close()", "vaciar el archivo «a.txt»"),
        ("for x in cosas:\n    os.rmdir(x)", "borrar la carpeta"),
    ],
)
def test_python_que_borra(codigo, aviso):
    assert peligros(codigo) == [aviso]


def test_definir_una_funcion_no_es_borrar():
    assert peligros("def limpiar():\n    os.remove('a.txt')\n") == []


def test_lo_repetido_se_dice_una_vez():
    assert peligros("os.remove('a.txt')\nos.remove('a.txt')\nos.remove('b.txt')") == [
        "borrar el archivo «a.txt»",
        "borrar el archivo «b.txt»",
    ]


def test_codigo_que_no_se_puede_leer():
    assert peligros("esto no es (python") == []
