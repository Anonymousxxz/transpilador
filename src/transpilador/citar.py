"""Cómo meter de forma segura lo que escribe el usuario dentro de un comando bash.

La idea: un nombre normal (``fotos``, ``mi_script.py``, ``~/Descargas``,
``*.txt``) se deja tal cual para que bash pueda expandir ``~`` y los
comodines. Si tiene espacios o símbolos especiales se pone entre comillas.
Si el usuario lo escribió entre comillas, se respeta literalmente.
"""

from __future__ import annotations

import re
import shlex
from typing import Any, Iterable

__all__ = ["citar_bash", "citar_lista", "citar_ruta"]

# Caracteres que no necesitan comillas. \w incluye letras con tilde y la ñ.
# Se permiten ~ y los comodines * ? [ ] a propósito.
_SEGURO = re.compile(r"[\w\-./~*?\[\]@%+=:,]+")
# Texto con variables ($HOME, ${USER}) pero sin $(...) ni otros símbolos.
_CON_VARIABLES = re.compile(r"(?:[\w\-./@%+=:,]|\$\w+|\$\{\w+\})+")


def citar_bash(valor: Any) -> str:
    """Prepara ``valor`` para usarlo como UN argumento de bash."""
    texto = str(valor)
    if texto == "":
        return "''"
    if getattr(valor, "citado", False):
        return shlex.quote(texto)
    if _SEGURO.fullmatch(texto):
        return texto
    if "$" in texto:
        if texto.startswith("~") and _CON_VARIABLES.fullmatch(texto[1:] or "x"):
            return texto
        if _CON_VARIABLES.fullmatch(texto):
            return '"%s"' % texto
    return shlex.quote(texto)


def citar_lista(valores: Iterable[Any]) -> str:
    """Cita varios argumentos y los separa con espacios."""
    return " ".join(citar_bash(v) for v in valores)


def citar_ruta(valor: Any) -> str:
    """Como :func:`citar_bash`, pero evita que un nombre como ``-rf`` se lea como opción."""
    texto = str(valor)
    if texto.startswith("-"):
        texto = "./" + texto
        if getattr(valor, "citado", False):
            return shlex.quote(texto)
        return citar_bash(texto)
    return citar_bash(valor)
