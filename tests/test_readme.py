"""Las frases de ejemplo del README tienen que entenderse de verdad."""

import os
import re

from transpilador.contexto import Contexto
from transpilador.historia import partir
from transpilador.python_es import SesionPython
from transpilador.reglas import todas_las_reglas

from util import traducir

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _frases_de_ejemplo():
    """Primera celda (entre comillas invertidas) de cada fila de la tabla de ejemplos."""
    with open(os.path.join(RAIZ, "README.md"), encoding="utf-8") as archivo:
        texto = archivo.read()
    bloque = texto.split("<!-- ejemplos")[1].split("<!-- /ejemplos -->")[0]
    frases = []
    for linea in bloque.splitlines():
        celdas = re.findall(r"`([^`]*)`", linea)
        if linea.startswith("|") and celdas:
            frases.append(celdas[0])
    return frases


def test_hay_ejemplos():
    assert len(_frases_de_ejemplo()) >= 5


def test_las_frases_del_readme_se_entienden():
    for frase in _frases_de_ejemplo():
        if frase.startswith("python_"):
            traduccion = SesionPython(Contexto.para_pruebas()).traducir(frase[len("python_"):])
            assert traduccion.codigo.strip(), frase
        else:
            # Una frase, o una historia de varias frases seguidas.
            assert partir(frase, todas_las_reglas()) is not None or traducir(frase) is not None, frase


def test_el_readme_no_ensena_codigo():
    """La tabla de ejemplos solo tiene español: nada de órdenes de la terminal."""
    with open(os.path.join(RAIZ, "README.md"), encoding="utf-8") as archivo:
        bloque = archivo.read().split("<!-- ejemplos")[1].split("<!-- /ejemplos -->")[0]
    for orden in (r"\bls\b", r"\bcd\b", r"\bpwd\b", r"\bmkdir\b", r"\bprint\(", r"\bpython3\b", "➜"):
        assert not re.search(orden, bloque), orden
