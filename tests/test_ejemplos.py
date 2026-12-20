"""Comprueba TODAS las reglas a la vez.

Cada ejemplo ``(frase, comando)`` de cada regla tiene que traducirse con esa
misma regla y dar ese comando. Así se detectan choques entre categorías.
Los ejemplos del Python en español se comprueban en ``test_python_es.py``.
"""

from collections import Counter

import pytest

from transpilador import motor
from transpilador.contexto import Contexto
from transpilador.reglas import categorias, todas_las_reglas

REGLAS = todas_las_reglas()
CASOS = [(r.id, frase, esperado) for r in REGLAS for frase, esperado in r.ejemplos]


def test_ids_unicos():
    repetidos = [i for i, n in Counter(r.id for r in REGLAS).items() if n > 1]
    assert not repetidos, "ids repetidos: %s" % repetidos


def test_todas_las_reglas_compilan_y_tienen_ejemplos():
    for regla in REGLAS:
        assert regla.compilados, regla.id
        assert regla.ejemplos, "La regla %s no tiene ejemplos" % regla.id
        assert regla.descripcion.strip(), regla.id


def test_categorias_coinciden_con_el_id():
    nombres = {c for c, _, _ in categorias()}
    for regla in REGLAS:
        assert regla.categoria in nombres, regla.id
        assert regla.id.split(".")[0] == regla.categoria, regla.id


@pytest.mark.parametrize("id_regla, frase, esperado", CASOS, ids=["%s: %s" % (c[0], c[1]) for c in CASOS])
def test_ejemplo_bash(id_regla, frase, esperado):
    encontrado = motor.buscar(frase, REGLAS)
    assert encontrado is not None, "No se entiende el ejemplo %r" % frase
    assert encontrado[0].id == id_regla, "%r usa %s en vez de %s" % (frase, encontrado[0].id, id_regla)
    if esperado is not None:
        assert motor.traducir(frase, REGLAS, Contexto.para_pruebas()).comando == esperado
