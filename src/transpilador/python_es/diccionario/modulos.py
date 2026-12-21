"""Módulos de Python: matemáticas, azar, tiempo, fechas, estadística y recuentos.

Cada entrada dice cómo se pide en español telegráfico algo que en Python
está en un módulo (``math``, ``random``, ``time``, ``datetime``, ``calendar``,
``statistics``, ``collections``). El módulo se importa solo.

Las fechas («mañana», «dentro de 3 días», «el 25/12/2026») son nodos de tipo
``"fecha"``: así «el día de la semana de mañana» o «los días que faltan hasta
el 25/12/2026» saben que trabajan con un día del calendario.
"""

from __future__ import annotations

import datetime
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ...normalizar import normalizar
from ..formas import RELLENO, definir_macros_py
from ..lexico import NUMERO, PALABRA, SIMBOLO
from ..nodos import Nodo, Resultado, literal
from . import ADJETIVO, COMPARACION, POSTFIJO, SUMA, Entrada

CATEGORIA = "Módulos"

Valores = Dict[str, Any]

#: Días señalados que caen siempre en la misma fecha: nombre → (mes, día).
_FIESTAS: Dict[str, Tuple[int, int]] = {
    normalizar(nombre): fecha
    for nombre, fecha in {
        "navidad": (12, 25), "navidades": (12, 25), "nochebuena": (12, 24), "nochevieja": (12, 31),
        "fin de año": (12, 31), "año nuevo": (1, 1), "reyes": (1, 6), "día de reyes": (1, 6),
        "reyes magos": (1, 6), "san valentín": (2, 14), "día de los enamorados": (2, 14),
        "halloween": (10, 31), "día de todos los santos": (11, 1), "san juan": (6, 24),
        "día del trabajo": (5, 1), "día del libro": (4, 23),
    }.items()
}

definir_macros_py(
    {
        # «al azar», «aleatorio»...: detrás de lo que se elige.
        "modulos_azar": [
            "al azar", "aleatorio", "aleatoria", "aleatorios", "aleatorias", "aleatoriamente", "a suertes",
            "a la suerte", "por sorteo",
        ],
        # Las cosas que se eligen: «3 elementos al azar», «2 palabras al azar».
        "modulos_cosas": [
            "elementos", "elemento", "cosas", "valores", "numeros", "palabras", "letras", "nombres", "personas",
            "cartas", "fichas", "bolas", "alumnos", "jugadores", "opciones",
        ],
        "modulos_elegir": ["elige", "escoge", "elegir", "escoger", "coge", "coger", "toma", "tomar", "selecciona", "seleccionar"],
        "modulos_tirar": ["tira", "lanza", "tirar", "lanzar", "echa", "echar", "arroja", "arrojar"],
        "modulos_grados": ["grados", "grado", "º"],
        "modulos_dia": ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"],
        "modulos_radianes": ["radianes", "radian", "rad"],
        "modulos_repetidos": [
            "mas repetidos", "mas repetidas", "mas frecuentes", "mas comunes", "que mas se repiten",
            "que mas salen", "que mas aparecen", "que mas veces salen", "que mas veces aparecen",
        ],
        "modulos_aparece": ["sale", "aparece", "esta", "se repite", "hay"],
        "modulos_faltan": [
            "dias que faltan", "cuantos dias faltan", "dias que quedan", "cuantos dias quedan", "dias", "dias restantes",
            "falta en dias", "quedan dias",
        ],
        "modulos_pasado": [
            "dias que han pasado", "cuantos dias han pasado", "dias transcurridos", "dias que llevamos",
            "dias que lleva", "cuantos dias llevamos", "dias",
        ],
        # Días señalados, que caen siempre en la misma fecha.
        "modulos_fiesta": sorted(_FIESTAS, key=lambda nombre: (-len(nombre.split()), nombre)),
    }
)

# ---------------------------------------------------------------------------
# Comprobaciones de los huecos
# ---------------------------------------------------------------------------

#: Tipos que no son un número.
_NO_NUMERO = ("str", "list", "dict", "set", "tuple", "range", "none", "bool", "func", "clase", "modulo", "fecha")
#: Tipos que no se pueden recorrer.
_NO_COLECCION = ("int", "float", "bool", "none", "func", "clase", "modulo", "fecha")


def _es_numero(n: Any) -> bool:
    """Puede ser un número: no es un texto suelto, ni una lista, ni una comparación."""
    return isinstance(n, Nodo) and not n.desconocido and n.tipo not in _NO_NUMERO and not n.comparacion


def _es_coleccion(n: Any) -> bool:
    """Se puede recorrer: una lista, un texto, una variable de tipo desconocido..."""
    return isinstance(n, Nodo) and not n.desconocido and n.tipo not in _NO_COLECCION and not n.comparacion


def _sin_texto_suelto(nodos: Sequence[Any]) -> bool:
    return all(isinstance(n, Nodo) and not n.desconocido for n in nodos)


def _palabra(n: Any) -> str:
    """El texto de un hueco ``texto`` ya normalizado (sin tildes ni mayúsculas)."""
    if isinstance(n, Nodo) and isinstance(n.valor, str):
        return normalizar(n.valor).strip()
    return ""


# ---------------------------------------------------------------------------
# Matemáticas
# ---------------------------------------------------------------------------


def _mat(funcion: str, tipo: Optional[str] = "float"):
    """``math.funcion(x)`` si x puede ser un número."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if not _es_numero(x):
            return None
        return p.nodo("math.%s(%s)" % (funcion, x.codigo), tipo, [x], importa=("math",))

    return codigo


def _trigonometria(funcion: str):
    """«seno de 30 grados» → ``math.sin(math.radians(30))``; con «radianes», sin convertir."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        radianes = "r" in v
        x: Nodo = v["r"] if radianes else v["x"]
        if not _es_numero(x):
            return None
        angulo = x.codigo if radianes else "math.radians(%s)" % x.codigo
        return p.nodo("math.%s(%s)" % (funcion, angulo), "float", [x], importa=("math",))

    return codigo


def _trigonometria_inversa(funcion: str):
    """«arcoseno de 0,5» → el ángulo en grados (o en radianes si se dice)."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        radianes = "r" in v
        x: Nodo = v["r"] if radianes else v["x"]
        if not _es_numero(x):
            return None
        texto = "math.%s(%s)" % (funcion, x.codigo)
        if not radianes:
            texto = "math.degrees(%s)" % texto
        return p.nodo(texto, "float", [x], importa=("math",))

    return codigo


def _logaritmo(v: Valores, p: Any) -> Optional[Nodo]:
    """«logaritmo de x» (neperiano); «en base 10», «en base 2» o en cualquier base."""
    x: Nodo = v["x"]
    base: Optional[Nodo] = v.get("b")
    if not _es_numero(x) or (base is not None and not _es_numero(base)):
        return None
    if base is None:
        return p.nodo("math.log(%s)" % x.codigo, "float", [x], importa=("math",))
    entera = p.entero(base)
    if entera == 10:
        texto = "math.log10(%s)" % x.codigo
    elif entera == 2:
        texto = "math.log2(%s)" % x.codigo
    else:
        texto = "math.log(%s, %s)" % (x.codigo, base.codigo)
    return p.nodo(texto, "float", [x, base], importa=("math",))


def _numeros(v: Valores, clave: str = "xs") -> Optional[List[Nodo]]:
    elementos = list(v[clave])
    if not elementos or not all(_es_numero(e) or (len(elementos) == 1 and _es_coleccion(e)) for e in elementos):
        return None
    return elementos


def _mcd(v: Valores, p: Any) -> Optional[Nodo]:
    """«máximo común divisor de 12 y 18» → ``math.gcd(12, 18)``."""
    elementos = _numeros(v)
    if elementos is None:
        return None
    if len(elementos) == 1:
        x = elementos[0]
        if not _es_coleccion(x) or x.es_literal:
            return None
        return p.nodo("functools.reduce(math.gcd, %s)" % x.codigo, "int", elementos, importa=("functools", "math"))
    if len(elementos) == 2:
        return p.nodo("math.gcd(%s, %s)" % (elementos[0].codigo, elementos[1].codigo), "int", elementos, importa=("math",))
    lista = "[%s]" % ", ".join(e.codigo for e in elementos)
    return p.nodo("functools.reduce(math.gcd, %s)" % lista, "int", elementos, importa=("functools", "math"))


_MCM_DE_DOS = "lambda a, b: a * b // math.gcd(a, b)"


def _mcm(v: Valores, p: Any) -> Optional[Nodo]:
    """«mínimo común múltiplo de 4 y 6» → ``4 * 6 // math.gcd(4, 6)`` (vale en Python 3.8)."""
    elementos = _numeros(v)
    if elementos is None:
        return None
    if len(elementos) == 1:
        x = elementos[0]
        if not _es_coleccion(x) or x.es_literal:
            return None
        texto = "functools.reduce(%s, %s)" % (_MCM_DE_DOS, x.codigo)
        return p.nodo(texto, "int", elementos, importa=("functools", "math"))
    if len(elementos) == 2:
        a, b = elementos
        texto = "%s * %s // math.gcd(%s, %s)" % (p.envolver(a), p.envolver(b), a.codigo, b.codigo)
        return p.nodo(texto, "int", elementos, importa=("math",))
    lista = "[%s]" % ", ".join(e.codigo for e in elementos)
    return p.nodo("functools.reduce(%s, %s)" % (_MCM_DE_DOS, lista), "int", elementos, importa=("functools", "math"))


def _hipotenusa(v: Valores, p: Any) -> Optional[Nodo]:
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if not (_es_numero(a) and _es_numero(b)):
        return None
    return p.nodo("math.hypot(%s, %s)" % (a.codigo, b.codigo), "float", [a, b], importa=("math",))


