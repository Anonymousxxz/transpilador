"""Archivos: leer, escribir, añadir líneas, contar, copiar, mover, borrar,
abrir un archivo para trabajar con él dentro de un bloque y las partes de
una ruta («la extensión de foto.png»).

(En Python: ``open``, ``with``, ``os``, ``os.path``, ``shutil`` y ``pathlib``.)

Una ruta se escribe tal cual («notas.txt», «fotos/a.png»), entre comillas o
con una variable. Si la frase no dice «archivo», «fichero» o «carpeta», la
ruta tiene que parecerlo: con extensión o con «/», o una variable con nombre
de ruta (``ruta``, ``archivo``...) o cuyo valor lo parezca. Así «las líneas de
texto» sigue siendo cosa de los textos y «copia lista a otra» no toca el disco.

Un nombre de archivo puede estar hecho de palabras que el diccionario ya
conoce («salida.txt», «copia.txt», «diario.txt»), y esas no se pueden leer
como una expresión. Por eso:

- las órdenes y los bloques recogen la ruta tal cual se escribió
  (``{r:texto}``) y aquí se decide si es una variable, una cuenta o un nombre
  de archivo (:func:`ruta`);
- las expresiones que acaban en una ruta llevan además una copia de la forma
  para «nombre.extensión» (``... {r:texto} . {r_ext:texto}``, ver
  :func:`con_extension` y :func:`juntar_extension`).
"""

from __future__ import annotations

import ast
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from ...normalizar import normalizar
from ..formas import RELLENO, definir_macros_py
from ..lexico import NUMERO, PALABRA, SIMBOLO, TEXTO
from ..nodos import Nodo, Resultado, literal
from . import COMPARACION, Entrada
from .texto import _caracter, _codigo_texto, _suelto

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
_VERBOS_RUTA = frozenset("entra entrar accede acceder metete meterse situate".split())
#: Palabras que pueden ir entre ese nombre y la ruta («la carpeta llamada fotos»).
_ENTRE = RELLENO | frozenset(
    "de del a al en llamado llamada que se llama nombre con vacia vacio nueva nuevo texto".split()
)
#: Carpetas que se dicen con palabras («la carpeta actual», «la carpeta de arriba»...).
_ESPECIALES = {
    "os.getcwd()": (
        "actual", "de trabajo", "de ahora", "en la que estoy", "en la que estamos", "donde estoy", "donde estamos",
        "aqui", "esta", "este",
    ),
    "os.path.expanduser('~')": ("personal", "de usuario", "del usuario", "de inicio", "home", "de casa"),
    "tempfile.gettempdir()": ("temporal", "de temporales", "de archivos temporales"),
    "'..'": ("de arriba", "padre", "superior", "de encima", "de mas arriba"),
}
_CARPETA_ESPECIAL = {texto: codigo for codigo, textos in _ESPECIALES.items() for texto in textos}
#: Pistas en el nombre de una variable de que guarda una ruta.
_PISTAS_RUTA = ("ruta", "archivo", "fichero", "carpeta", "directorio", "path", "file", "camino", "destino", "origen")
#: Código de expresiones del diccionario que dan una ruta.
_CODIGO_RUTA = (
    "os.path.", "os.getcwd()", "tempfile.gettempdir()", "sys.argv[", "os.environ", "pathlib.Path.home()",
)

#: Tipos de variable a los que «x.txt» no les puede pedir nada: si se escribe así, es un nombre de archivo.
_TIPOS_DE_DATOS = (None, "none", "bool", "int", "float", "str", "list", "dict", "set", "tuple", "range")

#: Una ruta escrita sin espacios: «notas.txt», «fotos/a.png», «/tmp/x», «~/notas.txt», «C:\\datos».
_RE_RUTA = re.compile(r"(?:[A-Za-z]:)?[\w.~/\\-]+")
_RE_EXTENSION = re.compile(r"\w\.[A-Za-z0-9]{1,8}$")
_RE_ATRIBUTO = re.compile(r"([A-Za-z_]\w*)\.(\w+)")
#: Lo que no puede ir dentro de un nombre de archivo con espacios («notas.txt y muestra hola»).
_CORTAN = frozenset([",", ";", ":", "y", "e", "luego", "despues", "entonces"])
#: Palabras sueltas que no pueden ser el nombre de un archivo («para cada archivo en los...»).
_NO_SON_NOMBRES = RELLENO | frozenset("de del al en con por para sin que se".split())

#: Lo que señala la última carpeta o el último archivo nombrados: «crea la carpeta
#: fotos, entra en ella», «crea 1.txt ahí», «escribe hola en él».
_SENALAN = {
    "ella": "carpeta", "esa": "carpeta", "la misma": "carpeta", "esa carpeta": "carpeta", "esa misma": "carpeta",
    "dicha carpeta": "carpeta", "la misma carpeta": "carpeta", "la carpeta de antes": "carpeta",
    "ahi": "carpeta", "alli": "carpeta", "alla": "carpeta", "ahi dentro": "carpeta", "alli dentro": "carpeta",
    "dentro": "carpeta", "dentro de ella": "carpeta",
    "el": "archivo", "ese": "archivo", "el mismo": "archivo", "ese archivo": "archivo", "ese fichero": "archivo",
    "dicho archivo": "archivo", "el mismo archivo": "archivo", "el archivo de antes": "archivo",
}
#: Una ruta con huecos para valores: «{n}.txt», «dia{n}», «fotos/{nombre}.png».
_RE_PLANTILLA = re.compile(r"(?:[\w.~/\\-]|\{[^{}]+\})+")


def parece_archivo(texto: str) -> bool:
    """True si un texto tiene pinta de nombre de archivo: «notas.txt», «fotos/a.png»."""
    texto = texto.strip()
    return bool(texto) and "\n" not in texto and ("/" in texto or "\\" in texto or bool(_RE_EXTENSION.search(texto)))


def _clave(p: Any, i: int) -> Optional[str]:
    if 0 <= i < p.n and p.t[i].tipo in (PALABRA, SIMBOLO):
        return p.t[i].clave
    return None


def _explicita(nodo: Nodo, p: Any) -> bool:
    """¿Dice la frase que es una ruta? («el archivo X», «entra en X», «X es una carpeta»)."""
    k = nodo.inicio - 1
    while k >= 0 and _clave(p, k) in _ENTRE:
        k -= 1
    if k >= 0 and (_clave(p, k) in _NOMBRES_RUTA or _clave(p, k) in _VERBOS_RUTA):
        return True
    k = nodo.fin
    while k < p.n and _clave(p, k) in ("no", "es", "sea", "un", "una"):
        k += 1
    return k < p.n and _clave(p, k) in _NOMBRES_RUTA


def _sigue_la_ruta(p: Any, j: int) -> bool:
    """True si la ruta continúa pegada detrás de ``j`` («archivo.tar» + «.gz», «fotos» + «/a.png»)."""
    if j >= p.n or not p.t[j].pegado:
        return False
    t = p.t[j]
    if t.tipo in (PALABRA, NUMERO):
        return True
    return (
        t.tipo == SIMBOLO
        and t.clave in (".", "/", "\\", "-")
        and j + 1 < p.n
        and p.t[j + 1].pegado
        and p.t[j + 1].tipo in (PALABRA, NUMERO)
    )


def _empieza_pegada(p: Any, i: int) -> bool:
    """True si lo que empieza en ``i`` va pegado a la palabra de delante («archivo» + «.tar.gz»)."""
    return 0 < i < p.n and p.t[i].pegado and p.t[i - 1].tipo in (PALABRA, NUMERO)


def _sin_articulos(p: Any, i: int, j: int) -> int:
    """Salta los artículos del principio («el notas.txt» → «notas.txt»)."""
    while i < j - 1 and p.t[i].tipo == PALABRA and p.t[i].clave in RELLENO:
        i += 1
    return i


def _literal_ruta(crudo: str, p: Any, i: int, j: int, dudoso: bool = False) -> Nodo:
    """La ruta tal cual; «~/notas.txt» se busca en la carpeta personal."""
    if crudo.startswith("~"):
        return p.nodo("os.path.expanduser(%r)" % crudo, "str", importa=("os",), inicio=i, fin=j, dudoso=dudoso)
    return literal(crudo, inicio=i, fin=j, dudoso=dudoso)


