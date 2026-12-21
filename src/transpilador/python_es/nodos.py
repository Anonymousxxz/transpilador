"""Nodos: trozos de código Python ya traducidos, con lo que se sabe de ellos."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Tuple

__all__ = [
    "Destino",
    "Nodo",
    "Parametro",
    "Resultado",
    "SIN_VALOR",
    "es_atomico",
    "literal",
    "nombre",
    "rellenar",
    "texto_python",
    "unir_importa",
]


class _SinValor:
    def __repr__(self) -> str:
        return "SIN_VALOR"


#: Marca de "no es un valor fijo conocido".
SIN_VALOR: Any = _SinValor()


@dataclass(frozen=True)
class Nodo:
    """Una expresión de Python traducida.

    :param codigo: el código Python.
    :param tipo: lo que se sabe del tipo del resultado: ``"int"``, ``"float"``,
        ``"str"``, ``"bool"``, ``"list"``, ``"dict"``, ``"set"``, ``"tuple"``,
        ``"range"``, ``"none"``, ``"func"``, ``"clase"``, ``"modulo"``,
        ``"objeto"`` o None si no se sabe.
    :param valor: el valor, si es un literal (número, texto...).
    :param desconocido: True si viene de palabras que no se entienden y se
        han tomado como texto (``Ana`` → ``"Ana"``).
    :param dudoso: True si hay palabras desconocidas en sitios donde el texto
        no tiene sentido (``y más 1`` con ``y`` sin definir).
    :param importa: módulos que hay que importar para que funcione.
    :param sujeto: en una comparación, el de la izquierda (para entender
        «x mayor que 1 y menor que 10»).
    :param inicio, fin: piezas de la línea que ocupa.
    """

    codigo: str
    tipo: Optional[str] = None
    valor: Any = SIN_VALOR
    desconocido: bool = False
    dudoso: bool = False
    importa: FrozenSet[str] = frozenset()
    sujeto: Optional["Nodo"] = None
    inicio: int = 0
    fin: int = 0
    avisos: Tuple[str, ...] = ()
    nombre_simple: str = ""  # si es solo un nombre de variable
    desconocidas: Tuple[str, ...] = ()  # palabras desconocidas tomadas como texto
    comparacion: str = ""  # el operador, si es una comparación ("==", "<", "in"...)
    suelta: bool = False  # lista dicha sin corchetes: «4, 5 y 6»

    @property
    def atomico(self) -> bool:
        return es_atomico(self.codigo)

    @property
    def es_literal(self) -> bool:
        return self.valor is not SIN_VALOR

    def con(self, **cambios: Any) -> "Nodo":
        return replace(self, **cambios)


@lru_cache(maxsize=4096)
def es_atomico(codigo: str) -> bool:
    """True si ``codigo`` no necesita paréntesis al meterlo en otra expresión."""
    try:
        cuerpo = ast.parse(codigo.strip(), mode="eval").body
    except SyntaxError:
        return False
    if isinstance(cuerpo, ast.Tuple):
        return codigo.strip().startswith("(")
    if isinstance(cuerpo, ast.Constant) and isinstance(cuerpo.value, (int, float, complex)):
        return not codigo.strip().startswith("-")
    return isinstance(
        cuerpo,
        (
            ast.Name, ast.Constant, ast.Attribute, ast.Subscript, ast.Call, ast.List, ast.Dict,
            ast.Set, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.JoinedStr,
        ),
    )


def texto_python(texto: str) -> str:
    """Literal de texto de Python: ``hola`` → ``'hola'``."""
    return repr(texto)


def literal(valor: Any, **datos: Any) -> Nodo:
    """Nodo para un valor fijo (número, texto, True, None...)."""
    if isinstance(valor, bool):
        tipo = "bool"
    elif isinstance(valor, int):
        tipo = "int"
    elif isinstance(valor, float):
        tipo = "float"
    elif isinstance(valor, str):
        tipo = "str"
    elif valor is None:
        tipo = "none"
    else:
        tipo = None
    return Nodo(codigo=repr(valor), tipo=tipo, valor=valor, **datos)


def nombre(codigo: str, tipo: Optional[str] = None, **datos: Any) -> Nodo:
    return Nodo(codigo=codigo, tipo=tipo, nombre_simple=codigo, **datos)


def unir_importa(nodos: Iterable[Any]) -> FrozenSet[str]:
    resultado: set = set()
    for nodo in nodos:
        if isinstance(nodo, Nodo):
            resultado |= nodo.importa
    return frozenset(resultado)


_RE_HUECO = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
_DELIMITA_ANTES = "([{,:"
_DELIMITA_DESPUES = ")]},:"
# Principios de plantilla tras los que una expresión no necesita paréntesis:
# «if {x}:», «return {x}», «x = {y}», «for i in {x}:».
_RE_INICIO_SEGURO = re.compile(
    r"^\s*(?:if|elif|while|return|assert|del|yield|raise|"
    r"[\w.\[\]'\" ,]+\s*(?:[-+*/%]|//|\*\*)?=(?!=)|for\s.+\sin)\s*$"
)


def rellenar(plantilla: str, valores: Dict[str, Any]) -> str:
    """Pone el código de cada valor en su hueco ``{nombre}`` de la plantilla.

    Un valor que no es atómico se pone entre paréntesis, salvo si su hueco
    ya está delimitado (``len({x})``, ``[{a}, {b}]``) o es toda la plantilla.
    Solo se sustituyen los nombres que están en ``valores``; el resto de
    llaves se dejan como están.
    """

    def sustituir(m: "re.Match[str]") -> str:
        clave = m.group(1)
        if clave not in valores:
            return m.group(0)
        valor = valores[clave]
        if isinstance(valor, Nodo):
            codigo = valor.codigo
        else:
            codigo = str(valor)
        if isinstance(valor, Nodo) and not valor.atomico:
            antes = plantilla[: m.start()].rstrip()
            despues = plantilla[m.end():].lstrip()
            delimitado = (not antes or antes[-1] in _DELIMITA_ANTES or bool(_RE_INICIO_SEGURO.match(antes))) and (
                not despues or despues[0] in _DELIMITA_DESPUES
            )
            if not delimitado:
                codigo = "(%s)" % codigo
        return codigo

    return _RE_HUECO.sub(sustituir, plantilla)


# ---------------------------------------------------------------------------
# Valores de huecos que no son expresiones
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Destino:
    """Dónde se guarda algo: ``x``, ``mi nombre``, ``elemento 2 de lista``...

    :param codigo: el código Python del destino (``x``, ``self.nombre``,
        ``lista[1]``, ``a, b``).
    :param nombres: nombres simples a los que se asigna (``["a", "b"]``).
    :param nuevos: los nombres que todavía no existían.
    :param tipo: el tipo de lo que ya había guardado (si se sabe).
    """

    codigo: str
    nombres: Tuple[str, ...] = ()
    nuevos: Tuple[str, ...] = ()
    tipo: Optional[str] = None
    importa: FrozenSet[str] = frozenset()
    #: Cómo lo escribió la persona («número de la suerte»), para los mensajes.
    texto: str = ""

    @property
    def simple(self) -> bool:
        """True si es un solo nombre de variable."""
        return len(self.nombres) == 1 and self.codigo == self.nombres[0]


@dataclass(frozen=True)
class Parametro:
    """Un parámetro de una función, con su valor por defecto si lo tiene."""

    nombre: str
    defecto: Optional[Nodo] = None

    @property
    def codigo(self) -> str:
        if self.defecto is None:
            return self.nombre
        return "%s=%s" % (self.nombre, self.defecto.codigo)


@dataclass
class Resultado:
    """Lo que devuelve la función de código de una sentencia (si no es un texto).

    :param codigo: el código Python (una línea; si abre bloque, acaba en ``:``).
    :param define: nombres nuevos que quedan definidos ``(nombre, tipo)``.
    :param define_dentro: nombres que solo existen dentro del bloque
        (parámetros, la variable de un bucle...).
    :param asigna: nombres simples a los que se asigna algo (para saber si
        hay que declararlos ``global`` dentro de una función).
    :param ambito: ``"funcion"`` o ``"clase"`` si el bloque abre un ámbito nuevo.
    :param nombre: el nombre de la función o clase que se define.
    """

    codigo: str
    define: List[Tuple[str, Optional[str]]] = field(default_factory=list)
    define_dentro: List[Tuple[str, Optional[str]]] = field(default_factory=list)
    asigna: List[str] = field(default_factory=list)
    ambito: str = ""
    nombre: str = ""
    importa: FrozenSet[str] = frozenset()
    avisos: Tuple[str, ...] = ()
    #: Líneas de Python que van al principio del bloque (con la sangría
    #: relativa al bloque), por ejemplo el ``__init__`` de una clase.
    lineas_dentro: List[str] = field(default_factory=list)
    #: La variable del bucle (para entender «cada uno», «cada número»...).
    bucle: str = ""
    #: Las carpetas y archivos que nombra la orden («crea la carpeta fotos»):
    #: pares ``(clase, código)`` con clase ``"carpeta"`` o ``"archivo"``. Así la
    #: orden de después entiende «entra en ella», «entra», «crea 1.txt ahí».
    nombra: Tuple[Tuple[str, str], ...] = ()