def _factorial(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if not _es_numero(x) or (x.es_literal and not isinstance(x.valor, int)):
        return None
    return p.nodo("math.factorial(%s)" % x.codigo, "int", [x], importa=("math",))


def _raiz_cubica(v: Valores, p: Any) -> Optional[Nodo]:
    """Raíz cúbica; con los negativos también («raíz cúbica de -8» → -2)."""
    x: Nodo = v["x"]
    if not _es_numero(x):
        return None
    if x.es_literal and x.valor >= 0:
        return p.nodo("%s ** (1 / 3)" % p.envolver(x), "float", [x])
    texto = "math.copysign(abs(%s) ** (1 / 3), %s)" % (x.codigo, x.codigo)
    return p.nodo(texto, "float", [x], importa=("math",))


_INDICES_RAIZ = {
    "cuarta": 4, "quinta": 5, "sexta": 6, "septima": 7, "setima": 7, "octava": 8, "novena": 9, "decima": 10,
}


def _raiz_enesima(v: Valores, p: Any) -> Optional[Nodo]:
    """«raíz quinta de 32», «raíz de índice 4 de 81» → ``32 ** (1 / 5)``."""
    x: Nodo = v["x"]
    if "i" in v:
        indice: Optional[int] = _INDICES_RAIZ.get(_palabra(v["i"]))
        if indice is None:
            return None
        texto_indice = str(indice)
        hijos = [x]
    else:
        n: Nodo = v["n"]
        if not _es_numero(n) or p.entero(n) in (0, 1, 2):
            return None
        texto_indice = n.codigo
        hijos = [x, n]
    if not _es_numero(x):
        return None
    return p.nodo("%s ** (1 / %s)" % (p.envolver(x), texto_indice), "float", hijos)


def _producto(v: Valores, p: Any) -> Optional[Nodo]:
    """«producto de numeros» → ``math.prod(numeros)``; «producto de 3 y 4» → ``3 * 4``."""
    elementos = _numeros(v)
    if elementos is None:
        return None
    if len(elementos) == 1:
        x = elementos[0]
        if not _es_coleccion(x) or x.es_literal:
            return None
        return p.nodo("math.prod(%s)" % x.codigo, None, elementos, importa=("math",))
    tipos = {e.tipo for e in elementos}
    tipo = "int" if tipos == {"int"} else ("float" if tipos <= {"int", "float"} else None)
    return p.nodo(" * ".join(p.envolver(e) for e in elementos), tipo, elementos)


def _combinatoria(funcion: str, dos: bool = True):
    """Combinaciones y variaciones: ``math.comb(n, k)``, ``math.perm(n, k)``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        n: Nodo = v["n"]
        if not _es_numero(n):
            return None
        if not dos or "k" not in v:
            return p.nodo("math.%s(%s)" % (funcion, n.codigo), "int", [n], importa=("math",))
        k: Nodo = v["k"]
        if not _es_numero(k):
            return None
        if "k2" in v and v["k2"].codigo != k.codigo:
            return None
        return p.nodo("math.%s(%s, %s)" % (funcion, n.codigo, k.codigo), "int", [n, k], importa=("math",))

    return codigo


def _casi_igual(v: Valores, p: Any) -> Optional[Nodo]:
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if not (_es_numero(a) and _es_numero(b)):
        return None
    return p.nodo("math.isclose(%s, %s)" % (a.codigo, b.codigo), "bool", [a, b], importa=("math",), sujeto=a, comparacion="casi")


def _primo(negado: bool):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        a: Nodo = v["a"]
        if not _es_numero(a):
            return None
        texto = "_es.es_primo(%s)" % a.codigo
        if negado:
            texto = "not " + texto
        return p.nodo(texto, "bool", [a], sujeto=a, comparacion="primo")

    return codigo


def _primos(v: Valores, p: Any) -> Optional[Nodo]:
    """«los primos del 1 al 100» → ``[k for k in range(1, 101) if _es.es_primo(k)]``."""
    if "n" in v:
        a: Optional[Nodo] = None
        b: Nodo = v["n"]
    else:
        a, b = v["a"], v["b"]
    if not _es_numero(b) or (a is not None and not _es_numero(a)):
        return None
    inicio = "2" if a is None else a.codigo
    fin = p.desplazar(b, 1)
    hijos = [b] if a is None else [a, b]
    return p.nodo("[k for k in range(%s, %s) if _es.es_primo(k)]" % (inicio, fin), "list", hijos)


def _parte_decimal(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if not _es_numero(x):
        return None
    return p.nodo("math.modf(%s)[0]" % x.codigo, "float", [x], importa=("math",))


def _recorrido(v: Valores, p: Any) -> Optional[Nodo]:
    """«el recorrido de numeros»: el mayor menos el menor."""
    x: Nodo = v["x"]
    if not _es_coleccion(x) or x.tipo == "str" or x.es_literal:
        return None
    return p.nodo("max(%s) - min(%s)" % (x.codigo, x.codigo), None, [x])


# ---------------------------------------------------------------------------
# Azar
# ---------------------------------------------------------------------------


def _al_azar(v: Valores, p: Any) -> Optional[Nodo]:
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if not (_es_numero(a) and _es_numero(b)):
        return None
    if a.tipo == "int" and b.tipo == "int":
        return p.nodo("random.randint(%s, %s)" % (a.codigo, b.codigo), "int", [a, b], importa=("random",))
    return p.nodo("_es.al_azar(%s, %s)" % (a.codigo, b.codigo), None, [a, b])


def _sigue(p: Any, *palabras: str) -> bool:
    """La pieza que va justo detrás de la forma es una de estas palabras."""
    fin = p.actual[1]
    return fin < p.n and p.t[fin].tipo == PALABRA and p.t[fin].clave in palabras


def _sigue_frase(p: Any, *grupos: Sequence[str]) -> bool:
    """Lo que va justo detrás de la forma son estas palabras (una de cada grupo, en orden)."""
    k = p.actual[1]
    for grupo in grupos:
        if k >= p.n or p.t[k].tipo != PALABRA or p.t[k].clave not in grupo:
            return False
        k += 1
    return True


def _decimal_al_azar(v: Valores, p: Any) -> Optional[Nodo]:
    if "a" not in v:
        if _sigue(p, "entre", "de", "del", "desde") or _sigue_frase(p, ("con",), ("decimales",), ("entre", "de", "del", "desde")):
            # «un número al azar entre 1 y 10» partido por el «y»: no es esto.
            return None
        return p.nodo("random.random()", "float", importa=("random",))
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if not (_es_numero(a) and _es_numero(b)):
        return None
    return p.nodo("random.uniform(%s, %s)" % (a.codigo, b.codigo), "float", [a, b], importa=("random",))


def _en_fila(x: Nodo) -> str:
    """El código de una colección que el azar puede recorrer por posiciones.

    ``random.choice`` y compañía no aceptan conjuntos ni diccionarios: se
    convierten en lista (de un diccionario salen sus claves).
    """
    if x.tipo in ("set", "dict"):
        return "list(%s)" % x.codigo
    return x.codigo


def _elegir(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if not _es_coleccion(x) or (x.es_literal and x.tipo != "str"):
        return None
    return p.nodo("random.choice(%s)" % _en_fila(x), None, [x], importa=("random",))


def _elegir_suelto(v: Valores, p: Any) -> Optional[Nodo]:
    """«elige lista», «coge frutas»: solo con el nombre de una lista (o una lista escrita).

    «coge el primero de lista» es coger ese elemento, no uno al azar.
    """
    x: Nodo = v["x"]
    escrita = (x.es_literal and x.tipo == "str") or (x.tipo == "list" and x.codigo.startswith("["))
    if not (x.nombre_simple and x.codigo == x.nombre_simple) and not escrita:
        return None
    return _elegir(v, p)


def _elegir_entre(v: Valores, p: Any) -> Optional[Nodo]:
    """«elige entre piedra, papel y tijera» → ``random.choice(['piedra', 'papel', 'tijera'])``."""
    elementos = list(v["xs"])
    if len(elementos) == 1:
        return _elegir({"x": elementos[0]}, p)
    if any(e.comparacion for e in elementos):
        return None
    lista = "[%s]" % ", ".join(e.codigo for e in elementos)
    nodo = p.nodo("random.choice(%s)" % lista, None, elementos, importa=("random",))
    # Las palabras sueltas son las opciones (textos a propósito): no cuentan como desconocidas.
    dudoso = any(e.dudoso and not e.desconocido for e in elementos)
    return nodo.con(desconocidas=(), dudoso=dudoso)


def _letra_al_azar(v: Valores, p: Any) -> Optional[Nodo]:
    if "x" not in v:
        return p.nodo("random.choice('abcdefghijklmnñopqrstuvwxyz')", "str", importa=("random",))
    x: Nodo = v["x"]
    if not _es_coleccion(x):
        return None
    return p.nodo("random.choice(%s)" % _en_fila(x), "str" if x.tipo == "str" else None, [x], importa=("random",))


def _palabra_al_azar(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if not _es_coleccion(x):
        return None
    if x.tipo == "str":
        return p.nodo("random.choice(%s.split())" % p.envolver(x), "str", [x], importa=("random",))
    return p.nodo("random.choice(%s)" % _en_fila(x), None, [x], importa=("random",))


def _muestra(v: Valores, p: Any) -> Optional[Nodo]:
    """«3 elementos al azar de lista» → ``random.sample(lista, 3)``."""
    n: Nodo = v["n"]
    lista: Nodo = v["l"]
    if not _es_numero(n) or not _es_coleccion(lista) or (lista.es_literal and lista.tipo != "str"):
        return None
    return p.nodo("random.sample(%s, %s)" % (_en_fila(lista), n.codigo), "list", [lista, n], importa=("random",))


def _con_repeticion(v: Valores, p: Any) -> Optional[Nodo]:
    """«3 al azar de lista con repetición» → ``random.choices(lista, k=3)``."""
    n: Nodo = v["n"]
    lista: Nodo = v["l"]
    if not _es_numero(n) or not _es_coleccion(lista) or (lista.es_literal and lista.tipo != "str"):
        return None
    return p.nodo("random.choices(%s, k=%s)" % (_en_fila(lista), n.codigo), "list", [lista, n], importa=("random",))


def _barajado(v: Valores, p: Any) -> Optional[Nodo]:
    """«lista barajada» → una copia desordenada (la original no cambia)."""
    x: Nodo = v["x"]
    if not _es_coleccion(x) or x.es_literal:
        return None
    return p.nodo("random.sample(%s, len(%s))" % (_en_fila(x), x.codigo), "list", [x], importa=("random",))


def _barajar(v: Valores, p: Any) -> Optional[Resultado]:
    destino = v["l"]
    if destino.nuevos or destino.tipo not in (None, "list"):
        return None
    return Resultado("random.shuffle(%s)" % destino.codigo, importa=frozenset(["random"]))


def _dado(v: Valores, p: Any) -> Optional[Nodo]:
    """Un dado de 6 caras, de las que se digan, o varios dados sumados."""
    caras = "6"
    hijos: List[Nodo] = []
    if "c" in v:
        c: Nodo = v["c"]
        if not _es_numero(c):
            return None
        caras = c.codigo
        hijos.append(c)
    if "n" in v:
        n: Nodo = v["n"]
        if not _es_numero(n) or p.entero(n) == 1:
            return None
        hijos.append(n)
        texto = "sum(random.randint(1, %s) for _ in range(%s))" % (caras, n.codigo)
        return p.nodo(texto, "int", hijos, importa=("random",))
    return p.nodo("random.randint(1, %s)" % caras, "int", hijos, importa=("random",))


def _semilla(v: Valores, p: Any) -> Optional[Resultado]:
    n: Nodo = v["n"]
    if n.desconocido or n.tipo in ("list", "dict", "set", "tuple", "range", "none", "func", "clase", "modulo"):
        return None
    return Resultado("random.seed(%s)" % n.codigo, importa=frozenset(["random"]))


# ---------------------------------------------------------------------------
# Tiempo
# ---------------------------------------------------------------------------


def _hora(v: Valores, p: Any) -> Nodo:
    """«la hora» es un texto («10:30:05»); en una condición, el número de la hora."""
    fin = p.actual[1]
    if _sigue(p, "y") and any(p.t[k].clave in ("minutos", "minuto") for k in range(fin + 1, min(fin + 3, p.n))):
        return None  # «la hora y los minutos» es otra entrada
    if p.condicion:
        return p.nodo("datetime.datetime.now().hour", "int", importa=("datetime",))
    return p.nodo("time.strftime('%H:%M:%S')", "str", importa=("time",))


def _hora_comparada(operador: str):
    """«son más de las 8» → ``datetime.datetime.now().hour >= 8`` (las horas van de 0 a 23)."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        if "a" in v:
            a: Nodo = v["a"]
            b: Nodo = v["b"]
            if not (_es_numero(a) and _es_numero(b)):
                return None
            texto = "%s <= datetime.datetime.now().hour < %s" % (a.codigo, b.codigo)
            return p.nodo(texto, "bool", [a, b], importa=("datetime",), comparacion="hora")
        h: Nodo = v["h"]
        if not _es_numero(h):
            return None
        texto = "datetime.datetime.now().hour %s %s" % (operador, h.codigo)
        return p.nodo(texto, "bool", [h], importa=("datetime",), comparacion="hora")

    return codigo


def _hora_en_punto(v: Valores, p: Any) -> Optional[Nodo]:
    h: Nodo = v["h"]
    if not _es_numero(h):
        return None
    texto = "datetime.datetime.now().hour == %s and datetime.datetime.now().minute == 0" % h.codigo
    return p.nodo(texto, "bool", [h], importa=("datetime",), comparacion="hora")


def _segundos_desde(factor: int):
    """«los segundos desde inicio» → ``time.time() - inicio`` (un cronómetro)."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        # «desde el inicio» sin haber guardado antes el reloj: Python no sabe cuándo empezó
        # el programa (se queda como texto); «desde 1970» es el reloj tal cual.
        if factor == 1 and x.es_literal and x.valor == 1970:
            return p.nodo("time.time()", "float", importa=("time",))  # el reloj cuenta desde 1970
        if x.desconocido or x.es_literal or not _es_numero(x):
            return None
        texto = "time.time() - %s" % p.envolver(x)
        if factor != 1:
            texto = "round((%s) * %d)" % (texto, factor)
            return p.nodo(texto, "int", [x], importa=("time",))
        return p.nodo(texto, "float", [x], importa=("time",))

    return codigo


# ---------------------------------------------------------------------------
# Fechas
# ---------------------------------------------------------------------------

_MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
    "noviembre", "diciembre",
)
_NUMERO_MES = {mes: i + 1 for i, mes in enumerate(_MESES)}
_NUMERO_MES["setiembre"] = 9
_DIAS_SEMANA = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_NUMERO_DIA = {normalizar(dia): i for i, dia in enumerate(_DIAS_SEMANA)}

#: Código de la entrada «la fecha de hoy» (un texto): como fecha, es el día de hoy.
_HOY_TEXTO = "datetime.date.today().strftime('%d/%m/%Y')"
_HOY = "datetime.date.today()"
_AHORA = "datetime.datetime.now().replace(microsecond=0)"

_RE_DIA_MES_ANO = re.compile(r"^(\d{1,2})([/-])(\d{1,2})(?:\2(\d{4}|\d{2}))?$")
_RE_ANO_MES_DIA = re.compile(r"^(\d{4})([/-])(\d{1,2})\2(\d{1,2})$")
_RE_EN_LETRA = re.compile(r"^(\d{1,2}) de ([a-zñ]+)(?: (?:de|del) (\d{4}))?$")


def _leer_fecha(texto: str) -> Optional[Tuple[Optional[int], int, int]]:
    """«25/12/2026», «2026-12-25», «25 de diciembre de 2026» o «25/12» → (año, mes, día)."""
    limpio = re.sub(r"\s+", " ", normalizar(texto).strip())
    limpio = re.sub(r"\s*([/-])\s*", r"\1", limpio)
    ano: Optional[int]
    m = _RE_ANO_MES_DIA.match(limpio)
    if m:
        ano, mes, dia = int(m.group(1)), int(m.group(3)), int(m.group(4))
    else:
        m = _RE_DIA_MES_ANO.match(limpio)
        if m:
            dia, mes = int(m.group(1)), int(m.group(3))
            ano = int(m.group(4)) if m.group(4) else None
            if ano is not None and ano < 100:
                # «5/3/90» es de 1990 y «5/3/27», de 2027.
                ano += 2000 if ano <= datetime.date.today().year % 100 + 10 else 1900
        else:
            m = _RE_EN_LETRA.match(limpio)
            if not m or m.group(2) not in _NUMERO_MES:
                return None
            dia, mes = int(m.group(1)), _NUMERO_MES[m.group(2)]
            ano = int(m.group(3)) if m.group(3) else None
    try:
        datetime.date(ano if ano is not None else 2000, mes, dia)  # 2000 es bisiesto: vale el 29/2
    except ValueError:
        return None
    return ano, mes, dia


def _codigo_fecha(ano: Optional[int], mes: int, dia: int) -> str:
    if ano is None:
        return "datetime.date(datetime.date.today().year, %d, %d)" % (mes, dia)
    return "datetime.date(%d, %d, %d)" % (ano, mes, dia)


def _fecha_escrita(n: Nodo, p: Any) -> Optional[Tuple[Optional[int], int, int]]:
    """Una fecha escrita tal cual: «25/12/2026» (que si no sería una división) o '25/12/2026'."""
    if n.es_literal and isinstance(n.valor, str) and not n.desconocido:
        return _leer_fecha(n.valor)
    i, j = n.inicio, n.fin
    while i < j and p.t[i].tipo == PALABRA and p.t[i].clave in RELLENO:
        i += 1
    piezas = p.t[i:j]
    if len(piezas) not in (3, 5):
        return None
    for k, pieza in enumerate(piezas):
        if k % 2 == 0 and (pieza.tipo != NUMERO or not pieza.clave.isdigit()):
            return None
        if k % 2 == 1 and (pieza.tipo != SIMBOLO or pieza.clave not in "/-" or not pieza.pegado):
            return None
        if k > 0 and not pieza.pegado:
            return None
    return _leer_fecha(p.texto_original(i, j))


def _fecha_con_numeros(v: Valores, p: Any) -> Optional[Nodo]:
    """«25/12/2026» o «2026-12-25» escrito todo junto: una fecha, no una división."""
    i, j = p.actual
    while i < j and p.t[i].tipo == PALABRA and p.t[i].clave in RELLENO:
        i += 1
    piezas = p.t[i:j]
    if len(piezas) != 5 or piezas[1].clave != piezas[3].clave:
        return None
    if not (len(piezas[0].clave) == 4 or len(piezas[4].clave) == 4):
        return None  # sin un año de cuatro cifras puede ser una cuenta («10/2/5»)
    escrita = _fecha_escrita(Nodo(codigo="", inicio=i, fin=j), p)
    if escrita is None or escrita[0] is None:
        return None
    return p.nodo(_codigo_fecha(*escrita), "fecha", importa=("datetime",))


def _fecha(n: Any, p: Any) -> Optional[Nodo]:
    """Un hueco convertido en una fecha (un día del calendario), o None si no lo es."""
    if not isinstance(n, Nodo) or n.comparacion:
        return None
    escrita = _fecha_escrita(n, p)
    if escrita is not None:
        return p.nodo(_codigo_fecha(*escrita), "fecha", importa=("datetime",), inicio=n.inicio, fin=n.fin)
    if n.codigo in (_HOY_TEXTO, _HOY):
        return p.nodo(_HOY, "fecha", importa=("datetime",), inicio=n.inicio, fin=n.fin)
    if n.tipo == "fecha":
        return n
    if n.desconocido or n.desconocidas or n.es_literal:
        return None
    if n.tipo == "str":
        # Una fecha guardada como texto («x vale hoy» guarda «20/12/2026»).
        return p.nodo("_es.como_fecha(%s)" % n.codigo, "fecha", [n])
    if n.tipo in _NO_NUMERO + ("int", "float"):
        return None
    if n.tipo == "objeto" and n.nombre_simple:
        valor = p.sim.ns.get(n.nombre_simple)
        if isinstance(valor, datetime.date):
            return n.con(tipo="fecha")
    return p.nodo("_es.como_fecha(%s)" % n.codigo, "fecha", [n])


def _es_fecha_y_hora(n: Nodo) -> bool:
    return n.codigo.startswith("datetime.datetime.")


def _dentro_de(unidad: str, signo: str):
    """«dentro de 3 días» → hoy más 3 días; «hace 2 horas» → ahora menos 2 horas."""
    con_hora = unidad in ("hours", "minutes", "seconds")

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        n: Nodo = v["n"] if "n" in v else literal(1)  # «dentro de una semana»
        if not _es_numero(n):
            return None
        base = _AHORA if con_hora else _HOY
        texto = "%s %s datetime.timedelta(%s=%s)" % (base, signo, unidad, n.codigo)
        return p.nodo(texto, "fecha", [n], importa=("datetime",))

    return codigo


def _dias_desde_hoy(dias: int):
    def codigo(v: Valores, p: Any) -> Nodo:
        signo = "+" if dias > 0 else "-"
        return p.nodo("%s %s datetime.timedelta(days=%d)" % (_HOY, signo, abs(dias)), "fecha", importa=("datetime",))

    return codigo


def _fecha_mas(unidad: str, signo: str):
    """«la fecha de hoy más 3 días», «fecha menos 2 semanas»."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        f = _fecha(v["f"], p)
        n: Nodo = v["n"]
        if f is None or not _es_numero(n):
            return None
        texto = "%s %s datetime.timedelta(%s=%s)" % (p.envolver(f), signo, unidad, n.codigo)
        return p.nodo(texto, "fecha", [f, n], importa=("datetime",))

    return codigo


def _meses(n: Nodo, p: Any, por: int) -> str:
    """Los meses que son ``n`` (meses, o años si ``por`` es 12), calculados ya si es un número."""
    valor = p.entero(n)
    if valor is not None:
        return str(valor * por)
    return n.codigo if por == 1 else "%d * %s" % (por, p.envolver(n))


def _dentro_de_meses(por: int, signo: str):
    """«dentro de 2 meses», «hace 1 año»: la misma fecha unos meses (o años) después o antes."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        n: Nodo = v["n"] if "n" in v else literal(1)  # «dentro de un mes», «hace un año»
        if not _es_numero(n):
            return None
        meses = _meses(n, p, por)
        if signo == "-":
            meses = "-" + (meses if meses.isdigit() else "(%s)" % meses)
        return p.nodo("_es.fecha_mas_meses(%s, %s)" % (_HOY, meses), "fecha", [n], importa=("datetime",))

    return codigo


def _fecha_mas_meses(por: int, signo: str):
    """«la fecha 31/1/2027 más 1 mes» → ``_es.fecha_mas_meses(datetime.date(2027, 1, 31), 1)``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        f = _fecha(v["f"], p)
        n: Nodo = v["n"]
        if f is None or not _es_numero(n):
            return None
        meses = _meses(n, p, por)
        if signo == "-":
            meses = "-" + (meses if meses.isdigit() else "(%s)" % meses)
        return p.nodo("_es.fecha_mas_meses(%s, %s)" % (f.codigo, meses), "fecha", [f, n])

    return codigo


def _fecha_de(v: Valores, p: Any) -> Optional[Nodo]:
    """«la fecha de dentro de 3 días», «el día de mañana»: lo que ya es una fecha."""
    f: Nodo = v["f"]
    if f.tipo == "fecha" and not f.comparacion:
        return f
    escrita = _fecha_escrita(f, p)
    if escrita is not None:
        return p.nodo(_codigo_fecha(*escrita), "fecha", importa=("datetime",))
    return None


def _fecha_literal(v: Valores, p: Any) -> Optional[Nodo]:
    """«la fecha 25/12/2026» → ``datetime.date(2026, 12, 25)``."""
    f: Nodo = v["f"]
    escrita = _fecha_escrita(f, p)
    if escrita is None:
        if f.tipo == "fecha" and not f.comparacion:
            return f  # «la fecha 25/12/2026 más 7 días»: ya es una fecha
        if f.tipo == "str" and not f.desconocido and not f.es_literal:
            return p.nodo("_es.como_fecha(%s)" % f.codigo, "fecha", [f])
        return None
    return p.nodo(_codigo_fecha(*escrita), "fecha", importa=("datetime",))


def _fecha_en_letra_escrita(v: Valores, p: Any) -> Optional[Nodo]:
    """«25 de diciembre de 2026» (dentro de una cuenta con fechas)."""
    d: Nodo = v["d"]
    dia = p.entero(d)
    mes = _NUMERO_MES.get(_palabra(v["m"]))
    if dia is None or mes is None:
        return None
    ano: Optional[int] = None
    if "a" in v:
        ano = p.entero(v["a"])
        if ano is None or ano < 1:
            return None
    try:
        datetime.date(ano if ano is not None else 2000, mes, dia)
    except ValueError:
        return None
    return p.nodo(_codigo_fecha(ano, mes, dia), "fecha", importa=("datetime",))


def _dato_de_fecha(atributo: str):
    """«el año de nacimiento» → ``nacimiento.year`` (si «nacimiento» es una fecha)."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        f = _fecha(v["f"], p)
        if f is None:
            return None
        return p.nodo("%s.%s" % (p.envolver(f), atributo), "int", [f])

    return codigo


def _hoy_dato(atributo: str):
    def codigo(v: Valores, p: Any) -> Nodo:
        return p.nodo("%s.%s" % (_HOY, atributo), "int", importa=("datetime",))

    return codigo


def _ayuda_de_fecha(ayuda: str, extra: str = "", tipo: str = "str"):
    """``_es.ayuda(fecha)``: el día de la semana, el nombre del mes..."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        if "f" in v:
            f = _fecha(v["f"], p)
            if f is None:
                return None
            if f.codigo == "_es.como_fecha(%s)" % v["f"].codigo:
                f = v["f"]  # estas ayudas ya entienden una fecha escrita en un texto
        else:
            f = p.nodo(_HOY, "fecha", importa=("datetime",))
        return p.nodo("_es.%s(%s%s)" % (ayuda, f.codigo, extra), tipo, [f])

    return codigo


def _nombre_del_mes(v: Valores, p: Any) -> Optional[Nodo]:
    """«el nombre del mes 3» → «marzo»; también de una fecha."""
    if "n" in v:
        n: Nodo = v["n"]
        if not _es_numero(n):
            return None
        return p.nodo("_es.nombre_del_mes(%s)" % n.codigo, "str", [n])
    return _ayuda_de_fecha("nombre_del_mes")(v, p)


def _formato(patron: str):
    """«la fecha de hoy en formato día/mes/año» → ``.strftime('%d/%m/%Y')``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        f = _fecha(v["f"], p)
        if f is None:
            return None
        return p.nodo("%s.strftime(%r)" % (p.envolver(f), patron), "str", [f])

    return codigo


def _dias_entre(desde_hoy: Optional[bool]):
    """Días que faltan hasta una fecha (``desde_hoy`` False), desde una fecha (True) o entre dos."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        if desde_hoy is None:
            a = _fecha(v["a"], p)
            b = _fecha(v["b"], p)
        elif desde_hoy:
            a, b = _fecha(v["f"], p), p.nodo(_HOY, "fecha", importa=("datetime",))
        else:
            a, b = p.nodo(_HOY, "fecha", importa=("datetime",)), _fecha(v["f"], p)
        if a is None or b is None:
            return None
        return p.nodo("(%s - %s).days" % (b.codigo, p.envolver(a)), "int", [a, b])

    return codigo


def _dias_hasta_fiesta(v: Valores, p: Any) -> Optional[Nodo]:
    """«cuántos días faltan para navidad»: los días hasta la próxima vez que llegue ese día."""
    inicio, fin = p.actual
    for largo in (5, 4, 3, 2, 1):
        if fin - largo <= inicio:
            continue
        nombre = " ".join(normalizar(p.t[k].original) for k in range(fin - largo, fin))
        if nombre in _FIESTAS:
            mes, dia = _FIESTAS[nombre]
            return p.nodo(
                "(_es.proxima_fecha(%d, %d) - %s).days" % (mes, dia, _HOY), "int", importa=("datetime",)
            )
    return None


def _decir_momento(que: str):
    """«¿qué hora es?»: se contesta con una frase («Son las 10:30.»)."""

    def codigo(v: Valores, p: Any) -> str:
        return "print(_es.decir_momento(%r))" % que

    return codigo


def _anos_desde(v: Valores, p: Any) -> Optional[Nodo]:
    f = _fecha(v["f"], p)
    if f is None:
        return None
    return p.nodo("_es.anos_cumplidos(%s)" % f.codigo, "int", [f])


def _tal_cual(v: Valores, p: Any) -> Nodo:
    """Lo escrito, como texto: «mañana por la mañana» no es multiplicar dos fechas."""
    inicio, fin = p.actual
    return literal(p.texto_original(inicio, fin), inicio=inicio, fin=fin)


def _fecha_segura(n: Any, p: Any) -> Optional[Nodo]:
    """Como :func:`_fecha`, pero solo si se sabe que es una fecha (no una variable cualquiera)."""
    f = _fecha(n, p)
    if f is None or f.codigo.startswith("_es.como_fecha("):
        return None
    return f


def _es_dia(negado: bool):
    """«si hoy es sábado» → ``_es.dia_de_la_semana(datetime.date.today()) == 'sábado'``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        dia = _NUMERO_DIA.get(p.t[p.actual[1] - 1].clave)
        # «si día es lunes» con un texto en «día» es la comparación de siempre.
        f = _fecha_segura(v["f"], p)
        if dia is None or f is None:
            return None
        texto = "_es.dia_de_la_semana(%s) %s %r" % (f.codigo, "!=" if negado else "==", _DIAS_SEMANA[dia])
        return p.nodo(texto, "bool", [f], sujeto=f, comparacion="dia")

    return codigo


def _fin_de_semana(negado: bool):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        f = _fecha(v["f"], p)
        if f is None:
            return None
        texto = "%s.weekday() %s 5" % (p.envolver(f), "<" if negado else ">=")
        return p.nodo(texto, "bool", [f], sujeto=f, comparacion="semana")

    return codigo


def _bisiesto(negado: bool):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        a: Nodo = v["a"]
        if not _es_numero(a):
            return None
        texto = "calendar.isleap(%s)" % a.codigo
        if negado:
            texto = "not " + texto
        return p.nodo(texto, "bool", [a], importa=("calendar",), sujeto=a, comparacion="bisiesto")

    return codigo


def _dias_del_mes(v: Valores, p: Any) -> Optional[Nodo]:
    """«cuántos días tiene febrero de 2024» → ``calendar.monthrange(2024, 2)[1]``."""
    mes: Optional[str] = None
    hijos: List[Nodo] = []
    m: Nodo = v["m"]
    if m.es_literal and isinstance(m.valor, str):
        numero = _NUMERO_MES.get(_palabra(m))
        if numero is None:
            if not _palabra(m).isdigit():
                return None
            numero = int(_palabra(m))
            if not 1 <= numero <= 12:
                return None
        mes = str(numero)
    if mes is None:
        return None
    if "a" in v:
        a: Nodo = v["a"]
        if not _es_numero(a):
            return None
        ano = a.codigo
        hijos.append(a)
    else:
        ano = "%s.year" % _HOY
    nodo = p.nodo("calendar.monthrange(%s, %s)[1]" % (ano, mes), "int", hijos, importa=("calendar", "datetime"))
    if "a" in v:
        nodo = nodo.con(importa=frozenset(["calendar"]) | v["a"].importa)
    return nodo


# ---------------------------------------------------------------------------
# Estadística y recuentos
# ---------------------------------------------------------------------------


def _estadistica(funcion: str, tipo: Optional[str] = None, extra: str = ""):
    """``statistics.funcion(datos)``: con una lista, o con varios números sueltos."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        elementos = list(v["xs"])
        if len(elementos) == 1:
            x = elementos[0]
            if not _es_coleccion(x) or x.es_literal:
                return None
            datos = x.codigo
        else:
            if not all(_es_numero(e) or (e.es_literal and e.tipo == "str") for e in elementos):
                return None
            datos = "[%s]" % ", ".join(e.codigo for e in elementos)
        return p.nodo("statistics.%s(%s%s)" % (funcion, datos, extra), tipo, elementos, importa=("statistics",))

    return codigo


def _recuento(palabras: bool):
    """«cuántas veces sale cada letra de texto» → ``collections.Counter(texto)``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if not _es_coleccion(x):
            return None
        if palabras and x.tipo in ("str", None) and not x.es_literal:
            datos = "%s.split()" % p.envolver(x) if x.tipo == "str" else x.codigo
        elif palabras and x.es_literal:
            datos = "%s.split()" % x.codigo
        else:
            datos = x.codigo
        return p.nodo("collections.Counter(%s)" % datos, "dict", [x], importa=("collections",))

    return codigo


def _mas_repetidos(palabras: bool):
    """«los 3 más repetidos de palabras» → ``collections.Counter(palabras).most_common(3)``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        n: Nodo = v["n"]
        x: Nodo = v["x"]
        if not _es_numero(n) or not _es_coleccion(x):
            return None
        datos = "%s.split()" % p.envolver(x) if palabras and x.tipo == "str" else x.codigo
        texto = "collections.Counter(%s).most_common(%s)" % (datos, n.codigo)
        return p.nodo(texto, "list", [n, x], importa=("collections",))

    return codigo


def _importar_fechas(v: Valores, p: Any) -> Resultado:
    """«importa fecha y hora»: un solo módulo (no «datetime» y otro llamado «hora»)."""
    return Resultado("import datetime", define=[("datetime", "modulo")])


# ---------------------------------------------------------------------------
# Mostrar un resultado que lleva «y» dentro
# ---------------------------------------------------------------------------

#: Módulos de esta área (y las ayudas que usan): lo que sale de sus entradas.
_MIS_MODULOS = frozenset(["math", "random", "time", "datetime", "calendar", "statistics", "collections"])
_MIS_AYUDAS = (
    "_es.es_primo(", "_es.dia_de_la_semana(", "_es.nombre_del_mes(", "_es.fecha_en_letra(", "_es.anos_cumplidos(",
    "_es.como_fecha(", "_es.al_azar(", "_es.fecha_mas_meses(",
)


def _mostrar_resultado(v: Valores, p: Any) -> Optional[str]:
    """«muestra la hora y minutos», «muestra los días entre el 1/1/2026 y el 25/12/2026».

    «muestra» parte lo que sigue por las «y» (son varias cosas que enseñar). Si
    así quedan palabras sueltas pero todo junto es un resultado de esta área
    sin ninguna palabra suelta, se enseña ese resultado.
    """
    x: Nodo = v["x"]
    if not isinstance(x, Nodo) or x.desconocido or x.desconocidas or x.dudoso:
        return None
    if not (x.importa & _MIS_MODULOS or any(ayuda in x.codigo for ayuda in _MIS_AYUDAS)):
        return None
    return "print(%s)" % x.codigo


def _el_mas_repetido(palabras: bool):
    """«la letra que más se repite en texto» → ``collections.Counter(texto).most_common(1)[0][0]``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if not _es_coleccion(x) or (x.es_literal and x.tipo != "str"):
            return None
        datos = "%s.split()" % p.envolver(x) if palabras and x.tipo in ("str", None) else x.codigo
        texto = "collections.Counter(%s).most_common(1)[0][0]" % datos
        return p.nodo(texto, "str" if x.tipo == "str" else None, [x], importa=("collections",))

    return codigo


ENTRADAS: List[Entrada] = [
    # =======================================================================
    # Azar
    # =======================================================================
    Entrada(
        python="random.randint(a, b)",
        formas=[
            "(numero al azar|numero aleatorio|al azar|aleatorio|numero entero al azar|entero al azar|numero entero aleatorio|entero aleatorio) (entre|de|desde) {a} (y|a|hasta) {b}",
            "<modulos_elegir> (un numero|numero) (entre|de|desde) {a} (y|a|hasta) {b} [<modulos_azar>]",
            "(sortea|sortear) [un numero] (entre|de|desde) {a} (y|a|hasta) {b}",
            "(numero|numero entero|entero) (entre|de|desde) {a} (y|a|hasta) {b} <modulos_azar>",
            "(genera|generar) (numero|numero entero|entero) [<modulos_azar>] (entre|de|desde) {a} (y|a|hasta) {b} [<modulos_azar>]",
        ],
        codigo=_al_azar,
        categoria="Azar",
        descripcion="Un número entero al azar entre dos (los dos pueden salir)",
        ejemplos=[
            ("n vale un número al azar entre 1 y 10", "n = random.randint(1, 10)"),
            ("muestra un número aleatorio del 1 al 100", "print(random.randint(1, 100))"),
            ("muestra elige un número entre 1 y 6", "print(random.randint(1, 6))"),
        ],
    ),
    Entrada(
        python="random.random()",
        formas=[
            "(numero decimal al azar|decimal al azar|numero decimal aleatorio|decimal aleatorio|numero con decimales al azar)",
            "(numero al azar|numero aleatorio|un aleatorio)",
            "(numero al azar|numero aleatorio|al azar) (entre 0 y 1|de 0 a 1) con decimales",
            "(genera|generar) (numero|numero decimal|decimal|numero con decimales) <modulos_azar>",
        ],
        codigo=_decimal_al_azar,
        tipo="float",
        categoria="Azar",
        descripcion="Un número decimal al azar entre 0 y 1 (el 1 no sale nunca)",
        ejemplos=[
            ("x vale un número decimal al azar", "x = random.random()"),
            ("muestra un número aleatorio", "print(random.random())"),
        ],
    ),
    Entrada(
        python="random.uniform(a, b)",
        formas=[
            "(numero decimal al azar|decimal al azar|numero decimal aleatorio|decimal aleatorio|numero con decimales al azar|numero con decimales aleatorio) (entre|de|desde) {a} (y|a|hasta) {b}",
            "(numero al azar|numero aleatorio|al azar|aleatorio) con decimales (entre|de|desde) {a} (y|a|hasta) {b}",
            "(numero al azar|numero aleatorio|al azar|aleatorio) (entre|de|desde) {a} (y|a|hasta) {b} con decimales",
            "(genera|generar) (numero decimal|decimal|numero con decimales) [<modulos_azar>] (entre|de|desde) {a} (y|a|hasta) {b}",
        ],
        codigo=_decimal_al_azar,
        tipo="float",
        categoria="Azar",
        descripcion="Un número con decimales al azar entre dos",
        ejemplos=[("muestra un decimal al azar entre 1 y 10", "print(random.uniform(1, 10))")],
    ),
    Entrada(
        python="random.choice(lista)",
        formas=[
            "(uno al azar de|una al azar de|elemento al azar de|cualquiera de|al azar uno de|uno aleatorio de|una aleatoria de|elemento aleatorio de|valor al azar de|numero al azar de|nombre al azar de|alguno de) {x}",
            "<modulos_elegir> (uno|una|algo|cualquiera|alguno|alguna|un elemento) [<modulos_azar>] de {x} [<modulos_azar>]",
        ],
        codigo=_elegir,
        categoria="Azar",
        descripcion="Un elemento al azar de una lista",
        ejemplos=[
            ("muestra uno al azar de lista", "print(random.choice(lista))"),
            ("ganador vale elige uno de frutas", "ganador = random.choice(frutas)"),
        ],
    ),
    Entrada(
        python="random.choice(lista)",
        formas=["<modulos_elegir> {x}"],
        codigo=_elegir_suelto,
        categoria="Azar",
        descripcion="Elegir al azar de una lista diciendo solo su nombre (elige frutas, coge cartas)",
        ejemplos=[("ganador vale elige frutas", "ganador = random.choice(frutas)")],
    ),
    Entrada(
        python="random.choice([a, b, c])",
        formas=[
            "<modulos_elegir> [uno|una] (entre|de entre) {xs:lista}",
            "<modulos_elegir> [uno|una] (al azar|aleatoriamente|a suertes|a boleo|a voleo|cualquiera) (entre|de entre|de) {xs:lista}",
            "(uno al azar entre|una al azar entre|al azar entre|cualquiera entre) {xs:lista}",
        ],
        codigo=_elegir_entre,
        categoria="Azar",
        descripcion="Uno al azar de los que se digan",
        ejemplos=[("jugada vale elige entre piedra, papel y tijera", "jugada = random.choice(['piedra', 'papel', 'tijera'])")],
    ),
    Entrada(
        python="random.choice(texto)",
        formas=[
            "(letra al azar|letra aleatoria|caracter al azar|caracter aleatorio) (de|del|entre las de) {x}",
            "(letra al azar|letra aleatoria|una letra cualquiera)",
        ],
        codigo=_letra_al_azar,
        categoria="Azar",
        descripcion="Una letra al azar (de un texto, o del abecedario)",
        ejemplos=[("muestra una letra al azar de nombre", "print(random.choice(nombre))")],
    ),
    Entrada(
        python="random.choice(texto.split())",
        formas=["(palabra al azar|palabra aleatoria|una palabra cualquiera) (de|del) {x}"],
        codigo=_palabra_al_azar,
        categoria="Azar",
        descripcion="Una palabra al azar de un texto (o de una lista de palabras)",
        ejemplos=[("muestra una palabra al azar de texto", "print(random.choice(texto.split()))")],
    ),
    Entrada(
        python="random.sample(lista, n)",
        formas=[
            "{n} [<modulos_cosas>] [distintos|distintas|diferentes] <modulos_azar> [sin repetir|distintos|distintas|diferentes] de {l}",
            "{n} [<modulos_cosas>] (sin repetir|distintos|distintas|diferentes) <modulos_azar> de {l}",
            "<modulos_elegir> {n} [<modulos_cosas>] [<modulos_azar>|distintos|distintas|sin repetir] de {l} [<modulos_azar>]",
            "(muestra al azar|muestra aleatoria) de {n} [<modulos_cosas>] de {l}",
        ],
        codigo=_muestra,
        precedencia=POSTFIJO,
        tipo="list",
        categoria="Azar",
        descripcion="Varios elementos al azar de una lista, sin repetir ninguno",
        ejemplos=[
            ("muestra 3 elementos al azar de lista", "print(random.sample(lista, 3))"),
            ("premiados vale elige 2 de palabras", "premiados = random.sample(palabras, 2)"),
        ],
    ),
    Entrada(
        python="random.choices(lista, k=n)",
        formas=[
            "{n} [<modulos_cosas>] <modulos_azar> de {l} (con repeticion|con repeticiones|pudiendo repetir|que se pueden repetir|repitiendo|aunque se repitan)",
            "<modulos_elegir> {n} [<modulos_cosas>] [<modulos_azar>] de {l} (con repeticion|con repeticiones|pudiendo repetir|que se pueden repetir|repitiendo|aunque se repitan)",
        ],
        codigo=_con_repeticion,
        precedencia=POSTFIJO,
        tipo="list",
        categoria="Azar",
        descripcion="Varios al azar de una lista, aunque alguno se repita",
        ejemplos=[("muestra 5 al azar de lista con repetición", "print(random.choices(lista, k=5))")],
    ),
    Entrada(
        python="random.shuffle(lista)",
        formas=[
            "(baraja|mezcla|desordena|barajar|mezclar|desordenar|revuelve|revolver) {l:destino} [<modulos_azar>]",
            "(pon|deja) {l:destino} en orden (aleatorio|al azar)",
        ],
        codigo=_barajar,
        clase="sentencia",
        categoria="Azar",
        descripcion="Desordena una lista al azar (cambia la propia lista)",
        ejemplos=[("baraja lista", "random.shuffle(lista)"), ("pon frutas en orden aleatorio", "random.shuffle(frutas)")],
    ),
    Entrada(
        python="random.sample(lista, len(lista))",
        formas=[
            "{x} (barajada|barajado|barajadas|barajados|desordenada|desordenado|desordenadas|desordenados|mezclada|mezclado|mezcladas|mezclados|en orden aleatorio|en orden al azar)",
        ],
        codigo=_barajado,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="list",
        categoria="Azar",
        descripcion="Una copia desordenada al azar (la lista original no cambia)",
        ejemplos=[("muestra frutas desordenadas", "print(random.sample(frutas, len(frutas)))")],
    ),
    Entrada(
        python="random.randint(1, 6)",
        formas=[
            "<modulos_tirar> dado [de {c} caras]",
            "(tira un dado|un dado|dado)",
            "(tira un dado|un dado|dado) de {c} caras",
            "<modulos_tirar> {n} dados [de {c} caras]",
            "(resultado de un dado|lo que sale en el dado|tirada de dado|tirada de un dado)",
        ],
        codigo=_dado,
        tipo="int",
        categoria="Azar",
        descripcion="Tira un dado (de 6 caras, o de las que se digan); con varios dados, los suma",
        ejemplos=[
            ("tira un dado", "random.randint(1, 6)"),
            ("muestra tira un dado de 20 caras", "print(random.randint(1, 20))"),
            ("suma vale tira dos dados", "suma = sum(random.randint(1, 6) for _ in range(2))"),
        ],
    ),
    Entrada(
        python="random.choice(['cara', 'cruz'])",
        formas=[
            "(cara o cruz|a cara o cruz|cruz o cara)",
            "<modulos_tirar> [una] moneda [al aire]",
            "(moneda al aire|lanzamiento de moneda|resultado de la moneda)",
        ],
        codigo=lambda v, p: p.nodo("random.choice(['cara', 'cruz'])", "str", importa=("random",)),
        tipo="str",
        categoria="Azar",
        descripcion="Lanza una moneda: sale cara o cruz",
        ejemplos=[("muestra cara o cruz", "print(random.choice(['cara', 'cruz']))"), ("tira una moneda", "random.choice(['cara', 'cruz'])")],
    ),
    Entrada(
        python="random.choice([True, False])",
        formas=["(verdadero o falso al azar|al azar verdadero o falso|si o no al azar|al azar si o no)"],
        codigo=lambda v, p: p.nodo("random.choice([True, False])", "bool", importa=("random",)),
        tipo="bool",
        categoria="Azar",
        descripcion="Verdadero o falso, al azar (como una moneda)",
        ejemplos=[("suerte vale verdadero o falso al azar", "suerte = random.choice([True, False])")],
    ),
    Entrada(
        python="random.seed(n)",
        formas=[
            "(usa|fija|pon|establece|cambia) semilla [aleatoria|del azar|de los aleatorios] [a|en|=|de] {n}",
            "semilla [aleatoria|del azar|de los aleatorios] [a|en|=|de] {n}",
        ],
        codigo=_semilla,
        clase="sentencia",
        categoria="Azar",
        descripcion="Fija la semilla del azar: con la misma semilla salen siempre los mismos números",
        ejemplos=[("usa la semilla 42", "random.seed(42)")],
    ),
    # =======================================================================
    # Matemáticas
    # =======================================================================
    Entrada(
        python="math.sqrt(x)",
        formas=["(raiz cuadrada|raiz) de {x}"],
        codigo="math.sqrt({x})",
        tipo="float",
        importa=("math",),
        categoria="Matemáticas",
        descripcion="La raíz cuadrada",
        ejemplos=[("muestra la raíz cuadrada de 16", "print(math.sqrt(16))")],
    ),
    Entrada(
        python="math.isqrt(x)",
        formas=["(raiz cuadrada entera|raiz entera) de {x}"],
        codigo=_mat("isqrt", "int"),
        tipo="int",
        categoria="Matemáticas",
        descripcion="La raíz cuadrada sin decimales (redondeada hacia abajo)",
        ejemplos=[("muestra la raíz entera de 20", "print(math.isqrt(20))")],
    ),
    Entrada(
        python="x ** (1 / 3)",
        formas=["(raiz cubica|raiz tercera) de {x}"],
        codigo=_raiz_cubica,
        tipo="float",
        categoria="Matemáticas",
        descripcion="La raíz cúbica (también de los negativos)",
        ejemplos=[("muestra la raíz cúbica de 27", "print(27 ** (1 / 3))")],
    ),
    Entrada(
        python="x ** (1 / n)",
        formas=["raiz {i:texto} de {x}", "raiz (de indice|con indice|de orden) {n} de {x}"],
        codigo=_raiz_enesima,
        tipo="float",
        categoria="Matemáticas",
        descripcion="La raíz cuarta, quinta... de un número",
        ejemplos=[("muestra la raíz quinta de 32", "print(32 ** (1 / 5))"), ("muestra la raíz de índice 4 de 81", "print(81 ** (1 / 4))")],
    ),
    Entrada(
        python="math.pi",
        formas=["(pi|numero pi|valor de pi|constante pi)"],
        codigo="math.pi",
        tipo="float",
        importa=("math",),
        categoria="Matemáticas",
        descripcion="El número pi (3,14159...)",
        ejemplos=[("area vale pi por 2 al cuadrado", "area = math.pi * 2 ** 2")],
    ),
    Entrada(
        python="math.e",
        formas=["(numero e|constante e|numero de euler|constante de euler|valor de e)"],
        codigo="math.e",
        tipo="float",
        importa=("math",),
        categoria="Matemáticas",
        descripcion="El número e (2,71828...)",
        ejemplos=[("muestra el número e", "print(math.e)")],
    ),
    Entrada(
        python="math.inf",
        formas=["(infinito|mas infinito|numero infinito)"],
        codigo="math.inf",
        tipo="float",
        importa=("math",),
        categoria="Matemáticas",
        descripcion="Infinito: un número más grande que cualquier otro",
        ejemplos=[("record vale infinito", "record = math.inf")],
    ),
    Entrada(
        python="math.ceil(x)",
        formas=[
            "(redondea hacia arriba|redondeo hacia arriba de|redondear hacia arriba|techo de|redondea por arriba|redondeo por arriba de) {x}",
            "(redondea|redondear) {x} (hacia arriba|por arriba|para arriba)",
            "{x} (redondeado|redondeada|redondeados|redondeadas) (hacia arriba|por arriba|para arriba)",
        ],
        codigo="math.ceil({x})",
        tipo="int",
        sufijo=ADJETIVO,
        importa=("math",),
        categoria="Matemáticas",
        descripcion="Redondea hacia arriba (al entero siguiente)",
        ejemplos=[
            ("muestra redondea hacia arriba 2,1", "print(math.ceil(2.1))"),
            ("muestra 10 entre 3 redondeado hacia arriba", "print(math.ceil(10 / 3))"),
        ],
    ),
    Entrada(
        python="math.floor(x)",
        formas=[
            "(redondea hacia abajo|redondeo hacia abajo de|redondear hacia abajo|suelo de|redondea por abajo|redondeo por abajo de) {x}",
            "(redondea|redondear) {x} (hacia abajo|por abajo|para abajo)",
            "{x} (redondeado|redondeada|redondeados|redondeadas) (hacia abajo|por abajo|para abajo)",
        ],
        codigo="math.floor({x})",
        tipo="int",
        sufijo=ADJETIVO,
        importa=("math",),
        categoria="Matemáticas",
        descripcion="Redondea hacia abajo (al entero anterior)",
        ejemplos=[("muestra redondea hacia abajo 2,9", "print(math.floor(2.9))"), ("muestra redondea 7,8 hacia abajo", "print(math.floor(7.8))")],
    ),
    Entrada(
        python="math.trunc(x)",
        formas=[
            "(trunca|truncar|trunca a entero|truncado de|el truncado de) {x}",
            "{x} (truncado|truncada|truncados|truncadas)",
        ],
        codigo=_mat("trunc", "int"),
        tipo="int",
        sufijo=ADJETIVO,
        categoria="Matemáticas",
        descripcion="Quita los decimales sin redondear (también en los negativos: -2,7 da -2)",
        ejemplos=[("muestra trunca 3,9", "print(math.trunc(3.9))"), ("muestra -2,7 truncado", "print(math.trunc(-2.7))")],
    ),
    Entrada(
        python="math.modf(x)[0]",
        formas=["(parte decimal|la parte decimal|parte fraccionaria) de {x}"],
        codigo=_parte_decimal,
        tipo="float",
        categoria="Matemáticas",
        descripcion="Solo los decimales de un número (de 3,75 queda 0,75)",
        ejemplos=[("muestra la parte decimal de 3,75", "print(math.modf(3.75)[0])")],
    ),
    Entrada(
        python="math.sin(math.radians(x))",
        formas=[
            "(seno|sen) de {r} (<modulos_radianes>|en radianes)",
            "(seno|sen) en radianes de {r}",
            "(seno|sen) de {x} en grados",
            "(seno|sen) en grados de {x}",
            "(seno|sen) de {x} [<modulos_grados>]",
            "(seno|sen) (de|del) angulo [de] {r} (<modulos_radianes>|en radianes)",
            "(seno|sen) (de|del) angulo [de] {x} [<modulos_grados>]",
        ],
        codigo=_trigonometria("sin"),
        tipo="float",
        categoria="Matemáticas",
        descripcion="El seno de un ángulo en grados (o en radianes, si se dice)",
        ejemplos=[
            ("muestra el seno de 30 grados", "print(math.sin(math.radians(30)))"),
            ("muestra el seno de x en radianes", "print(math.sin(x))"),
        ],
    ),
    Entrada(
        python="math.cos(math.radians(x))",
        formas=[
            "(coseno|cos) de {r} (<modulos_radianes>|en radianes)",
            "(coseno|cos) en radianes de {r}",
            "(coseno|cos) de {x} en grados",
            "(coseno|cos) en grados de {x}",
            "(coseno|cos) de {x} [<modulos_grados>]",
            "(coseno|cos) (de|del) angulo [de] {r} (<modulos_radianes>|en radianes)",
            "(coseno|cos) (de|del) angulo [de] {x} [<modulos_grados>]",
        ],
        codigo=_trigonometria("cos"),
        tipo="float",
        categoria="Matemáticas",
        descripcion="El coseno de un ángulo en grados (o en radianes, si se dice)",
        ejemplos=[
            ("muestra el coseno de 60 grados", "print(math.cos(math.radians(60)))"),
            ("muestra el coseno de pi radianes", "print(math.cos(math.pi))"),
        ],
    ),
    Entrada(
        python="math.tan(math.radians(x))",
        formas=[
            "(tangente|tg) de {r} (<modulos_radianes>|en radianes)",
            "(tangente|tg) en radianes de {r}",
            "(tangente|tg) de {x} en grados",
            "(tangente|tg) en grados de {x}",
            "(tangente|tg) de {x} [<modulos_grados>]",
            "(tangente|tg) (de|del) angulo [de] {r} (<modulos_radianes>|en radianes)",
            "(tangente|tg) (de|del) angulo [de] {x} [<modulos_grados>]",
        ],
        codigo=_trigonometria("tan"),
        tipo="float",
        categoria="Matemáticas",
        descripcion="La tangente de un ángulo en grados (o en radianes, si se dice)",
        ejemplos=[("muestra la tangente de 45 grados", "print(math.tan(math.radians(45)))")],
    ),
    Entrada(
        python="math.degrees(math.asin(x))",
        formas=[
            "(arcoseno|arco seno|arcseno|arcsen|seno inverso) de {r} en radianes",
            "(arcoseno|arco seno|arcseno|arcsen|seno inverso) de {x} [en grados]",
            "angulo (cuyo|con) seno [es|vale|igual a] {x}",
        ],
        codigo=_trigonometria_inversa("asin"),
        tipo="float",
        categoria="Matemáticas",
        descripcion="El ángulo (en grados) que tiene ese seno",
        ejemplos=[("muestra el arcoseno de 0,5", "print(math.degrees(math.asin(0.5)))")],
    ),
    Entrada(
        python="math.degrees(math.acos(x))",
        formas=[
            "(arcocoseno|arco coseno|arccos|coseno inverso) de {r} en radianes",
            "(arcocoseno|arco coseno|arccos|coseno inverso) de {x} [en grados]",
            "angulo (cuyo|con) coseno [es|vale|igual a] {x}",
        ],
        codigo=_trigonometria_inversa("acos"),
        tipo="float",
        categoria="Matemáticas",
        descripcion="El ángulo (en grados) que tiene ese coseno",
        ejemplos=[("muestra el arcocoseno de 0,5", "print(math.degrees(math.acos(0.5)))")],
    ),
    Entrada(
        python="math.degrees(math.atan(x))",
        formas=[
            "(arcotangente|arco tangente|arctan|arctg|tangente inversa) de {r} en radianes",
            "(arcotangente|arco tangente|arctan|arctg|tangente inversa) de {x} [en grados]",
            "angulo (cuya|con) tangente [es|vale|igual a] {x}",
        ],
        codigo=_trigonometria_inversa("atan"),
        tipo="float",
        categoria="Matemáticas",
        descripcion="El ángulo (en grados) que tiene esa tangente",
        ejemplos=[("muestra la arcotangente de 1", "print(math.degrees(math.atan(1)))")],
    ),
    Entrada(
        python="math.radians(x)",
        formas=[
            "{x} <modulos_grados> (en|a) radianes",
            "(pasa|convierte|pasar|convertir) {x} <modulos_grados> a radianes",
            "radianes de {x} <modulos_grados>",
        ],
        codigo=_mat("radians"),
        tipo="float",
        sufijo=ADJETIVO,
        categoria="Matemáticas",
        descripcion="Pasa un ángulo de grados a radianes",
        ejemplos=[("muestra 180 grados en radianes", "print(math.radians(180))")],
    ),
    Entrada(
        python="math.degrees(x)",
        formas=[
            "{x} <modulos_radianes> (en|a) grados",
            "(pasa|convierte|pasar|convertir) {x} <modulos_radianes> a grados",
            "grados de {x} <modulos_radianes>",
        ],
        codigo=_mat("degrees"),
        tipo="float",
        sufijo=ADJETIVO,
        categoria="Matemáticas",
        descripcion="Pasa un ángulo de radianes a grados",
        ejemplos=[("muestra pi radianes en grados", "print(math.degrees(math.pi))")],
    ),
    Entrada(
        python="math.log(x)",
        formas=[
            "(logaritmo|log) (en base|de base|base) {b} de {x}",
            "(logaritmo|log) de {x} en base {b}",
            "(logaritmo|log) [neperiano|natural] de {x}",
            "ln de {x}",
        ],
        codigo=_logaritmo,
        tipo="float",
        categoria="Matemáticas",
        descripcion="El logaritmo neperiano (o en la base que se diga)",
        ejemplos=[
            ("muestra el logaritmo de x", "print(math.log(x))"),
            ("muestra el logaritmo en base 10 de 1000", "print(math.log10(1000))"),
            ("muestra el logaritmo de 8 en base 2", "print(math.log2(8))"),
            ("muestra el logaritmo en base 3 de 81", "print(math.log(81, 3))"),
        ],
    ),
    Entrada(
        python="math.log10(x)",
        formas=["(logaritmo|log) decimal de {x}", "log10 de {x}"],
        codigo=_mat("log10"),
        tipo="float",
        categoria="Matemáticas",
        descripcion="El logaritmo en base 10",
        ejemplos=[("muestra el logaritmo decimal de 100", "print(math.log10(100))")],
    ),
    Entrada(
        python="math.log2(x)",
        formas=["(logaritmo|log) binario de {x}", "log2 de {x}"],
        codigo=_mat("log2"),
        tipo="float",
        categoria="Matemáticas",
        descripcion="El logaritmo en base 2",
        ejemplos=[("muestra el logaritmo binario de 8", "print(math.log2(8))")],
    ),
    Entrada(
        python="math.exp(x)",
        formas=["e (elevado a|elevado al|a la) {x}", "(exponencial|funcion exponencial) de {x}"],
        codigo=_mat("exp"),
        tipo="float",
        categoria="Matemáticas",
        descripcion="El número e elevado a otro número",
        ejemplos=[("muestra e elevado a 2", "print(math.exp(2))"), ("muestra la exponencial de 1", "print(math.exp(1))")],
    ),
    Entrada(
        python="math.factorial(n)",
        formas=["(factorial|el factorial) de {x}", "{x} factorial"],
        codigo=_factorial,
        precedencia=POSTFIJO,
        tipo="int",
        categoria="Matemáticas",
        descripcion="El factorial: 5 por 4 por 3 por 2 por 1",
        ejemplos=[("muestra el factorial de 5", "print(math.factorial(5))"), ("muestra 4 factorial", "print(math.factorial(4))")],
    ),
    Entrada(
        python="math.gcd(a, b)",
        formas=["(maximo comun divisor|mcd|m c d|divisor comun mayor) (de|entre) {xs:lista}"],
        codigo=_mcd,
        tipo="int",
        categoria="Matemáticas",
        descripcion="El máximo común divisor de dos números (o de los de una lista)",
        ejemplos=[
            ("muestra el máximo común divisor de 12 y 18", "print(math.gcd(12, 18))"),
            ("muestra el mcd de numeros", "print(functools.reduce(math.gcd, numeros))"),
        ],
    ),
    Entrada(
        python="a * b // math.gcd(a, b)",
        formas=["(minimo comun multiplo|mcm|m c m|multiplo comun menor) (de|entre) {xs:lista}"],
        codigo=_mcm,
        tipo="int",
        categoria="Matemáticas",
        descripcion="El mínimo común múltiplo de dos números (o de los de una lista)",
        ejemplos=[
            ("muestra el mínimo común múltiplo de 4 y 6", "print(4 * 6 // math.gcd(4, 6))"),
            ("muestra el mcm de 4, 6 y 10", "print(functools.reduce(lambda a, b: a * b // math.gcd(a, b), [4, 6, 10]))"),
        ],
    ),
    Entrada(
        python="math.hypot(a, b)",
        formas=[
            "hipotenusa (de|con|para) [catetos|lados] {a} y {b}",
            "hipotenusa (de|del) triangulo (de|con) catetos {a} y {b}",
        ],
        codigo=_hipotenusa,
        tipo="float",
        categoria="Matemáticas",
        descripcion="La hipotenusa de un triángulo rectángulo con esos dos catetos",
        ejemplos=[("muestra la hipotenusa de 3 y 4", "print(math.hypot(3, 4))")],
    ),
    Entrada(
        python="math.prod(lista)",
        formas=["(producto|producto de todos|multiplicacion de todos) [los numeros] de {xs:lista}"],
        codigo=_producto,
        categoria="Matemáticas",
        descripcion="Todos los números de una lista multiplicados entre sí",
        ejemplos=[("muestra el producto de numeros", "print(math.prod(numeros))"), ("muestra el producto de 2, 3 y 4", "print(2 * 3 * 4)")],
    ),
    Entrada(
        python="math.comb(n, k)",
        formas=[
            "(combinaciones|numero de combinaciones) de {n} [elementos] (tomados|tomadas|cogidos|cogidas|elegidos|elegidas) de {k} en {k2}",
            "(combinaciones|numero de combinaciones) de {n} [elementos] en {k}",
            "(de cuantas maneras|de cuantas formas) se pueden (elegir|escoger|coger) {k} de {n}",
            "(numero combinatorio|coeficiente binomial) [de] {n} (sobre|y|en) {k}",
        ],
        codigo=_combinatoria("comb"),
        tipo="int",
        categoria="Matemáticas",
        descripcion="De cuántas maneras se pueden elegir unos pocos de un grupo (sin importar el orden)",
        ejemplos=[
            ("muestra las combinaciones de 5 en 2", "print(math.comb(5, 2))"),
            ("muestra de cuántas maneras se pueden elegir 2 de 5", "print(math.comb(5, 2))"),
        ],
    ),
    Entrada(
        python="math.perm(n, k)",
        formas=[
            "(variaciones|permutaciones|numero de variaciones) de {n} [elementos] (tomados|tomadas|cogidos|cogidas|elegidos|elegidas) de {k} en {k2}",
            "(variaciones|permutaciones|numero de variaciones) de {n} [elementos] en {k}",
            "(permutaciones|numero de permutaciones|maneras de ordenar) de {n} [elementos|cosas]",
            "(de cuantas maneras|de cuantas formas) se pueden ordenar {n} [elementos|cosas|personas]",
        ],
        codigo=_combinatoria("perm"),
        tipo="int",
        categoria="Matemáticas",
        descripcion="De cuántas maneras se pueden ordenar (importa el orden)",
        ejemplos=[
            ("muestra las variaciones de 5 en 2", "print(math.perm(5, 2))"),
            ("muestra las permutaciones de 4", "print(math.perm(4))"),
        ],
    ),
    Entrada(
        python="math.isclose(a, b)",
        formas=[
            "{a} (casi igual a|casi igual que|es casi igual a|es casi igual que|aproximadamente igual a|es aproximadamente igual a|mas o menos igual a|es mas o menos igual a|es casi) {b}",
        ],
        codigo=_casi_igual,
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Matemáticas",
        descripcion="Dos números casi iguales (para comparar decimales)",
        ejemplos=[("si 0,1 más 0,2 es casi igual a 0,3", "if math.isclose(0.1 + 0.2, 0.3):\n    pass")],
    ),
    Entrada(
        python="es primo",
        formas=["{a} (es|sea|son|sean) (primo|prima|primos|primas|numero primo|un numero primo|numeros primos)"],
        codigo=_primo(False),
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Matemáticas",
        descripcion="Es un número primo (solo se puede dividir entre 1 y entre sí mismo)",
        ejemplos=[("si n es primo", "if _es.es_primo(n):\n    pass")],
    ),
    Entrada(
        python="no es primo",
        formas=["{a} no (es|sea|son|sean) (primo|prima|primos|primas|numero primo|un numero primo|numeros primos)"],
        codigo=_primo(True),
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Matemáticas",
        descripcion="No es un número primo",
        ejemplos=[("si n no es primo", "if not _es.es_primo(n):\n    pass")],
    ),
    Entrada(
        python="[k for k in range(a, b + 1) if es primo]",
        formas=[
            "(primos|numeros primos) (de|desde|entre) {a} (a|hasta|y) {b}",
            "(primos|numeros primos) (hasta|menores que|menores de|hasta el) {n}",
        ],
        codigo=_primos,
        tipo="list",
        categoria="Matemáticas",
        descripcion="La lista de los números primos entre dos números",
        ejemplos=[
            ("muestra los primos del 1 al 20", "print([k for k in range(1, 21) if _es.es_primo(k)])"),
            ("muestra los números primos hasta 10", "print([k for k in range(2, 11) if _es.es_primo(k)])"),
        ],
    ),
    # =======================================================================
    # Tiempo
    # =======================================================================
    Entrada(
        python="time.strftime('%H:%M:%S')",
        formas=["(hora|hora actual|que hora es|hora de ahora|hora que es)"],
        codigo=_hora,
        categoria="Fechas y horas",
        descripcion="La hora de ahora (en una condición, el número de la hora)",
        nota="«si la hora es menor que 12» compara solo las horas (de 0 a 23).",
        ejemplos=[
            ("muestra la hora", "print(time.strftime('%H:%M:%S'))"),
            ("si la hora es menor que 12 muestra buenos días", "if datetime.datetime.now().hour < 12:\n    print('buenos días')"),
        ],
    ),
    Entrada(
        python="datetime.datetime.now().hour >= h",
        formas=[
            "(son mas de las|es mas tarde de las|es despues de las|pasan de las|ya pasan de las) {h}",
            "(es mas de la|es mas tarde de la|es despues de la|pasa de la|ya pasa de la) {h}",
            "(sean mas de las|sea mas tarde de las|sea despues de las|sea mas de la|sea despues de la) {h}",
        ],
        codigo=_hora_comparada(">="),
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Fechas y horas",
        descripcion="Si ya es esa hora o más tarde (las horas van de 0 a 23)",
        ejemplos=[("si son más de las 20 muestra buenas noches", "if datetime.datetime.now().hour >= 20:\n    print('buenas noches')")],
    ),
    Entrada(
        python="datetime.datetime.now().hour < h",
        formas=[
            "(son menos de las|es antes de las|es mas pronto de las|es mas temprano de las|aun no son las|todavia no son las) {h}",
            "(es menos de la|es antes de la|aun no es la|todavia no es la) {h}",
            "(sean menos de las|sea antes de las|sea mas pronto de las|sea menos de la|sea antes de la) {h}",
        ],
        codigo=_hora_comparada("<"),
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Fechas y horas",
        descripcion="Si todavía no ha llegado esa hora (las horas van de 0 a 23)",
        ejemplos=[("si es antes de las 12 muestra buenos días", "if datetime.datetime.now().hour < 12:\n    print('buenos días')")],
    ),
    Entrada(
        python="datetime.datetime.now().hour == h",
        formas=["(son las|es la|sean las|sea la) {h}"],
        codigo=_hora_comparada("=="),
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Fechas y horas",
        descripcion="Si ahora es esa hora (cualquier minuto de ella)",
        ejemplos=[("si son las 14 muestra a comer", "if datetime.datetime.now().hour == 14:\n    print('a comer')")],
    ),
    Entrada(
        python="datetime.datetime.now().hour == h and datetime.datetime.now().minute == 0",
        formas=["(son las|es la|sean las|sea la) {h} en punto"],
        codigo=_hora_en_punto,
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Fechas y horas",
        descripcion="Si ahora es esa hora justa, con los minutos a cero",
        ejemplos=[
            (
                "si son las 8 en punto muestra hola",
                "if datetime.datetime.now().hour == 8 and datetime.datetime.now().minute == 0:\n    print('hola')",
            )
        ],
    ),
    Entrada(
        python="a <= datetime.datetime.now().hour < b",
        formas=["(es entre las|son entre las|estamos entre las) {a} y [las] {b}"],
        codigo=_hora_comparada("entre"),
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Fechas y horas",
        descripcion="Si ahora es una hora entre dos (la primera cuenta, la segunda ya no)",
        ejemplos=[("si es entre las 8 y las 15 muestra abierto", "if 8 <= datetime.datetime.now().hour < 15:\n    print('abierto')")],
    ),
    Entrada(
        python="time.strftime('%H:%M')",
        formas=["(hora y minutos|hora sin segundos|hora y los minutos|hora en horas y minutos|hora corta)"],
        codigo="time.strftime('%H:%M')",
        tipo="str",
        importa=("time",),
        categoria="Fechas y horas",
        descripcion="La hora de ahora sin los segundos («10:30»)",
        ejemplos=[("muestra la hora y minutos", "print(time.strftime('%H:%M'))")],
    ),
    Entrada(
        python="datetime.datetime.now().hour",
        formas=["(hora en numero|numero de la hora|hora del dia|hora actual en numero|horas de ahora)"],
        codigo="datetime.datetime.now().hour",
        tipo="int",
        importa=("datetime",),
        categoria="Fechas y horas",
        descripcion="La hora de ahora como número (de 0 a 23)",
        ejemplos=[("h vale la hora en número", "h = datetime.datetime.now().hour")],
    ),
    Entrada(
        python="datetime.datetime.now().minute",
        formas=["(minuto actual|minutos actuales|minutos de ahora|minuto de ahora|minutos de la hora actual)"],
        codigo="datetime.datetime.now().minute",
        tipo="int",
        importa=("datetime",),
        categoria="Fechas y horas",
        descripcion="Los minutos de la hora de ahora (de 0 a 59)",
        ejemplos=[("muestra el minuto actual", "print(datetime.datetime.now().minute)")],
    ),
    Entrada(
        python="datetime.datetime.now().second",
        formas=["(segundo actual|segundos actuales|segundo de ahora|segundos de la hora actual)"],
        codigo="datetime.datetime.now().second",
        tipo="int",
        importa=("datetime",),
        categoria="Fechas y horas",
        descripcion="Los segundos de la hora de ahora (de 0 a 59)",
        ejemplos=[("muestra el segundo actual", "print(datetime.datetime.now().second)")],
    ),
    Entrada(
        python="time.time()",
        formas=[
            "(tiempo actual en segundos|hora actual en segundos|hora en segundos|tiempo en segundos|segundos de ahora|marca de tiempo|reloj en segundos|segundos del reloj)",
            "(cronometro|el cronometro|momento actual en segundos)",
        ],
        codigo="time.time()",
        tipo="float",
        importa=("time",),
        categoria="Fechas y horas",
        descripcion="Los segundos del reloj ahora mismo: sirve para medir cuánto tarda algo",
        nota="Guarda el valor al empezar y réstalo al final («los segundos desde inicio»).",
        ejemplos=[("inicio vale el tiempo en segundos", "inicio = time.time()"), ("muestra los segundos desde 1970", "print(time.time())")],
    ),
    Entrada(
        python="time.time() - inicio",
        formas=[
            "(segundos|tiempo|tiempo en segundos) (desde|que han pasado desde|transcurridos desde|que lleva desde|pasados desde) {x}",
            "(cuanto tiempo ha pasado|cuantos segundos han pasado|tiempo transcurrido|tiempo que ha pasado|segundos transcurridos) desde {x}",
        ],
        codigo=_segundos_desde(1),
        tipo="float",
        categoria="Fechas y horas",
        descripcion="Cuántos segundos han pasado desde que se guardó el reloj (un cronómetro)",
        ejemplos=[
            (
                "inicio vale el tiempo en segundos\nmuestra los segundos desde inicio",
                "inicio = time.time()\nprint(time.time() - inicio)",
            ),
        ],
    ),
    Entrada(
        python="round((time.time() - inicio) * 1000)",
        formas=["(milisegundos|tiempo en milisegundos) (desde|que han pasado desde|transcurridos desde) {x}"],
        codigo=_segundos_desde(1000),
        tipo="int",
        categoria="Fechas y horas",
        descripcion="Cuántos milisegundos han pasado desde que se guardó el reloj",
        ejemplos=[
            (
                "inicio vale el tiempo en segundos\nmuestra los milisegundos desde inicio",
                "inicio = time.time()\nprint(round((time.time() - inicio) * 1000))",
            ),
        ],
    ),
    # =======================================================================
    # Fechas
    # =======================================================================
    Entrada(
        python="datetime.date.today()",
        formas=["(fecha|fecha de hoy|hoy|fecha actual|que dia es|que dia es hoy|fecha de este dia|dia de hoy)"],
        codigo=_HOY_TEXTO,
        tipo="str",
        importa=("datetime",),
        categoria="Fechas y horas",
        descripcion="La fecha de hoy (día/mes/año)",
        ejemplos=[("muestra la fecha de hoy", "print(datetime.date.today().strftime('%d/%m/%Y'))")],
    ),
    Entrada(
        python="datetime.datetime.now()",
        formas=[
            "fecha y hora [de ahora|actual|de este momento|de hoy|completa]",
            "(ahora|ahora mismo|momento actual|este momento|instante actual)",
        ],
        codigo=_AHORA,
        tipo="fecha",
        importa=("datetime",),
        categoria="Fechas y horas",
        descripcion="La fecha y la hora de este momento",
        ejemplos=[
            ("momento vale la fecha y hora de ahora", "momento = datetime.datetime.now().replace(microsecond=0)"),
            ("muestra ahora", "print(datetime.datetime.now().replace(microsecond=0))"),
        ],
    ),
    Entrada(
        python="datetime.date(año, mes, día)",
        formas=["(fecha|dia) {f}"],
        codigo=_fecha_literal,
        precedencia=SUMA,
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="Una fecha concreta, escrita día/mes/año",
        ejemplos=[("examen vale la fecha 25/12/2026", "examen = datetime.date(2026, 12, 25)")],
    ),
    Entrada(
        python="fecha (de otra fecha)",
        formas=["(fecha|dia) (de|del) {f}"],
        codigo=_fecha_de,
        precedencia=SUMA,
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de un día dicho de otra manera: «la fecha de dentro de 3 días»",
        ejemplos=[("muestra la fecha de dentro de 3 días", "print(datetime.date.today() + datetime.timedelta(days=3))")],
    ),
    Entrada(
        python="datetime.date(año, mes, día) (con números)",
        formas=["{d} / {m} / {a}", "{d} - {m} - {a}"],
        codigo=_fecha_con_numeros,
        precedencia=POSTFIJO,
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="Una fecha escrita con números y el año entero: «25/12/2026» o «2026-12-25»",
        nota="Sin el año con sus cuatro cifras («10/2») es una división, salvo donde se espera una fecha.",
        ejemplos=[("examen vale 25/12/2026", "examen = datetime.date(2026, 12, 25)")],
    ),
    Entrada(
        python="datetime.date(año, mes, día) (en letra)",
        formas=["{d} de {m:texto} [de {a}]"],
        codigo=_fecha_en_letra_escrita,
        precedencia=POSTFIJO,
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="Una fecha dicha con el nombre del mes: «25 de diciembre de 2026»",
        ejemplos=[("muestra los días que faltan hasta el 6 de enero de 2027", "print((datetime.date(2027, 1, 6) - datetime.date.today()).days)")],
    ),
    Entrada(
        python="datetime.date.today().year",
        formas=["(año actual|año en curso|este año|año de hoy|año en que estamos|en que año estamos)"],
        codigo=_hoy_dato("year"),
        tipo="int",
        categoria="Fechas y horas",
        descripcion="El año en el que estamos",
        ejemplos=[("muestra el año actual", "print(datetime.date.today().year)"), ("edad vale el año actual menos 2000", "edad = datetime.date.today().year - 2000")],
    ),
    Entrada(
        python="datetime.date.today().month",
        formas=["(mes actual|mes en curso|este mes|mes de hoy|mes en que estamos|en que mes estamos|numero del mes actual)"],
        codigo=_hoy_dato("month"),
        tipo="int",
        categoria="Fechas y horas",
        descripcion="El mes en el que estamos, como número (de 1 a 12)",
        ejemplos=[("muestra el mes actual", "print(datetime.date.today().month)")],
    ),
    Entrada(
        python="datetime.date.today().day",
        formas=["(dia actual|dia del mes|dia del mes actual|numero del dia|numero del dia de hoy|dia de hoy en numero)"],
        codigo=_hoy_dato("day"),
        tipo="int",
        categoria="Fechas y horas",
        descripcion="El día del mes de hoy, como número (de 1 a 31)",
        ejemplos=[("muestra el día actual", "print(datetime.date.today().day)")],
    ),
    Entrada(
        python="fecha.year",
        formas=["(año|el año) (de|del) {f}"],
        codigo=_dato_de_fecha("year"),
        precedencia=SUMA,
        tipo="int",
        categoria="Fechas y horas",
        descripcion="El año de una fecha",
        ejemplos=[("muestra el año de mañana", "print((datetime.date.today() + datetime.timedelta(days=1)).year)")],
    ),
    Entrada(
        python="fecha.month",
        formas=["(mes|numero del mes) (de|del) {f}"],
        codigo=_dato_de_fecha("month"),
        precedencia=SUMA,
        tipo="int",
        categoria="Fechas y horas",
        descripcion="El mes de una fecha, como número",
        ejemplos=[("muestra el mes de la fecha 25/12/2026", "print(datetime.date(2026, 12, 25).month)")],
    ),
    Entrada(
        python="fecha.day",
        formas=["(dia del mes|numero del dia) (de|del) {f}"],
        codigo=_dato_de_fecha("day"),
        precedencia=SUMA,
        tipo="int",
        categoria="Fechas y horas",
        descripcion="El día del mes de una fecha",
        ejemplos=[("muestra el día del mes de dentro de 10 días", "print((datetime.date.today() + datetime.timedelta(days=10)).day)")],
    ),
    Entrada(
        python="día de la semana (en español)",
        formas=[
            "dia de la semana (de|del) {f}",
            "(que dia de la semana es|que dia de la semana cae|que dia de la semana fue|que dia de la semana sera|que dia cae|en que dia cae|que dia de la semana caera|que dia cayo) {f}",
            "(dia de la semana|dia de la semana de hoy|dia de la semana actual|que dia de la semana es hoy|que dia de la semana es|dia de la semana que es hoy)",
        ],
        codigo=_ayuda_de_fecha("dia_de_la_semana"),
        precedencia=SUMA,
        tipo="str",
        categoria="Fechas y horas",
        descripcion="El día de la semana, en español («lunes», «martes»...)",
        ejemplos=[
            ("muestra el día de la semana de hoy", "print(_es.dia_de_la_semana(datetime.date.today()))"),
            ("muestra qué día de la semana es el 25/12/2026", "print(_es.dia_de_la_semana(datetime.date(2026, 12, 25)))"),
        ],
    ),
    Entrada(
        python="nombre del mes (en español)",
        formas=[
            "nombre del mes (de|del) {f}",
            "nombre del mes {n}",
            "(nombre del mes|nombre del mes actual|mes actual en letra|mes en letra|nombre de este mes|mes actual con letra|mes de hoy en letra)",
        ],
        codigo=_nombre_del_mes,
        precedencia=SUMA,
        tipo="str",
        categoria="Fechas y horas",
        descripcion="El nombre del mes, en español («enero», «febrero»...)",
        ejemplos=[
            ("muestra el nombre del mes actual", "print(_es.nombre_del_mes(datetime.date.today()))"),
            ("muestra el nombre del mes 3", "print(_es.nombre_del_mes(3))"),
        ],
    ),
    Entrada(
        python="fecha.strftime('%d/%m/%Y')",
        formas=[
            "{f} (en formato|con formato|con el formato|como) (dia/mes/año|dia mes año|dd/mm/aaaa|espanol|de espana|corto)",
        ],
        codigo=_formato("%d/%m/%Y"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="str",
        categoria="Fechas y horas",
        descripcion="Una fecha escrita día/mes/año («19/12/2026»)",
        ejemplos=[("muestra la fecha de hoy en formato día/mes/año", "print(datetime.date.today().strftime('%d/%m/%Y'))")],
    ),
    Entrada(
        python="fecha.strftime('%Y-%m-%d')",
        formas=["{f} (en formato|con formato|con el formato|como) (año-mes-dia|año mes dia|aaaa-mm-dd|internacional|iso)"],
        codigo=_formato("%Y-%m-%d"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="str",
        categoria="Fechas y horas",
        descripcion="Una fecha escrita año-mes-día («2026-12-19»)",
        ejemplos=[("muestra la fecha de hoy en formato año-mes-día", "print(datetime.date.today().strftime('%Y-%m-%d'))")],
    ),
    Entrada(
        python="fecha.strftime('%d/%m/%Y %H:%M')",
        formas=["{f} (con hora|con la hora|en formato dia/mes/año con hora)"],
        codigo=_formato("%d/%m/%Y %H:%M"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="str",
        categoria="Fechas y horas",
        descripcion="Una fecha con su hora («19/12/2026 18:30»)",
        ejemplos=[("muestra ahora con hora", "print(datetime.datetime.now().replace(microsecond=0).strftime('%d/%m/%Y %H:%M'))")],
    ),
    Entrada(
        python="fecha en letra (en español)",
        formas=[
            "{f} (en letra|en letras|con letra|con el nombre del mes|escrita en letra|en formato largo|larga)",
            "(fecha de hoy en letra|fecha en letra|fecha larga|fecha de hoy con letra)",
        ],
        codigo=_ayuda_de_fecha("fecha_en_letra"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="str",
        categoria="Fechas y horas",
        descripcion="Una fecha con el nombre del mes («19 de diciembre de 2026»)",
        ejemplos=[("muestra la fecha de hoy en letra", "print(_es.fecha_en_letra(datetime.date.today()))")],
    ),
    Entrada(
        python="fecha completa (en español)",
        formas=[
            "(fecha completa de|fecha completa del) {f}",
            "(fecha completa|fecha completa de hoy|fecha de hoy completa)",
        ],
        codigo=_ayuda_de_fecha("fecha_en_letra", ", True"),
        precedencia=SUMA,
        tipo="str",
        categoria="Fechas y horas",
        descripcion="La fecha con el día de la semana y el mes («sábado, 19 de diciembre de 2026»)",
        ejemplos=[("muestra la fecha completa de hoy", "print(_es.fecha_en_letra(datetime.date.today(), True))")],
    ),
    Entrada(
        python="datetime.date.today() + datetime.timedelta(days=n)",
        formas=["dentro de {n} (dias|dia)", "dentro de un dia", "(en|de aqui a) {n} (dias|dia)", "{n} (dias|dia) (despues de hoy|a partir de hoy|desde hoy)"],
        codigo=_dentro_de("days", "+"),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de dentro de unos días",
        ejemplos=[("muestra dentro de 3 días", "print(datetime.date.today() + datetime.timedelta(days=3))")],
    ),
    Entrada(
        python="datetime.date.today() + datetime.timedelta(weeks=n)",
        formas=["dentro de {n} (semanas|semana)", "dentro de una semana", "(de aqui a) {n} (semanas|semana)"],
        codigo=_dentro_de("weeks", "+"),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de dentro de unas semanas",
        ejemplos=[("muestra dentro de 2 semanas", "print(datetime.date.today() + datetime.timedelta(weeks=2))")],
    ),
    Entrada(
        python="datetime.datetime.now() + datetime.timedelta(hours=n)",
        formas=["dentro de {n} (horas|hora)", "dentro de una hora"],
        codigo=_dentro_de("hours", "+"),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha y la hora de dentro de unas horas",
        ejemplos=[("muestra dentro de 3 horas", "print(datetime.datetime.now().replace(microsecond=0) + datetime.timedelta(hours=3))")],
    ),
    Entrada(
        python="datetime.datetime.now() + datetime.timedelta(minutes=n)",
        formas=["dentro de {n} (minutos|minuto)", "dentro de un minuto"],
        codigo=_dentro_de("minutes", "+"),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha y la hora de dentro de unos minutos",
        ejemplos=[("alarma vale dentro de 10 minutos", "alarma = datetime.datetime.now().replace(microsecond=0) + datetime.timedelta(minutes=10)")],
    ),
    Entrada(
        python="datetime.date.today() - datetime.timedelta(days=n)",
        formas=["hace {n} (dias|dia)", "hace un dia", "{n} (dias|dia) (antes de hoy|atras)"],
        codigo=_dentro_de("days", "-"),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de hace unos días",
        ejemplos=[("muestra hace 3 días", "print(datetime.date.today() - datetime.timedelta(days=3))")],
    ),
    Entrada(
        python="datetime.date.today() - datetime.timedelta(weeks=n)",
        formas=["hace {n} (semanas|semana)", "hace una semana", "{n} (semanas|semana) (antes de hoy|atras)"],
        codigo=_dentro_de("weeks", "-"),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de hace unas semanas",
        ejemplos=[("muestra hace 2 semanas", "print(datetime.date.today() - datetime.timedelta(weeks=2))")],
    ),
    Entrada(
        python="dentro de n meses",
        formas=["dentro de {n} (meses|mes)", "dentro de un mes", "(de aqui a) {n} (meses|mes)"],
        codigo=_dentro_de_meses(1, "+"),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de dentro de unos meses",
        ejemplos=[("muestra dentro de 2 meses", "print(_es.fecha_mas_meses(datetime.date.today(), 2))")],
    ),
    Entrada(
        python="hace n meses",
        formas=["hace {n} (meses|mes)", "hace un mes", "{n} (meses|mes) (antes de hoy|atras)"],
        codigo=_dentro_de_meses(1, "-"),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de hace unos meses",
        ejemplos=[("muestra hace 3 meses", "print(_es.fecha_mas_meses(datetime.date.today(), -3))")],
    ),
    Entrada(
        python="dentro de n años",
        formas=["dentro de {n} (años|año)", "dentro de un año", "(de aqui a) {n} (años|año)"],
        codigo=_dentro_de_meses(12, "+"),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de dentro de unos años",
        ejemplos=[("muestra dentro de 1 año", "print(_es.fecha_mas_meses(datetime.date.today(), 12))")],
    ),
    Entrada(
        python="hace n años",
        formas=["hace {n} (años|año)", "hace un año", "{n} (años|año) (antes de hoy|atras)"],
        codigo=_dentro_de_meses(12, "-"),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de hace unos años",
        ejemplos=[("muestra hace 10 años", "print(_es.fecha_mas_meses(datetime.date.today(), -120))")],
    ),
    Entrada(
        python="datetime.datetime.now() - datetime.timedelta(hours=n)",
        formas=["hace {n} (horas|hora)", "hace una hora"],
        codigo=_dentro_de("hours", "-"),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha y la hora de hace unas horas",
        ejemplos=[("muestra hace 2 horas", "print(datetime.datetime.now().replace(microsecond=0) - datetime.timedelta(hours=2))")],
    ),
    Entrada(
        python="datetime.datetime.now() - datetime.timedelta(minutes=n)",
        formas=["hace {n} (minutos|minuto)", "hace un minuto"],
        codigo=_dentro_de("minutes", "-"),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha y la hora de hace unos minutos",
        ejemplos=[("muestra hace 5 minutos", "print(datetime.datetime.now().replace(microsecond=0) - datetime.timedelta(minutes=5))")],
    ),
    Entrada(
        python="datetime.date.today() + datetime.timedelta(days=1)",
        formas=["(mañana|fecha de mañana|dia de mañana)"],
        codigo=_dias_desde_hoy(1),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de mañana",
        ejemplos=[("muestra la fecha de mañana", "print(datetime.date.today() + datetime.timedelta(days=1))")],
    ),
    Entrada(
        python="datetime.date.today() - datetime.timedelta(days=1)",
        formas=["(ayer|fecha de ayer|dia de ayer)"],
        codigo=_dias_desde_hoy(-1),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de ayer",
        ejemplos=[("muestra la fecha de ayer", "print(datetime.date.today() - datetime.timedelta(days=1))")],
    ),
    Entrada(
        python="datetime.date.today() + datetime.timedelta(days=2)",
        formas=["(pasado mañana|fecha de pasado mañana)"],
        codigo=_dias_desde_hoy(2),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de pasado mañana",
        ejemplos=[("muestra pasado mañana", "print(datetime.date.today() + datetime.timedelta(days=2))")],
    ),
    Entrada(
        python="'mañana por la mañana'",
        formas=["(hoy|mañana|pasado mañana|ayer|anteayer) por la (mañana|tarde|noche)"],
        codigo=_tal_cual,
        tipo="str",
        categoria="Fechas y horas",
        descripcion="Un momento del día dicho con palabras: se queda como texto (no es una cuenta con fechas)",
        ejemplos=[("muestra mañana por la mañana", "print('mañana por la mañana')")],
    ),
    Entrada(
        python="datetime.date.today() - datetime.timedelta(days=2)",
        formas=["(anteayer|antes de ayer|antier|fecha de anteayer)"],
        codigo=_dias_desde_hoy(-2),
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="La fecha de anteayer",
        ejemplos=[("muestra anteayer", "print(datetime.date.today() - datetime.timedelta(days=2))")],
    ),
    Entrada(
        python="fecha + datetime.timedelta(days=n)",
        formas=["{f} (mas|+) {n} (dias|dia)"],
        codigo=_fecha_mas("days", "+"),
        precedencia=POSTFIJO,
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="Una fecha más (o menos) unos días",
        ejemplos=[("muestra la fecha 25/12/2026 más 7 días", "print(datetime.date(2026, 12, 25) + datetime.timedelta(days=7))")],
    ),
    Entrada(
        python="fecha - datetime.timedelta(days=n)",
        formas=["{f} (menos|-) {n} (dias|dia)"],
        codigo=_fecha_mas("days", "-"),
        precedencia=POSTFIJO,
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="Una fecha menos unos días",
        ejemplos=[("muestra la fecha 1/1/2027 menos 1 día", "print(datetime.date(2027, 1, 1) - datetime.timedelta(days=1))")],
    ),
    Entrada(
        python="fecha + datetime.timedelta(weeks=n)",
        formas=["{f} (mas|+) {n} (semanas|semana)"],
        codigo=_fecha_mas("weeks", "+"),
        precedencia=POSTFIJO,
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="Una fecha más unas semanas",
        ejemplos=[("muestra la fecha 1/1/2027 más 2 semanas", "print(datetime.date(2027, 1, 1) + datetime.timedelta(weeks=2))")],
    ),
    Entrada(
        python="fecha - datetime.timedelta(weeks=n)",
        formas=["{f} (menos|-) {n} (semanas|semana)"],
        codigo=_fecha_mas("weeks", "-"),
        precedencia=POSTFIJO,
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="Una fecha menos unas semanas",
        ejemplos=[("muestra la fecha 15/1/2027 menos 2 semanas", "print(datetime.date(2027, 1, 15) - datetime.timedelta(weeks=2))")],
    ),
    Entrada(
        python="fecha más n meses",
        formas=["{f} (mas|+) {n} (meses|mes)"],
        codigo=_fecha_mas_meses(1, "+"),
        precedencia=POSTFIJO,
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="Una fecha unos meses después (si ese día no existe, el último del mes)",
        ejemplos=[("muestra la fecha 31/1/2027 más 1 mes", "print(_es.fecha_mas_meses(datetime.date(2027, 1, 31), 1))")],
    ),
    Entrada(
        python="fecha menos n meses",
        formas=["{f} (menos|-) {n} (meses|mes)"],
        codigo=_fecha_mas_meses(1, "-"),
        precedencia=POSTFIJO,
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="Una fecha unos meses antes",
        ejemplos=[("muestra la fecha 15/3/2027 menos 2 meses", "print(_es.fecha_mas_meses(datetime.date(2027, 3, 15), -2))")],
    ),
    Entrada(
        python="fecha más n años",
        formas=["{f} (mas|+) {n} (años|año)"],
        codigo=_fecha_mas_meses(12, "+"),
        precedencia=POSTFIJO,
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="Una fecha unos años después",
        ejemplos=[("muestra la fecha 29/2/2024 más 1 año", "print(_es.fecha_mas_meses(datetime.date(2024, 2, 29), 12))")],
    ),
    Entrada(
        python="fecha menos n años",
        formas=["{f} (menos|-) {n} (años|año)"],
        codigo=_fecha_mas_meses(12, "-"),
        precedencia=POSTFIJO,
        tipo="fecha",
        categoria="Fechas y horas",
        descripcion="Una fecha unos años antes",
        ejemplos=[("muestra la fecha 25/12/2026 menos 10 años", "print(_es.fecha_mas_meses(datetime.date(2026, 12, 25), -120))")],
    ),
    Entrada(
        python="(fecha - datetime.date.today()).days",
        formas=[
            "<modulos_faltan> (hasta|para) {f}",
            "(cuanto falta|cuanto queda|lo que falta|lo que queda) (hasta|para) {f} en dias",
        ],
        codigo=_dias_entre(False),
        precedencia=SUMA,
        tipo="int",
        categoria="Fechas y horas",
        descripcion="Cuántos días faltan desde hoy hasta una fecha",
        ejemplos=[("muestra los días que faltan hasta el 25/12/2026", "print((datetime.date(2026, 12, 25) - datetime.date.today()).days)")],
    ),
    Entrada(
        python="(_es.proxima_fecha(12, 25) - datetime.date.today()).days",
        formas=[
            "(cuantos dias faltan|cuantos dias quedan|dias que faltan|dias que quedan|cuanto falta|cuanto queda|cuantos dias hay|dias) (para|hasta) [el|la|las|los] <modulos_fiesta>",
        ],
        codigo=_dias_hasta_fiesta,
        tipo="int",
        categoria="Fechas y horas",
        descripcion="Cuántos días faltan para un día señalado (Navidad, Año Nuevo, Reyes...)",
        ejemplos=[("muestra cuántos días faltan para navidad", "print((_es.proxima_fecha(12, 25) - datetime.date.today()).days)")],
    ),
    Entrada(
        python="print(_es.decir_momento('hora'))",
        formas=[
            "(que hora es|que hora tenemos|que hora tienes|que horas son|tienes hora|me dices la hora|me dices que hora es|dime la hora|dime que hora es|sabes que hora es|sabes la hora|que hora es ahora)",
        ],
        codigo=_decir_momento("hora"),
        clase="sentencia",
        categoria="Fechas y horas",
        descripcion="Contesta qué hora es con una frase («Son las 10:30.»)",
        nota="Dentro de otra orden sigue siendo un valor: «muestra la hora», «si la hora es menor que 12».",
        ejemplos=[("qué hora es", "print(_es.decir_momento('hora'))")],
    ),
    Entrada(
        python="print(_es.decir_momento('fecha'))",
        formas=[
            "(que dia es hoy|que dia es|que fecha es hoy|que fecha es|a que dia estamos|a que estamos hoy|a cuantos estamos|a que fecha estamos|en que dia estamos|en que fecha estamos|que dia tenemos hoy|que fecha tenemos|dime la fecha|dime que dia es hoy|dime que dia es|cual es la fecha de hoy|cual es la fecha|sabes que dia es hoy|sabes que dia es)",
        ],
        codigo=_decir_momento("fecha"),
        clase="sentencia",
        categoria="Fechas y horas",
        descripcion="Contesta qué día es hoy con una frase («Hoy es sábado, 19 de diciembre de 2026.»)",
        ejemplos=[("qué día es hoy", "print(_es.decir_momento('fecha'))")],
    ),
    Entrada(
        python="print(_es.decir_momento('dia'))",
        formas=["(que dia de la semana es hoy|que dia de la semana es|en que dia de la semana estamos)"],
        codigo=_decir_momento("dia"),
        clase="sentencia",
        categoria="Fechas y horas",
        descripcion="Contesta qué día de la semana es («Hoy es sábado.»)",
        ejemplos=[("qué día de la semana es hoy", "print(_es.decir_momento('dia'))")],
    ),
    Entrada(
        python="print(_es.decir_momento('mes'))",
        formas=["(en que mes estamos|que mes es|en que mes estamos ahora|que mes es este)"],
        codigo=_decir_momento("mes"),
        clase="sentencia",
        categoria="Fechas y horas",
        descripcion="Contesta en qué mes estamos («Estamos en diciembre.»)",
        ejemplos=[("en qué mes estamos", "print(_es.decir_momento('mes'))")],
    ),
    Entrada(
        python="print(_es.decir_momento('año'))",
        formas=["(en que año estamos|que año es|en que año estamos ahora|que año es este)"],
        codigo=_decir_momento("año"),
        clase="sentencia",
        categoria="Fechas y horas",
        descripcion="Contesta en qué año estamos («Estamos en 2026.»)",
        ejemplos=[("en qué año estamos", "print(_es.decir_momento('año'))")],
    ),
    Entrada(
        python="(datetime.date.today() - fecha).days",
        formas=["<modulos_pasado> desde {f}"],
        codigo=_dias_entre(True),
        precedencia=SUMA,
        tipo="int",
        categoria="Fechas y horas",
        descripcion="Cuántos días han pasado desde una fecha hasta hoy",
        ejemplos=[("muestra los días que han pasado desde el 1/1/2026", "print((datetime.date.today() - datetime.date(2026, 1, 1)).days)")],
    ),
    Entrada(
        python="(fecha2 - fecha1).days",
        formas=["(dias|cuantos dias hay|dias que hay) (entre|desde) {a} (y|hasta|a) {b}"],
        codigo=_dias_entre(None),
        precedencia=SUMA,
        tipo="int",
        categoria="Fechas y horas",
        descripcion="Cuántos días hay entre dos fechas",
        ejemplos=[("muestra los días entre el 1/1/2026 y el 25/12/2026", "print((datetime.date(2026, 12, 25) - datetime.date(2026, 1, 1)).days)")],
    ),
    Entrada(
        python="años cumplidos desde una fecha",
        formas=[
            "(años|años cumplidos|años que han pasado|cuantos años han pasado|años transcurridos) desde {f}",
            "(edad de alguien nacido el|edad de quien nacio el|edad si naciste el|edad de un nacido el|años que tiene alguien nacido el|edad del que nacio el) {f}",
            "cuantos años tiene (alguien|quien|el que|una persona|un niño|una niña) (nacido|nacida|que nacio) el {f}",
        ],
        codigo=_anos_desde,
        precedencia=SUMA,
        tipo="int",
        categoria="Fechas y horas",
        descripcion="Cuántos años enteros han pasado desde una fecha (la edad, si es el día en que naciste)",
        ejemplos=[("muestra los años desde el 5/3/1990", "print(_es.anos_cumplidos(datetime.date(1990, 3, 5)))")],
    ),
    Entrada(
        python="es tal día de la semana",
        formas=["{f} (es|sea|cae en|cae en un|cae|es un|sera|sera un|fue|fue un) <modulos_dia>"],
        codigo=_es_dia(False),
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Fechas y horas",
        descripcion="Una fecha cae en tal día de la semana: «si hoy es sábado»",
        ejemplos=[("si hoy es sábado muestra a descansar", "if _es.dia_de_la_semana(datetime.date.today()) == 'sábado':\n    print('a descansar')")],
    ),
    Entrada(
        python="no es tal día de la semana",
        formas=["{f} no (es|sea|cae en|cae en un|cae|es un|sera|sera un|fue|fue un) <modulos_dia>"],
        codigo=_es_dia(True),
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Fechas y horas",
        descripcion="Una fecha no cae en tal día de la semana: «si mañana no es domingo»",
        ejemplos=[("si mañana no es domingo muestra a clase", "if _es.dia_de_la_semana(datetime.date.today() + datetime.timedelta(days=1)) != 'domingo':\n    print('a clase')")],
    ),
    Entrada(
        python="fecha.weekday() >= 5",
        formas=["{f} (es|sea|cae en|cae en|es en) fin de semana"],
        codigo=_fin_de_semana(False),
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Fechas y horas",
        descripcion="Una fecha cae en sábado o domingo",
        ejemplos=[("si hoy es fin de semana muestra a jugar", "if datetime.date.today().weekday() >= 5:\n    print('a jugar')")],
    ),
    Entrada(
        python="fecha.weekday() < 5",
        formas=["{f} no (es|sea|cae en) fin de semana", "{f} (es|sea|cae en) (dia laborable|laborable|entre semana|dia de diario|dia de entre semana)"],
        codigo=_fin_de_semana(True),
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Fechas y horas",
        descripcion="Una fecha cae entre lunes y viernes",
        ejemplos=[("si hoy es laborable muestra a trabajar", "if datetime.date.today().weekday() < 5:\n    print('a trabajar')")],
    ),
    Entrada(
        python="calendar.isleap(año)",
        formas=["{a} (es|sea) (bisiesto|un año bisiesto|año bisiesto)"],
        codigo=_bisiesto(False),
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Fechas y horas",
        descripcion="Un año es bisiesto (febrero tiene 29 días)",
        ejemplos=[("si 2024 es bisiesto muestra sí", "if calendar.isleap(2024):\n    print('sí')")],
    ),
    Entrada(
        python="not calendar.isleap(año)",
        formas=["{a} no (es|sea) (bisiesto|un año bisiesto|año bisiesto)"],
        codigo=_bisiesto(True),
        precedencia=COMPARACION,
        tipo="bool",
        categoria="Fechas y horas",
        descripcion="Un año no es bisiesto",
        ejemplos=[("si 2026 no es bisiesto muestra normal", "if not calendar.isleap(2026):\n    print('normal')")],
    ),
    Entrada(
        python="calendar.monthrange(año, mes)[1]",
        formas=[
            "(dias de|cuantos dias tiene|dias que tiene|numero de dias de|dias del mes de) {m:texto} de {a}",
            "(dias de|cuantos dias tiene|dias que tiene|numero de dias de|dias del mes de) {m:texto}",
        ],
        codigo=_dias_del_mes,
        tipo="int",
        categoria="Fechas y horas",
        descripcion="Cuántos días tiene un mes (de un año concreto o de este año)",
        ejemplos=[("muestra cuántos días tiene febrero de 2024", "print(calendar.monthrange(2024, 2)[1])")],
    ),
    # =======================================================================
    # Estadística
    # =======================================================================
    Entrada(
        python="statistics.mean(datos)",
        formas=["(media aritmetica|promedio aritmetico|media estadistica|valor medio) de {xs:lista}"],
        codigo=_estadistica("mean"),
        categoria="Estadística",
        descripcion="La media aritmética: todos los datos sumados y repartidos entre cuántos hay",
        ejemplos=[("muestra la media aritmética de numeros", "print(statistics.mean(numeros))")],
    ),
    Entrada(
        python="statistics.median(datos)",
        formas=["(mediana|valor central|valor del medio) de {xs:lista}"],
        codigo=_estadistica("median"),
        categoria="Estadística",
        descripcion="La mediana: el valor del medio de los datos ordenados",
        ejemplos=[("muestra la mediana de numeros", "print(statistics.median(numeros))")],
    ),
    Entrada(
        python="statistics.mode(datos)",
        formas=["(moda|valor modal) de {xs:lista}"],
        codigo=_estadistica("mode"),
        categoria="Estadística",
        descripcion="La moda: el valor que más se repite (si empatan, el primero)",
        ejemplos=[("muestra la moda de lista", "print(statistics.mode(lista))")],
    ),
    Entrada(
        python="statistics.multimode(datos)",
        formas=["(modas|todas las modas|valores modales) de {xs:lista}"],
        codigo=_estadistica("multimode", "list"),
        tipo="list",
        categoria="Estadística",
        descripcion="Todas las modas (los valores que más se repiten, si empatan)",
        ejemplos=[("muestra las modas de lista", "print(statistics.multimode(lista))")],
    ),
    Entrada(
        python="statistics.pstdev(datos)",
        formas=["(desviacion tipica|desviacion estandar|desviacion tipica poblacional|desviacion estandar poblacional) de {xs:lista}"],
        codigo=_estadistica("pstdev", "float"),
        tipo="float",
        categoria="Estadística",
        descripcion="La desviación típica: cuánto se apartan los datos de la media (dividiendo entre el número de datos)",
        ejemplos=[("muestra la desviación típica de numeros", "print(statistics.pstdev(numeros))")],
    ),
    Entrada(
        python="statistics.stdev(datos)",
        formas=[
            "(desviacion tipica muestral|desviacion estandar muestral|cuasidesviacion tipica|cuasidesviacion|desviacion tipica de la muestra|desviacion estandar de la muestra) de {xs:lista}",
        ],
        codigo=_estadistica("stdev", "float"),
        tipo="float",
        categoria="Estadística",
        descripcion="La desviación típica de una muestra (dividiendo entre el número de datos menos uno)",
        ejemplos=[("muestra la desviación típica muestral de numeros", "print(statistics.stdev(numeros))")],
    ),
    Entrada(
        python="statistics.pvariance(datos)",
        formas=["(varianza|varianza poblacional) de {xs:lista}"],
        codigo=_estadistica("pvariance", "float"),
        tipo="float",
        categoria="Estadística",
        descripcion="La varianza: la desviación típica al cuadrado",
        ejemplos=[("muestra la varianza de numeros", "print(statistics.pvariance(numeros))")],
    ),
    Entrada(
        python="statistics.variance(datos)",
        formas=["(varianza muestral|cuasivarianza|varianza de la muestra) de {xs:lista}"],
        codigo=_estadistica("variance", "float"),
        tipo="float",
        categoria="Estadística",
        descripcion="La varianza de una muestra (dividiendo entre el número de datos menos uno)",
        ejemplos=[("muestra la varianza muestral de numeros", "print(statistics.variance(numeros))")],
    ),
    Entrada(
        python="statistics.geometric_mean(datos)",
        formas=["(media geometrica|promedio geometrico) de {xs:lista}"],
        codigo=_estadistica("geometric_mean", "float"),
        tipo="float",
        categoria="Estadística",
        descripcion="La media geométrica de unos números",
        ejemplos=[("muestra la media geométrica de numeros", "print(statistics.geometric_mean(numeros))")],
    ),
    Entrada(
        python="statistics.harmonic_mean(datos)",
        formas=["(media armonica|promedio armonico) de {xs:lista}"],
        codigo=_estadistica("harmonic_mean", "float"),
        tipo="float",
        categoria="Estadística",
        descripcion="La media armónica de unos números",
        ejemplos=[("muestra la media armónica de numeros", "print(statistics.harmonic_mean(numeros))")],
    ),
    Entrada(
        python="statistics.quantiles(datos, n=4)",
        formas=["(cuartiles|los cuartiles) de {xs:lista}"],
        codigo=_estadistica("quantiles", "list", ", n=4"),
        tipo="list",
        categoria="Estadística",
        descripcion="Los tres cuartiles: los valores que parten los datos ordenados en cuatro partes",
        ejemplos=[("muestra los cuartiles de numeros", "print(statistics.quantiles(numeros, n=4))")],
    ),
    Entrada(
        python="max(datos) - min(datos)",
        formas=["(recorrido|rango estadistico|amplitud) de {x}", "rango de {x}"],
        codigo=_recorrido,
        categoria="Estadística",
        descripcion="El recorrido: el valor más grande menos el más pequeño",
        ejemplos=[("muestra el recorrido de numeros", "print(max(numeros) - min(numeros))")],
    ),
    # =======================================================================
    # Recuentos
    # =======================================================================
    Entrada(
        python="collections.Counter(texto)",
        formas=[
            "cuantas veces <modulos_aparece> cada (letra|caracter) (de|en|del) {x}",
            "(cuenta|contar|recuento de|frecuencia de|veces que sale|veces que aparece) cada (letra|caracter) (de|en|del) {x}",
            "(frecuencia de las letras|frecuencias de las letras|recuento de letras|recuento de las letras) (de|en|del) {x}",
        ],
        codigo=_recuento(False),
        tipo="dict",
        categoria="Recuentos",
        descripcion="Cuántas veces sale cada letra de un texto",
        ejemplos=[("muestra cuántas veces sale cada letra de texto", "print(collections.Counter(texto))")],
    ),
    Entrada(
        python="collections.Counter(texto.split())",
        formas=[
            "cuantas veces <modulos_aparece> cada palabra (de|en|del) {x}",
            "(cuenta|contar|recuento de|frecuencia de|veces que sale|veces que aparece) cada palabra (de|en|del) {x}",
            "(frecuencia de las palabras|frecuencias de las palabras|recuento de palabras|recuento de las palabras) (de|en|del) {x}",
        ],
        codigo=_recuento(True),
        tipo="dict",
        categoria="Recuentos",
        descripcion="Cuántas veces sale cada palabra de un texto (o de una lista de palabras)",
        ejemplos=[("muestra cuántas veces sale cada palabra de frase", "print(collections.Counter(frase.split()))")],
    ),
    Entrada(
        python="collections.Counter(lista)",
        formas=[
            "cuantas veces <modulos_aparece> cada (uno|una|elemento|numero|valor|cosa|nombre|color|fruta) (de|en|del) {x}",
            "(cuenta|contar|recuento de|frecuencia de|veces que sale|veces que aparece) cada (uno|una|elemento|numero|valor|cosa) (de|en|del) {x}",
            "(frecuencias|recuento|tabla de frecuencias|frecuencia de cada elemento|frecuencia de cada valor) (de|del) {x}",
        ],
        codigo=_recuento(False),
        tipo="dict",
        categoria="Recuentos",
        descripcion="Cuántas veces sale cada elemento de una lista",
        ejemplos=[("muestra cuántas veces sale cada número de numeros", "print(collections.Counter(numeros))")],
    ),
    Entrada(
        python="collections.Counter(lista).most_common(n)",
        formas=[
            "{n} [elementos|numeros|valores|nombres|cosas] <modulos_repetidos> (de|en|del) {x}",
        ],
        codigo=_mas_repetidos(False),
        precedencia=POSTFIJO,
        tipo="list",
        categoria="Recuentos",
        descripcion="Los que más se repiten, con las veces que sale cada uno",
        ejemplos=[("muestra los 3 más repetidos de palabras", "print(collections.Counter(palabras).most_common(3))")],
    ),
    Entrada(
        python="collections.Counter(texto).most_common(n)",
        formas=["{n} (letras|caracteres) <modulos_repetidos> (de|en|del) {x}"],
        codigo=_mas_repetidos(False),
        precedencia=POSTFIJO,
        tipo="list",
        categoria="Recuentos",
        descripcion="Las letras que más se repiten en un texto",
        ejemplos=[("muestra las 2 letras más repetidas de texto", "print(collections.Counter(texto).most_common(2))")],
    ),
    Entrada(
        python="collections.Counter(texto).most_common(1)[0][0]",
        formas=[
            "(letra|caracter) (que mas se repite|que mas sale|que mas aparece|mas repetida|mas repetido|mas frecuente|mas comun|que mas veces sale|que mas veces aparece) (de|en|del) {x}",
        ],
        codigo=_el_mas_repetido(False),
        tipo="str",
        categoria="Recuentos",
        descripcion="La letra que más veces sale en un texto",
        ejemplos=[("muestra la letra que más se repite en texto", "print(collections.Counter(texto).most_common(1)[0][0])")],
    ),
    Entrada(
        python="collections.Counter(texto.split()).most_common(1)[0][0]",
        formas=[
            "palabra (que mas se repite|que mas sale|que mas aparece|mas repetida|mas frecuente|mas comun|que mas veces sale|que mas veces aparece) (de|en|del) {x}",
        ],
        codigo=_el_mas_repetido(True),
        categoria="Recuentos",
        descripcion="La palabra que más veces sale en un texto",
        ejemplos=[("muestra la palabra más repetida de frase", "print(collections.Counter(frase.split()).most_common(1)[0][0])")],
    ),
    Entrada(
        python="collections.Counter(texto.split()).most_common(n)",
        formas=["{n} palabras <modulos_repetidos> (de|en|del) {x}"],
        codigo=_mas_repetidos(True),
        precedencia=POSTFIJO,
        tipo="list",
        categoria="Recuentos",
        descripcion="Las palabras que más se repiten en un texto",
        ejemplos=[("muestra las 5 palabras más frecuentes de frase", "print(collections.Counter(frase.split()).most_common(5))")],
    ),
    # =======================================================================
    # Importar
    # =======================================================================
    Entrada(
        python="import datetime",
        formas=["<importar> [el modulo|la libreria|la biblioteca] [de] (fecha|fechas) y (hora|horas)"],
        codigo=_importar_fechas,
        clase="sentencia",
        categoria="Fechas y horas",
        descripcion="Carga el módulo de las fechas y las horas (uno solo, no dos)",
        ejemplos=[("importa fecha y hora", "import datetime"), ("usa las fechas y las horas", "import datetime")],
    ),
    # =======================================================================
    # Mostrar
    # =======================================================================
    Entrada(
        python="print(resultado)",
        formas=["<mostrar> {x:expr}"],
        codigo=_mostrar_resultado,
        clase="sentencia",
        categoria="Fechas y horas",
        descripcion="Muestra un resultado de esta sección aunque lleve «y» dentro (la hora y los minutos, los días entre dos fechas...)",
        ejemplos=[
            ("muestra los días entre el 1/1/2026 y el 25/12/2026", "print((datetime.date(2026, 12, 25) - datetime.date(2026, 1, 1)).days)"),
            ("muestra elige entre piedra, papel y tijera", "print(random.choice(['piedra', 'papel', 'tijera']))"),
        ],
    ),
]