def _cruda(p: Any, i: int, j: int, explicita: bool) -> Optional[Nodo]:
    """Lo escrito entre ``i`` y ``j`` como nombre de archivo tal cual (o None si no lo parece)."""
    i = _sin_articulos(p, i, j)
    crudo = p.texto_original(i, j).strip()
    if not crudo or _sigue_la_ruta(p, j):
        return None
    if j == i + 1 and p.t[i].tipo == PALABRA and p.t[i].clave in _NO_SON_NOMBRES:
        return None  # «los», «en»: eso no es un nombre, es que la frase sigue
    if " " not in crudo:
        if _RE_RUTA.fullmatch(crudo) and re.search(r"\w", crudo) and (explicita or parece_archivo(crudo)):
            return _literal_ruta(crudo, p, i, j)
        return None
    # Con espacios («mis notas.txt», «la carpeta mis fotos»): solo si la frase dice
    # que es un archivo o una carpeta, y sin nada que parezca otra orden dentro.
    if not explicita or len(crudo.split()) > 3 or "\n" in crudo:
        return None
    for k in range(i + 1, j):
        clave = _clave(p, k)
        if clave in _CORTAN or clave in p.dic.claves_sentencia:
            return None
    return _literal_ruta(crudo, p, i, j, dudoso=not parece_archivo(crudo))


def _de_hueco_texto(nodo: Any, p: Any) -> bool:
    """¿Es lo escrito tal cual en un hueco ``{r:texto}`` (todavía sin leer)?"""
    return (
        isinstance(nodo, Nodo)
        and nodo.es_literal
        and isinstance(nodo.valor, str)
        and not nodo.desconocido
        and not nodo.desconocidas
        and nodo.fin > nodo.inicio
        and nodo.valor == p.texto_original(nodo.inicio, nodo.fin)
    )


def _leer_expresion(p: Any, i: int, j: int) -> Optional[Nodo]:
    """La expresión que ocupa ``i..j`` (sin estropear lo que mira la función de código)."""
    antes = p.actual
    try:
        return p.expresion_completa(i, j)
    finally:
        p.actual = antes


def valor(nodo: Any, p: Any) -> Any:
    """Lo que hay en un hueco: si es ``{r:texto}``, leído como expresión (o None si no se puede)."""
    if _de_hueco_texto(nodo, p):
        return _leer_expresion(p, nodo.inicio, nodo.fin)
    return nodo


def nodo_de_codigo(codigo: str, p: Any, i: int, j: int) -> Nodo:
    """El nodo de una ruta guardada como código (``'fotos'``, ``os.getcwd()``, ``f'dia{n}'``)."""
    try:
        valor_fijo = ast.literal_eval(codigo)
    except (ValueError, SyntaxError):
        valor_fijo = None
    if isinstance(valor_fijo, str):
        return literal(valor_fijo, inicio=i, fin=j)
    modulo = codigo.split(".")[0] if re.match(r"(os|tempfile|pathlib)\.", codigo) else ""
    return p.nodo(codigo, "str", importa=(modulo,) if modulo else (), inicio=i, fin=j)


def senalada(p: Any, i: int, j: int) -> Tuple[bool, Optional[Nodo]]:
    """¿Es ``i..j`` «ella», «ahí», «él»...? Devuelve (si lo es, la ruta a la que señala).

    Señala la última carpeta (o el último archivo) que se nombró antes; si no
    se ha nombrado ninguna, la ruta es None.
    """
    if j <= i or any(p.t[k].tipo != PALABRA for k in range(i, j)):
        return False, None
    texto = " ".join(p.t[k].clave for k in range(i, j))
    clase = _SENALAN.get(texto)
    if clase is None:
        return False, None
    codigo = p.sim.rutas.get(clase)
    if not codigo:
        return True, None
    return True, nodo_de_codigo(codigo, p, i, j)


def _con_huecos(p: Any, i: int, j: int) -> Optional[Nodo]:
    """«{n}.txt», «dia{n}»: una ruta que lleva valores dentro (o None)."""
    i = _sin_articulos(p, i, j)
    crudo = p.texto_original(i, j).strip()
    if "{" not in crudo or not _RE_PLANTILLA.fullmatch(crudo):
        return None
    piezas: List[Tuple[bool, Any]] = []
    for parte in re.split(r"(\{[^{}]+\})", crudo):
        if not parte:
            continue
        if parte.startswith("{"):
            interior = p._sub_expresion(parte[1:-1])
            if interior is None or interior.desconocido or interior.desconocidas:
                return None
            piezas.append((True, interior))
        else:
            piezas.append((False, parte))
    return p._fstring(piezas, (), i, j)


def _fstring_de_ruta(nodo: Nodo) -> bool:
    """Un texto con valores dentro que acaba como un nombre de archivo (``f'{n}.txt'``)."""
    codigo = nodo.codigo
    if not re.match(r"f['\"]", codigo) or codigo[-1:] != codigo[1:2]:
        return False
    cuerpo = codigo[2:-1]
    return "/" in cuerpo or bool(re.search(r"\.[A-Za-z0-9]{1,8}$", cuerpo))


def _variable_de_ruta(nodo: Nodo, p: Any) -> bool:
    """Una variable que guarda una ruta: por su nombre (``ruta``...) o por su valor."""
    nombre = normalizar(nodo.codigo)
    if any(pista in nombre for pista in _PISTAS_RUTA):
        return True
    guardado = p.sim.ns.get(nodo.codigo)
    if isinstance(guardado, os.PathLike):
        return True
    return isinstance(guardado, str) and len(guardado) < 300 and parece_archivo(guardado)


def _carpeta_especial(p: Any, i: int, j: int) -> Optional[Nodo]:
    """«la carpeta actual», «la carpeta personal», «la carpeta de arriba»..."""
    i = _sin_articulos(p, i, j)
    texto = normalizar(p.texto_original(i, j)).strip()
    for delante in ("carpeta ", "directorio "):
        if texto.startswith(delante):
            texto = texto[len(delante):]
    codigo = _CARPETA_ESPECIAL.get(texto)
    if codigo is None:
        return None
    if codigo == "'..'":
        return literal("..", inicio=i, fin=j)
    modulo = codigo.split(".")[0]
    return p.nodo(codigo, "str", importa=(modulo,), inicio=i, fin=j)


def ruta(nodo: Any, p: Any, explicita: Optional[bool] = None, especiales: bool = True) -> Optional[Nodo]:
    """La ruta que hay en un hueco (o None si no lo parece).

    Las palabras sueltas se toman tal cual (``notas.txt`` → ``'notas.txt'``)
    y sin penalizar, porque un nombre de archivo no tiene por qué ser una
    palabra conocida. Con ``especiales``, «la carpeta actual», «la carpeta
    personal»... son esas carpetas (para crear o borrar, no: ahí «crea la
    carpeta temporal» es una carpeta que se llama así).
    """
    if not isinstance(nodo, Nodo) or _sigue_la_ruta(p, nodo.fin):
        return None
    if nodo.fin > nodo.inicio and _empieza_pegada(p, nodo.inicio):
        return None
    if nodo.fin > nodo.inicio:
        es, senalada_ = senalada(p, nodo.inicio, nodo.fin)
        if es:
            return senalada_  # «entra en ella»: la última carpeta nombrada (None si no hay)
    if explicita is None:
        explicita = _explicita(nodo, p)
    if explicita and especiales and nodo.fin > nodo.inicio:
        especial = _carpeta_especial(p, nodo.inicio, nodo.fin)
        if especial is not None:
            return especial
    if _de_hueco_texto(nodo, p):
        plantilla = _con_huecos(p, nodo.inicio, nodo.fin)
        if plantilla is not None:
            return plantilla  # «crea el archivo {n}.txt»
        leido = _leer_expresion(p, nodo.inicio, nodo.fin)
        if leido is None:
            # «salida.txt», «copia.txt»: palabras conocidas que no forman una expresión.
            return _cruda(p, nodo.inicio, nodo.fin, explicita)
        nodo = leido
    return _ruta_de_nodo(nodo, p, explicita)


def _ruta_de_nodo(nodo: Nodo, p: Any, explicita: bool) -> Optional[Nodo]:
    i = _sin_articulos(p, nodo.inicio, nodo.fin) if nodo.fin > nodo.inicio else nodo.inicio
    crudo = p.texto_original(i, nodo.fin) if nodo.fin > nodo.inicio else ""
    if nodo.desconocidas or nodo.dudoso:
        # «notas.txt», «fotos», «fotos/a.png»: palabras que no son variables.
        limpia = _cruda(p, nodo.inicio, nodo.fin, explicita)
        if limpia is not None:
            return limpia
        return nodo if explicita and nodo.es_literal else None  # «la carpeta mis cosas»: vale, pero penaliza
    if nodo.tipo == ABIERTO:
        return None
    if nodo.es_literal:
        if isinstance(nodo.valor, str):
            if explicita or parece_archivo(nodo.valor):
                return _literal_ruta(nodo.valor, p, nodo.inicio, nodo.fin) if nodo.valor.startswith("~") else nodo
            return None
        return _cruda(p, nodo.inicio, nodo.fin, True) if explicita else None  # «la carpeta 2024»
    atributo = _RE_ATRIBUTO.fullmatch(nodo.codigo)
    if atributo and " " not in crudo and _RE_EXTENSION.search(crudo):
        # «datos.xyz» con una variable «datos», «nada.txt»: es un nombre de archivo, no un dato.
        base = p.sim.buscar(atributo.group(1))
        if base is None or base[1] in _TIPOS_DE_DATOS:
            return _cruda(p, nodo.inicio, nodo.fin, explicita)
    if nodo.nombre_simple and nodo.codigo == nodo.nombre_simple:
        if nodo.tipo in (None, "str", "objeto"):
            return nodo if explicita or _variable_de_ruta(nodo, p) else None
        # «crea la carpeta datos» aunque haya un diccionario «datos».
        return _cruda(p, nodo.inicio, nodo.fin, True) if explicita else None
    if nodo.tipo in (None, "str") and (explicita or nodo.codigo.startswith(_CODIGO_RUTA) or _fstring_de_ruta(nodo)):
        return nodo
    return None


