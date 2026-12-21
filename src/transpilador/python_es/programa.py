"""Programa: traduce un texto de varias líneas (con bloques) a Python.

Los bloques (``si``, ``mientras``, ``para cada``, ``función``...) se pueden
escribir de tres maneras, y mezclarlas:

- **Con sangría**, como en Python: lo de dentro va más a la derecha.
- **Con «fin»**: lo de dentro va a la misma altura y el bloque se cierra
  con ``fin``.
- **En una línea**: ``si x mayor que 5 entonces muestra x``.

Las líneas que ya son Python se dejan tal cual, así se pueden mezclar.
"""

from __future__ import annotations

import ast
import builtins
import contextlib
import dataclasses
import re
import warnings
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence, Set, Tuple

from ..normalizar import infinitivos, normalizar, orden_de, preparar
from . import modulos_es
from .diccionario import Diccionario, cargar
from .errores import ErrorEspanol, sugerir
from .lexico import PALABRA, ErrorLexico, tokenizar
from .parser import CONECTORES, SEPARADORES_SUAVES, Analisis, Parser, Sentencia
from .simbolos import Simbolos, campos_en

__all__ = ["Traduccion", "Traductor", "es_comentario", "sin_avisos"]

#: Detrás de esto empieza otra orden («creo la carpeta fotos y entro en ella»).
_ABREN_ORDEN = SEPARADORES_SUAVES | CONECTORES | frozenset([":"])
#: Quien cuenta la historia: «yo creo una lista», «nosotros sumamos».
_SUJETOS = frozenset(["yo", "nosotros", "nosotras"])
#: «lo guardo», «la borro», «me muevo»: el verbo es la palabra siguiente.
_PRONOMBRES = frozenset(["lo", "la", "los", "las", "le", "les", "se"])
#: «me muevo», «nos vamos»: lo hace quien lo cuenta.
_REFLEXIVOS = frozenset(["me", "nos"])

#: Verbos con los que empieza una pregunta de sí o no: «¿es 17 primo?», «¿está vacía la lista?».
_VERBOS_DE_PREGUNTA = frozenset(
    "es son esta estan era eran sera seran tiene tienen contiene contienen empieza empiezan "
    "termina terminan acaba acaban existe existen cabe caben aparece aparecen".split()
)

#: Sangría de cada nivel en el código Python que sale.
SANGRIA = "    "

_RE_COMENTARIO = re.compile(r"^(?:#|//|--|nota\s*:|comentario\s*:|ojo\s*:)", re.IGNORECASE)
_RE_CONTINUACION_PY = re.compile(r"^(else|elif\b.*|except\b.*|finally)\s*:\s*$")
#: Lo que puede llevar un decorador delante: una función, una clase u otro decorador.
_RE_DECORABLE = re.compile(r"^(@|def\b|async\s+def\b|class\b)")
_CABECERAS_PY = {
    "if": "si",
    "for": "para",
    "while": "mientras",
    "def": "funcion",
    "async": "funcion",
    "class": "clase",
    "try": "intenta",
    "with": "con",
    "match": "con",
}


def es_comentario(linea: str) -> bool:
    """True si la línea es un comentario («nota: ...», «# ...»)."""
    return bool(_RE_COMENTARIO.match(linea.strip()))


def _medir_sangria(linea: str) -> int:
    ancho = 0
    for c in linea:
        if c == " ":
            ancho += 1
        elif c == "\t":
            ancho += 4 - ancho % 4
        else:
            break
    return ancho


@dataclass
class Traduccion:
    """El resultado de traducir un programa.

    :param codigo: el código Python.
    :param origen: línea de Python (desde 1) → línea en español (desde 1).
    :param lineas: las líneas en español, tal como se escribieron.
    :param abiertos: bloques que se quedaron sin cerrar al final.
    :param pendiente: True si el último bloque abierto no tiene nada dentro
        todavía (la consola tiene que pedir más líneas).
    :param nombres: lo que crea el programa fuera de funciones (nombre → tipo).
    """

    codigo: str
    origen: Dict[int, int] = field(default_factory=dict)
    lineas: List[str] = field(default_factory=list)
    abiertos: int = 0
    pendiente: bool = False
    avisos: List[str] = field(default_factory=list)
    #: Lo que crea el programa fuera de funciones (nombre → tipo): es lo que
    #: ve otro programa que lo importe.
    nombres: Dict[str, Optional[str]] = field(default_factory=dict)
    #: Lo que se sabe de sus clases y métodos (para entender «rex ladra» en quien lo importe).
    metodos: Dict[str, str] = field(default_factory=dict)
    #: Cuánto se ha dudado al leerlo (palabras que no se conocen, lecturas
    #: forzadas...): 0 si se ha entendido del todo. Sirve para elegir entre
    #: dos maneras de decir lo mismo, nunca se le enseña a nadie.
    dudas: int = 0
    #: Las clases de órdenes que tiene («asignacion», «expresion»...), en orden.
    clases: List[str] = field(default_factory=list)
    #: True si alguna de sus órdenes se dijo como una pregunta.
    pregunta: bool = False
    #: Palabras que no se conocen y se han tomado como texto («muestra hola»: hola).
    desconocidas: List[str] = field(default_factory=list)
    #: La última carpeta y el último archivo nombrados al acabar (ver :attr:`Simbolos.rutas`):
    #: la orden siguiente de la consola los entiende como «ella», «ahí», «él»...
    rutas: Dict[str, str] = field(default_factory=dict)
    #: Línea de Python → (paso, cuántos pasos tiene su línea, lo que dice el paso),
    #: solo en las líneas de varios pasos («crea la carpeta x, entra en x»).
    pasos: Dict[int, Tuple[int, int, str]] = field(default_factory=dict)

    def linea_espanol(self, linea_python: int) -> int:
        return self.origen.get(linea_python, 0)

    def paso_espanol(self, linea_python: int) -> Optional[Tuple[int, int, str]]:
        """El paso de la línea en español del que sale esa línea de Python (o None)."""
        return self.pasos.get(linea_python)


@dataclass
class _LineaPy:
    codigo: str
    nivel: int
    origen: int
    #: El paso de la línea en español (desde 1; 0 si la línea tiene uno solo).
    paso: int = 0


