"""El diccionario Python ↔ español telegráfico.

Cada :class:`Entrada` dice cómo se escribe en español una cosa de Python:
una palabra clave (``if``), una función (``len``), un método (``.upper()``),
un operador (``+``)... Tiene varias *formas* (sinónimos) y una *plantilla*
con el código Python::

    Entrada(
        python="len(x)",
        formas=["largo de {x}", "longitud de {x}", "cuántos elementos tiene {x}"],
        codigo="len({x})",
        categoria="Funciones",
        descripcion="Cuántos elementos tiene una lista, o cuántas letras un texto",
        ejemplos=[("largo de nombre", "len(nombre)")],
    )

La sintaxis de las formas está en :mod:`..formas`. Los ejemplos se
comprueban en las pruebas y salen en ``docs/DICCIONARIO_PYTHON.md``.

Clases de entrada:

- ``expresion``: da un valor (``largo de x``). Si la forma empieza por un
  hueco (``{a} más {b}``) es un operador y ``precedencia`` dice cuánto
  «atrae» (más alto, más fuerte). Si empieza por palabras (``largo de {x}``),
  ``precedencia`` es la fuerza con la que su último hueco se queda lo que
  viene detrás.
- ``sentencia``: una orden completa (``muestra x``, ``x vale 5``).
- ``bloque``: abre un bloque (``si x mayor que 5:``, ``para cada n en lista:``).
- ``continuacion``: sigue un bloque anterior (``si no:``, ``si falla:``).
- ``cierre``: cierra el bloque (``fin``).

El código puede ser una plantilla (``"len({x})"``) o una función
``f(valores, parser)`` que devuelve el código (o None si en realidad no
encaja y hay que probar otra forma).

Otros campos:

- ``importa``: módulos que hacen falta (``("math",)``); se importan solos.
- ``tipo``: tipo del resultado (``"int"``, ``"str"``, ``"bool"``...).
- ``texto_en``: huecos donde lo natural es un texto (no se avisa si se
  escribe una palabra desconocida).
- ``contexto``: ``"condicion"`` si la forma solo vale dentro de una
  condición (``si``, ``mientras``...), ``"clase"`` si solo vale dentro de
  una clase.
- ``encadena``: para «y» y «o»: permite «x mayor que 1 y menor que 10».
- ``bloque``: el tipo de bloque que abre (``"si"``, ``"para"``...).
- ``continua``: para ``continuacion``, a qué bloques puede seguir.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from ..formas import Forma, compilar_forma

__all__ = [
    "AREAS",
    "COMPARACION",
    "Diccionario",
    "Entrada",
    "ADJETIVO",
    "FUNCION",
    "NO",
    "O",
    "POSTFIJO",
    "POTENCIA",
    "PRODUCTO",
    "RANGO",
    "SUMA",
    "TERNARIO",
    "UNARIO",
    "Y",
    "cargar",
]

# Precedencias (cuánto «atrae» cada operador; como en Python).
TERNARIO = 1
O = 2
Y = 3
NO = 4
COMPARACION = 5
RANGO = 6
#: «10 entre 3 redondeado», «nombre en mayúsculas»: el adjetivo va detrás y
#: se aplica a toda la cuenta de su izquierda (pero antes que «es», «y»...).
ADJETIVO = 7
SUMA = 8
PRODUCTO = 9
UNARIO = 10
POTENCIA = 11
FUNCION = 11
POSTFIJO = 12

CLASES = ("expresion", "sentencia", "bloque", "continuacion", "cierre")

Codigo = Union[str, Callable[..., Any]]

#: Módulos del diccionario, en el orden en que salen en la documentación.
AREAS = (
    "sentencias",
    "operadores",
    "funciones",
    "comprensiones",
    "texto",
    "colecciones",
    "archivos",
    "sistema",
    "ordenador",
    "red",
    "modulos",
    "clases",
    "avanzado",
    "tortuga",
    "tareas",
)


@dataclass
class Entrada:
    """Una palabra (o construcción) de Python y cómo se dice en español."""

    python: str
    formas: List[str]
    codigo: Codigo
    clase: str = "expresion"
    categoria: str = ""
    descripcion: str = ""
    ejemplos: List[Tuple[str, str]] = field(default_factory=list)
    precedencia: int = FUNCION
    #: Precedencia de las formas que empiezan por un hueco («{x} redondeado»)
    #: si es distinta de ``precedencia`` (que vale para las que van delante).
    sufijo: Optional[int] = None
    derecha: bool = False
    importa: Tuple[str, ...] = ()
    texto_en: Tuple[str, ...] = ()
    tipo: Optional[str] = None
    bloque: str = ""
    continua: Tuple[str, ...] = ()
    solo_en_clase: bool = False
    contexto: str = ""
    encadena: bool = False
    nota: str = ""
    id: str = ""
    #: Módulo del diccionario del que viene («texto», «colecciones»...); lo pone ``cargar``.
    area: str = ""
    _compiladas: Optional[List[Forma]] = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.clase not in CLASES:
            raise ValueError("Clase de entrada desconocida %r (%s)" % (self.clase, self.python))
        if isinstance(self.formas, str):
            self.formas = [self.formas]
        if not self.formas:
            raise ValueError("La entrada %s no tiene formas" % self.python)
        if self.clase in ("bloque", "continuacion") and not self.bloque:
            raise ValueError("La entrada %s tiene que decir qué bloque abre" % self.python)

    @property
    def compiladas(self) -> List[Forma]:
        if self._compiladas is None:
            compiladas = []
            for texto in self.formas:
                try:
                    compiladas.append(compilar_forma(texto))
                except ValueError as error:
                    raise ValueError("%s (entrada %s)" % (error, self.python)) from None
            for forma in compiladas:
                if self.clase != "expresion" and forma.empieza_por_hueco:
                    tipos = forma.huecos[0].tipo
                    if tipos not in ("destino", "expr", "nombre", "nombres", "valor"):
                        raise ValueError("La forma %r no puede empezar por ese hueco" % forma.texto)
            self._compiladas = compiladas
        return self._compiladas


class Diccionario:
    """Todas las entradas, con índices para buscar rápido por la primera palabra."""

    def __init__(self, entradas: Sequence[Entrada], pistas: Sequence[Tuple[Any, ...]] = ()) -> None:
        self.entradas = list(entradas)
        #: Qué decir cuando una frase empieza por ciertas palabras y no se entiende
        #: (porque va fuera de sitio): ``(primeras palabras, explicación, viene_al_caso(símbolos))``.
        self.pistas = list(pistas)
        self.nud: Dict[str, List[Tuple[Entrada, Forma]]] = {}
        self.led: Dict[str, List[Tuple[Entrada, Forma]]] = {}
        self.sentencias: Dict[str, List[Tuple[Entrada, Forma]]] = {}
        self.sentencias_hueco: List[Tuple[Entrada, Forma]] = []
        self.palabras: set = set()
        #: Primeras palabras de las órdenes (sin contar continuaciones ni cierres).
        self.claves_sentencia: set = set()
        #: Primeras palabras de las continuaciones («si no», «si falla»...).
        self.claves_continuacion: set = set()
        #: Palabras que siguen al primer hueco en las asignaciones («vale», «es»...).
        self.claves_asignacion: set = set()
        #: Primeras palabras de los bloques y continuaciones («si», «mientras»...).
        self.claves_bloque: set = set()
        from .nombres import ERRORES, MODULOS, TIPOS, indexar

        self.modulos = indexar(MODULOS)
        self.errores = indexar(ERRORES)
        self.tipos = indexar(TIPOS)
        vistos: Dict[str, Entrada] = {}
        for indice, entrada in enumerate(self.entradas):
            if not entrada.id:
                entrada.id = "%s:%d" % (entrada.python, indice)
            if entrada.id in vistos:
                raise ValueError("id repetido en el diccionario: %s" % entrada.id)
            vistos[entrada.id] = entrada
            for forma in entrada.compiladas:
                self._indexar(entrada, forma)
        orden = {id(e): i for i, e in enumerate(self.entradas)}

        def clave(par: Tuple[Entrada, Forma]) -> Tuple[int, int, int]:
            entrada, forma = par
            return (-forma.obligatorias, -forma.total, orden[id(entrada)])

        for indice_formas in (self.nud, self.led, self.sentencias):
            for lista in indice_formas.values():
                lista.sort(key=clave)
        self.sentencias_hueco.sort(key=clave)

    def _indexar(self, entrada: Entrada, forma: Forma) -> None:
        self.palabras.update(_palabras_de(forma))
        if entrada.clase == "expresion":
            destino = self.led if forma.empieza_por_hueco else self.nud
            claves = forma.tras_hueco if forma.empieza_por_hueco else forma.primeras
            for clave in claves:
                destino.setdefault(clave, []).append((entrada, forma))
            return
        if forma.empieza_por_hueco:
            self.sentencias_hueco.append((entrada, forma))
            self.claves_asignacion.update(c for c in forma.tras_hueco if c.isidentifier() or c == "=")
            return
        for clave in forma.primeras:
            self.sentencias.setdefault(clave, []).append((entrada, forma))
            if not clave.isidentifier():
                continue
            if entrada.clase in ("bloque", "continuacion"):
                self.claves_bloque.add(clave)
            if entrada.clase == "continuacion":
                self.claves_continuacion.add(clave)
            elif entrada.clase != "cierre":
                self.claves_sentencia.add(clave)

    def por_id(self, id_entrada: str) -> Entrada:
        for entrada in self.entradas:
            if entrada.id == id_entrada:
                return entrada
        raise KeyError(id_entrada)


def _palabras_de(forma: Forma) -> List[str]:
    from ..formas import Grupo, Lit

    palabras: List[str] = []

    def recorrer(elementos: Any) -> None:
        for elemento in elementos:
            if isinstance(elemento, Lit):
                for alternativa in elemento.alternativas:
                    palabras.extend(c for c in alternativa if c.isidentifier())
            elif isinstance(elemento, Grupo):
                recorrer(elemento.elementos)

    recorrer(forma.elementos)
    return palabras


_CARGADO: Optional[Diccionario] = None


def cargar() -> Diccionario:
    """El diccionario con todas las áreas (se construye una vez)."""
    global _CARGADO
    if _CARGADO is None:
        importlib.import_module("%s.macros" % __name__)
        entradas: List[Entrada] = []
        pistas: List[Tuple[Any, ...]] = []
        for area in AREAS:
            modulo = importlib.import_module("%s.%s" % (__name__, area))
            categoria_por_defecto = getattr(modulo, "CATEGORIA", area.capitalize())
            for entrada in modulo.ENTRADAS:
                if not entrada.categoria:
                    entrada.categoria = categoria_por_defecto
                entrada.area = area
                entradas.append(entrada)
            pistas.extend(getattr(modulo, "PISTAS", ()))
        _CARGADO = Diccionario(entradas, pistas)
    return _CARGADO
