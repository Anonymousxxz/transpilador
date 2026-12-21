"""El analizador: entiende una frase en español telegráfico y la pasa a Python.

Trabaja en dos niveles:

- **Expresiones** (``largo de lista más 1``): un analizador de Pratt en el
  que cada entrada del diccionario es un operador hecho de palabras. Las
  formas que empiezan por palabras (``largo de {x}``) son prefijas y las que
  empiezan por un hueco (``{a} más {b}``) son infijas o postfijas.
- **Sentencias** (``muestra x``, ``si x mayor que 5 entonces muestra x``):
  se prueban las formas del diccionario sobre la frase entera, con vuelta
  atrás para decidir dónde acaba cada hueco.

Las palabras que no se conocen se toman como texto (``muestra hola`` →
``print('hola')``), y las variables conocidas como variables.
"""

from __future__ import annotations

import ast
import builtins
import difflib
import keyword
import re
from dataclasses import dataclass, field, replace
from typing import Any, Dict, FrozenSet, Iterator, List, Optional, Sequence, Set, Tuple

from ..normalizar import normalizar
from . import modulos_es
from .diccionario import COMPARACION, FUNCION, POSTFIJO, UNARIO, Y, Diccionario, Entrada
from .errores import ErrorEspanol
from .formas import RELLENO, Forma, Grupo, Hueco, Lit
from .lexico import NUMERO, PALABRA, SIMBOLO, TEXTO, ErrorLexico, Token, nombre_python, tokenizar
from .nodos import Destino, Nodo, Parametro, Resultado, literal, nombre, rellenar, unir_importa
from .numeros import PALABRAS_NUMERO, leer_numero
from .simbolos import Simbolos

__all__ = [
    "Analisis",
    "ListaNodos",
    "PALABRAS_FUNCION",
    "Parser",
    "Sentencia",
    "parejas",
]

#: Lo que separa la cabecera de un bloque de lo que hay que hacer dentro.
SEPARADORES_CUERPO = frozenset([":", "entonces", ",", "haz", "hacer", "luego", "->"])
#: Lo que puede separar dos órdenes en la misma frase.
SEPARADORES_SUAVES = frozenset([",", ";", ".", "y", "e", "luego", "despues", "entonces", "pero"])
#: Palabras de enlace que se saltan al principio de una orden.
CONECTORES = frozenset(
    ["y", "e", "luego", "despues", "entonces", "ahora", "tambien", "ademas", "pero", "finalmente", "primero"]
)
CONECTORES_LARGOS = (
    ("por", "ultimo"),
    ("a", "continuacion"),
    ("despues", "de", "eso"),
    ("y", "luego"),
    ("y", "despues"),
    ("y", "entonces"),
    ("y", "ahora"),
    ("al", "principio"),
)
#: Lo que separa los pasos de una línea, que se hacen uno detrás de otro y en
#: ese orden: «crea la carpeta prueba, crea 1.txt». Separa si detrás viene otra
#: orden; si no, es una enumeración («lista con pan, leche y huevos»).
SEPARAN_PASOS = frozenset([",", ";", "."])
#: Palabras que también separan pasos si detrás viene otra orden: «crea x luego entra en x».
_PALABRAS_DE_PASO = frozenset(["luego", "despues"])
#: Palabras con las que empiezan frases del diccionario, pero que tras una coma no
#: empiezan otra orden: artículos, preguntas, nombres de cosas...
_NO_ABREN_PASO = frozenset(
    """a al el la las lo los un una unos unas de del en con por sin desde hasta hacia que cual cuales cuanto cuanta
    cuantos cuantas donde cuando como quien es son sea se me te le no nada muy solo todo toda todas todos otro otra
    tiene tienen tienes puede puedes sabe sabes sabrias necesito accion adelante arco atras boli boligrafo bucle
    circulo circunferencia semicirculo semicircunferencia color cuarto dato decorada decorado dependiendo derecha
    izquierda direccion dibujo enumeracion estructura ficha fondo forma foto giro grosor imagen lapiz linea
    mayusculas minusculas media medio nueva nuevo opciones orientacion pantalla pincel pluma punto raya recordando
    registro relleno rellenando resultado rotulador rumbo semilla siguiente tamano titulo tortuga trazo usando
    velocidad ventana apuntando suponiendo programa siempre o u
    break continue def for global if import nonlocal pass raise return try while yield create printea""".split()
)
#: Verbos que también son nombres de cosas: solos, sin nada detrás, pueden ser parte
#: de una enumeración («pan, sal y aceite», «las carpetas fotos, prueba y datos»).
_VERBOS_QUE_SON_NOMBRES = frozenset(
    """sal copia suma resta cuenta lista pausa corta marca llama toma pinta gira baja sube carga parte pasa tira
    rota fija traza prueba muestra guarda limpia espera descarga vacia sella busca baraja""".split()
)
#: Lo que puede ir detrás de una palabra de una enumeración («fotos, prueba y datos»).
_SIGUE_ENUMERACION = frozenset([",", ";", ".", "y", "e", "o", "u", ")", "]", "}"])
#: Palabras pequeñas que nunca se toman como variables dentro de un texto.
PALABRAS_FUNCION = frozenset(
    """de del a al el la los las lo un una unos unas y e o u en con por para que es son se su sus
    mi mis tu tus le les me te nos os sin""".split()
)
#: Extensiones de archivo («notas.txt» es un nombre de archivo, no un atributo).
EXTENSIONES = frozenset(
    """txt py es csv json md html htm css js png jpg jpeg gif svg pdf log ini cfg conf yaml yml toml
    xml sh zip tar gz mp3 mp4 wav ogg doc docx xls xlsx odt ods sql db dat bak tmp""".split()
)
#: Palabras pequeñas que sí pueden ir en mitad del nombre de una variable.
_ENLACES_NOMBRE = frozenset("de del la el los las tu tus mi mis su sus".split())
#: Cuántas maneras de encajar una misma forma se prueban como mucho en una orden.
_LECTURAS_POR_FORMA = 4
#: Palabras que no pueden ser el nombre de una variable nueva.
_NO_VARIABLE = frozenset("no si ni sino pero y o e u que cuando como donde nada todo".split())
#: Verbos con los que se guarda algo: en medio de un nombre nuevo no pintan nada.
_VERBOS_DE_GUARDAR = frozenset("vale valen valdra valdran valga valgan".split())
#: Las letras que también son palabras de unir: solas sí pueden ser un nombre («y vale 3»).
_LETRAS_QUE_UNEN = frozenset("yoeu")
#: Palabras que nombran una clase de cosas, no una cosa: «¿hay algún número en lista?» no busca el texto «número».
CLASES_DE_COSAS = frozenset(
    "numero numeros texto textos palabra palabras elemento elementos letra letras cosa cosas valor valores "
    "dato datos repetido repetidos duplicado duplicados mayuscula mayusculas minuscula minusculas cifra cifras "
    "digito digitos vocal vocales consonante consonantes caracter caracteres simbolo simbolos espacio espacios "
    "hueco huecos entero enteros decimal decimales algo nada alguno alguna ninguno ninguna otro otra mas menos "
    "par pares impar impares positivo positivos negativo negativos vacio vacios vacia vacias".split()
)
#: Palabras que tampoco pueden ir en el nombre de una función.
_NO_EN_FUNCION = frozenset(
    "no si ni sino pero cuando como donde mientras fin funcion clase metodo llamada llamado recibe usando segun".split()
)
#: Palabras de pregunta: nunca forman parte del nombre de una variable nueva.
PREGUNTAS = frozenset("cuanto cuanta cuantos cuantas que como donde cual cuales quien quienes cuando".split())
#: Las que solo sirven para preguntar: nadie llama así a una variable.
#: «mi nombre», «tu edad»: delante de algo guardado no añaden nada.
_POSESIVOS = frozenset("mi mis tu tus nuestro nuestra nuestros nuestras".split())

_SOLO_PREGUNTAN = frozenset("cuanto cuanta cuantos cuantas cual cuales".split())
_ABREN = "([{"
#: Contracciones: «del» vale por «de» y «al» por «a».
_CONTRACCIONES = {"del": "de", "al": "a"}
_CIERRAN = ")]}"
_PARES = {"(": ")", "[": "]", "{": "}"}


def _variantes(clave: Optional[str]) -> Tuple[str, ...]:
    """La clave y, si es una contracción, la palabra sin contraer."""
    if clave is None:
        return ()
    base = _CONTRACCIONES.get(clave)
    return (clave, base) if base else (clave,)


def parejas(tokens: Sequence[Token]) -> Dict[int, int]:
    """Posición de cada paréntesis, corchete o llave y la de su pareja."""
    pila: List[int] = []
    resultado: Dict[int, int] = {}
    for i, t in enumerate(tokens):
        if t.tipo != SIMBOLO:
            continue
        if t.clave in _ABREN:
            pila.append(i)
        elif t.clave in _CIERRAN:
            if not pila:
                raise ErrorEspanol("Sobra un «%s»." % t.clave)
            j = pila.pop()
            if _PARES[tokens[j].clave] != t.clave:
                raise ErrorEspanol("Se abre «%s» y se cierra con «%s»." % (tokens[j].clave, t.clave))
            resultado[j] = i
            resultado[i] = j
    if pila:
        raise ErrorEspanol("Falta cerrar un «%s»." % tokens[pila[-1]].clave)
    return resultado


#: Lo que puede ir entre el verbo de un método y lo que se le da:
#: «rex saluda a Ana», «rex corre hacia casa», «rex cuenta hasta 3».
_A_QUIEN = ("con", "de", "a", "al", "hasta", "hacia", "sobre", "contra")


def _verbos_mostrar() -> FrozenSet[str]:
    from .diccionario.macros import MACROS

    return frozenset(normalizar(w) for w in MACROS["mostrar"] if " " not in w)


#: «muestra», «imprime»...: una variable nueva de varias palabras no empieza así.
VERBOS_MOSTRAR = _verbos_mostrar()


class ListaNodos(list):
    """Valor de un hueco ``lista``: los nodos y dónde empieza y acaba en la frase."""

    def __init__(self, nodos: Sequence[Nodo], inicio: int, fin: int) -> None:
        super().__init__(nodos)
        self.inicio = inicio
        self.fin = fin


@dataclass
class Sentencia:
    """Una orden ya traducida.

    ``clase`` es ``sentencia``, ``bloque``, ``continuacion``, ``cierre`` o
    ``expresion`` (algo que solo calcula un valor: en la consola se enseña).
    ``cuerpo`` es lo que va dentro del bloque si se escribió en la misma línea.
    """

    codigo: str
    clase: str = "sentencia"
    bloque: str = ""
    continua: Tuple[str, ...] = ()
    define: List[Tuple[str, Optional[str]]] = field(default_factory=list)
    define_dentro: List[Tuple[str, Optional[str]]] = field(default_factory=list)
    asigna: List[str] = field(default_factory=list)
    ambito: str = ""
    nombre: str = ""
    lineas_dentro: List[str] = field(default_factory=list)
    importa: FrozenSet[str] = frozenset()
    avisos: Tuple[str, ...] = ()
    desconocidas: Tuple[str, ...] = ()
    dudoso: bool = False
    bucle: str = ""
    cuerpo: Optional[List["Sentencia"]] = None
    especificidad: int = 0
    entrada: Optional[Entrada] = None
    tipo: Optional[str] = None
    inicio: int = 0
    fin: int = 0
    #: Se dijo como una pregunta («¿17 es primo?»): no se enseña, se contesta.
    pregunta: bool = False
    #: Carpetas y archivos que nombra (ver :class:`Resultado`).
    nombra: Tuple[Tuple[str, str], ...] = ()

    def penalizacion(self) -> int:
        total = len(self.desconocidas) + (1 if self.dudoso else 0)
        for s in self.cuerpo or ():
            total += s.penalizacion()
        return total

    def todas_desconocidas(self) -> Tuple[str, ...]:
        resultado = tuple(self.desconocidas)
        for s in self.cuerpo or ():
            resultado += s.todas_desconocidas()
        return resultado


@dataclass
class Analisis:
    """Una o varias sentencias que salen de un trozo de frase."""

    lista: List[Sentencia]
    #: El analizador de la línea entera (para saber en qué paso está cada orden).
    parser: Any = None

    @property
    def penalizacion(self) -> int:
        return sum(s.penalizacion() for s in self.lista)

    @property
    def especificidad(self) -> int:
        return sum(s.especificidad for s in self.lista)

    def __add__(self, otro: "Analisis") -> "Analisis":
        return Analisis(self.lista + otro.lista)


def _asignable(codigo: str) -> bool:
    try:
        cuerpo = ast.parse(codigo, mode="eval").body
    except SyntaxError:
        return False
    if isinstance(cuerpo, ast.Tuple):
        return all(isinstance(e, (ast.Name, ast.Attribute, ast.Subscript)) for e in cuerpo.elts)
    return isinstance(cuerpo, (ast.Name, ast.Attribute, ast.Subscript))


def _donde_guardar_un_dato(codigo: str) -> Optional[str]:
    """``_es.dato(persona, 'edad')`` → ``_es.datos(persona)['edad']``, en lo que sí se puede guardar."""
    if not codigo.startswith("_es.dato("):
        return None
    try:
        llamada = ast.parse(codigo, mode="eval").body
    except SyntaxError:
        return None
    if not (isinstance(llamada, ast.Call) and not llamada.keywords and len(llamada.args) in (2, 3)):
        return None
    partes = [ast.get_source_segment(codigo, argumento) for argumento in llamada.args]
    if any(parte is None for parte in partes):
        return None
    objeto, clave = partes[0], partes[1]
    return "_es.datos(%s)[%s]" % (", ".join([str(objeto)] + [str(x) for x in partes[2:]]), clave)


def _es_python(texto: str) -> bool:
    try:
        ast.parse(texto, mode="eval")
    except SyntaxError:
        return False
    return True


def _nodos_de(valores: Dict[str, Any]) -> List[Nodo]:
    resultado: List[Nodo] = []

    def meter(v: Any) -> None:
        if isinstance(v, Nodo):
            resultado.append(v)
        elif isinstance(v, Parametro):
            if v.defecto is not None:
                resultado.append(v.defecto)
        elif isinstance(v, (list, tuple)):
            for x in v:
                meter(x)

    for valor in valores.values():
        meter(valor)
    return resultado


def _escapar_fstring(texto: str, comilla: str) -> str:
    return (
        texto.replace("\\", "\\\\")
        .replace(comilla, "\\" + comilla)
        .replace("\n", "\\n")
        .replace("{", "{{")
        .replace("}", "}}")
    )


