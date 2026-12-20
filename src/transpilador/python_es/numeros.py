"""Números escritos con letras: «cinco», «treinta y dos», «dos mil veinte»."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple, Union

from .lexico import PALABRA, Token

__all__ = ["PALABRAS_NUMERO", "leer_numero"]

_UNIDADES = {
    "cero": 0, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
    "ocho": 8, "nueve": 9,
}
_ESPECIALES = {
    "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16,
    "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiuno": 21, "veintiun": 21,
    "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25,
    "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29,
}
_DECENAS = {
    "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80,
    "noventa": 90,
}
_CENTENAS = {
    "cien": 100, "ciento": 100, "doscientos": 200, "doscientas": 200, "trescientos": 300,
    "trescientas": 300, "cuatrocientos": 400, "cuatrocientas": 400, "quinientos": 500,
    "quinientas": 500, "seiscientos": 600, "seiscientas": 600, "setecientos": 700, "setecientas": 700,
    "ochocientos": 800, "ochocientas": 800, "novecientos": 900, "novecientas": 900,
}
_SIMPLES: Dict[str, int] = {}
for _tabla in (_UNIDADES, _ESPECIALES, _DECENAS, _CENTENAS):
    _SIMPLES.update(_tabla)

#: Todas las palabras que forman números.
PALABRAS_NUMERO = frozenset(list(_SIMPLES) + ["mil", "millon", "millones", "medio", "media"])

Numero = Union[int, float]


def leer_numero(tokens: List[Token], pos: int, limite: int) -> Optional[Tuple[Numero, int]]:
    """Lee un número escrito con letras desde ``pos``.

    Devuelve ``(valor, posición siguiente)`` o None si ahí no empieza un número.
    """
    total = 0
    actual = 0
    i = pos
    leido = False
    ultimo = 0  # valor de la última palabra simple (para «treinta y dos»)
    tras_y = False
    while i < limite:
        t = tokens[i]
        if t.tipo != PALABRA:
            break
        clave = t.clave
        if clave in _SIMPLES:
            valor = _SIMPLES[clave]
            if leido and ultimo and not tras_y and not _puede_seguir(ultimo, valor):
                break
            actual += valor
            ultimo = valor
            leido = True
            tras_y = False
            i += 1
            continue
        if clave == "mil" and (leido or i == pos):
            actual = (actual or 1) * 1000
            total += actual
            actual = 0
            ultimo = 0
            leido = True
            i += 1
            continue
        if clave in ("millon", "millones") and leido:
            total = (total + (actual or 1)) * 1000000
            actual = 0
            ultimo = 0
            i += 1
            continue
        if clave in ("y", "e") and leido and i + 1 < limite:
            siguiente = tokens[i + 1]
            if siguiente.tipo == PALABRA:
                if ultimo in _DECENAS.values() and siguiente.clave in _UNIDADES and siguiente.clave != "cero":
                    tras_y = True
                    i += 1
                    continue
                if siguiente.clave in ("medio", "media"):
                    resultado: Numero = total + actual + 0.5
                    return resultado, i + 2
        break
    if not leido:
        return None
    return total + actual, i


def _puede_seguir(anterior: int, valor: int) -> bool:
    """¿Puede ``valor`` ir detrás de ``anterior`` en el mismo número?"""
    if anterior >= 100 and anterior % 100 == 0:
        return valor < 100
    return False