class _Bloque:
    """Un bloque abierto mientras se traduce."""

    def __init__(
        self,
        tipo: str,
        nivel: int,
        sangria: int,
        sim: Simbolos,
        linea: int,
        ambito: str = "",
        nombre: str = "",
    ) -> None:
        self.tipo = tipo
        self.nivel = nivel
        self.sangria = sangria
        self.sim = sim
        self.linea = linea
        self.ambito = ambito
        self.nombre = nombre
        #: True si lo de dentro va con sangría; False si se cierra con «fin».
        self.por_sangria: Optional[bool] = None
        self.cuerpo = 0
        self.inicio_cuerpo = 0
        self.globales: List[str] = []
        self.locales: Set[str] = set()
        #: Variable del bucle (si el bloque es un bucle con una sola variable).
        self.bucle = ""


def _sin_cortesia_final(tokens: List[Any]) -> List[Any]:
    """Quita el «por favor» (o «, gracias») con el que acaba una orden: no es parte de ella."""
    fin = len(tokens)
    while fin > 1 and tokens[fin - 1].tipo != PALABRA and tokens[fin - 1].clave in (".", "!", "?"):
        fin -= 1
    claves = [t.clave if t.tipo == PALABRA else "" for t in tokens[:fin]]
    quitar = 0
    if claves[-2:] == ["por", "favor"]:
        quitar = 2
    elif claves[-1:] in (["porfa"], ["porfavor"], ["porfi"]):
        quitar = 1
    elif claves[-1:] == ["gracias"] and fin >= 2 and tokens[fin - 2].clave == ",":
        quitar = 1
    if not quitar or fin - quitar < 1:
        return tokens
    fin -= quitar
    while fin > 1 and tokens[fin - 1].clave == ",":
        fin -= 1
    return tokens[:fin]


def _leer_paso(parser: Parser, i: int, j: int) -> Optional[Analisis]:
    """Las órdenes de un paso (o None si no se entiende)."""
    try:
        analisis = parser.sentencias(i, j)
    except ErrorEspanol:
        return None
    return analisis if analisis is not None and analisis.lista else None


def _corte_antes_del_fallo(parser: Parser, i: int, j: int) -> Optional[int]:
    """La primera coma de ``i..j`` tal que lo de antes se entiende solo (o None)."""
    for p in parser._posiciones(i, j):
        if p > i and parser._clave(p) in (",", ";") and _leer_paso(parser, i, p) is not None:
            return p
    return None


#: «ella», «ahí», «él»... al final de una orden señalan la última carpeta o el último archivo.
_SENALES_DE_RUTA = {
    "ella": "carpeta", "esa": "carpeta", "ahi": "carpeta", "alli": "carpeta", "alla": "carpeta",
    "dentro": "carpeta", "el": "archivo", "ese": "archivo",
}


def _senal_sin_ruta(tokens: Sequence[Any], sim: Simbolos) -> str:
    """«crea 1.txt ahí» sin una carpeta de antes: dice que falta nombrarla (o "")."""
    for k, token in enumerate(tokens):
        clase = _SENALES_DE_RUTA.get(token.clave) if token.tipo == PALABRA else None
        if clase is None or sim.rutas.get(clase):
            continue
        if k + 1 < len(tokens) and tokens[k + 1].clave not in (",", ";", ".", ")"):
            continue  # solo al final: «ahí» suelto, no «ese número» ni «el total»
        if clase == "carpeta":
            return (
                "No sé qué carpeta es «%s»: no se ha nombrado ninguna antes en la misma orden (cada línea"
                " empieza de cero). Di su nombre, por ejemplo: «crea 1.txt en prueba»." % token.original
            )
        return (
            "No sé qué archivo es «%s»: no se ha nombrado ninguno antes en la misma orden (cada línea"
            " empieza de cero). Di su nombre, por ejemplo: «escribe hola en notas.txt»." % token.original
        )
    return ""