def rutas_enumeradas(
    nodo: Any, p: Any, explicita: Optional[bool] = None, especiales: bool = True
) -> Optional[List[Nodo]]:
    """«a.txt, b.txt y c.txt» → las tres rutas (None si no son dos o más rutas).

    Si detrás de una coma o de una «y» empieza otra orden («crea la carpeta
    fotos y entra»), no es una lista: es que la frase tiene dos pasos.
    """
    if not _de_hueco_texto(nodo, p):
        return None
    if explicita is None:
        explicita = _explicita(nodo, p)
    i, j = nodo.inicio, nodo.fin
    partes: List[Tuple[int, int]] = []
    desde = i
    for k in range(i, j):
        coma = p.t[k].tipo == SIMBOLO and p.t[k].clave == ","
        # Una «y» justo detrás de la coma es un nombre («las carpetas x, y, z»).
        y = p.t[k].tipo == PALABRA and p.t[k].clave in ("y", "e") and k > desde
        if coma or y:
            if k == desde or k + 1 >= j or p._abre_paso(k + 1):
                return None
            partes.append((desde, k))
            desde = k + 1
    partes.append((desde, j))
    if len(partes) < 2:
        return None
    rutas = []
    for a, b in partes:
        a = _sin_articulos(p, a, b)
        entre_comillas = b == a + 1 and p.t[a].tipo == TEXTO
        if " " in p.texto_original(a, b).strip() and not entre_comillas:
            # «crea la carpeta prueba, mustra hola»: en una lista, cada nombre es una
            # sola pieza (o va entre comillas); con espacios, es que sigue otra cosa.
            return None
        limpia = ruta(literal(p.texto_original(a, b), inicio=a, fin=b), p, explicita, especiales)
        if limpia is None or limpia.dudoso:
            return None
        rutas.append(limpia)
    return rutas


def preparar_rutas(
    v: Valores, p: Any, *claves: str, explicita: Optional[bool] = None, especiales: bool = True
) -> bool:
    """Cambia en ``v`` cada hueco ``claves`` por su ruta; False si alguno no lo es.

    Las órdenes (no las expresiones) cuentan las palabras sueltas de sus
    huecos, por eso la ruta ya limpia se deja en ``v``.
    """
    for clave in claves:
        limpia = ruta(v.get(clave), p, explicita, especiales)
        if limpia is None:
            return False
        v[clave] = limpia
    return True


def con_extension(formas: List[str], *huecos: str) -> List[str]:
    """Las formas y, detrás, una copia de las que acaban en la ruta para «nombre.extensión».

    ``"lineas de {r}"`` → ``"lineas de {r:texto} . {r_ext:texto}"``: así
    «las líneas de salida.txt» se entiende aunque «salida» sea una palabra
    conocida (ver :func:`juntar_extension`).
    """
    huecos = huecos or ("r",)
    extra: List[str] = []
    for forma in formas:
        for hueco in huecos:
            final = "{%s}" % hueco
            if forma.endswith(final):
                extra.append(forma[: -len(final)] + "{%s:texto} . {%s_ext:texto}" % (hueco, hueco))
    return list(formas) + extra


def juntar_extension(v: Valores, p: Any, *claves: str) -> bool:
    """Junta en ``v[clave]`` el nombre y la extensión de las formas de :func:`con_extension`.

    Devuelve False si el punto no va pegado («notas. txt»).
    """
    for clave in claves or ("r",):
        ext = v.pop(clave + "_ext", None)
        if ext is None:
            continue
        base = v.get(clave)
        if not isinstance(base, Nodo) or not isinstance(ext, Nodo):
            return False
        punto = base.fin
        if punto >= p.n or p.t[punto].clave != "." or not p.t[punto].pegado or not p.t[ext.inicio].pegado:
            return False
        v[clave] = literal(p.texto_original(base.inicio, ext.fin), inicio=base.inicio, fin=ext.fin)
    return True


def abierto(nodo: Any, p: Any) -> bool:
    """True si es un archivo ya abierto («abre notas.txt como f» → ``f``)."""
    if not isinstance(nodo, Nodo):
        return False
    if nodo.tipo == ABIERTO:
        return True
    if nodo.nombre_simple and nodo.codigo == nodo.nombre_simple:
        guardado = p.sim.ns.get(nodo.codigo)
        return not isinstance(guardado, (str, bytes)) and hasattr(guardado, "read") and hasattr(guardado, "write")
    return False


def _abierto_en(v: Valores, p: Any, clave: str = "r") -> Optional[Nodo]:
    """El archivo abierto que hay en el hueco (o None); lo deja leído en ``v``."""
    leido = valor(v.get(clave), p)
    if abierto(leido, p):
        v[clave] = leido
        return leido
    return None


def palabras_fijas(p: Any, v: Valores) -> Set[str]:
    """Las palabras de la frase que no están dentro de ningún hueco."""
    a, b = p.actual
    tapadas: Set[int] = set()
    for hueco in v.values():
        if isinstance(hueco, Nodo) and hueco.fin > hueco.inicio:
            tapadas.update(range(hueco.inicio, hueco.fin))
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


#: Lo que pone en un archivo, sin el salto de línea del final (así «hola» es igual a «hola»).
_SIN_FINAL = ".rstrip('\\n')"


def _contenido(v: Valores, p: Any, limpio: bool = True) -> Optional[Nodo]:
    """Lo que pone en un archivo (por su ruta o ya abierto)."""
    if not juntar_extension(v, p):
        return None
    f = _abierto_en(v, p)
    if f is not None:
        return p.nodo("%s.read()%s" % (f.codigo, _SIN_FINAL if limpio else ""), "str", [f])
    limpia = ruta(v["r"], p)
    if limpia is None:
        return None
    return p.nodo("_es.leer_archivo(%s)%s" % (limpia.codigo, _SIN_FINAL if limpio else ""), "str", [limpia])


def _leer(v: Valores, p: Any) -> Optional[Nodo]:
    return _contenido(v, p)


#: Lo que se puede enseñar como texto: «muestra notas.txt» enseña lo que pone.
_DE_TEXTO = frozenset("txt csv tsv json md log ini cfg conf yaml yml xml html htm py es sql sh bat js css".split())


def _mostrar_si_es_de_texto(v: Valores, p: Any) -> Optional[Resultado]:
    """«muestra notas.txt»: con un nombre de archivo de texto, enseñar lo que pone (no el nombre)."""
    ext, r = v.get("r_ext"), v.get("r")
    if not isinstance(ext, Nodo) or ext.fin <= ext.inicio or not isinstance(r, Nodo) or r.fin <= r.inicio:
        return None
    if len(p.texto_original(r.inicio, r.fin).split()) != 1:
        return None  # «muestra la ruta completa de notas.txt» es otra cosa
    if p.texto_original(ext.inicio, ext.fin).strip().lower() not in _DE_TEXTO or not juntar_extension(v, p, "r"):
        return None
    return _mostrar_archivo(v, p)


def _mostrar_archivo(v: Valores, p: Any) -> Optional[Resultado]:
    """«lee el archivo notas.txt» como orden: enseña lo que pone."""
    f = _abierto_en(v, p)
    if f is not None:
        return Resultado("print(%s.read()%s)" % (f.codigo, _SIN_FINAL))
    if not preparar_rutas(v, p, "r"):
        return None
    return Resultado("print(_es.leer_archivo(%s)%s)" % (v["r"].codigo, _SIN_FINAL))


def _codigo_lineas(v: Valores, p: Any) -> Optional[Nodo]:
    """Las líneas de un archivo (por su ruta o ya abierto), sin los saltos de línea."""
    if not juntar_extension(v, p):
        return None
    f = _abierto_en(v, p)
    if f is not None:
        return p.nodo("%s.read().splitlines()" % f.codigo, "list", [f])
    limpia = ruta(v["r"], p)
    if limpia is None:
        return None
    return p.nodo("_es.lineas_archivo(%s)" % limpia.codigo, "list", [limpia])


