"""El sistema y los datos: carpetas y rutas («archivos de la carpeta fotos»),
el programa («sal del programa»), JSON y CSV («guarda datos en datos.json»)...

(En Python: ``os``, ``os.path``, ``shutil``, ``sys``, ``json`` y ``csv``.)
"""

from __future__ import annotations

from typing import Any, Dict, List

from . import Entrada

CATEGORIA = "Carpetas, sistema y datos"

Valores = Dict[str, Any]

ENTRADAS: List[Entrada] = []
