"""Listas hechas con una regla: «los pares de lista», «el doble de cada número de
numeros», «las palabras de palabras que empiezan por h», «si algún número de
numeros es mayor que 5», «cuántos de lista son mayores que 1»...

(En Python: listas y diccionarios por comprensión, y ``any``, ``all`` y ``sum``
con una condición.) También las órdenes que cambian una lista en su sitio con
una regla: «quita los negativos de lista», «deja en lista solo los pares»,
«multiplica cada elemento de lista por 2» (``lista[:] = [...]``).

Cómo se leen: la regla («mayores que 1 y menores que 5», «por 2») va en un hueco
de texto cuyo nombre empieza por ``regla``. El analizador prueba a cortarlo en
todos los sitios (primero lo más largo) y aquí se vuelve a leer en un analizador
aparte que ya conoce la variable de la lista, usándola como sujeto:
«mayores que 1» → ``numero > 1``. Si la regla no se entiende, la entrada no vale
y la frase se lee de otra manera.
"""

from __future__ import annotations

import ast
import itertools
import re
import weakref
from typing import Any, Dict, List, Optional, Tuple

from ...normalizar import normalizar
from ..errores import ErrorEspanol
from ..formas import RELLENO, definir_macros_py
from ..lexico import NUMERO, PALABRA, SIMBOLO, ErrorLexico, tokenizar
from ..nodos import Destino, Nodo, Resultado, literal, nombre
from ..simbolos import tipo_de_valor
from . import POSTFIJO, Entrada

CATEGORIA = "Listas con una regla"

Valores = Dict[str, Any]

definir_macros_py(
    {
        # «el doble de cada número de numeros» (sin artículo delante)
        "comprensiones_cambio": [
            "doble", "triple", "cuadruple", "mitad", "cuadrado", "cubo", "largo", "longitud", "tamaño",
            "raiz cuadrada", "valor absoluto", "primera letra", "ultima letra", "inicial",
            "numero de letras", "cantidad de letras",
        ],
        # «los cuadrados de lista» (lo mismo que _PLURALES)
        "comprensiones_plural": [
            "cuadrados", "cubos", "dobles", "triples", "cuadruples", "mitades", "longitudes", "largos", "tamaños",
            "raices cuadradas", "raices", "valores absolutos", "primeras letras", "ultimas letras",
        ],
        # «algún número de numeros...»
        "comprensiones_alguno": ["algun", "alguno", "alguna"],
        # «ningún número de numeros...»
        "comprensiones_ninguno": ["ningun", "ninguno", "ninguna"],
        "comprensiones_de": ["de", "del", "en"],
    }
)

# ---------------------------------------------------------------------------
# Piezas comunes
# ---------------------------------------------------------------------------

#: Memoria por analizador (analizadores auxiliares y reglas ya leídas).
_MEMORIA: "weakref.WeakKeyDictionary[Any, Dict[Any, Any]]" = weakref.WeakKeyDictionary()

#: Tipos que se pueden recorrer elemento a elemento.
_COLECCIONES = ("list", "tuple", "set", "range")

#: Palabras que son una regla, no el nombre de las cosas («los pares de lista»).
_ADJETIVOS = frozenset(
    """par pares impar impares positivo positiva positivos positivas negativo negativa negativos negativas
    mayor mayores menor menores igual iguales distinto distinta distintos distintas diferente diferentes
    primo prima primos primas vacio vacia vacios vacias vocal vocales consonante consonantes mayuscula
    mayusculas minuscula minusculas multiplo multiplos divisible divisibles cuadrados dobles mitades
    primeros primeras ultimos ultimas repetidos repetidas""".split()
)

#: Lo que se puede hacer con cada elemento, en plural («los cuadrados de lista»).
_PLURALES = {
    "cuadrados": "cuadrado",
    "cubos": "cubo",
    "dobles": "doble",
    "triples": "triple",
    "cuadruples": "cuadruple",
    "mitades": "mitad",
    "longitudes": "longitud",
    "largos": "largo",
    "tamanos": "tamaño",
    "raices": "raiz cuadrada",
    "raices cuadradas": "raiz cuadrada",
    "valores absolutos": "valor absoluto",
    "primeras letras": "primera letra",
    "ultimas letras": "ultima letra",
}

#: Variable auxiliar para leer una regla sin verbo («positivos» → «… son positivos»).
_MARCA = "sujeto_de_la_regla"

_VOCALES = "aeiouáéíóú"


def _memoria(p: Any) -> Dict[Any, Any]:
    memoria = _MEMORIA.get(p)
    if memoria is None:
        memoria = {}
        _MEMORIA[p] = memoria
    return memoria


def _clave(p: Any, i: int) -> Optional[str]:
    if 0 <= i < p.n and p.t[i].tipo in (PALABRA, SIMBOLO):
        return p.t[i].clave
    return None


def _analizador(p: Any, variable: str, tipo: Optional[str], condicion: bool) -> Any:
    """Un analizador de la misma frase que ya conoce la variable de la regla.

    Dentro, «cada número» es esa variable (como dentro de un bucle).
    """
    memoria = _memoria(p)
    clave = ("analizador", variable, tipo, condicion)
    sub = memoria.get(clave)
    if sub is None:
        sim = p.sim.copia()
        sim.del_modulo = dict(sim.del_modulo)  # que una lectura descartada no deje rastro
        sim.definir(variable, tipo)
        sim.bucles = sim.bucles + [variable]
        sub = type(p)(p.dic, sim, p.linea, p.t)
        sub.condicion = condicion
        memoria[clave] = sub
    return sub


def _analizador_de_texto(p: Any, texto: str, variables: Tuple[Tuple[str, Optional[str]], ...], condicion: bool) -> Any:
    """Un analizador para una frase escrita aquí («cuadrado de numero»)."""
    memoria = _memoria(p)
    clave = ("texto", texto, variables, condicion)
    if clave not in memoria:
        sub = None
        try:
            tokens = tokenizar(texto)
            sim = p.sim.copia()
            sim.del_modulo = dict(sim.del_modulo)
            for real, tipo in variables:
                sim.definir(real, tipo)
            sub = type(p)(p.dic, sim, texto, tokens)
            sub.condicion = condicion
        except (ErrorLexico, ErrorEspanol):
            sub = None
        memoria[clave] = sub
    return memoria[clave]


def _singular(palabra: str) -> str:
    """«numeros» → «numero», «colores» → «color», «frases» → «frase», «luces» → «luz»."""
    if len(palabra) > 4 and palabra.endswith("ces"):
        return palabra[:-3] + "z"
    if len(palabra) > 4 and palabra.endswith("es"):
        raiz = palabra[:-2]
        if raiz[-1] in _VOCALES:
            return palabra[:-1]
        if raiz[-1] == "s":
            return raiz + "e" if raiz[-2] in "aá" else raiz
        if raiz[-1] in "lnrdjy" and raiz[-2] in _VOCALES:
            return raiz
        return raiz + "e"
    if len(palabra) > 3 and palabra.endswith("s"):
        return palabra[:-1]
    return palabra


def _variable_para(p: Any, palabra: Optional[str], lista: Nodo) -> str:
    """Nombre de la variable de la regla.

    La palabra que dijo la persona («cada número» → ``numero``; «los elementos» →
    ``elemento``) o el singular del nombre de la lista («numeros» → ``numero``).
    """
    candidato: Optional[str] = None
    if palabra and normalizar(palabra) not in ("uno", "una", "unos", "unas"):
        candidato = _singular(palabra)
    elif lista.nombre_simple and _singular(lista.nombre_simple) != lista.nombre_simple:
        candidato = _singular(lista.nombre_simple)
    elif lista.tipo in ("range", "int"):
        candidato = "numero"
    elif lista.tipo == "str":
        candidato = "letra"
    variable = p.sim.nombre_nuevo(candidato) if candidato else "elemento"
    if not variable.isidentifier() or variable == lista.nombre_simple:
        variable = "elemento" if lista.nombre_simple != "elemento" else "x"
    if p.sim.buscar(variable) is None:
        return variable
    # Ya hay algo que se llama así («numero vale 3»): otro nombre, para no taparlo.
    raiz = variable.rstrip("_")
    for k in range(2, 100):
        otro = "%s%d" % (raiz, k)
        if p.sim.buscar(otro) is None:
            return otro
    return variable


def _tipo_elemento(p: Any, lista: Nodo) -> Optional[str]:
    if lista.tipo in ("range", "int"):
        return "int"
    if lista.tipo == "str":
        return "str"
    if lista.nombre_simple:
        valor = p.sim.ns.get(lista.nombre_simple)
        if isinstance(valor, (list, tuple, set, frozenset)) and valor:
            tipos = {tipo_de_valor(x) for x in itertools.islice(valor, 50)}
            if len(tipos) == 1:
                return tipos.pop()
    return None


def _es_coleccion(n: Any, textos: bool = False) -> bool:
    """True si ``n`` es algo que se puede recorrer: una lista, un rango...

    De una variable sin tipo conocido, solo si su nombre está en plural.
    """
    if not isinstance(n, Nodo) or n.desconocido or n.dudoso:
        return False
    if n.tipo in _COLECCIONES:
        return True
    if n.tipo == "str":
        return textos
    return n.tipo is None and len(n.nombre_simple) > 3 and n.nombre_simple.endswith("s")


