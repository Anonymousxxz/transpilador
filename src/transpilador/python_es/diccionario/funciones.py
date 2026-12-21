"""Funciones de Python: largo, suma, máximo, redondear, convertir, ordenar, numerar, emparejar..."""

from __future__ import annotations

import keyword
import re
from typing import Any, Dict, List, Optional, Sequence

from ...normalizar import normalizar
from .. import medidas
from ..formas import definir_macros_py
from ..lexico import PALABRA
from ..nodos import Destino, Nodo, Resultado
from . import ADJETIVO, POSTFIJO, PRODUCTO, Entrada

CATEGORIA = "Funciones"

Valores = Dict[str, Any]
NUMEROS = ("int", "float")
#: Tipos que no son colecciones: no tiene sentido sumarlos, ordenarlos, numerarlos...
_NO_COLECCION = NUMEROS + ("bool", "none", "func", "clase", "modulo")

#: «de la más corta a la más larga». Dentro de una alternativa los artículos
#: no se saltan solos, así que van escritos («del» y «al» sí casan con «de» y «a»).
_CORTO_A_LARGO = [
    "de mas corto a mas largo", "de mas corta a mas larga", "de la mas corta a la mas larga",
    "de mas cortos a mas largos", "de los mas cortos a los mas largos", "de mas cortas a mas largas",
    "de las mas cortas a las mas largas",
]
_LARGO_A_CORTO = [
    "de mas largo a mas corto", "de mas larga a mas corta", "de la mas larga a la mas corta",
    "de mas largos a mas cortos", "de los mas largos a los mas cortos", "de mas largas a mas cortas",
    "de las mas largas a las mas cortas",
]

definir_macros_py(
    {
        # Unidades de medida: «millas», «km», «grados celsius», «metros por segundo»...
        "funciones_medida": medidas.todas_las_formas(),
        "funciones_ordenado": ["ordenado", "ordenada", "ordenados", "ordenadas"],
        # Por qué se ordena o se elige: «por largo», «por valor absoluto»...
        "funciones_criterio": [
            "largo", "longitud", "tamaño", "numero de letras", "cantidad de letras", "numero de caracteres",
            "cantidad de caracteres", "numero de elementos", "cantidad de elementos", "valor absoluto",
            "absoluto", "distancia a cero", "distancia al cero",
        ],
        "funciones_en_orden": ["de menor a mayor", "de menos a mas", "en orden ascendente", "ascendente"]
        + _CORTO_A_LARGO,
        "funciones_al_reves": [
            "de mayor a menor", "de mas a menos", "al reves", "del reves", "al contrario", "en orden inverso",
            "en orden descendente", "descendente",
        ]
        + _LARGO_A_CORTO,
        "funciones_corto_a_largo": _CORTO_A_LARGO,
        "funciones_largo_a_corto": _LARGO_A_CORTO,
        "funciones_sin_mirar": [
            "sin mirar", "sin distinguir", "sin importar", "sin diferenciar", "sin fijarse en",
            "sin tener en cuenta", "ignorando",
        ],
        # «redondea a la decena»
        "funciones_unidad": [
            "decena", "decenas", "centena", "centenas", "centenar", "centenares", "millar", "millares", "miles",
            "unidad", "unidades", "decima", "decimas", "centesima", "centesimas", "milesima", "milesimas",
        ],
        "funciones_vacia": [
            "esta vacia", "esta vacio", "estan vacias", "estan vacios", "no hay nada", "no hay ninguno",
            "no hay ninguna", "no tiene nada", "no tiene elementos", "no hay elementos",
        ],
        "funciones_devuelve": [
            "devuelve", "devolver", "retorna", "da", "calcula", "responde", "da como resultado", "el resultado es",
        ],
        "funciones_recibe": ["que recibe", "que toma", "que coge", "recibe", "de", "con", "para"],
    }
)


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def _palabras(p: Any, desde: Optional[int] = None) -> List[str]:
    """Las palabras (sin tildes ni mayúsculas) del trozo que se está traduciendo."""
    inicio, fin = p.actual
    if desde is not None and inicio <= desde <= fin:
        inicio = desde
    return [p.t[k].clave for k in range(max(inicio, 0), min(fin, len(p.t))) if p.t[k].tipo == PALABRA]


def _lista_de(valor: Any) -> List[Nodo]:
    """Los nodos de un hueco ``lista`` (en las formas que empiezan por él llega un solo nodo)."""
    return [valor] if isinstance(valor, Nodo) else list(valor)


def _coleccion(x: Nodo) -> bool:
    """True si ``x`` puede ser una lista, un texto, un rango... (no un número suelto)."""
    return not x.desconocido and x.tipo not in _NO_COLECCION


def _numerico(x: Nodo) -> bool:
    return not x.desconocido and x.tipo in (None, "int", "float", "bool")


def _singular_local(nombre: str) -> str:
    base = nombre.split(".")[-1].split("[")[0]
    if base.endswith("es") and len(base) > 4 and base[-3] not in "aeiou":
        return base[:-2]
    if base.endswith("s") and len(base) > 3:
        return base[:-1]
    return "elemento"


def _singular(x: Nodo) -> str:
    """Nombre para cada elemento: «palabras» → ``palabra``, «lista» → ``elemento``.

    Es el mismo criterio que usan los bucles («recorre frutas» → ``fruta``).
    """
    try:
        from .sentencias import _singular as singular
    except ImportError:  # pragma: no cover - por si cambia de nombre
        singular = _singular_local
    nombre = x.nombre_simple or ""
    variable = singular(nombre or "elemento")
    if variable == nombre or not variable.isidentifier() or keyword.iskeyword(variable):
        return "elemento"
    return variable


def _rango_incluido(p: Any, a: Nodo, b: Nodo) -> Optional[str]:
    """«de 1 a 10» con los dos extremos dentro (como en el resto del diccionario)."""
    if not (_numerico(a) and _numerico(b)):
        return None
    ea, eb = p.entero(a), p.entero(b)
    if ea is not None and eb is not None:
        if ea <= eb:
            return "range(%d, %d)" % (ea, eb + 1)
        return "range(%d, %d, -1)" % (ea, eb - 1)
    if ea is not None:
        return "range(%d, %s)" % (ea, p.desplazar(b, 1))
    return "_es.rango(%s, %s)" % (a.codigo, b.codigo)


# ---------------------------------------------------------------------------
# Contar y medir
# ---------------------------------------------------------------------------


