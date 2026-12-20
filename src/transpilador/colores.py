"""Colores ANSI para la terminal (se desactivan solos si no hay terminal)."""

from __future__ import annotations

import os
import sys
from typing import Optional, TextIO

__all__ = ["Colores", "soporta_color"]

CODIGOS = {
    "negrita": "1",
    "tenue": "2",
    "subrayado": "4",
    "rojo": "31",
    "verde": "32",
    "amarillo": "33",
    "azul": "34",
    "magenta": "35",
    "cian": "36",
    "gris": "90",
    "rojo_claro": "91",
    "verde_claro": "92",
    "amarillo_claro": "93",
    "azul_claro": "94",
    "magenta_claro": "95",
    "cian_claro": "96",
}


def soporta_color(stream: Optional[TextIO] = None) -> bool:
    """True si conviene usar colores (terminal real, sin ``NO_COLOR``)."""
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("TERM") == "dumb":
        return False
    stream = stream or sys.stdout
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError):
        return False


class Colores:
    """Pinta texto con códigos ANSI si ``activo`` es True."""

    def __init__(self, activo: bool = True) -> None:
        self.activo = activo

    def _codigo(self, estilos) -> str:
        return ";".join(CODIGOS[e] for e in estilos)

    def pintar(self, texto: str, *estilos: str) -> str:
        if not self.activo or not estilos:
            return texto
        return "\033[%sm%s\033[0m" % (self._codigo(estilos), texto)

    def prompt(self, texto: str, *estilos: str) -> str:
        """Como :meth:`pintar`, pero marcando los códigos para ``readline``.

        Sin las marcas ``\\001``/``\\002`` readline calcula mal el ancho del
        prompt y la edición de la línea se descoloca.
        """
        if not self.activo or not estilos:
            return texto
        return "\001\033[%sm\002%s\001\033[0m\002" % (self._codigo(estilos), texto)

    # Atajos de uso frecuente
    def verde(self, texto: str) -> str:
        return self.pintar(texto, "verde")

    def rojo(self, texto: str) -> str:
        return self.pintar(texto, "rojo")

    def amarillo(self, texto: str) -> str:
        return self.pintar(texto, "amarillo")

    def azul(self, texto: str) -> str:
        return self.pintar(texto, "azul")

    def cian(self, texto: str) -> str:
        return self.pintar(texto, "cian")

    def gris(self, texto: str) -> str:
        return self.pintar(texto, "gris")

    def negrita(self, texto: str) -> str:
        return self.pintar(texto, "negrita")