def _ast(codigo: str) -> Optional[ast.expr]:
    try:
        return ast.parse(codigo, mode="eval").body
    except SyntaxError:
        return None


def _envuelto(codigo: str, tipos: Tuple[type, ...]) -> str:
    cuerpo = _ast(codigo)
    if cuerpo is None or isinstance(cuerpo, tipos):
        return "(%s)" % codigo
    return codigo


def _iterable(n: Nodo) -> str:
    """El código de la lista detrás de ``in`` (entre paréntesis si hace falta)."""
    cuerpo = _ast(n.codigo)
    if isinstance(cuerpo, ast.Tuple) and n.codigo.strip().startswith("("):
        return n.codigo
    return _envuelto(n.codigo, (ast.IfExp, ast.Lambda, ast.Tuple, ast.NamedExpr, ast.Yield))


def _condicion_y(codigo: str) -> str:
    """Una condición que se va a juntar con «and»."""
    cuerpo = _ast(codigo)
    if cuerpo is None or (isinstance(cuerpo, ast.BoolOp) and isinstance(cuerpo.op, ast.Or)):
        return "(%s)" % codigo
    return _envuelto(codigo, (ast.IfExp, ast.Lambda, ast.NamedExpr))


def _filtro(n: Nodo) -> Optional[Tuple[str, str, str]]:
    """Si ``n`` es una lista sacada de otra con una regla: (variable, lista, condición).

    «los pares de lista» → ``("elemento", "lista", "elemento % 2 == 0")``.
    """
    cuerpo = _ast(n.codigo)
    if not isinstance(cuerpo, ast.ListComp) or len(cuerpo.generators) != 1:
        return None
    vuelta = cuerpo.generators[0]
    if (
        not isinstance(vuelta.target, ast.Name)
        or not isinstance(cuerpo.elt, ast.Name)
        or cuerpo.elt.id != vuelta.target.id
        or len(vuelta.ifs) > 1
        or getattr(vuelta, "is_async", 0)
    ):
        return None
    lista = ast.get_source_segment(n.codigo, vuelta.iter)
    condicion = ast.get_source_segment(n.codigo, vuelta.ifs[0]) if vuelta.ifs else ""
    if not lista or condicion is None:
        return None
    return vuelta.target.id, lista, condicion


def _usa(codigo: str, variable: str) -> bool:
    cuerpo = _ast(codigo)
    return cuerpo is not None and any(isinstance(x, ast.Name) and x.id == variable for x in ast.walk(cuerpo))


def _limpio(n: Optional[Nodo]) -> bool:
    return n is not None and not n.desconocido and not n.dudoso and not n.desconocidas


def _es_condicion(n: Optional[Nodo]) -> bool:
    """Una condición entendida del todo (una letra suelta vale: «cuya inicial es p»)."""
    return (
        n is not None
        and not n.desconocido
        and not n.dudoso
        and all(len(x) == 1 for x in n.desconocidas)
        and (n.tipo == "bool" or bool(n.comparacion))
    )


def _negar(n: Nodo) -> Nodo:
    """«no son pares» → ``x % 2 != 0``; «no está en lista» → ``x not in lista``."""
    codigo = n.codigo
    cuerpo = _ast(codigo)
    nuevo: Optional[str] = None
    if isinstance(cuerpo, ast.Compare) and len(cuerpo.ops) == 1:
        opuestos = {ast.In: "not in", ast.NotIn: "in", ast.Eq: "!=", ast.NotEq: "=="}
        operador = opuestos.get(type(cuerpo.ops[0]))
        izq = ast.get_source_segment(codigo, cuerpo.left)
        der = ast.get_source_segment(codigo, cuerpo.comparators[0])
        delicados = (ast.BoolOp, ast.IfExp, ast.Lambda, ast.Compare, ast.NamedExpr, ast.UnaryOp)
        if (
            operador
            and izq
            and der
            and not isinstance(cuerpo.left, delicados)
            and not isinstance(cuerpo.comparators[0], delicados)
        ):
            nuevo = "%s %s %s" % (izq, operador, der)
    elif isinstance(cuerpo, ast.UnaryOp) and isinstance(cuerpo.op, ast.Not):
        dentro = ast.get_source_segment(codigo, cuerpo.operand)
        if dentro:
            nuevo = _envuelto(dentro, (ast.BoolOp, ast.IfExp, ast.Lambda, ast.NamedExpr))
    if nuevo is None:
        nuevo = "not " + _envuelto(codigo, (ast.BoolOp, ast.IfExp, ast.Lambda, ast.NamedExpr))
    return n.con(codigo=nuevo, tipo="bool")


# ---------------------------------------------------------------------------
# Leer la regla
# ---------------------------------------------------------------------------


def _atomo(sub: Any, sujeto: Nodo, i: int, j: int, con_verbo: bool) -> Optional[Tuple[Nodo, int]]:
    """Una condición suelta («mayor que 1», «que empiezan por h») sobre ``sujeto``."""
    if _clave(sub, i) == "que" and i + 1 < j:
        i += 1
    if _clave(sub, i) == "no" and i + 1 < j:
        dentro = _atomo(sub, sujeto, i + 1, j, con_verbo)
        if dentro is not None:
            return _negar(dentro[0]), dentro[1]
    if _clave(sub, i) in ("cuyo", "cuya", "cuyos", "cuyas") and i + 2 < j:
        return _atomo_de_dato(sub, sujeto, i + 1, j)
    r = sub._led_comparacion(sujeto, i, j)
    if r is not None and _es_condicion(r[0]):
        return r
    if con_verbo:
        return _atomo_con_verbo(sub, sujeto, i, j)
    return None


def _atomo_de_dato(sub: Any, sujeto: Nodo, i: int, j: int) -> Optional[Tuple[Nodo, int]]:
    """«(cuyo) largo es mayor que 3»: la condición sobre algo calculado de cada elemento."""
    if not sujeto.nombre_simple:
        return None
    for k in range(i + 1, j):
        dato = _aplicar(sub, sub.texto_original(i, k), sujeto.codigo, sujeto.tipo)
        if dato is None:
            continue
        r = sub._led_comparacion(dato.con(inicio=i, fin=k), k, j)
        if r is not None and _es_condicion(r[0]):
            if r[0].desconocidas and dato.tipo == "str":
                # «cuya primera letra es p»: la «p» es una letra, no una palabra sin entender
                return r[0].con(desconocidas=()), r[1]
            return r
    return None


def _atomo_con_verbo(sub: Any, sujeto: Nodo, i: int, j: int) -> Optional[Tuple[Nodo, int]]:
    """Una condición dicha sin verbo: «positivos», «mayores que 1», «con más de 3 letras».

    Se lee como si llevara el verbo («… son positivos», «… tienen más de 3 letras»).
    """
    primera = _clave(sub, i)
    if primera in ("con", "de", "sin"):
        intentos = [("tienen", i + 1, False), ("tiene", i + 1, False)]
    elif primera in ("son", "sean") and _clave(sub, i + 1) in _ADJETIVOS:
        # «que sean múltiplos de 3» → «es múltiplo de 3»
        intentos = [("son", i + 1, False), ("es", i + 1, True)]
    elif primera in ("es", "sea") and _clave(sub, i + 1) in _ADJETIVOS:
        intentos = [("es", i + 1, False)]  # «es mayor de 5»
    elif primera in _ADJETIVOS:
        intentos = [("son", i, False), ("es", i, True)]
    else:
        intentos = [("son", i, False)]
    for verbo, desde, singular in intentos:
        if desde < j:
            r = _leer_con_verbo(sub, sujeto, verbo, desde, j, singular)
            if r is not None:
                # «sin la letra a» es lo contrario de «tienen la letra a»
                return (_negar(r[0]), r[1]) if primera == "sin" else r
    if primera == "con" and i + 2 < j:
        return _atomo_de_dato(sub, sujeto, i + 1, j)  # «con un largo mayor que 3»
    return None


def _de_por_que(sub: Any, desde: int, j: int) -> Optional[int]:
    """Dónde va el «de» de «mayores de 18», «menor de 5» (se lee como «que»)."""
    for k in range(desde + 1, j - 1):
        if (
            _clave(sub, k) == "de"
            and _clave(sub, k - 1) in ("mayor", "mayores", "menor", "menores")
            and sub.t[k + 1].tipo == NUMERO
        ):
            return k
    return None