def _una_linea(cual: str):
    """La primera, la última o la línea n de un archivo."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        lineas = _codigo_lineas(v, p)
        if lineas is None:
            return None
        if cual == "primera":
            return p.nodo("%s[0]" % lineas.codigo, "str", [lineas])
        if cual == "ultima":
            return p.nodo("%s[-1]" % lineas.codigo, "str", [lineas])
        n: Nodo = v["n"]
        if n.tipo not in (None, "int") or n.desconocido:
            return None
        numero = p.entero(n)
        if numero is not None and numero > 0:
            return p.nodo("%s[%d]" % (lineas.codigo, numero - 1), "str", [lineas, n])
        return p.nodo("_es.elemento(%s, %s)" % (lineas.codigo, n.codigo), "str", [lineas, n])

    return codigo


def _varias_lineas(cuales: str):
    """Las primeras o las últimas n líneas de un archivo."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        n: Nodo = v["n"]
        if n.tipo not in (None, "int") or n.desconocido:
            return None
        lineas = _codigo_lineas(v, p)
        if lineas is None:
            return None
        trozo = "[:%s]" % n.codigo if cuales == "primeras" else "[-%s:]" % p.envolver(n)
        return p.nodo(lineas.codigo + trozo, "list", [lineas, n])

    return codigo


def _contar(que: str):
    """Cuántas líneas, palabras o letras tiene un archivo."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        if que == "lineas":
            lineas = _codigo_lineas(v, p)
            return None if lineas is None else p.nodo("len(%s)" % lineas.codigo, "int", [lineas])
        contenido = _contenido(v, p, limpio=que != "palabras")
        if contenido is None:
            return None
        if que == "palabras":
            return p.nodo("len(%s.split())" % contenido.codigo, "int", [contenido])
        return p.nodo("len(%s)" % contenido.codigo, "int", [contenido])

    return codigo


def _leer_lineas_orden(v: Valores, p: Any) -> Optional[Resultado]:
    """«lee la primera línea de notas.txt» como orden: la enseña (no es pedir algo por teclado)."""
    fijas = palabras_fijas(p, v)
    if "n" in v:
        cuales = "primeras" if "primeras" in fijas else "ultimas" if "ultimas" in fijas else ""
        nodo = _varias_lineas(cuales)(v, p) if cuales else _una_linea("n")(v, p)
    elif fijas & {"ultima", "ultimo"}:
        nodo = _una_linea("ultima")(v, p)
    else:
        nodo = _una_linea("primera")(v, p)
    if nodo is None:
        return None
    return Resultado("print(%s)" % nodo.codigo)


def _palabras(v: Valores, p: Any) -> Optional[Nodo]:
    contenido = _contenido(v, p, limpio=False)
    if contenido is None:
        return None
    return p.nodo("%s.split()" % contenido.codigo, "list", [contenido])


def _numeros(v: Valores, p: Any) -> Optional[Nodo]:
    lineas = _codigo_lineas(v, p)
    if lineas is None:
        return None
    return p.nodo("[_es.numero(x) for x in %s if x.strip()]" % lineas.codigo, "list", [lineas])


def _cada_linea(v: Valores, p: Any) -> Optional[Resultado]:
    """«para cada línea del archivo notas.txt»; con «palabra» o «letra», de palabra en palabra..."""
    variable: str = v.get("var") or "linea"
    clave = normalizar(variable)
    fijas = palabras_fijas(p, v)
    f = _abierto_en(v, p)
    if f is not None:
        contenido = "%s.read()" % f.codigo
    else:
        if es_carpeta(v.get("r"), p):
            return None  # «para cada archivo de la carpeta fotos»: eso son sus archivos, no líneas
        if not preparar_rutas(v, p, "r"):
            return None
        contenido = "_es.leer_archivo(%s)" % v["r"].codigo
    if clave in ("palabra", "palabras") or "palabra" in fijas or "palabras" in fijas:
        iterable = "%s.split()" % contenido
        variable = "palabra" if "var" not in v else variable
    elif clave in ("letra", "letras", "caracter", "caracteres"):
        iterable = contenido + _SIN_FINAL
    elif f is not None:
        iterable = "%s.splitlines()" % contenido
    else:
        iterable = "_es.lineas_archivo(%s)" % v["r"].codigo
    return Resultado(
        "for %s in %s:" % (variable, iterable),
        define=[(variable, "str")],
        asigna=[variable],
        bucle=variable,
    )


def es_carpeta(nodo: Any, p: Any) -> bool:
    """¿Dice el hueco que es una carpeta? («la carpeta fotos», «la carpeta actual», «aquí»)."""
    if not isinstance(nodo, Nodo) or nodo.fin <= nodo.inicio:
        return False
    i = _sin_articulos(p, nodo.inicio, nodo.fin)
    if _clave(p, i) in ("carpeta", "carpetas", "directorio", "directorios", "aqui"):
        return True
    return _carpeta_especial(p, nodo.inicio, nodo.fin) is not None


def _siguiente_linea(v: Valores, p: Any) -> Optional[Nodo]:
    f = valor(v.get("f"), p)
    if not abierto(f, p):
        return None
    return p.nodo("%s.readline().rstrip('\\n')" % f.codigo, "str", [f])


# ---------------------------------------------------------------------------
# Escribir
# ---------------------------------------------------------------------------


def _escribir(anadir: bool):
    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        if not juntar_extension(v, p):
            return None
        x: Nodo = v["x"]
        f = _abierto_en(v, p)
        if f is not None:
            return Resultado("print(%s, file=%s)" % (x.codigo, f.codigo))
        if not preparar_rutas(v, p, "r"):
            return None
        r = v["r"]
        especiales = {"json"} if anadir else {"json", "csv"}
        if extension(r) in especiales or especiales & palabras_fijas(p, v):
            return None  # eso lo guardan las entradas de JSON y CSV (a un JSON no se le añaden líneas)
        nombra = (("archivo", r.codigo),)
        if anadir:
            return Resultado("_es.archivos_anadir(%s, %s)" % (r.codigo, x.codigo), nombra=nombra)
        return Resultado("_es.escribir_archivo(%s, %s)" % (r.codigo, x.codigo), nombra=nombra)

    return codigo


def _reemplazar_en_archivo(v: Valores, p: Any) -> Optional[Resultado]:
    """«reemplaza hola por adiós en saludo.txt»: cambia el texto dentro del archivo."""
    if not juntar_extension(v, p) or not preparar_rutas(v, p, "r"):
        return None
    a, b = _caracter(v["a"], p), v["b"]
    b = literal("", inicio=b.inicio, fin=b.fin) if b.tipo == "none" else _caracter(b, p)
    if a.tipo not in (None, "str", "int", "float") or b.tipo not in (None, "str", "int", "float"):
        return None
    a, b = _suelto(a), _suelto(b)
    v["a"], v["b"] = a, b  # las palabras sueltas son el texto: ya no son desconocidas
    r = v["r"]
    return Resultado(
        "_es.reemplazar_en_archivo(%s, %s, %s)" % (r.codigo, _codigo_texto(a, p), _codigo_texto(b, p)),
        nombra=(("archivo", r.codigo),),
    )


#: Direcciones de páginas web («google.com», «www.marca.es/deportes»).
_RE_WEB = re.compile(
    r"(https?://)?(www\.)?[\w\-]+(\.[\w\-]+)*\.(com|es|org|net|io|dev|edu|gob|gov|info|me|tv|co|uk|eu|app|cat|ai)(/\S*)?"
)


def _abrir(modo: str):
    """``with open(...) as f:``: el archivo queda abierto dentro del bloque."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        if not preparar_rutas(v, p, "r"):
            return None
        r: Nodo = v["r"]
        if not modo and "f" not in v and r.es_literal and isinstance(r.valor, str) and _RE_WEB.fullmatch(r.valor.lower()):
            return None  # «abre google.com»: es una página, no un archivo
        nombre = v.get("f") or ("fichero" if r.codigo == "archivo" else "archivo")
        extra = ", %r" % modo if modo else ""
        return Resultado(
            "with open(%s%s, encoding='utf-8') as %s:" % (r.codigo, extra, nombre),
            define_dentro=[(nombre, ABIERTO)],
            asigna=[nombre],
        )

    return codigo


def unir_en_carpeta(carpeta: Nodo, nombre: Nodo) -> str:
    """El código de ``nombre`` dentro de ``carpeta`` (``os.path.join('fotos', 'a.png')``)."""
    if carpeta.codigo == "os.getcwd()":
        return nombre.codigo  # en la carpeta en la que se está, el nombre basta
    return "os.path.join(%s, %s)" % (carpeta.codigo, nombre.codigo)


def carpeta_de_destino(v: Valores, p: Any) -> Tuple[bool, Optional[Nodo]]:
    """La carpeta donde se crea algo: «en prueba», «dentro de la carpeta fotos», «ahí».

    Devuelve (si la frase dice una carpeta, cuál es). Sin hueco ``d`` y sin
    «ahí»/«dentro», (False, None): se crea en la carpeta en la que se está.
    """
    if "d" in v:
        return True, ruta(v["d"], p, True, especiales=True)
    fijas = palabras_fijas(p, v)
    if fijas & {"ahi", "alli", "alla", "dentro"}:
        codigo = p.sim.rutas.get("carpeta")
        if not codigo:
            return True, None
        inicio, fin = p.actual
        return True, nodo_de_codigo(codigo, p, inicio, fin)
    return False, None


