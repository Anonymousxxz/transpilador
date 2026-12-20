"""El día a día con el ordenador, dicho como órdenes sueltas: «dónde estoy»,
«ver archivos», «vuelve atrás», «ejecuta juego.es»...

Son las frases que se escriben en la consola para moverse y poner en marcha
programas. Todas se convierten en Python normal (``os``, ``shutil``...), igual
que el resto del diccionario.

Las rutas se entienden igual que en :mod:`.archivos`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..nodos import Nodo, Resultado
from . import Entrada
from .archivos import extension, juntar_extension, preparar_rutas
from .sistema import _listar_orden

CATEGORIA = "El ordenador"

Valores = Dict[str, Any]

#: Los programas que se pueden poner en marcha: en español y en Python.
_EXTENSIONES_PROGRAMA = ("es", "py")

_VER = "(ver|ve|mira|mirar|ensena|ensename|muestrame|dime|a ver)"
_EJECUTAR = "(ejecuta|ejecutar|lanza|lanzar|arranca|arrancar|corre|correr|pon en marcha|poner en marcha|juega a|jugar a)"


def _programa(v: Valores, p: Any) -> Optional[Resultado]:
    """«ejecuta juego.es»: pone en marcha otro programa y, cuando acaba, sigue."""
    if not juntar_extension(v, p, "r"):
        return None
    if not preparar_rutas(v, p, "r", explicita=True, especiales=False):
        return None
    r: Nodo = v["r"]
    if extension(r) not in _EXTENSIONES_PROGRAMA:
        return None  # «ejecuta saludar»: eso es usar una función
    return Resultado("_es.ejecutar_programa(%s)" % r.codigo)


def _archivos_de_aqui(v: Valores, p: Any) -> Optional[Nodo]:
    """«los archivos», sin decir de dónde: los de la carpeta en la que se está."""
    for nombre in ("archivos", "ficheros"):
        if p.sim.buscar(nombre) is not None:
            return None  # la persona tiene una variable que se llama así
    return p.nodo("sorted(os.listdir())", "list", importa=("os",))


ENTRADAS: List[Entrada] = [
    Entrada(
        python="print(os.getcwd())",
        formas=[
            "(donde|en que sitio|en que lugar) (estoy|estamos|me encuentro|nos encontramos)",
            "(dime|di|muestra|muestrame|ensename) (donde|en que sitio|en que lugar) (estoy|estamos|me encuentro)",
        ],
        codigo="print(os.getcwd())",
        clase="sentencia",
        importa=("os",),
        descripcion="Dice en qué carpeta se está trabajando",
        ejemplos=[("dónde estoy", "print(os.getcwd())"), ("dime dónde estoy", "print(os.getcwd())")],
    ),
    Entrada(
        python="print(*sorted(os.listdir()), sep='\\n')",
        formas=[
            _VER + " [los|las] (archivos|ficheros|cosas) (de|que hay en|dentro de) [la] [<archivos_carpeta>] {r:texto}",
            _VER + " (que|lo que) hay (en|dentro de) [la] [<archivos_carpeta>] {r:texto}",
            "que hay (en|dentro de) [la] <archivos_carpeta> {r:texto}",
            _VER + " [los|las] (archivos|ficheros|cosas) [de aqui|que hay aqui|que hay|de esta carpeta|de la carpeta actual]",
            "(ver|ve|mira|mirar|ensena|ensename|muestra|muestrame|dime|a ver) (que|lo que) hay [aqui|en esta carpeta|en la carpeta actual]",
            "que hay (aqui|en esta carpeta|en la carpeta actual)",
        ],
        codigo=_listar_orden,
        clase="sentencia",
        importa=("os",),
        descripcion="Enseña lo que hay en la carpeta en la que se está (o en la que se diga), un nombre en cada línea",
        ejemplos=[
            ("ver archivos", "print(*sorted(os.listdir()), sep='\\n')"),
            ("mira qué hay", "print(*sorted(os.listdir()), sep='\\n')"),
            ("qué hay aquí", "print(*sorted(os.listdir()), sep='\\n')"),
            ("ver los archivos de la carpeta fotos", "print(*sorted(os.listdir('fotos')), sep='\\n')"),
        ],
    ),
    Entrada(
        python="sorted(os.listdir())",
        formas=["(los|las) (archivos|ficheros)"],
        codigo=_archivos_de_aqui,
        tipo="list",
        importa=("os",),
        descripcion="Los nombres de lo que hay en la carpeta en la que se está, por orden alfabético",
        ejemplos=[
            ("muestra los archivos", "print(sorted(os.listdir()))"),
            ("para cada archivo de los archivos muestra archivo", "for archivo in sorted(os.listdir()):\n    print(archivo)"),
        ],
    ),
    Entrada(
        python="os.chdir('..')",
        formas=[
            "(vuelve|volver|regresa|regresar|ve|vete|ir) (atras|hacia atras|para atras)",
            "(vuelve|volver|regresa|regresar) a [la] <archivos_carpeta> (anterior|de antes)",
        ],
        codigo="os.chdir('..')",
        clase="sentencia",
        importa=("os",),
        descripcion="Vuelve a la carpeta de arriba (la que contiene a la actual)",
        ejemplos=[("vuelve atrás", "os.chdir('..')")],
    ),
    Entrada(
        python="exec(open(r).read())",
        formas=[
            _EJECUTAR + " [el|al] [programa|juego|archivo|fichero] {r:texto} . {r_ext:texto}",
            _EJECUTAR + " [el|al] [programa|juego|archivo|fichero] {r:texto}",
        ],
        codigo=_programa,
        clase="sentencia",
        descripcion="Pone en marcha un programa guardado en un archivo (escrito en español o en Python) y, cuando acaba, sigue",
        nota="Los programas en español se guardan en archivos que acaban en «.es».",
        ejemplos=[
            ("ejecuta juego.es", "_es.ejecutar_programa('juego.es')"),
            ("lanza el programa cuentas.py", "_es.ejecutar_programa('cuentas.py')"),
        ],
    ),
]