def _leer_con_verbo(sub: Any, sujeto: Nodo, verbo: str, desde: int, j: int, singular: bool) -> Optional[Tuple[Nodo, int]]:
    primera = sub.t[desde]
    texto = sub.texto_original(desde, j)
    de = _de_por_que(sub, desde, j)
    if de is not None:
        # «mayores de 18» → «mayores que 18»
        texto = "%s que %s" % (sub.texto_original(desde, de), sub.texto_original(de + 1, j))
    if singular:
        # «múltiplos de 3» → «es múltiplo de 3»
        if primera.tipo != PALABRA or not primera.original.endswith("s") or len(primera.original) < 4:
            return None
        texto = _singular(primera.original) + texto[len(primera.original):]
    frase = "%s %s %s" % (_MARCA, verbo, texto)
    otro = _analizador_de_texto(sub, frase, ((_MARCA, sujeto.tipo),), True)
    if otro is None or otro.n != 2 + (j - desde):
        return None
    r = otro._led_comparacion(nombre(_MARCA, tipo=sujeto.tipo, inicio=0, fin=1), 1, otro.n)
    if r is None or not _es_condicion(r[0]):
        return None
    nodo, fin = r
    cuerpo = _ast(nodo.codigo)
    if isinstance(cuerpo, ast.Call) and isinstance(cuerpo.func, ast.Name) and cuerpo.func.id == "isinstance":
        return None  # «los números de lista» no es «los que son números»
    if (
        isinstance(cuerpo, ast.Compare)
        and isinstance(cuerpo.ops[0], (ast.Eq, ast.NotEq))
        and isinstance(cuerpo.left, ast.Name)
        and cuerpo.left.id == _MARCA
        and primera.clave not in ("igual", "iguales", "distinto", "distintos", "distinta", "distintas")
    ):
        return None  # el verbo puesto aquí no puede ser un «es igual a»
    codigo = re.sub(r"\b%s\b" % _MARCA, lambda m: sujeto.codigo, nodo.codigo)
    final = desde + fin - 2
    return Nodo(codigo=codigo, tipo="bool", importa=nodo.importa, avisos=nodo.avisos, inicio=desde, fin=final), final


def _condicion(p: Any, variable: str, tipo: Optional[str], i: int, j: int, con_verbo: bool = True) -> Optional[Nodo]:
    """La condición escrita en las piezas ``i..j`` con la variable como sujeto.

    Varias condiciones se juntan con «y» y «o»: «mayores que 1 y menores que 5».
    """
    if i >= j:
        return None
    memoria = _memoria(p)
    clave = ("condicion", variable, tipo, i, j, con_verbo)
    if clave in memoria:
        return memoria[clave]
    memoria[clave] = None
    sub = _analizador(p, variable, tipo, True)
    sujeto = nombre(variable, tipo=tipo, inicio=i, fin=i)
    grupos: List[List[Nodo]] = [[]]
    pos = i
    while True:
        r = _atomo(sub, sujeto, pos, j, con_verbo)
        if r is None:
            return None
        grupos[-1].append(r[0])
        pos = r[1]
        if pos >= j:
            break
        c = _clave(sub, pos)
        if c in ("o", "u"):
            grupos.append([])
        elif c not in ("y", "e"):
            return None
        pos += 1
        if pos >= j:
            return None
    nodos = [n for grupo in grupos for n in grupo]
    codigo = " or ".join(" and ".join(_condicion_y(n.codigo) for n in grupo) for grupo in grupos)
    resultado = p.nodo(codigo, "bool", nodos, inicio=i, fin=j)
    memoria[clave] = resultado
    return resultado


def _transformacion(p: Any, variable: str, tipo: Optional[str], i: int, j: int) -> Optional[Nodo]:
    """Lo que se hace con cada elemento, dicho detrás: «por 2», «al cuadrado», «en mayúsculas»."""
    if i >= j:
        return None
    memoria = _memoria(p)
    clave = ("transformacion", variable, tipo, i, j)
    if clave in memoria:
        return memoria[clave]
    memoria[clave] = None
    sub = _analizador(p, variable, tipo, False)
    izq = nombre(variable, tipo=tipo, inicio=i, fin=i)
    pos = i
    while pos < j:
        r = sub.led(izq, pos, j, 0)
        if r is None:
            return None
        izq, pos = r
    if not _limpio(izq) or izq.comparacion or izq.tipo == "bool" or izq.codigo == variable:
        return None
    if not _usa(izq.codigo, variable):
        return None
    memoria[clave] = izq
    return izq


#: Cambios que se entienden elemento a elemento aunque no se diga «cada»
#: («los elementos de lista por 2»). Ordenar, dar la vuelta o partir una lista
#: es cosa de la lista entera («los elementos de lista al revés»).
_METODOS_DE_CADA = frozenset({"upper", "lower", "title", "capitalize", "swapcase", "strip"})
_FUNCIONES_DE_CADA = frozenset({"round", "abs", "int", "float", "str", "len"})


def _cambio_de_cada(codigo: str) -> bool:
    cuerpo = _ast(codigo)
    if isinstance(cuerpo, (ast.BinOp, ast.UnaryOp)):
        return True
    if isinstance(cuerpo, ast.Call):
        f = cuerpo.func
        if isinstance(f, ast.Attribute) and f.attr in _METODOS_DE_CADA:
            return True
        if isinstance(f, ast.Name) and f.id in _FUNCIONES_DE_CADA:
            return True
    return False


def _regla(p: Any, variable: str, tipo: Optional[str], i: int, j: int, cambios: str = "todos") -> Optional[Tuple[str, Nodo]]:
    """La regla de las piezas ``i..j``: ``("condicion", nodo)`` o ``("cambio", nodo)``.

    ``cambios``: ``"todos"`` (con «cada», vale cualquier cambio), ``"sencillos"``
    (solo cuentas y mayúsculas) o ``"ninguno"`` (solo condiciones).
    """
    c = _condicion(p, variable, tipo, i, j, con_verbo=False)
    if c is not None:
        return "condicion", c
    if cambios == "todos" or (cambios == "sencillos" and _clave(p, i) != "entre"):
        # sin «cada», «entre 2 y 5» es un rango, no dividir entre 2
        t = _transformacion(p, variable, tipo, i, j)
        if t is not None and (cambios == "todos" or _cambio_de_cada(t.codigo)):
            return "cambio", t
    c = _condicion(p, variable, tipo, i, j, con_verbo=True)
    if c is not None:
        return "condicion", c
    return None


def _aplicar(p: Any, cambio: str, variable: str, tipo: Optional[str]) -> Optional[Nodo]:
    """«cuadrado» → lo que vale «cuadrado de numero» (``numero ** 2``)."""
    texto = "%s de %s" % (cambio, variable)
    sub = _analizador_de_texto(p, texto, ((variable, tipo),), False)
    if sub is None:
        return None
    memoria = _memoria(sub)
    if "aplicado" not in memoria:
        memoria["aplicado"] = sub.expresion_completa(0, sub.n)
    n = memoria["aplicado"]
    if not _limpio(n) or n.codigo == variable or not _usa(n.codigo, variable):
        return None
    return n


def _sustantivo(p: Any, v: Any, plural: bool = True) -> Optional[str]:
    """La palabra que nombra las cosas de la lista («los números de...» → «números»)."""
    if not isinstance(v, Nodo) or v.fin - v.inicio != 1:
        return None
    t = p.t[v.inicio]
    if t.tipo != PALABRA or t.clave in RELLENO or t.clave in _ADJETIVOS or not t.original.isidentifier():
        return None
    if plural and not (len(t.clave) > 3 and t.clave.endswith("s")):
        return None
    return t.original


def _comprension(variable: str, lista: str, elemento: Optional[str] = None, condicion: str = "") -> str:
    elemento = _envuelto(elemento, (ast.Tuple,)) if elemento else variable
    codigo = "[%s for %s in %s" % (elemento, variable, lista)
    if condicion:
        codigo += " if " + condicion
    return codigo + "]"


def _lista_con_regla(
    p: Any, lista: Nodo, palabra: Optional[str], i: int, j: int, textos: bool = False, cambios: str = "sencillos"
) -> Optional[Nodo]:
    """``lista`` con la regla de las piezas ``i..j``: filtrada o cambiada.

    Si ``lista`` ya es una lista sacada con otra regla, se juntan las dos
    («los pares de lista mayores que 1»).
    """
    if not _es_coleccion(lista, textos):
        return None
    anterior = _filtro(lista)
    if anterior is not None:
        variable, codigo_lista, condicion_antes = anterior
        tipo = None
    else:
        variable = _variable_para(p, palabra, lista)
        codigo_lista, condicion_antes, tipo = _iterable(lista), "", _tipo_elemento(p, lista)
    if lista.tipo == "str":
        cambios = "ninguno"  # las letras de un texto: solo se eligen (lo demás es del área de texto)
    leida = _regla(p, variable, tipo, i, j, cambios)
    if leida is None:
        return None
    clase, nodo = leida
    if clase == "condicion":
        condicion = nodo.codigo
        if condicion_antes:
            condicion = "%s and %s" % (_condicion_y(condicion_antes), _condicion_y(condicion))
        codigo = _comprension(variable, codigo_lista, None, condicion)
    else:
        codigo = _comprension(variable, codigo_lista, nodo.codigo, condicion_antes)
    return p.nodo(codigo, "list", [lista, nodo])


def _generador(p: Any, lista: Nodo, palabra: Optional[str], regla: Nodo) -> Optional[Tuple[str, str, str, Nodo]]:
    """(variable, lista, condición, nodo) para «alguno», «todos», «cuántos»..."""
    if not _es_coleccion(lista) or not isinstance(regla, Nodo):
        return None
    anterior = _filtro(lista)
    if anterior is not None:
        variable, codigo_lista, condicion_antes = anterior
        tipo = None
    else:
        variable = _variable_para(p, palabra, lista)
        codigo_lista, condicion_antes, tipo = _iterable(lista), "", _tipo_elemento(p, lista)
    c = _condicion(p, variable, tipo, regla.inicio, regla.fin)
    if c is None:
        return None
    return variable, codigo_lista, condicion_antes, c


