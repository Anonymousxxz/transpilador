"""Listas, tuplas, diccionarios y conjuntos.

El elemento 2, el primero, los 3 últimos, del 2 al 4; añadir, quitar,
cambiar, contar, quitar repetidos; claves y valores; uniones y comunes...
Las posiciones se cuentan como las personas: el primero es el 1.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from ..formas import RELLENO, definir_macros_py
from ..lexico import NUMERO, PALABRA, TEXTO, nombre_python
from ...normalizar import normalizar
from ..nodos import Destino, Nodo, Resultado
from . import COMPARACION, POSTFIJO, Entrada

CATEGORIA = "Listas y colecciones"
DICCIONARIOS = "Diccionarios"
CONJUNTOS = "Conjuntos"

Valores = Dict[str, Any]
_NO_COLECCION = ("int", "float", "bool", "none", "func", "modulo")
#: Tipos a los que se les puede sacar un trozo («los 2 primeros»).
_SECUENCIAS = (None, "list", "str", "tuple", "range")
#: «una lista...», «un grupo...»: algo nuevo, no una variable que ya existe.
_INDEFINIDOS = frozenset(["un", "una", "unos", "unas"])
#: Palabras que, en «cuántos ... hay en», piden el largo y no contar algo.
_CANTIDADES = frozenset(
    "elementos elemento cosas cosa valores valor datos dato letras letra caracteres caracter palabras numeros "
    "veces claves lineas items".split()
)

definir_macros_py(
    {
        # Como <quitar>, pero sin «saca» (que además devuelve lo que saca).
        "colecciones_borrar": [
            "quita", "quitar", "quitale", "elimina", "eliminar", "eliminale", "borra", "borrar", "borrale",
            "suprime", "suprimir",
        ],
        "colecciones_insertar": ["inserta", "insertar", "intercala", "intercalar", "coloca", "colocar"],
        # «crea una lista llamada compra...»
        "colecciones_crear": ["crea", "crear", "declara", "declarar", "define", "definir", "haz", "hacer"],
        "colecciones_llamada": [
            "llamada", "llamado", "que se llame", "que se llama", "de nombre", "con el nombre", "con nombre",
        ],
        "colecciones_juntar": [
            "junta", "juntar", "une", "unir", "concatena", "concatenar", "encadena", "encadenar", "combina",
            "combinar", "mezcla", "mezclar", "fusiona", "fusionar",
        ],
        "colecciones_convertir": ["convierte", "convertir", "pasa", "pasar", "transforma", "transformar"],
        "colecciones_cambiar": ["cambia", "cambiar", "sustituye", "sustituir", "reemplaza", "reemplazar"],
    }
)

#: Posiciones con nombre (contando desde 1, como las personas).
ORDINALES = {
    "primero": 1, "primera": 1, "primer": 1, "segundo": 2, "segunda": 2, "tercero": 3, "tercera": 3,
    "tercer": 3, "cuarto": 4, "cuarta": 4, "quinto": 5, "quinta": 5, "sexto": 6, "sexta": 6, "septimo": 7,
    "septima": 7, "octavo": 8, "octava": 8, "noveno": 9, "novena": 9, "decimo": 10, "decima": 10,
    "ultimo": -1, "ultima": -1, "penultimo": -2, "penultima": -2, "antepenultimo": -3, "antepenultima": -3,
}
#: Lo que puede ir detrás de un ordinal: «el primer elemento», «la última letra».
_TRAS_ORDINAL = "[elemento|valor|numero|dato|lugar|letra|caracter]"
_OTROS_ORDINALES = (
    "cuarto|cuarta|quinto|quinta|sexto|sexta|septimo|septima|octavo|octava|noveno|novena|decimo|decima|"
    "antepenultimo|antepenultima"
)


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def _limpio(n: Nodo) -> bool:
    """Un valor de verdad: no es un texto suelto ni una comparación."""
    return not n.desconocido and not n.comparacion


def _secuencia(x: Nodo) -> bool:
    """Algo con posiciones: una lista, un texto, una tupla..."""
    return _limpio(x) and x.tipo in _SECUENCIAS


def _coleccion(x: Nodo) -> bool:
    return _limpio(x) and x.tipo not in _NO_COLECCION


def _entero(n: Nodo) -> bool:
    """Un número entero (escrito tal cual o una variable que puede serlo)."""
    if not _limpio(n):
        return False
    if n.es_literal:
        return isinstance(n.valor, int) and not isinstance(n.valor, bool)
    return n.tipo in (None, "int")


def _posicion_valida(n: Nodo, p: Any) -> bool:
    valor = p.entero(n)
    return _entero(n) and (valor is None or valor > 0)


def _indice(n: Nodo, p: Any) -> str:
    """Posición de persona (desde 1) → índice de Python (desde 0)."""
    valor = p.entero(n)
    if valor is not None:
        return repr(valor - 1 if valor > 0 else valor)
    return p.desplazar(n, -1)


def _inicio_trozo(n: Nodo, p: Any) -> str:
    """Dónde empieza un trozo que empieza en la posición ``n`` («desde el 2» → 1)."""
    valor = p.entero(n)
    if valor == 1:
        return ""
    return _indice(n, p)


def _trozo(x: Nodo, p: Any, desde: str, hasta: str, de: Sequence[Nodo] = (), paso: str = "") -> Nodo:
    partes = "%s:%s" % (desde, hasta)
    if paso:
        partes += ":" + paso
    tipo = x.tipo if x.tipo in ("list", "str", "tuple", "range") else None
    return p.nodo("%s[%s]" % (p.envolver(x), partes), tipo, [x] + list(de))


def _sin_articulos(texto: str) -> str:
    palabras = texto.split()
    while len(palabras) > 1 and normalizar(palabras[0]) in RELLENO:
        palabras.pop(0)
    return " ".join(palabras)


def _palabra(n: Nodo, p: Any) -> str:
    """Cómo se escribió un nombre de variable («la edad» → «edad»)."""
    return _sin_articulos(p.texto_original(n.inicio, n.fin))


def _clave_dicha(k: Nodo, p: Any) -> Optional[str]:
    """Código de una clave de diccionario dicha con palabras: «la edad» → ``'edad'``.

    Una variable que se sabe qué guarda (un número, una lista...) se toma por
    su nombre, como en «la edad de persona». Una variable sin tipo conocido
    (la de un bucle, un parámetro, algo pedido al usuario) se usa tal cual.
    """
    if k.comparacion:
        return None
    if k.desconocido:
        return repr(_sin_articulos(str(k.valor))) if isinstance(k.valor, str) else None
    if k.es_literal:
        return k.codigo
    if k.nombre_simple and k.codigo == k.nombre_simple:
        if k.tipo is None or k.nombre_simple in p.sim.bucles:
            return k.codigo
        return repr(_palabra(k, p))
    return k.codigo


def _clave_que_haya(k: Nodo, donde: str, p: Any) -> Optional[str]:
    """La clave que se busca o se quita en el diccionario ``donde`` (no la que se crea).

    Si la palabra es también una variable («quita nombre de agenda», con
    «nombre» guardando «Ana»), se decide al ejecutarlo: la palabra misma si
    el diccionario tiene esa clave («el nombre de persona») y, si no, lo que
    guarda la variable (la entrada de Ana en la agenda).
    """
    clave = _clave_dicha(k, p)
    if clave is None:
        return None
    if k.nombre_simple and k.codigo == k.nombre_simple and not k.es_literal and not k.desconocido:
        if k.nombre_simple not in p.sim.bucles and k.tipo in (None,) + _SIRVE_DE_CLAVE:
            palabra = _palabra(k, p)
            vivo = p.sim.ns.get(donde) if donde.isidentifier() else None
            if isinstance(vivo, dict) and palabra in vivo:
                return repr(palabra)  # ya se ve que el diccionario tiene esa clave
            return "_es.clave(%s, %r, %s)" % (donde, palabra, k.codigo)
    return clave


def _objetivo(x: Union[Destino, Nodo], p: Any) -> Tuple[str, Optional[str], Tuple[str, ...], bool]:
    """(código, tipo, nombres simples, ¿no sirve?) de lo que se va a cambiar."""
    if isinstance(x, Destino):
        return x.codigo, x.tipo, tuple(x.nombres), bool(x.nuevos)
    simples = (x.nombre_simple,) if x.nombre_simple and x.codigo == x.nombre_simple else ()
    return p.envolver(x), x.tipo, simples, not _limpio(x)


def _valor_en(p: Any, i: int, j: int) -> Optional[Nodo]:
    """El valor escrito entre las piezas ``i`` y ``j`` (una expresión o un texto)."""
    if i >= j:
        return None
    n = p.expresion_completa(i, j)
    if n is not None and not n.dudoso and not n.desconocido:
        return n
    return p.plantilla(i, j)


def _pares_limpios(pares: Sequence[Tuple[Nodo, Nodo]], p: Any) -> Optional[List[Tuple[str, Nodo]]]:
    """Pares (código de la clave, valor); «la ciudad Madrid» → ('ciudad', 'Madrid')."""
    resultado: List[Tuple[str, Nodo]] = []
    for clave, valor in pares:
        if clave.es_literal and isinstance(clave.valor, str) and normalizar(clave.valor) in RELLENO:
            i, j = valor.inicio, valor.fin
            if not (0 <= i < j <= p.n) or j - i < 2:
                return None
            t = p.t[i]
            if t.tipo == PALABRA:
                codigo_clave = repr(t.original)
            elif t.tipo in (TEXTO, NUMERO):
                nodo_clave = p.expresion_completa(i, i + 1)
                if nodo_clave is None:
                    return None
                codigo_clave = nodo_clave.codigo
            else:
                return None
            nuevo = _valor_en(p, i + 1, j)
            if nuevo is None:
                return None
            resultado.append((codigo_clave, nuevo))
            continue
        resultado.append((clave.codigo, valor))
    return resultado


def _asignar(destino: str, nombres: Sequence[str], codigo: str, tipo: Optional[str] = None) -> Resultado:
    """Una asignación que vuelve a guardar en una variable que ya existía."""
    define = [(nombres[0], tipo)] if len(nombres) == 1 and destino == nombres[0] else []
    return Resultado(codigo, define=define, asigna=list(nombres))


def _como_conjunto(x: Nodo, p: Any) -> str:
    return p.envolver(x) if x.tipo == "set" else "set(%s)" % x.codigo


def _raras(nodos: Sequence[Nodo], textos: Sequence[Nodo] = ()) -> Tuple[str, ...]:
    """Palabras desconocidas de los hijos, sin contar los textos que van ahí a propósito.

    En «cuántas veces está pera en frutas» o «una lista con 3 veces hola», la
    palabra suelta es el texto que se quiere: no es una palabra que no se
    entienda (y así «muestra» no convierte toda la frase en un texto).
    """
    resultado: Tuple[str, ...] = ()
    for n in nodos:
        resultado += n.desconocidas
    for n in textos:
        if not n.desconocido:
            resultado += n.desconocidas
    return resultado


def _texto_a_proposito(v: Valores, *huecos: str) -> None:
    """Lo mismo para las órdenes: «mete amarillo en colores» (el texto es lo que se mete)."""
    for hueco in huecos:
        x = v.get(hueco)
        if isinstance(x, Nodo) and x.desconocido and x.desconocidas:
            v[hueco] = x.con(desconocidas=())


# ---------------------------------------------------------------------------
# Posiciones
# ---------------------------------------------------------------------------


def _elemento(v: Valores, p: Any) -> Optional[Nodo]:
    lista: Nodo = v["l"]
    n: Nodo = v["n"]
    if lista.tipo in _NO_COLECCION + ("dict", "set") or lista.desconocido or n.desconocido:
        return None
    if n.tipo in ("str", "list", "dict", "set", "tuple", "float", "bool") or n.comparacion:
        return None
    if p.entero(n) == 0:
        return None
    return p.nodo("%s[%s]" % (p.envolver(lista), _indice(n, p)), None, [lista, n])


def _ordinal(posicion: int):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        lista: Nodo = v["l"]
        if lista.tipo in _NO_COLECCION + ("dict", "set") or lista.desconocido:
            return None
        indice = posicion - 1 if posicion > 0 else posicion
        return p.nodo("%s[%d]" % (p.envolver(lista), indice), None, [lista])

    return codigo


def _ordinal_escrito(p: Any) -> Optional[int]:
    """La posición del ordinal escrito en la orden actual («el quinto» → 5)."""
    inicio, fin = p.actual
    for k in range(inicio, min(fin, p.n)):
        if p.t[k].tipo == PALABRA and p.t[k].clave in ORDINALES:
            return ORDINALES[p.t[k].clave]
    return None


def _ordinal_dicho(v: Valores, p: Any) -> Optional[Nodo]:
    posicion = _ordinal_escrito(p)
    if posicion is None:
        return None
    return _ordinal(posicion)(v, p)


# ---------------------------------------------------------------------------
# Añadir
# ---------------------------------------------------------------------------


def _con_separadores(x: Nodo, p: Any) -> bool:
    """¿Lleva «y» o comas dentro? («pera y uva», «a y b»: son dos cosas, no una)."""
    if x.es_literal and not x.desconocido or not (0 <= x.inicio < x.fin <= p.n):
        return False
    from .clases import un_solo_objeto  # aquí, para no importarse en círculo

    if un_solo_objeto(x, p):
        return False  # «un Producto con nombre pan y precio 2» es una sola cosa
    return any(p.t[k].tipo != TEXTO and p.t[k].clave in (",", "y", "e") for k in range(x.inicio + 1, x.fin - 1))


def _anadir(v: Valores, p: Any) -> Optional[Resultado]:
    """«añade 3 a lista» → ``lista.append(3)`` (o ``.add`` en un conjunto)."""
    codigo, tipo, nombres, no_sirve = _objetivo(v["l"], p)
    x: Nodo = v["x"]
    if no_sirve:
        return None
    if tipo in (None, "list", "set") and _con_separadores(x, p):
        return None  # «añade pera y uva a frutas»: son dos, lo hace «extend»
    if tipo in ("int", "float"):
        return Resultado("%s += %s" % (codigo, x.codigo), asigna=list(nombres))
    if tipo == "str":
        return Resultado("%s += %s" % (codigo, p.texto_de(x)), asigna=list(nombres))
    if tipo == "dict":
        if x.tipo == "dict" and _limpio(x):
            return Resultado("%s.update(%s)" % (codigo, x.codigo))  # «añade d a persona»
        return None
    if tipo in ("bool", "none", "func", "modulo", "tuple", "range", "clase", "objeto"):
        return None
    if x.suelta:
        return None  # «añade 4, 5 y 6 a lista» son varios: lo hace «extend»
    if tipo in ("list", "set"):
        _texto_a_proposito(v, "x")
    if tipo == "set":
        if x.tipo in ("set", "list") and _limpio(x):
            return Resultado("%s.update(%s)" % (codigo, x.codigo))
        return Resultado("%s.add(%s)" % (codigo, x.codigo))
    return Resultado("%s.append(%s)" % (codigo, x.codigo))


def _anadir_varios(v: Valores, p: Any) -> Optional[Resultado]:
    """«añade 4, 5 y 6 a lista» → ``lista.extend([4, 5, 6])`` (``update`` en un conjunto)."""
    codigo, tipo, _, no_sirve = _objetivo(v["l"], p)
    elementos = list(v["xs"])
    if tipo not in (None, "list", "set") or no_sirve or len(elementos) < 2:
        return None
    if any(e.comparacion or e.suelta for e in elementos):
        return None
    if tipo in ("list", "set"):
        # «añade pan y leche a compra»: los textos son lo que se añade.
        v["xs"] = [e.con(desconocidas=()) if e.desconocido else e for e in elementos]
    metodo = "update" if tipo == "set" else "extend"
    return Resultado("%s.%s([%s])" % (codigo, metodo, ", ".join(e.codigo for e in elementos)))


def _anadir_todo(v: Valores, p: Any) -> Optional[Resultado]:
    """«añade a lista los de numeros» → ``lista.extend(numeros)``; en un diccionario, ``update``."""
    codigo, tipo, _, no_sirve = _objetivo(v["l"], p)
    otro: Nodo = v["o"]
    if no_sirve or not _coleccion(otro):
        return None
    if tipo == "list":
        return Resultado("%s.extend(%s)" % (codigo, otro.codigo))
    if tipo in ("dict", "set") and otro.tipo in (None, "dict", "set", "list", "tuple"):
        if tipo == "dict" and otro.tipo in ("set", "list", "tuple"):
            return None
        return Resultado("%s.update(%s)" % (codigo, otro.codigo))
    return None


def _anadir_si_falta(v: Valores, p: Any) -> Optional[Resultado]:
    """«añade 3 a lista si no está» → solo si todavía no está."""
    codigo, tipo, _, no_sirve = _objetivo(v["l"], p)
    x: Nodo = v["x"]
    if no_sirve or x.suelta or tipo not in (None, "list", "set"):
        return None
    _texto_a_proposito(v, "x")
    if tipo == "set":
        return Resultado("%s.add(%s)" % (codigo, x.codigo))
    return Resultado("if %s not in %s: %s.append(%s)" % (p.envolver(x), codigo, codigo, x.codigo))


def _insertar(posicion: Optional[int]):
    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        destino: Destino = v["l"]
        x: Nodo = v["x"]
        if destino.tipo not in (None, "list") or destino.nuevos or x.comparacion:
            return None
        if posicion is None:
            n: Nodo = v["n"]
            if not _posicion_valida(n, p):
                return None
            indice = _indice(n, p)
        else:
            indice = str(posicion)
        _texto_a_proposito(v, "x")
        return Resultado("%s.insert(%s, %s)" % (destino.codigo, indice, x.codigo))

    return codigo


# ---------------------------------------------------------------------------
# Quitar
# ---------------------------------------------------------------------------


def _quitar(v: Valores, p: Any) -> Optional[Resultado]:
    """«quita 3 de lista» → ``lista.remove(3)``; en un diccionario, borra la clave."""
    destino: Destino = v["l"]
    x: Nodo = v["x"]
    if x.suelta or (destino.tipo in (None, "list", "set", "dict") and _con_separadores(x, p)):
        return None  # «quita pera y uva de frutas»: son dos (lo hace «_quitar_varios»)
    if destino.tipo in ("int", "float"):
        return Resultado("%s -= %s" % (destino.codigo, x.codigo), asigna=list(destino.nombres))
    if destino.tipo == "dict":
        clave = _clave_que_haya(x, destino.codigo, p)
        if clave is None:
            return None
        return Resultado("%s.pop(%s, None)" % (destino.codigo, clave))
    if destino.tipo == "set":
        return Resultado("%s.discard(%s)" % (destino.codigo, x.codigo))
    if destino.tipo == "str":
        return Resultado(
            "%s = %s.replace(%s, '')" % (destino.codigo, destino.codigo, x.codigo), asigna=list(destino.nombres)
        )
    if destino.nuevos or destino.tipo in ("bool", "none", "func", "modulo", "tuple", "range"):
        return None
    return Resultado("%s.remove(%s)" % (destino.codigo, x.codigo))


def _quitar_de(v: Valores, p: Any) -> Optional[Resultado]:
    """«quita de lista el 2»: diciendo antes de dónde, solo en listas, conjuntos y diccionarios.

    En un texto («quita de texto las vocales») no se sabe qué se quiere quitar.
    """
    destino: Destino = v["l"]
    if destino.tipo not in (None, "list", "set", "dict"):
        return None
    return _quitar(v, p)


def _quitar_varios(v: Valores, p: Any) -> Optional[Resultado]:
    """«quita pera y uva de frutas» → se quitan los dos (sin fallar si alguno no está)."""
    destino: Destino = v["l"]
    elementos = list(v["xs"])
    if destino.nuevos or destino.tipo not in (None, "list", "set", "dict") or len(elementos) < 2:
        return None
    if any(e.comparacion or e.suelta for e in elementos):
        return None
    v["xs"] = elementos = [e.con(desconocidas=()) if e.desconocido else e for e in elementos]
    if destino.tipo == "dict":
        claves = [_clave_que_haya(e, destino.codigo, p) for e in elementos]
        if any(c is None for c in claves):
            return None
        return Resultado("for _k in [%s]: %s.pop(_k, None)" % (", ".join(claves), destino.codigo))  # type: ignore[arg-type]
    lista = "[%s]" % ", ".join(e.codigo for e in elementos)
    if destino.tipo == "set":
        return Resultado("%s.difference_update(%s)" % (destino.codigo, lista))
    return Resultado("%s[:] = [_x for _x in %s if _x not in %s]" % (destino.codigo, destino.codigo, lista))


def _indice_dicho(p: Any, x: Nodo) -> Optional[str]:
    """El índice de Python de una posición dicha con palabras.

    «el primero» → ``0``, «el último» → ``-1``, «el elemento 3» → ``2``,
    «el 2» → ``1``, «el elemento i» → ``i - 1``.
    """
    i, j = x.inicio, x.fin
    if not (0 <= i < j <= p.n):
        return None
    while i < j and p.t[i].tipo == PALABRA and p.t[i].clave in RELLENO:
        i += 1
    if i >= j:
        return None
    if p.t[i].tipo == PALABRA and p.t[i].clave in ORDINALES:
        resto = [t.clave for t in p.t[i + 1:j]]
        if resto and resto not in (["elemento"], ["valor"], ["numero"], ["dato"]):
            return None
        posicion = ORDINALES[p.t[i].clave]
        return repr(posicion - 1 if posicion > 0 else posicion)
    if p.t[i].tipo == PALABRA and p.t[i].clave in ("elemento", "posicion", "valor", "numero", "lugar"):
        i += 1
        if i < j and p.t[i].tipo == PALABRA and p.t[i].clave == "numero":
            i += 1
    if i >= j or any(t.tipo == PALABRA and t.clave in ("de", "del") for t in p.t[i:j]):
        return None
    n = p.expresion_completa(i, j)
    if n is None or not _posicion_valida(n, p):
        return None
    return _indice(n, p)


def _intercambiar(v: Valores, p: Any) -> Optional[Resultado]:
    """«intercambia el primero y el último de lista» → ``lista[0], lista[-1] = lista[-1], lista[0]``."""
    destino: Destino = v["l"]
    if destino.nuevos or destino.tipo not in (None, "list"):
        return None
    a = _indice_dicho(p, v["a"])
    b = _indice_dicho(p, v["b"])
    if a is None or b is None or a == b:
        return None
    l = destino.codigo
    return Resultado("%s[%s], %s[%s] = %s[%s], %s[%s]" % (l, a, l, b, l, b, l, a))


def _quitar_clave(v: Valores, p: Any) -> Optional[Resultado]:
    destino: Destino = v["d"]
    if destino.nuevos or destino.tipo not in (None, "dict"):
        return None
    clave = _clave_que_haya(v["k"], destino.codigo, p)
    if clave is None:
        return None
    return Resultado("%s.pop(%s, None)" % (destino.codigo, clave))


def _sacar(indice: str):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        lista: Nodo = v["l"]
        if lista.tipo not in (None, "list") or lista.desconocido:
            return None
        return p.nodo("%s.pop(%s)" % (p.envolver(lista), indice), None, [lista])

    return codigo


def _sacar_posicion(v: Valores, p: Any) -> Optional[Nodo]:
    lista: Nodo = v["l"]
    n: Nodo = v["n"]
    if lista.tipo not in (None, "list") or not _limpio(lista) or not _posicion_valida(n, p):
        return None
    return p.nodo("%s.pop(%s)" % (p.envolver(lista), _indice(n, p)), None, [lista, n])


def _borrar_en(indice: Optional[str]):
    """«quita el último de lista» (sin enseñarlo): ``lista.pop()``."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        destino: Destino = v["l"]
        if destino.nuevos or destino.tipo not in (None, "list"):
            return None
        if indice is None:
            n: Nodo = v["n"]
            if not _posicion_valida(n, p):
                return None
            donde = _indice(n, p)
        else:
            donde = indice
        return Resultado("%s.pop(%s)" % (destino.codigo, donde))

    return codigo


