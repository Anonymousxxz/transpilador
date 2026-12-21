"""Operadores: cuentas, comparaciones, «y», «o», «no», rangos («de 1 a 10»)..."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from ...normalizar import normalizar
from ..nodos import Nodo, literal
from . import COMPARACION, FUNCION, NO, O, POSTFIJO, POTENCIA, PRODUCTO, RANGO, SUMA, TERNARIO, UNARIO, Y, Entrada

CATEGORIA = "Cuentas y comparaciones"

Valores = Dict[str, Any]
NUMEROS = ("int", "float")
_NO_NUMERICOS = ("str", "list", "dict", "bool", "none", "set", "tuple", "range", "func", "clase", "modulo")


# ---------------------------------------------------------------------------
# Tipos de los resultados
# ---------------------------------------------------------------------------


def _tipo_suma(a: Nodo, b: Nodo) -> Optional[str]:
    if a.tipo == b.tipo and a.tipo in ("int", "float", "str", "list", "tuple"):
        return a.tipo
    if {a.tipo, b.tipo} == {"int", "float"}:
        return "float"
    return None


def _tipo_cuenta(a: Nodo, b: Nodo) -> Optional[str]:
    if a.tipo == b.tipo == "int":
        return "int"
    if a.tipo in NUMEROS and b.tipo in NUMEROS:
        return "float"
    return None


def _tipo_producto(a: Nodo, b: Nodo) -> Optional[str]:
    tipos = {a.tipo, b.tipo}
    if tipos in ({"str", "int"}, {"list", "int"}):
        return a.tipo if a.tipo != "int" else b.tipo
    return _tipo_cuenta(a, b)


def _tipo_division(a: Nodo, b: Nodo) -> Optional[str]:
    return "float" if a.tipo in NUMEROS and b.tipo in NUMEROS else None


def _sin_texto_suelto(*nodos: Nodo) -> bool:
    return not any(n.desconocido for n in nodos)


# ---------------------------------------------------------------------------
# Cuentas
# ---------------------------------------------------------------------------


def _operador(simbolo: str, calcular_tipo: Callable[[Nodo, Nodo], Optional[str]]):
    def codigo(v: Valores, p: Any) -> Nodo:
        a: Nodo = v["a"]
        b: Nodo = v["b"]
        nodo = p.nodo("%s %s %s" % (p.envolver(a), simbolo, p.envolver(b)), calcular_tipo(a, b), [a, b])
        if not _sin_texto_suelto(a, b):
            nodo = nodo.con(dudoso=True)
        return nodo

    return codigo


def _por_x(v: Valores, p: Any) -> Optional[Nodo]:
    """«3 x 4»: la «x» solo multiplica entre números escritos tal cual."""
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if not (a.es_literal and b.es_literal and a.tipo in NUMEROS and b.tipo in NUMEROS):
        return None
    return _operador("*", _tipo_cuenta)(v, p)


def _potencia_fija(exponente: int):
    def codigo(v: Valores, p: Any) -> Nodo:
        a: Nodo = v["a"]
        nodo = p.nodo("%s ** %d" % (p.envolver(a), exponente), a.tipo if a.tipo in NUMEROS else None, [a])
        return nodo.con(dudoso=True) if a.desconocido else nodo

    return codigo


def _multiplicar_por(factor: int):
    def codigo(v: Valores, p: Any) -> Nodo:
        x: Nodo = v["x"]
        nodo = p.nodo("%s * %d" % (p.envolver(x), factor), x.tipo if x.tipo in NUMEROS else None, [x])
        return nodo.con(dudoso=True) if x.desconocido else nodo

    return codigo


def _dividir_entre(divisor: int):
    def codigo(v: Valores, p: Any) -> Nodo:
        x: Nodo = v["x"]
        nodo = p.nodo("%s / %d" % (p.envolver(x), divisor), "float", [x])
        return nodo.con(dudoso=True) if x.desconocido else nodo

    return codigo


def _salvo_la_suya(palabra: str, codigo):
    """Deja paso a la función de la persona: si ha creado una que se llama «doble»,
    «el doble de 21» la usa en vez de multiplicar por 2."""

    def envuelto(v: Valores, p: Any) -> Optional[Nodo]:
        encontrado = p.sim.buscar(palabra)
        if encontrado is not None and encontrado[1] == "func":
            return None
        return codigo(v, p)

    return envuelto


def _resultado_de(v: Valores, p: Any) -> Optional[Nodo]:
    """«el resultado de 2 más 2»; con una función que no pide datos, lo que devuelve."""
    x: Nodo = v["x"]
    a, _ = p.actual
    if normalizar(p.texto_original(a, a + 2)).startswith("lo que") and (x.desconocido or x.es_literal):
        return None  # «lo que da pena»: eso no es ninguna cuenta
    return p.valor_de(x)


def _la_funcion(v: Valores, p: Any) -> Optional[Nodo]:
    """«la función saludar»: la función misma (no se llama)."""
    f: Nodo = v["f"]
    if f.tipo != "func" or not f.nombre_simple or f.codigo != f.nombre_simple:
        return None
    return p.nodo(f.codigo, "func", [f])


def _por_ciento(v: Valores, p: Any) -> Nodo:
    x: Nodo = v["x"]
    y: Nodo = v["y"]
    nodo = p.nodo("%s * %s / 100" % (p.envolver(x), p.envolver(y)), "float", [x, y])
    return nodo if _sin_texto_suelto(x, y) else nodo.con(dudoso=True)


def _negativo(v: Valores, p: Any) -> Nodo:
    x: Nodo = v["x"]
    if x.es_literal and x.tipo in NUMEROS:
        return literal(-x.valor)
    return p.nodo("-" + p.envolver(x), x.tipo if x.tipo in NUMEROS else None, [x], dudoso=x.desconocido)


# ---------------------------------------------------------------------------
# Comparaciones
# ---------------------------------------------------------------------------


def _comparar(operador: str):
    def codigo(v: Valores, p: Any) -> Nodo:
        return p.comparar(v["a"], operador, v["b"])

    return codigo


def _comparar_valor(operador: str, valor: str):
    """«x es positivo» → ``x > 0``."""

    def codigo(v: Valores, p: Any) -> Nodo:
        a: Nodo = v["a"]
        return p.nodo("%s %s %s" % (p.envolver(a), operador, valor), "bool", [a], sujeto=a, comparacion=operador)

    return codigo


def _par(resto: str):
    def codigo(v: Valores, p: Any) -> Nodo:
        a: Nodo = v["a"]
        return p.nodo("%s %% 2 %s" % (p.envolver(a), resto), "bool", [a], sujeto=a, comparacion="par")

    return codigo


def _multiplo(v: Valores, p: Any) -> Nodo:
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    return p.nodo("%s %% %s == 0" % (p.envolver(a), p.envolver(b)), "bool", [a, b], sujeto=a, comparacion="multiplo")


def _entre(v: Valores, p: Any) -> Nodo:
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    c: Nodo = v["c"]
    nodo = p.nodo(
        "%s <= %s <= %s" % (p.envolver(b), p.envolver(a), p.envolver(c)),
        "bool",
        [a, b, c],
        sujeto=a,
        comparacion="entre",
    )
    return nodo.con(dudoso=True) if a.desconocido else nodo


def _dentro(negado: bool, al_reves: bool = False):
    """«x está en lista» → ``x in lista``; «lista contiene x» → ``x in lista``."""

    def codigo(v: Valores, p: Any) -> Nodo:
        a: Nodo = v["a"]
        b: Nodo = v["b"]
        elemento, coleccion = (b, a) if al_reves else (a, b)
        operador = "not in" if negado else "in"
        palabra = p.palabra_en_lista(elemento, coleccion)
        if palabra is not None:  # «¿está leche en compra?»: se busca la palabra
            elemento = palabra
            a, b = (coleccion, elemento) if al_reves else (elemento, coleccion)
        nodo = p.nodo(
            "%s %s %s" % (p.envolver(elemento), operador, p.envolver(coleccion)),
            "bool",
            [a, b],
            sujeto=a,
            comparacion=operador,
        )
        return nodo.con(dudoso=True) if a.desconocido or coleccion.desconocido else nodo

    return codigo


def _hay_en(negado: bool):
    """«hay leche en compra» → ``'leche' in compra``; «no hay 3 en lista» → ``3 not in lista``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        a: Nodo = v["a"]
        b: Nodo = v["b"]
        if b.desconocido or b.dudoso or b.tipo not in ("list", "dict", "set", "tuple", "str", "range"):
            return None
        if a.desconocido or a.desconocidas:
            palabra = p.palabra_en_lista(a, b)
            if palabra is None:
                return None
            a = palabra
        operador = "not in" if negado else "in"
        return p.nodo("%s %s %s" % (p.envolver(a), operador, p.envolver(b)), "bool", [a, b], comparacion=operador)

    return codigo


