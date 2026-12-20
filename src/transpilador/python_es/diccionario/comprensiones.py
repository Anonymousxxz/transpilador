"""Listas hechas con una regla: «los cuadrados de los números de 1 a 10»,
«los pares de lista», «alguno de lista es negativo», «ordena lista por largo»...

(En Python: listas por comprensión, ``map``, ``filter``, ``any``, ``all``,
``lambda`` y ``key=`` al ordenar.)
"""

from __future__ import annotations

from typing import Any, Dict, List

from . import Entrada

CATEGORIA = "Listas con una regla"

Valores = Dict[str, Any]

ENTRADAS: List[Entrada] = []
