"""Funciones de Python: largo, suma, máximo, redondear, convertir..."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..nodos import Nodo
from . import ADJETIVO, POSTFIJO, Entrada

CATEGORIA = "Funciones"

Valores = Dict[str, Any]
NUMEROS = ("int", "float")


def _llamar(funcion: str, tipo: Optional[str] = None):
    """Plantilla ``f(x)`` que marca como dudoso pasarle un texto suelto."""

    def codigo(v: Valores, p: Any) -> Nodo:
        x: Nodo = v["x"]
        return p.nodo("%s(%s)" % (funcion, x.codigo), tipo, [x])

    return codigo


def _maximo_minimo(funcion: str):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        elementos = list(v["xs"])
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


def _suma(v: Valores, p: Any) -> Optional[Nodo]:
    elementos = list(v["xs"])
    if len(elementos) == 1:
        if elementos[0].tipo in NUMEROS + ("bool", "none", "str") or elementos[0].desconocido:
            return None
        return p.nodo("sum(%s)" % elementos[0].codigo, None, elementos)
    return p.nodo(" + ".join(p.envolver(e) for e in elementos), None, elementos)


def _media(v: Valores, p: Any) -> Nodo:
    x: Nodo = v["x"]
    return p.nodo("sum(%s) / len(%s)" % (x.codigo, x.codigo), "float", [x])


def _redondear(v: Valores, p: Any) -> Nodo:
    x: Nodo = v["x"]
    n = v.get("n")
    if n is None:
        return p.nodo("round(%s)" % x.codigo, "int", [x])
    return p.nodo("round(%s, %s)" % (x.codigo, n.codigo), "float", [x, n])


def _ordenado(al_reves: bool):
    def codigo(v: Valores, p: Any) -> Nodo:
        x: Nodo = v["x"]
        extra = ", reverse=True" if al_reves else ""
        return p.nodo("sorted(%s%s)" % (x.codigo, extra), "list", [x])

    return codigo


def _invertido(v: Valores, p: Any) -> Nodo:
    x: Nodo = v["x"]
    if x.tipo in ("str", "tuple"):
        return p.nodo("%s[::-1]" % p.envolver(x), x.tipo, [x])
    if x.tipo == "list":
        return p.nodo("%s[::-1]" % p.envolver(x), "list", [x])
    return p.nodo("_es.invertir(%s)" % x.codigo, None, [x])


def _como_numero(v: Valores, p: Any) -> Nodo:
    x: Nodo = v["x"]
    if x.tipo in NUMEROS:
        return x
    return p.nodo("_es.numero(%s)" % x.codigo, None, [x])


ENTRADAS: List[Entrada] = [
    Entrada(
        python="len(x)",
        formas=[
            "(largo|longitud|tamaño|medida|cantidad de elementos|numero de elementos|cantidad de letras|numero de letras) [de] {x}",
            "(cuantos elementos tiene|cuantas letras tiene|cuantos hay en|cuantas cosas tiene|cuantos tiene) {x}",
        ],
        codigo="len({x})",
        tipo="int",
        descripcion="Cuántos elementos tiene una lista, o cuántas letras un texto",
        ejemplos=[("muestra largo de lista", "print(len(lista))"), ("n vale cuántas letras tiene nombre", "n = len(nombre)")],
    ),
    Entrada(
        python="sum(x)",
        formas=["(suma|la suma|suma total) de {xs:lista}", "(suma|sumar) todos los de {xs:lista}"],
        codigo=_suma,
        descripcion="Suma todos los números de una lista (o los que se digan)",
        ejemplos=[("muestra la suma de numeros", "print(sum(numeros))"), ("muestra la suma de 1, 2 y 3", "print(1 + 2 + 3)")],
    ),
    Entrada(
        python="max(x)",
        formas=["(maximo|el maximo|mayor|el mayor|la mayor|valor maximo|el valor maximo) (de|entre) {xs:lista}"],
        codigo=_maximo_minimo("max"),
        descripcion="El más grande",
        ejemplos=[("muestra el máximo de numeros", "print(max(numeros))"), ("muestra el mayor de a y b", "print(max(a, b))")],
    ),
    Entrada(
        python="min(x)",
        formas=["(minimo|el minimo|menor|el menor|la menor|valor minimo|el valor minimo) (de|entre) {xs:lista}"],
        codigo=_maximo_minimo("min"),
        descripcion="El más pequeño",
        ejemplos=[("muestra el mínimo de numeros", "print(min(numeros))")],
    ),
    Entrada(
        python="sum(x) / len(x)",
        formas=["(media|la media|promedio|el promedio|media de los numeros) de {x}"],
        codigo=_media,
        tipo="float",
        descripcion="La media (el promedio) de una lista de números",
        ejemplos=[("muestra la media de numeros", "print(sum(numeros) / len(numeros))")],
    ),
    Entrada(
        python="abs(x)",
        formas=["(valor absoluto|absoluto) de {x}", "{x} sin signo"],
        codigo="abs({x})",
        descripcion="El número sin signo (sin el menos)",
        ejemplos=[("muestra el valor absoluto de -5", "print(abs(-5))")],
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
        ejemplos=[("muestra redondea 3,14159 a 2 decimales", "print(round(3.14159, 2))"), ("muestra 2,6 redondeado", "print(round(2.6))")],
    ),
    Entrada(
        python="int(x)",
        formas=["(parte entera de|entero de|numero entero de|quita los decimales a|sin decimales) {x}", "{x} (como entero|en entero|sin decimales)"],
        codigo="int({x})",
        tipo="int",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Convierte en número entero (quitando los decimales)",
        ejemplos=[("muestra entero de 7,9", "print(int(7.9))")],
    ),
    Entrada(
        python="float(x)",
        formas=["{x} (como decimal|en decimal|con decimales)", "(decimal de|numero decimal de) {x}"],
        codigo="float({x})",
        tipo="float",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Convierte en número decimal",
        ejemplos=[("muestra 5 como decimal", "print(float(5))")],
    ),
    Entrada(
        python="número desde un texto",
        formas=["{x} (como numero|en numero|convertido a numero|a numero)", "(convierte|pasa|convertir) {x} a numero"],
        codigo=_como_numero,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Convierte un texto en número («7» → 7, «3,5» → 3,5)",
        ejemplos=[("n vale respuesta como número", "n = _es.numero(respuesta)")],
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
    Entrada(
        python="sorted(x)",
        formas=[
            "{x} (ordenado|ordenada|ordenados|ordenadas) [de menor a mayor|alfabeticamente|por orden]",
            "{x} de menor a mayor",
            "(ordenado|ordenada|version ordenada de|la version ordenada de) {x}",
        ],
        codigo=_ordenado(False),
        tipo="list",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Una copia ordenada (de menor a mayor, o por orden alfabético)",
        ejemplos=[("muestra numeros ordenados", "print(sorted(numeros))")],
    ),
    Entrada(
        python="sorted(x, reverse=True)",
        formas=[
            "{x} (ordenado|ordenada|ordenados|ordenadas) (de mayor a menor|al reves|del reves|al contrario)",
            "{x} de mayor a menor",
        ],
        codigo=_ordenado(True),
        tipo="list",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Una copia ordenada de mayor a menor",
        ejemplos=[("muestra numeros de mayor a menor", "print(sorted(numeros, reverse=True))")],
    ),
    Entrada(
        python="x[::-1]",
        formas=["{x} (al reves|del reves|invertido|invertida|invertidos|al contrario|dado la vuelta)"],
        codigo=_invertido,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Del último al primero (también letras de un texto)",
        ejemplos=[("muestra nombre al revés", "print(nombre[::-1])")],
    ),
    Entrada(
        python="type(x)",
        formas=["(tipo|el tipo|tipo de dato|que tipo es) [de] {x}", "(que es) {x}"],
        codigo="_es.tipo({x})",
        tipo="str",
        descripcion="De qué tipo es un valor (número, texto, lista...)",
        ejemplos=[("muestra el tipo de edad", "print(_es.tipo(edad))")],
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
