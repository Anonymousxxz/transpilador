"""Para ir más lejos: «según... caso...», decoradores, propiedades, tareas que
esperan sin parar el programa, enumeraciones y patrones de texto.

Es lo que usan los programas grandes. Se dice con las mismas reglas que el
resto: cada frase se convierte en su Python.
"""

from __future__ import annotations

import ast
import re
from typing import Any, Callable, Dict, List, Optional

from ...normalizar import normalizar
from ..errores import ErrorEspanol
from ..lexico import TEXTO, ErrorLexico, tokenizar
from ..nodos import Nodo, Resultado, literal
from . import COMPARACION, Entrada
from .clases import _nombre_de_clase_valido
from .sentencias import _funcion, _global

CATEGORIA = "Para ir más lejos"

Valores = Dict[str, Any]

#: La variable (interna) que guarda lo que se mira en un «según».
_SEGUN = "_segun"

#: Marca (interna) de que se está dentro de una tarea: ahí vale «espera a...».
_MARCA_TAREA = "_avanzado_dentro_de_tarea"

#: Módulos que se importan solos si un decorador los nombra.
_MODULOS_DECORADOR = ("functools", "contextlib", "dataclasses", "abc", "atexit", "typing", "enum")


# ---------------------------------------------------------------------------
# Palabras corrientes que también pueden ser variables
# ---------------------------------------------------------------------------


#: Palabras de esta área que mucha gente usa también para sus variables.
_PALABRAS_CORRIENTES = frozenset(["tarea", "corrutina", "opciones", "enumeracion", "propiedad", "decorador"])


def _es_variable(p: Any) -> bool:
    """«tarea vale 5», «opciones es una lista»: ahí la palabra es una variable.

    También si ya existe una variable que se llama así («tarea», «opciones»...),
    salvo que se diga entera: «tarea asíncrona descargar».
    """
    a, b = p.actual
    for k in range(a, min(b, a + 3)):
        if p._clave(k) not in _PALABRAS_CORRIENTES:
            continue
        siguiente = p._clave(k + 1) if k + 1 < b else None
        if siguiente in p.dic.claves_asignacion:
            return True
        return siguiente not in ("asincrona", "asincrono") and p.sim.buscar(p.t[k].original) is not None
    return False


def _nombre_valido(p: Any, nombre: str) -> bool:
    """«tarea de hoy vale...» no es una tarea que se llama «hoy_vale»."""
    partes = [normalizar(x) for x in nombre.split("_") if x]
    dic = p.dic
    if not partes or any(x in dic.claves_asignacion for x in partes):
        return False
    return not any(x in dic.claves_sentencia or x in dic.claves_bloque for x in partes[1:])


# ---------------------------------------------------------------------------
# según... caso...
# ---------------------------------------------------------------------------


def _variable_segun(p: Any, nueva: bool) -> Optional[str]:
    """La variable del «según» en el que estamos (o la del que se abre ahora).

    Un «según» dentro de otro usa otra variable, para no pisar la de fuera.
    """
    numero = 1
    while p.sim.buscar(_SEGUN if numero == 1 else "%s%d" % (_SEGUN, numero)) is not None:
        numero += 1
    if not nueva:
        numero -= 1
    if numero < 1:
        return None
    return _SEGUN if numero == 1 else "%s%d" % (_SEGUN, numero)


def _segun(v: Valores, p: Any) -> Optional[Resultado]:
    x: Nodo = v["x"]
    if x.desconocido or x.dudoso:
        return None
    variable = _variable_segun(p, True)
    assert variable is not None
    return Resultado(
        "with contextlib.nullcontext(%s) as %s:" % (x.codigo, variable),
        define_dentro=[(variable, None)],
        importa=frozenset(["contextlib"]),
    )


def _comparacion_del_caso(p: Any, variable: str, i: int, j: int) -> Optional[str]:
    """«caso mayor que 5», «caso entre 1 y 3»: una comparación con el valor que se mira."""
    texto = "%s %s" % (variable, p.texto_original(i, j))
    try:
        piezas = tokenizar(texto)
        n = type(p)(p.dic, p.sim, texto, piezas).expresion_completa(0, len(piezas), True)
    except (ErrorLexico, ErrorEspanol):
        return None
    if n is None or n.tipo != "bool" or n.dudoso or n.desconocido or n.desconocidas:
        return None
    return n.codigo if re.search(r"\b%s\b" % variable, n.codigo) else None


