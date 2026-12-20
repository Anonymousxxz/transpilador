"""Formas: cómo se escribe en español cada cosa del diccionario.

Una forma es un patrón como ``"largo de {x}"`` o ``"{a} mayor que {b}"``.
Sintaxis (sin distinguir mayúsculas ni tildes)::

    palabra        palabra obligatoria
    :  =  ,  +     símbolos obligatorios
    (a|b c)        una de las alternativas (sin huecos dentro)
    [a|b]          opcional: una de las alternativas, o nada
    [... {x} ...]  trozo opcional que puede llevar huecos y otros grupos
    <macro>        sinónimos: <mostrar> = muestra|imprime|escribe|di...
    {x}            un hueco: una expresión (``x más 1``, ``largo de lista``)
    {x:tipo}       un hueco de otro tipo (ver ``TIPOS_HUECO``)

Entre palabras se saltan los artículos (el, la, los, un, una...) y ``de``
acepta ``del`` y ``a`` acepta ``al``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Sequence, Tuple, Union

from ..normalizar import normalizar

__all__ = [
    "Forma",
    "Grupo",
    "Hueco",
    "Lit",
    "MACROS_PY",
    "RELLENO",
    "TIPOS_HUECO",
    "compilar_forma",
    "definir_macros_py",
    "primeras_claves",
]

#: Tipos de hueco:
#:
#: - ``expr``: una expresión. Las palabras desconocidas se toman como texto.
#: - ``cond``: una condición (como ``expr``, pero «x es 5» compara en vez de asignar).
#: - ``valor``: como ``expr``, pero si no se entiende como expresión se toma
#:   como texto con las variables dentro (``hola nombre`` → ``f"hola {nombre}"``).
#: - ``nombre``: un nombre (de variable, función...): una sola palabra.
#: - ``nombres``: varios nombres separados por comas o «y».
#: - ``parametros``: nombres con valores por defecto opcionales.
#: - ``lista``: varios valores separados por comas o «y».
#: - ``pares``: pares clave valor (``nombre Ana, edad 20``).
#: - ``destino``: dónde se guarda algo (``x``, ``mi nombre``, ``elemento 2 de lista``).
#: - ``modulo``: un módulo de Python (``matemáticas`` → ``math``).
#: - ``error``: un tipo de error (``error de valor`` → ``ValueError``).
#: - ``clase``: el nombre de una clase.
#: - ``texto``: lo escrito tal cual, como texto (sin buscar variables).
#: - ``tipo``: un tipo de dato (``número`` → ``(int, float)``, ``texto`` → ``str``).
#: - ``funcion``: el nombre de una función que se crea; puede llevar palabras
#:   que en otro sitio son órdenes (``mostrar agenda``, ``calcular media``).
TIPOS_HUECO = frozenset(
    [
        "expr", "cond", "valor", "nombre", "nombres", "parametros", "lista", "pares", "destino",
        "modulo", "error", "clase", "texto", "tipo", "funcion",
    ]
)

#: Palabras que se saltan entre los elementos de una forma.
RELLENO = frozenset(
    # Sin «este», «esta», «estos», «estas»: sin tildes se confunden con «está».
    "el la los las lo un una unos unas ese esa esos esas".split()
)

#: Macros (grupos de sinónimos) del Python en español.
MACROS_PY: Dict[str, Tuple[Tuple[str, ...], ...]] = {}


def definir_macros_py(nuevas: Dict[str, Sequence[str]]) -> None:
    """Añade macros. Redefinir una con otras palabras es un error."""
    for nombre, alternativas in nuevas.items():
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", nombre):
            raise ValueError("Nombre de macro inválido: %r" % nombre)
        lista: List[Tuple[str, ...]] = []
        for alternativa in alternativas:
            claves = tuple(_claves_de(alternativa))
            if claves and claves not in lista:
                lista.append(claves)
        if not lista:
            raise ValueError("La macro <%s> está vacía" % nombre)
        valor = tuple(lista)
        if nombre in MACROS_PY and MACROS_PY[nombre] != valor:
            raise ValueError("La macro <%s> ya existe con otras palabras" % nombre)
        MACROS_PY[nombre] = valor


@dataclass(frozen=True)
class Lit:
    """Palabras fijas: una de varias alternativas (cada una, una o más claves)."""

    alternativas: Tuple[Tuple[str, ...], ...]
    opcional: bool = False


@dataclass(frozen=True)
class Hueco:
    """Un hueco que se rellena con lo que escribe el usuario."""

    nombre: str
    tipo: str = "expr"


@dataclass(frozen=True)
class Grupo:
    """Un trozo opcional que puede tener huecos."""

    elementos: Tuple["Elemento", ...]


Elemento = Union[Lit, Hueco, Grupo]


@dataclass
class Forma:
    """Una forma ya compilada."""

    texto: str
    elementos: Tuple[Elemento, ...]
    huecos: Tuple[Hueco, ...]
    obligatorias: int  # palabras fijas obligatorias (para saber cuál es más concreta)
    total: int  # todas las palabras fijas
    primeras: FrozenSet[str] = field(default_factory=frozenset)
    empieza_por_hueco: bool = False
    tras_hueco: FrozenSet[str] = field(default_factory=frozenset)

    @property
    def nombres(self) -> Tuple[str, ...]:
        return tuple(h.nombre for h in self.huecos)


# ---------------------------------------------------------------------------
# Compilación
# ---------------------------------------------------------------------------

_SIMBOLOS_FORMA = sorted(
    "** // == != <= >= <> := += -= && ... : = , + - * / % < > ^ ! ? ; . @".split(),
    key=len,
    reverse=True,
)
_RE_PIEZA = re.compile(
    r"""
      (?P<espacio>\s+)
    | (?P<abre>[(\[])
    | (?P<cierra>[)\]])
    | (?P<barra>\|)
    | \{(?P<hueco>[A-Za-z_][A-Za-z0-9_]*)(?::(?P<tipo>[a-z]+))?\}
    | <(?P<macro>[a-z_][a-z0-9_]*)>
    | (?P<palabra>[^\W\d]\w*|\d+)
    """,
    re.VERBOSE,
)


def _claves_de(texto: str) -> List[str]:
    """Claves de un texto fijo sencillo (palabras y símbolos, sin grupos)."""
    claves: List[str] = []
    for pieza in _piezas(texto):
        tipo, valor = pieza
        if tipo == "palabra":
            claves.append(valor)
        elif tipo == "simbolo":
            claves.append(valor)
        else:
            raise ValueError("No se permite %r dentro de %r" % (valor, texto))
    return claves


def _piezas(texto: str) -> List[Tuple[str, str]]:
    piezas: List[Tuple[str, str]] = []
    i = 0
    while i < len(texto):
        m = _RE_PIEZA.match(texto, i)
        if m:
            i = m.end()
            if m.group("espacio"):
                continue
            if m.group("abre"):
                piezas.append(("abre", m.group("abre")))
            elif m.group("cierra"):
                piezas.append(("cierra", m.group("cierra")))
            elif m.group("barra"):
                piezas.append(("barra", "|"))
            elif m.group("hueco"):
                piezas.append(("hueco", "%s:%s" % (m.group("hueco"), m.group("tipo") or "expr")))
            elif m.group("macro"):
                piezas.append(("macro", m.group("macro")))
            else:
                piezas.append(("palabra", normalizar(m.group("palabra"))))
            continue
        for simbolo in _SIMBOLOS_FORMA:
            if texto.startswith(simbolo, i):
                piezas.append(("simbolo", simbolo))
                i += len(simbolo)
                break
        else:
            raise ValueError("Símbolo inesperado %r en la forma %r" % (texto[i], texto))
    return piezas


class _Lector:
    def __init__(self, texto: str) -> None:
        self.texto = texto
        self.piezas = _piezas(texto)
        self.i = 0

    def ver(self) -> Tuple[str, str]:
        return self.piezas[self.i] if self.i < len(self.piezas) else ("fin", "")

    def tomar(self) -> Tuple[str, str]:
        pieza = self.ver()
        self.i += 1
        return pieza

    def error(self, mensaje: str) -> ValueError:
        return ValueError("%s en la forma %r" % (mensaje, self.texto))


def _alternativa_simple(lector: _Lector, cierre: str) -> Tuple[List[Tuple[str, ...]], bool]:
    """Lee ``a b|c|<m>`` hasta ``cierre``. Devuelve (alternativas, éxito).

    Si encuentra huecos o grupos, devuelve éxito False y no avanza.
    """
    inicio = lector.i
    alternativas: List[List[Tuple[str, ...]]] = [[()]]
    while True:
        tipo, valor = lector.tomar()
        if tipo == "fin":
            raise lector.error("Falta cerrar un grupo")
        if tipo == "cierra":
            if valor != cierre:
                raise lector.error("Grupo mal cerrado")
            break
        if tipo == "barra":
            alternativas.append([()])
            continue
        if tipo in ("palabra", "simbolo"):
            alternativas[-1] = [a + (valor,) for a in alternativas[-1]]
            continue
        if tipo == "macro":
            if valor not in MACROS_PY:
                raise lector.error("Macro desconocida <%s>" % valor)
            alternativas[-1] = [a + m for a in alternativas[-1] for m in MACROS_PY[valor]]
            continue
        lector.i = inicio
        return [], False
    resultado: List[Tuple[str, ...]] = []
    for grupo in alternativas:
        for alternativa in grupo:
            if not alternativa:
                raise lector.error("Alternativa vacía")
            if alternativa not in resultado:
                resultado.append(alternativa)
    return resultado, True


def _ordenar(alternativas: List[Tuple[str, ...]]) -> Tuple[Tuple[str, ...], ...]:
    return tuple(sorted(alternativas, key=lambda a: (len(a), len(" ".join(a))), reverse=True))


def _secuencia(lector: _Lector, cierre: str = "") -> List[Elemento]:
    elementos: List[Elemento] = []
    while True:
        tipo, valor = lector.ver()
        if tipo == "fin":
            if cierre:
                raise lector.error("Falta cerrar un grupo")
            return elementos
        if tipo == "cierra":
            if valor != cierre:
                raise lector.error("Grupo mal cerrado")
            lector.tomar()
            return elementos
        if tipo == "barra":
            raise lector.error("Barra «|» fuera de un grupo")
        lector.tomar()
        if tipo in ("palabra", "simbolo"):
            elementos.append(Lit(((valor,),)))
        elif tipo == "macro":
            if valor not in MACROS_PY:
                raise lector.error("Macro desconocida <%s>" % valor)
            elementos.append(Lit(_ordenar(list(MACROS_PY[valor]))))
        elif tipo == "hueco":
            nombre, tipo_hueco = valor.split(":")
            if tipo_hueco not in TIPOS_HUECO:
                raise lector.error("Tipo de hueco desconocido %r" % tipo_hueco)
            elementos.append(Hueco(nombre, tipo_hueco))
        elif tipo == "abre":
            cierre_grupo = ")" if valor == "(" else "]"
            alternativas, simple = _alternativa_simple(lector, cierre_grupo)
            if simple:
                elementos.append(Lit(_ordenar(alternativas), opcional=(valor == "[")))
            elif valor == "(":
                raise lector.error("Los grupos (...) no pueden tener huecos; usa [...]")
            else:
                interior = _secuencia(lector, "]")
                if not interior:
                    raise lector.error("Grupo opcional vacío")
                elementos.append(Grupo(tuple(interior)))


def _contar(elementos: Sequence[Elemento], obligatorio: bool = True) -> Tuple[int, int]:
    obligatorias = total = 0
    for elemento in elementos:
        if isinstance(elemento, Lit):
            n = min(len(a) for a in elemento.alternativas)
            total += n
            if obligatorio and not elemento.opcional:
                obligatorias += n
        elif isinstance(elemento, Grupo):
            _, t = _contar(elemento.elementos, False)
            total += t
    return obligatorias, total


def _huecos(elementos: Sequence[Elemento]) -> List[Hueco]:
    resultado: List[Hueco] = []
    for elemento in elementos:
        if isinstance(elemento, Hueco):
            resultado.append(elemento)
        elif isinstance(elemento, Grupo):
            resultado.extend(_huecos(elemento.elementos))
    return resultado


def primeras_claves(elementos: Sequence[Elemento]) -> Tuple[FrozenSet[str], bool]:
    """Claves con las que puede empezar la secuencia.

    Devuelve ``(claves, puede_saltarse)``: el segundo valor es True si toda
    la secuencia es opcional, o si empieza por un hueco (entonces no hay una
    palabra concreta que la anuncie).
    """
    claves: set = set()
    for elemento in elementos:
        if isinstance(elemento, Lit):
            claves.update(a[0] for a in elemento.alternativas)
            if not elemento.opcional:
                return frozenset(claves), False
        elif isinstance(elemento, Grupo):
            interiores, _ = primeras_claves(elemento.elementos)
            claves.update(interiores)
        else:
            return frozenset(claves), True
    return frozenset(claves), True


def compilar_forma(texto: str) -> Forma:
    """Compila una forma (ver la sintaxis en la ayuda del módulo)."""
    lector = _Lector(texto)
    elementos = tuple(_secuencia(lector))
    if not elementos:
        raise ValueError("Forma vacía")
    huecos = _huecos(elementos)
    nombres = [h.nombre for h in huecos]
    if len(set(nombres)) != len(nombres):
        raise ValueError("Hueco repetido en la forma %r" % texto)
    obligatorias, total = _contar(elementos)
    empieza_por_hueco = isinstance(elementos[0], Hueco)
    primeras: FrozenSet[str] = frozenset()
    tras: FrozenSet[str] = frozenset()
    if empieza_por_hueco:
        tras, saltable = primeras_claves(elementos[1:])
        if not tras:
            raise ValueError("Tras el primer hueco tiene que haber una palabra fija en %r" % texto)
    else:
        primeras, saltable = primeras_claves(elementos)
        if saltable and not primeras:
            raise ValueError("La forma %r no tiene ninguna palabra fija al principio" % texto)
    if obligatorias == 0 and not huecos:
        raise ValueError("La forma %r no tiene nada obligatorio" % texto)
    return Forma(
        texto=texto,
        elementos=elementos,
        huecos=tuple(huecos),
        obligatorias=obligatorias,
        total=total,
        primeras=primeras,
        empieza_por_hueco=empieza_por_hueco,
        tras_hueco=tras,
    )