def _borrar_ordinal(v: Valores, p: Any) -> Optional[Resultado]:
    posicion = _ordinal_escrito(p)
    if posicion is None:
        return None
    return _borrar_en(repr(posicion - 1 if posicion > 0 else posicion))(v, p)


def _borrar_trozo(cual: str):
    """«quita los 2 primeros de lista» → ``del lista[:2]`` (en un texto, se guarda el resto)."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        destino: Destino = v["l"]
        if destino.nuevos or destino.tipo not in (None, "list", "str"):
            return None
        if cual == "entre":
            a: Nodo = v["a"]
            b: Nodo = v["b"]
            if not (_posicion_valida(a, p) and _posicion_valida(b, p)):
                return None
            trozo, resto = "%s:%s" % (_inicio_trozo(a, p), b.codigo), None
            if destino.tipo == "str":
                resto = "%s[:%s] + %s[%s:]" % (
                    destino.codigo, _indice(a, p), destino.codigo, b.codigo,
                )
        else:
            n: Nodo = v["n"]
            if not _entero(n):
                return None
            if cual == "primeros":
                trozo = ":%s" % n.codigo
                resto = "%s[%s:]" % (destino.codigo, n.codigo)
            else:
                trozo = "-%s:" % p.envolver(n)
                resto = "%s[:-%s]" % (destino.codigo, p.envolver(n))
        if destino.tipo == "str":
            return _asignar(destino.codigo, destino.nombres, "%s = %s" % (destino.codigo, resto), "str")
        return Resultado("del %s[%s]" % (destino.codigo, trozo))

    return codigo


def _quitar_repetidos(v: Valores, p: Any) -> Optional[Resultado]:
    destino: Destino = v["l"]
    if destino.nuevos or destino.tipo not in (None, "list", "str"):
        return None
    if destino.tipo == "str":
        codigo = "%s = ''.join(dict.fromkeys(%s))" % (destino.codigo, destino.codigo)
        return _asignar(destino.codigo, destino.nombres, codigo, "str")
    return Resultado("%s[:] = list(dict.fromkeys(%s))" % (destino.codigo, destino.codigo))


def _quitar_todos(v: Valores, p: Any) -> Optional[Resultado]:
    """«quita todos los 2 de lista»; «quita todos los elementos de lista» la vacía."""
    destino: Destino = v["l"]
    x: Nodo = v["x"]
    if destino.nuevos or destino.tipo not in (None, "list", "set", "str", "dict"):
        return None
    if x.desconocido and isinstance(x.valor, str) and normalizar(x.valor) in _CANTIDADES:
        return Resultado("%s.clear()" % destino.codigo) if destino.tipo != "str" else None
    if not _limpio(x) and not x.desconocido:
        return None
    if destino.tipo == "dict":
        return None
    if destino.tipo == "set":
        return Resultado("%s.discard(%s)" % (destino.codigo, x.codigo))
    if destino.tipo == "str":
        codigo = "%s = %s.replace(%s, '')" % (destino.codigo, destino.codigo, x.codigo)
        return _asignar(destino.codigo, destino.nombres, codigo, "str")
    return Resultado("%s[:] = [_x for _x in %s if _x != %s]" % (destino.codigo, destino.codigo, p.envolver(x)))


def _metodo_lista(metodo: str, argumentos: str = ""):
    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        destino: Destino = v["l"]
        if destino.nuevos or destino.tipo not in (None, "list", "dict", "set"):
            return None
        if metodo in ("sort", "reverse") and destino.tipo not in (None, "list"):
            return None
        return Resultado("%s.%s(%s)" % (destino.codigo, metodo, argumentos))

    return codigo


def _invertir(v: Valores, p: Any) -> Optional[Resultado]:
    destino: Destino = v["l"]
    if destino.nuevos:
        return None
    if destino.tipo == "str":
        return Resultado("%s = %s[::-1]" % (destino.codigo, destino.codigo), asigna=list(destino.nombres))
    if destino.tipo not in (None, "list"):
        return None
    return Resultado("%s.reverse()" % destino.codigo)


# ---------------------------------------------------------------------------
# Cambiar
# ---------------------------------------------------------------------------


def _cambiar_por(v: Valores, p: Any) -> Optional[Resultado]:
    """«cambia el elemento 2 de lista por 7» → ``lista[1] = 7``."""
    destino: Destino = v["d"]
    x: Nodo = v["x"]
    if destino.nuevos or not destino.codigo or "," in destino.codigo and destino.tipo == "tuple":
        return None
    if destino.tipo in ("func", "modulo", "clase"):
        return None
    codigo = "%s = %s" % (destino.codigo, x.codigo)
    return _asignar(destino.codigo, destino.nombres, codigo, x.tipo)


def _cambiar_en_lista(v: Valores, p: Any) -> Optional[Resultado]:
    """«cambia 2 por 7 en lista» → todos los 2 pasan a ser 7."""
    destino: Destino = v["l"]
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if destino.nuevos or destino.tipo != "list":
        return None
    return Resultado(
        "%s[:] = [%s if _x == %s else _x for _x in %s]" % (destino.codigo, b.codigo, p.envolver(a), destino.codigo)
    )


# ---------------------------------------------------------------------------
# Contar y buscar
# ---------------------------------------------------------------------------


def _contar(v: Valores, p: Any) -> Optional[Nodo]:
    """«cuántas veces está 2 en lista» → ``lista.count(2)``."""
    x: Nodo = v["x"]
    y: Nodo = v["y"]
    if not _limpio(x) or x.tipo not in (None, "list", "str", "tuple"):
        return None
    if y.tipo == "range" or y.comparacion:
        return None
    if y.desconocido and isinstance(y.valor, str) and normalizar(y.valor) in _CANTIDADES:
        return None  # «cuántos elementos hay en lista» es el largo, no contar
    elemento = y.codigo
    hijos = [x, y]
    if x.tipo == "str" and y.nombre_simple and y.codigo == y.nombre_simple and y.tipo not in (None, "str"):
        # «cuántas a hay en texto» con una variable «a» que es un número: la letra.
        elemento = repr(_palabra(y, p))
        hijos = [x]
    return p.nodo("%s.count(%s)" % (p.envolver(x), elemento), "int", hijos, desconocidas=_raras([x], [y]))


def _contar_tiene(v: Valores, p: Any) -> Optional[Nodo]:
    """«cuántos 2 tiene lista» → ``lista.count(2)``.

    Solo con un valor escrito tal cual (o una lista que se sabe que lo es):
    «cuántos años tiene Ana» o «cuántas letras tiene nombre» son otra cosa.
    """
    x: Nodo = v["x"]
    y: Nodo = v["y"]
    if y.desconocido or not (y.es_literal or x.tipo in ("list", "tuple")):
        return None
    return _contar(v, p)


def _posicion(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    lista: Nodo = v["l"]
    if lista.tipo in _NO_COLECCION + ("dict", "set") or not _limpio(lista) or x.comparacion:
        return None
    if lista.tipo == "str" and p.t[p.actual[0]].clave == "en":
        return None  # «en qué posición aparece la o en texto» ya lo dicen los textos
    return p.nodo("_es.posicion(%s, %s)" % (lista.codigo, x.codigo), "int", [x, lista], desconocidas=_raras([lista], [x]))


def _posiciones(v: Valores, p: Any) -> Optional[Nodo]:
    """Todas las posiciones (desde 1) donde aparece algo."""
    x: Nodo = v["x"]
    lista: Nodo = v["l"]
    if not _secuencia(lista):
        return None
    return p.nodo(
        "[_i + 1 for _i, _x in enumerate(%s) if _x == %s]" % (lista.codigo, p.envolver(x)), "list", [x, lista]
    )


def _mas_repetido(funcion: str):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        lista: Nodo = v["l"]
        if not _limpio(lista) or lista.tipo not in (None, "list", "tuple", "str"):
            return None
        return p.nodo("%s(%s, key=%s.count)" % (funcion, lista.codigo, p.envolver(lista)), None, [lista])

    return codigo


def _cuantos_distintos(v: Valores, p: Any) -> Optional[Nodo]:
    lista: Nodo = v["l"]
    if not _coleccion(lista):
        return None
    return p.nodo("len(set(%s))" % lista.codigo, "int", [lista])


def _tiene_repetidos(negado: bool):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        lista: Nodo = v["l"]
        if not _limpio(lista) or lista.tipo not in (None, "list", "tuple", "str"):
            return None
        operador = "==" if negado else "!="
        texto = "len(%s) %s len(set(%s))" % (lista.codigo, operador, lista.codigo)
        return p.nodo(texto, "bool", [lista], sujeto=lista, comparacion="repetidos")

    return codigo


# ---------------------------------------------------------------------------
# Trozos (contando desde 1)
# ---------------------------------------------------------------------------


def _primeros(v: Valores, p: Any) -> Optional[Nodo]:
    """«los 2 primeros de lista» → ``lista[:2]``."""
    x: Nodo = v["x"]
    n: Nodo = v["n"]
    if not _secuencia(x) or not _entero(n):
        return None
    return _trozo(x, p, "", n.codigo, [n])


def _ultimos(v: Valores, p: Any) -> Optional[Nodo]:
    """«los 2 últimos de lista» → ``lista[-2:]``."""
    x: Nodo = v["x"]
    n: Nodo = v["n"]
    if not _secuencia(x) or not _entero(n):
        return None
    return _trozo(x, p, "-" + p.envolver(n), "", [n])


def _con_indefinido(x: Nodo, p: Any) -> bool:
    """«una lista del 1 al 10» habla de una lista nueva, no de la variable «lista»."""
    return 0 <= x.inicio < p.n and p.t[x.inicio].tipo == PALABRA and p.t[x.inicio].clave in _INDEFINIDOS


def _entre_posiciones(v: Valores, p: Any) -> Optional[Nodo]:
    """«del 2 al 4 de lista» → ``lista[1:4]`` (los dos incluidos)."""
    x: Nodo = v["x"]
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if not _secuencia(x) or x.tipo == "range" or not _posicion_valida(a, p) or not _posicion_valida(b, p):
        return None
    if _con_indefinido(x, p):
        return None
    return _trozo(x, p, _inicio_trozo(a, p), b.codigo, [a, b])


def _desde_posicion(v: Valores, p: Any) -> Optional[Nodo]:
    """«lista desde el 2» → ``lista[1:]``."""
    x: Nodo = v["x"]
    n: Nodo = v["n"]
    if not _secuencia(x) or x.tipo == "range" or not _posicion_valida(n, p) or _con_indefinido(x, p):
        return None
    return _trozo(x, p, _indice(n, p), "", [n])


def _hasta_posicion(v: Valores, p: Any) -> Optional[Nodo]:
    """«lista hasta el 3» → ``lista[:3]``."""
    x: Nodo = v["x"]
    n: Nodo = v["n"]
    if not _secuencia(x) or x.tipo == "range" or not _posicion_valida(n, p) or _con_indefinido(x, p):
        return None
    return _trozo(x, p, "", n.codigo, [n])


def _sigue_de(p: Any) -> bool:
    """¿Va un «de» justo detrás? («x menos el primero de lista» es una resta)."""
    _, fin = p.actual
    return fin < p.n and p.t[fin].tipo == PALABRA and p.t[fin].clave in ("de", "del")


def _sin_primero(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if not _secuencia(x) or x.tipo == "range" or _sigue_de(p):
        return None
    return _trozo(x, p, "1", "")


def _sin_ultimo(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if not _secuencia(x) or x.tipo == "range" or _sigue_de(p):
        return None
    return _trozo(x, p, "", "-1")


def _sin_primeros(v: Valores, p: Any) -> Optional[Nodo]:
    """«lista sin los 2 primeros» → ``lista[2:]``."""
    x: Nodo = v["x"]
    n: Nodo = v["n"]
    if not _secuencia(x) or x.tipo == "range" or not _posicion_valida(n, p) or _sigue_de(p):
        return None
    return _trozo(x, p, n.codigo, "", [n])


def _sin_ultimos(v: Valores, p: Any) -> Optional[Nodo]:
    """«lista sin los 2 últimos» → ``lista[:-2]``."""
    x: Nodo = v["x"]
    n: Nodo = v["n"]
    if not _secuencia(x) or x.tipo == "range" or not _posicion_valida(n, p) or _sigue_de(p):
        return None
    return _trozo(x, p, "", "-" + p.envolver(n), [n])


def _en_posiciones(v: Valores, p: Any) -> Optional[Nodo]:
    """«los de las posiciones pares de lista» → ``lista[1::2]`` (la 2, la 4...); impares → ``lista[::2]``."""
    x: Nodo = v["x"]
    if not _secuencia(x) or x.tipo == "range":
        return None
    inicio, fin = p.actual
    pares = any(p.t[k].tipo == PALABRA and p.t[k].clave == "pares" for k in range(inicio, fin))
    return _trozo(x, p, "1" if pares else "", "", paso="2")


def _de_n_en_n(v: Valores, p: Any) -> Optional[Nodo]:
    """«lista de 2 en 2» → ``lista[::2]``."""
    x: Nodo = v["x"]
    n: Nodo = v["n"]
    otro: Optional[Nodo] = v.get("n2")
    if not _secuencia(x) or x.tipo == "range" or not _entero(n) or p.entero(n) == 0:
        return None
    if otro is not None and otro.codigo != n.codigo:
        return None
    return _trozo(x, p, "", "", [n], paso=n.codigo)


# ---------------------------------------------------------------------------
# Construir listas
# ---------------------------------------------------------------------------


def _lista_repetida(valor: Optional[str]):
    """«una lista de 5 ceros» → ``[0] * 5``; «lista de 3 veces hola» → ``['hola'] * 3``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        n: Nodo = v["n"]
        if not _entero(n):
            return None
        hijos = [n]
        textos: List[Nodo] = []
        if valor is None:
            x: Nodo = v["x"]
            if x.comparacion:
                return None
            elemento = x.codigo
            hijos.append(x)
            textos.append(x)
        else:
            elemento = valor
        return p.nodo("[%s] * %s" % (elemento, p.envolver(n)), "list", hijos, desconocidas=_raras([n], textos))

    return codigo


