"""Los números dichos con palabras («ciento veintitrés») y en números romanos.

Todo se calcula aquí, con reglas del español: no se consulta nada fuera.
"""

from __future__ import annotations

from typing import List, Tuple

__all__ = ["en_letras", "decimal_en_letras", "en_romano", "de_romano", "LIMITE"]

_HASTA_VEINTINUEVE = (
    "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince "
    "dieciséis diecisiete dieciocho diecinueve veinte veintiuno veintidós veintitrés veinticuatro "
    "veinticinco veintiséis veintisiete veintiocho veintinueve"
).split()
_DECENAS = {3: "treinta", 4: "cuarenta", 5: "cincuenta", 6: "sesenta", 7: "setenta", 8: "ochenta", 9: "noventa"}
_CENTENAS = {
    1: "ciento", 2: "doscientos", 3: "trescientos", 4: "cuatrocientos", 5: "quinientos",
    6: "seiscientos", 7: "setecientos", 8: "ochocientos", 9: "novecientos",
}
#: Cada grupo de seis cifras: millones, billones (un millón de millones)...
_GRANDES: Tuple[Tuple[str, str], ...] = (
    ("millón", "millones"),
    ("billón", "billones"),
    ("trillón", "trillones"),
    ("cuatrillón", "cuatrillones"),
)
#: El primer número que ya no se sabe decir.
LIMITE = 10 ** (6 * (len(_GRANDES) + 1))


def _menor_de_mil(n: int, ante_nombre: bool = False) -> str:
    """De 1 a 999. ``ante_nombre``: «veintiún mil», «un millón» (y no «veintiuno mil»)."""
    if n == 100:
        return "cien"
    partes: List[str] = []
    if n >= 100:
        partes.append(_CENTENAS[n // 100])
        n %= 100
    if n:
        if n < 30:
            palabra = _HASTA_VEINTINUEVE[n]
        else:
            palabra = _DECENAS[n // 10]
            if n % 10:
                palabra += " y " + _HASTA_VEINTINUEVE[n % 10]
        partes.append(palabra)
    texto = " ".join(partes)
    if ante_nombre:
        if texto.endswith("veintiuno"):
            texto = texto[: -len("veintiuno")] + "veintiún"
        elif texto.endswith("uno"):
            texto = texto[:-1]
    return texto


def _menor_de_millon(n: int, ante_nombre: bool = False) -> str:
    """De 1 a 999 999."""
    miles, resto = divmod(n, 1000)
    partes: List[str] = []
    if miles == 1:
        partes.append("mil")
    elif miles > 1:
        partes.append(_menor_de_mil(miles, True) + " mil")
    if resto:
        partes.append(_menor_de_mil(resto, ante_nombre))
    return " ".join(partes)


def en_letras(n: int) -> str:
    """Un número entero dicho con palabras: ``123`` → ``'ciento veintitrés'``.

    :raises ValueError: si el número es tan grande que no tiene nombre aquí.
    """
    if n < 0:
        return "menos " + en_letras(-n)
    if n == 0:
        return "cero"
    if n >= LIMITE:
        raise ValueError("número demasiado grande")
    grupos: List[int] = []
    while n:
        n, grupo = divmod(n, 10 ** 6)
        grupos.append(grupo)
    partes: List[str] = []
    for i in range(len(grupos) - 1, -1, -1):
        grupo = grupos[i]
        if not grupo:
            continue
        if i == 0:
            partes.append(_menor_de_millon(grupo))
        elif grupo == 1:
            partes.append("un " + _GRANDES[i - 1][0])
        else:
            partes.append(_menor_de_millon(grupo, True) + " " + _GRANDES[i - 1][1])
    return " ".join(partes)


def decimal_en_letras(entera: int, decimales: str, negativo: bool = False) -> str:
    """«tres coma cero cinco»: la parte entera, «coma» y las cifras decimales."""
    ceros = len(decimales) - len(decimales.lstrip("0"))
    partes = ["cero"] * ceros
    if decimales.strip("0") or not partes:
        partes.append(en_letras(int(decimales[ceros:] or "0")))
    texto = "%s coma %s" % (en_letras(entera), " ".join(partes))
    return "menos " + texto if negativo else texto


_ROMANOS = (
    (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
    (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
)


def en_romano(n: int) -> str:
    """Un número del 1 al 3999 en números romanos: ``2024`` → ``'MMXXIV'``.

    :raises ValueError: si el número no se puede escribir así.
    """
    if not 0 < n < 4000:
        raise ValueError("fuera de los números romanos")
    partes: List[str] = []
    for valor, letras in _ROMANOS:
        while n >= valor:
            partes.append(letras)
            n -= valor
    return "".join(partes)


def de_romano(texto: str) -> int:
    """El número que dice un número romano: ``'MMXXIV'`` → ``2024``.

    :raises ValueError: si no es un número romano bien escrito.
    """
    letras = texto.strip().upper()
    total = 0
    resto = letras
    for valor, simbolo in _ROMANOS:
        while resto.startswith(simbolo):
            total += valor
            resto = resto[len(simbolo):]
    if not letras or resto or en_romano(total) != letras:
        raise ValueError("no es un número romano")
    return total