def _hay_que(plantilla: str, con_sustantivo: bool = False, plural: bool = True) -> Any:
    """Código para «algún…», «todos…», «ninguno…»: ``any``/``all`` con la regla."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        palabra = None
        if con_sustantivo:
            palabra = _sustantivo(p, v.get("cosas") or v.get("cosa"), plural)
            if palabra is None:
                return None
        g = _generador(p, v["lista"], palabra, v["regla"])
        if g is None:
            return None
        variable, lista, antes, c = g
        if plantilla == "all" and antes:
            cuerpo = "%s for %s in %s if %s" % (c.codigo, variable, lista, antes)
        elif antes:
            cuerpo = "%s for %s in %s if %s" % (c.codigo, variable, lista, antes)
        else:
            cuerpo = "%s for %s in %s" % (c.codigo, variable, lista)
        if plantilla == "none":
            texto = "not any(%s)" % cuerpo
        else:
            texto = "%s(%s)" % (plantilla, cuerpo)
        return p.nodo(texto, "bool", [v["lista"], c])

    return codigo


def _contar(con_sustantivo: bool = False) -> Any:
    """Código para «cuántos de lista son mayores que 1»."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        palabra = None
        if con_sustantivo:
            palabra = _sustantivo(p, v.get("cosas"))
            if palabra is None:
                return None
        g = _generador(p, v["lista"], palabra, v["regla"])
        if g is None:
            return None
        variable, lista, antes, c = g
        condicion = c.codigo if not antes else "%s and %s" % (_condicion_y(antes), _condicion_y(c.codigo))
        return p.nodo("sum(1 for %s in %s if %s)" % (variable, lista, condicion), "int", [v["lista"], c])

    return codigo


#: Clases de letras: «las vocales de nombre» sí elige letras de un texto.
_CLASES_DE_LETRA = frozenset({"vocales", "consonantes", "mayusculas", "minusculas"})


def _empieza_regla(p: Any, i: int) -> bool:
    """True si en ``i`` puede empezar una regla («pares», «mayores…», «que…», «es…»).

    Así «los números de lista» no se lee como «los que son números».
    """
    clave = _clave(p, i)
    return clave is not None and (clave in _ADJETIVOS or clave in ("que", "no") or p._sigue_comparacion(i))


def _regla_con_nombre(p: Any, regla: Nodo, plural: bool = True) -> Tuple[List[Tuple[Optional[str], int]], int]:
    """Dónde puede empezar la regla si delante va el nombre de las cosas.

    «números pares» → la regla es «pares» y las cosas se llaman «números».
    Devuelve las opciones ``(nombre de las cosas o None, inicio de la regla)``.
    """
    i, j = regla.inicio, regla.fin
    opciones: List[Tuple[Optional[str], int]] = []
    if j - i >= 2 and not _empieza_regla(p, i):
        palabra = _sustantivo(p, Nodo("", inicio=i, fin=i + 1), plural)
        if palabra is not None and _empieza_regla(p, i + 1):
            opciones.append((palabra, i + 1))
    if _empieza_regla(p, i):
        opciones.append((None, i))
    return opciones, j


# ---------------------------------------------------------------------------
# Funciones de código de las entradas
# ---------------------------------------------------------------------------


def _filtrar_nombrando(v: Valores, p: Any) -> Optional[Nodo]:
    """«los elementos de lista mayores que 1», «las palabras de palabras que empiezan por h»."""
    palabra = _sustantivo(p, v["cosas"])
    if palabra is None:
        return None
    regla: Nodo = v["regla"]
    textos = normalizar(palabra) in ("letras", "caracteres")
    return _lista_con_regla(p, v["lista"], palabra, regla.inicio, regla.fin, textos)


def _filtrar(v: Valores, p: Any) -> Optional[Nodo]:
    """«los de lista mayores que 1»."""
    regla: Nodo = v["regla"]
    return _lista_con_regla(p, v["lista"], None, regla.inicio, regla.fin)


def _filtrar_detras(v: Valores, p: Any) -> Optional[Nodo]:
    """«numeros mayores que 4», «frutas con más de 3 letras» (la regla justo detrás)."""
    lista: Nodo = v["lista"]
    regla = v.get("regla")
    inicio = regla.inicio - 1 if isinstance(regla, Nodo) else p.actual[1] - 1
    return _lista_con_regla(p, lista, None, inicio, p.actual[1])


def _filtrar_delante(v: Valores, p: Any) -> Optional[Nodo]:
    """«los pares de lista», «los números pares de numeros», «los mayores que 1 de lista»."""
    regla: Nodo = v["regla"]
    lista: Nodo = v["lista"]
    opciones, fin = _regla_con_nombre(p, regla)
    for palabra, inicio in opciones:
        textos = _clave(p, inicio) in _CLASES_DE_LETRA
        r = _lista_con_regla(p, lista, palabra, inicio, fin, textos=textos, cambios="ninguno")
        if r is not None and _filtro(r) is not None:
            return r
    return None


def _filtrar_rango(v: Valores, p: Any) -> Optional[Nodo]:
    """«los pares del 1 al 10», «los números impares entre 1 y 20»."""
    regla: Nodo = v["regla"]
    if normalizar(str(regla.valor)) in ("primos", "primas"):
        return None  # «los primos del 1 al 20» tiene su propia entrada
    return _filtrar_delante(v, p)


def _cambiar_todos(v: Valores, p: Any) -> Optional[Nodo]:
    """«los cuadrados de lista», «las longitudes de palabras», «los dobles de los pares de lista»."""
    if "a" in v:
        # «los cuadrados del 1 al 10»: los números seguidos, del primero al último
        a, b = v["a"], v["b"]
        rango = p.expresion_completa(a.inicio - 1, b.fin)
        if rango is None or rango.tipo != "range":
            return None
        v = dict(v, lista=rango.con(inicio=a.inicio, fin=b.fin))
    lista = v["lista"]
    if not _es_coleccion(lista):
        return None
    inicio = p.actual[0]
    if _clave(p, inicio) in ("los", "las"):
        inicio += 1
    cambio = _PLURALES.get(normalizar(p.texto_original(inicio, lista.inicio - 1)))
    if cambio is None:
        return None
    anterior = _filtro(lista)
    if anterior is not None:
        variable, codigo_lista, condicion = anterior
        tipo = None
    else:
        variable = _variable_para(p, None, lista)
        codigo_lista, condicion, tipo = _iterable(lista), "", _tipo_elemento(p, lista)
    n = _aplicar(p, cambio, variable, tipo)
    if n is None:
        return None
    return p.nodo(_comprension(variable, codigo_lista, n.codigo, condicion), "list", [lista, n])


def _posicion_cada(p: Any, desde: int, hasta: int) -> Optional[int]:
    for k in range(desde, hasta):
        if _clave(p, k) == "cada":
            return k
    return None


def _cada_cambiado(v: Valores, p: Any) -> Optional[Nodo]:
    """«el doble de cada número de numeros», «la longitud de cada palabra de palabras»."""
    lista: Nodo = v["lista"]
    if not _es_coleccion(lista):
        return None
    inicio = p.actual[0]
    cada = _posicion_cada(p, inicio, lista.inicio)
    if cada is None or _clave(p, cada + 2) not in ("de", "del", "en"):
        return None
    variable = _variable_para(p, v.get("cosa"), lista)
    tipo = _tipo_elemento(p, lista)
    sub = _analizador(p, variable, tipo, False)
    cambio = sub.expresion_completa(inicio, cada + 2)
    if not _limpio(cambio) or cambio.codigo == variable or not _usa(cambio.codigo, variable):
        return None
    condicion = ""
    hijos = [lista, cambio]
    regla = v.get("regla")
    if isinstance(regla, Nodo):
        c = _condicion(p, variable, tipo, regla.inicio, regla.fin)
        if c is None:
            return None
        condicion = c.codigo
        hijos.append(c)
    return p.nodo(_comprension(variable, _iterable(lista), cambio.codigo, condicion), "list", hijos)


def _funcion_a_cada(v: Valores, p: Any) -> Optional[Nodo]:
    """«doble de cada número de numeros» con una función «doble» hecha por la persona."""
    f: Nodo = v["funcion"]
    lista: Nodo = v["lista"]
    if f.tipo != "func" or not f.nombre_simple or not _es_coleccion(lista):
        return None
    variable = _variable_para(p, v.get("cosa"), lista)
    tipo = _tipo_elemento(p, lista)
    condicion = ""
    hijos = [f, lista]
    regla = v.get("regla")
    if isinstance(regla, Nodo):
        c = _condicion(p, variable, tipo, regla.inicio, regla.fin)
        if c is None:
            return None
        condicion = c.codigo
        hijos.append(c)
    elemento = "%s(%s)" % (f.codigo, variable)
    return p.nodo(_comprension(variable, _iterable(lista), elemento, condicion), "list", hijos)


