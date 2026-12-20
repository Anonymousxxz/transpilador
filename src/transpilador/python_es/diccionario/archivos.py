"""Archivos: leer, escribir, añadir líneas, contar, copiar, mover, borrar,
abrir un archivo para trabajar con él dentro de un bloque y las partes de
una ruta («la extensión de foto.png»).

(En Python: ``open``, ``with``, ``os``, ``os.path`` y ``shutil``.)

Una ruta se escribe tal cual («notas.txt», «fotos/a.png»), entre comillas o
con una variable. Si la frase no dice «archivo», «fichero» o «carpeta», la
ruta tiene que parecerlo: con extensión o con «/», o una variable con nombre
de ruta (``ruta``, ``archivo``...) o cuyo valor lo parezca. Así «las líneas de
texto» sigue siendo cosa de los textos y «copia lista a otra» no toca el disco.
"""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, Set

from ...normalizar import normalizar
from ..formas import RELLENO, definir_macros_py
from ..lexico import PALABRA, SIMBOLO
from ..nodos import Nodo, Resultado, literal
from . import COMPARACION, Entrada

CATEGORIA = "Archivos"

Valores = Dict[str, Any]

definir_macros_py(
    {
        "archivos_fichero": ["archivo", "fichero", "documento"],
        "archivos_carpeta": ["carpeta", "directorio"],
        "archivos_llamado": [
            "como", "llamado", "llamada", "llamandolo", "llamandola", "y llamalo", "y llamala",
            "con el nombre", "con el nombre de", "de nombre",
        ],
    }
)

#: Tipo (para el analizador) de un archivo abierto con «abre notas.txt como f».
ABIERTO = "archivo_abierto"

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------

#: Palabras que dicen que lo que va al lado es una ruta («el archivo X», «la carpeta X»).
_NOMBRES_RUTA = frozenset(
    "archivo archivos fichero ficheros documento documentos carpeta carpetas directorio directorios json csv".split()
)
#: Verbos tras los que solo puede venir una carpeta («entra en fotos»).
_VERBOS_RUTA = frozenset("entra entrar accede acceder metete situate".split())
#: Palabras que pueden ir entre ese nombre y la ruta («la carpeta llamada fotos»).
_ENTRE = RELLENO | frozenset(
    "de del a al en llamado llamada que se llama nombre con vacia vacio nueva nuevo texto".split()
)
#: «la carpeta actual»: la carpeta en la que se está trabajando.
_ACTUAL = frozenset(["actual", "de trabajo", "de ahora", "en la que estoy", "donde estoy"])
#: Pistas en el nombre de una variable de que guarda una ruta.
_PISTAS_RUTA = ("ruta", "archivo", "fichero", "carpeta", "directorio", "path", "file", "camino", "destino", "origen")
#: Código de expresiones del diccionario que dan una ruta.
_CODIGO_RUTA = ("os.path.", "os.getcwd()", "tempfile.gettempdir()", "sys.argv[", "os.environ")

_RE_SIN_ESPACIOS = re.compile(r"[\w~][\w.\-/~]*")
_RE_EXTENSION = re.compile(r"\w\.[A-Za-z0-9]{1,8}$")
_RE_ATRIBUTO = re.compile(r"([A-Za-z_]\w*)\.(\w+)")


def parece_archivo(texto: str) -> bool:
    """True si un texto tiene pinta de nombre de archivo: «notas.txt», «fotos/a.png»."""
    texto = texto.strip()
    return bool(texto) and "\n" not in texto and ("/" in texto or bool(_RE_EXTENSION.search(texto)))


def _clave(p: Any, i: int) -> Optional[str]:
    if 0 <= i < p.n and p.t[i].tipo in (PALABRA, SIMBOLO):
        return p.t[i].clave
    return None


def _explicita(nodo: Nodo, p: Any) -> bool:
    """¿Dice la frase que es una ruta? («el archivo X», «entra en X», «X es una carpeta», «X existe»)."""
    k = nodo.inicio - 1
    while k >= 0 and _clave(p, k) in _ENTRE:
        k -= 1
    if k >= 0 and (_clave(p, k) in _NOMBRES_RUTA or _clave(p, k) in _VERBOS_RUTA):
        return True
    k = nodo.fin
    while k < p.n and _clave(p, k) in ("no", "es", "sea", "un", "una"):
        k += 1
    return k < p.n and (_clave(p, k) in _NOMBRES_RUTA or _clave(p, k) == "existe")


def _variable_de_ruta(nodo: Nodo, p: Any) -> bool:
    """Una variable que guarda una ruta: por su nombre (``ruta``...) o por su valor."""
    nombre = normalizar(nodo.codigo)
    if any(pista in nombre for pista in _PISTAS_RUTA):
        return True
    valor = p.sim.ns.get(nodo.codigo)
    if isinstance(valor, os.PathLike):
        return True
    return isinstance(valor, str) and len(valor) < 300 and parece_archivo(valor)


def _de_crudo(crudo: str, nodo: Nodo) -> Optional[Nodo]:
    if crudo and _RE_SIN_ESPACIOS.fullmatch(crudo):
        return literal(crudo, inicio=nodo.inicio, fin=nodo.fin)
    return None