def _largo(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if x.tipo in (None, "str") and "numeros" in _palabras(p) and not x.desconocido:
        return None  # «cuántos números tiene texto»: las cifras de un texto (lo cuentan las formas de texto)
    return p.nodo("len(%s)" % x.codigo, "int", [x])


def _cifras(v: Valores, p: Any) -> Optional[Nodo]:
    """«cuántas cifras tiene 2024» → 4 (sin contar el signo)."""
    x: Nodo = v["x"]
    if x.desconocido or x.tipo not in NUMEROS:
        return None  # un texto: lo cuentan las formas de texto
    if x.tipo == "int":
        return p.nodo("len(str(abs(%s)))" % x.codigo, "int", [x])
    return p.nodo("_es.largo(%s)" % x.codigo, "int", [x])


# ---------------------------------------------------------------------------
# Sumar, multiplicar, media
# ---------------------------------------------------------------------------


def _suma(v: Valores, p: Any) -> Optional[Nodo]:
    elementos = _lista_de(v["xs"])
    inicio: Optional[Nodo] = v.get("s")
    if len(elementos) == 1:
        x = elementos[0]
        if x.tipo in NUMEROS + ("bool", "none", "str") or x.desconocido:
            return None
        codigo = _valores_de(x, p)
        if inicio is not None:
            return p.nodo("sum(%s, %s)" % (codigo, inicio.codigo), None, elementos + [inicio])
        return p.nodo("sum(%s)" % codigo, None, elementos)
    if inicio is not None:
        return None
    return p.nodo(" + ".join(p.envolver(e) for e in elementos), None, elementos)


def _suma_rango(v: Valores, p: Any) -> Optional[Nodo]:
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    rango = _rango_incluido(p, a, b)
    if rango is None:
        return None
    return p.nodo("sum(%s)" % rango, "int", [a, b])


def _valores_de(x: Nodo, p: Any) -> str:
    """De un diccionario se cuentan los valores («la suma de precios»), no las claves."""
    return "%s.values()" % p.envolver(x) if x.tipo == "dict" else x.codigo


def _producto(v: Valores, p: Any) -> Optional[Nodo]:
    elementos = _lista_de(v["xs"])
    if len(elementos) == 1:
        x = elementos[0]
        if not _coleccion(x) or x.tipo == "str":
            return None
        return p.nodo("math.prod(%s)" % _valores_de(x, p), None, [x], importa=("math",))
    if not all(_numerico(e) for e in elementos):
        return None
    return p.nodo(" * ".join(p.envolver(e) for e in elementos), None, elementos)


def _media(v: Valores, p: Any) -> Optional[Nodo]:
    elementos = _lista_de(v["xs"])
    if len(elementos) == 1:
        x = elementos[0]
        if x.tipo in NUMEROS + ("bool", "none", "str") or x.desconocido:
            return None
        return p.nodo("sum(%s) / len(%s)" % (_valores_de(x, p), x.codigo), "float", [x])
    if not all(_numerico(e) for e in elementos):
        return None
    suma = " + ".join(p.envolver(e) for e in elementos)
    return p.nodo("(%s) / %d" % (suma, len(elementos)), "float", elementos)


# ---------------------------------------------------------------------------
# Máximo y mínimo
# ---------------------------------------------------------------------------


def _maximo_minimo(funcion: str):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        if "xs" not in v:  # «¿cuál es mayor, 3 o 5?»
            a: Nodo = v["a"]
            b: Nodo = v["b"]
            if a.desconocido or b.desconocido or a.tipo == "bool" or b.tipo == "bool":
                return None
            tipo = a.tipo if a.tipo == b.tipo else None
            return p.nodo("%s(%s, %s)" % (funcion, a.codigo, b.codigo), tipo, [a, b])
        elementos = _lista_de(v["xs"])
        if len(elementos) == 1:
            x = elementos[0]
            if x.tipo in NUMEROS + ("bool", "none") or x.desconocido:
                return None
            tipo = None
        else:
            tipos = {e.tipo for e in elementos}
            tipo = tipos.pop() if len(tipos) == 1 else None
        return p.nodo("%s(%s)" % (funcion, ", ".join(e.codigo for e in elementos)), tipo, elementos)

    return codigo


def _con_defecto(funcion: str):
    """«el máximo de notas o 0 si está vacía» → ``max(notas, default=0)``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        d: Nodo = v["d"]
        if not _coleccion(x):
            return None
        return p.nodo("%s(%s, default=%s)" % (funcion, x.codigo, d.codigo), None, [x, d])

    return codigo


# ---------------------------------------------------------------------------
# Criterios: ordenar o elegir «por largo», «por valor absoluto», «por nota»...
# ---------------------------------------------------------------------------

#: Palabras que van detrás de «por» y no son el nombre de un dato («por favor»).
_NO_SON_DATO = frozenset(
    """favor orden fin ejemplo cierto eso esto ahora ultimo completo dentro fuera encima debajo delante
    detras supuesto tanto suerte casualidad error defecto separado igual partes primera mayor menor
    numero numeros valor valores clave claves alfabetico alfabeticamente letras favorito todo""".split()
)


def _palabras_fuera(p: Any, x: Optional[Nodo]) -> List[str]:
    """Las palabras de la forma sin las del hueco ``x``."""
    inicio, fin = p.actual
    dentro = range(x.inicio, x.fin) if x is not None and inicio <= x.inicio < x.fin <= fin else range(0)
    return [
        p.t[k].clave for k in range(max(inicio, 0), min(fin, len(p.t))) if p.t[k].tipo == PALABRA and k not in dentro
    ]


def _criterio_fijo(p: Any, x: Optional[Nodo]) -> str:
    """El criterio dicho con palabras fijas: ``len``, ``abs`` o ``str.lower``."""
    palabras = _palabras_fuera(p, x)
    if "mayusculas" in palabras:
        return "str.lower"
    cortes = [i for i, w in enumerate(palabras) if w in ("por", "segun")]
    resto = palabras[cortes[-1] + 1:] if cortes else palabras
    if "absoluto" in resto or "cero" in resto:
        return "abs"
    return "len"


def _criterio_libre(p: Any, k: Nodo, lista: Nodo) -> Optional[str]:
    """«por doble» (una función) o «por nota» (un dato de cada elemento)."""
    if k.tipo == "func" and not k.desconocido:
        return k.codigo
    if k.fin - k.inicio != 1 or not (0 <= k.inicio < len(p.t)) or p.t[k.inicio].tipo != PALABRA:
        return None
    palabra = p.t[k.inicio].original
    if normalizar(palabra) in _NO_SON_DATO or not palabra.isidentifier() or keyword.iskeyword(palabra):
        return None
    variable = _singular(lista)
    return "lambda %s: _es.dato(%s, %r)" % (variable, variable, palabra)


def _ordenado_por(al_reves: bool, libre: bool = False):
    """``sorted(x, key=...)``: «palabras ordenadas por largo»."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if not _coleccion(x):
            return None
        hijos = [x]
        if libre:
            clave = _criterio_libre(p, v["k"], x)
            hijos.append(v["k"])
        else:
            clave = _criterio_fijo(p, x)
        if clave is None:
            return None
        extra = ", reverse=True" if al_reves else ""
        return p.nodo("sorted(%s, key=%s%s)" % (x.codigo, clave, extra), "list", hijos, desconocidas=x.desconocidas)

    return codigo


def _ordenar_por(al_reves: bool, libre: bool = False):
    """``lista.sort(key=...)``: «ordena palabras por largo»."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        destino: Destino = v["l"]
        if destino.nuevos or destino.tipo not in (None, "list"):
            return None
        if libre:
            k: Nodo = v["k"]
            lista = Nodo(destino.codigo, nombre_simple=destino.codigo if destino.simple else "")
            clave = _criterio_libre(p, k, lista)
            v["k"] = k.con(desconocidas=())  # el nombre del dato no es una palabra rara
        else:
            clave = _criterio_fijo(p, None)
        if clave is None:
            return None
        extra = ", reverse=True" if al_reves else ""
        return Resultado("%s.sort(key=%s%s)" % (destino.codigo, clave, extra))

    return codigo


def _extremo_por(funcion: str, fijo: Optional[str] = None, libre: bool = False):
    """``max(x, key=...)``: «la palabra más larga de palabras», «el mayor de numeros por valor absoluto»."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if not _coleccion(x):
            return None
        hijos = [x]
        if libre:
            clave = _criterio_libre(p, v["k"], x)
            hijos.append(v["k"])
        elif fijo is not None:
            clave = fijo
        else:
            clave = _criterio_fijo(p, x)
        if clave is None:
            return None
        return p.nodo("%s(%s, key=%s)" % (funcion, x.codigo, clave), None, hijos, desconocidas=x.desconocidas)

    return codigo


# ---------------------------------------------------------------------------
# Números: redondear, cociente y resto, otras bases, verdadero o falso
# ---------------------------------------------------------------------------


def _redondear(v: Valores, p: Any) -> Nodo:
    x: Nodo = v["x"]
    n = v.get("n")
    if n is None:
        return p.nodo("round(%s)" % x.codigo, "int", [x])
    return p.nodo("round(%s, %s)" % (x.codigo, n.codigo), "float", [x, n])


#: Cuántos decimales (negativos: decenas, centenas...) para cada palabra.
_UNIDADES = {
    "decena": -1, "decenas": -1, "centena": -2, "centenas": -2, "centenar": -2, "centenares": -2,
    "millar": -3, "millares": -3, "miles": -3, "unidad": 0, "unidades": 0, "decima": 1, "decimas": 1,
    "centesima": 2, "centesimas": 2, "milesima": 3, "milesimas": 3,
}


def _redondear_a(v: Valores, p: Any) -> Optional[Nodo]:
    """«redondea 1234 a la decena» → ``round(1234, -1)``."""
    x: Nodo = v["x"]
    if not _numerico(x):
        return None
    palabras = _palabras(p)
    if not palabras or palabras[-1] not in _UNIDADES:
        return None
    n = _UNIDADES[palabras[-1]]
    if n == 0:
        return p.nodo("round(%s)" % x.codigo, "int", [x])
    tipo = "float" if n > 0 or x.tipo == "float" else x.tipo
    return p.nodo("round(%s, %d)" % (x.codigo, n), tipo, [x])


def _cociente_resto(v: Valores, p: Any) -> Optional[Nodo]:
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if not (_numerico(a) and _numerico(b)):
        return None
    return p.nodo("divmod(%s, %s)" % (a.codigo, b.codigo), "tuple", [a, b])


#: Lo que no es un número ni un texto con un número dentro.
_NO_ES_NUMERO = ("list", "dict", "set", "tuple", "func", "clase", "modulo", "objeto", "none", "fecha", "bool")
#: «en letras mayúsculas», «en letras grandes»: ahí no se pide el número con palabras.
_CLASES_DE_LETRA = frozenset("mayusculas mayuscula minusculas minuscula grandes pequeñas capitales".split())


def _con_numero(funcion: str, tipo: str):
    """«123 en letras» → ``_es.en_letras(123)``: algo que se hace con un número."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.desconocido or x.tipo not in (None, "int", "float"):
            return None
        fin = p.actual[1]
        if fin < p.n and p.t[fin].clave in _CLASES_DE_LETRA:
            return None  # «frase en letras mayúsculas» es otra cosa
        return p.nodo("_es.%s(%s)" % (funcion, x.codigo), tipo, [x])

    return codigo


def _de_romano(v: Valores, p: Any) -> Optional[Nodo]:
    """«el número romano MMXXIV» → ``_es.de_romano('MMXXIV')`` (las letras, aunque no sean una variable)."""
    x: Nodo = v["x"]
    if x.tipo not in (None, "str"):
        return None
    if x.desconocido:
        if not (x.es_literal and isinstance(x.valor, str) and re.fullmatch(r"[IVXLCDMivxlcdm]+", x.valor)):
            return None
        return p.nodo("_es.de_romano(%r)" % x.valor.upper(), "int", [])
    return p.nodo("_es.de_romano(%s)" % x.codigo, "int", [x])


def _leer_unidad(p: Any, i: int, fin: int) -> Optional[tuple]:
    """La unidad de medida que se dice desde la pieza ``i`` (la de más palabras) y dónde acaba."""
    for largo in (3, 2, 1):
        if i + largo > fin:
            continue
        clave = medidas.NOMBRES.get(" ".join(p.t[k].clave for k in range(i, i + largo)))
        if clave is not None:
            return clave, i + largo
    return None


def _cambio_de_unidad(p: Any, x: Nodo, de: str, a: str) -> Optional[Nodo]:
    if x.desconocido or x.tipo in _NO_ES_NUMERO or x.tipo == "str":
        return None
    return p.nodo("_es.convertir(%s, %r, %r)" % (x.codigo, de, a), "float", [x])


#: «2 horas y media», «un kilo y cuarto»: lo que se le suma a la medida.
_Y_UN_POCO_MAS = {"media": 0.5, "medio": 0.5, "cuarto": 0.25, "tres cuartos": 0.75}

#: «media hora», «tres cuartos de kilo», «una hora»: cuánto de la medida es.
_UNA_PARTE = {"media": 0.5, "medio": 0.5, "cuarto de": 0.25, "tres cuartos de": 0.75}


def _y_un_poco_mas(p: Any, i: int, fin: int) -> Optional[tuple]:
    """Si desde la pieza ``i`` pone «y media», «y cuarto»...: cuánto se suma y dónde acaba."""
    if i >= fin or p.t[i].clave != "y":
        return None
    for largo in (2, 1):
        if i + 1 + largo <= fin:
            mas = _Y_UN_POCO_MAS.get(" ".join(p.t[k].clave for k in range(i + 1, i + 1 + largo)))
            if mas is not None:
                return mas, i + 1 + largo
    return None


def _medida_con_pico(p: Any, x: Nodo, fin: int) -> Optional[tuple]:
    """«{x} horas [y media]»: el código de la cantidad, la unidad y dónde acaba."""
    de = _leer_unidad(p, x.fin, fin)
    if de is None:
        return None
    mas = _y_un_poco_mas(p, de[1], fin)
    if mas is None:
        return x.codigo, de[0], de[1]
    if x.desconocido or x.tipo in _NO_ES_NUMERO or x.tipo == "str":
        return None
    return "%s + %r" % (x.codigo, mas[0]), de[0], mas[1]


def _parte_de_medida(p: Any, i: int, fin: int) -> Optional[tuple]:
    """«media hora», «tres cuartos de kilo», «una hora y media»: cuánto es, la unidad y dónde acaba."""
    cuanto: float = 1
    for largo in (3, 2, 1):
        if i + largo < fin:
            parte = _UNA_PARTE.get(" ".join(p.t[k].clave for k in range(i, i + largo)))
            if parte is not None:
                cuanto, i = parte, i + largo
                break
    else:
        while i < fin and p.t[i].clave in ("un", "una"):
            i += 1
    de = _leer_unidad(p, i, fin)
    if de is None:
        return None
    mas = _y_un_poco_mas(p, de[1], fin) if cuanto == 1 else None
    if mas is not None:
        return cuanto + mas[0], de[0], mas[1]
    return cuanto, de[0], de[1]


def _es_cantidad(x: Nodo) -> bool:
    return not (x.desconocido or x.tipo in _NO_ES_NUMERO or x.tipo == "str")


def _dos_medidas(p: Any, x: Nodo, y: Nodo, fin: int) -> Optional[tuple]:
    """«{x} horas y {y} minutos»: las dos unidades y dónde acaba la segunda."""
    primera = _leer_unidad(p, x.fin, fin)
    if primera is None or primera[1] >= fin or p.t[primera[1]].clave not in ("y", "con", ","):
        return None
    segunda = _leer_unidad(p, y.fin, fin)
    if segunda is None or not (_es_cantidad(x) and _es_cantidad(y)):
        return None
    return primera[0], segunda[0], segunda[1]


def _suma_de_medidas(p: Any, x: Nodo, y: Nodo, de: tuple, a: str) -> Optional[Nodo]:
    if any(medidas.UNIDADES[unidad][0] == "temperatura" for unidad in (de[0], de[1], a)):
        return None  # las temperaturas no se suman así
    codigo = "_es.convertir(%s, %r, %r) + _es.convertir(%s, %r, %r)" % (x.codigo, de[0], a, y.codigo, de[1], a)
    return p.nodo(codigo, "float", [x, y])


def _convertir_unidad(v: Valores, p: Any) -> Optional[Nodo]:
    """«5 millas en kilómetros» → ``_es.convertir(5, 'milla', 'kilometro')``."""
    x: Nodo = v["x"]
    fin = p.actual[1]
    if "y" in v:  # «1 hora y 30 minutos en segundos»
        dos = _dos_medidas(p, x, v["y"], fin)
        if dos is None or dos[2] >= fin or p.t[dos[2]].clave not in ("en", "a"):
            return None
        a = _leer_unidad(p, dos[2] + 1, fin)
        if a is None or a[1] != fin:
            return None
        return _suma_de_medidas(p, x, v["y"], dos, a[0])
    medida = _medida_con_pico(p, x, fin)
    if medida is None or medida[2] >= fin or p.t[medida[2]].clave not in ("en", "a"):
        return None
    a = _leer_unidad(p, medida[2] + 1, fin)
    if a is None or a[1] != fin:
        return None
    if x.desconocido or x.tipo in _NO_ES_NUMERO or x.tipo == "str":
        return None
    return p.nodo("_es.convertir(%s, %r, %r)" % (medida[0], medida[1], a[0]), "float", [x])


def _convertir_parte(v: Valores, p: Any) -> Optional[Nodo]:
    """«media hora en minutos» → ``_es.convertir(0.5, 'hora', 'minuto')``."""
    inicio, fin = p.actual
    medida = _parte_de_medida(p, inicio, fin)
    if medida is None or medida[2] >= fin or p.t[medida[2]].clave not in ("en", "a"):
        return None
    a = _leer_unidad(p, medida[2] + 1, fin)
    if a is None or a[1] != fin:
        return None
    return p.nodo("_es.convertir(%r, %r, %r)" % (medida[0], medida[1], a[0]), "float", [])


def _cuantas_unidades(v: Valores, p: Any) -> Optional[Nodo]:
    """«cuántos kilómetros son 5 millas» → ``_es.convertir(5, 'milla', 'kilometro')``."""
    inicio, fin = p.actual
    a = _leer_unidad(p, inicio + 1, fin)
    if a is None:
        return None
    x: Optional[Nodo] = v.get("x")
    if x is None:  # «cuántos segundos tiene un día», «cuántos minutos son media hora»
        for i in range(a[1] + 1, fin):
            medida = _parte_de_medida(p, i, fin)
            if medida is not None and medida[2] == fin:
                return p.nodo("_es.convertir(%r, %r, %r)" % (medida[0], medida[1], a[0]), "float", [])
        return None
    if "y" in v:  # «cuántos minutos son 1 hora y 30 minutos»
        dos = _dos_medidas(p, x, v["y"], fin)
        if dos is None or dos[2] != fin:
            return None
        return _suma_de_medidas(p, x, v["y"], dos, a[0])
    medida = _medida_con_pico(p, x, fin)
    if medida is None or medida[2] != fin:
        return None
    if x.desconocido or x.tipo in _NO_ES_NUMERO or x.tipo == "str":
        return None
    return p.nodo("_es.convertir(%s, %r, %r)" % (medida[0], medida[1], a[0]), "float", [x])


def _en_base(letra: str):
    """«5 en binario» → ``format(5, 'b')`` (``'101'``, sin el «0b» de Python)."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.desconocido or x.tipo not in (None, "int", "bool"):
            return None
        k: Optional[Nodo] = v.get("k")
        if k is None:
            return p.nodo("format(%s, %r)" % (x.codigo, letra), "str", [x])
        cifras = p.entero(k)
        if cifras is not None:
            return p.nodo("format(%s, %r)" % (x.codigo, "0%d%s" % (cifras, letra)), "str", [x, k])
        return p.nodo("format(%s, %r).zfill(%s)" % (x.codigo, letra, k.codigo), "str", [x, k])

    return codigo


_CIFRAS_BASE = {2: "01", 8: "01234567", 16: "0123456789abcdef"}
_PREFIJO_BASE = {2: "0b", 8: "0o", 16: "0x"}


def _cifras_validas(texto: str, base: int) -> bool:
    limpio = texto.strip().lower()
    if limpio.startswith("-"):
        limpio = limpio[1:]
    if limpio.startswith(_PREFIJO_BASE[base]):
        limpio = limpio[2:]
    return bool(limpio) and all(c in _CIFRAS_BASE[base] for c in limpio)


def _desde_base(base: int):
    """«el número del binario 101» → ``int('101', 2)``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.es_literal and isinstance(x.valor, (int, float)) and not isinstance(x.valor, bool):
            escrito = p.texto_original(x.inicio, x.fin).replace(" ", "")
            if not re.fullmatch(r"-?\d+", escrito):
                return None
            return p.nodo("int(%r, %d)" % (escrito, base), "int", [x])
        if x.es_literal and isinstance(x.valor, str):
            if not _cifras_validas(x.valor, base):
                return None
            # «ff» no es una palabra rara: es un número escrito en hexadecimal.
            return p.nodo("int(%r, %d)" % (x.valor.strip(), base), "int", [x], desconocidas=())
        if x.desconocido:
            return None
        if x.tipo == "str":
            return p.nodo("int(%s, %d)" % (x.codigo, base), "int", [x])
        if x.tipo in (None, "int"):
            # Sirve tanto si guarda el texto «101» como el número 101.
            return p.nodo("int(str(%s), %d)" % (x.codigo, base), "int", [x])
        return None

    return codigo


def _booleano(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if x.desconocido:
        return None
    return p.nodo("bool(%s)" % x.codigo, "bool", [x])


# ---------------------------------------------------------------------------
# Convertir
# ---------------------------------------------------------------------------


def _como_numero(v: Valores, p: Any) -> Nodo:
    x: Nodo = v["x"]
    if x.tipo in NUMEROS:
        return x
    return p.nodo("_es.numero(%s)" % x.codigo, None, [x])


def _a_numero(v: Valores, p: Any) -> Optional[Nodo]:
    """«respuesta a número». Pero si hay una variable «numero», «de 1 a numero» cuenta hasta ella: no es esto."""
    x: Nodo = v["x"]
    variable = p.sim.buscar("numero")
    if variable is not None and variable[1] in NUMEROS + (None,) and x.tipo in NUMEROS + (None,):
        return None
    return _como_numero(v, p)


def _ordenado(al_reves: bool):
    def codigo(v: Valores, p: Any) -> Nodo:
        x: Nodo = v["x"]
        extra = ", reverse=True" if al_reves else ""
        return p.nodo("sorted(%s%s)" % (x.codigo, extra), "list", [x])

    return codigo


def _ordenado_sin_mayusculas(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if not _coleccion(x):
        return None
    return p.nodo("sorted(%s, key=str.lower)" % x.codigo, "list", [x])


def _invertido(v: Valores, p: Any) -> Nodo:
    x: Nodo = v["x"]
    if x.tipo in ("str", "tuple"):
        return p.nodo("%s[::-1]" % p.envolver(x), x.tipo, [x])
    if x.tipo == "list":
        return p.nodo("%s[::-1]" % p.envolver(x), "list", [x])
    return p.nodo("_es.invertir(%s)" % x.codigo, None, [x])


# ---------------------------------------------------------------------------
# Numerar y emparejar
# ---------------------------------------------------------------------------


def _numerado(v: Valores, p: Any) -> Optional[Nodo]:
    """«lista numerada» → ``list(enumerate(lista, 1))`` (se cuenta desde 1)."""
    x: Nodo = v["x"]
    if not _coleccion(x):
        return None
    n: Optional[Nodo] = v.get("n")
    if n is None:
        return p.nodo("list(enumerate(%s, 1))" % x.codigo, "list", [x])
    if not _numerico(n):
        return None
    if p.entero(n) == 0:
        return p.nodo("list(enumerate(%s))" % x.codigo, "list", [x, n])
    return p.nodo("list(enumerate(%s, %s))" % (x.codigo, n.codigo), "list", [x, n])


def _emparejado(v: Valores, p: Any) -> Optional[Nodo]:
    """«empareja lista y numeros» → ``list(zip(lista, numeros))``."""
    elementos = _lista_de(v["xs"]) if "xs" in v else [v["a"], v["b"]]
    if len(elementos) < 2 or not all(_coleccion(e) for e in elementos):
        return None
    return p.nodo("list(zip(%s))" % ", ".join(e.codigo for e in elementos), "list", elementos)


# ---------------------------------------------------------------------------
# Funciones sin nombre y aplicar una función a cada elemento
# ---------------------------------------------------------------------------


def _con_nombres(p: Any, nombres: Sequence[str], cuerpo: Nodo) -> Optional[Nodo]:
    """Lee ``cuerpo`` sabiendo que ``nombres`` son variables (los datos que recibe).

    El cuerpo llega como texto (un hueco «regla»): así «lado por lado» se entiende
    aunque «lado» sea también una palabra del diccionario.
    """
    inicio, fin = p.actual
    if not (inicio <= cuerpo.inicio < cuerpo.fin <= fin):
        return None
    sim = p.sim.copia()
    sim.del_modulo = dict(sim.del_modulo)  # los datos de la función no son variables del programa
    for nombre_dato in nombres:
        sim.definir(nombre_dato, None)
    sub = type(p)(p.dic, sim, p.linea, p.t)
    sub.condicion = False
    leido = sub.expresion_completa(cuerpo.inicio, cuerpo.fin)
    if leido is None and cuerpo.fin == p.n:
        # «función de nombre que devuelve hola nombre»: un texto con el dato dentro.
        leido = sub.plantilla(cuerpo.inicio, cuerpo.fin)
    return leido


def _funcion_sin_nombre(v: Valores, p: Any) -> Optional[Nodo]:
    """«función que recibe x y devuelve x por 2» → ``lambda x: x * 2``."""
    nombres: List[str] = list(v.get("ps") or [])
    if len(set(nombres)) != len(nombres):
        return None
    regla = v["regla"]
    cuerpo = _con_nombres(p, nombres, regla)
    if cuerpo is None:
        return None
    if (cuerpo.desconocidas or cuerpo.dudoso) and regla.fin < p.n:
        # El cuerpo se prueba de más largo a más corto: si no llega al final de la
        # frase, mejor uno más corto que se entienda entero.
        return None
    cabecera = "lambda %s: " % ", ".join(nombres) if nombres else "lambda: "
    return p.nodo(cabecera + cuerpo.codigo, "func", [cuerpo])


#: Funciones del diccionario que se pueden nombrar con una palabra: «aplica largo a...».
_FUNCIONES_DICHAS = {
    "largo": "len", "longitud": "len", "tamano": "len", "absoluto": "abs", "redondeo": "round",
    "redondear": "round", "entero": "int", "decimal": "float",
}
#: «a cada uno de lista»: palabras que no son un nombre para el elemento.
_ELEMENTO_GENERICO = frozenset("uno una elemento elementos cosa valor item dato".split())


def _funcion_de(f: Nodo, p: Any) -> Optional[str]:
    """El código de la función que se aplica: una creada, una sin nombre o una dicha con palabras."""
    if f.tipo == "func" and not f.desconocido:
        return p.envolver(f)
    if f.desconocido and isinstance(f.valor, str):
        texto = normalizar(f.valor).strip()
        if texto in _FUNCIONES_DICHAS:
            return _FUNCIONES_DICHAS[texto]
        if texto == "valor absoluto":
            return "abs"
        palabras = f.valor.split()
        if len(palabras) == 1 and palabras[0].isidentifier() and not palabras[0][:1].isupper():
            return p.sim.nombre_nuevo(palabras[0])  # una función que aún no existe
        return None
    if f.nombre_simple and f.tipo in (None, "objeto"):
        return f.codigo  # una variable que guarda una función
    return None


def _aplicar(v: Valores, p: Any) -> Optional[Nodo]:
    """«aplica doble a cada elemento de lista» → ``[doble(elemento) for elemento in lista]``."""
    f: Nodo = v["f"]
    xs: Nodo = v["xs"]
    if not _coleccion(xs):
        return None
    funcion = _funcion_de(f, p)
    if funcion is None:
        return None
    variable = v.get("var")
    if not variable or normalizar(variable) in _ELEMENTO_GENERICO or variable == xs.nombre_simple:
        variable = _singular(xs)
    if variable == funcion:
        variable = "elemento"
    codigo = "[%s(%s) for %s in %s]" % (funcion, variable, variable, p.envolver(xs))
    return p.nodo(codigo, "list", [xs] if f.desconocido else [f, xs])


# ---------------------------------------------------------------------------
# Las entradas
# ---------------------------------------------------------------------------

ENTRADAS: List[Entrada] = [
    # --- Contar y medir ------------------------------------------------------
    Entrada(
        python="len(x)",
        formas=[
            "(largo|longitud|tamaño|medida|cantidad de elementos|numero de elementos|cantidad de letras|numero de letras) [de] {x}",
            "(cuantos elementos tiene|cuantas letras tiene|cuantos hay en|cuantas cosas tiene|cuantos tiene) {x}",
            "(cuantos|cuantas) (elementos|cosas|valores|datos|numeros) (hay en|tiene|contiene|lleva) {x}",
            "(cuenta|contar|cuentame) (elementos|valores|datos) (de|en|que hay en) {x}",
            "(cuanto mide|cuanto miden|lo que mide|lo que miden) {x}",
        ],
        codigo=_largo,
        tipo="int",
        descripcion="Cuántos elementos tiene una lista, o cuántas letras un texto",
        ejemplos=[
            ("muestra largo de lista", "print(len(lista))"),
            ("n vale cuántas letras tiene nombre", "n = len(nombre)"),
            ("muestra cuántos elementos hay en numeros", "print(len(numeros))"),
            ("muestra cuánto mide texto", "print(len(texto))"),
        ],
    ),
    Entrada(
        python="len(str(abs(n)))",
        formas=[
            "(cuantas cifras tiene|cuantos digitos tiene|numero de cifras de|numero de digitos de|cantidad de cifras de|cantidad de digitos de|cifras de) {x}",
        ],
        codigo=_cifras,
        tipo="int",
        descripcion="Cuántas cifras tiene un número (sin contar el signo)",
        ejemplos=[("muestra cuántas cifras tiene 2024", "print(len(str(abs(2024))))")],
    ),
    # --- Sumar y multiplicar ---------------------------------------------------
    Entrada(
        python="sum(x)",
        formas=[
            "(suma|la suma|suma total|total|el total) de {xs:lista}",
            "(suma|la suma|suma total|total|el total) de (elementos|numeros|cantidades) (de|en) {xs:lista}",
            "(cuanto suman|cuanto suma|lo que suman|lo que suma) {xs:lista}",
            "(suma|sumar) [de] (todos|todas) [los numeros|los elementos|los valores|las cantidades] (de|en) {xs:lista}",
            "(suma|sumar) [de] (todos|todas) {xs:lista}",
            "(suma|sumar) {xs:lista}",
            "{xs} (sumados|sumadas|sumado|sumada|todos sumados|todas sumadas)",
        ],
        codigo=_suma,
        sufijo=ADJETIVO,
        descripcion="Suma todos los números de una lista (o los que se digan)",
        nota="De un diccionario se suman los valores, no las claves: «la suma de precios».",
        ejemplos=[
            ("muestra la suma de numeros", "print(sum(numeros))"),
            ("muestra la suma de 1, 2 y 3", "print(1 + 2 + 3)"),
            ("muestra la suma de todos los números de lista", "print(sum(lista))"),
            ("muestra numeros sumados", "print(sum(numeros))"),
            ("muestra cuánto suman numeros", "print(sum(numeros))"),
            ("suma 5 y 7", "_es.ver(5 + 7)"),
        ],
    ),
    Entrada(
        python="sum(range(a, b + 1))",
        formas=["(suma|la suma|suma total|total|el total) de {a} (a|hasta) {b}"],
        codigo=_suma_rango,
        tipo="int",
        descripcion="Suma todos los números de uno a otro (los dos incluidos)",
        ejemplos=[("muestra la suma de 1 a 100", "print(sum(range(1, 101)))"), ("muestra la suma del 1 al 10", "print(sum(range(1, 11)))")],
    ),
    Entrada(
        python="sum(x, inicio)",
        formas=["(suma|la suma|suma total) de {xs:lista} (empezando en|empezando por|empezando desde|partiendo de|contando desde) {s}"],
        codigo=_suma,
        descripcion="Suma los números de una lista empezando por otro número",
        ejemplos=[("muestra la suma de numeros empezando en 100", "print(sum(numeros, 100))")],
    ),
    Entrada(
        python="math.prod(x)",
        formas=[
            "(multiplica|multiplicar) [entre si] (todos|todas) [los numeros|los elementos|los valores] (de|en) {xs:lista}",
            "{xs} (multiplicados|multiplicadas) entre si",
        ],
        codigo=_producto,
        sufijo=ADJETIVO,
        importa=("math",),
        descripcion="Multiplica entre sí todos los números de una lista",
        ejemplos=[
            ("muestra multiplica todos los de numeros", "print(math.prod(numeros))"),
            ("muestra numeros multiplicados entre sí", "print(math.prod(numeros))"),
        ],
    ),
    Entrada(
        python="sum(x) / len(x)",
        formas=["(media|la media|promedio|el promedio|media de los numeros) de {xs:lista}"],
        codigo=_media,
        tipo="float",
        descripcion="La media (el promedio) de una lista de números",
        ejemplos=[
            ("muestra la media de numeros", "print(sum(numeros) / len(numeros))"),
            ("muestra la media de 4, 5 y 9", "print((4 + 5 + 9) / 3)"),
        ],
    ),
    # --- Máximo y mínimo -------------------------------------------------------
    Entrada(
        python="max(x)",
        formas=[
            "(maximo|el maximo|mayor|el mayor|la mayor|valor maximo|el valor maximo) (de|entre) {xs:lista}",
            "(mas grande|mas alto|mas alta|numero mas grande|numero mas alto|valor mas alto|valor mas grande|numero mayor|valor mayor) (de|entre|en) {xs:lista}",
            "(ultimo|ultima) (en orden alfabetico|por orden alfabetico|alfabeticamente) (de|entre|en) {xs:lista}",
            "(cual|que|quien) es (mayor|mas grande|mas alto|mas alta) , {a} o {b}",
            "(cual|que|quien) es (mayor|mas grande|mas alto|mas alta) (de|entre) {a} (o|y) {b}",
            "(cual|que|quien) es (mayor|mas grande|mas alto|mas alta) {a} o {b}",
        ],
        codigo=_maximo_minimo("max"),
        descripcion="El más grande (con textos, el último por orden alfabético)",
        ejemplos=[
            ("muestra el máximo de numeros", "print(max(numeros))"),
            ("muestra el mayor de a y b", "print(max(a, b))"),
            ("muestra el número más alto de numeros", "print(max(numeros))"),
            ("muestra la última en orden alfabético de palabras", "print(max(palabras))"),
        ],
    ),
    Entrada(
        python="min(x)",
        formas=[
            "(minimo|el minimo|menor|el menor|la menor|valor minimo|el valor minimo) (de|entre) {xs:lista}",
            "(mas pequeño|mas pequeña|mas bajo|mas baja|mas chico|numero mas pequeño|numero mas bajo|valor mas bajo|valor mas pequeño|numero menor|valor menor) (de|entre|en) {xs:lista}",
            "(primero|primera) (en orden alfabetico|por orden alfabetico|alfabeticamente) (de|entre|en) {xs:lista}",
            "(cual|que|quien) es (menor|mas pequeño|mas pequeña|mas bajo|mas baja|mas chico) , {a} o {b}",
            "(cual|que|quien) es (menor|mas pequeño|mas pequeña|mas bajo|mas baja|mas chico) (de|entre) {a} (o|y) {b}",
            "(cual|que|quien) es (menor|mas pequeño|mas pequeña|mas bajo|mas baja|mas chico) {a} o {b}",
        ],
        codigo=_maximo_minimo("min"),
        descripcion="El más pequeño (con textos, el primero por orden alfabético)",
        ejemplos=[
            ("muestra el mínimo de numeros", "print(min(numeros))"),
            ("muestra el más pequeño de 7, 3 y 5", "print(min(7, 3, 5))"),
            ("muestra la primera en orden alfabético de palabras", "print(min(palabras))"),
        ],
    ),
    Entrada(
        python="max(x, default=d)",
        formas=[
            "(maximo|el maximo|mayor|el mayor|valor maximo|mas grande) de {x} [,] o {d} si <funciones_vacia>",
            "(maximo|el maximo|mayor|el mayor|valor maximo|mas grande) de {x} [,] (con|o) {d} por defecto",
        ],
        codigo=_con_defecto("max"),
        descripcion="El más grande de una lista, o un valor fijo si la lista está vacía",
        ejemplos=[("muestra el máximo de numeros o 0 si está vacía", "print(max(numeros, default=0))")],
    ),
    Entrada(
        python="min(x, default=d)",
        formas=[
            "(minimo|el minimo|menor|el menor|valor minimo|mas pequeño) de {x} [,] o {d} si <funciones_vacia>",
            "(minimo|el minimo|menor|el menor|valor minimo|mas pequeño) de {x} [,] (con|o) {d} por defecto",
        ],
        codigo=_con_defecto("min"),
        descripcion="El más pequeño de una lista, o un valor fijo si la lista está vacía",
        ejemplos=[("muestra el mínimo de lista o 0 si está vacía", "print(min(lista, default=0))")],
    ),
    Entrada(
        python="max(x, key=len)",
        formas=[
            "(palabra|texto|nombre|frase|cadena|elemento|linea) (mas larga|mas largo) (de|en|entre) {x}",
            "(mas larga|mas largo) (de|en|entre) {x}",
            "(palabra|texto|nombre|frase|cadena|elemento|linea) con mas (letras|caracteres) (de|en|entre) {x}",
            "(palabra|texto|nombre|frase|cadena|elemento|linea) de (mayor|mas) (longitud|largo|tamaño) (de|en|entre) {x}",
            "(maximo|el maximo|mayor|el mayor|la mayor) de {x} (por|segun) [su|sus] <funciones_criterio>",
            "(numero|valor|elemento) mas (lejano|alejado) (de|del) cero (de|en|entre) {x}",
        ],
        codigo=_extremo_por("max"),
        descripcion="El más grande según algo: la palabra más larga, el número más lejos de cero...",
        ejemplos=[
            ("muestra la palabra más larga de palabras", "print(max(palabras, key=len))"),
            ("muestra el mayor de numeros por valor absoluto", "print(max(numeros, key=abs))"),
        ],
    ),
    Entrada(
        python="min(x, key=len)",
        formas=[
            "(palabra|texto|nombre|frase|cadena|elemento|linea) (mas corta|mas corto) (de|en|entre) {x}",
            "(mas corta|mas corto) (de|en|entre) {x}",
            "(palabra|texto|nombre|frase|cadena|elemento|linea) con menos (letras|caracteres) (de|en|entre) {x}",
            "(palabra|texto|nombre|frase|cadena|elemento|linea) de (menor|menos) (longitud|largo|tamaño) (de|en|entre) {x}",
            "(minimo|el minimo|menor|el menor|la menor) de {x} (por|segun) [su|sus] <funciones_criterio>",
            "(numero|valor|elemento) mas (cercano|proximo) (a|al) cero (de|en|entre) {x}",
            "mas (cercano|proximo) (a|al) cero (de|en|entre) {x}",
        ],
        codigo=_extremo_por("min"),
        descripcion="El más pequeño según algo: la palabra más corta, el número más cerca de cero...",
        ejemplos=[
            ("muestra la palabra más corta de palabras", "print(min(palabras, key=len))"),
            ("muestra el número más cercano a cero de numeros", "print(min(numeros, key=abs))"),
        ],
    ),
    Entrada(
        python="max(x, key=f)",
        formas=["(maximo|el maximo|mayor|el mayor|la mayor) de {x} (por|segun) [su|sus] {k}"],
        codigo=_extremo_por("max", libre=True),
        descripcion="El que tiene más de algo: «el mayor de alumnos por nota»",
        nota="Detrás de «por» puede ir una función que ya exista o el nombre de un dato de cada elemento.",
        ejemplos=[
            (
                "alumnos vale lista vacía\nmejor vale el mayor de alumnos por nota",
                "alumnos = []\nmejor = max(alumnos, key=lambda alumno: _es.dato(alumno, 'nota'))",
            ),
        ],
    ),
    Entrada(
        python="min(x, key=f)",
        formas=["(minimo|el minimo|menor|el menor|la menor) de {x} (por|segun) [su|sus] {k}"],
        codigo=_extremo_por("min", libre=True),
        descripcion="El que tiene menos de algo: «el menor de alumnos por edad»",
        ejemplos=[
            (
                "alumnos vale lista vacía\nmuestra el menor de alumnos por edad",
                "alumnos = []\nprint(min(alumnos, key=lambda alumno: _es.dato(alumno, 'edad')))",
            ),
        ],
    ),
    # --- Números -------------------------------------------------------------
    Entrada(
        python="abs(x)",
        formas=[
            "(valor absoluto|absoluto|distancia a cero de|distancia al cero de) [de] {x}",
            "{x} (sin signo|sin el signo|en positivo)",
        ],
        codigo="abs({x})",
        sufijo=ADJETIVO,
        descripcion="El número sin signo (sin el menos)",
        ejemplos=[("muestra el valor absoluto de -5", "print(abs(-5))"), ("muestra -7 en positivo", "print(abs(-7))")],
    ),
    Entrada(
        python="round(x, n)",
        formas=[
            "(redondea|redondeo de|redondear|el redondeo de) {x} [(a|con) {n} (decimales|decimal|cifras decimales)]",
            "{x} (redondeado|redondeada|redondeados|redondeadas) [(a|con) {n} (decimales|decimal|cifras decimales)]",
        ],
        codigo=_redondear,
        sufijo=ADJETIVO,
        descripcion="Redondea un número (sin decimales, o con los que se digan)",
        nota="Si acaba justo en 5, a veces va hacia el número par: 2,5 queda en 2 y 3,5 en 4.",
        ejemplos=[("muestra redondea 3,14159 a 2 decimales", "print(round(3.14159, 2))"), ("muestra 2,6 redondeado", "print(round(2.6))")],
    ),
    Entrada(
        python="round(x, -1)",
        formas=[
            "(redondea|redondeo de|redondear|el redondeo de) {x} (a|hasta|en) <funciones_unidad>",
            "{x} (redondeado|redondeada|redondeados|redondeadas) (a|hasta|en) <funciones_unidad>",
        ],
        codigo=_redondear_a,
        sufijo=ADJETIVO,
        descripcion="Redondea a la decena, a la centena, al millar, a la décima...",
        ejemplos=[
            ("muestra redondea 1234 a la decena", "print(round(1234, -1))"),
            ("muestra 1234 redondeado a la centena", "print(round(1234, -2))"),
            ("muestra redondea 3,14159 a la centésima", "print(round(3.14159, 2))"),
        ],
    ),
    Entrada(
        python="divmod(a, b)",
        formas=[
            # Cada palabra suelta: así «el cociente y el resto» salta los artículos.
            "(cociente|division entera) (y|con) resto (de|al) [dividir] {a} (entre|por) {b}",
            "division con resto (de|al) [dividir] {a} (entre|por) {b}",
            "{a} entre {b} con resto",
            "(divide|dividir) {a} entre {b} con resto",
        ],
        codigo=_cociente_resto,
        precedencia=PRODUCTO,
        tipo="tuple",
        descripcion="El cociente y el resto de una división, los dos a la vez",
        ejemplos=[
            ("muestra el cociente y el resto de 17 entre 5", "print(divmod(17, 5))"),
            ("muestra la división entera y el resto de 20 entre 6", "print(divmod(20, 6))"),
            ("c, r valen 17 entre 5 con resto", "c, r = divmod(17, 5)"),
        ],
    ),
    Entrada(
        python="_es.en_letras(n)",
        formas=[
            "{x} (en letras|con letras|con letra|con palabras)",
            "{x} (escrito|escrita|dicho|dicha|puesto|pasado|convertido) (en|con|a) (letras|palabras)",
            "(pasa|convierte|pasar|convertir) {x} a (letras|palabras)",
            "(como se escribe|como se dice|como se lee) [el numero] {x} [(en|con) (letras|palabras)]",
        ],
        codigo=_con_numero("en_letras", "str"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="str",
        descripcion="Un número dicho con palabras",
        nota="«123 en letras» da ciento veintitrés; con decimales, «3,5 en letras» da tres coma cinco.",
        ejemplos=[
            ("muestra 123 en letras", "print(_es.en_letras(123))"),
            ("texto vale total en letras", "texto = _es.en_letras(total)"),
        ],
    ),
    Entrada(
        python="_es.en_romano(n)",
        formas=[
            "{x} (en|a|con) (romano|romanos|numeros romanos|numero romano|numeracion romana)",
            "{x} (escrito|pasado|convertido|puesto) (en|a|con) (romano|romanos|numeros romanos|numeracion romana)",
            "(pasa|convierte|pasar|convertir) {x} (a|en) (romano|romanos|numeros romanos|numeracion romana)",
            "(romano de|el romano de|numero romano de|el numero romano de) {x}",
        ],
        codigo=_con_numero("en_romano", "str"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="str",
        descripcion="Un número escrito en números romanos (del 1 al 3999)",
        ejemplos=[("muestra 2024 en números romanos", "print(_es.en_romano(2024))")],
    ),
    Entrada(
        python="_es.de_romano(texto)",
        formas=[
            "(numero|valor|decimal|entero) (del|de|en) [numero] romano {x}",
            "(numero romano|romano) {x} (en|a|como) (decimal|numero|entero|cifras|numeros)",
            "{x} (de|desde|en) (romano|romanos|numeros romanos) (a|en) (decimal|numero|entero|cifras|numeros)",
        ],
        codigo=_de_romano,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="int",
        descripcion="El número que dice un número romano",
        ejemplos=[("muestra el número romano MMXXIV en cifras", "print(_es.de_romano('MMXXIV'))")],
    ),
    Entrada(
        python="_es.divisores(n)",
        formas=[
            "(divisores|los divisores|todos los divisores|lista de divisores|la lista de divisores) (de|del) {x}",
            "(numeros que dividen a|los numeros que dividen a|entre que numeros se divide|entre que numeros se puede dividir) {x}",
        ],
        codigo=_con_numero("divisores", "list"),
        tipo="list",
        descripcion="Los números que dividen justo a otro",
        ejemplos=[("muestra los divisores de 12", "print(_es.divisores(12))")],
    ),
    Entrada(
        python="_es.convertir(n, 'milla', 'kilometro')",
        formas=[
            "{x} <funciones_medida> (en|a) <funciones_medida>",
            "{x} <funciones_medida> y (media|medio|cuarto|tres cuartos) (en|a) <funciones_medida>",
            "{x} <funciones_medida> (y|con) {y} <funciones_medida> (en|a) <funciones_medida>",
            "(pasa|convierte|pasar|convertir|cambia|transforma) {x} <funciones_medida> (en|a) <funciones_medida>",
            "(pasa|convierte|pasar|convertir|cambia|transforma) {x} <funciones_medida> y (media|medio|cuarto|tres cuartos) (en|a) <funciones_medida>",
        ],
        codigo=_convertir_unidad,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="float",
        descripcion="Una medida pasada a otra unidad (longitud, peso, tiempo, temperatura, capacidad...)",
        nota="Las dos unidades tienen que medir lo mismo: «5 millas en kilómetros», «30 grados celsius a fahrenheit», «2 horas en minutos».",
        ejemplos=[
            ("muestra 5 millas en kilómetros", "print(_es.convertir(5, 'milla', 'kilometro'))"),
            ("convierte 30 grados celsius a fahrenheit", "_es.ver(_es.convertir(30, 'celsius', 'fahrenheit'))"),
        ],
    ),
    Entrada(
        python="_es.convertir(n, 'milla', 'kilometro') ",
        formas=[
            "(cuantos|cuantas) <funciones_medida> (son|hay en|tiene|tienen|es|hacen|equivalen a) {x} <funciones_medida>",
            "(cuantos|cuantas) <funciones_medida> (son|hay en|tiene|tienen|es|hacen|equivalen a) {x} <funciones_medida> y (media|medio|cuarto|tres cuartos)",
            "(cuantos|cuantas) <funciones_medida> (son|hay en|tiene|tienen|es|hacen|equivalen a) {x} <funciones_medida> (y|con) {y} <funciones_medida>",
            "(cuantos|cuantas) <funciones_medida> (tiene|hay en|son|es|hacen|equivalen a) (un|una) <funciones_medida>",
            "(cuantos|cuantas) <funciones_medida> (tiene|hay en|son|es|hacen|equivalen a) (un|una) <funciones_medida> y (media|medio|cuarto|tres cuartos)",
            "(cuantos|cuantas) <funciones_medida> (tiene|hay en|son|es|hacen|equivalen a) (media|medio|cuarto de|tres cuartos de) <funciones_medida>",
        ],
        codigo=_cuantas_unidades,
        tipo="float",
        descripcion="Cuántas unidades de una clase hay en una medida dicha en otra",
        nota="La medida puede llevar un pico: «2 horas y media», «un kilo y cuarto», «media hora», «tres cuartos de kilo».",
        ejemplos=[
            ("muestra cuántos kilómetros son 5 millas", "print(_es.convertir(5, 'milla', 'kilometro'))"),
            ("muestra cuántos segundos tiene un día", "print(_es.convertir(1, 'dia', 'segundo'))"),
            ("muestra cuántos minutos son 2 horas y media", "print(_es.convertir(2 + 0.5, 'hora', 'minuto'))"),
            ("muestra cuántos minutos son tres cuartos de hora", "print(_es.convertir(0.75, 'hora', 'minuto'))"),
        ],
    ),
    Entrada(
        python="_es.convertir(0.5, 'hora', 'minuto')",
        formas=["(media|medio|cuarto de|tres cuartos de) <funciones_medida> (en|a) <funciones_medida>"],
        codigo=_convertir_parte,
        tipo="float",
        descripcion="Media medida, un cuarto o tres cuartos, pasada a otra unidad",
        ejemplos=[
            ("muestra media hora en minutos", "print(_es.convertir(0.5, 'hora', 'minuto'))"),
            ("muestra tres cuartos de kilo en gramos", "print(_es.convertir(0.75, 'kilogramo', 'gramo'))"),
        ],
    ),
    Entrada(
        python="format(n, 'b')",
        formas=[
            "{x} (en|a) binario [con {k} (cifras|bits|digitos)]",
            "{x} (pasado|convertido|escrito) (a|en) binario [con {k} (cifras|bits|digitos)]",
            "(binario de|el binario de|numero binario de|representacion binaria de) {x}",
            "(pasa|convierte|pasar|convertir) {x} (a|en) binario",
        ],
        codigo=_en_base("b"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="str",
        descripcion="Un número escrito en binario (con ceros y unos)",
        nota="Sale un texto solo con las cifras: «5 en binario» da 101. Con «con 8 cifras» se rellena con ceros por la izquierda.",
        ejemplos=[
            ("muestra 5 en binario", "print(format(5, 'b'))"),
            ("muestra n en binario con 8 cifras", "print(format(n, '08b'))"),
        ],
    ),
    Entrada(
        python="format(n, 'o')",
        formas=[
            "{x} (en|a) octal",
            "{x} (pasado|convertido|escrito) (a|en) octal",
            "(octal de|el octal de|numero octal de) {x}",
            "(pasa|convierte|pasar|convertir) {x} (a|en) octal",
        ],
        codigo=_en_base("o"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="str",
        descripcion="Un número escrito en octal (con cifras del 0 al 7)",
        ejemplos=[("muestra 8 en octal", "print(format(8, 'o'))")],
    ),
    Entrada(
        python="format(n, 'x')",
        formas=[
            "{x} (en|a) hexadecimal [con {k} (cifras|digitos)]",
            "{x} (pasado|convertido|escrito) (a|en) hexadecimal [con {k} (cifras|digitos)]",
            "(hexadecimal de|el hexadecimal de|numero hexadecimal de) {x}",
            "(pasa|convierte|pasar|convertir) {x} (a|en) hexadecimal",
        ],
        codigo=_en_base("x"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="str",
        descripcion="Un número escrito en hexadecimal (con cifras del 0 al 9 y letras de la a a la f)",
        ejemplos=[("muestra 255 en hexadecimal", "print(format(255, 'x'))")],
    ),
    Entrada(
        python="int(x, 2)",
        formas=[
            "(numero|valor|decimal|entero) (del|de|en|desde) binario {x}",
            "(binario|numero binario) {x} (en|a|como) (decimal|numero|entero)",
            "{x} (de|desde|en) binario (a|en) (decimal|numero|entero)",
            "(pasa|convierte|pasar|convertir) [el] binario {x} (a|en) (decimal|numero|entero)",
            "(pasa|convierte|pasar|convertir) {x} (de|desde) binario (a|en) (decimal|numero|entero)",
        ],
        codigo=_desde_base(2),
        tipo="int",
        descripcion="El número que representa un binario («101» es 5)",
        ejemplos=[
            ("muestra el número del binario 101", "print(int('101', 2))"),
            ("muestra 1111 de binario a decimal", "print(int('1111', 2))"),
        ],
    ),
    Entrada(
        python="int(x, 8)",
        formas=[
            "(numero|valor|decimal|entero) (del|de|en|desde) octal {x}",
            "(octal|numero octal) {x} (en|a|como) (decimal|numero|entero)",
            "{x} (de|desde|en) octal (a|en) (decimal|numero|entero)",
            "(pasa|convierte|pasar|convertir) [el] octal {x} (a|en) (decimal|numero|entero)",
            "(pasa|convierte|pasar|convertir) {x} (de|desde) octal (a|en) (decimal|numero|entero)",
        ],
        codigo=_desde_base(8),
        tipo="int",
        descripcion="El número que representa un octal («17» es 15)",
        ejemplos=[("muestra el número del octal 17", "print(int('17', 8))")],
    ),
    Entrada(
        python="int(x, 16)",
        formas=[
            "(numero|valor|decimal|entero) (del|de|en|desde) hexadecimal {x}",
            "(hexadecimal|numero hexadecimal) {x} (en|a|como) (decimal|numero|entero)",
            "{x} (de|desde|en) hexadecimal (a|en) (decimal|numero|entero)",
            "(pasa|convierte|pasar|convertir) [el] hexadecimal {x} (a|en) (decimal|numero|entero)",
            "(pasa|convierte|pasar|convertir) {x} (de|desde) hexadecimal (a|en) (decimal|numero|entero)",
        ],
        codigo=_desde_base(16),
        tipo="int",
        descripcion="El número que representa un hexadecimal («ff» es 255)",
        ejemplos=[
            ("muestra el número del hexadecimal ff", "print(int('ff', 16))"),
            ("muestra ff de hexadecimal a número", "print(int('ff', 16))"),
        ],
    ),
    Entrada(
        python="bool(x)",
        formas=[
            "{x} (como|en|a) (verdadero o falso|booleano|valor logico|logico|valor de verdad)",
            "(valor de verdad|valor logico|booleano) de {x}",
            "(convierte|pasa|convertir|pasar) {x} a (verdadero o falso|booleano|valor logico)",
        ],
        codigo=_booleano,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="bool",
        descripcion="Verdadero o falso según el valor: el cero, el texto vacío y la lista vacía son falso",
        ejemplos=[("muestra x como verdadero o falso", "print(bool(x))"), ("muestra lista vacía como verdadero o falso", "print(bool([]))")],
    ),
    # --- Convertir -------------------------------------------------------------
    Entrada(
        python="int(x)",
        formas=[
            "(parte entera de|entero de|numero entero de|quita los decimales a|sin decimales) {x}",
            "{x} (como entero|en entero|sin decimales|a entero|convertido a entero|pasado a entero)",
            "(convierte|pasa|convertir|pasar) {x} a (entero|numero entero)",
        ],
        codigo="int({x})",
        tipo="int",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Convierte en número entero (quitando los decimales)",
        ejemplos=[("muestra entero de 7,9", "print(int(7.9))"), ("muestra convierte 7,9 a entero", "print(int(7.9))")],
    ),
    Entrada(
        python="float(x)",
        formas=[
            "{x} (como decimal|en decimal|con decimales|a decimal|convertido a decimal|pasado a decimal)",
            "(decimal de|numero decimal de) {x}",
            "(convierte|pasa|convertir|pasar) {x} a (decimal|numero decimal)",
        ],
        codigo="float({x})",
        tipo="float",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Convierte en número decimal",
        ejemplos=[("muestra 5 como decimal", "print(float(5))")],
    ),
    Entrada(
        python="número desde un texto",
        formas=["{x} (como numero|en numero|convertido a numero)", "(convierte|pasa|convertir) {x} a numero"],
        codigo=_como_numero,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Convierte un texto en número («7» → 7, «3,5» → 3,5)",
        ejemplos=[("n vale respuesta como número", "n = _es.numero(respuesta)")],
    ),
    Entrada(
        python="número desde un texto",
        formas=["{x} a numero"],
        codigo=_a_numero,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Convierte un texto en número, dicho más corto",
        nota="Si tienes una variable que se llama «número», «de 1 a número» cuenta hasta ella.",
        ejemplos=[('n vale "3,5" a número', "n = _es.numero('3,5')")],
    ),
    Entrada(
        python="str(x)",
        formas=["{x} (como texto|en texto|convertido a texto|a texto)", "(convierte|pasa|convertir) {x} a texto", "texto de {x}"],
        codigo="_es.texto({x})",
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Convierte en texto (para unirlo a otro texto)",
        ejemplos=[("mensaje vale edad como texto", "mensaje = _es.texto(edad)")],
    ),
    # --- Ordenar e invertir --------------------------------------------------
    Entrada(
        python="sorted(x)",
        formas=[
            "{x} (ordenado|ordenada|ordenados|ordenadas) [de menor a mayor|alfabeticamente|por orden]",
            "{x} de menor a mayor",
            "{x} (en orden alfabetico|por orden alfabetico|alfabeticamente|en orden ascendente|de menos a mas)",
            "(ordenado|ordenada|version ordenada de|la version ordenada de) {x}",
        ],
        codigo=_ordenado(False),
        tipo="list",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Una copia ordenada (de menor a mayor, o por orden alfabético)",
        ejemplos=[("muestra numeros ordenados", "print(sorted(numeros))"), ("muestra frutas en orden alfabético", "print(sorted(frutas))")],
    ),
    Entrada(
        python="sorted(x, reverse=True)",
        formas=[
            "{x} (ordenado|ordenada|ordenados|ordenadas) (de mayor a menor|al reves|del reves|al contrario|de mas a menos|en orden descendente|en orden inverso|descendente)",
            "{x} (de mayor a menor|de mas a menos|en orden descendente)",
        ],
        codigo=_ordenado(True),
        tipo="list",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Una copia ordenada de mayor a menor",
        ejemplos=[
            ("muestra numeros de mayor a menor", "print(sorted(numeros, reverse=True))"),
            ("muestra numeros en orden descendente", "print(sorted(numeros, reverse=True))"),
        ],
    ),
    Entrada(
        python="sorted(x, key=len)",
        formas=[
            "{x} <funciones_ordenado> (por|segun) [su|sus] <funciones_criterio> [<funciones_en_orden>]",
            "{x} <funciones_ordenado> <funciones_en_orden> (por|segun) [su|sus] <funciones_criterio>",
            "{x} [<funciones_ordenado>] <funciones_corto_a_largo>",
        ],
        codigo=_ordenado_por(False),
        tipo="list",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Una copia ordenada según algo: por largo, por valor absoluto...",
        ejemplos=[
            ("muestra palabras ordenadas por largo", "print(sorted(palabras, key=len))"),
            ("muestra numeros ordenados por valor absoluto", "print(sorted(numeros, key=abs))"),
            ("muestra frutas de la más corta a la más larga", "print(sorted(frutas, key=len))"),
        ],
    ),
    Entrada(
        python="sorted(x, key=len, reverse=True)",
        formas=[
            "{x} <funciones_ordenado> (por|segun) [su|sus] <funciones_criterio> <funciones_al_reves>",
            "{x} <funciones_ordenado> <funciones_al_reves> (por|segun) [su|sus] <funciones_criterio>",
            "{x} [<funciones_ordenado>] <funciones_largo_a_corto>",
        ],
        codigo=_ordenado_por(True),
        tipo="list",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Una copia ordenada según algo, de más a menos",
        ejemplos=[
            ("muestra palabras ordenadas por largo de mayor a menor", "print(sorted(palabras, key=len, reverse=True))"),
            ("muestra frutas de la más larga a la más corta", "print(sorted(frutas, key=len, reverse=True))"),
        ],
    ),
    Entrada(
        python="sorted(x, key=str.lower)",
        formas=[
            "{x} [<funciones_ordenado>] [alfabeticamente|por orden alfabetico|en orden alfabetico] <funciones_sin_mirar> (mayusculas|mayusculas y minusculas|mayusculas ni minusculas|mayusculas o minusculas)",
        ],
        codigo=_ordenado_sin_mayusculas,
        tipo="list",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Una copia ordenada por orden alfabético, sin fijarse en las mayúsculas",
        ejemplos=[("muestra palabras ordenadas sin mirar mayúsculas", "print(sorted(palabras, key=str.lower))")],
    ),
    Entrada(
        python="sorted(x, key=f)",
        formas=[
            "{x} <funciones_ordenado> (por|segun) [su|sus] {k} [<funciones_en_orden>]",
        ],
        codigo=_ordenado_por(False, libre=True),
        tipo="list",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Una copia ordenada por un dato de cada elemento, o por lo que da una función",
        nota="«alumnos ordenados por nota» ordena por el dato «nota» de cada alumno.",
        ejemplos=[
            (
                "alumnos vale lista vacía\nmuestra alumnos ordenados por nota",
                "alumnos = []\nprint(sorted(alumnos, key=lambda alumno: _es.dato(alumno, 'nota')))",
            ),
        ],
    ),
    Entrada(
        python="sorted(x, key=f, reverse=True)",
        formas=[
            "{x} <funciones_ordenado> (por|segun) [su|sus] {k} <funciones_al_reves>",
        ],
        codigo=_ordenado_por(True, libre=True),
        tipo="list",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Una copia ordenada por un dato de cada elemento, de más a menos",
        ejemplos=[
            (
                "alumnos vale lista vacía\nranking vale alumnos ordenados por nota de mayor a menor",
                "alumnos = []\nranking = sorted(alumnos, key=lambda alumno: _es.dato(alumno, 'nota'), reverse=True)",
            ),
        ],
    ),
    Entrada(
        python="lista.sort(key=len)",
        formas=[
            "(ordena|ordenar) {l:destino} (por|segun) [su|sus] <funciones_criterio> [<funciones_en_orden>]",
            "(ordena|ordenar) {l:destino} <funciones_en_orden> (por|segun) [su|sus] <funciones_criterio>",
            "(ordena|ordenar) (por|segun) [su|sus] <funciones_criterio> {l:destino}",
            "(ordena|ordenar) {l:destino} <funciones_corto_a_largo>",
            "(ordena|ordenar) {l:destino} [alfabeticamente|por orden alfabetico|en orden alfabetico] <funciones_sin_mirar> (mayusculas|mayusculas y minusculas|mayusculas ni minusculas|mayusculas o minusculas)",
        ],
        codigo=_ordenar_por(False),
        clase="sentencia",
        descripcion="Ordena una lista según algo: por largo, por valor absoluto, sin mirar mayúsculas...",
        ejemplos=[
            ("ordena palabras por largo", "palabras.sort(key=len)"),
            ("ordena numeros por valor absoluto", "numeros.sort(key=abs)"),
            ("ordena palabras sin mirar mayúsculas", "palabras.sort(key=str.lower)"),
        ],
    ),
    Entrada(
        python="lista.sort(key=len, reverse=True)",
        formas=[
            "(ordena|ordenar) {l:destino} (por|segun) [su|sus] <funciones_criterio> <funciones_al_reves>",
            "(ordena|ordenar) {l:destino} <funciones_al_reves> (por|segun) [su|sus] <funciones_criterio>",
            "(ordena|ordenar) {l:destino} <funciones_largo_a_corto>",
        ],
        codigo=_ordenar_por(True),
        clase="sentencia",
        descripcion="Ordena una lista según algo, de más a menos",
        ejemplos=[("ordena palabras por largo de mayor a menor", "palabras.sort(key=len, reverse=True)")],
    ),
    Entrada(
        python="lista.sort(key=f)",
        formas=["(ordena|ordenar) {l:destino} (por|segun) [su|sus] {k} [<funciones_en_orden>]"],
        codigo=_ordenar_por(False, libre=True),
        clase="sentencia",
        descripcion="Ordena una lista por un dato de cada elemento, o por lo que da una función",
        ejemplos=[
            (
                "alumnos vale lista vacía\nordena alumnos por nota",
                "alumnos = []\nalumnos.sort(key=lambda alumno: _es.dato(alumno, 'nota'))",
            ),
        ],
    ),
    Entrada(
        python="lista.sort(key=f, reverse=True)",
        formas=["(ordena|ordenar) {l:destino} (por|segun) [su|sus] {k} <funciones_al_reves>"],
        codigo=_ordenar_por(True, libre=True),
        clase="sentencia",
        descripcion="Ordena una lista por un dato de cada elemento, de más a menos",
        ejemplos=[
            (
                "alumnos vale lista vacía\nordena alumnos por nota de mayor a menor",
                "alumnos = []\nalumnos.sort(key=lambda alumno: _es.dato(alumno, 'nota'), reverse=True)",
            ),
        ],
    ),
    Entrada(
        python="x[::-1]",
        formas=[
            "{x} (al reves|del reves|invertido|invertida|invertidos|invertidas|al contrario|dado la vuelta|dada la vuelta|en orden inverso)",
        ],
        codigo=_invertido,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Del último al primero (también letras de un texto)",
        ejemplos=[("muestra nombre al revés", "print(nombre[::-1])")],
    ),
    # --- Numerar y emparejar ---------------------------------------------------
    Entrada(
        python="list(enumerate(x, 1))",
        formas=[
            "{x} (numerado|numerada|numerados|numeradas|enumerado|enumerada|enumerados|enumeradas|con su numero|con sus numeros|con su posicion|con sus posiciones) [(desde|empezando en|empezando por|a partir de) {n}]",
            "(numera|numerar|enumera|enumerar) {x} [(desde|empezando en|empezando por|a partir de) {n}]",
        ],
        codigo=_numerado,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        tipo="list",
        descripcion="Cada elemento junto a su número de orden: (1, primero), (2, segundo)...",
        ejemplos=[
            ("x vale lista numerada", "x = list(enumerate(lista, 1))"),
            ("muestra frutas numeradas desde 0", "print(list(enumerate(frutas)))"),
        ],
    ),
    Entrada(
        python="list(zip(a, b))",
        formas=[
            "(empareja|emparejar|emparejame) {xs:lista}",
            "{a} (emparejado|emparejada|emparejados|emparejadas) con {b}",
            "{a} y {b} (emparejados|emparejadas|por parejas|en parejas)",
        ],
        codigo=_emparejado,
        precedencia=ADJETIVO,
        tipo="list",
        descripcion="Junta dos listas por parejas: el primero con el primero, el segundo con el segundo...",
        ejemplos=[
            ("muestra empareja lista y numeros", "print(list(zip(lista, numeros)))"),
            ("parejas vale frutas emparejadas con numeros", "parejas = list(zip(frutas, numeros))"),
        ],
    ),
    # --- Funciones sin nombre y aplicar a cada elemento ------------------------
    Entrada(
        python="lambda x: x * 2",
        formas=[
            "funcion <funciones_recibe> {ps:nombres} [y|que] (<funciones_devuelve>|:|->) {regla:texto}",
            "funcion {ps:nombres} (:|->) {regla:texto}",
            "funcion (que no recibe nada|sin datos|sin parametros|sin argumentos) [y|que] (<funciones_devuelve>|:) {regla:texto}",
        ],
        codigo=_funcion_sin_nombre,
        precedencia=0,
        tipo="func",
        descripcion="Una función pequeña sin nombre, que se escribe en una sola frase",
        nota="Se puede guardar en una variable («doble vale función de x: x por 2») y usarla luego como cualquier función.",
        ejemplos=[
            ("doble vale una función que recibe x y devuelve x por 2", "doble = lambda x: x * 2"),
            ("doble vale función de x: x por 2", "doble = lambda x: x * 2"),
            ("operacion vale función de a y b que devuelve a por b", "operacion = lambda a, b: a * b"),
        ],
    ),
    Entrada(
        python="[f(x) for x in lista]",
        formas=[
            "(aplica|aplicar|aplicale) [funcion] {f} a cada {var:nombre} (de|en) {xs}",
            "(aplica|aplicar|aplicale) [funcion] {f} a (todos|todas) [los elementos|los numeros|los valores|las palabras|los nombres] (de|en) {xs}",
            "(aplica|aplicar|aplicale) [funcion] {f} (a|sobre) {xs}",
            "{xs} (pasados|pasadas|pasado|pasada) por [funcion] {f}",
            "{f} (aplicado|aplicada) a cada {var:nombre} (de|en) {xs}",
        ],
        codigo=_aplicar,
        tipo="list",
        descripcion="Usa una función con cada elemento de una lista y da la lista de resultados",
        ejemplos=[
            ("muestra aplica doble a cada elemento de lista", "print([doble(elemento) for elemento in lista])"),
            ("dobles vale aplica doble a numeros", "dobles = [doble(numero) for numero in numeros]"),
            ("muestra aplica largo a cada palabra de palabras", "print([len(palabra) for palabra in palabras])"),
        ],
    ),
    # --- Otros -----------------------------------------------------------------
    Entrada(
        python="type(x)",
        formas=[
            "(tipo|el tipo|tipo de dato|que tipo es) [de] {x}",
            "(que es) {x}",
            "(de que tipo es|de que tipo son|que tipo de dato es|que clase de dato es) {x}",
        ],
        codigo="_es.tipo({x})",
        tipo="str",
        descripcion="De qué tipo es un valor (número, texto, lista...)",
        ejemplos=[("muestra el tipo de edad", "print(_es.tipo(edad))"), ("muestra de qué tipo es precio", "print(_es.tipo(precio))")],
    ),
    Entrada(
        python="list(x)",
        formas=["(lista de|convierte a lista|como lista) {x}", "{x} (como lista|en lista|convertido a lista)"],
        codigo="list({x})",
        tipo="list",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Convierte en lista (por ejemplo, las letras de un texto)",
        ejemplos=[("muestra nombre como lista", "print(list(nombre))")],
    ),
    Entrada(
        python="set(x)",
        formas=["{x} sin repetidos", "(sin repetidos|quitando repetidos|los distintos de|los diferentes de) {x}"],
        codigo="set({x})",
        tipo="set",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Los elementos sin repetir",
        ejemplos=[("muestra lista sin repetidos", "print(set(lista))")],
    ),
]