def _cada_con_regla(v: Valores, p: Any) -> Optional[Nodo]:
    """«cada elemento de lista por 2» (lista nueva) o, en una condición,
    «cada número de numeros es positivo» (todos lo cumplen)."""
    lista: Nodo = v["lista"]
    regla: Nodo = v["regla"]
    if not _es_coleccion(lista):
        return None
    variable = _variable_para(p, v.get("cosa"), lista)
    tipo = _tipo_elemento(p, lista)
    if p.condicion:
        c = _condicion(p, variable, tipo, regla.inicio, regla.fin)
        if c is None:
            return None
        return p.nodo("all(%s for %s in %s)" % (c.codigo, variable, _iterable(lista)), "bool", [lista, c])
    leida = _regla(p, variable, tipo, regla.inicio, regla.fin, "ninguno" if lista.tipo == "str" else "todos")
    if leida is None:
        return None
    clase, nodo = leida
    if clase == "condicion":
        codigo = _comprension(variable, _iterable(lista), None, nodo.codigo)
    else:
        codigo = _comprension(variable, _iterable(lista), nodo.codigo)
    return p.nodo(codigo, "list", [lista, nodo])


def _cada_de_rango(v: Valores, p: Any) -> Optional[Nodo]:
    """«cada número del 1 al 10 al cuadrado»: los números seguidos acaban en el segundo número."""
    b: Nodo = v["b"]
    regla: Nodo = v["regla"]
    inicio = v["a"].inicio - 1
    lista = p.expresion_completa(inicio, b.fin) if b.fin == regla.inicio else None
    if lista is None or lista.tipo != "range":
        return None
    return _cada_con_regla(dict(v, lista=lista.con(inicio=inicio, fin=b.fin)), p)


def _diccionario_cada(v: Valores, p: Any) -> Optional[Nodo]:
    """«cada palabra de palabras con su largo» → un diccionario palabra → largo."""
    lista: Nodo = v["lista"]
    if not _es_coleccion(lista):
        return None
    palabra = v.get("cosas") or v.get("cosa")
    if isinstance(palabra, Nodo):
        palabra = _sustantivo(p, palabra)
        if palabra is None:
            return None
    variable = _variable_para(p, palabra, lista)
    tipo = _tipo_elemento(p, lista)
    valor: Nodo = v["regla"]
    texto = str(valor.valor).strip()
    n = _aplicar(p, texto, variable, tipo)
    if n is None:
        return None
    codigo = "{%s: %s for %s in %s}" % (variable, n.codigo, variable, _iterable(lista))
    return p.nodo(codigo, "dict", [lista, n])


def _hay_alguno(negado: bool = False) -> Any:
    """«hay algún negativo en lista», «no hay ningún número mayor que 5 en numeros»."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        regla: Nodo = v["regla"]
        lista: Nodo = v["lista"]
        opciones, fin = _regla_con_nombre(p, regla, plural=False)
        for palabra, inicio in opciones:
            g = _generador(p, lista, palabra, Nodo("", inicio=inicio, fin=fin))
            if g is None:
                continue
            variable, codigo_lista, antes, c = g
            si = " if %s" % antes if antes else ""
            texto = "any(%s for %s in %s%s)" % (c.codigo, variable, codigo_lista, si)
            return p.nodo(("not " if negado else "") + texto, "bool", [lista, c])
        return _hay_una_cosa(p, regla, lista, negado)

    return codigo


def _hay_una_cosa(p: Any, regla: Nodo, lista: Nodo, negado: bool) -> Optional[Nodo]:
    """No es una regla, es una cosa: «hay algún 3 en lista», «no hay ninguna pera en frutas»."""
    if not _es_coleccion(lista, textos=True):
        return None
    cosa = p.expresion_completa(regla.inicio, regla.fin)
    if cosa is None or cosa.tipo == "bool":
        return None
    if cosa.desconocidas or cosa.desconocido:
        # Una palabra que no se conoce: en una lista se busca como texto («pera»);
        # en un texto, solo si es una letra («hay alguna a en frase»).
        palabra = p.palabra_en_lista(cosa, lista)
        if palabra is None:
            una_letra = lista.tipo == "str" and cosa.es_literal and isinstance(cosa.valor, str) and len(cosa.valor) == 1
            if not una_letra:
                return None
            palabra = literal(cosa.valor, inicio=cosa.inicio, fin=cosa.fin)
        cosa = palabra
    return p.nodo("%s %s %s" % (p.envolver(cosa), "not in" if negado else "in", p.envolver(lista)), "bool", [cosa, lista])


def _contar_delante(v: Valores, p: Any) -> Optional[Nodo]:
    """«cuántos pares hay en lista», «el número de pares de lista»."""
    regla: Nodo = v["regla"]
    lista: Nodo = v["lista"]
    opciones, fin = _regla_con_nombre(p, regla)
    for palabra, inicio in opciones:
        g = _generador(p, lista, palabra, Nodo("", inicio=inicio, fin=fin))
        if g is None:
            continue
        variable, codigo_lista, antes, c = g
        condicion = c.codigo if not antes else "%s and %s" % (_condicion_y(antes), _condicion_y(c.codigo))
        return p.nodo("sum(1 for %s in %s if %s)" % (variable, codigo_lista, condicion), "int", [lista, c])
    return None


# ---------------------------------------------------------------------------
# Cambiar una lista en su sitio
# ---------------------------------------------------------------------------


def _lista_de_destino(d: Any) -> Optional[Nodo]:
    """La lista que ya existe y se cambia en su sitio («quita los negativos de lista»)."""
    if isinstance(d, Destino):
        if d.nuevos:
            return None
        d = Nodo(codigo=d.codigo, tipo=d.tipo, nombre_simple=d.codigo if d.simple else "")
    if not isinstance(d, Nodo) or not _limpio(d) or d.tipo not in (None, "list"):
        return None
    if not re.fullmatch(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*", d.codigo):
        return None
    return d if _es_coleccion(d) else None


def _en_su_sitio(lista: Nodo, variable: str, elemento: Optional[str], condicion: str, nodos: List[Nodo]) -> Resultado:
    """``lista[:] = [...]``: la misma lista (también para quien la tenga guardada con otro nombre)."""
    importa: frozenset = frozenset()
    avisos: Tuple[str, ...] = ()
    for n in nodos:
        importa |= n.importa
        avisos += n.avisos
    codigo = "%s[:] = %s" % (lista.codigo, _comprension(variable, lista.codigo, elemento, condicion))
    return Resultado(codigo, importa=importa, avisos=avisos)


def _quitar_los_que(quedarse: bool) -> Any:
    """«quita los negativos de lista» (se van) o «deja en lista solo los pares» (se quedan)."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        regla = v.get("regla")
        if regla is None:
            return _quitar_filtrados(v, p, quedarse)
        lista = _lista_de_destino(v.get("lista"))
        if lista is None or not isinstance(regla, Nodo):
            return None
        if v.get("cosas") is not None:
            palabra = _sustantivo(p, v["cosas"])
            if palabra is None:
                return None
            opciones: List[Tuple[Optional[str], int]] = [(palabra, regla.inicio)]
            fin = regla.fin
        else:
            opciones, fin = _regla_con_nombre(p, regla)
        tipo = _tipo_elemento(p, lista)
        for palabra, inicio in opciones:
            variable = _variable_para(p, palabra, lista)
            c = _condicion(p, variable, tipo, inicio, fin)
            if c is None:
                continue
            condicion = c if quedarse else _negar(c)
            return _en_su_sitio(lista, variable, None, condicion.codigo, [c])
        return None

    return codigo


def _quitar_filtrados(v: Valores, p: Any, quedarse: bool) -> Optional[Resultado]:
    """«quita los números de numeros mayores que 5»: la regla ya vino pegada a la lista."""
    filtrada = v.get("lista")
    if v.get("cosas") is None or _sustantivo(p, v["cosas"]) is None or not isinstance(filtrada, Nodo):
        return None
    anterior = _filtro(filtrada)
    if anterior is None or not _limpio(filtrada):
        return None
    variable, codigo_lista, condicion = anterior
    if not codigo_lista.isidentifier():
        return None
    lista = _lista_de_destino(nombre(codigo_lista, tipo=p.sim.tipo(codigo_lista)))
    if lista is None:
        return None
    c = Nodo(codigo=condicion, tipo="bool")
    return _en_su_sitio(lista, variable, None, (c if quedarse else _negar(c)).codigo, [filtrada])