def ruta(nodo: Any, p: Any, explicita: Optional[bool] = None) -> Optional[Nodo]:
    """La ruta que hay en un hueco (o None si no lo parece).

    Las palabras sueltas se toman tal cual (``notas.txt`` → ``'notas.txt'``)
    y sin penalizar, porque un nombre de archivo no tiene por qué ser una
    palabra conocida.
    """
    if not isinstance(nodo, Nodo):
        return None
    if explicita is None:
        explicita = _explicita(nodo, p)
    crudo = p.texto_original(nodo.inicio, nodo.fin) if nodo.fin > nodo.inicio else ""
    if explicita and normalizar(crudo) in _ACTUAL:
        return p.nodo("os.getcwd()", "str", importa=("os",), inicio=nodo.inicio, fin=nodo.fin)
    if nodo.desconocidas or nodo.dudoso:
        # «notas.txt», «fotos», «fotos/a.png»: palabras que no son variables.
        limpio = _de_crudo(crudo, nodo)
        if limpio is not None and (explicita or parece_archivo(crudo)):
            return limpio
        return nodo if explicita else None  # «la carpeta mis fotos»: vale, pero penaliza
    if nodo.tipo == ABIERTO:
        return None
    if nodo.es_literal:
        if isinstance(nodo.valor, str):
            return nodo if explicita or parece_archivo(nodo.valor) else None
        return _de_crudo(crudo, nodo) if explicita else None  # «la carpeta 2024»
    atributo = _RE_ATRIBUTO.fullmatch(nodo.codigo)
    if atributo and crudo == nodo.codigo:
        # «datos.xyz» con una variable «datos»: es un nombre de archivo, no un dato.
        base = p.sim.buscar(atributo.group(1))
        if base is None or base[1] not in ("modulo", "objeto", "clase"):
            return _de_crudo(crudo, nodo) if explicita or parece_archivo(crudo) else None
    if nodo.nombre_simple and nodo.codigo == nodo.nombre_simple:
        if nodo.tipo in (None, "str", "objeto"):
            return nodo if explicita or _variable_de_ruta(nodo, p) else None
        # «crea la carpeta datos» aunque haya un diccionario «datos».
        return _de_crudo(crudo, nodo) if explicita else None
    if nodo.tipo in (None, "str") and (explicita or nodo.codigo.startswith(_CODIGO_RUTA)):
        return nodo
    return None


def preparar_rutas(v: Valores, p: Any, *claves: str, explicita: Optional[bool] = None) -> bool:
    """Cambia en ``v`` cada hueco ``claves`` por su ruta; False si alguno no lo es.

    Las órdenes (no las expresiones) cuentan las palabras sueltas de sus
    huecos, por eso la ruta ya limpia se deja en ``v``.
    """
    for clave in claves:
        limpia = ruta(v.get(clave), p, explicita)
        if limpia is None:
            return False
        v[clave] = limpia
    return True


def abierto(nodo: Any, p: Any) -> bool:
    """True si es un archivo ya abierto («abre notas.txt como f» → ``f``)."""
    if not isinstance(nodo, Nodo):
        return False
    if nodo.tipo == ABIERTO:
        return True
    if nodo.nombre_simple and nodo.codigo == nodo.nombre_simple:
        valor = p.sim.ns.get(nodo.codigo)
        return not isinstance(valor, (str, bytes)) and hasattr(valor, "read") and hasattr(valor, "write")
    return False


def palabras_fijas(p: Any, v: Valores) -> Set[str]:
    """Las palabras de la frase que no están dentro de ningún hueco."""
    a, b = p.actual
    tapadas: Set[int] = set()
    for valor in v.values():
        if isinstance(valor, Nodo) and valor.fin > valor.inicio:
            tapadas.update(range(valor.inicio, valor.fin))
    return {p.t[k].clave for k in range(a, b) if k not in tapadas and p.t[k].tipo in (PALABRA, SIMBOLO)}


def extension(nodo: Nodo) -> str:
    """La extensión de una ruta escrita tal cual («datos.json» → «json»), en minúsculas."""
    if nodo.es_literal and isinstance(nodo.valor, str):
        base, punto, ext = nodo.valor.strip().rpartition(".")
        if punto and base and "/" not in ext:
            return ext.lower()
    return ""


# ---------------------------------------------------------------------------
# Leer
# ---------------------------------------------------------------------------


def _leer(v: Valores, p: Any) -> Optional[Nodo]:
    r = v["r"]
    if abierto(r, p):
        return p.nodo("%s.read()" % r.codigo, "str", [r])
    limpia = ruta(r, p)
    if limpia is None:
        return None
    return p.nodo("_es.leer_archivo(%s)" % limpia.codigo, "str", [limpia])


def _mostrar_archivo(v: Valores, p: Any) -> Optional[Resultado]:
    """«lee el archivo notas.txt» como orden: enseña lo que pone."""
    r = v["r"]
    if abierto(r, p):
        return Resultado("print(%s.read(), end='')" % r.codigo)
    if not preparar_rutas(v, p, "r"):
        return None
    return Resultado("print(_es.leer_archivo(%s), end='')" % v["r"].codigo)


def _codigo_lineas(r: Nodo, p: Any) -> Optional[Nodo]:
    """Las líneas de un archivo (por su ruta o ya abierto), sin los saltos de línea."""
    if abierto(r, p):
        return p.nodo("%s.read().splitlines()" % r.codigo, "list", [r])
    limpia = ruta(r, p)
    if limpia is None:
        return None
    return p.nodo("_es.lineas_archivo(%s)" % limpia.codigo, "list", [limpia])