def _valores_del_caso(p: Any, i: int, j: int) -> List[Nodo]:
    """«caso 2, 3», «caso sábado o domingo»: los valores que valen para ese caso."""
    nodos: List[Nodo] = []
    for a, b in p._partir(i, j, {","}):
        if a >= b:
            continue
        trozos = [(a, b)]
        if b - a > 1:
            partes = p._partir(a, b, {"o", "u", "y", "e"})
            if all(x < y for x, y in partes):
                trozos = partes
        for x, y in trozos:
            n = p.expresion_completa(x, y)
            if n is None or n.dudoso:
                n = p.plantilla(x, y)
            nodos.append(n)
    return nodos


def _caso(palabra: str) -> Callable[[Valores, Any], Optional[str]]:
    """``if`` para el primer caso de un «según» y ``elif`` para los siguientes."""

    def codigo(v: Valores, p: Any) -> Optional[str]:
        variable = _variable_segun(p, False)
        if variable is None:
            return None  # «caso» solo tiene sentido dentro de un «según»
        vs = v["vs"]
        comparacion = _comparacion_del_caso(p, variable, vs.inicio, vs.fin)
        if comparacion is not None:
            return "%s %s:" % (palabra, comparacion)
        valores = _valores_del_caso(p, vs.inicio, vs.fin)
        if not valores:
            return None
        if len(valores) == 1:
            return "%s %s == %s:" % (palabra, variable, valores[0].codigo)
        return "%s %s in (%s):" % (palabra, variable, ", ".join(n.codigo for n in valores))

    return codigo


def _otro_caso(v: Valores, p: Any) -> Optional[str]:
    return "else:" if _variable_segun(p, False) is not None else None


_CASO = "(caso|en caso de|en el caso de|cuando sea|cuando valga|cuando es|cuando vale|si fuera|si fuese)"
_CASO_FORMAS = [_CASO + " {vs:lista}"]


# ---------------------------------------------------------------------------
# Decoradores, propiedades y métodos sin objeto
# ---------------------------------------------------------------------------


def _decorador(v: Valores, p: Any) -> Optional[Resultado]:
    """«decora con cache»: lo que va en la línea de antes de una función."""
    d = v.get("d")
    if not isinstance(d, Nodo) or not isinstance(d.valor, str):
        return None
    texto = d.valor.strip()
    if not texto or p._clave(d.inicio) in p.dic.claves_asignacion:
        return None  # «decorador vale 3»
    encontrado = p.sim.buscar(texto) or p.sim.buscar(texto.replace(" ", "_"))
    if encontrado is not None:
        texto = encontrado[0]
    try:
        arbol = ast.parse("@%s\ndef f():\n    pass\n" % texto)
    except SyntaxError:
        return None
    importa = set()
    for nodo in ast.walk(arbol.body[0].decorator_list[0]):  # type: ignore[attr-defined]
        if isinstance(nodo, ast.Name) and nodo.id in _MODULOS_DECORADOR and p.sim.buscar(nodo.id) is None:
            importa.add(nodo.id)
    return Resultado("@" + texto, importa=frozenset(importa))


def _con_decorador(decorador: str, primero: Optional[str], metodo: bool = True):
    """Una función de una clase con un decorador delante.

    :param primero: el dato que recibe sola (``self``, ``cls``) o None si ninguno.
    :param metodo: False si no se usa como un método (una propiedad se lee, no se llama).
    """

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        if not p.en_clase or _es_variable(p) or not _nombre_valido(p, v["nombre"]):
            return None
        r = _funcion(v, p)
        if r is None:
            return None
        m = re.fullmatch(r"def (\w+)\(self(?:, )?(.*)\):", r.codigo)
        if m is None:
            return None
        datos = [x for x in (primero, m.group(2)) if x]
        r.codigo = "%s\ndef %s(%s):" % (decorador, m.group(1), ", ".join(datos))
        if primero and primero != "self":
            r.define_dentro = list(r.define_dentro) + [(primero, "func")]
        if not metodo:
            r.define = []
            r.nombre = ""
        return r

    return codigo