def _listas_vacias(v: Valores, p: Any) -> Optional[Nodo]:
    n: Nodo = v["n"]
    if not _entero(n):
        return None
    return p.nodo("[[] for _ in range(%s)]" % n.codigo, "list", [n])


def _codigo_rango(a: Nodo, b: Nodo, p: Any) -> str:
    """Los números de ``a`` a ``b``, los dos incluidos (hacia atrás si hace falta)."""
    ea, eb = p.entero(a), p.entero(b)
    if ea is not None and eb is not None:
        if ea <= eb:
            return "range(%d, %d)" % (ea, eb + 1)
        return "range(%d, %d, -1)" % (ea, eb - 1)
    if ea is not None:
        return "range(%d, %s)" % (ea, p.desplazar(b, 1))
    return "_es.rango(%s, %s)" % (a.codigo, b.codigo)


def _lista_numeros(v: Valores, p: Any) -> Optional[Nodo]:
    """«una lista con los números del 1 al 10» → ``list(range(1, 11))``."""
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if not (_entero(a) and _entero(b)):
        return None
    return p.nodo("list(%s)" % _codigo_rango(a, b, p), "list", [a, b])


def _lista_nueva(p: Any) -> bool:
    """¿«lista» es una lista nueva? Sí con «una» delante o si no hay una variable que se llame así."""
    inicio, _ = p.actual
    if inicio > 0 and p.t[inicio - 1].tipo == PALABRA and p.t[inicio - 1].clave in _INDEFINIDOS:
        return True
    return p.sim.buscar(p.t[inicio].original) is None


def _lista_del_al(v: Valores, p: Any) -> Optional[Nodo]:
    """«una lista del 1 al 10» → ``list(range(1, 11))`` (si «lista» no es una variable)."""
    if not _lista_nueva(p):
        return None
    return _lista_numeros(v, p)


def _juntar(v: Valores, p: Any) -> Optional[Nodo]:
    """«junta lista y numeros» → ``lista + numeros`` (en diccionarios y conjuntos, los une)."""
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if not (_limpio(a) and _limpio(b)):
        return None
    if a.tipo == b.tipo == "dict":
        return p.nodo("{**%s, **%s}" % (a.codigo, b.codigo), "dict", [a, b])
    if a.tipo == b.tipo == "set":
        return p.nodo("%s | %s" % (p.envolver(a), p.envolver(b)), "set", [a, b])
    if a.tipo == b.tipo == "tuple":
        return p.nodo("%s + %s" % (p.envolver(a), p.envolver(b)), "tuple", [a, b])
    tipos = {a.tipo, b.tipo}
    if "list" in tipos and tipos <= {"list", None}:
        return p.nodo("%s + %s" % (p.envolver(a), p.envolver(b)), "list", [a, b])
    if "list" in tipos and tipos <= {"list", "tuple", "set", "range"}:
        return p.nodo("list(%s) + list(%s)" % (a.codigo, b.codigo), "list", [a, b])
    return None


def _sin_repetidos(v: Valores, p: Any) -> Optional[Nodo]:
    """Sin repetidos y en el mismo orden: ``list(dict.fromkeys(lista))``."""
    x: Nodo = v["x"]
    if not _limpio(x) or x.tipo not in (None, "list", "tuple", "str", "range"):
        return None
    if x.tipo == "str":
        return p.nodo("''.join(dict.fromkeys(%s))" % x.codigo, "str", [x])
    return p.nodo("list(dict.fromkeys(%s))" % x.codigo, "list", [x])


def _convertir(funcion: str, tipo: str):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if not _limpio(x) or x.tipo in ("int", "float", "bool", "none", "func", "modulo", "clase"):
            return None
        if funcion == "dict" and x.tipo in ("str", "set", "range"):
            return None
        return p.nodo("%s(%s)" % (funcion, x.codigo), tipo, [x])

    return codigo


# ---------------------------------------------------------------------------
# Tablas (listas de listas)
# ---------------------------------------------------------------------------

#: Con qué se llena una tabla nueva: «de ceros», «de espacios»...
_RELLENOS_TABLA = {
    "ceros": "0", "cero": "0", "unos": "1", "uno": "1", "espacios": "' '", "espacio": "' '",
    "huecos": "None", "vacios": "None", "vacias": "None", "nada": "None", "guiones": "'-'", "puntos": "'.'",
}


def _celda(v: Valores, p: Any) -> Optional[Nodo]:
    t: Nodo = v["t"]
    f: Nodo = v["f"]
    c: Nodo = v["c"]
    if not _secuencia(t) or t.tipo in ("str", "range") or not (_posicion_valida(f, p) and _posicion_valida(c, p)):
        return None
    return p.nodo("%s[%s][%s]" % (p.envolver(t), _indice(f, p), _indice(c, p)), None, [t, f, c])


def _fila(v: Valores, p: Any) -> Optional[Nodo]:
    t: Nodo = v["t"]
    f: Nodo = v["f"]
    if not _secuencia(t) or t.tipo in ("str", "range") or not _posicion_valida(f, p):
        return None
    return p.nodo("%s[%s]" % (p.envolver(t), _indice(f, p)), None, [t, f])


def _columna(v: Valores, p: Any) -> Optional[Nodo]:
    t: Nodo = v["t"]
    c: Nodo = v["c"]
    if not _secuencia(t) or t.tipo in ("str", "range") or not _posicion_valida(c, p):
        return None
    return p.nodo("[_fila[%s] for _fila in %s]" % (_indice(c, p), t.codigo), "list", [t, c])


def _tabla(v: Valores, p: Any) -> Optional[Nodo]:
    """«una tabla de 3 por 4» → 3 filas de 4 ceros (cada fila, una lista distinta)."""
    f: Nodo = v["f"]
    c: Nodo = v["c"]
    x: Optional[Nodo] = v.get("x")
    if not (_entero(f) and _entero(c)):
        return None
    hijos = [f, c]
    relleno = "0"
    if x is not None:
        if x.desconocido and isinstance(x.valor, str):
            relleno = _RELLENOS_TABLA.get(normalizar(_sin_articulos(x.valor)), x.codigo)
        elif x.comparacion:
            return None
        else:
            relleno = x.codigo
            hijos.append(x)
    return p.nodo("[[%s] * %s for _ in range(%s)]" % (relleno, p.envolver(c), f.codigo), "list", hijos)


# ---------------------------------------------------------------------------
# Tuplas
# ---------------------------------------------------------------------------


def _repartir(v: Valores, p: Any) -> Optional[Resultado]:
    """«reparte punto en x e y» → ``x, y = punto``."""
    t: Nodo = v["t"]
    destino: Destino = v["ds"]
    if not _coleccion(t) or len(destino.nombres) < 2 and "," not in destino.codigo:
        return None
    return Resultado(
        "%s = %s" % (destino.codigo, t.codigo),
        define=[(n, None) for n in destino.nuevos],
        asigna=list(destino.nombres),
    )


# ---------------------------------------------------------------------------
# Diccionarios
# ---------------------------------------------------------------------------


def _es_diccionario(d: Nodo) -> bool:
    return _limpio(d) and not d.es_literal and d.tipo in (None, "dict")


def _plurales(palabra: str) -> List[str]:
    """Cómo se dice en plural: «precio» → precios, «edad» → edades, «vez» → veces."""
    clave = normalizar(palabra)
    if len(clave) < 2 or not clave.isalpha():
        return []
    plurales = [clave + "s", clave + "es"]
    if clave.endswith("z"):
        plurales.append(clave[:-1] + "ces")
    return plurales


def _mapa_de(clave: Nodo, p: Any) -> Optional[Tuple[str, str]]:
    """El diccionario del que habla «... de algo» y la palabra con la que se dijo.

    - «precios de fruta», «agenda de nombre»: el propio diccionario.
    - «el precio de fruta»: el diccionario «precios», dicho en singular.
    """
    if clave.desconocido:
        if len(clave.desconocidas) != 1 or not isinstance(clave.valor, str):
            return None
        palabra = _sin_articulos(clave.valor)
    elif clave.nombre_simple and clave.codigo == clave.nombre_simple and not clave.es_literal:
        palabra = _palabra(clave, p)
        if clave.tipo == "dict":
            return clave.codigo, palabra
    else:
        return None
    for plural in _plurales(palabra):
        encontrado = p.sim.buscar(plural)
        if encontrado is not None and encontrado[1] == "dict":
            return encontrado[0], palabra
    return None


#: Lo que sirve de clave tal cual (un texto, un número...): no tiene datos dentro.
_SIRVE_DE_CLAVE = ("str", "int", "float", "bool", "tuple")


def _como_mapa(clave: Nodo, d: Nodo, p: Any) -> Optional[Nodo]:
    """«el precio de fruta» → ``precios[fruta]``: un diccionario que hace de agenda o de lista de precios.

    Si «fruta» es una ficha o un objeto, no: entonces es su dato («el precio
    de producto»). Si no se sabe qué es, se decide al ejecutarlo.
    """
    if d.comparacion or d.dudoso or d.tipo not in (None,) + _SIRVE_DE_CLAVE:
        return None
    mapa = _mapa_de(clave, p)
    if mapa is None:
        return None
    codigo, palabra = mapa
    if d.desconocido:
        if not isinstance(d.valor, str):
            return None
        return p.nodo("%s[%r]" % (codigo, _sin_articulos(d.valor)), None, [])
    if d.es_literal or d.tipo in _SIRVE_DE_CLAVE:
        return p.nodo("%s[%s]" % (codigo, d.codigo), None, [d])
    if d.nombre_simple and d.codigo == d.nombre_simple and d.nombre_simple in p.sim.bucles:
        return p.nodo("%s[%s]" % (codigo, d.codigo), None, [d])
    return p.nodo("_es.dato(%s, %r, %s)" % (d.codigo, palabra, codigo), None, [d])


def _dato_de_mapa(v: Valores, p: Any) -> Optional[Nodo]:
    """«el precio de fruta», «agenda de nombre»: lo que un diccionario guarda para una clave."""
    return _como_mapa(v["k"], v["d"], p)


def _clave_valor(k: Nodo, p: Any) -> Optional[str]:
    """Una clave dicha como un valor: una variable vale lo que guarda; una palabra suelta, ella misma."""
    if k.comparacion or k.dudoso:
        return None
    if k.desconocido:
        return repr(_sin_articulos(k.valor)) if isinstance(k.valor, str) else None
    return k.codigo


def _en_la_clave(v: Valores, p: Any) -> Optional[Nodo]:
    """«lo que hay en agenda para nombre» → ``agenda[nombre]``."""
    d: Nodo = v["d"]
    if not _es_diccionario(d):
        return None
    clave = _clave_valor(v["k"], p)
    if clave is None:
        return None
    return p.nodo("%s[%s]" % (p.envolver(d), clave), None, [d])


def _guardar_en_la_clave(v: Valores, p: Any) -> Optional[Resultado]:
    """«guarda teléfono en agenda para nombre» → ``agenda[nombre] = telefono``."""
    codigo, tipo, _, no_sirve = _objetivo(v["d"], p)
    x: Nodo = v["x"]
    if no_sirve or tipo not in (None, "dict") or x.comparacion:
        return None
    clave = _clave_valor(v["k"], p)
    if clave is None:
        return None
    return Resultado("%s[%s] = %s" % (codigo, clave, x.codigo))