@contextlib.contextmanager
def sin_avisos() -> Iterator[None]:
    """Calla los avisos que da Python al leer código (salen en inglés y con código)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        warnings.simplefilter("ignore", DeprecationWarning)
        yield


#: Palabras con las que empiezan frases del diccionario pero que no mandan nada (enlazan, preguntan...).
NO_MANDAN = frozenset(
    """a al de del el la los las lo un una unos unas en con por para sin sobre entre desde hasta como cuando donde
    que cual cuales cuanto cuanta cuantos cuantas quien es son esta estan era hay tiene tienen si no y o mas menos
    mi mis tu tus su sus se cada todo toda todos todas mientras""".split()
)


class Traductor:
    """Traduce programas en español telegráfico a Python.

    :param ns: el espacio de variables donde se va a ejecutar (para saber
        qué variables, funciones y clases existen ya).
    """

    def __init__(self, ns: Optional[Dict[str, Any]] = None, dic: Optional[Diccionario] = None) -> None:
        self.dic = dic or cargar()
        self.ns = ns if ns is not None else {}
        #: La última carpeta y el último archivo nombrados en lo ya ejecutado
        #: («crea la carpeta fotos» y luego, en otra orden, «entra en ella»).
        self.rutas: Dict[str, str] = {}

    # ------------------------------------------------------------------
    def traducir(self, texto: str) -> Traduccion:
        """Traduce ``texto`` (una o varias líneas). Lanza :class:`ErrorEspanol`."""
        estado = _Estado(self, texto)
        with sin_avisos():
            return estado.traducir()

    def traducir_linea(self, linea: str, sim: Optional[Simbolos] = None) -> Analisis:
        """Las órdenes de una sola línea (sin bloques de varias líneas)."""
        estado = _Estado(self, linea)
        with sin_avisos():
            return estado.analizar(linea, 1, sim or estado.sim_modulo, frozenset())


class _Estado:
    """El estado de una traducción en curso."""

    def __init__(self, traductor: Traductor, texto: str) -> None:
        self.tr = traductor
        self.dic = traductor.dic
        self.lineas = texto.splitlines() or [""]
        self.sim_modulo = Simbolos(traductor.ns)
        self.sim_modulo.rutas = dict(traductor.rutas)
        self.pila: List[_Bloque] = []
        self.salida: List[_LineaPy] = []
        self.importa: Set[str] = set()
        self.avisos: List[str] = []
        #: El último bloque cerrado, por si sigue un «si no» o un «si falla».
        self.cerrado: Optional[_Bloque] = None
        #: Bloques que ha cerrado la sangría y a los que aún puede seguir su
        #: «fin» (se acepta aunque no haga falta).
        self.sin_fin = 0
        #: True si lo último que se ha puesto es un decorador: tiene que
        #: venir la función (o la clase) a la que se le pone.
        self.decorador = False
        #: Lo que se ha dudado al leer, las clases de las órdenes y si alguna era una pregunta.
        self.dudas = 0
        self.clases: List[str] = []
        self.pregunta = False
        self.desconocidas: List[str] = []
        #: Los pasos de la línea que se está poniendo (su analizador) y lo que dice cada uno.
        self._analizador_pasos: Optional[Parser] = None
        self._textos_pasos: Dict[int, List[str]] = {}
        self._paso = 0

    # ------------------------------------------------------------------
    # Bucle principal
    # ------------------------------------------------------------------
    def traducir(self) -> Traduccion:
        utiles = [x for x in self.lineas if x.strip() and not es_comentario(x.strip())]
        for numero, linea in enumerate(self.lineas, 1):
            contenido = linea.strip()
            if not contenido or es_comentario(contenido):
                continue
            try:
                self._linea(numero, linea)
            except ErrorEspanol as error:
                if len(utiles) > 1:
                    # En una sola línea no hace falta decir cuál ni repetirla.
                    raise error.con_linea(numero, linea) from None
                raise
        pendiente = self.decorador or (bool(self.pila) and self.pila[-1].cuerpo == 0)
        abiertos = len(self.pila)
        while self.pila:
            self._cerrar(self.pila.pop())
        return self._resultado(abiertos, pendiente)

    def _linea(self, numero: int, linea: str) -> None:
        sangria = _medir_sangria(linea)
        contenido = linea.strip()
        cerrado_ahora = self._cerrar_por_sangria(sangria)
        if cerrado_ahora is not None:
            self.cerrado = cerrado_ahora
        candidatos = self._candidatos(sangria)
        continuables = frozenset(b.tipo for b in candidatos)
        sim = self.pila[-1].sim if self.pila else self.sim_modulo
        analisis = self.analizar(contenido, numero, sim, continuables)
        self.dudas += analisis.penalizacion
        self._analizador_pasos, self._paso = None, 0
        if analisis.parser is not None:
            pasos = analisis.parser.pasos(0, analisis.parser.n)
            if len(pasos) > 1:
                t = analisis.parser.t
                self._textos_pasos[numero] = [contenido[t[i].inicio:t[j - 1].fin].strip() for i, j in pasos]
                self._analizador_pasos = analisis.parser
        for sentencia in analisis.lista:
            self.clases.append(sentencia.clase)
            self.pregunta = self.pregunta or sentencia.pregunta
            self.desconocidas.extend(sentencia.todas_desconocidas())
            self._poner(sentencia, numero, sangria, cerrado_ahora is not None)
            cerrado_ahora = None

    # ------------------------------------------------------------------
    # Bloques
    # ------------------------------------------------------------------
    def _nivel(self) -> int:
        return self.pila[-1].nivel + 1 if self.pila else 0

    def _cerrar_por_sangria(self, sangria: int) -> Optional[_Bloque]:
        cerrado: Optional[_Bloque] = None
        while self.pila:
            bloque = self.pila[-1]
            if bloque.por_sangria is None:
                bloque.por_sangria = sangria > bloque.sangria
                if not bloque.por_sangria and sangria < bloque.sangria:
                    cerrado = self._cerrar(self.pila.pop())
                    self.sin_fin += 1
                    continue
                break
            if (bloque.por_sangria and sangria <= bloque.sangria) or (
                not bloque.por_sangria and sangria < bloque.sangria
            ):
                cerrado = self._cerrar(self.pila.pop())
                self.sin_fin += 1
                continue
            break
        return cerrado

    def _candidatos(self, sangria: int) -> List[_Bloque]:
        """Bloques a los que podría seguir una continuación en esta línea."""
        candidatos: List[_Bloque] = []
        for bloque in reversed(self.pila):
            if bloque.por_sangria:
                break
            if bloque.sangria <= sangria:
                candidatos.append(bloque)
        if self.cerrado is not None and self.cerrado.sangria == sangria:
            candidatos.append(self.cerrado)
        return candidatos

    def _cerrar(self, bloque: _Bloque) -> _Bloque:
        if bloque.bucle and bloque.sim.bucles and bloque.sim.bucles[-1] == bloque.bucle:
            bloque.sim.bucles.pop()
        if bloque.tipo == "segun":
            # La variable de un «según» solo vale dentro: fuera, «caso» ya no significa nada.
            for nombre in bloque.locales:
                bloque.sim.olvidar(nombre)
        if bloque.cuerpo == 0:
            self.salida.append(_LineaPy("pass", bloque.nivel + 1, bloque.linea))
        if bloque.globales:
            linea = _LineaPy("global " + ", ".join(bloque.globales), bloque.nivel + 1, bloque.linea)
            self.salida.insert(bloque.inicio_cuerpo, linea)
        return bloque

    def _emitir(self, codigo: str, origen: int) -> None:
        nivel = self._nivel()
        for i, trozo in enumerate(codigo.split("\n")):
            extra = len(trozo) - len(trozo.lstrip(" "))
            self.salida.append(_LineaPy(trozo.strip(), nivel + extra // len(SANGRIA), origen, self._paso))
        if self.pila:
            self.pila[-1].cuerpo += 1

    def _de_la_funcion_de_fuera(self, nombres: str) -> None:
        """«usa la variable de fuera total»: esa variable es de la función que envuelve a esta."""
        funciones = [b for b in reversed(self.pila) if b.ambito == "funcion"]
        if len(funciones) < 2:
            raise ErrorEspanol("Eso solo vale en una función que está dentro de otra función.")
        for nombre in (x.strip() for x in nombres.split(",")):
            for bloque in funciones[:2]:
                # Ni en la de dentro ni en la de fuera es una variable de todo el programa.
                if nombre in bloque.globales:
                    bloque.globales.remove(nombre)
                bloque.locales.add(nombre)

    def _funcion_actual(self) -> Optional[_Bloque]:
        for bloque in reversed(self.pila):
            if bloque.ambito == "funcion":
                return bloque
            if bloque.ambito == "clase":
                return None
        return None

    def _del_modulo(self, nombre: str) -> bool:
        if nombre in self.sim_modulo.del_modulo.values():
            return True
        valor = self.tr.ns.get(nombre, None)
        if nombre in self.tr.ns and not nombre.startswith("_"):
            return not callable(valor) and not hasattr(valor, "__file__")
        return False

    def _anotar_asignaciones(self, sentencia: Sentencia) -> None:
        funcion = self._funcion_actual()
        if funcion is None or sentencia.clase not in ("sentencia", "expresion"):
            return
        for nombre in sentencia.asigna:
            if not nombre.isidentifier() or nombre in funcion.locales or nombre in funcion.globales:
                continue
            if self._del_modulo(nombre):
                funcion.globales.append(nombre)
            else:
                funcion.locales.add(nombre)

    def _definir(self, sim: Simbolos, nombres: Iterable[Tuple[str, Optional[str]]]) -> None:
        for nombre, tipo in nombres:
            sim.definir(nombre, tipo)

    def _poner(self, s: Sentencia, numero: int, sangria: int, cerrado_ahora: bool) -> None:
        if self._analizador_pasos is not None:
            self._paso = self._analizador_pasos.paso_de(s.inicio)
        if s.nombra:
            # Lo que nombra esta orden es el «ella», «ahí»... de las líneas siguientes.
            (self.pila[-1].sim if self.pila else self.sim_modulo).rutas.update(s.nombra)
        es_decorador = s.clase == "sentencia" and s.codigo.startswith("@") and "\n" not in s.codigo
        if self.decorador and not es_decorador and not _RE_DECORABLE.match(s.codigo):
            raise ErrorEspanol("Después de un decorador tiene que venir la función (o la clase) a la que se le pone.")
        self.decorador = es_decorador
        if s.clase == "sentencia" and s.codigo.startswith("nonlocal "):
            self._de_la_funcion_de_fuera(s.codigo[len("nonlocal "):])
        self.importa |= set(s.importa)
        self.avisos.extend(a for a in s.avisos if a not in self.avisos)
        if s.clase == "cierre":
            if cerrado_ahora or (self.sin_fin and (not self.pila or self.pila[-1].por_sangria)):
                # La sangría ya había cerrado ese bloque: el «fin» sobra, pero no molesta.
                self.sin_fin = max(0, self.sin_fin - 1)
                return
            if not self.pila:
                raise ErrorEspanol("Sobra este «fin»: no hay ningún bloque abierto.")
            self.cerrado = None
            self._cerrar(self.pila.pop())
            return
        self.sin_fin = 0
        if s.clase == "continuacion":
            self._continuacion(s, numero, sangria)
            return
        if s.clase == "bloque":
            self._bloque(s, numero, sangria)
            return
        codigo = s.codigo
        if s.clase == "expresion":
            codigo = ("_es.contestar(%s)" if s.pregunta else "_es.ver(%s)") % codigo
        sim = self.pila[-1].sim if self.pila else self.sim_modulo
        self._anotar_asignaciones(s)
        self._emitir(codigo, numero)
        self._definir(sim, s.define)
        sim.apuntar_campos(campos_en(codigo))  # «mi energía vale 10»: el objeto tiene energía
        self.cerrado = None

    def _bloque(self, s: Sentencia, numero: int, sangria: int) -> None:
        fuera = self.pila[-1].sim if self.pila else self.sim_modulo
        self._emitir(s.codigo, numero)
        self._definir(fuera, s.define)
        fuera.apuntar_funcion(s.codigo)
        if s.ambito:
            dentro = fuera.entrar(s.ambito, s.nombre if s.ambito == "clase" else None)
            if s.ambito == "funcion" and fuera.ambito == "clase" and s.nombre:
                fuera.metodos[normalizar(s.nombre)] = s.nombre
        else:
            dentro = fuera
        self._definir(dentro, s.define_dentro)
        bloque = _Bloque(s.bloque, self._nivel(), sangria, dentro, numero, s.ambito, s.nombre)
        bloque.inicio_cuerpo = len(self.salida)
        bloque.locales.update(n for n, _ in s.define_dentro)
        if s.bucle:
            bloque.bucle = s.bucle
            dentro.bucles.append(s.bucle)
        self.pila.append(bloque)
        for linea in s.lineas_dentro:
            self._emitir(linea, numero)
        if s.cuerpo:
            for interior in s.cuerpo:
                self._poner(interior, numero, sangria + 1, False)
            while self.pila and self.pila[-1] is not bloque:
                self._cerrar(self.pila.pop())
            if self.pila:
                self._cerrar(self.pila.pop())
            self.cerrado = bloque
        else:
            self.cerrado = None

    def _continuacion(self, s: Sentencia, numero: int, sangria: int) -> None:
        objetivo: Optional[_Bloque] = None
        for bloque in self._candidatos(sangria):
            if bloque.tipo in s.continua:
                objetivo = bloque
                break
        if objetivo is None:
            raise ErrorEspanol(self._sin_bloque(s))
        if objetivo in self.pila:
            while self.pila and self.pila[-1] is not objetivo:
                self._cerrar(self.pila.pop())
            self._cerrar(self.pila.pop())
        fuera = self.pila[-1].sim if self.pila else self.sim_modulo
        nivel = objetivo.nivel
        self.salida.append(_LineaPy(s.codigo, nivel, numero, self._paso))
        if self.pila:
            self.pila[-1].cuerpo += 1
        self._definir(fuera, s.define)
        dentro = objetivo.sim
        self._definir(dentro, s.define_dentro)
        bloque = _Bloque(s.bloque, nivel, objetivo.sangria, dentro, numero, objetivo.ambito, objetivo.nombre)
        bloque.inicio_cuerpo = len(self.salida)
        self.pila.append(bloque)
        if s.cuerpo:
            for interior in s.cuerpo:
                self._poner(interior, numero, sangria + 1, False)
            while self.pila and self.pila[-1] is not bloque:
                self._cerrar(self.pila.pop())
            if self.pila:
                self._cerrar(self.pila.pop())
            self.cerrado = bloque
        else:
            self.cerrado = None

    def _sin_bloque(self, s: Sentencia) -> str:
        nombres = {
            "si": "«si»",
            "osi": "«si»",
            "intenta": "«intenta»",
            "sifalla": "«intenta»",
            "sinofalla": "«intenta»",
            "para": "un bucle",
            "mientras": "un bucle",
        }
        antes = sorted({nombres.get(t, "«%s»" % t) for t in s.continua})
        return "Esto tiene que ir justo después de %s." % " o ".join(antes)

    # ------------------------------------------------------------------
    # Una línea
    # ------------------------------------------------------------------
    def analizar(self, contenido: str, numero: int, sim: Simbolos, continuables: frozenset) -> Analisis:
        """Las órdenes de una línea: en español o, si ya lo es, en Python."""
        python = _Python(self, contenido, sim, continuables)
        if python.valido and python.preferido:
            return python.analisis()
        try:
            tokens = tokenizar(contenido)
        except ErrorLexico as error:
            if python.valido:
                return python.analisis()
            raise ErrorEspanol(str(error)) from None
        if not tokens:
            return Analisis([])
        tokens = _sin_cortesia_final(tokens)
        try:
            parser = Parser(self.dic, sim, contenido, tokens, continuables)
            analisis = parser.sentencias(0, len(tokens))
        except ErrorEspanol:
            if python.valido:
                return python.analisis()
            raise
        if analisis is not None:
            analisis.parser = parser
        if analisis is not None and analisis.penalizacion == 0:
            return analisis
        al_reves = self._verbo_delante(contenido, tokens, sim, continuables)
        if al_reves is not None:
            return al_reves
        self._continuacion_suelta(contenido, tokens, sim, continuables, analisis)
        if python.valido:
            return python.analisis()
        entendido = analisis is not None and bool(analisis.lista)
        contado = self._contado(contenido, sim, continuables)
        if contado is not None and (not entendido or contado.penalizacion < analisis.penalizacion):
            return contado  # «leo notas.txt y lo muestro»: contado se entiende mejor
        if entendido:
            return analisis
        raise self._paso_que_falla(contenido, tokens, parser) or self._no_entiendo(contenido, tokens, sim)

    def _paso_que_falla(self, contenido: str, tokens: Sequence[Any], parser: Parser) -> Optional[ErrorEspanol]:
        """En una línea de varios pasos, el primero que no se entiende (o None).

        «crea la carpeta x, reemplaza hola en a.txt, entra en x»: los pasos se
        hacen uno detrás de otro, así que se dice cuál es el que falla, en vez
        de decir que no se entiende la línea entera. Si un paso no se entiende
        pero lo de antes de una de sus comas sí («crea la carpeta x, mustra
        hola»), el fallo está detrás de esa coma: ahí empieza otro paso.
        """
        pasos = list(parser.pasos(0, len(tokens)))
        actual = parser
        k = 0
        while k < len(pasos):
            i, j = pasos[k]
            analisis = _leer_paso(actual, i, j)
            if analisis is None:
                corte = _corte_antes_del_fallo(actual, i, j)
                if corte is not None:
                    pasos[k:k + 1] = [(i, corte), (corte + 1, j)]
                    continue
                if len(pasos) < 2:
                    return None
                texto = contenido[tokens[i].inicio:tokens[j - 1].fin].strip()
                try:
                    piezas = _sin_cortesia_final(tokenizar(texto))
                except ErrorLexico:
                    piezas = []
                detalle = self._no_entiendo(texto, piezas, actual.sim) if piezas else ErrorEspanol("")
                pista = detalle.pista
                if detalle.mensaje and not detalle.mensaje.startswith("No entiendo esta frase"):
                    pista = detalle.mensaje
                error = ErrorEspanol(
                    "No entiendo el paso %d de %d: «%s»." % (k + 1, len(pasos), texto),
                    sugerencias=detalle.sugerencias,
                    pista=pista,
                )
                error.paso = k + 1
                error.texto_paso = texto
                return error
            actual = actual._tras(analisis)
            primera = analisis.lista[0]
            if primera.clase == "bloque" and not primera.cuerpo:
                # «para cada n de 1 a 3, crea {n}.txt»: los pasos que siguen van dentro.
                actual = Parser(self.dic, actual.simbolos_dentro(primera), contenido, tokens)
            k += 1
        return None

    # ------------------------------------------------------------------
    # Preguntas con el verbo delante: «¿es 17 primo?», «¿está vacía la lista?»
    # ------------------------------------------------------------------
    def _verbo_delante(
        self, contenido: str, tokens: Sequence[Any], sim: Simbolos, continuables: frozenset
    ) -> Optional[Analisis]:
        """La pregunta de sí o no que empieza por el verbo, leída como la frase de siempre.

        «¿es 17 primo?» es «¿17 es primo?» y «¿está vacía la lista?» es «¿la
        lista está vacía?»: se prueba dónde acaba aquello por lo que se
        pregunta, y vale la primera manera que se entiende del todo. Empezar
        por el verbo ya es preguntar, aunque no se pongan los signos.
        """
        inicio, fin = 0, len(tokens)
        while inicio < fin and tokens[inicio].tipo != PALABRA and tokens[inicio].clave in ("¿", "¡"):
            inicio += 1
        while fin > inicio and tokens[fin - 1].tipo != PALABRA and tokens[fin - 1].clave in ("?", "!", "."):
            fin -= 1
        if fin - inicio < 3 or fin - inicio > 14:
            return None
        verbo = tokens[inicio]
        if verbo.tipo != PALABRA or verbo.clave not in _VERBOS_DE_PREGUNTA:
            return None
        resto = tokens[inicio + 1:fin]
        for corte in range(1, len(resto)):
            primero = contenido[resto[0].inicio:resto[corte - 1].fin]
            segundo = contenido[resto[corte].inicio:resto[-1].fin]
            for sujeto, dicho in ((primero, segundo), (segundo, primero)):
                frase = "¿%s %s %s?" % (sujeto, verbo.original, dicho)
                try:
                    piezas = tokenizar(frase)
                    analisis = Parser(self.dic, sim, frase, piezas, continuables).sentencias(0, len(piezas))
                except (ErrorLexico, ErrorEspanol):
                    continue
                if (
                    analisis is not None
                    and len(analisis.lista) == 1
                    and analisis.penalizacion == 0
                    and analisis.lista[0].clase == "expresion"
                    and analisis.lista[0].tipo == "bool"
                ):
                    return analisis
        return None

    # ------------------------------------------------------------------
    # Contado como una historia: «por favor...», «creo la carpeta fotos»
    # ------------------------------------------------------------------
    def _contado(self, contenido: str, sim: Simbolos, continuables: frozenset) -> Optional[Analisis]:
        """La línea, dicha como una orden, cuando tal cual no se entiende.

        Se quitan las fórmulas de cortesía («por favor», «¿puedes...?») y lo
        que se cuenta en primera persona («creo la carpeta fotos y entro en
        ella», «voy a mostrar hola») se lee como la orden que es («crea la
        carpeta fotos», «muestra hola»). None si así tampoco se entiende.
        """
        limpio = preparar(contenido).original
        if contenido.rstrip().endswith("?") and normalizar(limpio) == normalizar(contenido.strip().strip("¿¡?!. ")):
            limpio += "?"  # no había cortesía que quitar: sigue siendo una pregunta
        try:
            tokens = tokenizar(limpio)
        except ErrorLexico:
            return None
        if not tokens:
            return Analisis([])  # solo había cortesía: «gracias»
        probadas: List[List[Any]] = []
        # Primero solo lo que no es una orden («creo»); luego también los
        # infinitivos («hay que borrar el archivo» → «borra el archivo»).
        for infinitivos_tambien in (False, True):
            ordenes = self._como_ordenes(tokens, sim, infinitivos_tambien)
            if ordenes in probadas or (limpio == contenido and ordenes == tokens):
                continue  # no hay nada que leer de otra manera
            probadas.append(ordenes)
            try:
                analisis = Parser(self.dic, sim, limpio, ordenes, continuables).sentencias(0, len(ordenes))
            except ErrorEspanol:
                continue
            if analisis is not None and analisis.lista:
                return analisis
        return None

    def _como_ordenes(self, tokens: Sequence[Any], sim: Simbolos, infinitivos_tambien: bool = False) -> List[Any]:
        """Los verbos en primera persona con los que empieza cada orden, como órdenes."""
        ordenes: List[Any] = []
        empieza = True  # ¿estamos al principio de una orden?
        i = 0
        while i < len(tokens):
            token = tokens[i]
            if empieza and token.tipo == PALABRA:
                if token.clave in _SUJETOS and i + 1 < len(tokens):
                    i += 1  # «yo creo...»
                    continue
                if token.clave in ("voy", "vamos") and i + 2 < len(tokens) and tokens[i + 1].clave == "a":
                    i += 2  # «voy a crear...» → «crear...»
                    continue
                if token.clave in CONECTORES:
                    ordenes.append(token)  # «y luego entro...»: sigue empezando una orden
                    i += 1
                    continue
                if token.clave in _REFLEXIVOS and i + 1 < len(tokens) and tokens[i + 1].tipo == PALABRA:
                    # «me muevo a la carpeta» → «muévete a la carpeta» (o «mueve...»)
                    verbo = self._como_orden(tokens[i + 1], True)
                    contigo = dataclasses.replace(verbo, clave=verbo.clave + "te")
                    ordenes.append(contigo if contigo.clave in self.dic.claves_sentencia else verbo)
                    empieza = False
                    i += 2
                    continue
                if token.clave in _PRONOMBRES and i + 1 < len(tokens) and tokens[i + 1].tipo == PALABRA:
                    ordenes.append(token)  # «y lo guardo en n»: el verbo viene detrás
                    i += 1
                    continue
                if sim.buscar(token.original) is None:
                    token = self._como_orden(token, infinitivos_tambien)
            ordenes.append(token)
            empieza = token.clave in _ABREN_ORDEN and not (
                token.clave == "." and i + 1 < len(tokens) and tokens[i + 1].pegado
            )
            i += 1
        return ordenes

    def _como_orden(self, token: Any, infinitivos_tambien: bool) -> Any:
        """«creo» → «crea»; con ``infinitivos_tambien``, «borrar» → «borra»."""
        claves = self.dic.claves_sentencia
        if token.clave not in claves:
            posibles = infinitivos(token.clave)
            # «escribo»: como «escribir» es una orden, la suya es «escribe» (y no «escriba»).
            formas = [orden_de(f) for f in posibles if f.endswith("r") and f in claves]
            # Mejor la orden («crea») que el infinitivo («crear»).
            formas += sorted(posibles, key=lambda f: f.endswith("r"))
            formas.append(orden_de(token.clave))
        elif infinitivos_tambien:
            formas = [orden_de(token.clave)]
        else:
            return token
        for forma in formas:
            if forma and forma != token.clave and forma in claves:
                return dataclasses.replace(token, clave=forma)
        return token

    def _continuacion_suelta(
        self,
        contenido: str,
        tokens: Sequence[Any],
        sim: Simbolos,
        continuables: frozenset,
        analisis: Optional[Analisis],
    ) -> None:
        """Avisa de un «si no» o un «si falla» que no va detrás de su bloque."""
        todas = frozenset(t for e in self.dic.entradas if e.clase == "continuacion" for t in e.continua)
        if continuables >= todas:
            return
        try:
            prueba = Parser(self.dic, sim, contenido, tokens, todas).sentencias(0, len(tokens))
        except ErrorEspanol:
            return
        if prueba is None or not prueba.lista or prueba.lista[0].clase != "continuacion":
            return
        if analisis is None or prueba.penalizacion < analisis.penalizacion:
            raise ErrorEspanol(self._sin_bloque(prueba.lista[0]))

    def _no_entiendo(self, contenido: str, tokens: Sequence[Any], sim: Simbolos) -> ErrorEspanol:
        primera = next((t for t in tokens if t.tipo == PALABRA), None)
        sugerencias: List[str] = []
        pista = ""
        claves = tuple(t.clave for t in tokens if t.tipo == PALABRA)
        for principio, explicacion, viene_al_caso in self.dic.pistas:
            if claves[:len(principio)] == tuple(principio) and viene_al_caso(sim):
                return ErrorEspanol(explicacion)
        senal = _senal_sin_ruta(tokens, sim)
        if senal:
            error = ErrorEspanol(senal)
            error.exacto = True
            return error
        if primera is not None:
            if primera.clave in self.dic.claves_continuacion and primera.clave not in self.dic.claves_sentencia:
                return ErrorEspanol("«%s» tiene que ir después de un bloque que lo admita." % primera.original)
            if primera.clave in self.dic.claves_sentencia and primera.clave not in NO_MANDAN:
                # La orden se conoce: lo que no se entiende es lo que le sigue (o le falta).
                pista = "Conozco «%s», pero no dicho así. Para ver cómo se usa: ayuda %s" % (
                    primera.original.lower(),
                    primera.original.lower(),
                )
                return ErrorEspanol("No entiendo esta frase.", pista=pista)
            opciones = sorted((self.dic.claves_sentencia | set(sim.nombres_variables())) - {primera.clave})
            sugerencias = sugerir(primera.clave, opciones)
        if not sugerencias:
            pista = "Prueba a empezar con una orden: muestra, guarda, si, repite, para cada, función..."
        return ErrorEspanol("No entiendo esta frase.", sugerencias=sugerencias, pista=pista)

    # ------------------------------------------------------------------
    def _resultado(self, abiertos: int, pendiente: bool) -> Traduccion:
        lineas_py: List[str] = []
        origen: Dict[int, int] = {}
        for modulo in sorted(self.importa):
            lineas_py.append("import %s" % modulo)
            origen[len(lineas_py)] = 0
        pasos: Dict[int, Tuple[int, int, str]] = {}
        for linea in self.salida:
            lineas_py.append(SANGRIA * linea.nivel + linea.codigo)
            origen[len(lineas_py)] = linea.origen
            textos = self._textos_pasos.get(linea.origen)
            if linea.paso and textos and linea.paso <= len(textos):
                pasos[len(lineas_py)] = (linea.paso, len(textos), textos[linea.paso - 1])
        return Traduccion(
            codigo="\n".join(lineas_py) + ("\n" if lineas_py else ""),
            origen=origen,
            lineas=list(self.lineas),
            abiertos=abiertos,
            pendiente=pendiente,
            avisos=list(self.avisos),
            nombres=self.sim_modulo.definidos(),
            metodos=dict(self.sim_modulo.metodos),
            dudas=self.dudas,
            clases=list(self.clases),
            pregunta=self.pregunta,
            desconocidas=list(self.desconocidas),
            rutas=dict(self.sim_modulo.rutas),
            pasos=pasos,
        )


class _Python:
    """Una línea que ya está escrita en Python."""

    def __init__(self, estado: _Estado, contenido: str, sim: Simbolos, continuables: frozenset) -> None:
        self.estado = estado
        self.contenido = contenido
        self.sim = sim
        self.continuables = continuables
        self.clase = ""
        self.arbol: Optional[ast.AST] = None
        self._analizar()

    @property
    def valido(self) -> bool:
        return bool(self.clase)

    def _analizar(self) -> None:
        texto = self.contenido
        if _RE_CONTINUACION_PY.match(texto):
            palabra = texto.split()[0].rstrip(":")
            prueba = {
                "else": "if True:\n    pass\n%s\n    pass\n",
                "elif": "if True:\n    pass\n%s\n    pass\n",
                "except": "try:\n    pass\n%s\n    pass\n",
                "finally": "try:\n    pass\n%s\n    pass\n",
            }[palabra]
            try:
                ast.parse(prueba % texto)
            except SyntaxError:
                return
            self.clase = "continuacion"
            return
        if texto.startswith("@"):
            try:
                ast.parse(texto + "\ndef _f():\n    pass\n")
            except SyntaxError:
                return
            self.clase = "decorador"
            return
        try:
            self.arbol = ast.parse(texto)
            self.clase = "sentencia"
            return
        except SyntaxError:
            pass
        if texto.rstrip().endswith(":"):
            try:
                self.arbol = ast.parse(texto + "\n    pass\n")
            except SyntaxError:
                return
            self.clase = "bloque"

    @property
    def preferido(self) -> bool:
        """True si la línea es claramente Python (y no una frase en español)."""
        if self.clase in ("continuacion", "decorador"):
            return True
        if self.arbol is None:
            return False
        cuerpo = getattr(self.arbol, "body", [])
        if len(cuerpo) == 1 and isinstance(cuerpo[0], ast.Expr):
            # Palabras sueltas que aún no existen: quizá verbos suyos («saluda», «saluda, despídete»).
            valor = cuerpo[0].value
            sueltas = valor.elts if isinstance(valor, ast.Tuple) else [valor]
            if all(isinstance(x, ast.Name) for x in sueltas) and any(
                not hasattr(builtins, x.id) and self.sim.buscar(x.id) is None for x in sueltas
            ):
                return False
        if self._punto_y_seguido():
            return False
        asignados: Set[str] = set()
        for nodo in ast.walk(self.arbol):
            if isinstance(nodo, ast.Name) and isinstance(nodo.ctx, (ast.Store, ast.Del)):
                asignados.add(nodo.id)
        dic = self.estado.dic
        palabras_es = dic.palabras | dic.claves_sentencia | dic.claves_continuacion
        for nodo in ast.walk(self.arbol):
            if isinstance(nodo, ast.Name) and isinstance(nodo.ctx, ast.Load):
                nombre = nodo.id
                if nombre in asignados or hasattr(builtins, nombre) or self.sim.buscar(nombre) is not None:
                    continue
                if normalizar(nombre) in palabras_es:
                    return False
        return True

    def _punto_y_seguido(self) -> bool:
        """«saluda. despídete»: un punto con un espacio detrás separa dos frases; no es el punto de Python."""
        lineas = self.contenido.split("\n")
        for nodo in ast.walk(self.arbol) if self.arbol is not None else ():
            if not isinstance(nodo, ast.Attribute):
                continue
            fila = getattr(nodo.value, "end_lineno", None)
            columna = getattr(nodo.value, "end_col_offset", None)
            if fila is None or columna is None or not 1 <= fila <= len(lineas):
                continue
            resto = lineas[fila - 1].encode("utf-8")[columna:].decode("utf-8", "ignore")
            if re.match(r"\s*\.\s", resto):
                return True
        return False

    def analisis(self) -> Analisis:
        texto = self.contenido
        if self.clase == "continuacion":
            return Analisis([self._continuacion(texto)])
        if self.clase == "decorador":
            return Analisis([Sentencia(texto, clase="sentencia", define=[], asigna=[])])
        assert self.arbol is not None
        cuerpo = getattr(self.arbol, "body", [])
        primero = cuerpo[0] if cuerpo else None
        if self.clase == "bloque":
            return Analisis([self._bloque(texto, primero)])
        if len(cuerpo) == 1 and isinstance(primero, ast.Expr):
            valor = primero.value
            if isinstance(valor, ast.Call) and isinstance(valor.func, ast.Name) and valor.func.id == "print":
                return Analisis([Sentencia(texto, clase="sentencia", define=[], asigna=[])])
            if isinstance(valor, ast.Name):
                encontrado = self.sim.buscar(valor.id)
                if encontrado is not None and encontrado[1] == "func":
                    texto = texto.rstrip() + "()"  # «saludar» a secas llama a la función
            return Analisis([Sentencia(texto, clase="expresion", define=[], asigna=[])])
        define, asigna = _nombres_asignados(self.arbol)
        _aprender_de_los_programas(self.arbol, self.sim)
        return Analisis([Sentencia(texto, clase="sentencia", define=define, asigna=asigna)])

    def _continuacion(self, texto: str) -> Sentencia:
        palabra = texto.split()[0].rstrip(":")
        if palabra == "elif":
            return Sentencia(texto, clase="continuacion", bloque="osi", continua=("si", "osi"))
        if palabra == "except":
            define: List[Tuple[str, Optional[str]]] = []
            m = re.search(r"\bas\s+([A-Za-z_]\w*)\s*:\s*$", texto)
            if m:
                define.append((m.group(1), "objeto"))
            return Sentencia(
                texto, clase="continuacion", bloque="sifalla", continua=("intenta", "sifalla"), define_dentro=define
            )
        if palabra == "finally":
            return Sentencia(
                texto, clase="continuacion", bloque="final", continua=("intenta", "sifalla", "sinofalla")
            )
        # else: depende de a qué siga
        if "sifalla" in self.continuables:
            return Sentencia(texto, clase="continuacion", bloque="sinofalla", continua=("sifalla",))
        return Sentencia(texto, clase="continuacion", bloque="sino", continua=("si", "osi", "para", "mientras"))

    def _bloque(self, texto: str, nodo: Optional[ast.AST]) -> Sentencia:
        palabra = texto.split()[0].rstrip(":") if texto.split() else ""
        tipo = _CABECERAS_PY.get(palabra, "python")
        s = Sentencia(texto, clase="bloque", bloque=tipo)
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
            s.ambito = "funcion"
            s.nombre = nodo.name
            s.define = [(nodo.name, "func")]
            argumentos = nodo.args
            nombres = [a.arg for a in getattr(argumentos, "posonlyargs", [])] + [a.arg for a in argumentos.args]
            nombres += [a.arg for a in argumentos.kwonlyargs]
            if argumentos.vararg:
                nombres.append(argumentos.vararg.arg)
            if argumentos.kwarg:
                nombres.append(argumentos.kwarg.arg)
            s.define_dentro = [(n, None) for n in nombres if n != "self"]
        elif isinstance(nodo, ast.ClassDef):
            s.ambito = "clase"
            s.nombre = nodo.name
            s.define = [(nodo.name, "clase")]
        elif isinstance(nodo, (ast.For, ast.AsyncFor)):
            nombres = [n.id for n in ast.walk(nodo.target) if isinstance(n, ast.Name)]
            s.define_dentro = [(n, None) for n in nombres]
        elif isinstance(nodo, (ast.With, ast.AsyncWith)):
            nombres = []
            for item in nodo.items:
                if item.optional_vars is not None:
                    nombres.extend(n.id for n in ast.walk(item.optional_vars) if isinstance(n, ast.Name))
            s.define_dentro = [(n, None) for n in nombres]
        return s


def _aprender_de_los_programas(arbol: ast.AST, sim: Simbolos) -> None:
    """``from utilidades import Perro``: lo que se sabe de las clases de otro programa en español."""
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            modulos = [alias.name for alias in nodo.names]
        elif isinstance(nodo, ast.ImportFrom) and nodo.module and not nodo.level:
            modulos = [nodo.module]
        else:
            continue
        for modulo in modulos:
            for clave, valor in modulos_es.lo_que_trae(modulo).metodos.items():
                if clave != " metodo actual":
                    sim.metodos.setdefault(clave, valor)


def _nombres_asignados(arbol: ast.AST) -> Tuple[List[Tuple[str, Optional[str]]], List[str]]:
    define: List[Tuple[str, Optional[str]]] = []
    asigna: List[str] = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Name) and isinstance(nodo.ctx, ast.Store):
            if nodo.id not in asigna:
                asigna.append(nodo.id)
                define.append((nodo.id, None))
        elif isinstance(nodo, ast.Import):
            for alias in nodo.names:
                define.append(((alias.asname or alias.name).split(".")[0], "modulo"))
        elif isinstance(nodo, ast.ImportFrom):
            # Para entender luego «doble de 4» hay que saber que «doble» es una función.
            tipos = modulos_es.lo_que_trae(nodo.module).nombres if nodo.module and not nodo.level else {}
            for alias in nodo.names:
                if alias.name == "*":
                    define.extend(sorted(tipos.items()))
                else:
                    define.append((alias.asname or alias.name, tipos.get(alias.name)))
        elif isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
            define.append((nodo.name, "func"))
        elif isinstance(nodo, ast.ClassDef):
            define.append((nodo.name, "clase"))
        elif isinstance(nodo, ast.Global):
            asigna.extend(nodo.names)
    return define, asigna