def _lineas(v: Valores, p: Any) -> Optional[Nodo]:
    return _codigo_lineas(v["r"], p)


def _una_linea(cual: str):
    """La primera, la última o la línea n de un archivo."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        lineas = _codigo_lineas(v["r"], p)
        if lineas is None:
            return None
        if cual == "primera":
            return p.nodo("%s[0]" % lineas.codigo, "str", [lineas])
        if cual == "ultima":
            return p.nodo("%s[-1]" % lineas.codigo, "str", [lineas])
        n: Nodo = v["n"]
        if n.tipo not in (None, "int") or n.desconocido:
            return None
        valor = p.entero(n)
        if valor is not None and valor > 0:
            return p.nodo("%s[%d]" % (lineas.codigo, valor - 1), "str", [lineas, n])
        return p.nodo("_es.elemento(%s, %s)" % (lineas.codigo, n.codigo), "str", [lineas, n])

    return codigo


def _varias_lineas(cuales: str):
    """Las primeras o las últimas n líneas de un archivo."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        lineas = _codigo_lineas(v["r"], p)
        n: Nodo = v["n"]
        if lineas is None or n.tipo not in (None, "int") or n.desconocido:
            return None
        trozo = "[:%s]" % n.codigo if cuales == "primeras" else "[-%s:]" % p.envolver(n)
        return p.nodo(lineas.codigo + trozo, "list", [lineas, n])

    return codigo


def _contar(que: str):
    """Cuántas líneas, palabras o letras tiene un archivo."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        r = v["r"]
        if que == "lineas":
            lineas = _codigo_lineas(r, p)
            return None if lineas is None else p.nodo("len(%s)" % lineas.codigo, "int", [lineas])
        contenido = _leer(v, p)
        if contenido is None:
            return None
        if que == "palabras":
            return p.nodo("len(%s.split())" % contenido.codigo, "int", [contenido])
        return p.nodo("len(%s)" % contenido.codigo, "int", [contenido])

    return codigo


def _numeros(v: Valores, p: Any) -> Optional[Nodo]:
    lineas = _codigo_lineas(v["r"], p)
    if lineas is None:
        return None
    return p.nodo("[_es.numero(x) for x in %s if x.strip()]" % lineas.codigo, "list", [lineas])


def _cada_linea(v: Valores, p: Any) -> Optional[Resultado]:
    """«para cada línea del archivo notas.txt»; con «palabra» o «letra», de palabra en palabra..."""
    r = v["r"]
    variable: str = v.get("var") or "linea"
    clave = normalizar(variable)
    fijas = palabras_fijas(p, v)
    if abierto(r, p):
        contenido = "%s.read()" % r.codigo
    else:
        if not preparar_rutas(v, p, "r"):
            return None
        contenido = "_es.leer_archivo(%s)" % v["r"].codigo
    if clave in ("palabra", "palabras") or "palabra" in fijas:
        iterable = "%s.split()" % contenido
        variable = "palabra" if "var" not in v else variable
    elif clave in ("letra", "letras", "caracter", "caracteres"):
        iterable = contenido
    elif abierto(r, p):
        iterable = "%s.splitlines()" % contenido
    else:
        iterable = "_es.lineas_archivo(%s)" % v["r"].codigo
    return Resultado(
        "for %s in %s:" % (variable, iterable),
        define=[(variable, "str")],
        asigna=[variable],
        bucle=variable,
    )


# ---------------------------------------------------------------------------
# Escribir
# ---------------------------------------------------------------------------


def _escribir(anadir: bool):
    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        r = v["r"]
        x: Nodo = v["x"]
        if abierto(r, p):
            return Resultado("print(%s, file=%s)" % (x.codigo, r.codigo))
        if not preparar_rutas(v, p, "r"):
            return None
        r = v["r"]
        if extension(r) in ("json", "csv") or "json" in palabras_fijas(p, v):
            return None  # eso lo guardan las entradas de JSON y CSV
        extra = ", anadir=True" if anadir else ""
        return Resultado("_es.escribir_archivo(%s, %s%s)" % (r.codigo, x.codigo, extra))

    return codigo


def _abrir(modo: str):
    """``with open(...) as f:``: el archivo queda abierto dentro del bloque."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        if not preparar_rutas(v, p, "r"):
            return None
        r: Nodo = v["r"]
        nombre = v.get("f") or ("fichero" if r.codigo == "archivo" else "archivo")
        extra = ", %r" % modo if modo else ""
        return Resultado(
            "with open(%s%s, encoding='utf-8') as %s:" % (r.codigo, extra, nombre),
            define_dentro=[(nombre, ABIERTO)],
            asigna=[nombre],
        )

    return codigo


def _ruta_y_plantilla(plantilla: str, tipo: Optional[str] = None, clase: str = "expresion", explicita: Optional[bool] = None):
    """Código sencillo con una ruta ``{r}`` (y otra ``{d}`` si hace falta)."""

    def codigo(v: Valores, p: Any) -> Any:
        claves = [c for c in ("r", "d") if c in v]
        if clase == "expresion":
            limpias = {}
            for c in claves:
                limpia = ruta(v[c], p, explicita if c == "r" else True)
                if limpia is None:
                    return None
                limpias[c] = limpia
            return p.nodo(p.rellenar(plantilla, limpias), tipo, list(limpias.values()))
        if not preparar_rutas(v, p, "r", explicita=explicita):
            return None
        if "d" in v and not preparar_rutas(v, p, "d", explicita=True):
            return None
        return Resultado(p.rellenar(plantilla, {c: v[c] for c in claves}))

    return codigo