def _objeto_nuevo(v: Valores, p: Any) -> Optional[Nodo]:
    """«un objeto nuevo con nombre» dentro de un método de clase."""
    encontrado = p.sim.buscar("cls")
    if encontrado is None or encontrado[0] != "cls":
        return None
    argumentos = [n for n in v.get("args") or [] if isinstance(n, Nodo)]
    return p.nodo("cls(%s)" % ", ".join(n.codigo for n in argumentos), "objeto", argumentos)


def _al_cambiar(v: Valores, p: Any) -> Optional[Resultado]:
    """«al cambiar área con valor:»: lo que pasa cuando se le da un valor a una propiedad."""
    if not p.en_clase or not _nombre_valido(p, v["nombre"]):
        return None
    params = list(v.get("params") or [])
    if len(params) != 1 or params[0].defecto is not None:
        return None
    r = _funcion(v, p)
    if r is None:
        return None
    m = re.fullmatch(r"def (\w+)\(self, (\w+)\):", r.codigo)
    if m is None:
        return None
    r.codigo = "@%s.setter\ndef %s(self, %s):" % (m.group(1), m.group(1), m.group(2))
    r.define = []
    r.nombre = ""
    return r


# ---------------------------------------------------------------------------
# Tareas (funciones asíncronas)
# ---------------------------------------------------------------------------


def _asincrona(v: Valores, p: Any) -> Optional[Resultado]:
    if _es_variable(p) or not _nombre_valido(p, v["nombre"]):
        return None
    r = _funcion(v, p)
    if r is None:
        return None
    r.codigo = "async " + r.codigo
    r.define_dentro = list(r.define_dentro) + [(_MARCA_TAREA, None)]
    return r


def _en_tarea(p: Any) -> bool:
    return p.sim.buscar(_MARCA_TAREA) is not None


def _llamada(n: Nodo) -> str:
    """«espera a descargar»: el nombre de una tarea a secas es usarla."""
    return n.codigo + "()" if n.tipo == "func" and n.nombre_simple else n.codigo