def _cambiar_cada(operador: Optional[str] = None, funcion: str = "", dato: bool = False) -> Any:
    """«multiplica cada elemento de lista por 2», «suma 1 a cada número de numeros»,
    «pon cada palabra de palabras en mayúsculas», «cambia cada palabra de palabras por su largo»."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        lista = _lista_de_destino(v.get("lista"))
        if lista is None:
            return None
        palabra = v.get("cosa")
        if v.get("cosas") is not None:
            palabra = _sustantivo(p, v["cosas"])
            if palabra is None:
                return None
        variable = _variable_para(p, palabra, lista)
        tipo = _tipo_elemento(p, lista)
        if operador is not None:
            n = v.get("n")
            if not isinstance(n, Nodo) or not _limpio(n) or n.tipo in ("bool", "list", "dict", "set", "tuple", "func"):
                return None
            if operador != "+" and n.tipo == "str":
                return None
            return _en_su_sitio(lista, variable, "%s %s %s" % (variable, operador, p.envolver(n)), "", [n])
        if funcion:
            return _en_su_sitio(lista, variable, "%s(%s)" % (funcion, variable), "", [])
        regla = v.get("regla")
        if not isinstance(regla, Nodo):
            return None
        if dato:
            # «por su largo», «por su doble»: algo que se calcula de cada uno
            cambio = _aplicar(p, str(regla.valor).strip(), variable, tipo)
        else:
            # «en mayúsculas», «al cuadrado», «por 10»: lo que se le hace a cada uno
            cambio = _transformacion(p, variable, tipo, regla.inicio, regla.fin)
            if cambio is None and _clave(p, regla.inicio) == "a" and regla.fin - regla.inicio > 1:
                # «pasa cada palabra a mayúsculas» es lo mismo que «en mayúsculas»
                texto = "%s en %s" % (variable, p.texto_original(regla.inicio + 1, regla.fin))
                otro = _analizador_de_texto(p, texto, ((variable, tipo),), False)
                if otro is not None:
                    n = otro.expresion_completa(0, otro.n)
                    if _limpio(n) and n.codigo != variable and _usa(n.codigo, variable):
                        cambio = n
        if cambio is None or cambio.tipo == "bool":
            return None
        return _en_su_sitio(lista, variable, cambio.codigo, "", [cambio])

    return codigo


def _elevar_cada(v: Valores, p: Any) -> Optional[Resultado]:
    """«eleva cada número de numeros al cuadrado» (o «al cubo», «a 3»)."""
    n = v.get("n")
    if n is None:
        potencia = {"cuadrado": "2", "cubo": "3"}.get(_clave(p, p.actual[1] - 1) or "")
        if potencia is None:
            return None
        n = Nodo(codigo=potencia, tipo="int")
    return _cambiar_cada("**")(dict(v, n=n), p)


# ---------------------------------------------------------------------------
# Entradas
# ---------------------------------------------------------------------------

ENTRADAS: List[Entrada] = [
    # --- Sacar de una lista los que cumplen una regla ------------------------
    Entrada(
        python="[x for x in lista if condición]",
        formas=["(los|las) {cosas:texto} <comprensiones_de> {lista} {regla:texto}"],
        codigo=_filtrar_nombrando,
        precedencia=POSTFIJO,
        tipo="list",
        descripcion=(
            "Los elementos de una lista que cumplen una regla. Se puede juntar más de "
            "una regla con «y» y «o»."
        ),
        ejemplos=[
            ("muestra los elementos de lista mayores que 1", "print([elemento for elemento in lista if elemento > 1])"),
            (
                "muestra las palabras de palabras que empiezan por h",
                "print([palabra for palabra in palabras if palabra.startswith('h')])",
            ),
            (
                "grandes vale los números de numeros mayores que 4 y menores que 6",
                "grandes = [numero for numero in numeros if numero > 4 and numero < 6]",
            ),
            ("muestra las frutas de frutas con más de 3 letras", "print([fruta for fruta in frutas if len(fruta) > 3])"),
        ],
    ),
    Entrada(
        python="[x for x in lista if condición] (sin nombre)",
        formas=["(los|las) <comprensiones_de> {lista} {regla:texto}"],
        codigo=_filtrar,
        precedencia=POSTFIJO,
        tipo="list",
        descripcion="Los de una lista que cumplen una regla, sin decir qué son",
        ejemplos=[
            ("muestra los de lista mayores que 1", "print([elemento for elemento in lista if elemento > 1])"),
            ("muestra los de numeros que no son pares", "print([numero for numero in numeros if numero % 2 != 0])"),
        ],
    ),
    Entrada(
        python="[x for x in lista if condición] (con la regla delante)",
        formas=["(los|las) {regla:texto} <comprensiones_de> {lista}"],
        codigo=_filtrar_delante,
        precedencia=POSTFIJO,
        tipo="list",
        descripcion="Los de una lista que son de una manera: los pares, los positivos, los mayores que algo...",
        ejemplos=[
            ("muestra los pares de lista", "print([elemento for elemento in lista if elemento % 2 == 0])"),
            ("muestra los impares de numeros", "print([numero for numero in numeros if numero % 2 != 0])"),
            ("muestra los números pares de numeros", "print([numero for numero in numeros if numero % 2 == 0])"),
            ("muestra los mayores que 1 de lista", "print([elemento for elemento in lista if elemento > 1])"),
        ],
    ),
    Entrada(
        python="[x for x in range(a, b + 1) if condición]",
        formas=[
            "(los|las) (numeros|valores|elementos) {regla:texto} {lista}",
            "(los|las) {regla:texto} {lista}",
        ],
        codigo=_filtrar_rango,
        precedencia=POSTFIJO,
        tipo="list",
        descripcion="Los números seguidos que son de una manera: los pares del 1 al 10, los impares entre 1 y 20...",
        ejemplos=[
            ("muestra los pares del 1 al 10", "print([numero for numero in range(1, 11) if numero % 2 == 0])"),
            ("muestra los impares entre 1 y 9", "print([numero for numero in range(1, 10) if numero % 2 != 0])"),
            ("muestra los números pares de 1 a 6", "print([numero for numero in range(1, 7) if numero % 2 == 0])"),
        ],
    ),
    Entrada(
        python="[x for x in lista if condición] (detrás de la lista)",
        formas=[
            "{lista} (mayores|menores|iguales|distintos|distintas|diferentes|pares|impares|positivos|positivas|negativos|negativas|primos|primas|divisibles|multiplos|que|con|cuyo|cuya|cuyos|cuyas) [{regla:texto}]",
        ],
        codigo=_filtrar_detras,
        precedencia=POSTFIJO,
        tipo="list",
        descripcion="Una lista seguida de una regla: se queda con los elementos que la cumplen",
        ejemplos=[
            ("muestra numeros mayores que 4", "print([numero for numero in numeros if numero > 4])"),
            ("muestra frutas con más de 3 letras", "print([fruta for fruta in frutas if len(fruta) > 3])"),
            ("muestra la suma de numeros pares", "print(sum([numero for numero in numeros if numero % 2 == 0]))"),
        ],
    ),
    # --- Hacer algo con cada elemento ---------------------------------------
    Entrada(
        python="[f(x) for x in lista]",
        formas=[
            "(el|la|lo|los|las) {calculo:texto} de cada {cosa:nombre} <comprensiones_de> {lista} [{regla:texto}]",
            "<comprensiones_cambio> de cada {cosa:nombre} <comprensiones_de> {lista} [{regla:texto}]",
            # «el cuadrado de cada número del 1 al 10»
            "(el|la|lo|los|las) {calculo:texto} de cada {cosa:nombre} {lista} [{regla:texto}]",
            "<comprensiones_cambio> de cada {cosa:nombre} {lista} [{regla:texto}]",
        ],
        codigo=_cada_cambiado,
        precedencia=POSTFIJO,
        tipo="list",
        descripcion=(
            "Una lista nueva con algo calculado para cada elemento de otra: el doble, "
            "el largo, la primera letra..."
        ),
        ejemplos=[
            ("muestra el doble de cada número de numeros", "print([numero * 2 for numero in numeros])"),
            ("largos vale la longitud de cada palabra de palabras", "largos = [len(palabra) for palabra in palabras]"),
            ("muestra el cuadrado de cada elemento de lista", "print([elemento ** 2 for elemento in lista])"),
            (
                "muestra el doble de cada número de numeros mayor que 4",
                "print([numero * 2 for numero in numeros if numero > 4])",
            ),
        ],
    ),
    Entrada(
        python="[f(x) for x in lista] (con una función tuya)",
        formas=["{funcion} de cada {cosa:nombre} <comprensiones_de> {lista} [{regla:texto}]"],
        codigo=_funcion_a_cada,
        precedencia=POSTFIJO,
        tipo="list",
        descripcion="Usa una función que has hecho con cada elemento de una lista y junta los resultados",
        ejemplos=[
            (
                "define doble con x: devuelve x por 2\nmuestra doble de cada número de numeros",
                "def doble(x):\n    return x * 2\nprint([doble(numero) for numero in numeros])",
            ),
        ],
    ),
    Entrada(
        python="[x * 2 for x in lista]",
        formas=["cada {cosa:nombre} <comprensiones_de> {lista} {regla:texto}", "cada {cosa:nombre} {lista} {regla:texto}"],
        codigo=_cada_con_regla,
        precedencia=POSTFIJO,
        descripcion=(
            "«cada elemento de lista por 2»: una lista nueva con cada elemento cambiado. "
            "En una condición («si cada número de numeros es positivo») mira si todos cumplen la regla."
        ),
        ejemplos=[
            ("muestra cada elemento de lista por 2", "print([elemento * 2 for elemento in lista])"),
            ("muestra cada palabra de palabras en mayúsculas", "print([palabra.upper() for palabra in palabras])"),
            ("si cada número de numeros es positivo muestra bien", "if all(numero > 0 for numero in numeros):\n    print('bien')"),
        ],
    ),
    Entrada(
        python="[x ** 2 for x in range(a, b + 1)]",
        formas=["cada {cosa:nombre} (de|del|desde) {a} (a|al|hasta) {b} {regla:texto}"],
        codigo=_cada_de_rango,
        precedencia=POSTFIJO,
        descripcion="Una lista con algo calculado para cada número seguido: «cada número del 1 al 5 al cuadrado»",
        ejemplos=[
            ("muestra cada número del 1 al 5 al cuadrado", "print([numero ** 2 for numero in range(1, 6)])"),
            ("muestra cada número de 1 a 3 por 10", "print([numero * 10 for numero in range(1, 4)])"),
        ],
    ),
    Entrada(
        python="[x ** 2 for x in lista] (en plural)",
        formas=[
            "[los|las] <comprensiones_plural> (de|del) {lista}",
            "[los|las] <comprensiones_plural> (de|del|desde) {a} (a|al|hasta) {b}",
        ],
        codigo=_cambiar_todos,
        precedencia=POSTFIJO,
        tipo="list",
        descripcion="Los cuadrados, los dobles, las longitudes... de todos los elementos de una lista",
        ejemplos=[
            ("muestra los cuadrados de lista", "print([elemento ** 2 for elemento in lista])"),
            ("muestra las longitudes de palabras", "print([len(palabra) for palabra in palabras])"),
            (
                "muestra los cuadrados de los pares de lista",
                "print([elemento ** 2 for elemento in lista if elemento % 2 == 0])",
            ),
            ("muestra la suma de los cuadrados de lista", "print(sum([elemento ** 2 for elemento in lista]))"),
            ("muestra los cuadrados del 1 al 5", "print([numero ** 2 for numero in range(1, 6)])"),
        ],
    ),
    Entrada(
        python="{x: f(x) for x in lista}",
        formas=[
            "cada {cosa:nombre} <comprensiones_de> {lista} (con|y) (su|sus) {regla:texto}",
            "(los|las) {cosas:texto} <comprensiones_de> {lista} (con|y) (su|sus) {regla:texto}",
        ],
        codigo=_diccionario_cada,
        precedencia=POSTFIJO,
        tipo="dict",
        descripcion="Un diccionario con cada elemento de una lista y algo calculado de él (su largo, su doble...)",
        ejemplos=[
            ("muestra cada palabra de palabras con su largo", "print({palabra: len(palabra) for palabra in palabras})"),
            ("dobles vale los números de numeros con su doble", "dobles = {numero: numero * 2 for numero in numeros}"),
        ],
    ),
    # --- Alguno, todos, ninguno ---------------------------------------------
    Entrada(
        python="any(condición for x in lista)",
        formas=[
            "<comprensiones_alguno> {cosa:texto} <comprensiones_de> {lista} {regla:texto}",
            "<comprensiones_alguno> {cosa:texto} {lista} {regla:texto}",
            "(alguno|alguna) de (los|las) {cosas:texto} <comprensiones_de> {lista} {regla:texto}",
        ],
        codigo=_hay_que("any", True, plural=False),
        precedencia=POSTFIJO,
        tipo="bool",
        descripcion="Si al menos un elemento de la lista cumple la regla",
        ejemplos=[
            ("si algún número de numeros es mayor que 5 muestra hola", "if any(numero > 5 for numero in numeros):\n    print('hola')"),
            ("si alguno de los números de numeros es par muestra hola", "if any(numero % 2 == 0 for numero in numeros):\n    print('hola')"),
        ],
    ),
    Entrada(
        python="any(condición for x in lista) (sin nombre)",
        formas=["(alguno|alguna) <comprensiones_de> {lista} {regla:texto}"],
        codigo=_hay_que("any"),
        precedencia=POSTFIJO,
        tipo="bool",
        descripcion="Si alguno de una lista cumple la regla",
        ejemplos=[
            ("si alguno de lista es negativo muestra mal", "if any(elemento < 0 for elemento in lista):\n    print('mal')"),
        ],
    ),
    Entrada(
        python="all(condición for x in lista)",
        formas=[
            "(todos|todas) (los|las) {cosas:texto} <comprensiones_de> {lista} {regla:texto}",
            "(todos|todas) (los|las) {cosas:texto} {lista} {regla:texto}",
        ],
        codigo=_hay_que("all", True),
        precedencia=POSTFIJO,
        tipo="bool",
        descripcion="Si todos los elementos de la lista cumplen la regla",
        ejemplos=[
            (
                "si todos los números de numeros son mayores que 3 muestra bien",
                "if all(numero > 3 for numero in numeros):\n    print('bien')",
            ),
        ],
    ),
    Entrada(
        python="all(condición for x in lista) (sin nombre)",
        formas=["(todos|todas) (los|las) <comprensiones_de> {lista} {regla:texto}"],
        codigo=_hay_que("all"),
        precedencia=POSTFIJO,
        tipo="bool",
        descripcion="Si todos los de una lista cumplen la regla",
        ejemplos=[
            ("si todos los de lista son positivos muestra bien", "if all(elemento > 0 for elemento in lista):\n    print('bien')"),
        ],
    ),
    Entrada(
        python="not any(condición for x in lista)",
        formas=[
            "<comprensiones_ninguno> {cosa:texto} <comprensiones_de> {lista} {regla:texto}",
            "<comprensiones_ninguno> {cosa:texto} {lista} {regla:texto}",
            "(ninguno|ninguna) de (los|las) {cosas:texto} <comprensiones_de> {lista} {regla:texto}",
        ],
        codigo=_hay_que("none", True, plural=False),
        precedencia=POSTFIJO,
        tipo="bool",
        descripcion="Si ningún elemento de la lista cumple la regla",
        ejemplos=[
            ("si ningún número de numeros es negativo muestra bien", "if not any(numero < 0 for numero in numeros):\n    print('bien')"),
            (
                "si ninguno de los elementos de lista es negativo muestra bien",
                "if not any(elemento < 0 for elemento in lista):\n    print('bien')",
            ),
        ],
    ),
    Entrada(
        python="not any(condición for x in lista) (sin nombre)",
        formas=["(ninguno|ninguna) <comprensiones_de> {lista} {regla:texto}"],
        codigo=_hay_que("none"),
        precedencia=POSTFIJO,
        tipo="bool",
        descripcion="Si ninguno de una lista cumple la regla",
        ejemplos=[
            ("si ninguno de lista es negativo muestra bien", "if not any(elemento < 0 for elemento in lista):\n    print('bien')"),
        ],
    ),
    Entrada(
        python="any(condición for x in lista) (hay alguno)",
        formas=[
            "(hay|existe) (algun|alguno|alguna|algunos|algunas) {regla:texto} (en|entre) {lista}",
            "{lista} (tiene|tienen|lleva|llevan|contiene|incluye) (algun|alguno|alguna|algunos|algunas) {regla:texto}",
        ],
        codigo=_hay_alguno(),
        precedencia=POSTFIJO,
        tipo="bool",
        descripcion="Si hay en la lista algún elemento que cumple la regla",
        ejemplos=[
            ("si hay algún negativo en lista muestra mal", "if any(elemento < 0 for elemento in lista):\n    print('mal')"),
            (
                "si hay algún número mayor que 5 en numeros muestra hola",
                "if any(numero > 5 for numero in numeros):\n    print('hola')",
            ),
        ],
    ),
    Entrada(
        python="not any(condición for x in lista) (no hay ninguno)",
        formas=[
            "no (hay|existe) (ningun|ninguno|ninguna) {regla:texto} (en|entre) {lista}",
            "{lista} no (tiene|tienen|lleva|llevan|contiene|incluye) (ningun|ninguno|ninguna) {regla:texto}",
        ],
        codigo=_hay_alguno(negado=True),
        precedencia=POSTFIJO,
        tipo="bool",
        descripcion="Si no hay en la lista ningún elemento que cumple la regla",
        ejemplos=[
            ("si no hay ningún negativo en lista muestra bien", "if not any(elemento < 0 for elemento in lista):\n    print('bien')"),
        ],
    ),
    # --- Contar los que cumplen una regla ------------------------------------
    Entrada(
        python="sum(1 for x in lista if condición)",
        formas=[
            "(cuantos|cuantas) {cosas:texto} <comprensiones_de> {lista} {regla:texto}",
            "(cuantos|cuantas) {cosas:texto} {lista} {regla:texto}",
            "(cuenta|contar|cuentame) (los|las) {cosas:texto} <comprensiones_de> {lista} {regla:texto}",
        ],
        codigo=_contar(True),
        precedencia=POSTFIJO,
        tipo="int",
        descripcion="Cuántos elementos de una lista cumplen una regla",
        ejemplos=[
            ("muestra cuántos números de numeros son pares", "print(sum(1 for numero in numeros if numero % 2 == 0))"),
        ],
    ),
    Entrada(
        python="sum(1 for x in lista if condición) (sin nombre)",
        formas=["(cuantos|cuantas) <comprensiones_de> {lista} {regla:texto}"],
        codigo=_contar(),
        precedencia=POSTFIJO,
        tipo="int",
        descripcion="Cuántos de una lista cumplen una regla",
        ejemplos=[
            ("muestra cuántos de lista son mayores que 1", "print(sum(1 for elemento in lista if elemento > 1))"),
        ],
    ),
    Entrada(
        python="sum(1 for x in lista if condición) (con la regla delante)",
        formas=[
            "(cuantos|cuantas) {regla:texto} hay en {lista}",
            "(cuantos|cuantas) {regla:texto} (tiene|tienen|contiene|contienen) {lista}",
            "(el numero|numero|la cantidad|cantidad) de {regla:texto} (de|del|en) {lista}",
            "(cuenta|contar|cuentame) (los|las) {regla:texto} (de|del|en|que hay en) {lista}",
            "(cuenta|contar|cuentame) (cuantos|cuantas) {regla:texto} hay en {lista}",
        ],
        codigo=_contar_delante,
        precedencia=POSTFIJO,
        tipo="int",
        descripcion="Cuántos pares, positivos, mayores que algo... hay en una lista",
        ejemplos=[
            ("muestra cuántos pares hay en lista", "print(sum(1 for elemento in lista if elemento % 2 == 0))"),
            ("muestra el número de impares de numeros", "print(sum(1 for numero in numeros if numero % 2 != 0))"),
            ("muestra cuenta los pares de lista", "print(sum(1 for elemento in lista if elemento % 2 == 0))"),
        ],
    ),
    # --- Cambiar una lista en su sitio ---------------------------------------
    Entrada(
        python="lista[:] = [x for x in lista if not condición]",
        formas=[
            "<quitar> (los|las) {regla:texto} (de|del) {lista}",
            "<quitar> (todos|todas) (los|las) {regla:texto} (de|del) {lista}",
            "<quitar> (los|las|todos los|todas las) {cosas:texto} (de|del) {lista} {regla:texto}",
            "<quitar> (los|las|todos los|todas las) {cosas:texto} (de|del) {lista}",
            "<quitar> (de|del) {lista} (los|las|todos los|todas las) {regla:texto}",
        ],
        codigo=_quitar_los_que(False),
        clase="sentencia",
        descripcion="Quita de una lista todos los que cumplen una regla (los demás se quedan, en el mismo orden)",
        ejemplos=[
            ("quita los negativos de lista", "lista[:] = [elemento for elemento in lista if not elemento < 0]"),
            ("borra de numeros los mayores que 5", "numeros[:] = [numero for numero in numeros if not numero > 5]"),
            (
                "elimina las palabras de palabras que empiezan por h",
                "palabras[:] = [palabra for palabra in palabras if not palabra.startswith('h')]",
            ),
        ],
    ),
    Entrada(
        python="lista[:] = [x for x in lista if condición]",
        formas=[
            "(deja|dejar) en {lista} (solo|solamente|unicamente) (los|las) {regla:texto}",
            "(deja|dejar) (solo|solamente|unicamente) (los|las) {regla:texto} (de|del|en) {lista}",
            "(quedate|quedarse|quedarte|me quedo) [solo|solamente|unicamente] con (los|las) {regla:texto} (de|del) {lista}",
            "(quedate|quedarse|quedarte|me quedo) [solo|solamente|unicamente] con (los|las) {cosas:texto} (de|del) {lista} {regla:texto}",
            "(quedate|quedarse|quedarte|me quedo) [solo|solamente|unicamente] con (los|las) {cosas:texto} (de|del) {lista}",
            "(filtra|filtrar) {lista} (dejando|y deja|para dejar|quedandote con|y quedate con) [solo|solamente|unicamente] (los|las) {regla:texto}",
        ],
        codigo=_quitar_los_que(True),
        clase="sentencia",
        descripcion="Deja en una lista solo los que cumplen una regla (los demás se quitan)",
        ejemplos=[
            ("deja en lista solo los pares", "lista[:] = [elemento for elemento in lista if elemento % 2 == 0]"),
            ("quédate con los positivos de numeros", "numeros[:] = [numero for numero in numeros if numero > 0]"),
            (
                "filtra palabras dejando solo las que tienen más de 3 letras",
                "palabras[:] = [palabra for palabra in palabras if len(palabra) > 3]",
            ),
        ],
    ),
    Entrada(
        python="lista[:] = [x * n for x in lista]",
        formas=[
            "(multiplica|multiplicar) cada {cosa:nombre} <comprensiones_de> {lista} por {n}",
            "(multiplica|multiplicar) (todos|todas) (los|las) {cosas:texto} (de|del) {lista} por {n}",
            "(multiplica|multiplicar) por {n} cada {cosa:nombre} <comprensiones_de> {lista}",
        ],
        codigo=_cambiar_cada("*"),
        clase="sentencia",
        descripcion="Multiplica por un número cada elemento de una lista (la lista se queda cambiada)",
        ejemplos=[("multiplica cada elemento de lista por 2", "lista[:] = [elemento * 2 for elemento in lista]")],
    ),
    Entrada(
        python="lista[:] = [x / n for x in lista]",
        formas=[
            "(divide|dividir) cada {cosa:nombre} <comprensiones_de> {lista} (entre|por) {n}",
            "(divide|dividir) (todos|todas) (los|las) {cosas:texto} (de|del) {lista} (entre|por) {n}",
        ],
        codigo=_cambiar_cada("/"),
        clase="sentencia",
        descripcion="Divide entre un número cada elemento de una lista (la lista se queda cambiada)",
        ejemplos=[("divide cada número de numeros entre 2", "numeros[:] = [numero / 2 for numero in numeros]")],
    ),
    Entrada(
        python="lista[:] = [x + n for x in lista]",
        formas=[
            "(suma|sumar|añade|añadir|agrega|agregar) {n} a cada {cosa:nombre} <comprensiones_de> {lista}",
            "(suma|sumar|añade|añadir|agrega|agregar) {n} a (todos|todas) (los|las) {cosas:texto} (de|del) {lista}",
        ],
        codigo=_cambiar_cada("+"),
        clase="sentencia",
        descripcion="Suma algo a cada elemento de una lista (la lista se queda cambiada)",
        ejemplos=[
            ("suma 1 a cada elemento de lista", "lista[:] = [elemento + 1 for elemento in lista]"),
            ("añade 10 a todos los números de numeros", "numeros[:] = [numero + 10 for numero in numeros]"),
        ],
    ),
    Entrada(
        python="lista[:] = [x - n for x in lista]",
        formas=[
            "(resta|restar|quita|quitar) {n} a cada {cosa:nombre} <comprensiones_de> {lista}",
            "(resta|restar|quita|quitar) {n} a (todos|todas) (los|las) {cosas:texto} (de|del) {lista}",
        ],
        codigo=_cambiar_cada("-"),
        clase="sentencia",
        descripcion="Resta algo a cada elemento de una lista (la lista se queda cambiada)",
        ejemplos=[("resta 1 a cada número de numeros", "numeros[:] = [numero - 1 for numero in numeros]")],
    ),
    Entrada(
        python="lista[:] = [round(x) for x in lista]",
        formas=[
            "(redondea|redondear) cada {cosa:nombre} <comprensiones_de> {lista}",
            "(redondea|redondear) (todos|todas) (los|las) {cosas:texto} (de|del) {lista}",
        ],
        codigo=_cambiar_cada(funcion="round"),
        clase="sentencia",
        descripcion="Redondea cada número de una lista (la lista se queda cambiada)",
        ejemplos=[("redondea cada número de numeros", "numeros[:] = [round(numero) for numero in numeros]")],
    ),
    Entrada(
        python="lista[:] = [x.upper() for x in lista]",
        formas=[
            "(pon|poner|pasa|pasar|convierte|convertir|transforma|transformar) cada {cosa:nombre} <comprensiones_de> {lista} {regla:texto}",
            "(pon|poner|pasa|pasar|convierte|convertir|transforma|transformar) (todos|todas) (los|las) {cosas:texto} (de|del) {lista} {regla:texto}",
        ],
        codigo=_cambiar_cada(),
        clase="sentencia",
        descripcion="Cambia cada elemento de una lista: en mayúsculas, en minúsculas... (la lista se queda cambiada)",
        ejemplos=[
            ("pon cada palabra de palabras en mayúsculas", "palabras[:] = [palabra.upper() for palabra in palabras]"),
            ("pasa todas las frutas de frutas a minúsculas", "frutas[:] = [fruta.lower() for fruta in frutas]"),
        ],
    ),
    Entrada(
        python="lista[:] = [x ** 2 for x in lista]",
        formas=[
            "(eleva|elevar) cada {cosa:nombre} <comprensiones_de> {lista} al cuadrado",
            "(eleva|elevar) cada {cosa:nombre} <comprensiones_de> {lista} al cubo",
            "(eleva|elevar) cada {cosa:nombre} <comprensiones_de> {lista} (a|a la potencia|a la potencia de) {n}",
            "(eleva|elevar) (todos|todas) (los|las) {cosas:texto} (de|del) {lista} al cuadrado",
            "(eleva|elevar) (todos|todas) (los|las) {cosas:texto} (de|del) {lista} al cubo",
        ],
        codigo=_elevar_cada,
        clase="sentencia",
        descripcion="Eleva cada número de una lista al cuadrado, al cubo... (la lista se queda cambiada)",
        ejemplos=[
            ("eleva cada número de numeros al cuadrado", "numeros[:] = [numero ** 2 for numero in numeros]"),
            ("eleva cada elemento de lista a 3", "lista[:] = [elemento ** 3 for elemento in lista]"),
        ],
    ),
    Entrada(
        python="lista[:] = [len(x) for x in lista]",
        formas=[
            "(cambia|cambiar|sustituye|sustituir|reemplaza|reemplazar) cada {cosa:nombre} <comprensiones_de> {lista} por (su|sus) {regla:texto}",
            "(cambia|cambiar|sustituye|sustituir|reemplaza|reemplazar) (todos|todas) (los|las) {cosas:texto} (de|del) {lista} por (su|sus) {regla:texto}",
        ],
        codigo=_cambiar_cada(dato=True),
        clase="sentencia",
        descripcion="Cambia cada elemento de una lista por algo suyo: su largo, su doble... (la lista se queda cambiada)",
        ejemplos=[("cambia cada palabra de palabras por su largo", "palabras[:] = [len(palabra) for palabra in palabras]")],
    ),
]