def _hay_tantos(v: Valores, p: Any) -> Optional[Nodo]:
    """«hay 3 elementos en lista» → ``len(lista) == 3``."""
    n: Nodo = v["n"]
    x: Nodo = v["x"]
    if x.desconocido or x.dudoso or x.tipo not in ("list", "dict", "set", "tuple", "str", "range"):
        return None
    if n.desconocido or n.tipo not in (None, "int"):
        return None
    return p.nodo("len(%s) == %s" % (x.codigo, p.envolver(n)), "bool", [n, x], comparacion="==")


def _vacio(negado: bool):
    def codigo(v: Valores, p: Any) -> Nodo:
        a: Nodo = v["a"]
        texto = ("len(%s) > 0" if negado else "len(%s) == 0") % a.codigo
        if a.tipo not in ("list", "dict", "set", "tuple", "str", "range"):
            texto = ("bool(%s)" if negado else "not %s") % p.envolver(a)
        nodo = p.nodo(texto, "bool", [a], sujeto=a, comparacion="vacio")
        return nodo.con(dudoso=True) if a.desconocido else nodo

    return codigo


def _es_tipo(negado: bool):
    def codigo(v: Valores, p: Any) -> Nodo:
        a: Nodo = v["a"]
        texto = "isinstance(%s, %s)" % (a.codigo, v["t"])
        if v["t"] in ("int", "(int, float)"):
            # True y False no cuentan como números
            texto = "(%s and not isinstance(%s, bool))" % (texto, a.codigo)
        if negado:
            texto = "not %s" % texto
        return p.nodo(texto, "bool", [a], sujeto=a, comparacion="tipo")

    return codigo