def _crear_archivo(v: Valores, p: Any) -> Optional[Resultado]:
    """«crea 1.txt», «crea 1.txt, 2.txt y 3.txt», «crea 1.txt en prueba», «crea 1.txt ahí»."""
    if not juntar_extension(v, p, "r"):
        return None
    hay_carpeta, carpeta = carpeta_de_destino(v, p)
    if hay_carpeta and carpeta is None:
        return None
    nombres = [ruta(v["r"], p, especiales=False)]
    if nombres[0] is None:
        nombres = rutas_enumeradas(v["r"], p, especiales=False) or []
        if not nombres:
            return None
    v["r"] = nombres[0]
    rutas = [unir_en_carpeta(carpeta, x) if carpeta is not None else x.codigo for x in nombres]
    importa = {"pathlib"} | ({"os"} if any(r.startswith("os.") for r in rutas) else set())
    nombra = [("archivo", rutas[-1])]
    if carpeta is not None:
        nombra.insert(0, ("carpeta", carpeta.codigo))
    return Resultado(
        "\n".join("pathlib.Path(%s).touch()" % r for r in rutas),
        importa=frozenset(importa),
        nombra=tuple(nombra),
    )


def _ruta_y_plantilla(plantilla: str, tipo: Optional[str] = None, clase: str = "expresion", explicita: Optional[bool] = None):
    """Código sencillo con una ruta ``{r}`` (y otra ``{d}``, el destino, si hace falta)."""

    def codigo(v: Valores, p: Any) -> Any:
        if not juntar_extension(v, p, "r", "d"):
            return None
        claves = [c for c in ("r", "d") if c in v]
        if clase != "expresion" and claves == ["r"] and ruta(v["r"], p, explicita, False) is None:
            # «borra a.txt, b.txt y c.txt»: lo mismo con cada una, por orden.
            varias = rutas_enumeradas(v["r"], p, explicita, especiales=False)
            if varias is None:
                return None
            return Resultado("\n".join(p.rellenar(plantilla, {"r": x}) for x in varias))
        if clase == "expresion":
            limpias = {}
            for c in claves:
                limpia = ruta(v[c], p, explicita if c == "r" else True)  # «la carpeta actual» vale
                if limpia is None:
                    return None
                limpias[c] = limpia
            return p.nodo(p.rellenar(plantilla, limpias), tipo, list(limpias.values()))
        if not preparar_rutas(v, p, "r", explicita=explicita, especiales=False):
            return None
        # «a la carpeta de arriba», «a la carpeta personal»; pero «renombra x.txt a actual» es un nombre.
        if "d" in v and not preparar_rutas(v, p, "d", explicita=True, especiales=_explicita(v["d"], p)):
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
    if not juntar_extension(v, p):
        return None
    limpia = ruta(v["r"], p)
    if limpia is None:
        return None
    v["r"] = limpia
    if "no" in palabras_fijas(p, v):
        return p.nodo("not os.path.exists(%s)" % limpia.codigo, "bool", [limpia])
    return p.nodo("os.path.exists(%s)" % limpia.codigo, "bool", [limpia])


#: Palabras que siguen una condición compuesta («... existe y x es 5»).
_SIGUE_CONDICION = frozenset("y e o u ni pero aunque and or".split())


def _si_existe(v: Valores, p: Any) -> Optional[Resultado]:
    """«si salida.txt existe»: la condición con el nombre del archivo delante.

    Como condición normal no se puede leer si el nombre está hecho de
    palabras conocidas («salida», «copia»), así que aquí va entera.
    """
    fin = p.actual[1]
    if fin < p.n and p.t[fin].clave in _SIGUE_CONDICION:
        return None  # «si notas.txt existe y x es 5»: eso es una condición compuesta
    if not juntar_extension(v, p) or not preparar_rutas(v, p, "r", explicita=False):
        return None
    fijas = palabras_fijas(p, v)
    if fijas & {"carpeta", "directorio"}:
        funcion = "isdir"
    elif fijas & {"archivo", "fichero", "documento"}:
        funcion = "isfile"
    else:
        funcion = "exists"
    negada = "not " if "no" in fijas else ""
    return Resultado("if %sos.path.%s(%s):" % (negada, funcion, v["r"].codigo))


def _tamano(v: Valores, p: Any) -> Optional[Nodo]:
    if not juntar_extension(v, p):
        return None
    limpia = ruta(v["r"], p)
    if limpia is None:
        return None
    return p.nodo("os.path.getsize(%s)" % limpia.codigo, "int", [limpia])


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


# ---------------------------------------------------------------------------
# Entradas
# ---------------------------------------------------------------------------

#: «el archivo», «el fichero»: lo que puede ir delante de la ruta.
_ARCHIVO = "[el] [<archivos_fichero>]"

