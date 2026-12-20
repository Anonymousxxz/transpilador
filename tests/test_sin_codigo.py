"""Lo que se enseña está en español: nunca el código.

El transpilador no enseña a qué traduce lo que escribes. Estas pruebas revisan
los textos que puede ver la persona: las descripciones y las frases de ejemplo
del diccionario (salen en la ayuda), los avisos antes de borrar algo, los
mensajes del tutorial y las explicaciones de los errores. Si una prueba falla,
reescribe el texto en español llano: qué hace, no cómo se escribe en Python.
"""

from __future__ import annotations

import re
from typing import Iterator, Tuple

import pytest

from transpilador.python_es import SesionPython
from transpilador.python_es.diccionario import cargar as cargar_diccionario
from transpilador.python_es.peligros import peligros
from transpilador.tutorial import PASOS

from util import consola_de_prueba, ejecutar

_PYTHON = re.compile(
    r"\b(print|def|lambda|import|elif|True|False|None|range|len|input|append|self|__\w+__)\b|==|!=|\+=|->|`|_es\."
)
ENTRADAS = [e for e in cargar_diccionario().entradas if e.descripcion]


def _textos_python() -> Iterator[Tuple[str, str]]:
    for entrada in ENTRADAS:
        yield entrada.python, entrada.descripcion
        if getattr(entrada, "nota", ""):
            yield entrada.python, entrada.nota
        for frase, _ in entrada.ejemplos:
            yield entrada.python, frase


TEXTOS_PY = list(_textos_python())


def test_el_detector_funciona():
    assert _PYTHON.search("Usa print(x) para mostrar")
    assert _PYTHON.search("Compara con == y con !=")
    assert _PYTHON.search("Llama a _es.ver")
    assert not _PYTHON.search("Muestra un texto en la pantalla")
    assert not _PYTHON.search("Repite algo para cada elemento de una lista, texto o rango")


def test_se_revisan_muchos_textos():
    assert len(TEXTOS_PY) > 1500


@pytest.mark.parametrize("python, texto", TEXTOS_PY, ids=["%s: %s" % (p, t[:40]) for p, t in TEXTOS_PY])
def test_el_diccionario_no_ensena_codigo(python, texto):
    encontrado = _PYTHON.search(texto)
    assert not encontrado, "%s: %r enseña código (%s)" % (python, texto, encontrado.group(0) if encontrado else "")


# ---------------------------------------------------------------------------
# El tutorial
# ---------------------------------------------------------------------------


def _textos_tutorial() -> Iterator[str]:
    for paso in PASOS:
        yield paso.titulo
        yield from paso.explicacion
        yield from paso.frases
        yield paso.exito
        yield paso.resumen
        if paso.pista_fallo:
            yield paso.pista_fallo


@pytest.mark.parametrize("texto", list(_textos_tutorial()))
def test_el_tutorial_no_ensena_codigo(texto):
    assert not _PYTHON.search(texto), texto


# ---------------------------------------------------------------------------
# Avisos y errores
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    ["borra el archivo notas.txt", "borra la carpeta fotos", "vacía el archivo notas.txt"],
)
def test_los_avisos_no_ensenan_codigo(frase):
    consola, salida = consola_de_prueba([""])
    consola.procesar(frase)
    texto = salida.getvalue()
    assert "Vas a" in texto
    assert not re.search(r"\bos\.|\bpathlib\b|\bshutil\b|\(\)|'", texto), texto
    for aviso in peligros(SesionPython().traducir(frase).codigo):
        assert not _PYTHON.search(aviso)


@pytest.mark.parametrize(
    "programa",
    [
        "muestra 1 entre 0",
        "muestra cosa más 1" if False else "x vale 5\nmuestra x más hola",
        "lista vale lista con 1 y 2\nmuestra el elemento 9 de lista",
        "muestra el contenido de no_existe.txt",
        "edad vale texto hola\nmuestra edad por edad",
        "llama a nada",
        "importa un_modulo_que_no_existe",
        "muestra número de hola",
        "d vale diccionario vacío\nmuestra d['clave']",
        "repite 2 veces:\nmuestra hola\nfin\nfin",
        "si no muestra hola",
    ],
)
def test_los_errores_se_explican_sin_codigo(programa):
    texto = ejecutar(programa)
    assert not re.search(r"Traceback|Error\b(?!:| en)|\w+Error\b|File \"|line \d+|<módulo>|<module>", texto), texto
    assert not re.search(r"\b(print|def|lambda|elif|None|True|False|self)\b|_es\.|==", texto), texto