class Parser:
    """Analiza las piezas de UNA frase (o de un trozo, con ``inicio`` y ``fin``).

    :param dic: el diccionario.
    :param simbolos: las variables, funciones y clases que ya existen.
    :param linea: la frase original (para recortar textos tal cual se escribieron).
    :param tokens: las piezas de la frase.
    :param continuables: bloques que se pueden continuar aquí («si no»
        solo tiene sentido después de un «si»).
    """

    def __init__(
        self,
        dic: Diccionario,
        simbolos: Simbolos,
        linea: str,
        tokens: Sequence[Token],
        continuables: Sequence[str] = (),
    ) -> None:
        self.dic = dic
        self.sim = simbolos
        self.linea = linea
        self.t = list(tokens)
        self.n = len(self.t)
        self.pareja = parejas(self.t)
        self.continuables: FrozenSet[str] = frozenset(continuables)
        self.condicion = False
        #: La línea acaba en «?»: lo que no se conoce es aquello por lo que se pregunta.
        self.de_pregunta = bool(self.t) and self.t[-1].tipo == SIMBOLO and self.t[-1].clave == "?"
        self._sujetos: List[Optional[Nodo]] = []
        self._memo_expr: Dict[Any, Any] = {}
        self._memo_hueco: Dict[Any, Any] = {}
        self._memo_sentencias: Dict[Any, Any] = {}
        self._memo_propias: Dict[int, bool] = {}
        self._propias: Optional[Tuple[str, ...]] = None
        self._verbos_propios: Dict[Tuple[str, ...], str] = {}
        self._analizadores_tras: Dict[Any, "Parser"] = {}
        #: Dónde acaba un paso y empieza el siguiente (se calcula al pedirlo).
        self._cortes_duros: Optional[Tuple[int, ...]] = None
        self._cortes_arriba: Tuple[int, ...] = ()
        #: Piezas de la orden que se está construyendo (para las funciones de código).
        self.actual: Tuple[int, int] = (0, self.n)

    # ------------------------------------------------------------------
    # Utilidades sobre las piezas
    # ------------------------------------------------------------------
    def _clave(self, i: int) -> Optional[str]:
        if 0 <= i < self.n and self.t[i].tipo in (PALABRA, SIMBOLO):
            return self.t[i].clave
        return None

    def _es_palabra(self, i: int) -> bool:
        return 0 <= i < self.n and self.t[i].tipo == PALABRA

    def texto_original(self, i: int, j: int) -> str:
        """El trozo de la frase entre las piezas ``i`` y ``j`` (sin incluir ``j``)."""
        if i >= j:
            return ""
        return self.linea[self.t[i].inicio:self.t[j - 1].fin]

    def _posiciones(self, desde: int, hasta: int) -> Iterator[int]:
        """Posiciones fuera de paréntesis (respecto a ``desde``)."""
        p = desde
        while p < hasta:
            yield p
            q = self.pareja.get(p)
            if q is not None and q > p and self.t[p].clave in _ABREN:
                p = q + 1
            else:
                p += 1

    def _partir(self, i: int, j: int, separadores: Set[str]) -> List[Tuple[int, int]]:
        partes: List[Tuple[int, int]] = []
        inicio = i
        for p in self._posiciones(i, j):
            if (
                self._clave(p) in separadores
                and not self._y_de_numero(p)
                and not self._y_letra(p, i, j)
                and not self._e_letra(p, i, j)
            ):
                partes.append((inicio, p))
                inicio = p + 1
        partes.append((inicio, j))
        return partes

    def _e_letra(self, p: int, i: int, j: int) -> bool:
        """True si la «e» de ``p`` es un nombre y no une nada: «con e», «con a y e», «e, f»."""
        if self._clave(p) != "e":
            return False
        if j - i == 1:
            return True
        if p == j - 1:
            return self._clave(p - 1) in (",", "y")
        return p == i and self._clave(p + 1) == ","

    def _y_letra(self, p: int, i: int, j: int) -> bool:
        """True si la «y» de ``p`` es la letra y (un nombre): «x e y», «x, y y z», «x, y», «y» sola."""
        if self._clave(p) != "y":
            return False
        if j - i == 1:
            return True
        if p <= i:
            return False
        anterior = self._clave(p - 1)
        if anterior in ("e", "y"):
            return True
        return anterior == "," and (p == j - 1 or self._clave(p + 1) in (",", "y", "e"))

    def _y_de_numero(self, p: int) -> bool:
        """True si la «y» de ``p`` es parte de un número: «treinta y dos»."""
        if self._clave(p) != "y" or p == 0 or not self._es_palabra(p - 1) or not self._es_palabra(p + 1):
            return False
        numero = leer_numero(self.t, p - 1, self.n)
        return numero is not None and numero[1] > p + 1

    def _palabra_conocida(self, i: int) -> bool:
        t = self.t[i]
        clave = t.clave
        if clave in self.dic.palabras or clave in self.dic.claves_sentencia:
            return True
        if clave in PALABRAS_FUNCION or clave in PALABRAS_NUMERO or clave in self.dic.led:
            return True
        return self.sim.buscar(t.original) is not None

    def _empieza_sentencia(self, p: int) -> bool:
        clave = self._clave(p)
        if clave is None:
            return False
        if clave in self.dic.claves_sentencia:
            return True
        for k in range(p + 1, min(p + 4, self.n)):
            if self._clave(k) in self.dic.claves_asignacion:
                return True
            if self.t[k].tipo != PALABRA:
                break
        return self._empieza_orden_propia(p)

    # ------------------------------------------------------------------
    # Pasos: «crea la carpeta prueba, entra en ella, crea 1.txt»
    # ------------------------------------------------------------------
    def cortes_duros(self) -> Tuple[int, ...]:
        """Las piezas donde acaba un paso y empieza otro, en orden.

        Una coma (o un punto y coma, un punto, «luego», «después») seguida de
        otra orden separa dos pasos: se hacen uno detrás de otro, en ese orden,
        y nada de un paso se puede leer como parte del anterior. Si detrás no
        viene una orden, la coma es de una enumeración («lista con pan, leche
        y huevos»).
        """
        if self._cortes_duros is None:
            cortes: List[int] = []
            self._cortar(0, self.n, cortes)
            self._cortes_duros = tuple(sorted(cortes))
            fuera = set(self._posiciones(0, self.n))
            self._cortes_arriba = tuple(p for p in self._cortes_duros if p in fuera)
        return self._cortes_duros

    def _cortar(self, a: int, b: int, cortes: List[int]) -> None:
        """Los cortes entre pasos de ``a..b`` y, también, los de dentro de sus paréntesis.

        «bucle (muestra hola, espera 1 segundo)»: lo de dentro también son pasos.
        """
        inicio = a  # dónde empieza el paso en el que se está
        for p in self._posiciones(a, b):
            pareja = self.pareja.get(p)
            if pareja is not None and pareja > p and self.t[p].clave in _ABREN:
                self._cortar(p + 1, pareja, cortes)
                continue
            if not self._separa_aqui(p):
                continue
            q = self._tras_enlaces(p + 1)
            if q >= b or not self._abre_paso(q):
                continue
            if self._solo_un_nombre(inicio, p):
                continue  # «tortuga, gira a la izquierda»: se le habla a alguien
            cortes.append(p)
            inicio = p + 1

    def cortes_de_arriba(self) -> Tuple[int, ...]:
        """Los cortes que no están dentro de paréntesis: los que separan los pasos de la línea."""
        self.cortes_duros()
        return self._cortes_arriba

    def _separa_aqui(self, p: int) -> bool:
        """¿Hay en ``p`` algo que puede separar dos pasos? (coma, punto y coma, punto, «luego»...)."""
        if self.t[p].tipo == TEXTO:
            return False
        clave = self._clave(p)
        if clave in SEPARAN_PASOS:
            return not (clave == "." and p + 1 < self.n and self.t[p + 1].pegado)  # «notas.txt»
        anterior = self._clave(p - 1) if p > 0 else None
        if clave in _PALABRAS_DE_PASO and self.t[p].tipo == PALABRA:
            return anterior not in SEPARAN_PASOS and anterior not in ("y", "e")  # si no, el corte va delante
        if clave in ("y", "e") and self._clave(p + 1) in _PALABRAS_DE_PASO:
            return anterior not in SEPARAN_PASOS  # «crea x y luego entra en x»
        return False

    def _fin_de_trozo(self, q: int) -> int:
        """Hasta dónde llega lo que empieza en ``q`` si nada lo une a lo de detrás."""
        for p in self._posiciones(q, self.n):
            if p > q and self._separa_aqui(p):
                return p
            pareja = self.pareja.get(p)
            if pareja is not None and pareja < q:
                return p  # el «)» del paréntesis en el que está: ahí acaba
        return self.n

    def _solo_un_nombre(self, i: int, j: int) -> bool:
        """«tortuga, gira...»: lo de delante de la coma es una sola palabra que no manda nada."""
        i = self._tras_enlaces(i) if i < j else i
        return j - i == 1 and self.t[i].tipo == PALABRA and not self._abre_paso(i)

    def _tras_enlaces(self, q: int) -> int:
        """Lo primero que no es una palabra de enlace («y luego», «después de eso», «también»...)."""
        cambiado = True
        while cambiado and q < self.n:
            cambiado = False
            for largo in CONECTORES_LARGOS:
                fin = self._casar_claves(largo, q, self.n)
                if fin is not None and fin < self.n:
                    q = fin
                    cambiado = True
                    break
            if not cambiado and self._clave(q) in CONECTORES and q + 1 < self.n and not self._letra_con_valor(q):
                q += 1
                cambiado = True
        return q

    def _asigna_en(self, q: int) -> bool:
        """¿Se guarda algo en lo que empieza en ``q``? («b vale 3», «el total vale 0»)."""
        for k in range(q + 1, min(q + 4, self.n)):
            if self._clave(k) == "vale":
                return True
            if self.t[k].tipo != PALABRA:
                break
        return False

    def _abre_paso(self, q: int) -> bool:
        """¿Empieza en ``q`` otra orden? (un verbo, un bloque, «fin», «x vale ...»)."""
        if self.t[q].tipo != PALABRA:
            return False
        clave = self.t[q].clave
        if q + 2 < self.n and self._clave(q + 1) == "." and self.t[q + 1].pegado and self.t[q + 2].pegado:
            return False  # «borra.txt»: es el nombre de un archivo
        if self._asigna_en(q):
            return True
        if self._empieza_cierre(q):
            return True
        siguiente = self._clave(q + 1) if q + 1 < self.n else None
        if clave == "para":
            return siguiente == "cada"  # «para cada n de 1 a 3»; «para» suelto enlaza
        if clave == "sino" or (clave == "si" and siguiente == "no" and self._es_si_no(q)):
            return False  # «..., si no, b»: es el «si no» de lo de antes, no otra orden
        if clave in _NO_ABREN_PASO:
            return False
        if clave in ("y", "e") and (siguiente is None or siguiente in _SIGUE_ENUMERACION):
            return False  # «crea las carpetas x, y, z»: aquí «y» es una cosa más
        orden = clave in self.dic.claves_sentencia or clave in self.dic.claves_bloque
        if not orden and not self._empieza_orden_propia(q):
            return False
        if clave in _VERBOS_QUE_SON_NOMBRES:
            # «pan, sal y aceite», «color rojo, marca Seat»: también es una cosa.
            # Es otra orden solo si lo que empieza ahí se entiende como orden.
            return not self._cosa_de_enumeracion(q) and self._orden_suelta(q)
        return True

    def _es_si_no(self, q: int) -> bool:
        """En ``q`` hay «si no» y es el «si no» de un bloque («si no, ...», «si no muestra b»), no otro «si»."""
        if q + 2 >= self.n:
            return True
        tras = self._clave(q + 2)
        if tras in (",", ":", ";", ".", "entonces", "haz", "->"):
            return True
        return self._abre_paso(q + 2)  # «si no muestra b»; pero «si no existe la carpeta x» es otro «si»

    def _cosa_de_enumeracion(self, q: int) -> bool:
        """«pan, sal y aceite», «las carpetas fotos, prueba y datos»: ahí «sal» y «prueba» son cosas, no órdenes."""
        if self._clave(q) not in _VERBOS_QUE_SON_NOMBRES or self.t[q].tipo != PALABRA:
            return False
        return q + 1 >= self.n or self._clave(q + 1) in _SIGUE_ENUMERACION

    def _orden_suelta(self, q: int) -> bool:
        """¿Lo que empieza en ``q`` (hasta la coma siguiente) se entiende, solo, como una orden?"""
        piezas = self.t[q:self._fin_de_trozo(q)]
        try:
            analisis = Parser(self.dic, self.sim, self.linea, piezas).sentencias(0, len(piezas))
        except ErrorEspanol:
            return False
        return analisis is not None and bool(analisis.lista) and analisis.lista[0].clase in ("sentencia", "bloque", "cierre")

    def primer_corte_duro(self, i: int, j: int) -> Optional[int]:
        """El primer corte entre pasos que hay en ``i..j`` (o None)."""
        for p in self.cortes_duros():
            if p >= j:
                return None
            if p >= i:
                return p
        return None

    def pasos(self, i: int, j: int) -> List[Tuple[int, int]]:
        """Los pasos que hay en ``i..j``, en orden (sin los separadores)."""
        trozos: List[Tuple[int, int]] = []
        inicio = i
        for p in self.cortes_de_arriba():
            if i <= p < j:
                trozos.append((inicio, p))
                inicio = p + 1
        trozos.append((inicio, j))
        return [(a, b) for a, b in trozos if a < b]

    def paso_de(self, pos: int) -> int:
        """En qué paso de la línea (desde 1) está la pieza ``pos``."""
        return 1 + sum(1 for p in self.cortes_de_arriba() if p < pos)

    # ------------------------------------------------------------------
    # Ayudas para las funciones de código del diccionario
    # ------------------------------------------------------------------
    def nodo(
        self,
        codigo: str,
        tipo: Optional[str] = None,
        de: Sequence[Any] = (),
        importa: Sequence[str] = (),
        **extra: Any,
    ) -> Nodo:
        """Un nodo nuevo que hereda de sus hijos (``de``) importaciones y avisos."""
        hijos = [h for h in de if isinstance(h, Nodo)]
        desconocidas: Tuple[str, ...] = ()
        avisos: Tuple[str, ...] = ()
        for h in hijos:
            desconocidas += h.desconocidas
            avisos += h.avisos
        extra.setdefault("desconocidas", desconocidas)
        extra.setdefault("avisos", avisos)
        extra.setdefault("dudoso", any(h.dudoso for h in hijos))
        if hijos:
            extra.setdefault("inicio", min(h.inicio for h in hijos))
            extra.setdefault("fin", max(h.fin for h in hijos))
        return Nodo(codigo=codigo, tipo=tipo, importa=unir_importa(hijos) | frozenset(importa), **extra)

    @staticmethod
    def envolver(nodo: Nodo) -> str:
        """El código del nodo, entre paréntesis si hace falta."""
        return nodo.codigo if nodo.atomico else "(%s)" % nodo.codigo

    def codigo(self, valor: Any) -> str:
        """El código de cualquier valor de hueco."""
        if isinstance(valor, Nodo):
            return valor.codigo
        if isinstance(valor, Destino):
            return valor.codigo
        if isinstance(valor, Parametro):
            return valor.codigo
        if isinstance(valor, (list, tuple)):
            partes = []
            for v in valor:
                if isinstance(v, tuple) and len(v) == 2:
                    partes.append("%s: %s" % (self.codigo(v[0]), self.codigo(v[1])))
                else:
                    partes.append(self.codigo(v))
            return ", ".join(partes)
        return str(valor)

    def rellenar(self, plantilla: str, valores: Dict[str, Any]) -> str:
        """Rellena una plantilla con los valores de los huecos."""
        preparados: Dict[str, Any] = {}
        for clave, valor in valores.items():
            preparados[clave] = valor if isinstance(valor, Nodo) else self.codigo(valor)
        return rellenar(plantilla, preparados)

    @staticmethod
    def entero(nodo: Optional[Nodo]) -> Optional[int]:
        """El valor si el nodo es un número entero escrito tal cual."""
        if nodo is not None and nodo.es_literal and isinstance(nodo.valor, int) and not isinstance(nodo.valor, bool):
            return nodo.valor
        return None

    def desplazar(self, nodo: Nodo, cantidad: int) -> str:
        """Código de ``nodo + cantidad``, calculado ya si es un número."""
        valor = self.entero(nodo)
        if valor is not None:
            return repr(valor + cantidad)
        if cantidad == 0:
            return nodo.codigo
        signo = "+" if cantidad > 0 else "-"
        return "%s %s %d" % (self.envolver(nodo) if not nodo.atomico else nodo.codigo, signo, abs(cantidad))

    def comparar(self, a: Nodo, operador: str, b: Nodo) -> Nodo:
        return self.nodo(
            "%s %s %s" % (self.envolver(a), operador, self.envolver(b)),
            "bool",
            [a, b],
            sujeto=a,
            comparacion=operador,
        )

    def texto_de(self, nodo: Nodo) -> str:
        """Código que convierte el valor en texto, como lo enseña ``muestra``."""
        if nodo.tipo == "str":
            return nodo.codigo
        return "_es.texto(%s)" % nodo.codigo

    @property
    def en_clase(self) -> bool:
        return self.sim.ambito == "clase"

    @property
    def en_metodo(self) -> bool:
        return self.sim.ambito == "metodo"

    def plantilla(self, i: int, j: int) -> Nodo:
        """Un texto con las variables dentro: ``hola nombre`` → ``f'hola {nombre}'``."""
        piezas: List[Tuple[bool, Any]] = []
        desconocidas: List[str] = []
        p = i
        while p < j:
            t = self.t[p]
            if p > i:
                espacio = self.linea[self.t[p - 1].fin:t.inicio]
                if espacio:
                    piezas.append((False, espacio))
            if t.tipo == TEXTO:
                interior = self._texto(t, p)
                if interior.tipo == "str" and not interior.es_literal:
                    piezas.append((True, interior))
                else:
                    piezas.append((False, t.clave))
                p += 1
                continue
            if t.tipo == SIMBOLO and t.clave == "(":
                q = self.pareja.get(p, p)
                interior_nodo = self.expresion_completa(p + 1, q) if q > p + 1 else None
                if interior_nodo is not None and not interior_nodo.desconocido:
                    piezas.append((True, interior_nodo))
                    p = q + 1
                    continue
            if t.tipo == PALABRA:
                mio = self._nud_mi(p, j)
                if mio is not None:
                    piezas.append((True, mio[0]))
                    p = mio[1]
                    continue
            if t.tipo == PALABRA and t.clave not in PALABRAS_FUNCION:
                variable = self._variable(p, j, llamar=False)
                if variable is not None:
                    nodo_var, q = variable
                    piezas.append((True, nodo_var))
                    p = q
                    continue
            if t.tipo == PALABRA and t.clave in _POSESIVOS and p + 1 < j and self.t[p + 1].tipo == PALABRA:
                # «hola mi nombre»: lo guardado en «nombre» (el «mi» no añade nada).
                suya = self._variable(p + 1, j, llamar=False)
                if suya is not None and suya[0].nombre_simple and suya[0].codigo == suya[0].nombre_simple:
                    piezas.append((True, suya[0]))
                    p = suya[1]
                    continue
            piezas.append((False, t.original))
            if t.tipo == PALABRA:
                desconocidas.append(t.original)
            p += 1
        return self._fstring(piezas, desconocidas, i, j)

    def _fstring(self, piezas: List[Tuple[bool, Any]], desconocidas: Sequence[str], inicio: int, fin: int) -> Nodo:
        # «muestra te ha salido tirada»: de una función que no pide datos, lo que devuelve.
        piezas = [(es, self.valor_de(p) if es else p) for es, p in piezas]
        expresiones = [p for es, p in piezas if es]
        if not expresiones:
            texto = "".join(p for _, p in piezas)
            return literal(
                texto,
                desconocido=bool(desconocidas),
                desconocidas=tuple(desconocidas),
                inicio=inicio,
                fin=fin,
            )
        codigos = [self.texto_de(e) for e in expresiones]
        comilla = "'" if not any("'" in c for c in codigos) else '"'
        if any(comilla in c or "\\" in c for c in codigos):
            partes = []
            for es, p in piezas:
                partes.append(self.texto_de(p) if es else repr(p))
            codigo = " + ".join(partes)
        else:
            cuerpo = []
            for es, p in piezas:
                if es:
                    c = self.texto_de(p)
                    if any(x in c for x in ":!{"):
                        c = "(%s)" % c
                    cuerpo.append("{%s}" % c)
                else:
                    cuerpo.append(_escapar_fstring(p, comilla))
            codigo = "f" + comilla + "".join(cuerpo) + comilla
        nodo = self.nodo(codigo, "str", expresiones, inicio=inicio, fin=fin)
        return nodo.con(desconocidas=tuple(desconocidas) + nodo.desconocidas)

    # ------------------------------------------------------------------
    # Expresiones
    # ------------------------------------------------------------------
    def expresion(self, pos: int, limite: int, rbp: int = 0, completa: bool = False) -> Optional[Tuple[Nodo, int]]:
        """Analiza una expresión desde ``pos`` sin pasar de ``limite``.

        Devuelve ``(nodo, posición siguiente)``. Con ``completa`` se prueban
        varias lecturas hasta encontrar una que llegue justo a ``limite``.
        """
        if pos >= limite:
            return None
        sujeto = self._sujetos[-1].codigo if self._sujetos and self._sujetos[-1] is not None else None
        clave = (pos, limite, rbp, completa, self.condicion, sujeto)
        if clave in self._memo_expr:
            return self._memo_expr[clave]
        self._memo_expr[clave] = None  # evita bucles
        primero: Optional[Tuple[Nodo, int]] = None
        mejor: Optional[Tuple[Nodo, int]] = None
        mejor_penalizacion = 0
        for izq, p in self._nuds(pos, limite):
            while p < limite:
                siguiente = self.led(izq, p, limite, rbp)
                if siguiente is None:
                    break
                izq, p = siguiente
            if primero is None:
                primero = (izq, p)
            if not completa:
                break
            if p == limite:
                # De las lecturas que ocupan todo, la que tiene menos palabras raras.
                penalizacion = len(izq.desconocidas) + (1 if izq.dudoso else 0)
                if mejor is None or penalizacion < mejor_penalizacion:
                    mejor, mejor_penalizacion = (izq, p), penalizacion
                    if penalizacion == 0:
                        break
        resultado = mejor if mejor is not None else primero
        self._memo_expr[clave] = resultado
        return resultado

    def expresion_completa(self, i: int, j: int, condicion: Optional[bool] = None) -> Optional[Nodo]:
        """La expresión que ocupa exactamente las piezas ``i..j`` (o None)."""
        if i >= j:
            return None
        antes = self.condicion
        if condicion is not None:
            self.condicion = condicion
        try:
            r = self.expresion(i, j, 0, completa=True)
        finally:
            self.condicion = antes
        if r is None or r[1] != j:
            return None
        return r[0]

    def nud(self, pos: int, limite: int) -> Optional[Tuple[Nodo, int]]:
        for r in self._nuds(pos, limite):
            return r
        return None

    def _nuds(self, pos: int, limite: int) -> Iterator[Tuple[Nodo, int]]:
        """Las lecturas posibles de lo que empieza en ``pos``, de más a menos probable."""
        t = self.t[pos]
        if t.tipo == NUMERO:
            yield self._numero(t, pos), pos + 1
            return
        if t.tipo == TEXTO:
            yield self._texto(t, pos), pos + 1
            return
        if t.tipo == SIMBOLO:
            r = self._nud_simbolo(t, pos, limite)
            if r is not None:
                yield r
            for r in self._nud_formas(t.clave, pos, limite, True):
                yield r
            for r in self._nud_formas(t.clave, pos, limite, False):
                yield r
            return
        clave = t.clave
        if clave == "cada" and self.sim.bucles and pos + 1 < limite and self.t[pos + 1].tipo == PALABRA:
            # «recorre lista y muestra cada uno» → la variable del bucle.
            real = self.sim.bucles[-1]
            encontrado = self.sim.buscar(real)
            yield nombre(real, tipo=encontrado[1] if encontrado else None, inicio=pos, fin=pos + 2), pos + 2
        variable = self._variable(pos, limite)
        propia = variable is not None and self.t[pos].clave not in PALABRAS_FUNCION and (
            variable[0].tipo in ("func", "clase") or variable[0].codigo.split("(")[0] in self.sim.propios()
        )
        if propia:
            # Lo que ha creado el usuario manda sobre el diccionario.
            yield variable  # type: ignore[misc]
        for r in self._nud_formas(clave, pos, limite, True):
            yield r
        r = self._nud_mi(pos, limite)
        if r is not None:
            yield r
        fijas = list(self._nud_formas(clave, pos, limite, False))
        if variable is not None and not propia:
            # «lista vacía» (una forma fija más larga) va antes que la variable «lista».
            for r in fijas:
                if r[1] > variable[1]:
                    yield r
            yield variable
            fijas = [r for r in fijas if r[1] <= variable[1]]
        for r in fijas:
            yield r
        if t.original in ("True", "False", "None"):
            yield literal({"True": True, "False": False, "None": None}[t.original], inicio=pos, fin=pos + 1), pos + 1
        if clave in RELLENO and pos + 1 < limite:
            for r in self._nuds(pos + 1, limite):
                yield r[0].con(inicio=pos), r[1]
        if clave in _POSESIVOS and pos + 1 < limite and t.tipo == PALABRA:
            # «muestra mi nombre», «el doble de tu edad»: es lo guardado en «nombre», en «edad».
            for r in self._nuds(pos + 1, limite):
                if r[0].nombre_simple and r[0].codigo == r[0].nombre_simple and not r[0].desconocidas:
                    yield r[0].con(inicio=pos), r[1]
        numero = leer_numero(self.t, pos, limite)
        if numero is not None:
            yield literal(numero[0], inicio=pos, fin=numero[1]), numero[1]
        if self._sujetos and self._sujetos[-1] is not None:
            r = self._led_comparacion(self._sujetos[-1], pos, limite)
            if r is not None:
                yield r
        if (
            pos + 1 < limite
            and self.t[pos + 1].tipo == SIMBOLO
            and self.t[pos + 1].clave == "("
            and self.t[pos + 1].pegado
            and not t.original.startswith("_")
            and hasattr(builtins, t.original)
        ):
            yield nombre(t.original, tipo="func", inicio=pos, fin=pos + 1), pos + 1
        if (
            clave in self.dic.palabras
            or clave in self.dic.claves_sentencia
            or clave in PALABRAS_FUNCION
            or clave in self.dic.led
            or keyword.iskeyword(t.original)
        ):
            if pos + 1 == limite:
                yield self._desconocida(pos, pos + 1), pos + 1
            elif (
                clave not in PALABRAS_FUNCION
                and not keyword.iskeyword(t.original)
                and not self._sigue_comparacion(pos)
                and self._sigue_comparacion(pos + 1)
            ):
                # «si lista está vacía» sin variable «lista»: puede ser una
                # variable que aún no existe (lo decide la comparación).
                yield self._desconocida(pos, pos + 1).con(dudoso=True), pos + 1
            elif clave in _LETRAS_QUE_UNEN and self._sigue_comparacion(pos + 1):
                # «y es mayor que 3» sin variable «y»: es la letra, que aún no existe.
                yield self._desconocida(pos, pos + 1).con(dudoso=True), pos + 1
            elif clave not in PALABRAS_FUNCION and not keyword.iskeyword(t.original) and self._de_variable(pos + 1, limite):
                # «el nombre de perro»: el dato de un objeto o diccionario,
                # aunque «nombre» también sea una palabra del diccionario.
                yield self._desconocida(pos, pos + 1), pos + 1
            return
        fin = self._absorber(pos, limite)
        yield self._desconocida(pos, fin), fin

    def _de_variable(self, p: int, limite: int) -> bool:
        """True si en ``p`` hay «de» y una variable que puede guardar datos («de perro»)."""
        if self._clave(p) not in ("de", "del"):
            return False
        q = p + 1
        while q < limite - 1 and self._clave(q) in RELLENO:
            q += 1
        variable = self._variable(q, limite, llamar=False) if q < limite and self._es_palabra(q) else None
        return variable is not None and variable[0].tipo in (None, "dict", "objeto")

    def _sigue_comparacion(self, p: int) -> bool:
        """True si en ``p`` empieza una comparación («mayor que», «está vacía»...)."""
        for variante in _variantes(self._clave(p)):
            for entrada, _ in self.dic.led.get(variante, ()):
                if entrada.precedencia == COMPARACION:
                    return True
        return False

    def _numero_escrito(self, nodo: Nodo) -> bool:
        """True si ``nodo`` es un número entero escrito tal cual con cifras («1», «2024»)."""
        return (
            nodo.es_literal
            and type(nodo.valor) is int
            and nodo.fin == nodo.inicio + 1
            and 0 <= nodo.inicio < self.n
            and self.t[nodo.inicio].tipo == NUMERO
        )

    def _numero(self, t: Token, pos: int) -> Nodo:
        if re.fullmatch(r"\d+", t.clave):
            return literal(int(t.clave), inicio=pos, fin=pos + 1)
        return literal(float(t.clave), inicio=pos, fin=pos + 1)

    def _texto(self, t: Token, pos: int) -> Nodo:
        contenido = t.clave
        if "{" in contenido and "}" in contenido:
            piezas: List[Tuple[bool, Any]] = []
            hay = False
            for parte in re.split(r"(\{[^{}]+\})", contenido):
                if not parte:
                    continue
                if parte.startswith("{") and parte.endswith("}"):
                    interior = self._sub_expresion(parte[1:-1])
                    if interior is not None and not interior.desconocido:
                        piezas.append((True, interior))
                        hay = True
                        continue
                piezas.append((False, parte))
            if hay:
                return self._fstring(piezas, (), pos, pos + 1)
        return literal(contenido, inicio=pos, fin=pos + 1)

    def _sub_expresion(self, texto: str) -> Optional[Nodo]:
        try:
            tokens = tokenizar(texto)
            sub = Parser(self.dic, self.sim, texto, tokens)
        except (ErrorLexico, ErrorEspanol):
            return None
        return sub.expresion_completa(0, len(tokens))

    def _desconocida(self, i: int, j: int) -> Nodo:
        palabras = tuple(self.t[k].original for k in range(i, j) if self.t[k].tipo == PALABRA)
        return literal(self.texto_original(i, j), desconocido=True, desconocidas=palabras, inicio=i, fin=j)

    def _absorber(self, pos: int, limite: int) -> int:
        """Hasta dónde llega un texto de palabras desconocidas (``Juan Pérez``)."""
        fin = pos + 1
        while fin < limite:
            u = self.t[fin]
            if (
                u.tipo == SIMBOLO
                and u.clave in (".", "-")
                and u.pegado
                and fin + 1 < limite
                and self.t[fin + 1].pegado
                and self.t[fin + 1].tipo in (PALABRA, NUMERO)
            ):
                fin += 2
                continue
            if u.tipo != PALABRA:
                break
            if self._palabra_conocida(fin):
                if (
                    u.clave in RELLENO
                    and fin + 1 < limite
                    and self.t[fin + 1].tipo == PALABRA
                    and not self._palabra_conocida(fin + 1)
                ):
                    fin += 2
                    continue
                break
            fin += 1
        return fin

    def _nud_simbolo(self, t: Token, pos: int, limite: int) -> Optional[Tuple[Nodo, int]]:
        c = t.clave
        if c in _ABREN:
            j = self.pareja.get(pos)
            if j is None or j >= limite:
                return None
            self._sujetos.append(None)
            try:
                if c == "(":
                    nodo = self._parentesis(pos, j)
                elif c == "[":
                    nodo = self._corchetes(pos, j)
                else:
                    nodo = self._llaves(pos, j)
            finally:
                self._sujetos.pop()
            if nodo is None:
                return None
            return nodo.con(inicio=pos, fin=j + 1), j + 1
        if c in ("-", "+"):
            r = self.expresion(pos + 1, limite, UNARIO)
            if r is None:
                return None
            operando, fin = r
            if c == "+":
                return operando, fin
            if operando.es_literal and isinstance(operando.valor, (int, float)) and not isinstance(operando.valor, bool):
                return literal(-operando.valor, inicio=pos, fin=fin), fin
            tipo = operando.tipo if operando.tipo in ("int", "float") else None
            return self.nodo("-" + self.envolver(operando), tipo, [operando], inicio=pos, fin=fin), fin
        return None

    def _parentesis(self, pos: int, j: int) -> Optional[Nodo]:
        if j == pos + 1:
            return Nodo("()", "tuple")
        partes = self._partir(pos + 1, j, {","})
        if len(partes) > 1:
            nodos = []
            for a, b in partes:
                if a >= b:
                    continue
                n = self.expresion_completa(a, b)
                if n is None:
                    return None
                nodos.append(n)
            codigo = "(%s%s)" % (", ".join(n.codigo for n in nodos), "," if len(nodos) == 1 else "")
            return self.nodo(codigo, "tuple", nodos)
        n = self.expresion_completa(pos + 1, j)
        if n is None:
            return None
        if n.atomico:
            return n.con(sujeto=None, comparacion="")
        return n.con(codigo="(%s)" % n.codigo, sujeto=None, comparacion="")

    def _corchetes(self, pos: int, j: int) -> Optional[Nodo]:
        if j == pos + 1:
            return Nodo("[]", "list")
        nodos = []
        for a, b in self._partir(pos + 1, j, {","}):
            if a >= b:
                continue
            n = self.expresion_completa(a, b)
            if n is None:
                texto = self.texto_original(pos, j + 1)
                return Nodo(texto, "list") if _es_python(texto) else None
            nodos.append(n)
        return self.nodo("[%s]" % ", ".join(n.codigo for n in nodos), "list", nodos)

    def _llaves(self, pos: int, j: int) -> Optional[Nodo]:
        if j == pos + 1:
            return Nodo("{}", "dict")
        pares: List[str] = []
        elementos: List[str] = []
        hijos: List[Nodo] = []
        for a, b in self._partir(pos + 1, j, {","}):
            if a >= b:
                continue
            dos_puntos = next((p for p in self._posiciones(a, b) if self._clave(p) == ":"), None)
            if dos_puntos is None:
                n = self.expresion_completa(a, b)
                if n is None:
                    return None
                elementos.append(n.codigo)
                hijos.append(n)
                continue
            if dos_puntos == a + 1 and self.t[a].tipo == PALABRA and self.sim.buscar(self.t[a].original) is None:
                k: Optional[Nodo] = literal(self.t[a].original)
            else:
                k = self.expresion_completa(a, dos_puntos)
            v = self.expresion_completa(dos_puntos + 1, b)
            if k is None or v is None:
                return None
            pares.append("%s: %s" % (k.codigo, v.codigo))
            hijos.extend([k, v])
        if pares and elementos:
            return None
        if pares:
            return self.nodo("{%s}" % ", ".join(pares), "dict", hijos)
        return self.nodo("{%s}" % ", ".join(elementos), "set", hijos)

    def _nud_formas(self, clave: str, pos: int, limite: int, con_huecos: bool) -> Iterator[Tuple[Nodo, int]]:
        for variante in _variantes(clave):
            for entrada, forma in self.dic.nud.get(variante, ()):
                if bool(forma.huecos) != con_huecos or not self._contexto_ok(entrada):
                    continue
                r = self._casar_expr(entrada, forma, pos, limite, None, entrada.precedencia)
                if r is not None:
                    yield r

    def _nud_mi(self, pos: int, limite: int) -> Optional[Tuple[Nodo, int]]:
        """«mi nombre» dentro de un método → ``self.nombre``."""
        if self.sim.ambito != "metodo" or pos + 1 >= limite:
            return None
        if self._clave(pos) not in ("mi", "mis", "su", "sus") or not self._es_palabra(pos + 1):
            return None
        atributo = nombre_python(self.t[pos + 1].original)
        return Nodo("self." + atributo, inicio=pos, fin=pos + 2), pos + 2

    def _variable(self, pos: int, limite: int, llamar: bool = True) -> Optional[Tuple[Nodo, int]]:
        """Una variable conocida (puede tener varias palabras: «precio total»)."""
        for k in range(min(4, limite - pos), 0, -1):
            piezas = self.t[pos:pos + k]
            # «jugador 1», «nota 2»: un nombre puede llevar un número detrás.
            if piezas[0].tipo != PALABRA or any(
                p.tipo != PALABRA and not (p.tipo == NUMERO and p.clave.isdigit()) for p in piezas[1:]
            ):
                continue
            escrito = "_".join(p.original if p.tipo == PALABRA else p.clave for p in piezas)
            if k > 2 and any(p.clave in RELLENO for p in piezas[1:-1]):
                # «pedir un número»: una función suya, dicha con su artículo.
                sin_articulos = "_".join(
                    p.original if p.tipo == PALABRA else p.clave
                    for q, p in enumerate(piezas)
                    if q == 0 or p.clave not in RELLENO
                )
                suya = self.sim.buscar(sin_articulos)
                if suya is not None and suya[1] == "func" and self.sim.buscar(escrito) is None:
                    escrito = sin_articulos
            campo = self.sim.campo(escrito)
            if campo is not None and not (pos + k < limite and self._clave(pos + k) in ("de", "del")):
                # En un método, «nombre» a secas es el nombre del objeto («mi nombre»);
                # «el nombre de otro» sigue siendo el de otro.
                return Nodo("self." + campo, inicio=pos, fin=pos + k), pos + k
            encontrado = self.sim.buscar(escrito)
            if encontrado is None:
                continue
            real, tipo = encontrado
            if pos > 0 and escrito[:1].isupper() and not real[:1].isupper() and tipo not in ("clase", "modulo"):
                # «empieza por A» con una variable «a»: en mitad de la frase,
                # una palabra con mayúscula es un nombre propio (un texto).
                continue
            fin = pos + k
            nodo = nombre(real, tipo=tipo, inicio=pos, fin=fin)
            if llamar and tipo in ("func", "clase"):
                llamada = self._llamada_telegrafica(nodo, fin, limite)
                if llamada is not None:
                    return llamada
            return nodo, fin
        return None

    def _puede_empezar_argumento(self, p: int) -> bool:
        t = self.t[p]
        if t.tipo in (NUMERO, TEXTO):
            return True
        if t.tipo == SIMBOLO:
            return t.clave in ("(", "[", "{") and not (t.clave == "(" and t.pegado)
        clave = t.clave
        if self.sim.buscar(t.original) is not None:
            return True
        if clave in self.dic.nud or clave in PALABRAS_NUMERO:
            return True
        if clave in self.dic.led or clave in PALABRAS_FUNCION or clave in SEPARADORES_SUAVES:
            return False
        if clave in self.dic.claves_sentencia or clave in self.dic.palabras:
            return False
        return True

    def _argumentos_dichos(self, fin: int, limite: int, tras: Tuple[str, ...]) -> Optional[Tuple[ListaNodos, int]]:
        """Lo que se le da a una función dicha sin paréntesis, desde ``fin``: (los datos, dónde acaban)."""
        if fin >= limite:
            return None
        t = self.t[fin]
        if t.tipo == SIMBOLO and t.clave == "(" and t.pegado:
            return None
        inicio = fin
        if self._clave(fin) in tras and fin + 1 < limite:
            inicio = fin + 1
        elif not self._puede_empezar_argumento(fin):
            return None
        return self._hueco_abierto("lista", inicio, limite, FUNCION)

    def _llamada_telegrafica(
        self, funcion: Nodo, fin: int, limite: int, tras: Tuple[str, ...] = ("con", "de")
    ) -> Optional[Tuple[Nodo, int]]:
        """«saludar Ana», «doble de 5», «Perro con Rex» (y «rex saluda a Ana», con ``tras``)."""
        r = self._argumentos_dichos(fin, limite, tras)
        if r is None:
            return None
        argumentos, fin_args = r
        return self._llamada_con(funcion, argumentos, fin_args), fin_args

    def _llamada_con(self, funcion: Nodo, argumentos: Sequence[Nodo], fin: int) -> Nodo:
        codigo = "%s(%s)" % (funcion.codigo, ", ".join(a.codigo for a in argumentos))
        tipo = "objeto" if funcion.tipo == "clase" else None
        return self.nodo(codigo, tipo, [funcion] + list(argumentos), inicio=funcion.inicio, fin=fin)

    def _led_comparacion(self, sujeto: Nodo, pos: int, limite: int) -> Optional[Tuple[Nodo, int]]:
        """«y menor que 10» usando el sujeto de la comparación anterior."""
        for clave in _variantes(self._clave(pos)):
            for entrada, forma in self.dic.led.get(clave, ()):
                if entrada.precedencia != COMPARACION or not self._contexto_ok(entrada):
                    continue
                r = self._casar_expr(entrada, forma, pos, limite, sujeto, COMPARACION)
                if r is not None:
                    return r[0].con(inicio=pos), r[1]
        return None

    def led(self, izq: Nodo, pos: int, limite: int, rbp: int) -> Optional[Tuple[Nodo, int]]:
        t = self.t[pos]
        if t.tipo == SIMBOLO and t.pegado and POSTFIJO > rbp:
            r = self._postfijo(izq, pos, limite)
            if r is not None:
                return r
        clave = self._clave(pos)
        if clave is None:
            return None
        for variante in _variantes(clave):
            for entrada, forma in self.dic.led.get(variante, ()):
                atrae = entrada.sufijo if entrada.sufijo is not None else entrada.precedencia
                if atrae <= rbp or not self._contexto_ok(entrada):
                    continue
                cola = entrada.precedencia - 1 if entrada.derecha else entrada.precedencia
                izquierda = izq
                if entrada.precedencia == COMPARACION and izq.desconocido:
                    if self.de_pregunta and entrada.area == "texto" and izq.es_literal:
                        # «¿reconocer es palíndromo?»: se pregunta por esa palabra.
                        izquierda = literal(izq.valor, inicio=izq.inicio, fin=izq.fin)
                    else:
                        izquierda = self._como_variable(izq) or izq
                r = self._casar_expr(entrada, forma, pos, limite, izquierda, cola)
                if r is not None:
                    return r
        if POSTFIJO > rbp:
            return self._metodo(izq, pos, limite)
        return None

    def como_variable(self, n: Nodo) -> Optional[Nodo]:
        """Para el diccionario: la palabra suelta que no se conoce, leída como el nombre de algo guardado."""
        return self._como_variable(n)

    def palabra_en_lista(self, elemento: Nodo, coleccion: Nodo) -> Optional[Nodo]:
        """«¿está leche en compra?»: la palabra que no es nada guardado, buscada como texto en una lista.

        Las listas de palabras se hacen así («compra vale [pan, leche]») y así
        se pregunta por ellas. No vale si la palabra nombra una clase de cosas
        («número», «elemento») o si se parece a algo guardado: entonces es más
        fácil que sea ese nombre mal escrito, y tiene que avisar.
        """
        if coleccion.tipo != "list" or coleccion.desconocido or coleccion.dudoso:
            return None
        if len(elemento.desconocidas) != 1 or elemento.fin <= elemento.inicio:
            return None
        if not ((elemento.desconocido and elemento.es_literal) or (elemento.nombre_simple and not elemento.es_literal)):
            return None
        pieza = self.t[elemento.fin - 1]  # «la leche»: delante solo puede ir el artículo
        if any(self._clave(k) not in RELLENO for k in range(elemento.inicio, elemento.fin - 1)):
            return None
        if pieza.tipo != PALABRA or pieza.clave in CLASES_DE_COSAS:
            return None
        if difflib.get_close_matches(pieza.clave, list(self.sim.nombres_variables()), 1, 0.8):
            return None
        return literal(pieza.original, inicio=elemento.inicio, fin=elemento.fin)

    def _como_variable(self, n: Nodo) -> Optional[Nodo]:
        """«si edad mayor que 18» sin «edad»: es una variable, no el texto «edad».

        Así, al ejecutarlo, el error dice que «edad» no existe (y se puede
        sugerir el nombre parecido), en vez de comparar un texto con un número.
        """
        if not n.es_literal or len(n.desconocidas) != 1 or n.fin - n.inicio != 1:
            return None
        t = self.t[n.inicio]
        if t.tipo != PALABRA or t.clave in PREGUNTAS:
            return None
        if t.clave not in _LETRAS_QUE_UNEN:  # «y es mayor que 3»: ahí «y» es la letra, aunque aún no exista
            if t.clave in PALABRAS_FUNCION or t.clave in _NO_VARIABLE:
                return None
            if (
                t.clave in VERBOS_MOSTRAR
                or t.clave in self.dic.claves_sentencia
                or t.clave in self.dic.claves_continuacion
                or t.clave in self.dic.claves_bloque
            ):
                return None  # «muestra», «pon», «si»...: son órdenes, no variables
        if t.original[:1].isupper():
            return None  # «Ana», «Madrid»: un nombre propio es un texto
        real = self.sim.nombre_nuevo(t.original)
        if not real.isidentifier() or keyword.iskeyword(real):
            return None
        return Nodo(real, nombre_simple=real, desconocidas=n.desconocidas, inicio=n.inicio, fin=n.fin)

    def _postfijo(self, izq: Nodo, pos: int, limite: int) -> Optional[Tuple[Nodo, int]]:
        """Python pegado: ``lista[0]``, ``nombre.upper()``, ``f(x)``."""
        c = self.t[pos].clave
        if c == "(":
            j = self.pareja.get(pos)
            if j is None or j >= limite:
                return None
            args = self._argumentos(pos + 1, j)
            if args is None:
                return None
            texto, nodos = args
            tipo = "objeto" if izq.tipo == "clase" else None
            return self.nodo("%s(%s)" % (self.envolver(izq), texto), tipo, [izq] + nodos, inicio=izq.inicio, fin=j + 1), j + 1
        if c == "[":
            j = self.pareja.get(pos)
            if j is None or j >= limite:
                return None
            indice = self._indice(pos + 1, j)
            if indice is None:
                return None
            texto, nodos = indice
            return self.nodo("%s[%s]" % (self.envolver(izq), texto), None, [izq] + nodos, inicio=izq.inicio, fin=j + 1), j + 1
        if c == "." and pos + 1 < limite and self.t[pos + 1].tipo == PALABRA and self.t[pos + 1].pegado:
            atributo = self.t[pos + 1].original
            if self._numero_escrito(izq) or (
                izq.tipo not in ("modulo", "objeto", "clase")
                and atributo.lower() in EXTENSIONES
                and (izq.desconocido or izq.nombre_simple)
            ):
                # «notas.txt», «1.txt», «2024.csv»: un nombre de archivo. A un número
                # escrito con cifras no se le puede pedir nada con un punto: «1.txt»
                # nunca es Python, siempre es un nombre.
                fin = pos + 2
                while (
                    fin + 1 < limite
                    and self._clave(fin) in (".", "-")
                    and self.t[fin].pegado
                    and self.t[fin + 1].pegado
                    and self.t[fin + 1].tipo in (PALABRA, NUMERO)
                ):
                    fin += 2  # «copia.tar.gz», «1.tar.gz»
                texto = self.texto_original(izq.inicio, fin)
                palabras = tuple(self.t[k].original for k in range(izq.inicio, fin) if self.t[k].tipo == PALABRA)
                return (
                    literal(texto, desconocido=True, desconocidas=palabras or (texto,), inicio=izq.inicio, fin=fin),
                    fin,
                )
            return self.nodo("%s.%s" % (self.envolver(izq), atributo), None, [izq], inicio=izq.inicio, fin=pos + 2), pos + 2
        return None

    def _argumentos(self, i: int, j: int) -> Optional[Tuple[str, List[Nodo]]]:
        if i >= j:
            return "", []
        textos: List[str] = []
        nodos: List[Nodo] = []
        for a, b in self._partir(i, j, {","}):
            if a >= b:
                continue
            if b - a >= 3 and self.t[a].tipo == PALABRA and self._clave(a + 1) == "=":
                valor = self.expresion_completa(a + 2, b)
                if valor is None:
                    return None
                textos.append("%s=%s" % (self.t[a].original, valor.codigo))
                nodos.append(valor)
                continue
            n = self.expresion_completa(a, b)
            if n is None:
                return None
            textos.append(n.codigo)
            nodos.append(n)
        return ", ".join(textos), nodos

    def _indice(self, i: int, j: int) -> Optional[Tuple[str, List[Nodo]]]:
        if i >= j:
            return None
        cortes = [p for p in self._posiciones(i, j) if self._clave(p) == ":"]
        if not cortes:
            n = self.expresion_completa(i, j)
            return (n.codigo, [n]) if n is not None else None
        limites = [i] + [c + 1 for c in cortes]
        finales = cortes + [j]
        textos: List[str] = []
        nodos: List[Nodo] = []
        for a, b in zip(limites, finales):
            if a >= b:
                textos.append("")
                continue
            n = self.expresion_completa(a, b)
            if n is None:
                return None
            textos.append(n.codigo)
            nodos.append(n)
        return ":".join(textos), nodos

    def _metodo(self, izq: Nodo, pos: int, limite: int) -> Optional[Tuple[Nodo, int]]:
        """«perro ladra» → ``perro.ladra()`` si «ladra» es un método conocido."""
        if not izq.nombre_simple or izq.tipo in ("int", "float", "str", "bool", "none", "list", "dict", "func"):
            return None
        if not self._es_palabra(pos):
            return None
        palabra = self.t[pos].original
        if normalizar(palabra) == "se" and pos + 1 < limite and self._es_palabra(pos + 1):
            # «rex se sienta», «rex se acerca al parque»: el método es «sentarse», «acercarse».
            reflexivo = self._metodo(izq, pos + 1, limite)
            if reflexivo is not None and re.search(r"\.[^\W\d]\w*se\(", reflexivo[0].codigo[len(izq.codigo):]):
                return reflexivo
            return None
        metodo = self.sim.metodos.get(normalizar(palabra))
        if metodo is None:
            objeto = self.sim.ns.get(izq.nombre_simple, None)
            if objeto is not None and callable(getattr(objeto, palabra, None)) and not palabra.startswith("_"):
                metodo = palabra
            elif objeto is not None:
                # «rex ladra» en otra línea de la consola: el verbo conjugado
                # de un método de un objeto que ya existe.
                from .diccionario.clases import metodo_del_verbo

                metodo = metodo_del_verbo(objeto, palabra, self.dic)
        if metodo is None and izq.tipo == "objeto":
            # «rex juega con luna»: «juega» es también otra orden, pero aquí
            # va detrás de un objeto que sabe jugar.
            from .diccionario.clases import metodo_que_sabe

            metodo = metodo_que_sabe(self, izq.nombre_simple, palabra)
        if metodo is None:
            return None
        # «rex saluda a Ana», «el gato persigue al ratón»: a quién se lo hace.
        llamada = self._llamada_telegrafica(
            Nodo("%s.%s" % (izq.codigo, metodo), inicio=izq.inicio), pos + 1, limite, _A_QUIEN
        )
        if llamada is not None:
            return llamada
        return self.nodo("%s.%s()" % (izq.codigo, metodo), None, [izq], inicio=izq.inicio, fin=pos + 1), pos + 1

    def _contexto_ok(self, entrada: Entrada) -> bool:
        contexto = entrada.contexto
        if contexto == "condicion" and not self.condicion:
            return False
        if contexto == "clase" and self.sim.ambito != "clase":
            return False
        if contexto == "metodo" and self.sim.ambito != "metodo":
            return False
        if contexto == "funcion" and self.sim.ambito not in ("funcion", "metodo"):
            return False
        if entrada.solo_en_clase and self.sim.ambito not in ("clase", "metodo"):
            return False
        return True

    def _casar_expr(
        self,
        entrada: Entrada,
        forma: Forma,
        pos: int,
        limite: int,
        izq: Optional[Nodo],
        rbp: int,
    ) -> Optional[Tuple[Nodo, int]]:
        valores: Dict[str, Any] = {}
        indice = 0
        inicio = pos
        if izq is not None:
            primero = forma.elementos[0]
            assert isinstance(primero, Hueco)
            valores[primero.nombre] = izq
            indice = 1
            inicio = izq.inicio
        empuja = entrada.encadena and izq is not None
        if empuja:
            self._sujetos.append(izq.sujeto if izq is not None else None)
        try:
            for fin, vals in self._casar(forma.elementos, indice, pos, limite, valores, (), "pratt", rbp):
                nodo = self._construir_expr(entrada, forma, vals, inicio, fin)
                if nodo is not None:
                    return nodo, fin
        finally:
            if empuja:
                self._sujetos.pop()
        return None

    def valor_de(self, n: Nodo) -> Nodo:
        """«muestra tirada», «tirada más 1»: de una función que no pide datos, lo que devuelve."""
        if n.tipo != "func" or not n.nombre_simple or n.codigo != n.nombre_simple:
            return n
        if not self.sim.sin_datos(n.nombre_simple):
            return n
        return self.nodo("%s()" % n.codigo, None, [n], inicio=n.inicio, fin=n.fin)

    def _construir_expr(self, entrada: Entrada, forma: Forma, vals: Dict[str, Any], inicio: int, fin: int) -> Optional[Nodo]:
        codigo = entrada.codigo
        self.actual = (inicio, fin)
        if forma.empieza_por_hueco and entrada.precedencia < UNARIO:
            # En una cuenta o una comparación lo que cuenta es lo que devuelve la función.
            vals = {k: self.valor_de(x) if isinstance(x, Nodo) else x for k, x in vals.items()}
        if self.de_pregunta and entrada.area == "texto":
            # «¿cuántas vocales tiene murciélago?»: se pregunta por esa palabra.
            vals = {
                k: literal(x.valor, inicio=x.inicio, fin=x.fin)
                if isinstance(x, Nodo) and x.desconocido and x.es_literal and isinstance(x.valor, str)
                else x
                for k, x in vals.items()
            }
        r = codigo(vals, self) if callable(codigo) else self.rellenar(codigo, vals)
        if r is None:
            return None
        hijos = _nodos_de(vals)
        if isinstance(r, Nodo):
            # Las funciones de código construyen sus nodos con «p.nodo», que ya
            # junta las palabras desconocidas de los hijos (o las quita a propósito).
            nodo = r.con(
                importa=r.importa | frozenset(entrada.importa) | unir_importa(hijos),
                inicio=inicio,
                fin=fin,
            )
            if nodo.tipo is None and entrada.tipo:
                nodo = nodo.con(tipo=entrada.tipo)
        else:
            nodo = self.nodo(r, entrada.tipo, hijos, importa=entrada.importa, inicio=inicio, fin=fin)
        if forma.empieza_por_hueco and entrada.precedencia == COMPARACION:
            izq = vals.get(forma.elementos[0].nombre)  # type: ignore[union-attr]
            if isinstance(izq, Nodo):
                if not nodo.comparacion:
                    nodo = nodo.con(sujeto=izq, comparacion=entrada.python or "?")
                if izq.desconocido and (nodo.sujeto is None or nodo.sujeto.desconocido):
                    # (Si la entrada ha sabido qué hacer con esa palabra —buscarla en una lista—, ya no es dudosa.)
                    nodo = nodo.con(dudoso=True)
        return nodo

    # ------------------------------------------------------------------
    # Casar formas
    # ------------------------------------------------------------------
    def _casar(
        self,
        elementos: Sequence[Any],
        indice: int,
        pos: int,
        limite: int,
        valores: Dict[str, Any],
        pila: Tuple[Tuple[Sequence[Any], int], ...],
        modo: str,
        rbp: int,
    ) -> Iterator[Tuple[int, Dict[str, Any]]]:
        """Encaja ``elementos[indice:]`` desde ``pos``.

        ``modo``: ``"cerrado"`` (tiene que llegar justo a ``limite``),
        ``"abierto"`` (cabecera de bloque: puede quedar algo detrás) o
        ``"pratt"`` (dentro de una expresión: el último hueco se lee con
        ``rbp``). Devuelve ``(posición final, valores)`` para cada forma
        de encajar, de la más probable a la menos.
        """
        if indice >= len(elementos):
            if pila:
                marco, resto = pila[0], pila[1:]
                yield from self._casar(marco[0], marco[1], pos, limite, valores, resto, modo, rbp)
                return
            if modo != "cerrado" or pos == limite:
                yield pos, valores
            return
        elemento = elementos[indice]
        if isinstance(elemento, Lit):
            for fin in self._casar_lit(elemento, pos, limite):
                yield from self._casar(elementos, indice + 1, fin, limite, valores, pila, modo, rbp)
            if elemento.opcional:
                yield from self._casar(elementos, indice + 1, pos, limite, valores, pila, modo, rbp)
            return
        if isinstance(elemento, Grupo):
            marco = ((elementos, indice + 1),)
            yield from self._casar(elemento.elementos, 0, pos, limite, valores, marco + pila, modo, rbp)
            yield from self._casar(elementos, indice + 1, pos, limite, valores, pila, modo, rbp)
            return
        for fin, valor in self._huecos_posibles(elemento, elementos, indice, pos, limite, pila, modo, rbp):
            nuevos = dict(valores)
            nuevos[elemento.nombre] = valor
            yield from self._casar(elementos, indice + 1, fin, limite, nuevos, pila, modo, rbp)

    def _casar_lit(self, lit: Lit, pos: int, limite: int) -> Iterator[int]:
        if pos >= limite:
            return
        inicios = [pos]
        q = pos
        while q < limite - 1 and self.t[q].tipo == PALABRA and self.t[q].clave in RELLENO:
            q += 1
            inicios.append(q)
        vistos: Set[int] = set()
        for alternativa in lit.alternativas:
            candidatos = inicios if alternativa[0] not in RELLENO else [pos]
            for inicio in candidatos:
                fin = self._casar_claves(alternativa, inicio, limite)
                if fin is not None:
                    if fin not in vistos:
                        vistos.add(fin)
                        yield fin
                    break

    def _casar_claves(self, claves: Sequence[str], pos: int, limite: int) -> Optional[int]:
        p = pos
        for clave in claves:
            if p >= limite:
                return None
            c = self._clave(p)
            if c == clave or (clave == "de" and c == "del") or (clave == "a" and c == "al"):
                p += 1
                continue
            return None
        return p

    def _siguientes(
        self, elementos: Sequence[Any], indice: int, pila: Tuple[Tuple[Sequence[Any], int], ...]
    ) -> Tuple[Set[str], bool, bool]:
        """Qué puede venir detrás de un hueco.

        Devuelve ``(claves, puede_acabar, hueco_detras)``: las palabras con
        las que puede seguir la forma, si puede acabarse ahí y si detrás va
        otro hueco directamente.
        """
        claves: Set[str] = set()
        marcos = [(elementos, indice)] + list(pila)
        for els, i in marcos:
            for elemento in els[i:]:
                if isinstance(elemento, Lit):
                    for alternativa in elemento.alternativas:
                        claves.add(alternativa[0])
                        if alternativa[0] == "de":
                            claves.add("del")
                        elif alternativa[0] == "a":
                            claves.add("al")
                    if not elemento.opcional:
                        return claves, False, False
                elif isinstance(elemento, Grupo):
                    interiores, _, _ = self._siguientes(elemento.elementos, 0, ())
                    claves |= interiores
                else:
                    return claves, False, True
        return claves, True, False

    def _articulo_antes(self, p: int, limite: int, claves: Set[str]) -> bool:
        q = p
        while q < limite and self.t[q].tipo == PALABRA and self.t[q].clave in RELLENO:
            q += 1
        return q > p and q < limite and self._clave(q) in claves

    def _huecos_posibles(
        self,
        hueco: Hueco,
        elementos: Sequence[Any],
        indice: int,
        pos: int,
        limite: int,
        pila: Tuple[Tuple[Sequence[Any], int], ...],
        modo: str,
        rbp: int,
    ) -> Iterator[Tuple[int, Any]]:
        corte = self.primer_corte_duro(pos, limite)
        if corte is not None:
            limite = corte  # lo que va detrás de la coma es otro paso: ningún hueco llega ahí
        if pos >= limite:
            return
        claves, puede_acabar, hueco_detras = self._siguientes(elementos, indice + 1, pila)
        vistos: Set[int] = set()
        if hueco_detras:
            # Si entre los dos huecos hay palabras opcionales («sea z [igual a] 2»),
            # primero se prueba a cortar donde aparecen.
            if claves:
                for p in self._posiciones(pos, limite):
                    if p != pos and self._clave(p) in claves:
                        valor = self._hueco(hueco.tipo, pos, p)
                        if valor is not None:
                            vistos.add(p)
                            yield p, valor
            r = self._hueco_abierto(hueco.tipo, pos, limite, max(rbp, FUNCION))
            if r is not None and r[1] not in vistos:
                yield r[1], r[0]
            return
        if claves:
            for p in self._posiciones(pos, limite):
                if p == pos:
                    continue
                if self._clave(p) in claves or self._articulo_antes(p, limite, claves):
                    valor = self._hueco(hueco.tipo, pos, p)
                    if valor is not None:
                        vistos.add(p)
                        yield p, valor
        if not puede_acabar:
            return
        if modo == "cerrado":
            if limite not in vistos:
                valor = self._hueco(hueco.tipo, pos, limite)
                if valor is not None:
                    yield limite, valor
        elif modo == "abierto":
            for p in self._cortes_cuerpo(pos, limite):
                if p in vistos:
                    continue
                valor = self._hueco(hueco.tipo, pos, p)
                if valor is not None:
                    yield p, valor
        elif hueco.tipo == "texto" and hueco.nombre.startswith("regla"):
            # «los números de lista mayores que 1 y menores que 5»: la regla
            # llega hasta donde haga falta (primero lo más largo) y la entrada
            # decide si la entiende.
            for p in sorted({q for q in self._posiciones(pos, limite) if q > pos} | {limite}, reverse=True):
                if p not in vistos:
                    yield p, literal(self.texto_original(pos, p), inicio=pos, fin=p)
        elif hueco.tipo == "lista" and pos < limite:
            # Primero la lista más larga; si la entrada no la quiere, con menos
            # elementos («lista con nuevo Perro con Rex y nuevo Perro con Toby»:
            # el segundo perro no es un dato del primero).
            for lista, fin in self._listas_abiertas(pos, limite, rbp):
                yield fin, lista
        else:
            r = self._hueco_abierto(hueco.tipo, pos, limite, rbp)
            if r is not None:
                yield r[1], r[0]

    def _cortes_cuerpo(self, pos: int, limite: int) -> Iterator[int]:
        """Dónde puede acabar la cabecera de un bloque escrito en una línea."""
        posiciones = [p for p in self._posiciones(pos, limite) if p > pos]
        vistos: Set[int] = set()
        for p in posiciones:
            if self._clave(p) in SEPARADORES_CUERPO:
                vistos.add(p)
                yield p
        for p in posiciones:
            if p not in vistos and self._empieza_sentencia(p):
                vistos.add(p)
                yield p
        yield limite
        for p in posiciones:
            if p not in vistos:
                yield p

    # ------------------------------------------------------------------
    # Valores de los huecos
    # ------------------------------------------------------------------
    def _hueco(self, tipo: str, i: int, j: int) -> Any:
        clave = (tipo, i, j, self.condicion)
        if clave not in self._memo_hueco:
            self._memo_hueco[clave] = None
            self._memo_hueco[clave] = self._calcular_hueco(tipo, i, j)
        return self._memo_hueco[clave]

    def _calcular_hueco(self, tipo: str, i: int, j: int) -> Any:
        if i >= j:
            return None
        if tipo == "expr":
            return self.expresion_completa(i, j)
        if tipo == "cond":
            condicion = self.expresion_completa(i, j, True)
            if condicion is not None and condicion.desconocido:
                # Un texto suelto no es una condición («si no» sin un «si» antes).
                condicion = condicion.con(dudoso=True)
            return condicion
        if tipo == "valor":
            return self._valor(i, j)
        if tipo == "lista":
            return self._lista(i, j)
        if tipo == "nombre":
            return self._nombre(i, j)
        if tipo == "funcion":
            return self._nombre(i, j) or self._nombre_de_funcion(i, j)
        if tipo == "nombres":
            return self._nombres(i, j)
        if tipo == "parametros":
            return self._parametros(i, j)
        if tipo == "destino":
            return self._destino(i, j)
        if tipo == "pares":
            return self._pares(i, j)
        if tipo == "modulo":
            return self._modulo(i, j)
        if tipo == "error":
            return self._error(i, j)
        if tipo == "clase":
            return self._clase(i, j)
        if tipo == "texto":
            return literal(self.texto_original(i, j), inicio=i, fin=j)
        if tipo == "tipo":
            return self._tipo(i, j)
        raise ValueError("Tipo de hueco desconocido: %s" % tipo)

    def _hueco_abierto(self, tipo: str, pos: int, limite: int, rbp: int) -> Optional[Tuple[Any, int]]:
        """Un hueco que no tiene una palabra fija detrás: se lee lo que se pueda."""
        if pos >= limite:
            return None
        if tipo in ("expr", "valor"):
            return self.expresion(pos, limite, rbp)
        if tipo == "cond":
            antes = self.condicion
            self.condicion = True
            try:
                return self.expresion(pos, limite, rbp)
            finally:
                self.condicion = antes
        if tipo == "lista":
            listas = self._listas_abiertas(pos, limite, rbp)
            return listas[0] if listas else None
        if tipo in ("nombre", "clase", "texto"):
            valor = self._hueco(tipo, pos, pos + 1)
            return (valor, pos + 1) if valor is not None else None
        if tipo == "nombres":
            p = pos + 1
            while p + 1 < limite and self._clave(p) in (",", "y", "e") and self._es_palabra(p + 1):
                p += 2
            valor = self._hueco("nombres", pos, p)
            return (valor, p) if valor is not None else None
        hasta = limite if tipo == "pares" else min(limite, pos + 6)
        for fin in range(hasta, pos, -1):
            valor = self._hueco(tipo, pos, fin)
            if valor is not None:
                return valor, fin
        return None

    #: Cuántas listas sin cerrar se están leyendo: mientras es más de 0, lo
    #: que se lee es un elemento de una lista («lista con nuevo Perro con Rex
    #: y nuevo Perro con Toby»), y una entrada puede no querer comerse los demás.
    en_lista = 0

    def _listas_abiertas(self, pos: int, limite: int, rbp: int) -> List[Tuple[ListaNodos, int]]:
        """Las listas que se pueden leer desde ``pos``: ``[(lista, fin)]``, de la más larga a la más corta."""
        nodos: List[Nodo] = []
        cortes: List[int] = []
        p = pos
        nivel = max(rbp, Y)
        self.en_lista += 1
        try:
            while True:
                r = self.expresion(p, limite, nivel)
                if r is None:
                    break
                nodos.append(r[0])
                p = r[1]
                cortes.append(p)
                if p + 1 < limite and self._clave(p) in (",", "y", "e"):
                    siguiente = self.expresion(p + 1, limite, nivel)
                    if siguiente is not None:
                        p += 1
                        continue
                break
        finally:
            self.en_lista -= 1
        return [(ListaNodos(nodos[:k], pos, cortes[k - 1]), cortes[k - 1]) for k in range(len(nodos), 0, -1)]

    def _valor(self, i: int, j: int) -> Nodo:
        """Un valor: una expresión, una lista («rojo, verde y azul») o un texto."""
        n = self.expresion_completa(i, j)
        if n is not None and not n.dudoso and (not n.desconocidas or not n.desconocido):
            # Una expresión con textos sueltos bien colocados vale
            # («adulto si edad mayor que 17 si no niño»).
            return n
        partes = self._partir(i, j, {",", "y", "e"})
        if len(partes) > 1 and all(a < b for a, b in partes):
            lista = self._lista(i, j)
            if lista is not None and len(lista) > 1:
                con_coma = len(self._partir(i, j, {","})) > 1
                sencillos = all(b - a == 1 for a, b in partes)
                limpios = not any(x.desconocidas or x.dudoso for x in lista)
                if limpios or (con_coma and sencillos):
                    return self.nodo(
                        "[%s]" % ", ".join(x.codigo for x in lista), "list", list(lista), inicio=i, fin=j, suelta=True
                    )
        return self.plantilla(i, j)

    def _lista(self, i: int, j: int) -> Optional[ListaNodos]:
        for separadores in ({",", "y", "e"}, {","}):
            partes = self._partir(i, j, separadores)
            if len(partes) == 1 and separadores == {","}:
                break
            nodos: List[Nodo] = []
            for a, b in partes:
                n = self.expresion_completa(a, b) if a < b else None
                if n is None:
                    break
                nodos.append(n)
            else:
                if len(nodos) > 1 and any(x.desconocidas or x.dudoso for x in nodos):
                    # «muestra el cociente y el resto de 17 entre 5»: la «y» es de
                    # una forma del diccionario, no separa dos valores.
                    entero = self.expresion_completa(i, j)
                    if entero is not None and not (entero.desconocidas or entero.dudoso or entero.desconocido):
                        return ListaNodos([entero], i, j)
                return ListaNodos(nodos, i, j)
        n = self.expresion_completa(i, j)
        if n is not None:
            return ListaNodos([n], i, j)
        return ListaNodos([self.plantilla(i, j)], i, j)

    def _nombre(self, i: int, j: int) -> Optional[str]:
        palabras: List[str] = []
        for k in range(i, j):
            t = self.t[k]
            if t.tipo == PALABRA:
                if j - i > 1 and t.clave in RELLENO:
                    continue
                palabras.append(t.original)
            elif t.tipo == NUMERO and palabras and t.clave.isdigit():
                palabras.append(t.clave)
            else:
                return None
        if not palabras or len(palabras) > 3:
            return None
        claves = [normalizar(p) for p in palabras]
        if len(palabras) > 1:
            if any(c in PALABRAS_FUNCION or c in PREGUNTAS for c in claves):
                return None
            if claves[0] in VERBOS_MOSTRAR or claves[0] in self.dic.claves_bloque:
                return None
            if any(
                c in self.dic.claves_sentencia or c in self.dic.claves_bloque or c in self.dic.claves_continuacion
                for c in claves[1:]
            ):
                return None  # «nombre muestra hola»: ahí empieza otra orden
            if claves[-1] in ("veces", "vez") and (
                self.t[j - 2].tipo == NUMERO or self.sim.buscar(self.t[j - 2].original) is not None
            ):
                return None  # «suma 1 a contador 5 veces»: ahí se dice cuántas veces, no un nombre
        crudo = "_".join(palabras)
        nombre_real = self.sim.nombre_nuevo(crudo)
        return nombre_real if nombre_real.isidentifier() else None

    def _nombre_de_funcion(self, i: int, j: int) -> Optional[str]:
        """El nombre de una función que se está creando: «mostrar agenda», «borrar todo».

        Quien le pone nombre a algo suyo puede usar palabras que en otro sitio
        son órdenes («mostrar», «media», «lista»); no las que unen unas cosas
        con otras («de», «con», «que»...), que es donde acaba el nombre.
        """
        if any(self.t[k].tipo != PALABRA for k in range(i, j)):
            return None
        # Los artículos no cuentan: «mostrar el menú» se llama «mostrar menú».
        suyas = [k for k in range(i, j) if k == i or self.t[k].clave not in RELLENO]
        if not 2 <= len(suyas) <= 3:
            return None
        claves = [self.t[k].clave for k in suyas]
        if any(c in PALABRAS_FUNCION or c in PREGUNTAS or c in _NO_EN_FUNCION for c in claves):
            return None
        if self._clave(j) != ":":
            # «función saludar muestra hola»: ahí «muestra hola» es lo que hace, no parte del nombre.
            for k in range(i + 1, j):
                if self.t[k].clave in self.dic.claves_sentencia and self._es_una_orden(k, j):
                    return None
        real = self.sim.nombre_nuevo("_".join(self.t[k].original for k in suyas))
        return real if real.isidentifier() else None

    def _es_una_orden(self, a: int, b: int) -> bool:
        """True si ``a..b`` se entiende, sin dudas, como una orden (no como un valor suelto)."""
        analisis = self.sentencia(a, b)
        if analisis is None or all(orden.clase == "expresion" for orden in analisis.lista):
            return False
        # «muestra hola»: lo que se enseña puede ser un texto con palabras sueltas.
        return analisis.penalizacion == 0 or self._clave(a) in VERBOS_MOSTRAR

    def _nombres(self, i: int, j: int) -> Optional[List[str]]:
        nombres: List[str] = []
        for a, b in self._partir(i, j, {",", "y", "e"}):
            if a >= b:
                return None
            n = self._nombre(a, b)
            if n is None:
                return None
            nombres.append(n)
        return nombres

    def _parametros(self, i: int, j: int) -> Optional[List[Parametro]]:
        parametros: List[Parametro] = []
        for a, b in self._partir(i, j, {",", "y", "e"}):
            if a >= b:
                return None
            corte = None
            for p in range(a + 1, b):
                c = self._clave(p)
                if c in ("=", "vale") or (c == "por" and self._clave(p + 1) == "defecto") or (
                    c == "igual" and self._clave(p + 1) == "a"
                ) or (
                    # «nombre que es Ana por defecto»
                    c in ("es", "sea", "sera") and self._clave(p - 1) == "que" and self._clave(b - 1) == "defecto"
                ):
                    corte = p
                    break
            if corte is None:
                # «con saludo opcional»: un dato que se puede no dar (vale None).
                opcional = b - a > 1 and self._clave(b - 1) in ("opcional", "opcionales")
                n = self._nombre(a, b - 1 if opcional else b)
                if n is None:
                    return None
                parametros.append(Parametro(n, literal(None, inicio=b - 1, fin=b)) if opcional else Parametro(n))
                continue
            # «nombre que por defecto es Ana», «nombre con valor por defecto Ana»:
            # el nombre es lo de antes de «que» o de «con valor».
            fin_nombre = corte
            if fin_nombre - 1 > a and self._clave(fin_nombre - 1) == "que":
                fin_nombre -= 1
            elif fin_nombre - 2 > a and self._clave(fin_nombre - 1) == "valor" and self._clave(fin_nombre - 2) in (
                "con", "cuyo", "de"
            ):
                fin_nombre -= 2
            elif (
                fin_nombre - 3 > a
                and self._clave(fin_nombre - 1) == "valor"
                and self._clave(fin_nombre - 2) in RELLENO
                and self._clave(fin_nombre - 3) == "con"
            ):
                fin_nombre -= 3
            n = self._nombre(a, fin_nombre)
            inicio_valor = corte + (2 if self._clave(corte) in ("por", "igual") else 1)
            while inicio_valor < b and self._clave(inicio_valor) in ("vale", "es", "sea", "sera", "valdra", "=", ":"):
                inicio_valor += 1
            fin_valor = b  # «nombre que vale Ana por defecto»: el «por defecto» del final sobra
            if fin_valor - 2 > inicio_valor and self._clave(fin_valor - 2) == "por" and self._clave(fin_valor - 1) == "defecto":
                fin_valor -= 2
            if n is None or inicio_valor >= fin_valor:
                return None
            parametros.append(Parametro(n, self._valor(inicio_valor, fin_valor)))
        return parametros

    def _pares(self, i: int, j: int) -> Optional[List[Tuple[Nodo, Nodo]]]:
        for separadores in ({",", "y", "e"}, {","}):
            pares: List[Tuple[Nodo, Nodo]] = []
            for a, b in self._partir(i, j, separadores):
                if b - a < 2:
                    break
                t = self.t[a]
                if t.tipo == PALABRA:
                    clave: Nodo = literal(t.original, inicio=a, fin=a + 1)
                elif t.tipo == TEXTO:
                    clave = self._texto(t, a)
                elif t.tipo == NUMERO:
                    clave = self._numero(t, a)
                else:
                    break
                inicio_valor = a + 1
                if self._clave(inicio_valor) in (":", "=", "es", "vale") and inicio_valor + 1 < b:
                    inicio_valor += 1
                pares.append((clave, self._valor(inicio_valor, b)))
            else:
                return pares
        return None

    def _destino(self, i: int, j: int) -> Optional[Destino]:
        while i < j - 1 and self.t[i].tipo == PALABRA and self.t[i].clave in RELLENO:
            i += 1
        # Una sola palabra no se parte: la «y» suelta de «x e y» es la letra.
        partes = self._partir(i, j, {",", "y", "e"}) if j - i > 1 else [(i, j)]
        if len(partes) > 1:
            destinos = []
            for a, b in partes:
                d = self._destino(a, b) if a < b else None
                if d is None:
                    return None
                destinos.append(d)
            nombres: Tuple[str, ...] = ()
            nuevos: Tuple[str, ...] = ()
            for d in destinos:
                nombres += d.nombres
                nuevos += d.nuevos
            return Destino(", ".join(d.codigo for d in destinos), nombres, nuevos, "tuple")
        if self.sim.ambito == "metodo" and self._clave(i) in ("mi", "mis", "su", "sus") and j > i + 1:
            atributo = self._nombre(i + 1, j)
            if atributo:
                return Destino("self." + atributo.rstrip("_") if atributo.endswith("_") else "self." + atributo)
        if self._clave(i) in ("mi", "mis", "su", "sus", "tu", "tus", "nuestro", "nuestra") and j > i + 1:
            i += 1
        escrito = self.texto_original(i, j)
        n = self.expresion_completa(i, j)
        if n is not None and n.tipo == "clase" and escrito[:1].islower() and n.codigo[:1].isupper():
            n = None  # «perro vale nuevo Perro»: un objeto nuevo, no la clase
        if n is not None and not n.desconocido and _asignable(n.codigo):
            simples = (n.nombre_simple,) if n.nombre_simple and n.codigo == n.nombre_simple else ()
            return Destino(n.codigo, simples, (), n.tipo, n.importa, escrito)
        if n is not None and not n.desconocido:
            # «la edad de persona vale 30» sin saber si «persona» es una ficha o un objeto.
            dato = _donde_guardar_un_dato(n.codigo)
            if dato is not None:
                return Destino(dato, (), (), None, n.importa, escrito)
        if j - i > 1 and (
            self._clave(i) in VERBOS_MOSTRAR
            or self._clave(i) in self.dic.claves_bloque
            or any(self._clave(k) in PREGUNTAS for k in range(i, j))
        ):
            return None
        palabras = []
        for k in range(i, j):
            t = self.t[k]
            if t.tipo == PALABRA and (
                t.clave not in PALABRAS_FUNCION
                or j - i == 1 and len(t.clave) == 1
                # «número de la suerte», «edad de tu perro» (como mucho 4 palabras)
                or (i < k < j - 1 and j - i <= 4 and t.clave in _ENLACES_NOMBRE)
            ):
                palabras.append(t.original)
            elif t.tipo == NUMERO and palabras and t.clave.isdigit():
                palabras.append(t.clave)
            else:
                return None
        if j - i > 2 and self._clave(j - 1) in ("veces", "vez") and (
            self.t[j - 2].tipo == NUMERO or self.sim.buscar(self.t[j - 2].original) is not None
        ):
            return None  # «suma 1 a contador 5 veces»: ahí se dice cuántas veces, no un nombre
        if any(normalizar(x) in _VERBOS_DE_GUARDAR for x in palabras[1:]):
            return None  # «x vale 1 y z vale 2»: son dos órdenes, no una variable «x vale 1»
        crudo = "_".join(palabras)
        # «y vale 3», «guarda 5 en y», «x e y valen 1 y 2»: cuando es todo lo que
        # se nombra, «y» (o «o», «e», «u») es la letra, no la palabra que une.
        letra = j - i == 1 and crudo.lower() in _LETRAS_QUE_UNEN
        if keyword.iskeyword(crudo) or (normalizar(crudo) in _NO_VARIABLE and not letra):
            return None
        existente = self.sim.buscar(crudo)
        if existente is None and (normalizar(crudo) in _SOLO_PREGUNTAN or crudo.lower() in ("quién", "quiénes")):
            return None  # «cuál es el mayor de 3 y 9»: es una pregunta, no una variable «cuál»
        real = self.sim.nombre_nuevo(crudo)
        if not real.isidentifier():
            return None
        if existente is not None and existente[1] not in ("clase", "modulo"):
            return Destino(real, (real,), (), existente[1], texto=escrito)
        return Destino(real, (real,), (real,), None, texto=escrito)

    def _modulo(self, i: int, j: int) -> Optional[str]:
        claves = tuple(self._clave(k) or "" for k in range(i, j))
        if claves in self.dic.modulos:
            return self.dic.modulos[claves]
        texto = self.texto_original(i, j)
        if len(texto) > 2 and texto[0] == texto[-1] and texto[0] in "\"'":
            if not texto[1:-1].strip().lower().endswith(modulos_es.EXTENSION):
                return None  # «carga "datos.json"»: eso es leer un archivo de datos
            texto = texto[1:-1].strip()  # «usa el archivo "utilidades.es"»
        if texto.lower().endswith(modulos_es.EXTENSION) and len(texto) > len(modulos_es.EXTENSION):
            # «usa el archivo mis funciones.es»: otro programa en español (se usa por su nombre).
            nombre = modulos_es.nombre_de_modulo(texto)
            return modulos_es.Archivo(nombre) if nombre else None
        if texto and all(parte.isidentifier() and not keyword.iskeyword(parte) for parte in texto.split(".")):
            return texto
        return None

    def _error(self, i: int, j: int) -> Optional[str]:
        partes = self._partir(i, j, {"o", ","})
        if len(partes) > 1:
            errores = [self._error(a, b) for a, b in partes if a < b]
            if errores and all(errores):
                return "(%s)" % ", ".join(e for e in errores if e)
            return None
        k = i
        while k < j - 1 and self._clave(k) in RELLENO:
            k += 1
        claves = tuple(self._clave(x) or "" for x in range(k, j))
        if claves in self.dic.errores:
            return self.dic.errores[claves]
        # «error de valor o de tipo»: el segundo se dice sin repetir «error».
        if claves[:1] in (("de",), ("del",)) and ("error",) + claves in self.dic.errores:
            return self.dic.errores[("error",) + claves]
        if j - k == 1 and self.t[k].tipo == PALABRA:
            original = self.t[k].original
            objeto = getattr(builtins, original, None)
            if isinstance(objeto, type) and issubclass(objeto, BaseException):
                return original
            clase = self.sim.buscar_clase(original)
            if clase:
                return clase
        return None

    def _tipo(self, i: int, j: int) -> Optional[str]:
        """Un tipo de dato: «número» → ``(int, float)``, «lista» → ``list``."""
        k = i
        while k < j - 1 and self._clave(k) in RELLENO:
            k += 1
        claves = tuple(self._clave(x) or "" for x in range(k, j))
        if claves in self.dic.tipos:
            return self.dic.tipos[claves]
        if j - k == 1 and self._es_palabra(k):
            clase = self.sim.buscar_clase(self.t[k].original)
            if clase:
                return clase
        return None

    def _clase(self, i: int, j: int) -> Optional[str]:
        if j - i > 3 or any(self.t[k].tipo != PALABRA for k in range(i, j)):
            return None
        palabras = [self.t[k].original for k in range(i, j) if not (j - i > 1 and self.t[k].clave in RELLENO)]
        if not palabras:
            return None
        existente = self.sim.buscar_clase("_".join(palabras))
        if existente:
            return existente
        partes = [nombre_python(p).rstrip("_") for p in palabras]
        # «SinSaldo»: se respetan las mayúsculas de dentro que escribió la persona.
        partes = [
            "".join(c.upper() if o.isupper() else c for o, c in zip(o_, p)) if len(o_) == len(p) else p
            for o_, p in zip(palabras, partes)
        ]
        resultado = "".join(p[:1].upper() + p[1:] for p in partes)
        return resultado if resultado.isidentifier() and not keyword.iskeyword(resultado) else None

    # ------------------------------------------------------------------
    # Sentencias
    # ------------------------------------------------------------------
    def _recortar(self, a: int, b: int) -> Tuple[int, int, bool]:
        pregunta = False
        while a < b and self._clave(a) in ("¿", "¡"):
            a += 1
        while b > a and self._clave(b - 1) in ("?", "!", ".", ",", "...", ";"):
            signo = self._clave(b - 1)
            apertura = {"?": "¿", "!": "¡"}.get(signo or "")
            if apertura and any(self._clave(k) == apertura for k in range(a, b - 1)):
                break  # «muestra ¡acertaste!»: los signos son parte del texto
            if signo == "?":
                pregunta = True
            b -= 1
        cambiado = True
        while cambiado and a < b:
            cambiado = False
            for largo in CONECTORES_LARGOS:
                fin = self._casar_claves(largo, a, b)
                if fin is not None and fin < b and self._empieza_sentencia(fin):
                    a = fin
                    cambiado = True
                    break
            if (
                not cambiado
                and self._clave(a) in CONECTORES
                and a + 1 < b
                and self._empieza_sentencia(a + 1)
                and not self._letra_con_valor(a)
            ):
                a += 1
                cambiado = True
            if not cambiado and self._clave(a) in (",", ";", ".") and a + 1 < b and not self.t[a + 1].pegado:
                a += 1  # «. muestra hola», pero no «.5»
                cambiado = True
        return a, b, pregunta

    def _letra_con_valor(self, a: int) -> bool:
        """True si en ``a`` está la letra «y» (o «e») y se le da un valor: «y es 3», «e = 2»."""
        return self._clave(a) in ("y", "e") and self._clave(a + 1) in ("es", "son", "=", "sera", "seran", "vale", "valen")

    def sentencias(self, inicio: int, fin: int) -> Optional[Analisis]:
        """Todas las órdenes que hay entre ``inicio`` y ``fin`` (o None si no se entiende)."""
        clave = (inicio, fin)
        if clave in self._memo_sentencias:
            return self._memo_sentencias[clave]
        self._memo_sentencias[clave] = None
        a, b, pregunta = self._recortar(inicio, fin)
        if a >= b:
            resultado: Optional[Analisis] = Analisis([])
        else:
            resultado = self._sentencias(a, b, pregunta)
        self._memo_sentencias[clave] = resultado
        return resultado

    def _sentencias(self, a: int, b: int, pregunta: bool) -> Optional[Analisis]:
        unica = self.sentencia(a, b, pregunta)
        if unica is not None and unica.penalizacion == 0:
            return unica
        mejor = unica
        for p, q in self._cortes_suaves(a, b):
            izq_a, izq_b, izq_pregunta = self._recortar(a, p)
            if izq_a >= izq_b:
                continue
            izquierda = self.sentencia(izq_a, izq_b, izq_pregunta)
            if izquierda is None:
                continue
            derecha = self._tras(izquierda).sentencias(q, b)
            if derecha is None or not derecha.lista:
                continue
            candidato = izquierda + derecha
            if mejor is None or candidato.penalizacion < mejor.penalizacion:
                mejor = candidato
            if candidato.penalizacion == 0:
                break
        return mejor

    def _tras(self, izquierda: Analisis) -> "Parser":
        """El analizador para lo que viene después de ``izquierda``.

        En «a vale 2, muestra a por 3» la segunda orden ya tiene que saber
        que «a» es una variable: si la primera crea nombres nuevos, el resto
        se lee con ellos (en un analizador aparte, para no mezclar memorias).
        """
        nuevos = tuple(
            (nombre, tipo) for s in izquierda.lista for nombre, tipo in s.define if self._es_nuevo(nombre, tipo)
        )
        # «crea la carpeta fotos, entra en ella»: lo que nombra la primera es el «ella» de la segunda.
        rutas = dict(self.sim.rutas)
        for s in izquierda.lista:
            rutas.update(s.nombra)
        nombra = tuple(sorted((clase, codigo) for clase, codigo in rutas.items() if self.sim.rutas.get(clase) != codigo))
        if not nuevos and not nombra:
            return self
        clave = (nuevos, nombra)
        sub = self._analizadores_tras.get(clave)
        if sub is None:
            sim = self.sim.copia()
            sim.del_modulo = dict(sim.del_modulo)  # que una lectura descartada no deje rastro
            for nombre, tipo in nuevos:
                sim.definir(nombre, tipo)
            sim.rutas.update(nombra)
            sub = Parser(self.dic, sim, self.linea, self.t, tuple(self.continuables))
            sub.condicion = self.condicion
            self._analizadores_tras[clave] = sub
        return sub

    def _empieza_cierre(self, p: int) -> bool:
        """¿Empieza en ``p`` un «fin» (o «termina», «ya está»...)?"""
        return any(
            entrada.clase == "cierre" for clave in _variantes(self._clave(p)) for entrada, _ in self.dic.sentencias.get(clave, ())
        )

    def _es_nuevo(self, nombre: str, tipo: Optional[str]) -> bool:
        encontrado = self.sim.buscar(nombre)
        return encontrado is None or (tipo is not None and encontrado[1] != tipo)

    def _cortes_suaves(self, a: int, b: int) -> Iterator[Tuple[int, int]]:
        for p in self._posiciones(a, b):
            if p == a or self._clave(p) not in SEPARADORES_SUAVES:
                continue
            if self._clave(p) == "." and p + 1 < self.n and self.t[p + 1].pegado:
                continue  # «notas.txt»: no es un punto de final de frase
            q = p + 1
            while q < b and self._clave(q) in CONECTORES and not self._empieza_sentencia(q):
                q += 1
            if q < b and self._clave(p) in (",", ";") and self._cosa_de_enumeracion(q):
                continue  # «lista con pan, sal y aceite»
            if q < b and self._empieza_sentencia(q):
                yield p, q
            elif q < b and self._clave(p) in (".", ";") and self._empieza_cierre(q):
                yield p, q  # «muestra hola. fin»

    def sentencia(self, a: int, b: int, pregunta: bool = False) -> Optional[Analisis]:
        """La mejor forma de entender ``a..b`` como UNA orden (o None).

        Si es una pregunta («¿x vale 5?»), lo que calcula no se enseña: se
        contesta (y preguntar nunca guarda nada).
        """
        analisis = self._una_sentencia(a, b, pregunta)
        if pregunta and analisis is not None and any(s.clase == "expresion" for s in analisis.lista):
            analisis = Analisis(
                [replace(s, pregunta=True) if s.clase == "expresion" else s for s in analisis.lista]
            )
        return analisis

    def _una_sentencia(self, a: int, b: int, pregunta: bool) -> Optional[Analisis]:
        if self.primer_corte_duro(a, b) is None:
            return self._una_sentencia_sin_cortes(a, b, pregunta)
        # Hay varios pasos: como UNA orden solo vale un bloque que los lleva
        # dentro («si x es 5, muestra a, muestra b»), nunca una orden que se
        # trague el paso siguiente como si fuera un texto.
        analisis = self._una_sentencia_sin_cortes(a, b, pregunta)
        if analisis is None or not analisis.lista:
            return None
        primera = analisis.lista[0]
        if primera.clase in ("bloque", "continuacion") and primera.cuerpo:
            return analisis
        return None

    def _una_sentencia_sin_cortes(self, a: int, b: int, pregunta: bool) -> Optional[Analisis]:
        candidatos: List[Tuple[Tuple[int, int, int, int], Analisis]] = []

        def anadir(analisis: Analisis, especificidad: int) -> None:
            # A igualdad, mejor seguir el bloque de antes («si no ...» tras un «si»).
            sigue = 0 if analisis.lista and analisis.lista[0].clase == "continuacion" else 1
            candidatos.append(((analisis.penalizacion, sigue, -especificidad, len(candidatos)), analisis))

        preguntado: Optional[Analisis] = None
        if pregunta:
            # Como en un «si...»: «¿x vale 5?» compara. Pero «¿qué hora es?» no es
            # de sí o no: se lee como siempre (la hora entera, no su número).
            preguntado = self._sentencia_expresion(a, b, True)
            if preguntado is not None and preguntado.penalizacion == 0 and preguntado.lista[0].tipo == "bool":
                return preguntado
        propia = self._orden_propia(a, b)
        if propia is not None:
            return propia
        formas_inicio: List[Tuple[Entrada, Forma]] = []
        for variante in _variantes(self._clave(a)):
            formas_inicio.extend(self.dic.sentencias.get(variante, ()))
        for entrada, forma in formas_inicio:
            if not self._contexto_ok(entrada):
                continue
            if entrada.clase == "continuacion" and not (set(entrada.continua) & self.continuables):
                continue
            for vistas, analisis in enumerate(self._con_forma(entrada, forma, a, b)):
                if analisis.penalizacion == 0:
                    return analisis
                anadir(analisis, forma.obligatorias)
                if vistas >= _LECTURAS_POR_FORMA - 1:
                    break
        # «¿x vale 5?», «¿hola es palíndromo?»: quien pregunta no guarda ni cambia nada.
        for entrada, forma in () if pregunta else self.dic.sentencias_hueco:
            if not self._contexto_ok(entrada):
                continue
            if not any(self._clave(k) in forma.tras_hueco for k in range(a + 1, b)):
                continue
            for vistas, analisis in enumerate(self._con_forma(entrada, forma, a, b)):
                anadir(analisis, forma.obligatorias)
                if analisis.penalizacion == 0 or vistas >= _LECTURAS_POR_FORMA - 1:
                    break
        expresion = self._sentencia_expresion(a, b)
        if expresion is not None:
            anadir(expresion, 0)
        elif preguntado is not None:
            anadir(preguntado, 0)  # «¿edad vale 5?» sin «edad»: al contestar se verá que no existe
        mejor = min(candidatos, key=lambda c: c[0])[1] if candidatos else None
        if mejor is None or mejor.penalizacion:
            # Solo si así se entiende mejor que de las maneras de siempre.
            repetida = self._varias_veces(a, b)
            if repetida is not None and (mejor is None or repetida.penalizacion < mejor.penalizacion):
                return repetida
            # «avisa a Ana»: «avisa» ya es una palabra de otras órdenes, pero así
            # no se entiende, y la persona tiene una función «avisar».
            propia = self._orden_propia(a, b, aunque_sea_otra=True)
            if propia is not None and (mejor is None or propia.penalizacion < mejor.penalizacion):
                return propia
        return mejor

    def _orden_propia(self, a: int, b: int, aunque_sea_otra: bool = False) -> Optional[Analisis]:
        """Una función de la persona dicha como una orden: «mostrar agenda», «borra todo», «saluda a Ana».

        - Con su nombre de varias palabras, aunque empiece como otra orden
          («mostrar agenda»): si ella le puso ese nombre, decirlo es usarla.
        - Con su verbo conjugado («borra todo» para «borrar todo», «saluda»
          para «saludar»), si lo que sigue no es una variable que ya existe
          («muestra menú» enseña el menú, si hay un menú).
        """
        for fin, k, real, exacta in self._funciones_dichas(a, b, aunque_sea_otra):
            if exacta and k == 1 and self._clave(fin) not in ("a", "al"):
                return None  # «saludar Ana», «doble de 5»: lo de siempre
            orden = self._llamada_a(real, a, fin, b)
            if orden is not None:
                return orden
        return None

    def _funciones_propias(self) -> Tuple[str, ...]:
        """Las funciones que ha creado la persona (se miran una vez por línea)."""
        if self._propias is None:
            from .diccionario.clases import verbos_de

            self._propias = tuple(self.sim.funciones())
            self._verbos_propios = verbos_de(self._propias)
        return self._propias

    def _funciones_dichas(
        self, a: int, b: int, aunque_sea_otra: bool = False
    ) -> Iterator[Tuple[int, int, str, bool]]:
        """Las funciones de la persona que pueden estar dichas en ``a``.

        Da (dónde acaba el nombre, cuántas palabras tiene, cuál es, ¿dicha con
        su nombre exacto?), primero los nombres más largos. Los artículos no
        cuentan: «mostrar el menú» es «mostrar menú». Un verbo suelto que ya
        es palabra de otras órdenes («avisa») solo vale con ``aunque_sea_otra``.
        """
        propias = self._funciones_propias()
        if not propias:
            return
        from .diccionario.clases import funcion_del_verbo

        palabras: List[str] = []
        finales: List[int] = []
        q = a
        while q < b and len(palabras) < 3 and self.t[q].tipo == PALABRA:
            if not (palabras and self.t[q].clave in RELLENO):
                palabras.append(self.t[q].original)
                finales.append(q + 1)
            q += 1
        for k in range(len(palabras), 0, -1):
            dichas = palabras[:k]
            encontrado = self.sim.buscar("_".join(dichas))
            if encontrado is not None:
                if encontrado[1] == "func" and encontrado[0] in propias:
                    yield finales[k - 1], k, encontrado[0], True
                continue
            if any(self.sim.buscar(palabra) is not None for palabra in dichas[1:]):
                continue  # «muestra menú», si hay un menú, enseña el menú
            propia = funcion_del_verbo(self, dichas, self._verbos_propios, aunque_sea_otra)
            if propia is not None:
                yield finales[k - 1], k, propia, False

    def _empieza_orden_propia(self, p: int) -> bool:
        """¿Empieza en ``p`` una función de la persona dicha como una orden («saluda», «borrar todo»)?"""
        if p not in self._memo_propias:
            self._memo_propias[p] = next(self._funciones_dichas(p, self.n, True), None) is not None
        return self._memo_propias[p]

    def _varias_veces(self, a: int, b: int) -> Optional[Analisis]:
        """«saluda 3 veces», «rex ladra 2 veces», «suma 1 a contador 5 veces»: la orden, repetida."""
        if b - a < 3 or self._clave(b - 1) not in ("veces", "vez"):
            return None
        for i in range(b - 2, max(a, b - 6), -1):
            n = self.expresion_completa(i, b - 1)
            if n is None or n.desconocido or n.dudoso or n.tipo in ("str", "list", "dict", "set", "tuple", "bool", "func"):
                continue
            if n.es_literal and self.entero(n) is None:
                continue
            orden = self.sentencia(a, i)
            if orden is None or not orden.lista:
                continue
            if any(
                x.dudoso
                or x.clase not in ("sentencia", "expresion")
                # «2 más 2 3 veces»: eso no es una orden
                or (x.clase == "expresion" and (x.tipo == "bool" or not x.codigo.rstrip().endswith(")")))
                for x in orden.lista
            ):
                continue
            # Si ya hay una «vuelta» (dentro de «repite 3 veces»), no se toca.
            variable = "vuelta" if self.sim.buscar("vuelta") is None else "_"
            cabecera = Sentencia(
                codigo="for %s in range(1, %s):" % (variable, self.desplazar(n, 1)),
                clase="bloque",
                bloque="para",
                define=[(variable, "int")] if variable != "_" else [],
                asigna=[variable] if variable != "_" else [],
                bucle=variable if variable != "_" else "",
                importa=n.importa,
                avisos=n.avisos,
                cuerpo=list(orden.lista),
                inicio=a,
                fin=b,
            )
            return Analisis([cabecera])
        return None

    def _llamada_a(self, real: str, a: int, fin: int, b: int) -> Optional[Analisis]:
        """La orden que pone en marcha la función ``real``, dicha en ``a..fin``, con lo que se le da hasta ``b``."""
        funcion = nombre(real, tipo="func", inicio=a, fin=fin)
        llamadas: List[Nodo] = []
        if fin >= b:
            llamadas = [self.nodo(real + "()", None, [funcion], inicio=a, fin=fin)]
        else:
            dichos = self._argumentos_dichos(fin, b, _A_QUIEN)
            if dichos is not None and dichos[1] == b:
                argumentos = list(dichos[0])
                admite = self.sim.cuantos_datos(real)
                if admite is None or len(argumentos) <= admite:
                    llamadas = [self._llamada_con(funcion, argumentos, b)]
                elif admite == 1 and not any(self._empieza_sentencia(x.inicio) for x in argumentos[1:]):
                    # «saluda a Ana y Luis»: solo pide un dato, así que a cada uno, lo suyo.
                    llamadas = [self._llamada_con(funcion, [x], x.fin) for x in argumentos]
                else:
                    return None  # «saluda a Ana y despídete»: lo segundo es otra orden
            elif self._clave(fin) in ("a", "al"):
                # «saluda a Ana y a Luis»: a cada uno, lo suyo.
                partes = self._partir(fin, b, {",", "y", "e"})
                if len(partes) > 1 and all(self._clave(i) in ("a", "al") and i + 1 < j for i, j in partes):
                    for i, j in partes:
                        llamada = self._llamada_telegrafica(funcion, i, j, _A_QUIEN)
                        if llamada is None or llamada[1] != j:
                            return None
                        llamadas.append(llamada[0])
        if not llamadas or any(n.desconocido or n.dudoso for n in llamadas):
            return None
        return Analisis(
            [
                Sentencia(
                    codigo=n.codigo,
                    clase="expresion",
                    importa=n.importa,
                    avisos=n.avisos,
                    desconocidas=n.desconocidas,
                    tipo=n.tipo,
                    inicio=a,
                    fin=b,
                )
                for n in llamadas
            ]
        )

    def _sentencia_expresion(self, a: int, b: int, condicion: bool = False) -> Optional[Analisis]:
        n = self.expresion_completa(a, b, condicion)
        if n is None or n.desconocido:
            return None
        codigo = n.codigo
        if n.tipo == "func" and n.nombre_simple:
            codigo += "()"
        sentencia = Sentencia(
            codigo=codigo,
            clase="expresion",
            importa=n.importa,
            avisos=n.avisos,
            desconocidas=n.desconocidas,
            dudoso=n.dudoso,
            tipo=n.tipo,
            inicio=a,
            fin=b,
        )
        return Analisis([sentencia])

    def _con_forma(self, entrada: Entrada, forma: Forma, a: int, b: int) -> Iterator[Analisis]:
        if entrada.clase in ("sentencia", "cierre"):
            for _, vals in self._casar(forma.elementos, 0, a, b, {}, (), "cerrado", 0):
                s = self._construir_sentencia(entrada, forma, vals, a, b)
                if s is not None:
                    yield Analisis([s])
            return
        for fin_cabecera, vals in self._casar(forma.elementos, 0, a, b, {}, (), "abierto", 0):
            cabecera = self._construir_sentencia(entrada, forma, vals, a, fin_cabecera)
            if cabecera is None:
                continue
            q = fin_cabecera
            if q < b and self._clave(q) in SEPARADORES_CUERPO:
                q += 1
            if q >= b:
                yield Analisis([cabecera])
                continue
            entre = self._entre_parentesis(cabecera, q, b)
            if entre is not None:
                yield entre
                continue
            r = self._cuerpo_en_linea(cabecera, q, b)
            if r is None:
                continue
            cuerpo, siguientes = r
            # «si x es mayor que 0 y x es par», «función sumar con a, b y c»: tras «y»,
            # «o» o una coma, un valor suelto (que no llama a nada) sigue siendo parte
            # de la cabecera, no lo que hay que hacer.
            if self._clave(fin_cabecera) in ("y", "e", "o", "u", ",") and all(
                s.clase == "expresion" and (s.tipo == "bool" or not s.codigo.rstrip().endswith(")"))
                for s in cuerpo.lista
            ):
                continue
            cabecera.cuerpo = cuerpo.lista
            yield Analisis([cabecera]) + siguientes

    def _entre_parentesis(self, cabecera: Sentencia, q: int, b: int) -> Optional[Analisis]:
        """«bucle (A, B, parar si C)»: lo de dentro del paréntesis es lo que hace el bloque.

        Detrás del paréntesis puede ir «hasta que C» (se repite hasta que se
        cumpla), «N veces» (si el bloque es un «bucle» sin más) y, tras una
        coma o un «luego», lo que viene después del bloque, ya fuera de él.
        """
        if self._clave(q) != "(":
            return None
        cierre = self.pareja.get(q)
        if cierre is None or cierre <= q + 1 or cierre >= b:
            return None
        dentro = Parser(self.dic, self.simbolos_dentro(cabecera), self.linea, self.t)
        cuerpo = dentro.sentencias(q + 1, cierre)
        if cuerpo is None or not cuerpo.lista or any(s.clase == "cierre" for s in cuerpo.lista):
            return None
        lista = list(cuerpo.lista)
        k = cierre + 1
        # Lo que va justo detrás del paréntesis llega hasta la coma (o el «y luego») de después.
        fin_cola = b
        for p in self._posiciones(k, b):
            if self._separa_aqui(p) or (
                self._clave(p) in ("y", "e") and p + 1 < b and self._abre_paso(self._tras_enlaces(p + 1))
            ):
                fin_cola = p
                break
        if k < fin_cola and self._clave(k) == "hasta":
            # «repite (A, B) hasta que C»: después de cada vuelta, si se cumple C, se sale.
            desde = k + 2 if self._clave(k + 1) == "que" else k + 1
            condicion = dentro._hueco("cond", desde, fin_cola)
            if condicion is None or condicion.desconocido or condicion.dudoso:
                return None
            lista.append(
                Sentencia(
                    codigo="if %s:\n    break" % condicion.codigo,
                    importa=condicion.importa,
                    avisos=condicion.avisos,
                    desconocidas=condicion.desconocidas,
                    inicio=k,
                    fin=fin_cola,
                )
            )
        elif k < fin_cola and self._clave(fin_cola - 1) in ("veces", "vez") and cabecera.codigo == "while True:":
            # «bucle (A, B) 3 veces»
            veces = self._hueco("expr", k, fin_cola - 1)
            if veces is None or veces.desconocido or veces.tipo not in (None, "int"):
                return None
            variable = "vuelta" if self.sim.buscar("vuelta") is None else "_"
            cabecera = replace(
                cabecera,
                codigo="for %s in range(1, %s):" % (variable, self.desplazar(veces, 1)),
                bloque="para",
                define=[(variable, "int")] if variable != "_" else [],
                asigna=[variable] if variable != "_" else [],
                bucle=variable if variable != "_" else "",
                importa=cabecera.importa | veces.importa,
            )
        elif k < fin_cola:
            return None  # detrás del paréntesis hay algo que no es del bloque ni otro paso
        cabecera = replace(cabecera, cuerpo=lista, fin=fin_cola)
        if fin_cola >= b:
            return Analisis([cabecera])
        siguiente = self._tras_enlaces(fin_cola + 1)
        if siguiente >= b:
            return Analisis([cabecera])  # «bucle (A, B).»
        resto = self._tras(Analisis([cabecera])).sentencias(siguiente, b)
        if resto is None or not resto.lista:
            return None
        return Analisis([cabecera]) + resto

    def simbolos_dentro(self, cabecera: Sentencia) -> Simbolos:
        """Las variables que se ven dentro del bloque que abre ``cabecera``."""
        if cabecera.ambito:
            sim = self.sim.entrar(cabecera.ambito, cabecera.nombre if cabecera.ambito == "clase" else None)
        else:
            sim = self.sim.copia()
        for nombre_def, tipo in list(cabecera.define) + list(cabecera.define_dentro):
            sim.definir(nombre_def, tipo)
        if cabecera.bucle:
            sim.bucles = sim.bucles + [cabecera.bucle]
        return sim

    def _cuerpo_en_linea(self, cabecera: Sentencia, q: int, b: int) -> Optional[Tuple[Analisis, Analisis]]:
        dentro = Parser(self.dic, self.simbolos_dentro(cabecera), self.linea, self.t)
        fuera_sim = self.sim.copia()
        for nombre_def, tipo in cabecera.define:
            fuera_sim.definir(nombre_def, tipo)
        fuera = Parser(self.dic, fuera_sim, self.linea, self.t, continuables=(cabecera.bloque,))
        for p in self._posiciones(q, b):
            if p == q or self._clave(p) not in self.dic.claves_continuacion:
                continue
            cuerpo = dentro.sentencias(q, p)
            if cuerpo is None or not cuerpo.lista or any(s.clase == "cierre" for s in cuerpo.lista):
                continue
            resto = fuera.sentencias(p, b)
            if resto is None or not resto.lista:
                continue
            # «si x es 5 muestra a y si x es 6 muestra b»: el segundo «si» va al lado
            # del primero, no dentro (igual que en un programa de varias líneas).
            hermano = (
                cabecera.bloque in ("si", "osi")
                and self._clave(p) in ("y", "pero")
                and self._clave(p + 1) == "si"
                and resto.lista[0].clase == "bloque"
                and resto.lista[0].bloque == "si"
            )
            if resto.lista[0].clase != "continuacion" and not hermano:
                continue
            return cuerpo, resto
        cuerpo = dentro.sentencias(q, b)
        if cuerpo is None or not cuerpo.lista:
            return None
        for k, s in enumerate(cuerpo.lista):
            if s.clase != "cierre":
                continue
            # «repite 3 veces: muestra hola. fin. muestra adiós»: el «fin» cierra
            # el bloque y lo que viene después ya va fuera de él.
            if k == 0:
                return None
            resto = fuera.sentencias(s.fin, b) if s.fin < b else Analisis([])
            if resto is None:
                return None
            return Analisis(cuerpo.lista[:k]), resto
        return cuerpo, Analisis([])

    def _construir_sentencia(
        self, entrada: Entrada, forma: Forma, vals: Dict[str, Any], a: int, b: int
    ) -> Optional[Sentencia]:
        codigo = entrada.codigo
        self.actual = (a, b)
        r = codigo(vals, self) if callable(codigo) else self.rellenar(codigo, vals)
        if r is None:
            return None
        hijos = _nodos_de(vals)
        importa = frozenset(entrada.importa) | unir_importa(hijos)
        if isinstance(r, Nodo):
            importa |= r.importa
            r = Resultado(r.codigo, avisos=r.avisos)
        elif isinstance(r, str):
            r = Resultado(r)
            for hueco in forma.huecos:
                valor = vals.get(hueco.nombre)
                if isinstance(valor, Destino):
                    r.asigna.extend(valor.nombres)
                    r.define.extend((n, None) for n in valor.nuevos)
                elif hueco.tipo == "nombres" and isinstance(valor, list):
                    r.asigna.extend(valor)
                    r.define.extend((n, None) for n in valor)
        importa |= frozenset(r.importa)
        for valor in vals.values():
            if isinstance(valor, Destino):
                importa |= valor.importa
        desconocidas: Tuple[str, ...] = ()
        avisos: Tuple[str, ...] = tuple(r.avisos)
        for h in hijos:
            desconocidas += h.desconocidas
            avisos += h.avisos
        return Sentencia(
            codigo=r.codigo,
            clase=entrada.clase,
            bloque=entrada.bloque,
            continua=entrada.continua,
            define=list(r.define),
            define_dentro=list(r.define_dentro),
            asigna=list(r.asigna),
            ambito=r.ambito,
            nombre=r.nombre,
            lineas_dentro=list(getattr(r, "lineas_dentro", [])),
            bucle=getattr(r, "bucle", ""),
            importa=importa,
            avisos=avisos,
            desconocidas=desconocidas,
            dudoso=any(h.dudoso for h in hijos),
            especificidad=forma.obligatorias,
            entrada=entrada,
            inicio=a,
            fin=b,
            nombra=tuple(getattr(r, "nombra", ())),
        )