def _esperar_a(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if not _en_tarea(p) or x.desconocido or x.dudoso or x.es_literal:
        return None
    return p.nodo("await %s" % _llamada(x), None, [x])


def _a_la_vez(v: Valores, p: Any) -> Optional[Nodo]:
    tareas = [n for n in v["xs"] if isinstance(n, Nodo)]
    if not _en_tarea(p) or len(tareas) < 2 or any(n.desconocido or n.dudoso or n.es_literal for n in tareas):
        return None
    return p.nodo(
        "await asyncio.gather(%s)" % ", ".join(_llamada(n) for n in tareas), "list", tareas, importa=("asyncio",)
    )


def _dormir_sin_parar(v: Valores, p: Any) -> Optional[str]:
    return "await asyncio.sleep(%s)" % v["n"].codigo if _en_tarea(p) else None


def _lanzar_tarea(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if x.desconocido or x.dudoso or x.es_literal:
        return None
    return p.nodo("asyncio.run(%s)" % _llamada(x), None, [x], importa=("asyncio",))


def _no_local(v: Valores, p: Any) -> Optional[str]:
    codigo = _global(v, p)
    return None if codigo is None else "nonlocal" + codigo[len("global"):]


# ---------------------------------------------------------------------------
# Enumeraciones
# ---------------------------------------------------------------------------


def _enumeracion(v: Valores, p: Any) -> Optional[Resultado]:
    """«enumeración Color con rojo, verde y azul»: una lista cerrada de opciones con nombre."""
    nombre: str = v["nombre"]
    opciones: List[str] = [o for o in v["opciones"] if o]
    if _es_variable(p) or not _nombre_de_clase_valido(p, nombre):
        return None
    if len(opciones) < 2 or len(set(opciones)) != len(opciones) or not all(o.isidentifier() for o in opciones):
        return None
    lineas = ["    %s = %d" % (opcion, numero) for numero, opcion in enumerate(opciones, 1)]
    return Resultado(
        "class %s(enum.Enum):\n%s" % (nombre, "\n".join(lineas)),
        define=[(nombre, "clase")],
        importa=frozenset(["enum"]),
    )


# ---------------------------------------------------------------------------
# Patrones de texto (expresiones regulares)
# ---------------------------------------------------------------------------


def _patron(plantilla: str, tipo: str) -> Callable[[Valores, Any], Optional[Nodo]]:
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        patron: Nodo = v["p"]
        if patron.desconocido or patron.tipo not in ("str", None):
            return None  # el patrón se escribe entre comillas o se guarda antes en una variable
        if patron.fin - patron.inicio == 1 and p.t[patron.inicio].tipo == TEXTO:
            # Tal como se escribió: en un patrón, las llaves («[0-9]{2}») no son huecos para variables.
            patron = literal(p.t[patron.inicio].clave, inicio=patron.inicio, fin=patron.fin)
        huecos = {c: v[c] for c in ("p", "t", "n") if c in v}
        huecos["p"] = patron
        if any(n.dudoso for n in huecos.values()):
            return None
        return p.nodo(p.rellenar(plantilla, huecos), tipo, list(huecos.values()), importa=("re",))

    return codigo


_PATRON = "(patron|el patron|la expresion regular|expresion regular|el molde|molde)"

#: Qué decir si una de estas frases va fuera de su sitio (y por eso no se entiende):
#: ``(primeras palabras, explicación, función que dice si la explicación viene al caso)``.
PISTAS = [
    (("caso",), "«caso» tiene que ir dentro de un «según».", lambda sim: sim.buscar(_SEGUN) is None),
    (("en", "caso", "de"), "«en caso de» tiene que ir dentro de un «según».", lambda sim: sim.buscar(_SEGUN) is None),
    (
        ("espera", "a"),
        "«espera a...» solo vale dentro de una tarea. Desde fuera se dice «lanza la tarea ...».",
        lambda sim: sim.buscar(_MARCA_TAREA) is None,
    ),
    (("a", "la", "vez"), "«a la vez» solo vale dentro de una tarea.", lambda sim: sim.buscar(_MARCA_TAREA) is None),
    (("propiedad",), "Una propiedad tiene que ir dentro de una clase.", lambda sim: sim.ambito != "clase"),
    (
        ("tarea",),
        "Ya tienes una variable que se llama «tarea». Para crear una tarea, dilo entero: «tarea asíncrona ...».",
        lambda sim: sim.buscar("tarea") is not None,
    ),
    (
        ("opciones",),
        "Ya tienes una variable que se llama «opciones». Para crear una lista cerrada de opciones di «enumeración ...».",
        lambda sim: sim.buscar("opciones") is not None,
    ),
    (
        ("al", "cambiar"),
        "«al cambiar» tiene que ir dentro de una clase, después de su propiedad.",
        lambda sim: sim.ambito != "clase",
    ),
]

ENTRADAS: List[Entrada] = [
    # --- según... caso... -----------------------------------------------------------
    Entrada(
        python="match x:",
        formas=[
            "(segun|segun sea|dependiendo de|en funcion de) [el valor de|lo que valga|lo que vale|cuanto valga|cuanto vale] {x:expr}",
        ],
        codigo=_segun,
        clase="bloque",
        bloque="segun",
        descripcion="Elige qué hacer entre varios casos, según lo que valga un dato; dentro van los casos",
        nota="Funciona en cualquier versión de Python: por dentro son comparaciones, una detrás de otra.",
        ejemplos=[
            (
                "según nombre:\n    caso Ana:\n        muestra hola jefa\n    caso Luis o Marta:\n        muestra hola equipo\n    en otro caso:\n        muestra hola",
                "with contextlib.nullcontext(nombre) as _segun:\n    if _segun == 'Ana':\n        print('hola jefa')\n"
                "    elif _segun in ('Luis', 'Marta'):\n        print('hola equipo')\n    else:\n        print('hola')",
            ),
        ],
    ),
    # (Los casos siguientes van antes en la lista: si pueden seguir a otro caso, lo siguen.)
    Entrada(
        python="case valor: (los siguientes)",
        formas=_CASO_FORMAS,
        codigo=_caso("elif"),
        clase="continuacion",
        bloque="caso",
        continua=("caso",),
        texto_en=("vs",),
        descripcion="",
        ejemplos=[],
    ),
    Entrada(
        python="case valor:",
        formas=_CASO_FORMAS,
        codigo=_caso("if"),
        clase="bloque",
        bloque="caso",
        texto_en=("vs",),
        descripcion="Dentro de un «según»: lo que se hace cuando el valor es ese (o uno de esos)",
        ejemplos=[
            (
                "según x:\n    caso 1:\n        muestra poco\n    caso 2, 3:\n        muestra algo",
                "with contextlib.nullcontext(x) as _segun:\n    if _segun == 1:\n        print('poco')\n    elif _segun in (2, 3):\n        print('algo')",
            ),
        ],
    ),
    Entrada(
        python="case _:",
        formas=[
            "<sino>",
            "(en el resto de casos|en el resto de los casos|en los otros casos|si no es ninguno|si no es ninguna|si es otra cosa|por defecto|caso contrario|otro caso|cualquier otro caso)",
        ],
        codigo=_otro_caso,
        clase="continuacion",
        bloque="otrocaso",
        continua=("caso",),
        descripcion="Dentro de un «según»: lo que se hace cuando no es ninguno de los casos de antes",
        ejemplos=[
            (
                "según x:\n    caso 1:\n        muestra poco\n    por defecto:\n        muestra mucho",
                "with contextlib.nullcontext(x) as _segun:\n    if _segun == 1:\n        print('poco')\n    else:\n        print('mucho')",
            ),
        ],
    ),
    # --- Decoradores ------------------------------------------------------------------
    Entrada(
        python="@decorador",
        formas=[
            "(decora|decorar|decorala|decoralo|decorada|decorado) (con|usando) {d:texto}",
            "(con|usando|usa|usar|aplica|aplicar|pon|ponle) [el] decorador {d:texto}",
            "decorador {d:texto}",
        ],
        codigo=_decorador,
        clase="sentencia",
        descripcion="Le pone un decorador a la función que se define en la línea siguiente",
        nota="Un decorador es una función que cambia cómo se comporta otra. También vale escribirlo como en Python, con la arroba delante.",
        ejemplos=[
            (
                "función avisar con f:\n    devuelve f\ndecora con avisar\nfunción doble con n:\n    devuelve n por 2",
                "def avisar(f):\n    return f\n@avisar\ndef doble(n):\n    return n * 2",
            ),
        ],
    ),
    Entrada(
        python="@functools.lru_cache(maxsize=None)",
        formas=[
            "(recuerda|recordar|recordando|apunta|apuntar|apuntando) (los|sus) resultados",
            "(con memoria|que recuerde los resultados|que recuerde sus resultados|sin repetir cuentas)",
        ],
        codigo="@functools.lru_cache(maxsize=None)",
        clase="sentencia",
        importa=("functools",),
        descripcion="La función de la línea siguiente recuerda lo que ya ha calculado y no lo repite (va mucho más rápida)",
        ejemplos=[
            (
                "recuerda los resultados\nfunción fibonacci con n:\n    si n menor que 2 devuelve n\n    devuelve fibonacci de (n menos 1) más fibonacci de (n menos 2)",
                "import functools\n@functools.lru_cache(maxsize=None)\ndef fibonacci(n):\n    if n < 2:\n        return n\n    return fibonacci(n - 1) + fibonacci(n - 2)",
            ),
        ],
    ),
    Entrada(
        python="@property",
        formas=["(propiedad|dato calculado|la propiedad|el dato calculado) [llamada|llamado|que se llama] {nombre:nombre}"],
        codigo=_con_decorador("@property", "self", metodo=False),
        clase="bloque",
        bloque="funcion",
        contexto="clase",
        descripcion="Dentro de una clase: un dato que se calcula cada vez que se pide (se usa como un dato más)",
        ejemplos=[
            (
                "clase Cuadrado con lado:\n    propiedad área:\n        devuelve su lado por su lado",
                "class Cuadrado:\n    def __init__(self, lado):\n        self.lado = lado\n    @property\n    def area(self):\n        return self.lado * self.lado",
            ),
        ],
    ),
    Entrada(
        python="@x.setter",
        formas=[
            "(al cambiar|al poner|al dar valor a|cuando cambie|cuando se cambie|cuando cambia|cuando se cambia) [la propiedad|el dato] {nombre:nombre} (con|a|por|recibe|que recibe) {params:parametros}",
        ],
        codigo=_al_cambiar,
        clase="bloque",
        bloque="funcion",
        contexto="clase",
        descripcion="Dentro de una clase: lo que se hace cuando alguien le da un valor nuevo a una propiedad",
        ejemplos=[
            (
                "clase Cuadrado con lado:\n    propiedad área:\n        devuelve su lado por su lado\n    al cambiar área con valor:\n        su lado vale raíz de valor",
                "class Cuadrado:\n    def __init__(self, lado):\n        self.lado = lado\n    @property\n    def area(self):\n        return self.lado * self.lado\n"
                "    @area.setter\n    def area(self, valor):\n        self.lado = math.sqrt(valor)",
            ),
        ],
    ),
    Entrada(
        python="@staticmethod",
        formas=[
            "(metodo|funcion) (estatico|estatica|suelto|suelta|sin objeto) [llamado|llamada|que se llama] {nombre:nombre} [(con|que recibe|recibe|de) {params:parametros}]",
        ],
        codigo=_con_decorador("@staticmethod", None),
        clase="bloque",
        bloque="funcion",
        contexto="clase",
        descripcion="Dentro de una clase: una función que no necesita ningún objeto (se usa desde la clase)",
        ejemplos=[
            (
                "clase Cuentas:\n    método estático doble con n:\n        devuelve n por 2",
                "class Cuentas:\n    @staticmethod\n    def doble(n):\n        return n * 2",
            ),
        ],
    ),
    Entrada(
        python="@classmethod",
        formas=[
            "(metodo|funcion) (de clase|de la clase) [llamado|llamada|que se llama] {nombre:nombre} [(con|que recibe|recibe|de) {params:parametros}]",
        ],
        codigo=_con_decorador("@classmethod", "cls"),
        clase="bloque",
        bloque="funcion",
        contexto="clase",
        descripcion="Dentro de una clase: una función que trabaja con la clase entera y no con un objeto",
        nota="Dentro, «un objeto nuevo» crea uno de esa clase.",
        ejemplos=[
            (
                "clase Perro con nombre:\n    método de clase cachorro:\n        devuelve un objeto nuevo con 'Toby'",
                "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    @classmethod\n    def cachorro(cls):\n        return cls('Toby')",
            ),
        ],
    ),
    Entrada(
        python="cls(...)",
        formas=[
            "(un objeto nuevo|otro objeto nuevo|un objeto de esta clase|otro objeto de esta clase|uno nuevo de esta clase) [(con|de) {args:lista}]",
        ],
        codigo=_objeto_nuevo,
        precedencia=COMPARACION,
        tipo="objeto",
        descripcion="Dentro de un método de clase: crea un objeto de esa misma clase",
        ejemplos=[],
    ),
    # --- Variables de la función de fuera ----------------------------------------------
    Entrada(
        python="nonlocal",
        formas=[
            "(nonlocal|no local) {nombres:texto}",
            "(usa|usar) (la variable|las variables) de fuera {nombres:texto}",
            "(usa|usar) (la variable|las variables) de la funcion de fuera {nombres:texto}",
        ],
        codigo=_no_local,
        clase="sentencia",
        descripcion="En una función metida dentro de otra: usa una variable de la función de fuera",
        ejemplos=[
            (
                "función contador:\n    veces vale 0\n    función sumar:\n        usa la variable de fuera veces\n        veces vale veces más 1\n    devuelve sumar",
                "def contador():\n    veces = 0\n    def sumar():\n        nonlocal veces\n        veces = veces + 1\n    return sumar",
            ),
        ],
    ),
    # --- Tareas que esperan sin parar el programa ----------------------------------------
    Entrada(
        python="async def",
        formas=[
            "(funcion|tarea|corrutina) (asincrona|asincrono) [llamada|llamado|que se llama] {nombre:nombre} [(con|que recibe|recibe|de) {params:parametros}]",
            "(tarea|corrutina) [llamada|llamado|que se llama] {nombre:nombre} [(con|que recibe|recibe|de) {params:parametros}]",
            "(define|crea|haz) (una|la) (funcion|tarea|corrutina) (asincrona|asincrono) [llamada|llamado|que se llama] {nombre:nombre} [(con|que recibe|recibe|de) {params:parametros}]",
            "(define|crea|haz) (una|la) (tarea|corrutina) [llamada|llamado|que se llama] {nombre:nombre} [(con|que recibe|recibe|de) {params:parametros}]",
        ],
        codigo=_asincrona,
        clase="bloque",
        bloque="funcion",
        descripcion="Crea una tarea: una función que puede esperar (a internet, a un reloj...) sin parar todo el programa",
        ejemplos=[("tarea descargar con dirección:\n    devuelve dirección", "async def descargar(direccion):\n    return direccion")],
    ),
    Entrada(
        python="await x",
        formas=["(espera a|espera a que termine|espera a que acabe|aguarda a|esperando a|esperar a) {x}"],
        codigo=_esperar_a,
        descripcion="Dentro de una tarea: espera a que otra termine y se queda con lo que devuelve",
        ejemplos=[
            (
                "tarea descargar:\n    devuelve 5\ntarea principal:\n    página vale espera a descargar\n    muestra página",
                "async def descargar():\n    return 5\nasync def principal():\n    pagina = await descargar()\n    print(pagina)",
            ),
        ],
    ),
    Entrada(
        python="await asyncio.gather(a, b)",
        formas=["(a la vez|al mismo tiempo|a la par|todas a la vez|todos a la vez) {xs:lista}"],
        codigo=_a_la_vez,
        tipo="list",
        descripcion="Dentro de una tarea: pone en marcha varias a la vez, espera a todas y da sus resultados en una lista",
        ejemplos=[
            (
                "tarea café:\n    devuelve 1\ntarea tostada:\n    devuelve 2\ntarea desayuno:\n    cosas vale a la vez café y tostada",
                "async def cafe():\n    return 1\nasync def tostada():\n    return 2\nasync def desayuno():\n    cosas = await asyncio.gather(cafe(), tostada())",
            ),
        ],
    ),
    Entrada(
        python="await asyncio.sleep(n)",
        formas=[
            "(espera|esperar|duerme|dormir|pausa|aguarda) {n} (segundo|segundos) sin (parar|bloquear|detener|frenar) [el programa|a los demas|a las demas|las demas tareas|nada]",
        ],
        codigo=_dormir_sin_parar,
        clase="sentencia",
        importa=("asyncio",),
        descripcion="Dentro de una tarea: espera unos segundos dejando que las demás tareas sigan",
        ejemplos=[
            (
                "tarea contar:\n    espera 1 segundo sin parar el programa",
                "async def contar():\n    await asyncio.sleep(1)",
            ),
        ],
    ),
    Entrada(
        python="asyncio.run(x)",
        formas=[
            "(lanza|lanzar|arranca|arrancar|ejecuta|ejecutar|pon en marcha|poner en marcha|haz|hacer) (la|una) tarea {x}",
        ],
        codigo=_lanzar_tarea,
        clase="sentencia",
        descripcion="Pone en marcha una tarea desde fuera y espera a que termine",
        ejemplos=[
            (
                "tarea principal:\n    muestra hola\nlanza la tarea principal",
                "async def principal():\n    print('hola')\nasyncio.run(principal())",
            ),
        ],
    ),
    Entrada(
        python="asyncio.run(x) (con su resultado)",
        formas=["(resultado de|el resultado de|lo que devuelve|lo que da) (lanzar|ejecutar|arrancar|hacer) la tarea {x}"],
        codigo=_lanzar_tarea,
        descripcion="Pone en marcha una tarea, espera a que termine y da lo que devuelve",
        ejemplos=[
            (
                "tarea contar:\n    devuelve 1\ntotal vale el resultado de lanzar la tarea contar",
                "async def contar():\n    return 1\ntotal = asyncio.run(contar())",
            ),
        ],
    ),
    # --- Enumeraciones ----------------------------------------------------------------------
    Entrada(
        python="class Color(enum.Enum)",
        formas=[
            "(enumeracion|la enumeracion|una enumeracion|opciones|las opciones) [llamada|llamado|llamadas|que se llama|que se llaman] {nombre:clase} (con|con los valores|con las opciones|que puede ser|que pueden ser|:) {opciones:nombres}",
            "(define|crea|haz) (una|la) enumeracion [llamada|que se llama] {nombre:clase} (con|con los valores|con las opciones|que puede ser|:) {opciones:nombres}",
        ],
        codigo=_enumeracion,
        clase="sentencia",
        descripcion="Crea una lista cerrada de opciones con nombre (los colores de un semáforo, los días...)",
        nota="Cada opción se usa con el nombre de la enumeración: «rojo de Color».",
        ejemplos=[
            (
                "enumeración Color con rojo, verde y azul",
                "import enum\nclass Color(enum.Enum):\n    rojo = 1\n    verde = 2\n    azul = 3",
            ),
        ],
    ),
    # --- Patrones de texto ---------------------------------------------------------------------
    Entrada(
        python="re.search(patron, texto)",
        formas=[
            "{t} (encaja con|encaja en|cumple|sigue|coincide con|casa con) " + _PATRON + " {p}",
            "{t} (tiene|contiene|lleva) algo (como|que encaja con|que cumple) " + _PATRON + " {p}",
        ],
        codigo=_patron("bool(re.search({p}, {t}))", "bool"),
        precedencia=5,
        tipo="bool",
        descripcion="Dice si en un texto hay algo que encaja con un patrón (una expresión regular)",
        nota="El patrón se escribe entre comillas, con las reglas de las expresiones regulares.",
        ejemplos=[("si texto encaja con el patrón '[0-9]+' muestra lleva cifras", "if bool(re.search('[0-9]+', texto)):\n    print('lleva cifras')")],
    ),
    Entrada(
        python="re.findall(patron, texto)",
        formas=[
            "(coincidencias|las coincidencias|todo lo que encaja|todos los trozos) (de|del|con|con el) " + _PATRON + " {p} en {t}",
            "(trozos|los trozos|partes|las partes) de {t} que (encajan|encajen|coinciden|coincidan) con " + _PATRON + " {p}",
        ],
        codigo=_patron("re.findall({p}, {t})", "list"),
        tipo="list",
        descripcion="Todos los trozos de un texto que encajan con un patrón",
        ejemplos=[("muestra las coincidencias del patrón '[0-9]+' en texto", "print(re.findall('[0-9]+', texto))")],
    ),
    Entrada(
        python="re.sub(patron, nuevo, texto)",
        formas=[
            "{t} (cambiando|reemplazando|sustituyendo) " + _PATRON + " {p} por {n}",
            "{t} (cambiando|reemplazando|sustituyendo) lo que (encaja|encaje|coincide|coincida) con " + _PATRON + " {p} por {n}",
        ],
        codigo=_patron("re.sub({p}, {n}, {t})", "str"),
        precedencia=7,
        tipo="str",
        descripcion="El texto con todo lo que encaja con un patrón cambiado por otra cosa",
        ejemplos=[("muestra texto cambiando el patrón '[0-9]' por '#'", "print(re.sub('[0-9]', '#', texto))")],
    ),
    Entrada(
        python="re.split(patron, texto)",
        formas=["{t} (partido|cortado|separado|dividido|troceado) por " + _PATRON + " {p}"],
        codigo=_patron("re.split({p}, {t})", "list"),
        precedencia=7,
        tipo="list",
        descripcion="Los trozos de un texto, cortándolo por donde encaja un patrón",
        ejemplos=[("muestra texto partido por el patrón '[,;]'", "print(re.split('[,;]', texto))")],
    ),
]