ENTRADAS: List[Entrada] = [
    # --- Leer -------------------------------------------------------------
    Entrada(
        python="open(r).read()",
        formas=con_extension(
            [
                "(contenido de|lo que pone en|lo que hay en|lo que dice|lo que tiene|texto de|todo lo que pone en|lee|leer|lee todo|lee entero) [el] <archivos_fichero> {r}",
                "(lo que pone|lo que dice|lo que tiene) [el] <archivos_fichero> {r}",
                "(contenido de|lo que pone en|lo que hay en|lo que dice|todo lo que pone en|lee|leer|lee todo) {r}",
                # «qué hay en notas.txt», «qué pone en la lista.txt», «qué tiene dentro el archivo datos.csv»
                "(que|lo que) (hay|pone|dice|tiene|contiene|lleva) (en|dentro de) [el] [<archivos_fichero>] {r}",
                "(que|lo que) (hay|pone|dice|tiene|contiene|lleva) dentro [el] [<archivos_fichero>] {r}",
            ]
        )
        # «qué tiene notas.txt», «qué pone datos.csv»: sin «en», solo con un nombre de archivo
        + ["(que|lo que) (tiene|pone|dice|contiene|lleva) [el] [<archivos_fichero>] {r:texto} . {r_ext:texto}"],
        codigo=_leer,
        tipo="str",
        descripcion="Lo que pone en un archivo de texto (todo junto, sin el salto de línea del final)",
        ejemplos=[
            ("texto vale contenido del archivo notas.txt", "texto = _es.leer_archivo('notas.txt').rstrip('\\n')"),
            ("muestra lo que pone en notas.txt", "print(_es.leer_archivo('notas.txt').rstrip('\\n'))"),
            ("muestra que hay en el archivo notas.txt", "print(_es.leer_archivo('notas.txt').rstrip('\\n'))"),
            ("frase vale el contenido de ruta", "frase = _es.leer_archivo(ruta).rstrip('\\n')"),
            ("texto vale el contenido de salida.txt", "texto = _es.leer_archivo('salida.txt').rstrip('\\n')"),
        ],
    ),
    Entrada(
        python="print(open(r).read())",
        formas=[
            "(lee|leer|lee todo|muestra todo|enseña todo) [el] <archivos_fichero> {r:texto}",
            "<mostrar> [el] <archivos_fichero> {r:texto}",
            "<mostrar> [todo] [el] contenido de [el] <archivos_fichero> {r:texto}",
        ],
        codigo=_mostrar_archivo,
        clase="sentencia",
        descripcion="Enseña lo que pone en un archivo",
        ejemplos=[
            ("lee el archivo notas.txt", "print(_es.leer_archivo('notas.txt').rstrip('\\n'))"),
            ("muestra el fichero salida.txt", "print(_es.leer_archivo('salida.txt').rstrip('\\n'))"),
        ],
    ),
    Entrada(
        python="print(open('notas.txt').read())",
        formas=["<mostrar> {r:texto} . {r_ext:texto}"],
        codigo=_mostrar_si_es_de_texto,
        clase="sentencia",
        descripcion="Enseña lo que pone en un archivo de texto dicho por su nombre («muestra notas.txt»)",
        nota="Para enseñar el nombre tal cual, entre comillas: muestra \"notas.txt\".",
        ejemplos=[
            ("muestra notas.txt", "print(_es.leer_archivo('notas.txt').rstrip('\\n'))"),
            ("enséñame datos.csv", "print(_es.leer_archivo('datos.csv').rstrip('\\n'))"),
        ],
    ),
    Entrada(
        python="open(r).read().splitlines()",
        formas=con_extension(
            [
                "(lineas de|renglones de|lista de lineas de) " + _ARCHIVO + " {r}",
                "(lee|leer) [las] lineas de " + _ARCHIVO + " {r}",
            ]
        ),
        codigo=_codigo_lineas,
        tipo="list",
        descripcion="Las líneas de un archivo, en una lista",
        ejemplos=[
            ("para cada linea en las líneas del archivo notas.txt", "for linea in _es.lineas_archivo('notas.txt'):\n    pass"),
            ("muestra las líneas de notas.txt", "print(_es.lineas_archivo('notas.txt'))"),
            ("para cada línea en las líneas de copia.txt muestra línea", "for linea in _es.lineas_archivo('copia.txt'):\n    print(linea)"),
        ],
    ),
    Entrada(
        python="open(r).read().split()",
        formas=con_extension(["(palabras de|lista de palabras de|palabras que hay en) " + _ARCHIVO + " {r}"]),
        codigo=_palabras,
        tipo="list",
        descripcion="Las palabras de un archivo, en una lista",
        ejemplos=[
            ("muestra las palabras de notas.txt", "print(_es.leer_archivo('notas.txt').split())"),
            ("lista vale las palabras del archivo diario.txt", "lista = _es.leer_archivo('diario.txt').split()"),
        ],
    ),
    Entrada(
        python="open(r).read().splitlines()[0]",
        formas=con_extension(["(primera linea|primer renglon) de " + _ARCHIVO + " {r}"]),
        codigo=_una_linea("primera"),
        tipo="str",
        descripcion="La primera línea de un archivo",
        ejemplos=[("muestra la primera línea de notas.txt", "print(_es.lineas_archivo('notas.txt')[0])")],
    ),
    Entrada(
        python="open(r).read().splitlines()[-1]",
        formas=con_extension(["(ultima linea|ultimo renglon) de " + _ARCHIVO + " {r}"]),
        codigo=_una_linea("ultima"),
        tipo="str",
        descripcion="La última línea de un archivo",
        ejemplos=[("muestra la última línea del archivo notas.txt", "print(_es.lineas_archivo('notas.txt')[-1])")],
    ),
    Entrada(
        python="open(r).read().splitlines()[n - 1]",
        formas=con_extension(["(linea|linea numero|renglon|renglon numero) {n} de " + _ARCHIVO + " {r}"]),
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
        formas=con_extension(
            ["(primeras) {n} (lineas|renglones) de " + _ARCHIVO + " {r}", "{n} primeras (lineas|renglones) de " + _ARCHIVO + " {r}"]
        ),
        codigo=_varias_lineas("primeras"),
        tipo="list",
        descripcion="Las primeras líneas de un archivo",
        ejemplos=[("muestra las primeras 5 líneas de notas.txt", "print(_es.lineas_archivo('notas.txt')[:5])")],
    ),
    Entrada(
        python="open(r).read().splitlines()[-n:]",
        formas=con_extension(
            ["(ultimas) {n} (lineas|renglones) de " + _ARCHIVO + " {r}", "{n} ultimas (lineas|renglones) de " + _ARCHIVO + " {r}"]
        ),
        codigo=_varias_lineas("ultimas"),
        tipo="list",
        descripcion="Las últimas líneas de un archivo",
        ejemplos=[("muestra las últimas 2 líneas de notas.txt", "print(_es.lineas_archivo('notas.txt')[-2:])")],
    ),
    Entrada(
        python="print(open(r).read().splitlines()[0])",
        formas=[
            "(lee|leer) [la] (primera linea|primer renglon|ultima linea|ultimo renglon) de " + _ARCHIVO + " {r:texto}",
            "(lee|leer) [la] (linea|renglon) [numero] {n} de " + _ARCHIVO + " {r:texto}",
            "(lee|leer) [las] (primeras|ultimas) {n} (lineas|renglones) de " + _ARCHIVO + " {r:texto}",
        ],
        codigo=_leer_lineas_orden,
        clase="sentencia",
        descripcion="Enseña una línea de un archivo (o las primeras o las últimas)",
        ejemplos=[
            ("lee la primera línea de notas.txt", "print(_es.lineas_archivo('notas.txt')[0])"),
            ("lee la línea 2 de salida.txt", "print(_es.lineas_archivo('salida.txt')[1])"),
            ("lee las últimas 3 líneas del archivo notas.txt", "print(_es.lineas_archivo('notas.txt')[-3:])"),
        ],
    ),
    Entrada(
        python="len(open(r).read().splitlines())",
        formas=con_extension(
            [
                "(cuantas lineas tiene|cuantas lineas hay en|numero de lineas de|cantidad de lineas de|total de lineas de|cuenta las lineas de|contar las lineas de|cuantos renglones tiene) " + _ARCHIVO + " {r}",
            ]
        ),
        codigo=_contar("lineas"),
        tipo="int",
        descripcion="Cuántas líneas tiene un archivo",
        ejemplos=[
            ("muestra cuántas líneas tiene notas.txt", "print(len(_es.lineas_archivo('notas.txt')))"),
            ("n vale el número de líneas del archivo diario.txt", "n = len(_es.lineas_archivo('diario.txt'))"),
        ],
    ),
    Entrada(
        python="len(open(r).read().split())",
        formas=con_extension(
            [
                "(cuantas palabras tiene|cuantas palabras hay en|numero de palabras de|cantidad de palabras de|total de palabras de|cuenta las palabras de|contar las palabras de) " + _ARCHIVO + " {r}",
            ]
        ),
        codigo=_contar("palabras"),
        tipo="int",
        descripcion="Cuántas palabras tiene un archivo",
        ejemplos=[("n vale cuántas palabras tiene el archivo notas.txt", "n = len(_es.leer_archivo('notas.txt').split())")],
    ),
    Entrada(
        python="len(open(r).read())",
        formas=con_extension(
            [
                "(cuantas letras tiene|cuantos caracteres tiene|numero de letras de|numero de caracteres de|cantidad de caracteres de|cuenta las letras de|cuenta los caracteres de) " + _ARCHIVO + " {r}",
            ]
        ),
        codigo=_contar("letras"),
        tipo="int",
        descripcion="Cuántas letras (caracteres) tiene un archivo, contando espacios y saltos de línea (menos el del final)",
        ejemplos=[("muestra cuántos caracteres tiene notas.txt", "print(len(_es.leer_archivo('notas.txt').rstrip('\\n')))")],
    ),
    Entrada(
        python="[float(x) for x in open(r)]",
        formas=con_extension(["(numeros de|numeros que hay en) " + _ARCHIVO + " {r}"]),
        codigo=_numeros,
        tipo="list",
        descripcion="Los números de un archivo con un número en cada línea",
        ejemplos=[
            (
                "muestra la suma de los números de datos.txt",
                "print(sum([_es.numero(x) for x in _es.lineas_archivo('datos.txt') if x.strip()]))",
            )
        ],
    ),
    Entrada(
        python="for linea in open(r)",
        formas=[
            "(para|por) cada {var:nombre} (de|en|dentro de|que hay en) " + _ARCHIVO + " {r:texto}",
            "(lee|leer|recorre|recorrer|repasa|repasar) " + _ARCHIVO + " {r:texto} (linea a linea|linea por linea|por lineas|renglon a renglon|palabra a palabra|palabra por palabra|por palabras)",
            "(recorre|recorrer|repasa|repasar) [las] (lineas|palabras) de " + _ARCHIVO + " {r:texto}",
        ],
        codigo=_cada_linea,
        clase="bloque",
        bloque="para",
        descripcion="Repite algo con cada línea de un archivo (o con cada palabra, si se dice «palabra»)",
        ejemplos=[
            ("para cada línea del archivo notas.txt muestra línea", "for linea in _es.lineas_archivo('notas.txt'):\n    print(linea)"),
            ("lee notas.txt línea a línea", "for linea in _es.lineas_archivo('notas.txt'):\n    pass"),
            ("para cada palabra de notas.txt", "for palabra in _es.leer_archivo('notas.txt').split():\n    pass"),
            ("para cada línea de salida.txt muestra línea", "for linea in _es.lineas_archivo('salida.txt'):\n    print(linea)"),
        ],
    ),
    # --- Abrir un archivo para usarlo en un bloque --------------------------
    Entrada(
        python="with open(r) as f:",
        formas=[
            "(abre|abrir) " + _ARCHIVO + " {r:texto} [para leer|para lectura|en modo lectura|solo para leer] [<archivos_llamado> {f:nombre}]",
            "con [el] <archivos_fichero> {r:texto} abierto [para leer|para lectura|en modo lectura] [<archivos_llamado> {f:nombre}]",
        ],
        codigo=_abrir(""),
        clase="bloque",
        bloque="con",
        descripcion="Abre un archivo para leerlo dentro del bloque (al acabar el bloque se cierra solo)",
        nota="Dentro del bloque se usa con su nombre: «para cada línea de f», «lee f».",
        ejemplos=[
            ("abre notas.txt como f", "with open('notas.txt', encoding='utf-8') as f:\n    pass"),
            ("con el archivo notas.txt abierto como f", "with open('notas.txt', encoding='utf-8') as f:\n    pass"),
            ("abre notas.txt como f: muestra lee f", "with open('notas.txt', encoding='utf-8') as f:\n    print(f.read().rstrip('\\n'))"),
        ],
    ),
    Entrada(
        python="with open(r, 'w') as f:",
        formas=[
            "(abre|abrir) " + _ARCHIVO + " {r:texto} (para escribir|para escritura|en modo escritura|para guardar|para sobrescribir|para escribir desde cero) [<archivos_llamado> {f:nombre}]",
            "con [el] <archivos_fichero> {r:texto} abierto (para escribir|para escritura|en modo escritura|para guardar) [<archivos_llamado> {f:nombre}]",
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
            "(abre|abrir) " + _ARCHIVO + " {r:texto} (para añadir|para agregar|para añadir al final|para escribir al final|para seguir escribiendo|en modo añadir) [<archivos_llamado> {f:nombre}]",
            "con [el] <archivos_fichero> {r:texto} abierto (para añadir|para agregar|para añadir al final|para escribir al final) [<archivos_llamado> {f:nombre}]",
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
            "(lee|leer) (una|otra|la siguiente) linea de [el] [<archivos_fichero>] {f}",
            "(siguiente linea|la siguiente linea|otra linea) de [el] [<archivos_fichero>] {f}",
        ],
        codigo=_siguiente_linea,
        tipo="str",
        descripcion="Lee la siguiente línea de un archivo abierto (vacía si ya no quedan)",
        ejemplos=[
            (
                "abre notas.txt como f: muestra la siguiente línea de f",
                "with open('notas.txt', encoding='utf-8') as f:\n    print(f.readline().rstrip('\\n'))",
            )
        ],
    ),
    # --- Escribir -----------------------------------------------------------
    Entrada(
        python="open(r, 'w').write(x)",
        formas=con_extension(
            [
                "(escribe|guarda|graba|pon) {x:valor} en [el] <archivos_fichero> {r:texto}",
                "(guarda|graba|escribe) en [el] <archivos_fichero> {r} {x:valor}",
                "(escribe|guarda|graba|exporta) {x:valor} en {r:texto}",
                "(sobrescribe|reescribe) " + _ARCHIVO + " {r:texto} con {x:valor}",
            ]
        )
        + [
            "(guarda|graba|escribe) en [el] <archivos_fichero> {r:texto} . {r_ext:texto} {x:valor}",
            "(guarda|graba|escribe) en {r:texto} . {r_ext:texto} {x:valor}",
        ],
        codigo=_escribir(False),
        clase="sentencia",
        texto_en=("x",),
        descripcion="Escribe en un archivo (borra lo que tenía)",
        nota="Una lista se escribe con un elemento en cada línea.",
        ejemplos=[
            ("escribe hola en el archivo saludo.txt", "_es.escribir_archivo('saludo.txt', 'hola')"),
            ("guarda palabras en notas.txt", "_es.escribir_archivo('notas.txt', palabras)"),
            ("escribe adiós en salida.txt", "_es.escribir_archivo('salida.txt', 'adiós')"),
        ],
    ),
    Entrada(
        python="open(r, 'a').write(x)",
        formas=[
            "(añade|agrega|apunta|anota|escribe) [una] (linea|frase) (con|que diga|que ponga) {x:valor} (a|al|en|al final de) " + _ARCHIVO + " {r:texto}",
            "(añade|agrega|apunta|anota) {x:valor} (al|en el|al final del) <archivos_fichero> {r:texto}",
            "(añade|agrega|apunta|anota|escribe) {x:valor} al final de " + _ARCHIVO + " {r:texto}",
            "(añade|agrega|apunta|anota) {x:valor} (a|en) {r:texto}",
        ],
        codigo=_escribir(True),
        clase="sentencia",
        texto_en=("x",),
        descripcion="Añade una línea al final de un archivo (lo crea si no existe)",
        ejemplos=[
            ("añade adiós al archivo saludo.txt", "_es.archivos_anadir('saludo.txt', 'adiós')"),
            ("apunta hola a diario.txt", "_es.archivos_anadir('diario.txt', 'hola')"),
        ],
    ),
    # --- Comprobar ------------------------------------------------------------
    Entrada(
        python="os.path.exists(r)",
        formas=con_extension(
            [
                "(existe|exista|hay) [el|un|una] (<archivos_fichero>|<archivos_carpeta>) {r}",
                "[el] (<archivos_fichero>|<archivos_carpeta>) {r:texto} [no] (existe|exista)",
                "si (existe|hay) [el|un|una] [<archivos_fichero>|<archivos_carpeta>] {r}",
                "(existe|exista|hay) {r}",
                "{r} [no] (existe|exista)",
            ]
        ),
        codigo=_existe,
        tipo="bool",
        sufijo=COMPARACION,
        importa=("os",),
        descripcion="Si existe un archivo o una carpeta",
        ejemplos=[
            ("si existe el archivo notas.txt", "if os.path.exists('notas.txt'):\n    pass"),
            ("si notas.txt no existe", "if not os.path.exists('notas.txt'):\n    pass"),
            ("si existe salida.txt muestra hay", "if os.path.exists('salida.txt'):\n    print('hay')"),
        ],
    ),
    Entrada(
        python="if os.path.exists(r):",
        formas=[
            "si {r:texto} . {r_ext:texto} [no] (existe|esta|exista)",
            "si {r:texto} . {r_ext:texto} [no] es [un] <archivos_fichero>",
            "si {r:texto} . {r_ext:texto} [no] es [una] <archivos_carpeta>",
        ],
        codigo=_si_existe,
        clase="bloque",
        bloque="si",
        importa=("os",),
        descripcion="Hace algo solo si existe un archivo (o si no existe)",
        nota="Es lo mismo que «si existe salida.txt», con el nombre delante.",
        ejemplos=[
            ("si salida.txt existe muestra hay", "if os.path.exists('salida.txt'):\n    print('hay')"),
            ("si copia.txt no existe", "if not os.path.exists('copia.txt'):\n    pass"),
            ("si salida.txt es un archivo", "if os.path.isfile('salida.txt'):\n    pass"),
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
        formas=con_extension(
            [
                "(cuanto ocupa|cuanto pesa|cuantos bytes ocupa|cuantos bytes tiene|cuantos bytes pesa) " + _ARCHIVO + " {r}",
                "(tamaño|tamaño en bytes|peso) de [el] <archivos_fichero> {r}",
                "(peso) de {r}",
                "(que tamaño tiene|que tamaño ocupa|cuanto espacio ocupa|que peso tiene) " + _ARCHIVO + " {r}",
            ]
        )
        + ["(tamaño|tamaño en bytes) de {r:texto} . {r_ext:texto}"],
        codigo=_tamano,
        tipo="int",
        importa=("os",),
        descripcion="Cuánto ocupa un archivo, en bytes",
        ejemplos=[
            ("muestra cuánto ocupa notas.txt", "print(os.path.getsize('notas.txt'))"),
            ("muestra el tamaño del archivo notas.txt", "print(os.path.getsize('notas.txt'))"),
            ("muestra el tamaño de foto.png", "print(os.path.getsize('foto.png'))"),
        ],
    ),
    # --- Crear, vaciar, borrar, copiar y mover --------------------------------
    Entrada(
        python="open(r, 'a').close()",
        formas=[
            "(crea|crear|haz|hacer) [un|el] [nuevo] <archivos_fichero> [vacio|nuevo] [llamado|que se llame|de nombre] {r:texto}",
            "(crea|crear|haz|hacer) [los|unos] [nuevos] (archivos|ficheros|documentos) [vacios|nuevos] [llamados|que se llamen|de nombre] {r:texto}",
            "(crea|crear) [un|el] <archivos_fichero> {r:texto} vacio",
            "(crea|crear) {r:texto} . {r_ext:texto}",
            "(crea|crear) {r:texto}",
            # «crea 1.txt en la carpeta prueba», «crea 1.txt ahí» (en la última carpeta nombrada)
            "(crea|crear|haz|hacer) [un|el|los|unos] [nuevo|nuevos] [<archivos_fichero>|archivos|ficheros] [vacio|nuevo|vacios|nuevos] [llamado|que se llame|llamados] {r:texto} (en|dentro de) [la] [<archivos_carpeta>] {d:texto}",
            "(crea|crear) {r:texto} . {r_ext:texto} (en|dentro de) [la] [<archivos_carpeta>] {d:texto}",
            "(crea|crear|haz|hacer) [un|el|los|unos] [nuevo|nuevos] [<archivos_fichero>|archivos|ficheros] [vacio|nuevo|vacios|nuevos] [llamado|que se llame|llamados] {r:texto} (ahi|alli|alla|dentro|ahi dentro|alli dentro)",
            "(crea|crear) {r:texto} . {r_ext:texto} (ahi|alli|alla|dentro|ahi dentro|alli dentro)",
        ],
        codigo=_crear_archivo,
        clase="sentencia",
        importa=("pathlib",),
        descripcion="Crea un archivo vacío (si ya existía, no lo toca)",
        nota=(
            "Varios a la vez: «crea 1.txt, 2.txt y 3.txt». En otra carpeta: «crea 1.txt en prueba» "
            "o «crea 1.txt ahí» (en la última carpeta que se ha nombrado). Con valores en el nombre: "
            "«crea el archivo {n}.txt»."
        ),
        ejemplos=[
            ("crea el archivo notas.txt", "pathlib.Path('notas.txt').touch()"),
            ("crea index.html", "pathlib.Path('index.html').touch()"),
            ("crea 1.txt", "pathlib.Path('1.txt').touch()"),
            ("crea 1.txt, 2.txt y 3.txt", "pathlib.Path('1.txt').touch()\npathlib.Path('2.txt').touch()\npathlib.Path('3.txt').touch()"),
            ("crea 1.txt en la carpeta prueba", "pathlib.Path(os.path.join('prueba', '1.txt')).touch()"),
            ("crea la carpeta prueba, crea 1.txt ahí", "os.makedirs('prueba', exist_ok=True)\npathlib.Path(os.path.join('prueba', '1.txt')).touch()"),
        ],
    ),
    Entrada(
        python="open(r).write(open(r).read().replace(a, b))",
        formas=[
            "(reemplaza|reemplazar|sustituye|sustituir|cambia|cambiar) [<texto_letra>] {a:valor} por [<texto_letra>] {b:valor} en " + _ARCHIVO + " {r:texto}",
            "(reemplaza|reemplazar|sustituye|sustituir|cambia|cambiar) en " + _ARCHIVO + " {r:texto} [<texto_letra>] {a:valor} por [<texto_letra>] {b:valor}",
        ],
        codigo=_reemplazar_en_archivo,
        clase="sentencia",
        texto_en=("a", "b"),
        descripcion="Cambia, dentro de un archivo, un trozo de texto por otro (todas las veces que salga)",
        ejemplos=[
            ("reemplaza hola por adiós en saludo.txt", "_es.reemplazar_en_archivo('saludo.txt', 'hola', 'adiós')"),
            ("cambia 'rojo' por 'azul' en el archivo colores.txt", "_es.reemplazar_en_archivo('colores.txt', 'rojo', 'azul')"),
        ],
    ),
    Entrada(
        python="open(r, 'w').close()",
        formas=[
            "(vacia|vaciar|limpia|limpiar|borra todo lo de|borra el contenido de|borra todo lo que hay en) [el] <archivos_fichero> {r:texto}",
            "(vacia|vaciar|borra el contenido de|borra todo lo que hay en) {r:texto}",
        ],
        codigo=_ruta_y_plantilla("pathlib.Path({r}).write_text('')", clase="sentencia"),
        clase="sentencia",
        importa=("pathlib",),
        descripcion="Deja un archivo vacío (borra lo que tenía, pero no el archivo)",
        ejemplos=[("vacía el archivo notas.txt", "pathlib.Path('notas.txt').write_text('')")],
    ),
    Entrada(
        python="os.remove(r)",
        formas=[
            "(borra|elimina|suprime|quita) [el] <archivos_fichero> {r:texto}",
            "(borra|elimina|suprime|quita) [los] (archivos|ficheros|documentos) {r:texto}",
            "(borra|elimina|suprime) {r:texto} . {r_ext:texto}",
            "(borra|elimina|suprime) {r:texto}",
        ],
        codigo=_ruta_y_plantilla("os.remove({r})", clase="sentencia"),
        clase="sentencia",
        importa=("os",),
        descripcion="Borra un archivo",
        ejemplos=[
            ("borra el archivo viejo.txt", "os.remove('viejo.txt')"),
            ("borra viejo.txt", "os.remove('viejo.txt')"),
            ("borra salida.txt", "os.remove('salida.txt')"),
            ("borra los archivos a.txt y b.txt", "os.remove('a.txt')\nos.remove('b.txt')"),
        ],
    ),
    Entrada(
        python="shutil.copy(a, b)",
        formas=[
            "(copia|copiar) " + _ARCHIVO + " {r:texto} (a|en|como|hacia|dentro de) [la] [<archivos_carpeta>] {d:texto}",
            "(duplica|duplicar) [el] <archivos_fichero> {r:texto} (a|en|como) {d:texto}",
            "(haz|hacer|crea) [una] copia de " + _ARCHIVO + " {r:texto} (en|como|llamada|con el nombre|a) [la] [<archivos_carpeta>] {d:texto}",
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
            "(copia|copiar|duplica|duplicar) [la] <archivos_carpeta> {r:texto} (a|en|como|dentro de) [la] [<archivos_carpeta>] {d:texto}",
            "(haz|hacer|crea) [una] copia de [la] <archivos_carpeta> {r:texto} (en|como|llamada|con el nombre|a) {d:texto}",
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
            "(mueve|mover|traslada|trasladar|lleva|llevar) [el|la] [<archivos_fichero>|<archivos_carpeta>] {r:texto} (a|hacia|dentro de|en) [la] [<archivos_carpeta>] {d:texto}",
            "(renombra|renombrar|cambia el nombre de|cambiale el nombre a|cambiar el nombre de|ponle otro nombre a) [el|la] [<archivos_fichero>|<archivos_carpeta>] {r:texto} (a|como|por|en) {d:texto}",
        ],
        codigo=_ruta_y_plantilla("shutil.move({r}, {d})", clase="sentencia"),
        clase="sentencia",
        importa=("shutil",),
        descripcion="Mueve un archivo o una carpeta a otro sitio, o le cambia el nombre",
        ejemplos=[
            ("renombra notas.txt a viejo.txt", "shutil.move('notas.txt', 'viejo.txt')"),
            ("mueve notas.txt a la carpeta fotos", "shutil.move('notas.txt', 'fotos')"),
            ("cambia el nombre de salida.txt a copia.txt", "shutil.move('salida.txt', 'copia.txt')"),
        ],
    ),
    # --- Partes de una ruta -----------------------------------------------------
    Entrada(
        python="os.path.splitext(r)[1]",
        formas=con_extension(["(extension|terminacion) de " + _ARCHIVO + " {r}"]),
        codigo=_ruta_y_plantilla("os.path.splitext({r})[1]", "str", explicita=True),
        tipo="str",
        importa=("os",),
        descripcion="La extensión de un nombre de archivo, con el punto («.txt»)",
        ejemplos=[
            ("muestra la extensión de ruta", "print(os.path.splitext(ruta)[1])"),
            ("x vale la extensión de salida.txt", "x = os.path.splitext('salida.txt')[1]"),
        ],
    ),
    Entrada(
        python="os.path.basename(r)",
        formas=con_extension(
            [
                "(nombre) [de archivo|del archivo|del fichero] de {r:texto} sin [la] (carpeta|carpetas|ruta|directorio)",
                "{r} sin [la] (carpeta|carpetas|ruta|directorio)",
                "(nombre de archivo|nombre del archivo|nombre del fichero) (de|en) {r}",
            ]
        ),
        codigo=_ruta_y_plantilla("os.path.basename({r})", "str", explicita=True),
        tipo="str",
        importa=("os",),
        descripcion="El nombre del archivo sin las carpetas de delante",
        ejemplos=[("muestra el nombre de ruta sin la carpeta", "print(os.path.basename(ruta))")],
    ),
    Entrada(
        python="os.path.splitext(os.path.basename(r))[0]",
        formas=["(nombre) [de archivo|del archivo|del fichero] de {r:texto} sin [la] extension"],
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
        formas=con_extension(["(carpeta|directorio) (de|donde esta|en la que esta) " + _ARCHIVO + " {r}"]),
        codigo=_ruta_y_plantilla("os.path.dirname({r})", "str", explicita=False),
        tipo="str",
        importa=("os",),
        descripcion="La carpeta en la que está un archivo («fotos/gato.png» → «fotos»)",
        ejemplos=[("muestra la carpeta de ruta", "print(os.path.dirname(ruta))")],
    ),
    Entrada(
        python="os.path.join(a, b)",
        formas=["(ruta|camino) (de|uniendo|juntando|formada por|con) {partes:lista}", "(une|junta) [las] rutas {partes:lista}"],
        codigo=_unir_ruta,
        tipo="str",
        importa=("os",),
        descripcion="Une carpetas y un nombre de archivo en una ruta («fotos» y «a.png» → «fotos/a.png»)",
        ejemplos=[("muestra la ruta de fotos y a.png", "print(os.path.join('fotos', 'a.png'))")],
    ),
    Entrada(
        python="os.path.abspath(r)",
        formas=con_extension(
            [
                "(ruta completa|ruta absoluta|camino completo) de [el|la] [<archivos_fichero>|<archivos_carpeta>] {r}",
            ]
        ),
        codigo=_ruta_y_plantilla("os.path.abspath({r})", "str", explicita=True),
        tipo="str",
        importa=("os",),
        descripcion="La ruta completa de un archivo, desde la raíz del disco",
        ejemplos=[("muestra la ruta completa de notas.txt", "print(os.path.abspath('notas.txt'))")],
    ),
]