def _es_tipo(funcion: str):
    """«notas.txt es un archivo», «fotos no es una carpeta»."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        limpia = ruta(v["r"], p, True)
        if limpia is None:
            return None
        v["r"] = limpia
        llamada = "os.path.%s(%s)" % (funcion, limpia.codigo)
        if "no" in palabras_fijas(p, v):
            return p.nodo("not " + llamada, "bool", [limpia])
        return p.nodo(llamada, "bool", [limpia])

    return codigo


def _existe(v: Valores, p: Any) -> Optional[Nodo]:
    limpia = ruta(v["r"], p)
    if limpia is None:
        return None
    v["r"] = limpia
    if "no" in palabras_fijas(p, v):
        return p.nodo("not os.path.exists(%s)" % limpia.codigo, "bool", [limpia])
    return p.nodo("os.path.exists(%s)" % limpia.codigo, "bool", [limpia])


def _unir_ruta(v: Valores, p: Any) -> Optional[Nodo]:
    partes = []
    for parte in v["partes"]:
        limpia = ruta(parte, p, True)
        if limpia is None:
            return None
        partes.append(limpia)
    if len(partes) < 2:
        return None
    return p.nodo("os.path.join(%s)" % ", ".join(x.codigo for x in partes), "str", partes)


ENTRADAS: List[Entrada] = [
    # --- Leer -------------------------------------------------------------
    Entrada(
        python="open(r).read()",
        formas=[
            "(contenido de|el contenido de|lo que pone en|lo que hay en|lo que dice|lo que tiene|texto de|el texto de|todo lo que pone en|lee|leer|lee todo|lee entero) [el] <archivos_fichero> {r}",
            "(contenido del|el contenido del|lo que pone el|lo que tiene el|lo que dice el|texto del|el texto del) <archivos_fichero> {r}",
            "(contenido de|el contenido de|lo que pone en|lo que hay en|lo que dice|todo lo que pone en|lee|leer|lee todo) {r}",
        ],
        codigo=_leer,
        tipo="str",
        descripcion="Lo que pone en un archivo de texto (todo junto)",
        ejemplos=[
            ("texto vale contenido del archivo notas.txt", "texto = _es.leer_archivo('notas.txt')"),
            ("muestra lo que pone en notas.txt", "print(_es.leer_archivo('notas.txt'))"),
            ("frase vale el contenido de ruta", "frase = _es.leer_archivo(ruta)"),
        ],
    ),
    Entrada(
        python="print(open(r).read())",
        formas=["(lee|leer|lee todo|muestra todo|enseña todo) [el] <archivos_fichero> {r}"],
        codigo=_mostrar_archivo,
        clase="sentencia",
        descripcion="Enseña lo que pone en un archivo",
        ejemplos=[("lee el archivo notas.txt", "print(_es.leer_archivo('notas.txt'), end='')")],
    ),
    Entrada(
        python="open(r).read().splitlines()",
        formas=[
            "(lineas de|las lineas de|renglones de|los renglones de|lista de lineas de|la lista de lineas de) [el] [<archivos_fichero>] {r}",
            "(lee|leer) [las] lineas de [el] [<archivos_fichero>] {r}",
        ],
        codigo=_lineas,
        tipo="list",
        descripcion="Las líneas de un archivo, en una lista",
        ejemplos=[
            ("para cada linea en las líneas del archivo notas.txt", "for linea in _es.lineas_archivo('notas.txt'):\n    pass"),
            ("muestra las líneas de notas.txt", "print(_es.lineas_archivo('notas.txt'))"),
        ],
    ),
    Entrada(
        python="open(r).read().splitlines()[0]",
        formas=["(primera linea|la primera linea|primer renglon|el primer renglon) de [el] [<archivos_fichero>] {r}"],
        codigo=_una_linea("primera"),
        tipo="str",
        descripcion="La primera línea de un archivo",
        ejemplos=[("muestra la primera línea de notas.txt", "print(_es.lineas_archivo('notas.txt')[0])")],
    ),
    Entrada(
        python="open(r).read().splitlines()[-1]",
        formas=["(ultima linea|la ultima linea|ultimo renglon|el ultimo renglon) de [el] [<archivos_fichero>] {r}"],
        codigo=_una_linea("ultima"),
        tipo="str",
        descripcion="La última línea de un archivo",
        ejemplos=[("muestra la última línea del archivo notas.txt", "print(_es.lineas_archivo('notas.txt')[-1])")],
    ),
    Entrada(
        python="open(r).read().splitlines()[n - 1]",
        formas=["(linea|la linea|linea numero|la linea numero|renglon|el renglon) {n} de [el] [<archivos_fichero>] {r}"],
        codigo=_una_linea("n"),
        tipo="str",
        descripcion="Una línea de un archivo por su número (la primera es la 1)",
        ejemplos=[
            ("muestra la línea 3 de notas.txt", "print(_es.lineas_archivo('notas.txt')[2])"),
            ("muestra la línea n del archivo ruta", "print(_es.elemento(_es.lineas_archivo(ruta), n))"),
        ],
    ),
    Entrada(
        python="open(r).read().splitlines()[:n]",
        formas=["(primeras|las primeras) {n} lineas de [el] [<archivos_fichero>] {r}"],
        codigo=_varias_lineas("primeras"),
        tipo="list",
        descripcion="Las primeras líneas de un archivo",
        ejemplos=[("muestra las primeras 5 líneas de notas.txt", "print(_es.lineas_archivo('notas.txt')[:5])")],
    ),
    Entrada(
        python="open(r).read().splitlines()[-n:]",
        formas=["(ultimas|las ultimas) {n} lineas de [el] [<archivos_fichero>] {r}"],
        codigo=_varias_lineas("ultimas"),
        tipo="list",
        descripcion="Las últimas líneas de un archivo",
        ejemplos=[("muestra las últimas 2 líneas de notas.txt", "print(_es.lineas_archivo('notas.txt')[-2:])")],
    ),
    Entrada(
        python="len(open(r).read().splitlines())",
        formas=[
            "(cuantas lineas tiene|cuantas lineas hay en|numero de lineas de|el numero de lineas de|cantidad de lineas de|la cantidad de lineas de|total de lineas de|el total de lineas de|cuenta las lineas de|contar las lineas de) [el] [<archivos_fichero>] {r}",
        ],
        codigo=_contar("lineas"),
        tipo="int",
        descripcion="Cuántas líneas tiene un archivo",
        ejemplos=[("muestra cuántas líneas tiene notas.txt", "print(len(_es.lineas_archivo('notas.txt')))")],
    ),
    Entrada(
        python="len(open(r).read().split())",
        formas=[
            "(cuantas palabras tiene|cuantas palabras hay en|numero de palabras de|el numero de palabras de|cantidad de palabras de|la cantidad de palabras de|total de palabras de|el total de palabras de|cuenta las palabras de|contar las palabras de) [el] [<archivos_fichero>] {r}",
        ],
        codigo=_contar("palabras"),
        tipo="int",
        descripcion="Cuántas palabras tiene un archivo",
        ejemplos=[("n vale cuántas palabras tiene el archivo notas.txt", "n = len(_es.leer_archivo('notas.txt').split())")],
    ),
    Entrada(
        python="len(open(r).read())",
        formas=[
            "(cuantas letras tiene|cuantos caracteres tiene|numero de letras de|el numero de letras de|numero de caracteres de|el numero de caracteres de|cantidad de caracteres de|la cantidad de caracteres de|cuenta las letras de|cuenta los caracteres de) [el] [<archivos_fichero>] {r}",
        ],
        codigo=_contar("letras"),
        tipo="int",
        descripcion="Cuántas letras (caracteres) tiene un archivo, contando espacios y saltos de línea",
        ejemplos=[("muestra cuántos caracteres tiene notas.txt", "print(len(_es.leer_archivo('notas.txt')))")],
    ),
    Entrada(
        python="[float(x) for x in open(r)]",
        formas=["(numeros de|los numeros de|numeros que hay en|los numeros que hay en) [el] [<archivos_fichero>] {r}"],
        codigo=_numeros,
        tipo="list",
        descripcion="Los números de un archivo con un número en cada línea",
        ejemplos=[("muestra la suma de los números de datos.txt", "print(sum([_es.numero(x) for x in _es.lineas_archivo('datos.txt') if x.strip()]))")],
    ),
    Entrada(
        python="for linea in open(r)",
        formas=[
            "(para|por) cada {var:nombre} (de|en|dentro de|que hay en) [el] [<archivos_fichero>] {r}",
            "(lee|leer|recorre|recorrer|repasa|repasar) [el] [<archivos_fichero>] {r} (linea a linea|linea por linea|por lineas|renglon a renglon|palabra a palabra|palabra por palabra|por palabras)",
            "(recorre|recorrer|repasa|repasar) [las] lineas de [el] [<archivos_fichero>] {r}",
        ],
        codigo=_cada_linea,
        clase="bloque",
        bloque="para",
        descripcion="Repite algo con cada línea de un archivo (o con cada palabra, si se dice «palabra»)",
        ejemplos=[
            ("para cada línea del archivo notas.txt muestra línea", "for linea in _es.lineas_archivo('notas.txt'):\n    print(linea)"),
            ("lee notas.txt línea a línea", "for linea in _es.lineas_archivo('notas.txt'):\n    pass"),
            ("para cada palabra de notas.txt", "for palabra in _es.leer_archivo('notas.txt').split():\n    pass"),
        ],
    ),
    # --- Abrir un archivo para usarlo en un bloque --------------------------
    Entrada(
        python="with open(r) as f:",
        formas=[
            "(abre|abrir) [el] [<archivos_fichero>] {r} [para leer|para lectura|en modo lectura|solo para leer] [<archivos_llamado> {f:nombre}]",
            "con [el] <archivos_fichero> {r} abierto [para leer|para lectura|en modo lectura] [<archivos_llamado> {f:nombre}]",
        ],
        codigo=_abrir(""),
        clase="bloque",
        bloque="con",
        descripcion="Abre un archivo para leerlo dentro del bloque (al acabar el bloque se cierra solo)",
        nota="Dentro del bloque se usa con su nombre: «para cada línea de f», «lee f».",
        ejemplos=[
            ("abre notas.txt como f", "with open('notas.txt', encoding='utf-8') as f:\n    pass"),
            ("con el archivo notas.txt abierto como f", "with open('notas.txt', encoding='utf-8') as f:\n    pass"),
            ("abre notas.txt como f: muestra lee f", "with open('notas.txt', encoding='utf-8') as f:\n    print(f.read())"),
        ],
    ),
    Entrada(
        python="with open(r, 'w') as f:",
        formas=[
            "(abre|abrir) [el] [<archivos_fichero>] {r} (para escribir|para escritura|en modo escritura|para guardar|para sobrescribir|para escribir desde cero) [<archivos_llamado> {f:nombre}]",
            "con [el] <archivos_fichero> {r} abierto (para escribir|para escritura|en modo escritura|para guardar) [<archivos_llamado> {f:nombre}]",
        ],
        codigo=_abrir("w"),
        clase="bloque",
        bloque="con",
        descripcion="Abre un archivo para escribir en él dentro del bloque (borra lo que tenía)",
        ejemplos=[
            ("abre salida.txt para escribir como f", "with open('salida.txt', 'w', encoding='utf-8') as f:\n    pass"),
            ("abre salida.txt para escribir como f: escribe hola en f", "with open('salida.txt', 'w', encoding='utf-8') as f:\n    print('hola', file=f)"),
        ],
    ),
    Entrada(
        python="with open(r, 'a') as f:",
        formas=[
            "(abre|abrir) [el] [<archivos_fichero>] {r} (para añadir|para agregar|para añadir al final|para escribir al final|para seguir escribiendo|en modo añadir) [<archivos_llamado> {f:nombre}]",
            "con [el] <archivos_fichero> {r} abierto (para añadir|para agregar|para añadir al final|para escribir al final) [<archivos_llamado> {f:nombre}]",
        ],
        codigo=_abrir("a"),
        clase="bloque",
        bloque="con",
        descripcion="Abre un archivo para añadirle cosas al final dentro del bloque",
        ejemplos=[("abre diario.txt para añadir como f", "with open('diario.txt', 'a', encoding='utf-8') as f:\n    pass")],
    ),
    Entrada(
        python="f.readline()",
        formas=[
            "(lee|leer) [una|otra|la siguiente] linea de [el] [<archivos_fichero>] {f}",
            "(siguiente linea|la siguiente linea|otra linea) de [el] [<archivos_fichero>] {f}",
        ],
        codigo=lambda v, p: p.nodo("%s.readline().rstrip('\\n')" % v["f"].codigo, "str", [v["f"]]) if abierto(v["f"], p) else None,
        tipo="str",
        descripcion="Lee la siguiente línea de un archivo abierto (vacía si ya no quedan)",
        ejemplos=[],
    ),
    # --- Escribir -----------------------------------------------------------
    Entrada(
        python="open(r, 'w').write(x)",
        formas=[
            "(escribe|guarda|graba|pon) {x:valor} en [el] <archivos_fichero> {r}",
            "(guarda|graba|escribe) en [el] <archivos_fichero> {r} {x:valor}",
            "(escribe|guarda|graba|exporta) {x:valor} en {r}",
            "(sobrescribe|reescribe) [el] [<archivos_fichero>] {r} con {x:valor}",
        ],
        codigo=_escribir(False),
        clase="sentencia",
        texto_en=("x",),
        descripcion="Escribe en un archivo (borra lo que tenía)",
        nota="Una lista se escribe con un elemento en cada línea.",
        ejemplos=[
            ("escribe hola en el archivo saludo.txt", "_es.escribir_archivo('saludo.txt', 'hola')"),
            ("guarda palabras en notas.txt", "_es.escribir_archivo('notas.txt', palabras)"),
        ],
    ),
    Entrada(
        python="open(r, 'a').write(x)",
        formas=[
            "(añade|agrega|apunta|anota) {x:valor} (al|en el|al final del) <archivos_fichero> {r}",
            "(añade|agrega|apunta|anota|escribe) {x:valor} al final de [el] [<archivos_fichero>] {r}",
            "(añade|agrega|apunta|anota) {x:valor} (a|en) {r}",
        ],
        codigo=_escribir(True),
        clase="sentencia",
        texto_en=("x",),
        descripcion="Añade una línea al final de un archivo",
        ejemplos=[
            ("añade adiós al archivo saludo.txt", "_es.escribir_archivo('saludo.txt', 'adiós', anadir=True)"),
            ("apunta hola a diario.txt", "_es.escribir_archivo('diario.txt', 'hola', anadir=True)"),
        ],
    ),
    # --- Comprobar ------------------------------------------------------------
    Entrada(
        python="os.path.exists(r)",
        formas=[
            "(existe|hay) [el|un|una] (<archivos_fichero>|<archivos_carpeta>) {r}",
            "[el] (<archivos_fichero>|<archivos_carpeta>) {r} [no] existe",
            "(existe|hay) {r}",
            "{r} [no] existe",
        ],
        codigo=_existe,
        tipo="bool",
        sufijo=COMPARACION,
        importa=("os",),
        descripcion="Si existe un archivo o una carpeta",
        ejemplos=[
            ("si existe el archivo notas.txt", "if os.path.exists('notas.txt'):\n    pass"),
            ("si notas.txt no existe", "if not os.path.exists('notas.txt'):\n    pass"),
        ],
    ),
    Entrada(
        python="os.path.isfile(r)",
        formas=["{r} [no] es [un] <archivos_fichero>"],
        codigo=_es_tipo("isfile"),
        tipo="bool",
        precedencia=COMPARACION,
        importa=("os",),
        descripcion="Si una ruta es un archivo (y existe)",
        ejemplos=[("si notas.txt es un archivo", "if os.path.isfile('notas.txt'):\n    pass")],
    ),
    Entrada(
        python="os.path.isdir(r)",
        formas=["{r} [no] es [una] <archivos_carpeta>"],
        codigo=_es_tipo("isdir"),
        tipo="bool",
        precedencia=COMPARACION,
        importa=("os",),
        descripcion="Si una ruta es una carpeta (y existe)",
        ejemplos=[
            ("si fotos es una carpeta", "if os.path.isdir('fotos'):\n    pass"),
            ("si ruta no es una carpeta", "if not os.path.isdir(ruta):\n    pass"),
        ],
    ),
    Entrada(
        python="os.path.getsize(r)",
        formas=[
            "(cuanto ocupa|cuanto pesa|cuantos bytes ocupa|cuantos bytes tiene|cuantos bytes pesa) [el] [<archivos_fichero>] {r}",
            "(tamaño|el tamaño|tamaño en bytes|el tamaño en bytes) de [el] <archivos_fichero> {r}",
            "(peso|el peso) de [el] [<archivos_fichero>] {r}",
        ],
        codigo=_ruta_y_plantilla("os.path.getsize({r})", "int"),
        tipo="int",
        importa=("os",),
        descripcion="Cuánto ocupa un archivo, en bytes",
        ejemplos=[
            ("muestra cuánto ocupa notas.txt", "print(os.path.getsize('notas.txt'))"),
            ("muestra el tamaño del archivo notas.txt", "print(os.path.getsize('notas.txt'))"),
        ],
    ),
    # --- Crear, vaciar, borrar, copiar y mover --------------------------------
    Entrada(
        python="open(r, 'a').close()",
        formas=[
            "(crea|crear|haz|hacer) [un|el] [nuevo] <archivos_fichero> [vacio|nuevo] [llamado|que se llame|de nombre] {r}",
            "(crea|crear) [un|el] <archivos_fichero> {r} vacio",
        ],
        codigo=_ruta_y_plantilla("pathlib.Path({r}).touch()", clase="sentencia"),
        clase="sentencia",
        importa=("pathlib",),
        descripcion="Crea un archivo vacío (si ya existía, no lo toca)",
        ejemplos=[("crea el archivo notas.txt", "pathlib.Path('notas.txt').touch()")],
    ),
    Entrada(
        python="open(r, 'w').close()",
        formas=[
            "(vacia|vaciar|limpia|limpiar|borra todo lo de|borra el contenido de|borra todo lo que hay en) [el] <archivos_fichero> {r}",
            "(vacia|vaciar|borra el contenido de|borra todo lo que hay en) {r}",
        ],
        codigo=_ruta_y_plantilla("pathlib.Path({r}).write_text('')", clase="sentencia"),
        clase="sentencia",
        importa=("pathlib",),
        descripcion="Deja un archivo vacío (borra lo que tenía, pero no el archivo)",
        ejemplos=[("vacía el archivo notas.txt", "pathlib.Path('notas.txt').write_text('')")],
    ),
    Entrada(
        python="os.remove(r)",
        formas=["(borra|elimina|suprime|quita) [el] <archivos_fichero> {r}", "(borra|elimina|suprime) {r}"],
        codigo=_ruta_y_plantilla("os.remove({r})", clase="sentencia"),
        clase="sentencia",
        importa=("os",),
        descripcion="Borra un archivo",
        ejemplos=[("borra el archivo viejo.txt", "os.remove('viejo.txt')"), ("borra viejo.txt", "os.remove('viejo.txt')")],
    ),
    Entrada(
        python="shutil.copy(a, b)",
        formas=[
            "(copia|copiar) [el] [<archivos_fichero>] {r} (a|en|como|hacia|dentro de) [la] [<archivos_carpeta>] {d}",
            "(duplica|duplicar) [el] <archivos_fichero> {r} (a|en|como) {d}",
            "(haz|hacer|crea) [una] copia de [el] [<archivos_fichero>] {r} (en|como|llamada|con el nombre|a) [la] [<archivos_carpeta>] {d}",
        ],
        codigo=_ruta_y_plantilla("shutil.copy({r}, {d})", clase="sentencia"),
        clase="sentencia",
        importa=("shutil",),
        descripcion="Copia un archivo (con otro nombre, o a otra carpeta)",
        ejemplos=[
            ("copia notas.txt a copia.txt", "shutil.copy('notas.txt', 'copia.txt')"),
            ("copia el archivo notas.txt a la carpeta fotos", "shutil.copy('notas.txt', 'fotos')"),
        ],
    ),
    Entrada(
        python="shutil.copytree(a, b)",
        formas=[
            "(copia|copiar|duplica|duplicar) [la] <archivos_carpeta> {r} (a|en|como|dentro de) [la] [<archivos_carpeta>] {d}",
            "(haz|hacer|crea) [una] copia de [la] <archivos_carpeta> {r} (en|como|llamada|con el nombre|a) {d}",
        ],
        codigo=_ruta_y_plantilla("shutil.copytree({r}, {d})", clase="sentencia", explicita=True),
        clase="sentencia",
        importa=("shutil",),
        descripcion="Copia una carpeta con todo lo que tiene dentro (la copia no puede existir ya)",
        ejemplos=[("copia la carpeta fotos a respaldo", "shutil.copytree('fotos', 'respaldo')")],
    ),
    Entrada(
        python="shutil.move(a, b)",
        formas=[
            "(mueve|mover|traslada|trasladar|lleva|llevar) [el|la] [<archivos_fichero>|<archivos_carpeta>] {r} (a|hacia|dentro de|en) [la] [<archivos_carpeta>] {d}",
            "(renombra|renombrar|cambia el nombre de|cambiale el nombre a|cambiar el nombre de) [el|la] [<archivos_fichero>|<archivos_carpeta>] {r} (a|como|por|en) {d}",
        ],
        codigo=_ruta_y_plantilla("shutil.move({r}, {d})", clase="sentencia"),
        clase="sentencia",
        importa=("shutil",),
        descripcion="Mueve un archivo o una carpeta a otro sitio, o le cambia el nombre",
        ejemplos=[
            ("renombra notas.txt a viejo.txt", "shutil.move('notas.txt', 'viejo.txt')"),
            ("mueve notas.txt a la carpeta fotos", "shutil.move('notas.txt', 'fotos')"),
        ],
    ),
    # --- Partes de una ruta -----------------------------------------------------
    Entrada(
        python="os.path.splitext(r)[1]",
        formas=["(extension|la extension|terminacion|la terminacion) de [el] [<archivos_fichero>] {r}"],
        codigo=_ruta_y_plantilla("os.path.splitext({r})[1]", "str", explicita=True),
        tipo="str",
        importa=("os",),
        descripcion="La extensión de un nombre de archivo, con el punto («.txt»)",
        ejemplos=[("muestra la extensión de ruta", "print(os.path.splitext(ruta)[1])")],
    ),
    Entrada(
        python="os.path.basename(r)",
        formas=[
            "(nombre|el nombre) [de archivo|del archivo|del fichero] de {r} sin [la] (carpeta|carpetas|ruta|directorio)",
            "{r} sin [la] (carpeta|carpetas|ruta|directorio)",
            "(nombre de archivo|el nombre de archivo|nombre del archivo|el nombre del archivo|nombre del fichero|el nombre del fichero) (de|en) {r}",
        ],
        codigo=_ruta_y_plantilla("os.path.basename({r})", "str", explicita=True),
        tipo="str",
        importa=("os",),
        descripcion="El nombre del archivo sin las carpetas de delante",
        ejemplos=[("muestra el nombre de ruta sin la carpeta", "print(os.path.basename(ruta))")],
    ),
    Entrada(
        python="os.path.splitext(os.path.basename(r))[0]",
        formas=["(nombre|el nombre) [de archivo|del archivo|del fichero] de {r} sin [la] extension"],
        codigo=_ruta_y_plantilla("os.path.splitext(os.path.basename({r}))[0]", "str", explicita=True),
        tipo="str",
        importa=("os",),
        descripcion="El nombre del archivo sin carpetas y sin extensión («fotos/gato.png» → «gato»)",
        ejemplos=[("muestra el nombre de ruta sin extensión", "print(os.path.splitext(os.path.basename(ruta))[0])")],
    ),
    Entrada(
        python="os.path.splitext(r)[0]",
        formas=["{r} sin [la] extension"],
        codigo=_ruta_y_plantilla("os.path.splitext({r})[0]", "str", explicita=True),
        tipo="str",
        importa=("os",),
        descripcion="La ruta sin la extensión del final («fotos/gato.png» → «fotos/gato»)",
        ejemplos=[("muestra ruta sin extensión", "print(os.path.splitext(ruta)[0])")],
    ),
    Entrada(
        python="os.path.dirname(r)",
        formas=[
            "(carpeta|la carpeta|directorio|el directorio) (de|donde esta|en la que esta) [el] [<archivos_fichero>] {r}",
        ],
        codigo=_ruta_y_plantilla("os.path.dirname({r})", "str", explicita=False),
        tipo="str",
        importa=("os",),
        descripcion="La carpeta en la que está un archivo («fotos/gato.png» → «fotos»)",
        ejemplos=[("muestra la carpeta de ruta", "print(os.path.dirname(ruta))")],
    ),
    Entrada(
        python="os.path.join(a, b)",
        formas=["(ruta|la ruta|camino|el camino) (de|uniendo|juntando|formada por|con) {partes:lista}"],
        codigo=_unir_ruta,
        tipo="str",
        importa=("os",),
        descripcion="Une carpetas y un nombre de archivo en una ruta («fotos» y «a.png» → «fotos/a.png»)",
        ejemplos=[("muestra la ruta de fotos y a.png", "print(os.path.join('fotos', 'a.png'))")],
    ),
    Entrada(
        python="os.path.abspath(r)",
        formas=[
            "(ruta completa|la ruta completa|ruta absoluta|la ruta absoluta|camino completo|el camino completo) de [el|la] [<archivos_fichero>|<archivos_carpeta>] {r}",
        ],
        codigo=_ruta_y_plantilla("os.path.abspath({r})", "str", explicita=True),
        tipo="str",
        importa=("os",),
        descripcion="La ruta completa de un archivo, desde la raíz del disco",
        ejemplos=[("muestra la ruta completa de notas.txt", "print(os.path.abspath('notas.txt'))")],
    ),
]