def _dato(v: Valores, p: Any) -> Optional[Nodo]:
    """«nombre de persona» → ``persona['nombre']`` (o ``persona.nombre`` en un objeto)."""
    clave: Nodo = v["k"]
    d: Nodo = v["d"]
    if d.desconocido or d.es_literal or d.tipo in ("int", "float", "bool", "none", "str", "list", "tuple", "range", "set"):
        return None
    if clave.desconocido and len(clave.desconocidas) == 1:
        texto = str(clave.valor)
    elif clave.es_literal and isinstance(clave.valor, str) and not clave.desconocido:
        texto = clave.valor
    elif clave.nombre_simple and clave.codigo == clave.nombre_simple and d.tipo in ("dict", "objeto", "modulo", "clase"):
        if d.tipo == "dict" and clave.nombre_simple in p.sim.bucles:
            # «para cada palabra en palabras: suma 1 a palabra de cuenta»: la clave es lo que vale.
            return p.nodo("%s[%s]" % (p.envolver(d), clave.codigo), None, [d, clave])
        texto = p.texto_original(clave.inicio, clave.fin)
    else:
        return None
    texto = _sin_articulos(texto)
    if d.tipo == "dict":
        codigo = "%s[%r]" % (p.envolver(d), texto)
    elif d.tipo in ("objeto", "modulo", "clase") and texto.replace(" ", "_").isidentifier():
        codigo = "%s.%s" % (p.envolver(d), nombre_python(texto.replace(" ", "_")))
    elif d.tipo is None and d.nombre_simple:
        codigo = "_es.dato(%s, %r)" % (d.codigo, texto)
    else:
        return None
    return p.nodo(codigo, None, [d])


def _dato_anidado(v: Valores, p: Any) -> Optional[Nodo]:
    """«la ciudad de la dirección de persona» → ``persona['direccion']['ciudad']``."""
    d: Nodo = v["d"]
    if d.tipo not in ("dict", "objeto"):
        return None
    interior = _dato({"k": v["k2"], "d": d}, p)
    if interior is None:
        return None
    if d.tipo == "objeto":
        texto = _texto_de_clave(v["k"], p)
        if texto is None:
            return None
        return p.nodo("_es.dato(%s, %r)" % (interior.codigo, texto), None, [interior])
    return _dato({"k": v["k"], "d": interior.con(tipo="dict")}, p)


def _texto_de_clave(clave: Nodo, p: Any) -> Optional[str]:
    """«la ciudad» → ``'ciudad'`` (una palabra suelta o un texto escrito tal cual)."""
    if clave.desconocido and len(clave.desconocidas) == 1:
        return _sin_articulos(str(clave.valor))
    if clave.es_literal and isinstance(clave.valor, str) and not clave.desconocido:
        return clave.valor
    if clave.nombre_simple and clave.codigo == clave.nombre_simple:
        return _palabra(clave, p)
    return None


def _dato_o(v: Valores, p: Any) -> Optional[Nodo]:
    """«la edad de persona o 0 si no está» → ``persona.get('edad', 0)``."""
    d: Nodo = v["d"]
    x: Nodo = v["x"]
    if not _es_diccionario(d) or x.comparacion:
        return None
    clave = _clave_que_haya(v["k"], p.envolver(d), p)
    if clave is None:
        return None
    return p.nodo("%s.get(%s, %s)" % (p.envolver(d), clave, x.codigo), None, [d, x], desconocidas=_raras([d], [x]))


def _claves(v: Valores, p: Any) -> Optional[Nodo]:
    d: Nodo = v["d"]
    if d.tipo not in (None, "dict") or d.desconocido:
        return None
    return p.nodo("list(%s.keys())" % p.envolver(d), "list", [d])


def _valores(v: Valores, p: Any) -> Optional[Nodo]:
    d: Nodo = v["d"]
    if d.tipo not in (None, "dict") or d.desconocido:
        return None
    return p.nodo("list(%s.values())" % p.envolver(d), "list", [d])


def _parejas(v: Valores, p: Any) -> Optional[Nodo]:
    d: Nodo = v["d"]
    if not _es_diccionario(d):
        return None
    return p.nodo("list(%s.items())" % p.envolver(d), "list", [d])


def _mostrar_parejas(v: Valores, p: Any) -> Optional[str]:
    nodo = _parejas(v, p)
    return None if nodo is None else "print(%s)" % nodo.codigo


def _tiene_clave(negado: bool):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        d: Nodo = v["d"]
        if not _es_diccionario(d):
            return None
        clave = _clave_que_haya(v["k"], p.envolver(d), p)
        if clave is None:
            return None
        operador = "not in" if negado else "in"
        return p.nodo("%s %s %s" % (clave, operador, p.envolver(d)), "bool", [d], sujeto=d, comparacion=operador)

    return codigo


def _poner_pares(v: Valores, p: Any) -> Optional[Resultado]:
    """«añade a persona ciudad Madrid» → ``persona['ciudad'] = 'Madrid'``."""
    codigo, tipo, _, no_sirve = _objetivo(v["d"], p)
    if no_sirve or tipo != "dict":
        return None
    pares = _pares_limpios(v["ps"], p)
    if not pares:
        return None
    if len(pares) == 1:
        clave, valor = pares[0]
        return Resultado("%s[%s] = %s" % (codigo, clave, valor.codigo))
    return Resultado("%s.update({%s})" % (codigo, ", ".join("%s: %s" % (k, x.codigo) for k, x in pares)))


def _poner_clave(v: Valores, p: Any) -> Optional[Resultado]:
    """«añade a persona la clave ciudad con el valor Madrid»."""
    codigo, tipo, _, no_sirve = _objetivo(v["d"], p)
    x: Nodo = v["x"]
    if no_sirve or tipo not in (None, "dict"):
        return None
    clave = _clave_dicha(v["k"], p)
    if clave is None:
        return None
    return Resultado("%s[%s] = %s" % (codigo, clave, x.codigo))


def _diccionario_de_listas(v: Valores, p: Any) -> Optional[Nodo]:
    """Las claves de una lista y los valores de otra: ``dict(zip(claves, valores))``."""
    k: Nodo = v["k"]
    x: Nodo = v["x"]
    if not (_coleccion(k) and _coleccion(x)) or "dict" in (k.tipo, x.tipo):
        return None
    return p.nodo("dict(zip(%s, %s))" % (k.codigo, x.codigo), "dict", [k, x])


def _diccionario_con_valor(v: Valores, p: Any) -> Optional[Nodo]:
    """Todas las claves con el mismo valor: ``dict.fromkeys(claves, 0)``."""
    k: Nodo = v["k"]
    x: Nodo = v["x"]
    if not _coleccion(k) or x.comparacion:
        return None
    return p.nodo("dict.fromkeys(%s, %s)" % (k.codigo, x.codigo), "dict", [k, x])


def _clave_de_valor(v: Valores, p: Any) -> Optional[Nodo]:
    """La (primera) clave que tiene un valor; nada si ninguna lo tiene."""
    d: Nodo = v["d"]
    x: Nodo = v["x"]
    if not _es_diccionario(d) or x.comparacion:
        return None
    return p.nodo(
        "next((_k for _k, _v in %s.items() if _v == %s), None)" % (p.envolver(d), p.envolver(x)), None, [d, x]
    )


def _cuantas_claves(v: Valores, p: Any) -> Optional[Nodo]:
    d: Nodo = v["d"]
    if not _es_diccionario(d):
        return None
    return p.nodo("len(%s)" % d.codigo, "int", [d])


# ---------------------------------------------------------------------------
# Conjuntos
# ---------------------------------------------------------------------------


def _dos_colecciones(v: Valores) -> Optional[Tuple[Nodo, Nodo]]:
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if not (_coleccion(a) and _coleccion(b)) or "str" in (a.tipo, b.tipo):
        return None
    return a, b


def _union(v: Valores, p: Any) -> Optional[Nodo]:
    par = _dos_colecciones(v)
    if par is None:
        return None
    a, b = par
    if a.tipo == b.tipo == "set":
        return p.nodo("%s | %s" % (p.envolver(a), p.envolver(b)), "set", [a, b])
    if a.tipo == b.tipo == "dict":
        return p.nodo("{**%s, **%s}" % (a.codigo, b.codigo), "dict", [a, b])
    if a.tipo == b.tipo == "list":
        return p.nodo("list(dict.fromkeys(%s + %s))" % (p.envolver(a), p.envolver(b)), "list", [a, b])
    return p.nodo("set(%s) | set(%s)" % (a.codigo, b.codigo), "set", [a, b])


def _comunes(v: Valores, p: Any) -> Optional[Nodo]:
    par = _dos_colecciones(v)
    if par is None:
        return None
    a, b = par
    if a.tipo == b.tipo == "set":
        return p.nodo("%s & %s" % (p.envolver(a), p.envolver(b)), "set", [a, b])
    if a.tipo in ("list", "tuple"):
        return p.nodo("[_x for _x in dict.fromkeys(%s) if _x in %s]" % (a.codigo, p.envolver(b)), "list", [a, b])
    return p.nodo("set(%s) & set(%s)" % (a.codigo, b.codigo), "set", [a, b])


def _diferencia(v: Valores, p: Any) -> Optional[Nodo]:
    par = _dos_colecciones(v)
    if par is None:
        return None
    a, b = par
    if a.tipo == b.tipo == "set":
        return p.nodo("%s - %s" % (p.envolver(a), p.envolver(b)), "set", [a, b])
    if a.tipo in ("list", "tuple"):
        return p.nodo("[_x for _x in %s if _x not in %s]" % (a.codigo, p.envolver(b)), "list", [a, b])
    if a.tipo == "set":
        return p.nodo("%s - set(%s)" % (p.envolver(a), b.codigo), "set", [a, b])
    return p.nodo("set(%s) - set(%s)" % (a.codigo, b.codigo), "set", [a, b])


def _solo_en_uno(v: Valores, p: Any) -> Optional[Nodo]:
    par = _dos_colecciones(v)
    if par is None:
        return None
    a, b = par
    if a.tipo == b.tipo == "set":
        return p.nodo("%s ^ %s" % (p.envolver(a), p.envolver(b)), "set", [a, b])
    if a.tipo == b.tipo == "list":
        return p.nodo(
            "[_x for _x in %s if _x not in %s] + [_x for _x in %s if _x not in %s]"
            % (a.codigo, p.envolver(b), b.codigo, p.envolver(a)),
            "list",
            [a, b],
        )
    return p.nodo("set(%s) ^ set(%s)" % (a.codigo, b.codigo), "set", [a, b])


def _incluido(operador: str):
    """«colores es subconjunto de todos» → ``colores <= todos``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        par = _dos_colecciones(v)
        if par is None:
            return None
        a, b = par
        texto = "%s %s %s" % (_como_conjunto(a, p), operador, _como_conjunto(b, p))
        return p.nodo(texto, "bool", [a, b], sujeto=a, comparacion="subconjunto")

    return codigo


def _dentro_de_grupo(v: Valores, p: Any) -> Optional[Nodo]:
    """«colores está dentro de todos» (dos conjuntos): que todos estén en el otro.

    Con listas («2 está dentro de lista», «lista está dentro de tabla») es el
    «está en» de siempre, y no se toca.
    """
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if a.tipo not in ("set", "list", "tuple") or "set" not in (a.tipo, b.tipo):
        return None
    return _incluido("<=")(v, p)


def _parte_de(v: Valores, p: Any) -> Optional[Nodo]:
    """«a es parte de b»: si «a» es un grupo, que todos estén; si no, que esté."""
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    if not _coleccion(b) or a.comparacion:
        return None
    if a.tipo in ("list", "set", "tuple"):
        return _incluido("<=")(v, p)
    nodo = p.nodo("%s in %s" % (p.envolver(a), p.envolver(b)), "bool", [a, b], sujeto=a, comparacion="in")
    return nodo.con(dudoso=True) if a.desconocido and len(a.desconocidas) > 1 else nodo


def _sin_nada_comun(negado: bool):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        par = _dos_colecciones(v)
        if par is None:
            return None
        a, b = par
        texto = "%s.isdisjoint(%s)" % (_como_conjunto(a, p), b.codigo)
        if negado:
            texto = "not " + texto
        return p.nodo(texto, "bool", [a, b], sujeto=a, comparacion="comun")

    return codigo


# ---------------------------------------------------------------------------
# Otras
# ---------------------------------------------------------------------------


def _copia(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if x.tipo not in (None, "list", "dict", "set") or x.desconocido:
        return None
    return p.nodo("%s.copy()" % p.envolver(x), x.tipo, [x])


#: «la lista compra», «el diccionario persona»: qué tipos puede tener la variable.
_TIPO_DICHO = {
    "lista": ("list",), "listado": ("list",), "tupla": ("tuple",), "diccionario": ("dict",),
    "conjunto": ("set",), "tabla": ("list", "dict"), "matriz": ("list",),
}


def _variable_con_tipo(v: Valores, p: Any) -> Optional[Nodo]:
    """«la lista compra» → ``compra`` (una variable que ya existe, dicha con su tipo delante)."""
    x: Nodo = v["x"]
    inicio, _ = p.actual
    tipos = _TIPO_DICHO.get(p.t[inicio].clave, ())
    if not tipos or x.desconocido or not x.nombre_simple or x.codigo != x.nombre_simple:
        return None
    if x.tipo is not None and x.tipo not in tipos:
        return None
    if p.sim.buscar(x.nombre_simple) is None:
        return None
    return x


#: Cómo se escribe cada colección, vacía y con elementos.
_VACIAS = {"list": "[]", "set": "set()", "tuple": "()", "dict": "{}"}


def _crear_coleccion(tipo: str):
    """«crea una lista llamada compra con pan y leche» → ``compra = ['pan', 'leche']``."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        destino: Destino = v["d"]
        if len(destino.nombres) != 1 or destino.codigo != destino.nombres[0]:
            return None
        if tipo == "dict":
            ps = v.get("ps")
            if ps is None:
                valor = _VACIAS[tipo]
            else:
                pares = _pares_limpios(ps, p)
                if not pares:
                    return None
                valor = "{%s}" % ", ".join("%s: %s" % (k, x.codigo) for k, x in pares)
        else:
            xs = v.get("xs")
            if xs is None:
                valor = _VACIAS[tipo]
            else:
                elementos = [e.con(desconocidas=()) if e.desconocido else e for e in xs]
                if not elementos or any(e.comparacion or e.suelta for e in elementos):
                    return None
                v["xs"] = elementos
                dentro = ", ".join(e.codigo for e in elementos)
                if tipo == "tuple" and len(elementos) == 1:
                    dentro += ","
                valor = {"list": "[%s]", "set": "{%s}", "tuple": "(%s)"}[tipo] % dentro
        nombre = destino.nombres[0]
        return Resultado("%s = %s" % (destino.codigo, valor), define=[(nombre, tipo)], asigna=[nombre])

    return codigo


def _mostrar_primero_y_ultimo(v: Valores, p: Any) -> Optional[str]:
    """«muestra el primero y el último de lista» → ``print(lista[0], lista[-1])``."""
    lista: Nodo = v["l"]
    if not _secuencia(lista) or lista.tipo == "range":
        return None
    return "print(%s[0], %s[-1])" % (p.envolver(lista), p.envolver(lista))


def _mostrar_juntos(v: Valores, p: Any) -> Optional[str]:
    nodo = _juntar(v, p)
    return None if nodo is None else "print(%s)" % nodo.codigo


#: Palabras con las que se dice una colección allí mismo: «una lista con 1, 2 y 3».
_PALABRAS_COLECCION = frozenset(
    ["lista", "tupla", "pareja", "par", "conjunto", "grupo", "diccionario", "ficha", "agenda"]
)


def _mostrar_coleccion(v: Valores, p: Any) -> Optional[str]:
    """«muestra una lista con 1, 2 y 3» → ``print([1, 2, 3])`` (y no ``print([1], 2, 3)``).

    Se lee entero lo que va detrás de «muestra»; si es una colección, se enseña
    tal cual. Con «con» delante, los elementos pueden ser textos sueltos
    («una lista con pan, leche y huevos»); con «de», no («una lista de la compra»).
    """
    a, b = p.actual
    k = next((i for i in range(a + 1, b) if p.t[i].tipo == PALABRA and p.t[i].clave in _PALABRAS_COLECCION), None)
    if k is None or k + 1 >= b:
        return None
    conector = p.t[k + 1].clave
    inicio = k
    while inicio - 1 > a and p.t[inicio - 1].tipo == PALABRA and p.t[inicio - 1].clave in RELLENO:
        inicio -= 1
    nodo = p.expresion_completa(inicio, b)
    if nodo is None or nodo.dudoso or nodo.tipo not in ("list", "tuple", "set", "dict"):
        return None
    if nodo.desconocidas and conector != "con":
        return None
    return "print(%s)" % nodo.codigo


# ---------------------------------------------------------------------------
# Las entradas
# ---------------------------------------------------------------------------

_DE = "(de|del)"
#: «elemento», «valor»... y lo que se puede decir delante de una posición.
_ELEMENTO = "(elemento|posicion|valor|numero)"