# ---------------------------------------------------------------------------
# Lógica
# ---------------------------------------------------------------------------


def _literal_suelto(nodo: Nodo) -> bool:
    """Un número o texto fijo, que no tiene sentido en un «y» o un «o»."""
    return nodo.desconocido or (nodo.es_literal and nodo.tipo not in ("bool", "none"))


def _logico(operador: str):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        a: Nodo = v["a"]
        b: Nodo = v["b"]
        # «x es 1 o 2» → «x == 1 or x == 2»
        if (
            a.sujeto is not None
            and a.comparacion in ("==", "!=", "<", ">", "<=", ">=")
            and b.es_literal
            and not b.comparacion
            and b.tipo not in ("bool", "none")
        ):
            b = p.comparar(a.sujeto, a.comparacion, b)
        dudoso = _literal_suelto(a) or _literal_suelto(b)
        sujeto = a.sujeto if a.sujeto is not None and b.sujeto is not None and a.sujeto.codigo == b.sujeto.codigo else None
        comparacion = a.comparacion if sujeto is not None and a.comparacion == b.comparacion else ""
        tipo = "bool" if a.tipo == b.tipo == "bool" else None
        nodo = p.nodo(
            "%s %s %s" % (p.envolver(a), operador, p.envolver(b)),
            tipo,
            [a, b],
            sujeto=sujeto,
            comparacion=comparacion,
        )
        return nodo.con(dudoso=True) if dudoso else nodo

    return codigo


def _no(v: Valores, p: Any) -> Nodo:
    x: Nodo = v["x"]
    nodo = p.nodo("not %s" % p.envolver(x), "bool", [x])
    return nodo.con(dudoso=True) if _literal_suelto(x) else nodo


def _ni(v: Valores, p: Any) -> Nodo:
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    nodo = p.nodo("not %s and not %s" % (p.envolver(a), p.envolver(b)), "bool", [a, b])
    return nodo.con(dudoso=True) if _literal_suelto(a) or _literal_suelto(b) else nodo


def _ternario(v: Valores, p: Any) -> Nodo:
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    c: Nodo = v["c"]
    tipo = a.tipo if a.tipo == b.tipo else None
    return p.nodo("%s if %s else %s" % (p.envolver(a), p.envolver(c), p.envolver(b)), tipo, [a, b, c])


# ---------------------------------------------------------------------------
# Rangos
# ---------------------------------------------------------------------------


def _rango(v: Valores, p: Any) -> Optional[Nodo]:
    """«de 1 a 10» → ``range(1, 11)``: los dos extremos cuentan."""
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    paso: Optional[Nodo] = v.get("p")
    if "p2" in v and (paso is None or v["p2"].codigo != paso.codigo):
        return None
    hijos = [a, b] + ([paso] if paso is not None else [])
    for x in hijos:
        if x.desconocido or x.tipo in _NO_NUMERICOS or x.comparacion:
            return None
    ea, eb = p.entero(a), p.entero(b)
    ep = p.entero(paso)
    if paso is not None and ep is None:
        codigo = "_es.rango(%s, %s, %s)" % (a.codigo, b.codigo, paso.codigo)
    elif ea is not None and eb is not None:
        salto = abs(ep) if ep else 1
        if ea <= eb:
            codigo = "range(%d, %d%s)" % (ea, eb + 1, ", %d" % salto if salto != 1 else "")
        else:
            codigo = "range(%d, %d, %d)" % (ea, eb - 1, -salto)
    elif ea is not None and paso is None:
        codigo = "range(%d, %s)" % (ea, p.desplazar(b, 1))
    else:
        codigo = "_es.rango(%s, %s%s)" % (a.codigo, b.codigo, ", %s" % paso.codigo if paso is not None else "")
    return p.nodo(codigo, "range", hijos)


def _rango_n(v: Valores, p: Any) -> Optional[Nodo]:
    n: Nodo = v["n"]
    if n.tipo == "range":
        return n
    if n.desconocido or n.tipo in _NO_NUMERICOS:
        return None
    return p.nodo("range(%s)" % n.codigo, "range", [n])


# ---------------------------------------------------------------------------
# Colecciones escritas directamente
# ---------------------------------------------------------------------------


def _coleccion(abre: str, cierra: str, tipo: str, coma_si_uno: bool = False):
    def codigo(v: Valores, p: Any) -> Nodo:
        elementos = list(v["xs"])
        interior = ", ".join(x.codigo for x in elementos)
        if coma_si_uno and len(elementos) == 1:
            interior += ","
        return p.nodo(abre + interior + cierra, tipo, elementos)

    return codigo


def _diccionario_con(v: Valores, p: Any) -> Nodo:
    pares = v["ps"]
    hijos: List[Nodo] = []
    for clave, valor in pares:
        hijos.extend([clave, valor])
    texto = ", ".join("%s: %s" % (k.codigo, x.codigo) for k, x in pares)
    nodo = p.nodo("{%s}" % texto, "dict", hijos)
    # Las claves son palabras sueltas a propósito: no cuentan como desconocidas.
    desconocidas = tuple(w for valor in (x for _, x in pares) for w in valor.desconocidas)
    return nodo.con(desconocidas=desconocidas)


