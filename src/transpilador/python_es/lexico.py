"""Léxico: corta una línea de español telegráfico en piezas (*tokens*).

Cada pieza es una palabra, un número, un texto entre comillas o un símbolo.
Las palabras se comparan sin mayúsculas ni tildes (``clave``), pero se
conserva cómo se escribieron (``original``) y su posición en la línea, así
los textos y los nombres mantienen sus mayúsculas y tildes.
"""

from __future__ import annotations

import keyword
import re
import unicodedata
from dataclasses import dataclass
from typing import List

from ..normalizar import normalizar

__all__ = [
    "ErrorLexico",
    "NUMERO",
    "PALABRA",
    "SIMBOLO",
    "TEXTO",
    "Token",
    "clave_palabra",
    "nombre_python",
    "tokenizar",
]

PALABRA = "palabra"
NUMERO = "numero"
TEXTO = "texto"
SIMBOLO = "simbolo"


class ErrorLexico(Exception):
    """La línea no se puede cortar en piezas (por ejemplo, comillas sin cerrar)."""


@dataclass(frozen=True)
class Token:
    """Una pieza de la línea.

    :param tipo: ``PALABRA``, ``NUMERO``, ``TEXTO`` o ``SIMBOLO``.
    :param clave: para comparar. Palabras: minúsculas y sin tildes. Números:
        el número como se escribe en Python (``"3.5"``). Textos: el contenido
        sin comillas. Símbolos: el propio símbolo.
    :param original: el trozo exacto de la línea (con comillas si es texto).
    :param inicio: posición del primer carácter en la línea.
    :param fin: posición siguiente al último carácter.
    :param pegado: True si va justo detrás de la pieza anterior, sin espacio.
    """

    tipo: str
    clave: str
    original: str
    inicio: int
    fin: int
    pegado: bool = False

    def es(self, *claves: str) -> bool:
        """True si es una palabra o un símbolo con alguna de esas claves."""
        return self.tipo in (PALABRA, SIMBOLO) and self.clave in claves


# Comillas que abren → comillas que cierran.
_COMILLAS = {'"': '"', "'": "'", "\u00ab": "\u00bb", "\u201c": "\u201d", "\u2018": "\u2019"}

# Símbolos, de más largo a más corto.
_SIMBOLOS = sorted(
    """** // == != <= >= <> -> := += -= *= /= %= && || ... ( ) [ ] { } , : ; . + - * / % < > = ! ? ¿ ¡ @ & | ^ ~""".split(),
    key=len,
    reverse=True,
)

# "3,5" es un número decimal, pero "1,2,3" son tres números.
_RE_DECIMAL_COMA = re.compile(r"(?<![\d,])\d+,\d+(?![,\d])")
_RE_NUMERO = re.compile(r"\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
_RE_PALABRA = re.compile(r"[^\W\d]\w*")
#: Una dirección de internet escrita tal cual: es un texto, aunque no lleve comillas.
_RE_DIRECCION = re.compile(r"(?:https?|ftp|file)://[^\s'\"«»<>]+", re.IGNORECASE)
#: La dirección de un aparato de la red («192.168.1.1», «10.0.0.5:8080»): también es un texto.
_RE_IP = re.compile(r"(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}(?::\d{1,5})?(?![\w.])")


def clave_palabra(palabra: str) -> str:
    """Clave para comparar palabras: ``"Número"`` → ``"numero"``."""
    return normalizar(palabra)


def _sin_tildes_salvo_enie(palabra: str) -> str:
    letras = []
    for c in palabra:
        if c in "ñÑ":
            letras.append("ñ")
            continue
        descompuesto = unicodedata.normalize("NFD", c)
        base = "".join(x for x in descompuesto if not unicodedata.combining(x)) or c
        letras.append(base.lower())
    return "".join(letras)


def nombre_python(palabra: str) -> str:
    """Nombre de Python para una palabra en español.

    Minúsculas y sin tildes, pero conservando la ñ (``"Año"`` → ``"año"``).
    Si choca con una palabra reservada de Python, se le añade ``_``.
    """
    nombre = _sin_tildes_salvo_enie(palabra)
    if keyword.iskeyword(nombre) or nombre in ("print", "exec"):
        nombre += "_"
    return nombre


def tokenizar(texto: str) -> List[Token]:
    """Corta ``texto`` en piezas. Lo que va detrás de ``#`` es un comentario."""
    tokens: List[Token] = []
    i, n = 0, len(texto)
    pegado = False
    while i < n:
        c = texto[i]
        if c.isspace():
            i += 1
            pegado = False
            continue
        if c == "#":
            break
        if c in "fF" and not pegado and i + 1 < n and texto[i + 1] in "'\"":
            # «f'hola {nombre}'»: la f de Python sobra; las llaves ya se entienden solas.
            i += 1
            continue
        if c in _COMILLAS:
            cierre = _COMILLAS[c]
            j = texto.find(cierre, i + 1)
            if j < 0 and cierre != c:
                # comilla tipográfica abierta y cerrada con una normal
                j = texto.find('"' if c in "\u00ab\u201c" else "'", i + 1)
            if j < 0:
                raise ErrorLexico("Faltan las comillas de cierre en: %s" % texto[i:].strip())
            tokens.append(Token(TEXTO, texto[i + 1:j], texto[i:j + 1], i, j + 1, pegado))
            i = j + 1
            pegado = True
            continue
        if c.isdigit() and not pegado:
            m = _RE_IP.match(texto, i)
            if m:
                tokens.append(Token(TEXTO, m.group(0), m.group(0), i, m.end(), pegado))
                i = m.end()
                pegado = True
                continue
        if c.isdigit():
            m = _RE_DECIMAL_COMA.match(texto, i) or _RE_NUMERO.match(texto, i)
            if m:
                bruto = m.group(0)
                tokens.append(Token(NUMERO, bruto.replace(",", "."), bruto, i, m.end(), pegado))
                i = m.end()
                pegado = True
                continue
        if c in "hHfF" and not pegado:
            m = _RE_DIRECCION.match(texto, i)
            if m:
                direccion = m.group(0).rstrip(".,;:!?)")
                tokens.append(Token(TEXTO, direccion, direccion, i, i + len(direccion), pegado))
                i += len(direccion)
                pegado = True
                continue
        m = _RE_PALABRA.match(texto, i)
        if m:
            palabra = m.group(0)
            tokens.append(Token(PALABRA, clave_palabra(palabra), palabra, i, m.end(), pegado))
            i = m.end()
            pegado = True
            continue
        for simbolo in _SIMBOLOS:
            if texto.startswith(simbolo, i):
                break
        else:
            simbolo = c
        tokens.append(Token(SIMBOLO, simbolo, simbolo, i, i + len(simbolo), pegado))
        i += len(simbolo)
        pegado = True
    return tokens
