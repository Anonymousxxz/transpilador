"""«suma a y b»: sumar varias cosas dichas con «y» es sumarlas, no decidir con ellas.

- «suma 5 y 7» da 12 (sin tener que decir «la suma de»).
- «suma a y b a total» añade las dos cosas: la «y» no es el «y» de las condiciones.
- «suma los precios al total» añade todo lo que hay en la lista.
- «suma 1 a contador» sigue siendo lo de siempre.
"""

from __future__ import annotations

import pytest

from test_py_natural import igual, sale
from transpilador.python_es import SesionPython


@pytest.mark.parametrize(
    "frase, python",
    [
        ("suma 5 y 7", "_es.ver(5 + 7)"),
        ("suma 1, 2 y 3", "_es.ver(1 + 2 + 3)"),
        ("muestra suma 5 y 7", "print(5 + 7)"),
        ("x vale suma 5 y 7", "x = 5 + 7"),
    ],
)
def test_sumar_varias_cosas_es_sumarlas(frase: str, python: str) -> None:
    igual(frase, python)


def test_sumar_dos_variables_no_cambia_ninguna() -> None:
    sesion = SesionPython()
    sesion.ejecutar("a vale 5\nb vale 11")
    assert sesion.traducir("suma a y b").codigo.strip() == "_es.ver(a + b)"
    sesion.ejecutar("suma a y b")
    assert (sesion.ns["a"], sesion.ns["b"]) == (5, 11)


def test_sumar_una_lista_dicha_sin_de() -> None:
    assert sale("precios vale [650, 300, 60]\nsuma precios") == ["1010"]
    assert sale("numeros vale [1, 2, 3, 4]\nsuma los pares de numeros") == ["6"]


@pytest.mark.parametrize(
    "programa, total",
    [
        ("x vale 9\nsuma 3 y 4 a x\nmuestra x", "16"),
        ("a vale 3\nb vale 5\nx vale 9\nsuma a y b a x\nmuestra x", "17"),
        ("x vale 9\nsuma 1, 2 y 3 a x\nmuestra x", "15"),
        ("precios vale [10, 20]\ntotal vale 5\nsuma precios a total\nmuestra total", "35"),
        ("contador vale 1\nsuma 1 a contador\nmuestra contador", "2"),
        ("contador vale 1\nsúmale 2 a contador\nmuestra contador", "3"),
    ],
)
def test_sumar_a_una_variable(programa: str, total: str) -> None:
    assert sale(programa) == [total]


def test_sumar_varias_cosas_a_una_lista_las_anade_todas() -> None:
    assert sale("lista vale [1]\nsuma 2 y 3 a lista\nmuestra lista") == ["[1, 2, 3]"]
    assert sale("lista vale [1]\nsuma 2 a lista\nmuestra lista") == ["[1, 2]"]


def test_una_variable_llamada_suma_sigue_siendo_suya() -> None:
    assert sale("suma vale 3\nsuma 1 a suma\nmuestra suma más 1") == ["5"]
    assert sale("suma vale 3\nsi suma es mayor que 2 muestra suma") == ["3"]


def test_suma_con_un_solo_numero_sigue_sin_entenderse() -> None:
    sesion = SesionPython()
    with pytest.raises(Exception):
        sesion.traducir("suma 3")
