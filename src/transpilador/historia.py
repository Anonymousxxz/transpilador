"""Historias: varias órdenes seguidas en una sola línea, como quien cuenta algo.

«crea la carpeta web, entra en ella y crea index.html» son tres pasos. Este
módulo corta la línea en pasos, entiende los pronombres («entra en ella» →
«entra en web», «ábrelo» → «abre index.html») y los objetos que se
sobreentienden («crea la carpeta web y entra»), y devuelve la frase de cada
paso. La consola los hace uno detrás de otro y se para en cuanto uno falla.

Se corta por comas, puntos, «;» y palabras de enlace («y», «luego»,
«después», «entonces»...), pero solo si lo que viene detrás empieza por un
verbo y TODOS los trozos son frases que el transpilador entiende. Si no, la
línea es una sola orden, como siempre: «crea las carpetas fotos, música y
vídeos» sigue siendo una orden, y lo que va entre comillas no se corta nunca.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, replace
from typing import Dict, Iterator, List, Optional, Sequence, Set, Tuple

from . import motor
from .motor import Regla
from .normalizar import infinitivos, normalizar, preparar

__all__ = ["Paso", "partir", "verbos"]

#: Más pasos que esto en una línea no se tratan como historia.
MAX_PASOS = 20

_ENLACES = [
    "y luego", "y despues", "y entonces", "y ademas", "y tambien", "y por ultimo", "y al final",
    "y finalmente", "y a continuacion", "despues de eso", "despues de esto", "tras eso", "a continuacion",
    "por ultimo", "al final", "finalmente", "mas tarde", "luego", "despues", "entonces", "ademas",
    "tambien", "primero", "y", "e",
]
_ALT_ENLACES = "|".join(re.escape(e) for e in sorted(_ENLACES, key=len, reverse=True))
#: Dónde se puede cortar: «,», «;», un punto de final de frase o una palabra de enlace.
_CORTE = re.compile(r"\s*[,;]\s*|(?<=\w)\.(?:\s+|$)|\s+(?:%s)\s+" % _ALT_ENLACES)
_ENLACE_INICIO = re.compile(r"(?:(?:%s)\s+)+" % _ALT_ENLACES)
_COMILLAS = re.compile(r'"[^"]*"|\'[^\']*\'|«[^»]*»|“[^”]*”|‘[^’]*’')
_PRIMERA = re.compile(r"[a-z0-9ñ_][\w.\-]*")

# Lo que no cuenta como verbo aunque empiece una frase de ejemplo.
_NO_VERBOS = {
    "a", "al", "con", "de", "del", "desde", "en", "por", "para", "no", "mi", "mis", "tu", "el", "la",
    "los", "las", "un", "una", "y", "o", "calendario", "estado", "historial", "informacion", "ruta",
    "tamano", "tipo", "uso", "version", "lista",
}
_LUGARES = ("ahi dentro", "alli dentro", "aqui dentro", "ahi", "alli", "alla", "dentro", "adentro")
_RE_LUGAR = re.compile(r"(?<!\w)(?:%s)(?!\w)" % "|".join(re.escape(l) for l in _LUGARES))
_PREPOSICIONES = r"(?:dentro de|en|a|al|de|desde|hacia|para|con|sobre)"
_RE_PRONOMBRE = re.compile(
    r"(?<!\w)(%s)\s+(ellas|ella|ellos|el|esas|esa|esos|ese|eso)(?=\s*$|\s+(?:y|e|a|en|de|con|para|hacia)(?!\w))"
    % _PREPOSICIONES
)
_RE_CLITICO = re.compile(r"(\w+?)(los|las|lo|la|les|le)$")
_FEMENINOS = {"ella", "ellas", "esa", "esas"}
_PLURALES = {"ellas", "ellos", "esas", "esos"}

#: Claves de los huecos que nombran archivos o carpetas, de la más reciente a la menos.
_CLAVES = (
    "carpeta_destino", "destino", "carpeta", "carpetas", "ruta", "archivo", "archivos",
    "nombres", "nombre", "cosas", "origenes", "origen",
)
_SALEN = {"navegacion.subir", "navegacion.subir_niveles", "navegacion.anterior", "navegacion.inicio"}


@dataclass
class Paso:
    """Un paso de la historia.

    :param original: el trozo tal como se escribió («entra en ella»).
    :param frase: la frase que se traduce, con los pronombres resueltos
        («entra en web»).
    :param regla: id de la regla que la entiende.
    """

    original: str
    frase: str
    regla: str = ""


@dataclass(frozen=True)
class _Memoria:
    """De qué se está hablando: lo último que se ha nombrado."""

    carpeta: str = ""
    archivo: str = ""
    cosas: Tuple[str, ...] = ()
    dentro: bool = False  # True si ya estamos dentro de ``carpeta``

    def objeto(self, femenino: Optional[bool] = None, plural: bool = False) -> str:
        if plural and len(self.cosas) > 1:
            return " ".join(_citar(c) for c in self.cosas)
        orden = [self.carpeta, self.archivo] if femenino else [self.archivo, self.carpeta]
        if femenino is None:
            orden = [self.cosas[-1] if self.cosas else ""] + orden
        return next((_citar(o) for o in orden if o), "")


# ---------------------------------------------------------------------------
# Verbos
# ---------------------------------------------------------------------------

_CACHE_VERBOS: Dict[int, Set[str]] = {}


def verbos(reglas: Sequence[Regla]) -> Set[str]:
    """Palabras que pueden empezar un paso: las primeras de los ejemplos y las de las macros de verbos."""
    clave = id(reglas)
    if clave in _CACHE_VERBOS:
        return _CACHE_VERBOS[clave]
    resultado: Set[str] = set()
    for regla in reglas:
        for frase, _ in regla.ejemplos:
            palabras = preparar(frase).normalizado.split()
            if palabras and palabras[0] not in _NO_VERBOS:
                resultado.add(palabras[0])
    for palabras in motor.MACROS.values():
        sueltas = [p for p in palabras if " " not in p]
        if any(re.fullmatch(r"[a-z]{3,}(ar|er|ir)", p) for p in sueltas):
            resultado.update(p for p in sueltas if p not in _NO_VERBOS)
    resultado.update({"nueva", "nuevo", "dentro", "adentro"})
    _CACHE_VERBOS[clave] = resultado
    return resultado


def _es_verbo(palabra: str, conocidos: Set[str]) -> bool:
    if palabra in conocidos or _forma_conocida(palabra, conocidos):
        return True
    m = _RE_CLITICO.fullmatch(palabra)  # «ábrelo», «cópiala», «dale»
    return bool(m and m.group(1) in conocidos)


#: Pronombres que van delante del verbo: «lo abro», «la borro».
_PROCLITICOS = {"lo", "la", "los", "las", "le", "les"}


def _forma_conocida(palabra: str, conocidos: Set[str]) -> Optional[str]:
    """«entro» → «entrar» (o «entra»): la forma de orden de un verbo en primera persona."""
    for forma in infinitivos(palabra):
        if forma in conocidos:
            return forma
    return None


def _a_orden(trozo: str, conocidos: Set[str]) -> str:
    """Lo contado en primera persona, como orden: «entro en web» → «entrar en web»,
    «lo abro» → «abrirlo», «voy a crear index.html» → «crear index.html»."""
    palabras = trozo.split()
    claves = [normalizar(p) for p in palabras]
    cambiado = False
    if len(claves) > 2 and claves[0] in ("voy", "vamos") and claves[1] in ("a", "al") and _es_verbo(claves[2], conocidos):
        palabras, claves, cambiado = palabras[2:], claves[2:], True
    if len(claves) > 1 and claves[0] in _PROCLITICOS:
        verbo = claves[1] if claves[1] in conocidos else _forma_conocida(claves[1], conocidos)
        if verbo:
            return " ".join([verbo + claves[0]] + palabras[2:])
    if claves and claves[0] not in conocidos:
        forma = _forma_conocida(claves[0], conocidos)
        if forma:
            return " ".join([forma] + palabras[1:])
    return " ".join(palabras) if cambiado else trozo


# ---------------------------------------------------------------------------
# Cortar
# ---------------------------------------------------------------------------


def _enmascarar(texto: str) -> str:
    """El texto con lo que va entre comillas tapado (misma longitud): ahí no se corta."""
    return _COMILLAS.sub(lambda m: "x" * len(m.group(0)), texto)


def _trozos(texto: str, conocidos: Set[str]) -> List[Tuple[int, int]]:
    """Posiciones (inicio, fin) de cada trozo. Solo se corta delante de un verbo."""
    normalizado = normalizar(_enmascarar(texto))
    trozos: List[Tuple[int, int]] = []
    inicio = 0
    for m in _CORTE.finditer(normalizado):
        resto = normalizado[m.end():]
        enlace = _ENLACE_INICIO.match(resto)
        if enlace:
            resto = resto[enlace.end():]
        primera = _PRIMERA.match(resto)
        palabra = primera.group(0).rstrip(".-") if primera else ""
        if palabra in _PROCLITICOS:  # «... y lo abro»
            segunda = _PRIMERA.match(resto[primera.end():].lstrip())
            palabra = segunda.group(0) if segunda else ""
        if not palabra or not (_es_verbo(palabra, conocidos) or palabra in _LUGARES):
            continue
        trozos.append((inicio, m.start()))
        inicio = m.end()
    trozos.append((inicio, len(texto)))
    return [(a, b) for a, b in trozos if texto[a:b].strip()]


def _limpiar(trozo: str) -> str:
    """Quita las palabras de enlace del principio («y luego ...») y los espacios."""
    trozo = trozo.strip()
    m = _ENLACE_INICIO.match(normalizar(trozo))
    if m:
        trozo = trozo[m.end():]
    trozo = trozo.strip(" ,;")
    if len(trozo) >= 2 and trozo.endswith(".") and trozo[-2].isalnum():
        trozo = trozo[:-1]  # punto final de frase (pero no el de «..»)
    return trozo


# ---------------------------------------------------------------------------
# Pronombres y objetos que se sobreentienden
# ---------------------------------------------------------------------------


def _citar(nombre: str) -> str:
    return '"%s"' % nombre if re.search(r"\s", nombre) else nombre


def _empalmar(texto: str, cambios: List[Tuple[int, int, str]]) -> str:
    for inicio, fin, nuevo in sorted(cambios, reverse=True):
        texto = texto[:inicio] + nuevo + texto[fin:]
    return " ".join(texto.split())


def _con_pronombres(texto: str, memoria: _Memoria, entrar: Set[str]) -> str:
    """«entra en ella» → «entra en web»; «crea index.html ahí» → «... en web»."""
    normalizado = normalizar(_enmascarar(texto))
    cambios: List[Tuple[int, int, str]] = []
    for m in _RE_PRONOMBRE.finditer(normalizado):
        pronombre = m.group(2)
        objeto = memoria.objeto(pronombre in _FEMENINOS, pronombre in _PLURALES)
        if objeto:
            cambios.append((m.start(2), m.end(2), objeto))
    primera = normalizado.split()[0] if normalizado.split() else ""
    lugar = ""
    for m in _RE_LUGAR.finditer(normalizado):
        antes = normalizado[: m.start()].split()
        if antes and re.fullmatch(_PREPOSICIONES, antes[-1]):
            continue  # «desde ahí», «hasta allí»: se deja como está
        if memoria.dentro and primera not in entrar:
            cambios.append((m.start(), m.end(), ""))  # ya estamos dentro: «ahí» es aquí
        elif memoria.carpeta:
            # «ahí crea index.html», «crea dentro index.html» → «crea index.html en web»
            cambios.append((m.start(), m.end(), ""))
            lugar = "en " + _citar(memoria.carpeta)
    if not cambios:
        return texto
    return " ".join((_empalmar(texto, cambios) + " " + lugar).split())


def _con_clitico(texto: str, memoria: _Memoria, conocidos: Set[str]) -> Optional[str]:
    """«ábrelo» → «abre index.html»; «dale permisos de ejecución» → «... a script.sh»."""
    palabras = texto.split(None, 1)
    if not palabras:
        return None
    m = _RE_CLITICO.fullmatch(normalizar(palabras[0]))
    if not m or m.group(1) not in conocidos:
        return None
    verbo, clitico = m.groups()
    resto = palabras[1] if len(palabras) > 1 else ""
    if clitico in ("le", "les"):
        objeto = memoria.objeto(None, clitico == "les")
        return "%s %s a %s" % (palabras[0], resto, objeto) if objeto else None
    objeto = memoria.objeto(clitico in ("la", "las"), clitico in ("los", "las"))
    return " ".join(p for p in (verbo, objeto, resto) if p) if objeto else None


def _con_objeto(texto: str, memoria: _Memoria, entrar: Set[str]) -> Iterator[str]:
    """«entra» → «entra en web»; «ejecuta» → «ejecuta hola.py»; «cuenta las líneas» → «... de notas.txt»."""
    primera = normalizar(texto).split()[0] if texto.split() else ""
    if primera in entrar:
        if memoria.carpeta and not memoria.dentro:
            yield "%s en %s" % (texto, _citar(memoria.carpeta))
        return
    vistos: List[str] = []
    for objeto in (memoria.objeto(None), memoria.archivo, memoria.carpeta):
        objeto = _citar(objeto) if objeto and not objeto.startswith('"') else objeto
        if objeto and objeto not in vistos:
            vistos.append(objeto)
            yield "%s %s" % (texto, objeto)
            yield "%s de %s" % (texto, objeto)
            yield "%s en %s" % (texto, objeto)


_SOLO_DENTRO = {"dentro", "adentro", "ahi dentro", "alli dentro", "pasa dentro", "entra dentro", "metete dentro"}


def _variantes(texto: str, memoria: _Memoria, conocidos: Set[str], entrar: Set[str]) -> Iterator[str]:
    if " ".join(normalizar(texto).split()) in _SOLO_DENTRO:
        if memoria.carpeta and not memoria.dentro:
            yield "entra en " + _citar(memoria.carpeta)
        return
    con_pronombres = _con_pronombres(texto, memoria, entrar)
    if con_pronombres != texto:
        yield con_pronombres
    yield texto
    clitico = _con_clitico(texto, memoria, conocidos)
    if clitico:
        yield clitico
    yield from _con_objeto(con_pronombres, memoria, entrar)


# ---------------------------------------------------------------------------
# Recordar de qué se habla
# ---------------------------------------------------------------------------


def _tiene_extension(nombre: str) -> bool:
    return bool(re.search(r"\.\w{1,8}$", nombre)) and not nombre.endswith("/")


def _es_carpeta(regla: str, clave: str, nombre: str) -> bool:
    if clave in ("carpeta", "carpetas", "carpeta_destino") or nombre.endswith("/"):
        return True
    if clave in ("archivo", "archivos"):
        return False
    if "carpeta" in regla or (regla.startswith("navegacion.") and clave == "ruta"):
        return True
    if "archivo" in regla:
        return False
    return not _tiene_extension(nombre)


def _recordar(memoria: _Memoria, regla: str, valores: Dict[str, object]) -> _Memoria:
    if regla in _SALEN:
        if regla == "navegacion.subir" and memoria.dentro and memoria.carpeta:
            archivo = os.path.join(memoria.carpeta, memoria.archivo) if memoria.archivo else ""
            return replace(memoria, archivo=archivo, dentro=False)
        return _Memoria()
    destino = valores.get("destino") or valores.get("carpeta_destino")
    objetos: List[Tuple[str, str]] = []
    for clave in _CLAVES:
        valor = valores.get(clave)
        if valor is None or isinstance(valor, (bool, int)):
            continue
        nombres = [str(v) for v in valor] if isinstance(valor, list) else [str(valor)]
        if clave in ("origen", "origenes") and destino and ("renombrar" in regla or "mover" in regla):
            if "mover" in regla and not _tiene_extension(str(destino)):
                objetos += [("archivo", os.path.join(str(destino), os.path.basename(n))) for n in nombres]
            continue  # tras renombrar o mover, lo que queda es el destino
        for nombre in nombres:
            if nombre:
                objetos.append(("carpeta" if _es_carpeta(regla, clave, nombre) else "archivo", nombre))
    if not objetos:
        return memoria
    carpeta = next((n for t, n in objetos if t == "carpeta"), memoria.carpeta)
    archivo = next((n for t, n in objetos if t == "archivo"), memoria.archivo)
    entra = regla == "navegacion.entrar"
    return _Memoria(carpeta, archivo, tuple(n for _, n in objetos), entra or (memoria.dentro and not entra and carpeta == memoria.carpeta))


# ---------------------------------------------------------------------------
# Lo de fuera
# ---------------------------------------------------------------------------


def _resolver(texto: str, memoria: _Memoria, reglas: Sequence[Regla], conocidos: Set[str], entrar: Set[str]):
    for frase in _variantes(_a_orden(texto, conocidos), memoria, conocidos, entrar):
        encontrado = motor.buscar(frase, reglas)
        if encontrado is not None and encontrado[0].en_ayuda:
            return Paso(texto, frase, encontrado[0].id), encontrado[2]
    return None


def partir(texto: str, reglas: Sequence[Regla]) -> Optional[List[Paso]]:
    """Los pasos de una historia, o None si ``texto`` es una sola orden."""
    if len(texto) > 2000:
        return None
    conocidos = verbos(reglas)
    entrar = {p for p in motor.MACROS.get("entrar", ())} | {"entrar", "entra", "metete", "pasa"}
    trozos = _trozos(texto, conocidos)
    if not 2 <= len(trozos) <= MAX_PASOS:
        return None
    pasos: List[Paso] = []
    inicios: List[int] = []
    memorias = [_Memoria()]
    i = 0
    while i < len(trozos):
        inicio, fin = trozos[i]
        resuelto = _resolver(_limpiar(texto[inicio:fin]), memorias[-1], reglas, conocidos, entrar)
        if resuelto is None:
            # Este trozo no se entiende solo: a lo mejor no había que cortar ahí.
            if pasos:
                pasos.pop()
                memorias.pop()
                trozos[i] = (inicios.pop(), fin)
            elif i + 1 < len(trozos):
                trozos[i + 1] = (inicio, trozos[i + 1][1])
                i += 1
            else:
                return None
            continue
        paso, valores = resuelto
        pasos.append(paso)
        inicios.append(inicio)
        memorias.append(_recordar(memorias[-1], paso.regla, valores))
        i += 1
    return pasos if len(pasos) >= 2 else None
