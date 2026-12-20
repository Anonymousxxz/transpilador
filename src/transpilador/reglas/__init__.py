"""Todas las reglas español → bash, agrupadas por categorías.

Cada módulo de esta carpeta define:

- ``CATEGORIA``: identificador corto (``"archivos"``).
- ``TITULO``: nombre para la ayuda (``"Archivos y carpetas"``).
- ``DESCRIPCION``: una frase sobre lo que contiene.
- ``REGLAS``: la lista de :class:`~transpilador.motor.Regla`.

Para añadir una categoría nueva, crea el módulo y añádelo a ``MODULOS``.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from ..motor import Regla
from . import (
    archivos,
    comprimir,
    ejecutar,
    git,
    navegacion,
    paquetes,
    permisos,
    red,
    sistema,
    texto,
)

MODULOS = (navegacion, archivos, texto, permisos, comprimir, ejecutar, sistema, red, paquetes, git)

_TODAS: Optional[List[Regla]] = None


def todas_las_reglas() -> List[Regla]:
    """Lista con todas las reglas de todas las categorías (en orden)."""
    global _TODAS
    if _TODAS is None:
        reglas: List[Regla] = []
        for modulo in MODULOS:
            for regla in modulo.REGLAS:
                if not regla.categoria:
                    regla.categoria = modulo.CATEGORIA
                reglas.append(regla)
        _TODAS = reglas
    return _TODAS


def categorias() -> List[Tuple[str, str, str]]:
    """``(categoria, titulo, descripcion)`` de cada módulo."""
    return [(m.CATEGORIA, m.TITULO, m.DESCRIPCION) for m in MODULOS]


def reglas_de(categoria: str) -> List[Regla]:
    return [r for r in todas_las_reglas() if r.categoria == categoria]