ENTRADAS: List[Entrada] = [
    # --- Posiciones --------------------------------------------------------
    Entrada(
        python="lista[n - 1]",
        formas=[
            "(elemento|el elemento|posicion|la posicion|valor|el valor|numero|el numero) {n} de {l}",
            "(elemento|valor|posicion) numero {n} %s {l}" % _DE,
            "(elemento|valor) (en|de) (posicion|lugar|puesto) {n} %s {l}" % _DE,
            "que hay en (posicion|lugar|puesto) {n} %s {l}" % _DE,
        ],
        codigo=_elemento,
        descripcion="El elemento que está en una posición (el primero es el 1)",
        nota="Se cuenta como las personas: el primero es el 1. Sirve también para listas dentro de listas.",
        ejemplos=[
            ("muestra elemento 2 de lista", "print(lista[1])"),
            ("elemento 1 de lista vale 9", "lista[0] = 9"),
            ("muestra el elemento número 3 de lista", "print(lista[2])"),
            ("muestra lo que hay en la posición 2 de frutas", "print(frutas[1])"),
            ("muestra el elemento 2 del elemento 1 de [[1, 2], [3, 4]]", "print([[1, 2], [3, 4]][0][1])"),
        ],
    ),
    Entrada(
        python="lista[0]",
        formas=["(primero|primera|primer) %s %s {l}" % (_TRAS_ORDINAL, _DE)],
        codigo=_ordinal(1),
        id="primero",
        descripcion="El primer elemento",
        ejemplos=[("muestra el primero de lista", "print(lista[0])"), ("muestra la primera letra de nombre", "print(nombre[0])")],
    ),
    Entrada(
        python="lista[1]",
        formas=["(segundo|segunda) %s %s {l}" % (_TRAS_ORDINAL, _DE)],
        codigo=_ordinal(2),
        id="segundo",
        descripcion="El segundo elemento",
        ejemplos=[("muestra el segundo de frutas", "print(frutas[1])")],
    ),
    Entrada(
        python="lista[2]",
        formas=["(tercero|tercera|tercer) %s %s {l}" % (_TRAS_ORDINAL, _DE)],
        codigo=_ordinal(3),
        id="tercero",
        descripcion="El tercer elemento",
        ejemplos=[("muestra el tercer elemento de lista", "print(lista[2])")],
    ),
    Entrada(
        python="lista[3] (cuarto, quinto...)",
        formas=["(%s) %s %s {l}" % (_OTROS_ORDINALES, _TRAS_ORDINAL, _DE)],
        codigo=_ordinal_dicho,
        id="cuarto_y_siguientes",
        descripcion="El cuarto, el quinto... hasta el décimo (y el antepenúltimo)",
        ejemplos=[("muestra el quinto de numeros", "print(numeros[4])"), ("muestra el antepenúltimo de lista", "print(lista[-3])")],
    ),
    Entrada(
        python="lista[-1]",
        formas=["(ultimo|ultima) %s %s {l}" % (_TRAS_ORDINAL, _DE)],
        codigo=_ordinal(-1),
        id="ultimo",
        descripcion="El último elemento",
        ejemplos=[("muestra el último de lista", "print(lista[-1])"), ("muestra la última letra de nombre", "print(nombre[-1])")],
    ),
    Entrada(
        python="lista[-2]",
        formas=["(penultimo|penultima) %s %s {l}" % (_TRAS_ORDINAL, _DE)],
        codigo=_ordinal(-2),
        id="penultimo",
        descripcion="El penúltimo elemento",
        ejemplos=[("muestra el penúltimo de lista", "print(lista[-2])")],
    ),
    # --- Trozos --------------------------------------------------------------
    Entrada(
        python="lista[:n]",
        formas=[
            "{n} (primeros|primeras) [elementos|valores|numeros|letras|caracteres|datos] %s {x}" % _DE,
        ],
        codigo=_primeros,
        precedencia=POSTFIJO,
        descripcion="Los primeros elementos (los 2 primeros, las 3 primeras letras...)",
        ejemplos=[
            ("muestra los 2 primeros de lista", "print(lista[:2])"),
            ("muestra las 3 primeras letras de nombre", "print(nombre[:3])"),
            ("muestra los n primeros elementos de numeros", "print(numeros[:n])"),
        ],
    ),
    Entrada(
        python="lista[-n:]",
        formas=["{n} (ultimos|ultimas) [elementos|valores|numeros|letras|caracteres|datos] %s {x}" % _DE],
        codigo=_ultimos,
        precedencia=POSTFIJO,
        descripcion="Los últimos elementos (los 2 últimos, las 3 últimas letras...)",
        ejemplos=[("muestra los 2 últimos de lista", "print(lista[-2:])"), ("muestra las 2 últimas letras de texto", "print(texto[-2:])")],
    ),
    Entrada(
        python="lista[a - 1:b]",
        formas=[
            # Con «los» delante, para que no se lo quede «los elementos 1, 2 y 3» (una lista).
            "[los|las] (elementos|valores|numeros|letras|caracteres|posiciones|datos) (de|desde|entre) {a} (a|hasta|y) {b} %s {x}"
            % _DE,
            "(de|desde) {a} (a|hasta) {b} %s {x}" % _DE,
            "(de|desde) (posicion|elemento|lugar) {a} (a|hasta) [posicion|elemento|lugar] {b} %s {x}" % _DE,
            "(trozo|parte|tramo|pedazo) %s {x} (de|desde|entre) {a} (a|hasta|y) {b}" % _DE,
            "[los|las] (elementos|valores|numeros|letras|caracteres|datos) de {x} (de|desde|entre) {a} (a|hasta|y) {b}",
        ],
        codigo=_entre_posiciones,
        descripcion="Un trozo: los elementos de una posición a otra (las dos incluidas)",
        nota="«del 2 al 4» incluye el 2 y el 4.",
        ejemplos=[
            ("muestra los elementos del 2 al 3 de lista", "print(lista[1:3])"),
            ("muestra del 1 al 2 de frutas", "print(frutas[:2])"),
            ("muestra las letras de la 2 a la 4 de texto", "print(texto[1:4])"),
            ("muestra el trozo de numeros del 2 al 3", "print(numeros[1:3])"),
        ],
    ),
    Entrada(
        python="lista[a - 1:b] (detrás)",
        formas=[
            "{x} (desde|de) {a} (hasta|a) {b}",
            "{x} (desde|de) (posicion|elemento|lugar) {a} (hasta|a) [posicion|elemento|lugar] {b}",
        ],
        codigo=_entre_posiciones,
        precedencia=POSTFIJO,
        descripcion="Un trozo dicho detrás: «numeros del 2 al 3», «texto desde la 1 hasta la 4»",
        ejemplos=[("muestra lista del 2 al 3", "print(lista[1:3])"), ("muestra texto desde la 1 hasta la 4", "print(texto[:4])")],
    ),
    Entrada(
        python="lista[n - 1:]",
        formas=["{x} (desde|a partir de) [elemento|posicion|valor] {n}"],
        codigo=_desde_posicion,
        precedencia=POSTFIJO,
        descripcion="Desde una posición hasta el final",
        ejemplos=[("muestra lista desde el 2", "print(lista[1:])"), ("muestra texto a partir de la 3", "print(texto[2:])")],
    ),
    Entrada(
        python="lista[:n] (hasta)",
        formas=["{x} hasta [elemento|posicion|valor|numero] {n} [incluido|incluida]"],
        codigo=_hasta_posicion,
        precedencia=POSTFIJO,
        descripcion="Desde el principio hasta una posición (incluida)",
        ejemplos=[("muestra lista hasta el elemento 2", "print(lista[:2])"), ("muestra frutas hasta el 1", "print(frutas[:1])")],
    ),
    Entrada(
        python="lista[1:]",
        formas=[
            "(todos|todas|todo) (menos|salvo|quitando|sin) (primero|primera|primer elemento|primera letra) %s {x}" % _DE,
            "(todos|todas|todo) (los|las|lo) [elementos|letras] de {x} (menos|salvo|quitando|sin) (primero|primera|primer elemento|primera letra)",
            "{x} (sin|salvo|quitando|menos) (primero|primera|primer elemento|primera letra)",
        ],
        codigo=_sin_primero,
        precedencia=POSTFIJO,
        descripcion="Todos menos el primero",
        ejemplos=[
            ("muestra todos menos el primero de lista", "print(lista[1:])"),
            ("muestra lista sin el primero", "print(lista[1:])"),
            ("muestra nombre sin la primera letra", "print(nombre[1:])"),
        ],
    ),
    Entrada(
        python="lista[:-1]",
        formas=[
            "(todos|todas|todo) (menos|salvo|quitando|sin) (ultimo|ultima|ultimo elemento|ultima letra) %s {x}" % _DE,
            "(todos|todas|todo) (los|las|lo) [elementos|letras] de {x} (menos|salvo|quitando|sin) (ultimo|ultima|ultimo elemento|ultima letra)",
            "{x} (sin|salvo|quitando|menos) (ultimo|ultima|ultimo elemento|ultima letra)",
        ],
        codigo=_sin_ultimo,
        precedencia=POSTFIJO,
        descripcion="Todos menos el último",
        ejemplos=[("muestra todos menos el último de lista", "print(lista[:-1])"), ("muestra numeros sin el último", "print(numeros[:-1])")],
    ),
    Entrada(
        python="lista[n:]",
        formas=[
            "{x} (sin|salvo|quitando|menos) {n} (primeros|primeras) [elementos|valores|numeros|datos]",
            "(todos|todas|todo) (menos|salvo|quitando|sin) {n} (primeros|primeras) [elementos|valores|numeros|datos] %s {x}"
            % _DE,
        ],
        codigo=_sin_primeros,
        precedencia=POSTFIJO,
        descripcion="Todos menos los primeros (sin los 2 primeros...)",
        ejemplos=[
            ("muestra lista sin los 2 primeros", "print(lista[2:])"),
            ("muestra todos menos los 2 primeros de numeros", "print(numeros[2:])"),
        ],
    ),
    Entrada(
        python="lista[:-n]",
        formas=[
            "{x} (sin|salvo|quitando|menos) {n} (ultimos|ultimas) [elementos|valores|numeros|datos]",
            "(todos|todas|todo) (menos|salvo|quitando|sin) {n} (ultimos|ultimas) [elementos|valores|numeros|datos] %s {x}"
            % _DE,
        ],
        codigo=_sin_ultimos,
        precedencia=POSTFIJO,
        descripcion="Todos menos los últimos (sin los 2 últimos...)",
        ejemplos=[
            ("muestra lista sin los 2 últimos", "print(lista[:-2])"),
            ("muestra todos menos los 2 últimos de numeros", "print(numeros[:-2])"),
        ],
    ),
    Entrada(
        python="lista[1::2]",
        formas=[
            "[los|las] (elementos|valores|numeros|datos) (en|de) [las] posiciones (pares|impares) %s {x}" % _DE,
            "{x} en [las] posiciones (pares|impares)",
        ],
        codigo=_en_posiciones,
        precedencia=POSTFIJO,
        descripcion="Los que están en las posiciones pares (la 2, la 4...) o impares (la 1, la 3...)",
        ejemplos=[
            ("muestra los elementos en posiciones pares de numeros", "print(numeros[1::2])"),
            ("muestra lista en las posiciones impares", "print(lista[::2])"),
        ],
    ),
    Entrada(
        python="lista[::n]",
        formas=["{x} de {n} en {n2}", "(uno|una) de cada {n} %s {x}" % _DE],
        codigo=_de_n_en_n,
        precedencia=POSTFIJO,
        descripcion="Uno sí y otro no (o uno de cada tres...)",
        ejemplos=[("muestra numeros de 2 en 2", "print(numeros[::2])"), ("muestra uno de cada 2 de lista", "print(lista[::2])")],
    ),
    # --- Añadir --------------------------------------------------------------
    Entrada(
        python="lista.append(x)",
        formas=[
            "<anadir> {x:valor} (a|en|al final de|dentro de) {l:destino}",
            "<anadir> (a|en) {l} {x:valor}",
            "(inserta|insertar) {x:valor} (en|al final de) {l:destino}",
        ],
        codigo=_anadir,
        clase="sentencia",
        texto_en=("x",),
        descripcion="Añade algo al final de una lista (en un conjunto, lo mete si no estaba)",
        ejemplos=[
            ("añade 4 a lista", "lista.append(4)"),
            ("mete manzana en lista", "lista.append('manzana')"),
            ("añade a lista el 7", "lista.append(7)"),
            ("añade rojo a colores", "colores.add('rojo')"),
        ],
    ),
    Entrada(
        python="lista.extend([...])",
        formas=["<anadir> {xs:lista} (a|en|al final de) {l:destino}", "<anadir> a {l} {xs:lista}"],
        codigo=_anadir_varios,
        clase="sentencia",
        descripcion="Añade varios elementos a una lista",
        ejemplos=[("añade 4, 5 y 6 a lista", "lista.extend([4, 5, 6])")],
    ),
    Entrada(
        python="lista.extend(otra)",
        formas=[
            "<anadir> a {l} [todo|todos|todas] (lo|los|las) [elementos|datos|valores|cosas] de {o}",
            "<anadir> [todo|todos|todas] (lo|los|las) [elementos|datos|valores|cosas] de {o} (a|en|al final de) {l:destino}",
            "(actualiza|actualizar|completa|completar) {l:destino} con [todo|todos|todas] [lo|los|las] [elementos|datos|valores] [de] {o}",
        ],
        codigo=_anadir_todo,
        clase="sentencia",
        descripcion="Añade todo lo de otra lista (o los datos de otro diccionario)",
        ejemplos=[
            ("añade todos los de numeros a lista", "lista.extend(numeros)"),
            ("añade a d lo de persona", "d.update(persona)"),
            ("actualiza persona con datos", "persona.update(datos)"),
        ],
    ),
    Entrada(
        python="if x not in lista: lista.append(x)",
        formas=[
            "<anadir> {x:valor} (a|en) {l:destino} (si no esta|si no estaba|si aun no esta|si todavia no esta|si no lo tiene|si no la tiene|si no existe|si falta|sin repetir)",
        ],
        codigo=_anadir_si_falta,
        clase="sentencia",
        texto_en=("x",),
        descripcion="Añade algo a una lista solo si todavía no está",
        ejemplos=[("añade 5 a lista si no está", "if 5 not in lista: lista.append(5)")],
    ),
    Entrada(
        python="lista.insert(0, x)",
        formas=[
            "(<anadir>|<colecciones_insertar>) {x:valor} (al principio de|al inicio de|al comienzo de|delante de todo en|el primero en) {l:destino}",
        ],
        codigo=_insertar(0),
        clase="sentencia",
        texto_en=("x",),
        descripcion="Añade algo al principio de una lista",
        ejemplos=[("añade 0 al principio de lista", "lista.insert(0, 0)"), ("inserta kiwi al inicio de frutas", "frutas.insert(0, 'kiwi')")],
    ),
    Entrada(
        python="lista.insert(n - 1, x)",
        formas=["(<anadir>|<colecciones_insertar>) {x:valor} en (posicion|lugar|puesto) {n} %s {l:destino}" % _DE],
        codigo=_insertar(None),
        clase="sentencia",
        texto_en=("x",),
        descripcion="Añade algo en una posición (el primero es el 1)",
        ejemplos=[("añade 7 en la posición 2 de lista", "lista.insert(1, 7)"), ("inserta 5 en el lugar 1 de numeros", "numeros.insert(0, 5)")],
    ),
    # --- Quitar --------------------------------------------------------------
    Entrada(
        python="lista.remove(x)",
        formas=["<quitar> {x:valor} (de|del) {l:destino}"],
        codigo=_quitar,
        clase="sentencia",
        texto_en=("x",),
        descripcion="Quita un elemento de una lista (en un conjunto o un diccionario, también)",
        ejemplos=[("quita 2 de lista", "lista.remove(2)"), ("quita rojo de colores", "colores.discard('rojo')")],
    ),
    Entrada(
        python="lista.remove(x) (dicho al revés)",
        formas=["<quitar> (de|del) {l:destino} [el|la|los|las|a] {x:valor}"],
        codigo=_quitar_de,
        clase="sentencia",
        texto_en=("x",),
        descripcion="Quita un elemento diciendo antes de dónde: «quita de compra la leche»",
        ejemplos=[("quita de lista el 2", "lista.remove(2)"), ("quita de frutas la pera", "frutas.remove('pera')")],
    ),
    Entrada(
        python="lista[:] = [e for e in lista if e not in [a, b]]",
        formas=["<quitar> {xs:lista} (de|del) {l:destino}"],
        codigo=_quitar_varios,
        clase="sentencia",
        descripcion="Quita varios elementos de una lista (o de un conjunto, o varias claves de un diccionario)",
        nota="Si alguno no está, no pasa nada.",
        ejemplos=[
            ("quita pera y uva de frutas", "frutas[:] = [_x for _x in frutas if _x not in ['pera', 'uva']]"),
            ("quita 2 y 3 de lista", "lista[:] = [_x for _x in lista if _x not in [2, 3]]"),
            ("quita rojo y verde de colores", "colores.difference_update(['rojo', 'verde'])"),
            ("quita la edad y el nombre de persona", "for _k in ['edad', 'nombre']: persona.pop(_k, None)"),
        ],
    ),
    Entrada(
        python="lista.pop(n - 1)",
        formas=[
            "<colecciones_borrar> %s {n} %s {l:destino}" % (_ELEMENTO, _DE),
            "<colecciones_borrar> (elemento|valor|posicion) numero {n} %s {l:destino}" % _DE,
            "<colecciones_borrar> (elemento|valor) (en|de) (posicion|lugar|puesto) {n} %s {l:destino}" % _DE,
            "<colecciones_borrar> de {l:destino} %s {n}" % _ELEMENTO,
        ],
        codigo=_borrar_en(None),
        clase="sentencia",
        descripcion="Quita el elemento que está en una posición (el primero es el 1)",
        ejemplos=[("quita el elemento 2 de lista", "lista.pop(1)"), ("borra la posición 1 de frutas", "frutas.pop(0)")],
    ),
    Entrada(
        python="lista.pop(0) (sin enseñarlo)",
        formas=["<colecciones_borrar> (primero|primera|primer) [elemento|valor|numero|dato] %s {l:destino}" % _DE],
        codigo=_borrar_en("0"),
        clase="sentencia",
        descripcion="Quita el primer elemento",
        ejemplos=[("quita el primero de lista", "lista.pop(0)")],
    ),
    Entrada(
        python="lista.pop() (sin enseñarlo)",
        formas=["<colecciones_borrar> (ultimo|ultima) [elemento|valor|numero|dato] %s {l:destino}" % _DE],
        codigo=_borrar_en(""),
        clase="sentencia",
        descripcion="Quita el último elemento",
        ejemplos=[("borra el último de lista", "lista.pop()")],
    ),
    Entrada(
        python="lista.pop(i) (segundo, tercero...)",
        formas=[
            "<colecciones_borrar> (segundo|segunda|tercero|tercera|tercer|%s|penultimo|penultima) [elemento|valor|numero|dato] %s {l:destino}"
            % (_OTROS_ORDINALES, _DE),
        ],
        codigo=_borrar_ordinal,
        clase="sentencia",
        descripcion="Quita el segundo, el tercero... o el penúltimo",
        ejemplos=[("quita el segundo de lista", "lista.pop(1)"), ("elimina el penúltimo de numeros", "numeros.pop(-2)")],
    ),
    Entrada(
        python="lista.pop()",
        formas=["(saca|quita|sacar|quitar|extrae|extraer) (el ultimo|la ultima|el ultimo elemento|ultimo|ultima) de {l}"],
        codigo=_sacar(""),
        descripcion="Saca el último elemento (y lo devuelve)",
        ejemplos=[("muestra saca el último de lista", "print(lista.pop())")],
    ),
    Entrada(
        python="lista.pop(0)",
        formas=["(saca|quita|sacar|quitar|extrae|extraer) (el primero|la primera|el primer elemento|primero|primera) de {l}"],
        codigo=_sacar("0"),
        descripcion="Saca el primer elemento (y lo devuelve)",
        ejemplos=[("x vale saca el primero de lista", "x = lista.pop(0)")],
    ),
    Entrada(
        python="lista.pop(n - 1) (y lo devuelve)",
        formas=["(saca|sacar|extrae|extraer) %s {n} %s {l}" % (_ELEMENTO, _DE)],
        codigo=_sacar_posicion,
        descripcion="Saca el elemento de una posición (y lo devuelve)",
        ejemplos=[("x vale saca el elemento 2 de lista", "x = lista.pop(1)")],
    ),
    Entrada(
        python="del lista[:n]",
        formas=[
            "<colecciones_borrar> {n} (primeros|primeras) [elementos|valores|numeros|letras|datos] %s {l:destino}" % _DE,
            "<colecciones_borrar> (primeros|primeras) {n} [elementos|valores|numeros|letras|datos] %s {l:destino}" % _DE,
        ],
        codigo=_borrar_trozo("primeros"),
        clase="sentencia",
        descripcion="Quita los primeros elementos",
        ejemplos=[("quita los 2 primeros de lista", "del lista[:2]")],
    ),
    Entrada(
        python="del lista[-n:]",
        formas=[
            "<colecciones_borrar> {n} (ultimos|ultimas) [elementos|valores|numeros|letras|datos] %s {l:destino}" % _DE,
            "<colecciones_borrar> (ultimos|ultimas) {n} [elementos|valores|numeros|letras|datos] %s {l:destino}" % _DE,
        ],
        codigo=_borrar_trozo("ultimos"),
        clase="sentencia",
        descripcion="Quita los últimos elementos",
        ejemplos=[("borra los 2 últimos de numeros", "del numeros[-2:]")],
    ),
    Entrada(
        python="del lista[a - 1:b]",
        formas=[
            "<colecciones_borrar> [elementos|valores|numeros|letras|posiciones|datos] (de|desde) {a} (a|hasta) {b} %s {l:destino}" % _DE,
        ],
        codigo=_borrar_trozo("entre"),
        clase="sentencia",
        descripcion="Quita los elementos de una posición a otra (las dos incluidas)",
        ejemplos=[("quita del 2 al 3 de lista", "del lista[1:3]")],
    ),
    Entrada(
        python="lista[:] = list(dict.fromkeys(lista))",
        formas=[
            "<colecciones_borrar> (repetidos|duplicados|repeticiones) (de|del|en) {l:destino}",
            "<colecciones_borrar> (elementos|valores|numeros) (repetidos|duplicados) (de|del|en) {l:destino}",
        ],
        codigo=_quitar_repetidos,
        clase="sentencia",
        descripcion="Quita los repetidos de una lista (se queda con el primero de cada uno)",
        ejemplos=[("quita los repetidos de lista", "lista[:] = list(dict.fromkeys(lista))")],
    ),
    Entrada(
        python="lista[:] = [e for e in lista if e != x]",
        formas=["<colecciones_borrar> (todos|todas|cada) (los|las|uno de los|una de las) {x:valor} %s {l:destino}" % _DE],
        codigo=_quitar_todos,
        clase="sentencia",
        texto_en=("x",),
        descripcion="Quita todas las veces que aparece algo (o todo, si se dice «todos los elementos»)",
        ejemplos=[
            ("quita todos los 2 de lista", "lista[:] = [_x for _x in lista if _x != 2]"),
            ("quita todos los elementos de lista", "lista.clear()"),
        ],
    ),
    Entrada(
        python="lista.clear()",
        formas=[
            "(vacia|vaciar|limpia|limpiar|borra todo de|borra todo lo de|quita todo de|quita todo lo de|elimina todo de|elimina todo lo de) {l:destino}",
        ],
        codigo=_metodo_lista("clear"),
        clase="sentencia",
        descripcion="Deja una lista (o diccionario, o conjunto) vacía",
        ejemplos=[("vacía lista", "lista.clear()"), ("borra todo lo de persona", "persona.clear()")],
    ),
    # --- Cambiar -------------------------------------------------------------
    Entrada(
        python="lista[n - 1] = x",
        formas=["<colecciones_cambiar> {d:destino} por {x:valor}"],
        codigo=_cambiar_por,
        clase="sentencia",
        texto_en=("x",),
        descripcion="Cambia un elemento (o un dato) por otro valor",
        ejemplos=[
            ("cambia el elemento 2 de lista por 7", "lista[1] = 7"),
            ("cambia el primero de frutas por kiwi", "frutas[0] = 'kiwi'"),
            ("cambia la edad de persona por 21", "persona['edad'] = 21"),
        ],
    ),
    Entrada(
        python="lista[:] = [b if e == a else e for e in lista]",
        formas=["<colecciones_cambiar> {a:valor} por {b:valor} en {l:destino}"],
        codigo=_cambiar_en_lista,
        clase="sentencia",
        texto_en=("a", "b"),
        descripcion="Cambia, dentro de una lista, cada vez que aparece un valor por otro",
        ejemplos=[("cambia 2 por 20 en lista", "lista[:] = [20 if _x == 2 else _x for _x in lista]")],
    ),
    Entrada(
        python="lista[i], lista[j] = lista[j], lista[i]",
        formas=[
            "(intercambia|intercambiar|cambia de sitio|cambia de lugar) [elementos|posiciones|valores] {a:texto} (y|con) {b:texto} %s {l:destino}"
            % _DE,
        ],
        codigo=_intercambiar,
        clase="sentencia",
        descripcion="Cambia de sitio dos elementos de una lista",
        ejemplos=[
            ("intercambia el primero y el último de lista", "lista[0], lista[-1] = lista[-1], lista[0]"),
            ("intercambia los elementos 1 y 3 de lista", "lista[0], lista[2] = lista[2], lista[0]"),
            ("intercambia el elemento n y el elemento x de lista", "lista[n - 1], lista[x - 1] = lista[x - 1], lista[n - 1]"),
        ],
    ),
    Entrada(
        python="lista.sort()",
        formas=["(ordena|ordenar) {l:destino} [de menor a mayor|alfabeticamente|por orden]"],
        codigo=_metodo_lista("sort"),
        clase="sentencia",
        descripcion="Ordena una lista (de menor a mayor)",
        ejemplos=[("ordena numeros", "numeros.sort()")],
    ),
    Entrada(
        python="lista.sort(reverse=True)",
        formas=["(ordena|ordenar) {l:destino} (de mayor a menor|al reves|al contrario)"],
        codigo=_metodo_lista("sort", "reverse=True"),
        clase="sentencia",
        descripcion="Ordena una lista de mayor a menor",
        ejemplos=[("ordena numeros de mayor a menor", "numeros.sort(reverse=True)")],
    ),
    Entrada(
        python="lista.reverse()",
        formas=["(invierte|invertir|da la vuelta a|dale la vuelta a|pon al reves) {l:destino}"],
        codigo=_invertir,
        clase="sentencia",
        descripcion="Da la vuelta a una lista (el último pasa a ser el primero)",
        ejemplos=[("invierte lista", "lista.reverse()")],
    ),
    # --- Contar y buscar ---------------------------------------------------------
    Entrada(
        python="lista.count(x)",
        formas=[
            "cuantas veces (se repite|aparece|aparecen|esta|estan|sale|salen|hay) {y} (en|dentro de) {x}",
            "(numero|cantidad) de veces que (aparece|esta|sale|se repite) {y} en {x}",
            "[las] veces que (aparece|esta|sale|se repite) {y} en {x}",
            "(cuantos|cuantas) {y} hay en {x}",
            "(cuenta|contar|cuentame) (cuantos|cuantas) {y} hay en {x}",
            "(cuenta|contar|cuentame) [las] veces que (aparece|esta|sale|se repite) {y} en {x}",
            "(cuenta|contar|cuentame) cuantas veces (aparece|esta|sale|se repite) {y} en {x}",
        ],
        codigo=_contar,
        tipo="int",
        descripcion="Cuántas veces está un elemento en una lista (o una letra en un texto)",
        ejemplos=[
            ("muestra cuántos 2 hay en lista", "print(lista.count(2))"),
            ("muestra cuántas veces se repite pera en frutas", "print(frutas.count('pera'))"),
            ("muestra cuenta las veces que sale 5 en numeros", "print(numeros.count(5))"),
        ],
    ),
    Entrada(
        python="lista.count(x) (cuántos tiene)",
        formas=["(cuantos|cuantas) {y} (tiene|contiene) {x}"],
        codigo=_contar_tiene,
        tipo="int",
        descripcion="Cuántas veces está un valor en una lista, dicho con «tiene»",
        ejemplos=[("muestra cuántos 2 tiene lista", "print(lista.count(2))")],
    ),
    Entrada(
        python="lista.index(x) + 1",
        formas=[
            "(posicion|la posicion|lugar|el lugar|sitio|el sitio|indice|el indice) de {x} (en|dentro de) {l}",
            "donde esta {x} en {l}",
            "en (que|cual) (posicion|lugar|sitio|puesto) (esta|aparece|sale|se encuentra) {x} (en|dentro de) {l}",
            "que (posicion|lugar|puesto) (tiene|ocupa) {x} (en|dentro de) {l}",
        ],
        codigo=_posicion,
        tipo="int",
        descripcion="En qué posición está algo (la primera es la 1)",
        ejemplos=[("muestra la posición de 3 en lista", "print(_es.posicion(lista, 3))")],
    ),
    Entrada(
        python="[i + 1 for i, e in enumerate(lista) if e == x]",
        formas=[
            "[todas] (posiciones|lugares|sitios) (de|donde esta|donde aparece|en las que esta|en que esta) {x} (en|dentro de) {l}",
            "(las|los) (posiciones|lugares|sitios) (de|donde esta|donde aparece|en las que esta|en que esta) {x} (en|dentro de) {l}",
        ],
        codigo=_posiciones,
        tipo="list",
        descripcion="Todas las posiciones en las que aparece algo (desde la 1)",
        ejemplos=[("muestra las posiciones de 2 en lista", "print([_i + 1 for _i, _x in enumerate(lista) if _x == 2])")],
    ),
    Entrada(
        python="max(lista, key=lista.count)",
        formas=[
            "(mas repetido|mas repetida|que mas se repite|que mas sale|que mas aparece|mas frecuente|elemento mas repetido|valor mas repetido|numero mas repetido) (de|en|del) {l}",
        ],
        codigo=_mas_repetido("max"),
        descripcion="El que más veces aparece en una lista",
        ejemplos=[("muestra el más repetido de lista", "print(max(lista, key=lista.count))")],
    ),
    Entrada(
        python="min(lista, key=lista.count)",
        formas=[
            "(menos repetido|menos repetida|que menos se repite|que menos sale|que menos aparece|menos frecuente) (de|en|del) {l}",
        ],
        codigo=_mas_repetido("min"),
        descripcion="El que menos veces aparece en una lista",
        ejemplos=[("muestra el menos repetido de numeros", "print(min(numeros, key=numeros.count))")],
    ),
    Entrada(
        python="len(set(lista))",
        formas=[
            "(cuantos|cuantas) (elementos|valores|numeros|letras|palabras|cosas) (distintos|distintas|diferentes) (tiene|hay en) {l}",
            "(cuantos|cuantas) (distintos|distintas|diferentes) (tiene|hay en) {l}",
            "(numero|cantidad) de (elementos|valores) (distintos|diferentes) (de|en) {l}",
        ],
        codigo=_cuantos_distintos,
        tipo="int",
        descripcion="Cuántos elementos distintos hay (sin contar los repetidos)",
        ejemplos=[("muestra cuántos elementos distintos tiene lista", "print(len(set(lista)))")],
    ),
    Entrada(
        python="len(lista) != len(set(lista))",
        formas=["{l} (tiene|tienen) (repetidos|duplicados|elementos repetidos|valores repetidos|algun repetido)"],
        codigo=_tiene_repetidos(False),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Si hay algún elemento repetido",
        ejemplos=[("si lista tiene repetidos", "if len(lista) != len(set(lista)):\n    pass")],
    ),
    Entrada(
        python="len(lista) == len(set(lista))",
        formas=[
            "{l} no (tiene|tienen) (repetidos|duplicados|elementos repetidos|valores repetidos|ningun repetido)",
            "{l} (no se repite nada|no repite nada|son todos distintos|son todos diferentes)",
        ],
        codigo=_tiene_repetidos(True),
        precedencia=COMPARACION,
        tipo="bool",
        descripcion="Si no hay ningún elemento repetido",
        ejemplos=[("si numeros no tiene repetidos", "if len(numeros) == len(set(numeros)):\n    pass")],
    ),
    # --- Construir listas --------------------------------------------------------
    Entrada(
        python="[0] * n",
        formas=["lista (de|con) {n} (ceros|cero)"],
        codigo=_lista_repetida("0"),
        tipo="list",
        descripcion="Una lista llena de ceros",
        ejemplos=[("muestra una lista de 5 ceros", "print([0] * 5)")],
    ),
    Entrada(
        python="[1] * n",
        formas=["lista (de|con) {n} unos"],
        codigo=_lista_repetida("1"),
        tipo="list",
        descripcion="Una lista llena de unos",
        ejemplos=[("muestra una lista de 3 unos", "print([1] * 3)")],
    ),
    Entrada(
        python="[None] * n",
        formas=["lista (de|con) {n} (huecos|hueco|vacios|elementos vacios|casillas vacias|nadas)"],
        codigo=_lista_repetida("None"),
        tipo="list",
        descripcion="Una lista con huecos vacíos (para rellenarlos después)",
        ejemplos=[("casillas vale una lista de 9 huecos", "casillas = [None] * 9")],
    ),
    Entrada(
        python="[x] * n",
        formas=["lista (de|con) {n} (veces|copias de) {x:valor}"],
        codigo=_lista_repetida(None),
        tipo="list",
        texto_en=("x",),
        descripcion="Una lista con el mismo valor repetido varias veces",
        ejemplos=[("muestra una lista con 3 veces hola", "print(['hola'] * 3)")],
    ),
    Entrada(
        python="[[] for _ in range(n)]",
        formas=["lista (de|con) {n} (listas vacias|listas)"],
        codigo=_listas_vacias,
        tipo="list",
        descripcion="Una lista de listas vacías (cada una distinta)",
        ejemplos=[("grupos vale una lista de 3 listas vacías", "grupos = [[] for _ in range(3)]")],
    ),
    Entrada(
        python="list(range(a, b + 1))",
        formas=[
            "lista (con|de) (numeros|valores|enteros) (de|desde|entre) {a} (a|hasta|y) {b}",
            "lista (con|de) todos los (numeros|valores|enteros) (de|desde|entre) {a} (a|hasta|y) {b}",
        ],
        codigo=_lista_numeros,
        tipo="list",
        descripcion="Una lista con los números de uno a otro (los dos incluidos)",
        ejemplos=[("muestra una lista con los números del 1 al 10", "print(list(range(1, 11)))")],
    ),
    Entrada(
        python="list(range(a, b + 1)) (lista del 1 al 10)",
        formas=["lista (de|desde|entre) {a} (a|hasta|y) {b}"],
        codigo=_lista_del_al,
        tipo="list",
        descripcion="Una lista con los números de uno a otro, dicho más corto: «una lista del 1 al 10»",
        nota="Si ya hay una variable que se llama «lista», «lista del 2 al 4» es un trozo de esa variable.",
        ejemplos=[("numeros vale una lista del 1 al 5", "numeros = list(range(1, 6))")],
    ),
    Entrada(
        python="lista + otra",
        formas=[
            "<colecciones_juntar> {a} (y|e|con) {b}",
            "{a} (seguida de|seguido de|seguidas de|seguidos de) {b}",
            "{a} (unida|unido|unidas|unidos|pegada|pegado|concatenada|concatenado|junto|junta|juntos|juntas) (a|con) {b}",
        ],
        codigo=_juntar,
        descripcion="Junta dos listas en una (o dos diccionarios, o dos conjuntos)",
        nota="Para enseñarlas juntas: «muestra junta lista con numeros».",
        ejemplos=[
            ("ambas vale junta lista y numeros", "ambas = lista + numeros"),
            ("muestra junta lista con numeros", "print(lista + numeros)"),
            ("muestra junta d y persona", "print({**d, **persona})"),
        ],
    ),
    Entrada(
        python="print(lista + otra)",
        formas=["<mostrar> <colecciones_juntar> {a} (y|e) {b}"],
        codigo=_mostrar_juntos,
        clase="sentencia",
        descripcion="Enseña dos listas juntas en una",
        ejemplos=[("muestra junta lista y numeros", "print(lista + numeros)")],
    ),
    Entrada(
        python="nombre = [a, b, c]",
        formas=[
            "<colecciones_crear> [nueva] lista [vacia] [<colecciones_llamada>] {d:destino} [vacia]",
            "<colecciones_crear> [nueva] lista [<colecciones_llamada>] {d:destino} (con|que tenga|que tiene) {xs:lista}",
        ],
        codigo=_crear_coleccion("list"),
        clase="sentencia",
        descripcion="Crea una lista con un nombre (vacía o con lo que se diga)",
        ejemplos=[
            ("crea una lista vacía llamada compra", "compra = []"),
            ("crea una lista llamada compra con pan, leche y huevos", "compra = ['pan', 'leche', 'huevos']"),
            ("crea la lista notas con 7 y 9", "notas = [7, 9]"),
        ],
    ),
    Entrada(
        python="nombre = {clave: valor}",
        formas=[
            "<colecciones_crear> [nuevo|nueva] (diccionario|agenda) [vacio|vacia] [<colecciones_llamada>] {d:destino} [vacio|vacia]",
            "<colecciones_crear> [nuevo|nueva] (diccionario|agenda) [<colecciones_llamada>] {d:destino} (con|que tenga|que tiene) {ps:pares}",
        ],
        codigo=_crear_coleccion("dict"),
        clase="sentencia",
        categoria=DICCIONARIOS,
        descripcion="Crea un diccionario con un nombre (vacío o con sus claves y valores)",
        ejemplos=[
            ("crea un diccionario vacío llamado agenda", "agenda = {}"),
            ("crea un diccionario llamado ficha con nombre Ana y edad 20", "ficha = {'nombre': 'Ana', 'edad': 20}"),
        ],
    ),
    Entrada(
        python="nombre = {a, b, c}",
        formas=[
            "<colecciones_crear> [nuevo] conjunto [vacio] [<colecciones_llamada>] {d:destino} [vacio]",
            "<colecciones_crear> [nuevo] conjunto [<colecciones_llamada>] {d:destino} (con|que tenga|que tiene) {xs:lista}",
        ],
        codigo=_crear_coleccion("set"),
        clase="sentencia",
        categoria=CONJUNTOS,
        descripcion="Crea un conjunto con un nombre (vacío o con lo que se diga)",
        ejemplos=[
            ("crea un conjunto vacío llamado vistos", "vistos = set()"),
            ("crea un conjunto llamado vistos con 1, 2 y 3", "vistos = {1, 2, 3}"),
            ("crea un conjunto llamado paises con España y Francia", "paises = {'España', 'Francia'}"),
        ],
    ),
    Entrada(
        python="nombre = (a, b)",
        formas=[
            "<colecciones_crear> [nueva] (tupla|pareja) [<colecciones_llamada>] {d:destino} (con|que tenga|que tiene|de) {xs:lista}",
        ],
        codigo=_crear_coleccion("tuple"),
        clase="sentencia",
        descripcion="Crea una tupla con un nombre y sus elementos",
        ejemplos=[("crea una tupla llamada punto con 3 y 4", "punto = (3, 4)")],
    ),
    Entrada(
        python="print(lista[0], lista[-1])",
        formas=["<mostrar> (primero|primera|primer elemento) y (ultimo|ultima|ultimo elemento) %s {l}" % _DE],
        codigo=_mostrar_primero_y_ultimo,
        clase="sentencia",
        descripcion="Enseña el primer y el último elemento",
        ejemplos=[("muestra el primero y el último de lista", "print(lista[0], lista[-1])")],
    ),
    Entrada(
        python="print([a, b, c])",
        formas=["<mostrar> (lista|tupla|pareja|par|conjunto|grupo|diccionario|ficha|agenda) (con|de|del) {xs:texto}"],
        codigo=_mostrar_coleccion,
        clase="sentencia",
        descripcion="Enseña una lista (o una tupla, un conjunto, un diccionario) dicha allí mismo",
        nota="«muestra una lista con 1, 2 y 3» enseña una sola lista, no tres cosas.",
        ejemplos=[
            ("muestra una lista con 1, 2 y 3", "print([1, 2, 3])"),
            ("muestra la tupla de a y b", "print((a, b))"),
            ("muestra una lista con pan, leche y huevos", "print(['pan', 'leche', 'huevos'])"),
            ("muestra una lista con los números entre 1 y 5", "print(list(range(1, 6)))"),
        ],
    ),
    Entrada(
        python="list(dict.fromkeys(lista))",
        formas=[
            "{x} sin (duplicados|repeticiones|repetir|elementos repetidos|valores repetidos)",
            "{x} sin repetidos (en orden|manteniendo el orden|sin desordenar|sin cambiar el orden|en el mismo orden)",
            "[los|las] (elementos|valores|numeros|palabras|nombres) (distintos|distintas|diferentes|unicos|unicas|sin repetir) (de|del|en) {x}",
            "(los|las) (distintos|distintas|diferentes) (de|del|en) {x}",
        ],
        codigo=_sin_repetidos,
        precedencia=POSTFIJO,
        descripcion="Una lista sin repetidos, en el mismo orden",
        ejemplos=[("muestra lista sin duplicados", "print(list(dict.fromkeys(lista)))")],
    ),
    Entrada(
        python="list(x)",
        formas=[
            "<colecciones_convertir> {x} (a|en) lista",
            "{x} (convertido en|convertida en|convertidos en|convertidas en|pasado a|pasada a) lista",
        ],
        codigo=_convertir("list", "list"),
        tipo="list",
        precedencia=POSTFIJO,
        descripcion="Convierte en lista (un conjunto, una tupla, las letras de un texto...)",
        ejemplos=[("muestra convierte colores en lista", "print(list(colores))")],
    ),
    Entrada(
        python="tuple(x)",
        formas=[
            "<colecciones_convertir> {x} (a|en) tupla",
            "{x} (como|convertido en|convertida en|convertidos en|convertidas en|pasado a|pasada a) tupla",
        ],
        codigo=_convertir("tuple", "tuple"),
        tipo="tuple",
        precedencia=POSTFIJO,
        descripcion="Convierte en tupla (una lista que ya no se puede cambiar)",
        ejemplos=[("muestra convierte lista en tupla", "print(tuple(lista))"), ("punto vale numeros como tupla", "punto = tuple(numeros)")],
    ),
    Entrada(
        python="set(x)",
        formas=[
            "<colecciones_convertir> {x} (a|en) conjunto",
            "{x} (como|convertido en|convertida en|convertidos en|convertidas en|pasado a|pasada a) conjunto",
            "conjunto (de|con) (los elementos de|todo lo de|lo de|los de) {x}",
        ],
        codigo=_convertir("set", "set"),
        tipo="set",
        precedencia=POSTFIJO,
        categoria=CONJUNTOS,
        descripcion="Convierte en conjunto (sin repetidos y sin orden)",
        ejemplos=[("vistos vale lista como conjunto", "vistos = set(lista)")],
    ),
    Entrada(
        python="dict(x)",
        formas=[
            "<colecciones_convertir> {x} (a|en) diccionario",
            "{x} (como|convertido en|convertida en|convertidos en|convertidas en|pasado a|pasada a) diccionario",
        ],
        codigo=_convertir("dict", "dict"),
        tipo="dict",
        precedencia=POSTFIJO,
        categoria=DICCIONARIOS,
        descripcion="Convierte en diccionario una lista de parejas (clave, valor)",
        ejemplos=[
            (
                "parejas vale los pares de persona\nagenda vale convierte parejas en diccionario",
                "parejas = list(persona.items())\nagenda = dict(parejas)",
            )
        ],
    ),
    # --- Tablas (listas de listas) -----------------------------------------------
    Entrada(
        python="tabla[f - 1][c - 1]",
        formas=[
            "fila {f} [y|,] columna {c} %s {t}" % _DE,
            "(casilla|celda) {f} , {c} %s {t}" % _DE,
            "(casilla|celda) [de] [la] fila {f} [y] [de] [la] columna {c} %s {t}" % _DE,
        ],
        codigo=_celda,
        descripcion="Una casilla de una tabla (una lista de listas): fila y columna, desde la 1",
        ejemplos=[("muestra fila 2 columna 1 de [[1, 2], [3, 4]]", "print([[1, 2], [3, 4]][1][0])")],
    ),
    Entrada(
        python="tabla[f - 1]",
        formas=["fila {f} %s {t}" % _DE],
        codigo=_fila,
        descripcion="Una fila de una tabla (una lista de listas)",
        ejemplos=[("muestra la fila 1 de [[1, 2], [3, 4]]", "print([[1, 2], [3, 4]][0])")],
    ),
    Entrada(
        python="[fila[c - 1] for fila in tabla]",
        formas=["columna {c} %s {t}" % _DE],
        codigo=_columna,
        tipo="list",
        descripcion="Una columna de una tabla: el elemento de esa posición de cada fila",
        ejemplos=[("muestra la columna 2 de [[1, 2], [3, 4]]", "print([_fila[1] for _fila in [[1, 2], [3, 4]]])")],
    ),
    Entrada(
        python="[[0] * c for _ in range(f)]",
        formas=[
            "(tabla|matriz|tablero|cuadricula|rejilla) (de|con) {f} (filas|fila) (y|por|x) {c} (columnas|columna) [(de|con|llena de|lleno de|llenas de) {x}]",
            "(tabla|matriz|tablero|cuadricula|rejilla) (de|con) {f} (por|x) {c} [(de|con|llena de|lleno de) {x}]",
        ],
        codigo=_tabla,
        tipo="list",
        texto_en=("x",),
        descripcion="Una tabla nueva (lista de listas) de tantas filas por tantas columnas, con ceros",
        nota="Se puede decir con qué se llena: «de espacios», «de guiones», «de 1».",
        ejemplos=[("tablero vale un tablero de 3 por 3", "tablero = [[0] * 3 for _ in range(3)]")],
    ),
    # --- Tuplas --------------------------------------------------------------------
    Entrada(
        python="a, b = tupla",
        formas=["(reparte|repartir|desempaqueta|desempaquetar|desglosa|desglosar) {t} (en|entre) {ds:destino}"],
        codigo=_repartir,
        clase="sentencia",
        descripcion="Reparte los elementos de una tupla (o lista) en varias variables",
        ejemplos=[("reparte numeros en a, b y c", "a, b, c = numeros")],
    ),
    # --- Diccionarios -------------------------------------------------------------
    Entrada(
        python="d[clave]",
        formas=["{k} (de|del) {d}"],
        codigo=_dato_de_mapa,
        precedencia=POSTFIJO,
        categoria=DICCIONARIOS,
        descripcion="Lo que un diccionario guarda para una clave (una agenda, una lista de precios): "
        "«el precio de fruta», con un diccionario «precios»",
        nota="El diccionario se dice en singular («el precio de pera», si se llama «precios») o tal cual "
        "(«agenda de nombre»). Lo que va detrás de «de» es la clave: una variable vale lo que guarda.",
        ejemplos=[
            (
                "precios vale diccionario con manzana 2 y pera 3\nfruta vale pera\nmuestra el precio de fruta",
                "precios = {'manzana': 2, 'pera': 3}\nfruta = 'pera'\nprint(precios[fruta])",
            ),
            (
                "precios vale diccionario con manzana 2 y pera 3\nel precio de kiwi vale 4",
                "precios = {'manzana': 2, 'pera': 3}\nprecios['kiwi'] = 4",
            ),
            ("datos de frase vale 5", "datos[frase] = 5"),
        ],
    ),
    Entrada(
        python="d[clave] (diciendo la clave)",
        formas=[
            "(lo que hay|lo que esta|lo guardado|lo apuntado|lo anotado) en {d} (para|con la clave|en la clave|bajo la clave) {k:valor}",
            "(lo que guarda|lo que tiene|lo que dice|lo que pone) {d} (para|con la clave|en la clave|bajo la clave) {k:valor}",
            "{d} (con la clave|en la clave|bajo la clave) {k:valor}",
        ],
        codigo=_en_la_clave,
        precedencia=POSTFIJO,
        categoria=DICCIONARIOS,
        texto_en=("k",),
        descripcion="Lo que un diccionario guarda para una clave, diciéndolo todo",
        ejemplos=[
            ("muestra lo que hay en datos para frase", "print(datos[frase])"),
            ("muestra lo que guarda datos para frase", "print(datos[frase])"),
            ("muestra datos con la clave frase", "print(datos[frase])"),
        ],
    ),
    Entrada(
        python="d[clave] = valor",
        formas=[
            "(guarda|guardar|pon|poner|apunta|apuntar|anota|anotar|mete|meter) {x:valor} en {d:destino} (para|con la clave|en la clave|bajo la clave|con clave) {k:valor}",
            "(guarda|guardar|pon|poner|apunta|apuntar|anota|anotar|mete|meter) en {d} {x:valor} (para|con la clave|en la clave|bajo la clave|con clave) {k:valor}",
        ],
        codigo=_guardar_en_la_clave,
        clase="sentencia",
        categoria=DICCIONARIOS,
        texto_en=("x", "k"),
        descripcion="Guarda algo en un diccionario para una clave (una variable vale lo que guarda)",
        ejemplos=[
            ("guarda 5 en datos para frase", "datos[frase] = 5"),
            ("apunta 600 en datos con la clave Ana", "datos['Ana'] = 600"),
        ],
    ),
    Entrada(
        python="d['clave']",
        formas=["{k} (de|del) {d}", "(valor de|lo que vale) {k} (en|dentro de) {d}"],
        codigo=_dato,
        precedencia=POSTFIJO,
        categoria=DICCIONARIOS,
        descripcion="Un dato de un diccionario o de un objeto: «nombre de persona»",
        ejemplos=[("muestra nombre de persona", "print(persona['nombre'])"), ("edad de persona vale 30", "persona['edad'] = 30")],
    ),
    Entrada(
        python="d['clave']['otra']",
        formas=["{k} (de|del) {k2} (de|del) {d}"],
        codigo=_dato_anidado,
        precedencia=POSTFIJO,
        categoria=DICCIONARIOS,
        descripcion="Un dato de un diccionario que está dentro de otro: «la ciudad de la dirección de persona»",
        ejemplos=[
            (
                "persona vale diccionario con nombre Ana y casa diccionario con ciudad Lugo\n"
                "muestra la ciudad de la casa de persona",
                "persona = {'nombre': 'Ana', 'casa': {'ciudad': 'Lugo'}}\nprint(persona['casa']['ciudad'])",
            )
        ],
    ),
    Entrada(
        python="d.get('clave', otro)",
        formas=[
            "{k} (de|del) {d} o {x} si no (esta|existe|hay|aparece|la tiene|lo tiene|tiene|la hay|lo hay)",
            "{k} (de|del) {d} (o|y) por defecto {x}",
            "{k} (de|del) {d} (con|y) [el] valor por defecto {x}",
            "{k} (de|del) {d} o {x}",
        ],
        codigo=_dato_o,
        precedencia=POSTFIJO,
        categoria=DICCIONARIOS,
        texto_en=("x",),
        descripcion="Un dato de un diccionario, o otro valor si no está",
        ejemplos=[
            ("muestra la edad de persona o 0 si no está", "print(persona.get('edad', 0))"),
            ("muestra la ciudad de persona o desconocida si no está", "print(persona.get('ciudad', 'desconocida'))"),
        ],
    ),
    Entrada(
        python="list(d.keys())",
        formas=["(claves|las claves|nombres de los datos|los nombres de los datos) de {d}"],
        codigo=_claves,
        tipo="list",
        categoria=DICCIONARIOS,
        descripcion="Las claves de un diccionario",
        ejemplos=[("muestra las claves de persona", "print(list(persona.keys()))")],
    ),
    Entrada(
        python="list(d.values())",
        formas=["(valores|los valores|datos|los datos) de {d}"],
        codigo=_valores,
        tipo="list",
        categoria=DICCIONARIOS,
        descripcion="Los valores de un diccionario",
        ejemplos=[("muestra los valores de persona", "print(list(persona.values()))")],
    ),
    Entrada(
        python="list(d.items())",
        formas=[
            "claves y valores %s {d}" % _DE,
            "(claves|datos) con (sus|su) valores %s {d}" % _DE,
            "(parejas|pares|pares clave valor|parejas clave valor|pares de clave y valor|parejas de clave y valor) %s {d}" % _DE,
        ],
        codigo=_parejas,
        tipo="list",
        categoria=DICCIONARIOS,
        descripcion="Las parejas (clave, valor) de un diccionario",
        ejemplos=[
            ("muestra las parejas de persona", "print(list(persona.items()))"),
            ("parejas vale las claves y valores de persona", "parejas = list(persona.items())"),
        ],
    ),
    Entrada(
        python="print(list(d.items()))",
        formas=["<mostrar> claves y valores %s {d}" % _DE],
        codigo=_mostrar_parejas,
        clase="sentencia",
        categoria=DICCIONARIOS,
        descripcion="Enseña las parejas (clave, valor) de un diccionario",
        ejemplos=[("muestra las claves y los valores de persona", "print(list(persona.items()))")],
    ),
    Entrada(
        python="'clave' in d",
        formas=[
            "{d} (tiene|contiene|incluye|lleva) (clave|dato|campo) {k}",
            "{k} (es|sea) [una] clave %s {d}" % "(de|del|en)",
            "existe [la] (clave|dato) {k} en {d}",
            "[la] clave {k} (esta|existe|aparece) (en|dentro de) {d}",
        ],
        codigo=_tiene_clave(False),
        precedencia=COMPARACION,
        tipo="bool",
        categoria=DICCIONARIOS,
        descripcion="Si un diccionario tiene una clave",
        ejemplos=[("si persona tiene la clave edad", "if 'edad' in persona:\n    pass")],
    ),
    Entrada(
        python="'clave' not in d",
        formas=[
            "{d} no (tiene|contiene|incluye|lleva) [ninguna] (clave|dato|campo) {k}",
            "{k} no (es|sea) [una] clave %s {d}" % "(de|del|en)",
            "no existe [la] (clave|dato) {k} en {d}",
            "[la] clave {k} no (esta|existe|aparece) (en|dentro de) {d}",
        ],
        codigo=_tiene_clave(True),
        precedencia=COMPARACION,
        tipo="bool",
        categoria=DICCIONARIOS,
        descripcion="Si a un diccionario le falta una clave",
        ejemplos=[("si persona no tiene la clave ciudad", "if 'ciudad' not in persona:\n    pass")],
    ),
    Entrada(
        python="d['clave'] = valor",
        formas=["<anadir> a {d} {ps:pares}", "<anadir> {ps:pares} (a|en) {d:destino}"],
        codigo=_poner_pares,
        clase="sentencia",
        categoria=DICCIONARIOS,
        descripcion="Añade a un diccionario una clave con su valor (o varias)",
        ejemplos=[
            ("añade a persona ciudad Madrid", "persona['ciudad'] = 'Madrid'"),
            ("añade la altura 170 a persona", "persona['altura'] = 170"),
            ("añade a datos ciudad Lugo y edad 30", "datos.update({'ciudad': 'Lugo', 'edad': 30})"),
        ],
    ),
    Entrada(
        python="d['clave'] = valor (con «clave» y «valor»)",
        formas=[
            "<anadir> a {d} [la|una] clave {k} con [el] valor {x:valor}",
            "<anadir> [la|una] clave {k} con [el] valor {x:valor} (a|en) {d:destino}",
        ],
        codigo=_poner_clave,
        clase="sentencia",
        categoria=DICCIONARIOS,
        texto_en=("x",),
        descripcion="Añade a un diccionario una clave con su valor, diciéndolo todo",
        ejemplos=[("añade a persona la clave ciudad con el valor Madrid", "persona['ciudad'] = 'Madrid'")],
    ),
    Entrada(
        python="d.pop('clave', None)",
        formas=["<quitar> (clave|dato|campo|entrada) {k} %s {d:destino}" % _DE],
        codigo=_quitar_clave,
        clase="sentencia",
        categoria=DICCIONARIOS,
        descripcion="Quita una clave (y su valor) de un diccionario",
        nota="También vale «quita la edad de persona». Si la clave no está, no pasa nada.",
        ejemplos=[("quita la clave edad de persona", "persona.pop('edad', None)"), ("quita la edad de persona", "persona.pop('edad', None)")],
    ),
    Entrada(
        python="dict(zip(claves, valores))",
        formas=[
            "diccionario (con|de) claves [de] {k} y valores [de] {x}",
            "diccionario (con|de) {k} (como claves|de claves) y {x} (como valores|de valores)",
            "<colecciones_juntar> {k} (y|con) {x} (en|como) diccionario",
        ],
        codigo=_diccionario_de_listas,
        tipo="dict",
        categoria=DICCIONARIOS,
        descripcion="Un diccionario con las claves de una lista y los valores de otra",
        ejemplos=[("muestra diccionario con las claves de palabras y los valores de lista", "print(dict(zip(palabras, lista)))")],
    ),
    Entrada(
        python="dict.fromkeys(claves, valor)",
        formas=[
            "diccionario (con|de) claves [de] {k} (y|con) [el] valor {x}",
            "diccionario (con|de) claves [de] {k} (todas a|todas con|a) {x}",
        ],
        codigo=_diccionario_con_valor,
        tipo="dict",
        categoria=DICCIONARIOS,
        descripcion="Un diccionario con unas claves y el mismo valor para todas",
        ejemplos=[("cuenta vale diccionario con las claves de palabras a 0", "cuenta = dict.fromkeys(palabras, 0)")],
    ),
    Entrada(
        python="next(k for k, v in d.items() if v == x)",
        formas=[
            "clave (con el valor|que tiene el valor|cuyo valor es|del valor|que vale) {x} (en|de|del) {d}",
            "clave (de|del) {d} (con el valor|que tiene el valor|cuyo valor es|que vale) {x}",
        ],
        codigo=_clave_de_valor,
        categoria=DICCIONARIOS,
        descripcion="La clave que tiene un valor (nada si ninguna lo tiene)",
        ejemplos=[("muestra la clave con el valor 20 en persona", "print(next((_k for _k, _v in persona.items() if _v == 20), None))")],
    ),
    Entrada(
        python="len(d)",
        formas=[
            "(cuantas claves|cuantos datos|cuantas parejas|cuantas entradas) (tiene|hay en) {d}",
            "(numero de claves|cantidad de claves|numero de datos|cantidad de datos) (de|en|del) {d}",
        ],
        codigo=_cuantas_claves,
        tipo="int",
        categoria=DICCIONARIOS,
        descripcion="Cuántas claves tiene un diccionario",
        ejemplos=[("muestra cuántas claves tiene persona", "print(len(persona))")],
    ),
    # --- Conjuntos ------------------------------------------------------------------
    Entrada(
        python="a | b",
        formas=[
            "union (de|entre) {a} (y|e|con) {b}",
            "los de {a} y los de {b} [juntos|juntas|todos|todas] sin (repetir|repetidos|repeticiones|duplicados)",
            "todos los de {a} y {b} sin (repetir|repetidos|repeticiones|duplicados)",
        ],
        codigo=_union,
        categoria=CONJUNTOS,
        descripcion="Los que están en uno o en otro, sin repetir (la unión)",
        ejemplos=[
            ("muestra la unión de colores y {'azul'}", "print(colores | {'azul'})"),
            ("muestra los de lista y los de numeros juntos sin repetir", "print(list(dict.fromkeys(lista + numeros)))"),
        ],
    ),
    Entrada(
        python="a & b",
        formas=[
            # Con «los» delante también, para que no se lo quede otra forma que empiece por «los».
            "[los|las] comunes (a|de|entre|en) {a} (y|e|con) {b}",
            "[los|las] (elementos|valores|numeros|cosas) (comunes|en comun) (a|de|entre|en) {a} (y|e|con) {b}",
            "interseccion (de|entre) {a} (y|e|con) {b}",
            "que (estan|esten) en {a} y (en|tambien en) {b}",
            "que tienen en comun {a} y {b}",
        ],
        codigo=_comunes,
        categoria=CONJUNTOS,
        descripcion="Los que están en los dos (los comunes)",
        ejemplos=[
            ("muestra los comunes a colores y {'rojo', 'azul'}", "print(colores & {'rojo', 'azul'})"),
            ("muestra los que están en lista y en numeros", "print([_x for _x in dict.fromkeys(lista) if _x in numeros])"),
        ],
    ),
    Entrada(
        python="a - b",
        formas=[
            "los de {a} que no (estan|esten|aparecen|aparezcan) en {b}",
            "que (estan|esten) en {a} (pero no|y no) [estan|esten] en {b}",
            "diferencia (de|entre) {a} y {b}",
            "{a} (sin|quitando|salvo|menos) (los de|lo de|los elementos de|los que estan en) {b}",
        ],
        codigo=_diferencia,
        categoria=CONJUNTOS,
        descripcion="Los que están en el primero pero no en el segundo (la diferencia)",
        ejemplos=[
            ("muestra los de colores que no están en {'rojo'}", "print(colores - {'rojo'})"),
            ("muestra lista sin los de numeros", "print([_x for _x in lista if _x not in numeros])"),
        ],
    ),
    Entrada(
        python="a ^ b",
        formas=[
            "que (estan|esten) (en uno solo de|solo en uno de|en solo uno de) {a} y {b}",
            "diferencia simetrica (de|entre) {a} y {b}",
            "no comunes (a|de|entre) {a} y {b}",
        ],
        codigo=_solo_en_uno,
        categoria=CONJUNTOS,
        descripcion="Los que están solo en uno de los dos (no en los dos)",
        ejemplos=[("muestra los que están solo en uno de colores y {'rojo', 'azul'}", "print(colores ^ {'rojo', 'azul'})")],
    ),
    Entrada(
        python="a <= b",
        formas=[
            "{a} (es|sea|son|sean) [un] subconjunto %s {b}" % _DE,
            "todos los de {a} (estan|esten) en {b}",
        ],
        codigo=_incluido("<="),
        precedencia=COMPARACION,
        tipo="bool",
        categoria=CONJUNTOS,
        descripcion="Si todos los de un grupo están también en otro",
        ejemplos=[("si colores es subconjunto de {'rojo', 'verde', 'azul'}", "if colores <= {'rojo', 'verde', 'azul'}:\n    pass")],
    ),
    Entrada(
        python="a <= b (dentro de)",
        formas=[
            "{a} (esta|estan|este|esten) (dentro de|contenido en|contenida en|contenidos en|contenidas en|incluido en|incluida en|incluidos en|incluidas en) {b}",
        ],
        codigo=_dentro_de_grupo,
        precedencia=COMPARACION,
        tipo="bool",
        categoria=CONJUNTOS,
        descripcion="Si todos los de un conjunto están dentro de otro",
        ejemplos=[("si colores está dentro de {'rojo', 'verde', 'azul'}", "if colores <= {'rojo', 'verde', 'azul'}:\n    pass")],
    ),
    Entrada(
        python="a <= b (parte de)",
        formas=["{a} (es|sea|son|sean|forma|forman) parte %s {b}" % _DE],
        codigo=_parte_de,
        precedencia=COMPARACION,
        tipo="bool",
        categoria=CONJUNTOS,
        descripcion="Si algo es parte de un grupo (un elemento, o todos los de otro grupo)",
        ejemplos=[("si {'rojo'} es parte de colores", "if {'rojo'} <= colores:\n    pass")],
    ),
    Entrada(
        python="a >= b",
        formas=[
            "{a} (es|sea|son|sean) [un] superconjunto %s {b}" % _DE,
            "{a} (contiene|incluye|tiene) (todos los de|a todos los de|todo lo de|todos los elementos de) {b}",
        ],
        codigo=_incluido(">="),
        precedencia=COMPARACION,
        tipo="bool",
        categoria=CONJUNTOS,
        descripcion="Si un grupo tiene todos los de otro",
        ejemplos=[("si colores contiene todos los de {'rojo'}", "if colores >= {'rojo'}:\n    pass")],
    ),
    Entrada(
        python="a.isdisjoint(b)",
        formas=[
            "{a} y {b} no (tienen|tengan) nada en comun",
            "{a} no (tiene|tenga) nada en comun con {b}",
        ],
        codigo=_sin_nada_comun(False),
        precedencia=COMPARACION,
        tipo="bool",
        categoria=CONJUNTOS,
        descripcion="Si dos grupos no tienen ningún elemento en común",
        ejemplos=[("si colores no tiene nada en común con {'azul'}", "if colores.isdisjoint({'azul'}):\n    pass")],
    ),
    Entrada(
        python="not a.isdisjoint(b)",
        formas=[
            "{a} y {b} (tienen|tengan) (algo|alguno|algun elemento|elementos) en comun",
            "{a} (tiene|tenga) (algo|alguno|algun elemento|elementos) en comun con {b}",
        ],
        codigo=_sin_nada_comun(True),
        precedencia=COMPARACION,
        tipo="bool",
        categoria=CONJUNTOS,
        descripcion="Si dos grupos tienen algún elemento en común",
        ejemplos=[("si lista y numeros tienen algo en común", "if not set(lista).isdisjoint(numeros):\n    pass")],
    ),
    # --- Otras ------------------------------------------------------------------------
    Entrada(
        python="x (dicho con su tipo)",
        formas=["(lista|listado|tupla|diccionario|conjunto|tabla|matriz) {x}"],
        codigo=_variable_con_tipo,
        precedencia=POSTFIJO,
        descripcion="Una variable que ya existe, dicha con su tipo delante: «la lista compra»",
        ejemplos=[("muestra la lista frutas", "print(frutas)"), ("añade kiwi a la lista frutas", "frutas.append('kiwi')")],
    ),
    Entrada(
        python="lista.copy()",
        formas=["(copia|una copia|copia de|una copia de) {x}"],
        codigo=_copia,
        descripcion="Una copia (para cambiarla sin tocar la original)",
        ejemplos=[("copia vale una copia de lista", "copia = lista.copy()")],
    ),
]