ENTRADAS: List[Entrada] = [
    # --- Valores fijos ---------------------------------------------------
    Entrada(
        python="True",
        formas=["(verdadero|cierto|verdad|true)"],
        codigo="True",
        tipo="bool",
        descripcion="Verdadero (sí)",
        ejemplos=[("activo vale verdadero", "activo = True")],
    ),
    Entrada(
        python="False",
        formas=["(falso|mentira|false)"],
        codigo="False",
        tipo="bool",
        descripcion="Falso (no)",
        ejemplos=[("activo vale falso", "activo = False")],
    ),
    Entrada(
        python="None",
        formas=["(nada|ninguno|ninguna|nulo|none)"],
        codigo="None",
        tipo="none",
        descripcion="Nada, ningún valor",
        ejemplos=[("resultado vale nada", "resultado = None")],
    ),
    Entrada(
        python="[]",
        formas=["lista vacia", "lista sin nada", "lista nueva"],
        codigo="[]",
        tipo="list",
        categoria="Listas y colecciones",
        descripcion="Una lista vacía",
        ejemplos=[("compra vale una lista vacía", "compra = []")],
    ),
    Entrada(
        python="{}",
        formas=["(diccionario|agenda|ficha|tabla) (vacio|vacia|nuevo|nueva|sin nada)"],
        codigo="{}",
        tipo="dict",
        categoria="Listas y colecciones",
        descripcion="Un diccionario vacío",
        ejemplos=[("agenda vale un diccionario vacío", "agenda = {}")],
    ),
    Entrada(
        python="set()",
        formas=["(conjunto|grupo) (vacio|nuevo|sin nada)"],
        codigo="set()",
        tipo="set",
        categoria="Listas y colecciones",
        descripcion="Un conjunto vacío",
        ejemplos=[("vistos vale un conjunto vacío", "vistos = set()")],
    ),
    Entrada(
        python="''",
        formas=["(texto|cadena) (vacio|vacia)", "nada de texto"],
        codigo="''",
        tipo="str",
        categoria="Texto",
        descripcion="Un texto vacío",
        ejemplos=[("frase vale un texto vacío", "frase = ''")],
    ),
    Entrada(
        python="()",
        formas=["tupla vacia"],
        codigo="()",
        tipo="tuple",
        categoria="Listas y colecciones",
        descripcion="Una tupla vacía",
        ejemplos=[],
    ),
    Entrada(
        python="[a, b, c]",
        formas=["lista con {xs:lista}", "(los elementos|los valores) {xs:lista}"],
        codigo=_coleccion("[", "]", "list"),
        tipo="list",
        categoria="Listas y colecciones",
        descripcion="Una lista con los elementos que se digan",
        ejemplos=[("numeros vale lista con 1, 2 y 3", "numeros = [1, 2, 3]")],
    ),
    Entrada(
        python="{clave: valor}",
        formas=["(diccionario|ficha|agenda|tabla) (con|de) {ps:pares}"],
        codigo=_diccionario_con,
        tipo="dict",
        categoria="Listas y colecciones",
        descripcion="Un diccionario (pares clave y valor)",
        ejemplos=[("ficha vale diccionario con nombre Ana y edad 20", "ficha = {'nombre': 'Ana', 'edad': 20}")],
    ),
    Entrada(
        python="{a, b, c}",
        formas=["(conjunto|grupo) (con|de) {xs:lista}"],
        codigo=_coleccion("{", "}", "set"),
        tipo="set",
        categoria="Listas y colecciones",
        descripcion="Un conjunto (sin repetidos)",
        ejemplos=[("letras vale conjunto con 'a', 'b' y 'c'", "letras = {'a', 'b', 'c'}")],
    ),
    Entrada(
        python="(a, b)",
        formas=["(tupla|pareja|par) (con|de) {xs:lista}"],
        codigo=_coleccion("(", ")", "tuple", coma_si_uno=True),
        tipo="tuple",
        categoria="Listas y colecciones",
        descripcion="Una tupla (lista que no se puede cambiar)",
        ejemplos=[("punto vale tupla con 3 y 4", "punto = (3, 4)")],
    ),
    # --- Cuentas ---------------------------------------------------------
    Entrada(
        python="+",
        formas=["{a} (mas|+|sumado a|sumandole|y sumale|junto con) {b}"],
        codigo=_operador("+", _tipo_suma),
        precedencia=SUMA,
        descripcion="Suma (o une textos y listas)",
        ejemplos=[("muestra 5 más 3", "print(5 + 3)"), ("x vale x + 1", "x = x + 1")],
    ),
    Entrada(
        python="-",
        formas=["{a} (menos|-|restandole|quitandole) {b}"],
        codigo=_operador("-", _tipo_cuenta),
        precedencia=SUMA,
        descripcion="Resta",
        ejemplos=[("muestra 10 menos 4", "print(10 - 4)")],
    ),
    Entrada(
        python="*",
        formas=["{a} (por|multiplicado por|*|veces) {b}"],
        codigo=_operador("*", _tipo_producto),
        precedencia=PRODUCTO,
        descripcion="Multiplica",
        ejemplos=[("muestra 7 por 6", "print(7 * 6)"), ("total vale precio por 2", "total = precio * 2")],
    ),
    Entrada(
        python="* (con x)",
        formas=["{a} x {b}"],
        codigo=_por_x,
        precedencia=PRODUCTO,
        descripcion="Multiplica (solo entre números: 3 x 4)",
        ejemplos=[("muestra 3 x 4", "print(3 * 4)")],
    ),
    Entrada(
        python="//",
        formas=[
            "{a} (division entera entre|division entera por|dividido entero entre|dividido entero por|//) {b}",
            "{a} (entre|dividido entre|dividido por) {b} sin decimales",
        ],
        codigo=_operador("//", _tipo_cuenta),
        precedencia=PRODUCTO,
        descripcion="División entera (sin decimales)",
        ejemplos=[("muestra 7 división entera entre 2", "print(7 // 2)")],
    ),
    Entrada(
        python="/",
        formas=["{a} (entre|dividido entre|dividido por|dividido|/) {b}"],
        codigo=_operador("/", _tipo_division),
        precedencia=PRODUCTO,
        descripcion="Divide",
        ejemplos=[("muestra 10 entre 4", "print(10 / 4)")],
    ),
    Entrada(
        python="%",
        formas=["{a} (modulo|mod|%) {b}"],
        codigo=_operador("%", _tipo_cuenta),
        precedencia=PRODUCTO,
        descripcion="Resto de una división",
        ejemplos=[("muestra 10 módulo 3", "print(10 % 3)")],
    ),
    Entrada(
        python="a % b",
        formas=["(resto|el resto) de [dividir] {a} (entre|por) {b}"],
        codigo=_operador("%", _tipo_cuenta),
        precedencia=PRODUCTO,
        descripcion="Resto de una división",
        ejemplos=[("muestra el resto de 10 entre 3", "print(10 % 3)")],
    ),
    Entrada(
        python="a // b",
        formas=["(cociente|el cociente) de [dividir] {a} (entre|por) {b}"],
        codigo=_operador("//", _tipo_cuenta),
        precedencia=PRODUCTO,
        descripcion="Cociente de una división (sin decimales)",
        ejemplos=[("muestra el cociente de 10 entre 3", "print(10 // 3)")],
    ),
    Entrada(
        python="**",
        formas=["{a} (elevado a|elevado al|a la potencia de|a la potencia|**|^) {b}"],
        codigo=_operador("**", _tipo_cuenta),
        precedencia=POTENCIA,
        derecha=True,
        descripcion="Potencia",
        ejemplos=[("muestra 2 elevado a 10", "print(2 ** 10)")],
    ),
    Entrada(
        python="x ** 2",
        formas=["{a} al cuadrado"],
        codigo=_potencia_fija(2),
        precedencia=POSTFIJO,
        descripcion="Al cuadrado",
        ejemplos=[("muestra 5 al cuadrado", "print(5 ** 2)")],
    ),
    Entrada(
        python="x ** 3",
        formas=["{a} al cubo"],
        codigo=_potencia_fija(3),
        precedencia=POSTFIJO,
        descripcion="Al cubo",
        ejemplos=[("muestra 2 al cubo", "print(2 ** 3)")],
    ),
    Entrada(
        python="x ** 2",
        formas=["(cuadrado|el cuadrado) de {a}"],
        codigo=_salvo_la_suya("cuadrado", _potencia_fija(2)),
        descripcion="El cuadrado de un número",
        ejemplos=[("muestra el cuadrado de 4", "print(4 ** 2)")],
    ),
    Entrada(
        python="x ** 3",
        formas=["(cubo|el cubo) de {a}"],
        codigo=_salvo_la_suya("cubo", _potencia_fija(3)),
        descripcion="El cubo de un número",
        ejemplos=[("muestra el cubo de 3", "print(3 ** 3)")],
    ),
    Entrada(
        python="x * 2",
        formas=["(doble|el doble) de {x}"],
        codigo=_salvo_la_suya("doble", _multiplicar_por(2)),
        descripcion="El doble",
        ejemplos=[("muestra el doble de 21", "print(21 * 2)")],
    ),
    Entrada(
        python="x * 3",
        formas=["(triple|el triple) de {x}"],
        codigo=_salvo_la_suya("triple", _multiplicar_por(3)),
        descripcion="El triple",
        ejemplos=[("muestra el triple de 5", "print(5 * 3)")],
    ),
    Entrada(
        python="x / 2",
        formas=["(mitad|la mitad) de {x}"],
        codigo=_salvo_la_suya("mitad", _dividir_entre(2)),
        descripcion="La mitad",
        ejemplos=[("muestra la mitad de 9", "print(9 / 2)")],
    ),
    Entrada(
        python="x / 3",
        formas=["(tercio|un tercio|tercera parte|la tercera parte) de {x}"],
        codigo=_dividir_entre(3),
        descripcion="La tercera parte",
        ejemplos=[],
    ),
    Entrada(
        python="x / 4",
        formas=["(un cuarto|cuarta parte|la cuarta parte) de {x}"],
        codigo=_dividir_entre(4),
        descripcion="La cuarta parte",
        ejemplos=[],
    ),
    Entrada(
        python="x * y / 100",
        formas=["{x} (por ciento|%) (de|del) {y}"],
        codigo=_por_ciento,
        precedencia=PRODUCTO,
        descripcion="Porcentaje",
        ejemplos=[("muestra 20 por ciento de 50", "print(20 * 50 / 100)")],
    ),
    Entrada(
        python="-x",
        formas=["menos {x}", "negativo de {x}"],
        codigo=_negativo,
        precedencia=UNARIO,
        descripcion="El número en negativo",
        ejemplos=[("x vale menos 5", "x = -5")],
    ),
    # --- Comparaciones ---------------------------------------------------
    Entrada(
        python="==",
        formas=["{a} <igual> {b}"],
        codigo=_comparar("=="),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Es igual a",
        ejemplos=[("si x igual a 5", "if x == 5:\n    pass")],
    ),
    Entrada(
        python="!=",
        formas=["{a} <distinto> {b}"],
        codigo=_comparar("!="),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Es distinto de",
        ejemplos=[("si nombre distinto de Ana", "if nombre != 'Ana':\n    pass")],
    ),
    Entrada(
        python=">=",
        formas=["{a} <mayor_igual> {b}"],
        codigo=_comparar(">="),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Es mayor o igual que",
        ejemplos=[("si edad mayor o igual que 18", "if edad >= 18:\n    pass")],
    ),
    Entrada(
        python="<=",
        formas=["{a} <menor_igual> {b}"],
        codigo=_comparar("<="),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Es menor o igual que",
        ejemplos=[("si edad como mucho 12", "if edad <= 12:\n    pass")],
    ),
    Entrada(
        python=">",
        formas=["{a} <mayor> {b}"],
        codigo=_comparar(">"),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Es mayor que",
        ejemplos=[("si edad mayor que 18", "if edad > 18:\n    pass")],
    ),
    Entrada(
        python="<",
        formas=["{a} <menor> {b}"],
        codigo=_comparar("<"),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Es menor que",
        ejemplos=[("mientras x menor que 10", "while x < 10:\n    pass")],
    ),
    Entrada(
        python="isinstance",
        formas=["{a} (es|sea|son|sean) [un|una|de tipo|del tipo] {t:tipo}"],
        codigo=_es_tipo(False),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Comprueba de qué tipo es un valor (número, texto, lista...)",
        ejemplos=[("si x es un número", "if isinstance(x, (int, float)) and not isinstance(x, bool):\n    pass")],
    ),
    Entrada(
        python="not isinstance",
        formas=["{a} no (es|sea|son|sean) [un|una|de tipo|del tipo] {t:tipo}"],
        codigo=_es_tipo(True),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Comprueba que un valor no es de un tipo",
        ejemplos=[],
    ),
    Entrada(
        python="== (con «es»)",
        formas=["{a} (es|son|vale|valen|sea|sean|valga|valgan|=) {b}"],
        codigo=_comparar("=="),
        precedencia=COMPARACION,
        tipo="bool",
        contexto="condicion",
        descripcion="En una condición, «es» compara: «si x es 5»",
        ejemplos=[("si x es 5", "if x == 5:\n    pass"), ("mientras respuesta sea si", "while respuesta == 'si':\n    pass")],
    ),
    Entrada(
        python="!= (con «no es»)",
        formas=["{a} no (es|son|vale|valen|sea|sean|valga|valgan) {b}"],
        codigo=_comparar("!="),
        precedencia=COMPARACION,
        tipo="bool",
        contexto="condicion",
        descripcion="En una condición, «no es» compara: «si x no es 5»",
        ejemplos=[("si x no es 5", "if x != 5:\n    pass")],
    ),
    Entrada(
        python="a <= x <= b",
        formas=["{a} (esta|estan|este|esten) (entre|comprendido entre|comprendida entre) {b} y {c}"],
        codigo=_entre,
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Está entre dos valores (incluidos)",
        ejemplos=[("si edad está entre 13 y 19", "if 13 <= edad <= 19:\n    pass")],
    ),
    Entrada(
        python="a <= x <= b (con «entre»)",
        formas=["{a} entre {b} y {c}"],
        codigo=_entre,
        precedencia=COMPARACION,
        tipo="bool",
        contexto="condicion",
        descripcion="En una condición: «si x entre 1 y 10»",
        ejemplos=[],
    ),
    Entrada(
        python="x % 2 == 0",
        formas=["{a} [es|sea|son|sean] (par|pares)"],
        codigo=_par("== 0"),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Es par",
        ejemplos=[("si n es par", "if n % 2 == 0:\n    pass")],
    ),
    Entrada(
        python="x % 2 != 0",
        formas=["{a} [es|sea|son|sean] (impar|impares)"],
        codigo=_par("!= 0"),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Es impar",
        ejemplos=[("si n es impar", "if n % 2 != 0:\n    pass")],
    ),
    Entrada(
        python="x > 0",
        formas=["{a} (es|sea|son|sean) (positivo|positiva|positivos|positivas)"],
        codigo=_comparar_valor(">", "0"),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Es positivo",
        ejemplos=[("si x es positivo", "if x > 0:\n    pass")],
    ),
    Entrada(
        python="x < 0",
        formas=["{a} (es|sea|son|sean) (negativo|negativa|negativos|negativas)"],
        codigo=_comparar_valor("<", "0"),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Es negativo",
        ejemplos=[("si x es negativo", "if x < 0:\n    pass")],
    ),
    Entrada(
        python="x % n == 0",
        formas=[
            "{a} (es|sea) (multiplo|multipla) de {b}",
            "{a} (es|sea) divisible (por|entre) {b}",
            "{a} se puede dividir (por|entre) {b}",
        ],
        codigo=_multiplo,
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Es múltiplo de otro número",
        ejemplos=[("si n es múltiplo de 3", "if n % 3 == 0:\n    pass")],
    ),
    Entrada(
        python="not in",
        formas=[
            "{a} no (esta en|estan en|esta dentro de|estan dentro de|aparece en|pertenece a|existe en|se encuentra en|esta entre|in) {b}",
        ],
        codigo=_dentro(True),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="No está dentro de una lista o un texto",
        ejemplos=[("si nombre no está en lista", "if nombre not in lista:\n    pass")],
    ),
    Entrada(
        python="in",
        formas=[
            "{a} (esta en|estan en|esta dentro de|estan dentro de|aparece en|aparecen en|pertenece a|existe en|se encuentra en|forma parte de|in) {b}",
        ],
        codigo=_dentro(False),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Está dentro de una lista, un texto o un diccionario",
        ejemplos=[("si 3 está en numeros", "if 3 in numeros:\n    pass")],
    ),
    Entrada(
        python="in (con «en»)",
        formas=["{a} en {b}"],
        codigo=_dentro(False),
        precedencia=COMPARACION,
        tipo="bool",
        contexto="condicion",
        descripcion="En una condición: «si x en lista»",
        ejemplos=[],
    ),
    Entrada(
        python="not in (contiene)",
        formas=["{a} no (contiene|incluye|tiene|lleva) {b}"],
        codigo=_dentro(True, al_reves=True),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="No contiene algo",
        ejemplos=[("si texto no contiene 'a'", "if 'a' not in texto:\n    pass")],
    ),
    Entrada(
        python="in (contiene)",
        formas=["{a} (contiene|incluye) {b}"],
        codigo=_dentro(False, al_reves=True),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Contiene algo",
        ejemplos=[("si lista contiene 5", "if 5 in lista:\n    pass")],
    ),
    Entrada(
        python="in (tiene)",
        formas=["{a} (tiene|lleva|tienen|llevan) {b}"],
        codigo=_dentro(False, al_reves=True),
        precedencia=COMPARACION,
        tipo="bool",
        contexto="condicion",
        descripcion="En una condición: «si texto tiene 'a'»",
        ejemplos=[],
    ),
    Entrada(
        python="in (hay)",
        formas=["(hay|existe|queda|quedan) {a} (en|dentro de) {b}"],
        codigo=_hay_en(False),
        tipo="bool",
        contexto="condicion",
        descripcion="Al preguntar o en una condición: si hay eso dentro de una lista o de un texto",
        nota="La lista tiene que existir ya. Una palabra suelta se busca tal cual: «¿hay leche en compra?».",
        ejemplos=[("si hay 3 en [1, 2, 3]", "if 3 in [1, 2, 3]:\n    pass")],
    ),
    Entrada(
        python="not in (no hay)",
        formas=["no (hay|existe|queda|quedan) {a} (en|dentro de) {b}"],
        codigo=_hay_en(True),
        tipo="bool",
        contexto="condicion",
        descripcion="Al preguntar o en una condición: si no hay eso dentro de una lista o de un texto",
        ejemplos=[("si no hay 7 en [1, 2, 3]", "if 7 not in [1, 2, 3]:\n    pass")],
    ),
    Entrada(
        python="len(x) == n",
        formas=[
            "hay {n} (elementos|elemento|cosas|cosa|valores|valor|datos|dato|numeros|numero) (en|dentro de) {x}",
        ],
        codigo=_hay_tantos,
        tipo="bool",
        contexto="condicion",
        descripcion="Al preguntar o en una condición: si en la lista hay justo esa cantidad de cosas",
        ejemplos=[("si hay 3 elementos en [1, 2, 3]", "if len([1, 2, 3]) == 3:\n    pass")],
    ),
    Entrada(
        python="len(x) > 0",
        formas=[
            "{a} no (esta|estan|es) (vacio|vacia|vacios|vacias)",
            "{a} tiene (algo|elementos|datos|cosas)",
            "(hay|queda|quedan) (algo|elementos|datos|cosas|alguna cosa|algun elemento) (en|dentro de) {a}",
        ],
        codigo=_vacio(True),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="No está vacío (tiene algo)",
        ejemplos=[("si lista no está vacía", "if len(lista) > 0:\n    pass")],
    ),
    Entrada(
        python="len(x) == 0",
        formas=[
            "{a} (esta|estan|es|son) (vacio|vacia|vacios|vacias)",
            "{a} no tiene (nada|elementos|datos)",
            "no (hay|queda|quedan) (nada|elementos|datos|cosas|ninguna cosa|ningun elemento) (en|dentro de) {a}",
        ],
        codigo=_vacio(False),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Está vacío",
        ejemplos=[("si lista está vacía", "if len(lista) == 0:\n    pass")],
    ),
    # --- Lógica ----------------------------------------------------------
    Entrada(
        python="and",
        formas=["{a} (y|e|and|y ademas|y tambien) {b}"],
        codigo=_logico("and"),
        precedencia=Y,
        encadena=True,
        descripcion="Las dos cosas a la vez",
        nota="Se puede ahorrar el sujeto: «x mayor que 1 y menor que 10».",
        ejemplos=[
            ("si x mayor que 1 y menor que 10", "if x > 1 and x < 10:\n    pass"),
            ("si edad mayor que 12 y edad menor que 20", "if edad > 12 and edad < 20:\n    pass"),
        ],
    ),
    Entrada(
        python="or",
        formas=["{a} (o|u|or|o bien) {b}"],
        codigo=_logico("or"),
        precedencia=O,
        encadena=True,
        descripcion="Una cosa o la otra (o las dos)",
        ejemplos=[("si x es 1 o 2", "if x == 1 or x == 2:\n    pass")],
    ),
    Entrada(
        python="not",
        formas=["(no|not|no es cierto que|es falso que) {x}"],
        codigo=_no,
        precedencia=NO,
        descripcion="Lo contrario",
        ejemplos=[("si no terminado", "if not terminado:\n    pass")],
    ),
    Entrada(
        python="not a and not b",
        formas=["ni {a} ni {b}"],
        codigo=_ni,
        precedencia=Y,
        descripcion="Ninguna de las dos cosas",
        ejemplos=[],
    ),
    Entrada(
        python="a if c else b",
        formas=["{a} si {c:cond} <sino> {b}"],
        codigo=_ternario,
        precedencia=TERNARIO,
        descripcion="Un valor u otro según una condición",
        ejemplos=[("tipo vale adulto si edad mayor que 17 si no niño", "tipo = 'adulto' if edad > 17 else 'niño'")],
    ),
    Entrada(
        python="a if c else b",
        formas=["si {c:cond} (entonces|,|:) {a:valor} <sino> [,] {b:valor}"],
        codigo=_ternario,
        precedencia=TERNARIO,
        descripcion="Un valor u otro según una condición",
        ejemplos=[],
    ),
    Entrada(
        python="(cuenta)",
        formas=[
            "(cuanto es|cuanto son|cuanto vale|cuanto da|cuanto hace|el resultado de|resultado de) {x:expr}",
            "(cual es|cuales son|cual seria|cuanto seria|cuanto serian|cuanto hacen|cuanto dan|cuanto valen|a cuanto equivale|a cuanto equivalen) {x:expr}",
            "(lo que devuelve|lo que da|lo que responde) {x:expr}",
        ],
        codigo=_resultado_de,
        precedencia=TERNARIO,
        descripcion="El resultado de una cuenta (o lo que devuelve una función)",
        ejemplos=[("muestra cuánto es 2 más 2", "print(2 + 2)")],
    ),
    Entrada(
        python="f (la función, sin llamarla)",
        formas=["(la funcion|la propia funcion) {f:expr}"],
        codigo=_la_funcion,
        precedencia=FUNCION,
        descripcion="La función misma, sin ponerla en marcha (para guardarla o pasársela a otra)",
        ejemplos=[("función saludar: muestra hola\nf vale la función saludar", "def saludar():\n    print('hola')\nf = saludar")],
    ),
    # --- Rangos ----------------------------------------------------------
    Entrada(
        python="range(a, b + 1, paso)",
        formas=[
            "(de|desde) {a} (a|hasta) {b} de {p} en {p2}",
            "(de|desde) {a} (a|hasta) {b} (con paso|con saltos de|saltando de|saltando|en pasos de|de paso) {p}",
        ],
        codigo=_rango,
        precedencia=RANGO,
        tipo="range",
        descripcion="Números de uno a otro, contando de tanto en tanto",
        ejemplos=[("para cada n de 0 a 10 de 2 en 2", "for n in range(0, 11, 2):\n    pass")],
    ),
    Entrada(
        python="range(a, b + 1)",
        formas=[
            "(de|desde) {a} (a|hasta) {b}",
            "(numeros|los numeros|valores) (de|desde|entre) {a} (a|hasta|y) {b}",
            "(rango|el rango|intervalo) (de|desde|entre) {a} (a|hasta|y) {b}",
            "(rango|el rango|intervalo) {a} (a|hasta|al) {b}",
            "entre {a} y {b}",
        ],
        codigo=_rango,
        precedencia=RANGO,
        tipo="range",
        descripcion="Los números de uno a otro, los dos incluidos",
        nota="«de 1 a 10» cuenta el 1 y el 10. Si el primero es mayor, cuenta hacia atrás.",
        ejemplos=[
            ("para cada n de 1 a 5", "for n in range(1, 6):\n    pass"),
            ("para cada n de 5 a 1", "for n in range(5, 0, -1):\n    pass"),
            ("para cada n entre 1 y 3", "for n in range(1, 4):\n    pass"),
            ("para cada i en rango 1 a 3", "for i in range(1, 4):\n    pass"),
            ("numero vale 5\npara cada n de 1 a numero", "numero = 5\nfor n in range(1, numero + 1):\n    pass"),
        ],
    ),
    Entrada(
        python="range(a, b + 1)",
        formas=["{a} (a|hasta) {b}"],
        codigo=_rango,
        precedencia=RANGO,
        tipo="range",
        descripcion="Del primero al último (incluidos)",
        ejemplos=[("muestra 1 a 3", "print(range(1, 4))")],
    ),
    Entrada(
        python="range(n)",
        formas=["(rango|el rango) [de] {n}"],
        codigo=_rango_n,
        tipo="range",
        descripcion="Los números desde 0 hasta n (sin contar n), como en Python",
        ejemplos=[("muestra rango 3", "print(range(3))")],
    ),
]
