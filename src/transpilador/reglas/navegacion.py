"""Reglas de la categoría «Moverse por las carpetas».

Aquí están también unas ayudas que usa :mod:`archivos`: entender carpetas
típicas como «descargas» o «escritorio» (``~/Descargas`` o ``~/Downloads``,
según cuál exista) y reconocer extensiones («.py», «de python»...).
"""

from __future__ import annotations

import os
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..citar import citar_bash, citar_ruta
from ..contexto import Contexto
from ..motor import Arg, ErrorTraduccion, Regla, definir_macros
from ..normalizar import normalizar

CATEGORIA = "navegacion"
TITULO = "Moverse por las carpetas"
DESCRIPCION = "Ver qué hay en una carpeta, entrar, salir y saber dónde estás."

definir_macros(
    {
        "navegacion_volver": [
            "volver", "vuelve", "vuelva", "vuelvete", "volverme", "regresar", "regresa",
            "regrese", "regresame", "regresarme", "retroceder", "retrocede", "retroceda",
        ],
        "navegacion_subir": ["subir", "sube", "suba", "subete", "subirme", "subeme"],
        "navegacion_ocultos": [
            "ocultos", "ocultas", "oculto", "oculta", "escondidos", "escondidas",
            "escondido", "escondida", "invisibles",
        ],
        "navegacion_incluso": [
            "incluso", "tambien", "incluidos", "incluidas", "incluyendo", "y", "con", "hasta",
            "y tambien",
        ],
        "navegacion_detalles": [
            "con detalles", "con detalle", "con mas detalles", "con todos los detalles",
            "detallados", "detalladas", "detallado", "detallada", "detalladamente",
            "en detalle", "con informacion", "con toda la informacion", "con todos los datos",
            "en formato largo", "en formato lista", "en lista larga", "en lista detallada",
        ],
        "navegacion_tamano": ["tamano", "tamanos", "peso", "pesos"],
        "navegacion_anterior": [
            "anterior", "de antes", "previa", "previo", "donde estaba", "en la que estaba",
            "en el que estaba", "de la que vengo", "de donde vengo",
        ],
        "navegacion_niveles": [
            "niveles", "nivel", "carpetas", "carpeta", "directorios", "directorio",
        ],
        "navegacion_ext": [
            "con extension", "de extension", "de tipo", "terminados en", "terminadas en",
            "acabados en", "acabadas en", "que terminen en", "que acaben en",
            "que terminan en", "que acaban en",
        ],
        "navegacion_recursivo": [
            "recursivamente", "de forma recursiva", "en arbol", "como arbol",
            "en forma de arbol", "con subcarpetas", "con las subcarpetas", "y subcarpetas",
            "incluidas las subcarpetas", "con lo de las subcarpetas",
            "tambien dentro de las subcarpetas", "dentro de las subcarpetas",
            "con todo lo que tienen dentro",
        ],
        "navegacion_solo": ["solo", "solamente", "unicamente", "nada mas"],
        "navegacion_carpetas": ["carpetas", "directorios", "subcarpetas", "subdirectorios"],
    }
)


# ---------------------------------------------------------------------------
# Ayudas compartidas (también las usa archivos.py)
# ---------------------------------------------------------------------------

# Carpetas típicas de la carpeta personal: lo que se dice → nombres posibles en
# el disco (primero el que se usa en Linux en español, luego en inglés).
_PERSONALES: Dict[str, Tuple[str, ...]] = {
    "descargas": ("Descargas", "Downloads"),
    "escritorio": ("Escritorio", "Desktop"),
    "documentos": ("Documentos", "Documents"),
    "imagenes": ("Imágenes", "Pictures"),
    "musica": ("Música", "Music"),
    "videos": ("Vídeos", "Videos", "Movies"),
    "plantillas": ("Plantillas", "Templates"),
    "publico": ("Público", "Public"),
}
_EN_INGLES = {
    "downloads": "descargas", "desktop": "escritorio", "documents": "documentos",
    "pictures": "imagenes", "music": "musica", "movies": "videos",
    "templates": "plantillas", "public": "publico",
}
# macOS guarda estas carpetas en inglés (el Finder solo traduce el nombre que enseña).
_MAC = {
    "descargas": "Downloads", "escritorio": "Desktop", "documentos": "Documents",
    "imagenes": "Pictures", "musica": "Music", "videos": "Movies", "publico": "Public",
}
# En Termux (Android) están en ~/storage después de ejecutar termux-setup-storage.
_TERMUX = {
    "descargas": "storage/downloads", "imagenes": "storage/pictures",
    "musica": "storage/music", "videos": "storage/movies",
    "documentos": "storage/shared/Documents",
}
# Formas de llamar a la carpeta personal.
_CASA = frozenset(["casa", "home", "personal"])

# Tipos de archivo dichos con palabras → extensión.
_TIPOS = {
    "texto": "txt", "python": "py", "javascript": "js", "markdown": "md",
    "bash": "sh", "shell": "sh", "html": "html", "pdf": "pdf", "json": "json",
    "csv": "csv",
}
# Extensiones que se aceptan aunque se escriban sin el punto ("archivos txt").
_EXTENSIONES_CONOCIDAS = frozenset(
    """txt md py sh js ts html htm css json csv xml yml yaml log tmp bak old c h cpp hpp
    java go rs rb php pl lua sql ini cfg conf toml jpg jpeg png gif svg webp bmp ico
    pdf doc docx odt xls xlsx ods ppt pptx mp3 wav ogg flac mp4 mkv avi mov webm zip tar
    gz tgz bz2 xz 7z rar iso deb rpm apk exe""".split()
)


def ruta_absoluta(ruta: Any, ctx: Contexto) -> str:
    """Ruta absoluta de ``ruta`` vista desde la carpeta actual del contexto."""
    texto = str(ruta)
    if texto == "~":
        texto = ctx.home
    elif texto.startswith("~/"):
        texto = os.path.join(ctx.home, texto[2:])
    elif texto.startswith("~"):
        texto = os.path.expanduser(texto)
    if "$" in texto and not getattr(ruta, "citado", False):
        texto = os.path.expandvars(texto)
    if not os.path.isabs(texto):
        texto = os.path.join(ctx.cwd, texto)
    return os.path.normpath(texto)


def existe(ruta: Any, ctx: Contexto) -> bool:
    """True si ``ruta`` existe (archivo, carpeta o enlace) desde la carpeta actual."""
    try:
        return os.path.lexists(ruta_absoluta(ruta, ctx))
    except (OSError, ValueError):
        return False


def es_carpeta(ruta: Any, ctx: Contexto) -> bool:
    try:
        return os.path.isdir(ruta_absoluta(ruta, ctx))
    except (OSError, ValueError):
        return False


def carpeta_personal(nombre: Any, ctx: Contexto) -> Optional[str]:
    """«descargas» → ``"~/Descargas"`` (o ``~/Downloads`` si es la que existe).

    Devuelve None si no es una de las carpetas típicas. Si no existe ninguna
    de las posibles, se usa la habitual del sistema (en Linux, la española).
    """
    clave = normalizar(str(nombre)).strip().strip("/")
    clave = _EN_INGLES.get(clave, clave)
    if clave not in _PERSONALES:
        return None
    candidatos: List[str] = []
    if ctx.sistema == "termux" and clave in _TERMUX:
        candidatos.append(_TERMUX[clave])
    if ctx.sistema == "mac" and clave in _MAC:
        candidatos.append(_MAC[clave])
    candidatos.extend(n for n in _PERSONALES[clave] if n not in candidatos)
    for candidato in candidatos:
        if os.path.isdir(os.path.join(ctx.home, candidato)):
            return "~/" + candidato
    return "~/" + candidatos[0]


def resolver_carpeta(ruta: Any, ctx: Contexto) -> Any:
    """Entiende carpetas típicas aunque no estés en tu carpeta personal.

    Si ``ruta`` existe desde aquí, se deja tal cual. Si no, y empieza por una
    carpeta típica («descargas», «Escritorio/fotos», «casa»...), se busca en tu
    carpeta personal. En cualquier otro caso se devuelve sin cambios.
    """
    texto = str(ruta)
    if not texto or texto.startswith(("/", "~", ".", "$", "-")) or existe(ruta, ctx):
        return ruta
    primera, _, resto = texto.partition("/")
    clave = normalizar(primera)
    if clave in _CASA:
        nuevo = "~" + ("/" + resto if resto else "")
    else:
        personal = carpeta_personal(primera, ctx)
        if personal is None:
            return ruta
        nuevo = personal + ("/" + resto if resto else "")
    return Arg(nuevo.rstrip("/") or "/", citado=getattr(ruta, "citado", False))


def corregir_nombre(ruta: Any, ctx: Contexto) -> Any:
    """«proyectos» → «Proyectos» si eso es lo que hay de verdad (sin dudas: una sola coincidencia).

    Solo corrige mayúsculas y tildes del último trozo de la ruta, y nunca lo
    que va entre comillas. Si no hay nada parecido, se devuelve sin cambios.
    """
    texto = str(ruta)
    if getattr(ruta, "citado", False) or not texto or any(c in texto for c in "*?[$~") or existe(ruta, ctx):
        return ruta
    padre, nombre = os.path.split(texto.rstrip("/"))
    if nombre in ("", ".", ".."):
        return ruta
    try:
        entradas = os.listdir(ruta_absoluta(padre or ".", ctx))
    except OSError:
        return ruta
    objetivo = normalizar(nombre)
    iguales = [e for e in entradas if normalizar(e) == objetivo]
    if len(iguales) != 1:
        return ruta
    return Arg(os.path.join(padre, iguales[0]) if padre else iguales[0])


def citar_ruta_usuario(valor: Any) -> str:
    """Como :func:`citar_ruta`, pero deja ``~/`` sin comillas para que bash lo expanda."""
    texto = str(valor)
    if getattr(valor, "citado", False) and (texto == "~" or texto.startswith("~/")):
        resto = texto[2:]
        return "~/" + citar_bash(Arg(resto, citado=True)) if resto else "~"
    return citar_ruta(valor)


def sin_barra_final(valor: Any) -> Any:
    """«fotos/» → «fotos» (para poder añadir «/*» detrás sin que quede «//»)."""
    texto = str(valor)
    if len(texto) > 1 and texto.endswith("/"):
        return Arg(texto.rstrip("/") or "/", citado=getattr(valor, "citado", False))
    return valor


def es_extension_conocida(texto: str) -> bool:
    """«py» o «.py» → True; «gitignore» o «.bashrc» → False."""
    return normalizar(texto.lstrip(".")) in _EXTENSIONES_CONOCIDAS


def extension_buscada(valor: Any) -> Optional[str]:
    """«.py», «*.py», «py» o «python» → ``"py"``. None si no parece una extensión."""
    texto = str(valor).strip()
    clave = normalizar(texto)
    if clave in _TIPOS:
        return _TIPOS[clave]
    if texto.startswith("*."):
        texto = texto[1:]
    if re.fullmatch(r"\.[A-Za-z0-9]{1,10}", texto):
        return texto[1:]
    if re.fullmatch(r"[A-Za-z0-9]{1,5}", texto) and clave in _EXTENSIONES_CONOCIDAS:
        return texto
    return None


def _ruta_citada(v: Dict[str, Any], ctx: Contexto, clave: str = "ruta") -> Optional[str]:
    ruta = v.get(clave)
    if ruta is None:
        return None
    return citar_ruta_usuario(sin_barra_final(resolver_carpeta(corregir_nombre(ruta, ctx), ctx)))


# ---------------------------------------------------------------------------
# Comandos
# ---------------------------------------------------------------------------


def _ls(opciones: str = "") -> Callable[[Dict[str, Any], Contexto], str]:
    """``ls`` con opciones, y la carpeta si se ha dicho cuál."""

    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        partes = ["ls"]
        if opciones:
            partes.append(opciones)
        ruta = _ruta_citada(v, ctx)
        if ruta is not None:
            partes.append(ruta)
        return " ".join(partes)

    return generar


def es_archivo(ruta: Any, ctx: Contexto) -> bool:
    """True si ``ruta`` es un archivo, o no existe pero lo parece (notas.txt)."""
    if existe(ruta, ctx):
        return not es_carpeta(ruta, ctx)
    raiz, ext = os.path.splitext(os.path.basename(str(ruta)))
    return bool(raiz) and ext[1:].lower() in _EXTENSIONES_CONOCIDAS


def _ver_archivo(ruta: Any, ctx: Contexto) -> str:
    """«qué hay en notas.txt»: lo que hay dentro de un archivo es lo que pone."""
    from .archivos import ver_archivo  # aquí dentro porque archivos importa este módulo

    return ver_archivo(ruta, ctx)


def _ls_en(v: Dict[str, Any], ctx: Contexto) -> str:
    ruta = corregir_nombre(v["ruta"], ctx)
    if not existe(ruta, ctx):
        # "ver los archivos de python": no es una carpeta, es un tipo de archivo.
        ext = _TIPOS.get(normalizar(str(ruta)))
        if ext:
            return "ls *." + ext
    if es_archivo(ruta, ctx):
        return _ver_archivo(ruta, ctx)
    return "ls " + str(_ruta_citada({"ruta": ruta}, ctx))


def _ls_carpetas(v: Dict[str, Any], ctx: Contexto) -> str:
    ruta = _ruta_citada(v, ctx)
    return "ls -d %s/*/" % ruta if ruta is not None else "ls -d */"


def _ls_extension(v: Dict[str, Any], ctx: Contexto) -> str:
    ext = extension_buscada(v["ext"])
    ruta = _ruta_citada(v, ctx)
    if ext is None:
        # "ver archivos Descargas": no es una extensión, así que será una carpeta.
        destino = corregir_nombre(v["ext"], ctx)
        if ruta is None and es_archivo(destino, ctx):
            return _ver_archivo(destino, ctx)  # "ver las notas.txt"
        if ruta is None and (existe(destino, ctx) or carpeta_personal(destino, ctx)):
            return "ls " + citar_ruta_usuario(sin_barra_final(resolver_carpeta(destino, ctx)))
        raise ErrorTraduccion(
            "No sé qué es «%s». Para ver los archivos de un tipo, di su extensión: ver archivos .txt" % destino
        )
    if ruta is not None:
        return "ls %s/*.%s" % (ruta, ext)
    return "ls *." + ext


def _contar(v: Dict[str, Any], ctx: Contexto) -> str:
    ruta = _ruta_citada(v, ctx)
    return "ls %s | wc -l" % ruta if ruta is not None else "ls | wc -l"


_INTERPRETES = frozenset(["python", "python3", "py"])


def _entrar(v: Dict[str, Any], ctx: Contexto) -> str:
    ruta = corregir_nombre(v["ruta"], ctx)
    if normalizar(str(ruta)) in _INTERPRETES and not existe(ruta, ctx):
        raise ErrorTraduccion(
            "Para hablar en Python empieza la línea con python_ (python_imprime hola). "
            "Escribe solo python_ para entrar en el modo Python."
        )
    return "cd " + citar_ruta_usuario(resolver_carpeta(ruta, ctx))


def _subir_niveles(v: Dict[str, Any], ctx: Contexto) -> str:
    n = v["n"]
    if n < 1:
        raise ErrorTraduccion("Dime cuántas carpetas quieres subir, por ejemplo: subir dos niveles")
    if n > 20:
        raise ErrorTraduccion("Son demasiados niveles. Para ir al principio de todo: ir a la raíz")
    return "cd " + "/".join([".."] * n)


# Trozos de patrón que se repiten.
_EN_RUTA = "(de|en|dentro de) [<carpeta>] {ruta}"
_DE_TODO = "[<todo>] [<archivo>|carpeta|directorio]"

REGLAS: List[Regla] = [
    Regla(
        id="navegacion.listar",
        patrones=[
            "<ver> [<todo>] [lo que hay] (<archivo>|carpeta|directorio|contenido) [<aqui>]",
            "<ver> [<todo>] <archivo> y <carpeta> [<aqui>]",
            "<ver> [<todo>] [que|lo que] hay [<aqui>]",
            "<ver> <todo> [<aqui>]",
            "que (hay|tengo) [<aqui>]",
            "que <archivo> (hay|tengo) [<aqui>]",
            "(listar|lista|listame|listado)",
        ],
        comando="ls",
        descripcion="Muestra los archivos y carpetas de la carpeta en la que estás",
        ejemplos=[
            ("ver archivos", "ls"),
            ("muestra los archivos de esta carpeta", "ls"),
            ("qué hay aquí", "ls"),
            ("enséñame lo que hay", "ls"),
            ("listar", "ls"),
        ],
    ),
    Regla(
        id="navegacion.listar_en",
        patrones=[
            "<ver> [<todo>] [lo que hay] (<archivo>|carpeta|directorio) [que hay] " + _EN_RUTA,
            "<ver> [el] contenido (de|del|en) <carpeta> {ruta}",
            "<ver> (carpeta|directorio) {ruta}",
            "<ver> [lo] que hay (en|dentro de) [<carpeta>] {ruta}",
            "que hay (en|dentro de) [<carpeta>] {ruta}",
            "que <archivo> hay (en|dentro de) [<carpeta>] {ruta}",
            "(listar|lista|listame) [el] [contenido de] [<carpeta>] {ruta}",
        ],
        comando=_ls_en,
        descripcion="Muestra lo que hay dentro de otra carpeta, sin entrar en ella",
        ejemplos=[
            ("ver archivos de fotos", "ls fotos"),
            ("qué hay en la carpeta proyecto", "ls proyecto"),
            ("ver los archivos de Descargas", "ls ~/Descargas"),
            ('lista la carpeta "mis cosas"', "ls 'mis cosas'"),
        ],
    ),
    Regla(
        id="navegacion.ocultos",
        patrones=[
            "<ver> " + _DE_TODO + " [<navegacion_incluso>] <navegacion_ocultos> [<aqui>]",
            "<ver> " + _DE_TODO + " [<navegacion_incluso>] <navegacion_ocultos> " + _EN_RUTA,
            "<ver> [<todo>] [<archivo>|carpeta|directorio] " + _EN_RUTA + " [<navegacion_incluso>] <navegacion_ocultos>",
            "(que|cuales) [<archivo>] <navegacion_ocultos> hay [<aqui>]",
            "hay [<archivo>] <navegacion_ocultos> [<aqui>]",
        ],
        comando=_ls("-a"),
        descripcion="Lista todo, también lo oculto (los archivos y carpetas que empiezan por punto)",
        ejemplos=[
            ("ver archivos ocultos", "ls -a"),
            ("muestra todo incluso lo oculto", "ls -a"),
            ("qué archivos ocultos hay", "ls -a"),
            ("ver los ocultos de la carpeta proyecto", "ls -a proyecto"),
        ],
    ),
    Regla(
        id="navegacion.detalles",
        patrones=[
            "<ver> " + _DE_TODO + " <navegacion_detalles> [<aqui>]",
            "<ver> " + _DE_TODO + " <navegacion_detalles> " + _EN_RUTA,
            "<ver> [<todo>] [<archivo>|carpeta|directorio] " + _EN_RUTA + " <navegacion_detalles>",
            "<ver> detalles [de <todo> <archivo>|de <archivo>] [<aqui>]",
            "(lista|listado|listar) (detallada|detallado|larga|largo) [<aqui>]",
        ],
        comando=_ls("-l"),
        descripcion="Lista con detalles: permisos, dueño, tamaño y fecha de cada cosa",
        ejemplos=[
            ("ver archivos con detalles", "ls -l"),
            ("lista detallada", "ls -l"),
            ("ver los detalles de los archivos", "ls -l"),
            ("ver archivos de fotos con detalles", "ls -l fotos"),
        ],
    ),
    Regla(
        id="navegacion.todo_detalles",
        patrones=[
            "<ver> " + _DE_TODO + " [<navegacion_incluso>] <navegacion_ocultos> [y] <navegacion_detalles> [<aqui>]",
            "<ver> " + _DE_TODO + " <navegacion_detalles> [<navegacion_incluso>] <navegacion_ocultos> [<aqui>]",
            "<ver> " + _DE_TODO + " <navegacion_detalles> [<navegacion_incluso>] <navegacion_ocultos> " + _EN_RUTA,
            "(lista|listado) (detallada|detallado|larga|largo) [<navegacion_incluso>] <navegacion_ocultos>",
        ],
        comando=_ls("-la"),
        descripcion="Lista todo con detalles, también lo oculto",
        ejemplos=[
            ("ver archivos ocultos con detalles", "ls -la"),
            ("muestra todos los archivos con detalles incluso los ocultos", "ls -la"),
            ("lista detallada con ocultos", "ls -la"),
        ],
    ),
    Regla(
        id="navegacion.tamanos",
        patrones=[
            "<ver> " + _DE_TODO + " con <navegacion_tamano> [<aqui>]",
            "<ver> [<todo>] [<archivo>|carpeta|directorio] " + _EN_RUTA + " con <navegacion_tamano>",
            "<ver> <navegacion_tamano> (de|del) [<todo>|cada] <archivo> [<aqui>]",
            "<ver> <navegacion_tamano> (de|del) [<todo>|cada] <archivo> " + _EN_RUTA,
            "<ver> (tamanos|pesos) [<aqui>]",
            "cuanto (ocupan|pesan) [<todo>] <archivo> [<aqui>]",
            "<ver> " + _DE_TODO + " con (tamanos legibles|tamanos faciles de leer|tamanos en megas)",
        ],
        comando=_ls("-lh"),
        descripcion="Lista con detalles y con tamaños fáciles de leer, como 4,0K o 2,1M",
        ejemplos=[
            ("ver archivos con su tamaño", "ls -lh"),
            ("ver el tamaño de los archivos", "ls -lh"),
            ("cuánto ocupan los archivos", "ls -lh"),
            ("ver archivos de Descargas con su tamaño", "ls -lh ~/Descargas"),
        ],
    ),
    Regla(
        id="navegacion.ordenar_fecha",
        patrones=[
            "<ver> " + _DE_TODO + " [ordenados|ordenadas|ordenado] por (fecha|fechas|hora|antiguedad|fecha de modificacion) [<aqui>]",
            "(ordenar|ordena|ordene|ordename) " + _DE_TODO + " por (fecha|fechas|antiguedad|fecha de modificacion) [<aqui>]",
            "<ver> " + _DE_TODO + " (mas recientes|mas reciente|mas nuevos|recientes|ultimos|ultimos modificados) [primero] [<aqui>]",
            "<ver> (ultimos|mas recientes|mas nuevos) <archivo> [<aqui>]",
            "<ver> [<todo>] [<archivo>|carpeta|directorio] " + _EN_RUTA + " [ordenados|ordenadas] por (fecha|fechas)",
        ],
        comando=_ls("-lt"),
        descripcion="Lista con detalles, ordenado por fecha: lo más reciente primero",
        ejemplos=[
            ("ver archivos por fecha", "ls -lt"),
            ("ordenar los archivos por fecha", "ls -lt"),
            ("ver los archivos más recientes", "ls -lt"),
            ("ver archivos de Descargas por fecha", "ls -lt ~/Descargas"),
        ],
    ),
    Regla(
        id="navegacion.ordenar_tamano",
        patrones=[
            "<ver> " + _DE_TODO + " [ordenados|ordenadas|ordenado] por (tamano|peso|lo que ocupan) [<aqui>]",
            "(ordenar|ordena|ordene|ordename) " + _DE_TODO + " por (tamano|peso|lo que ocupan) [<aqui>]",
            "<ver> " + _DE_TODO + " [mas] (grandes|pesados|que mas ocupan|que mas pesan) [primero] [<aqui>]",
            "<ver> [<todo>] [<archivo>|carpeta|directorio] " + _EN_RUTA + " [ordenados|ordenadas] por (tamano|peso)",
        ],
        comando=_ls("-lhS"),
        descripcion="Lista por tamaño, lo más grande primero, con detalles y tamaños fáciles de leer",
        ejemplos=[
            ("ver archivos por tamaño", "ls -lhS"),
            ("ordenar los archivos por tamaño", "ls -lhS"),
            ("ver los archivos más grandes", "ls -lhS"),
            ("ver archivos de proyecto ordenados por tamaño", "ls -lhS proyecto"),
        ],
    ),
    Regla(
        id="navegacion.listar_carpetas",
        patrones=[
            "<ver> [<navegacion_solo>] [<todo>] <navegacion_carpetas> [<navegacion_solo>] [que hay] [<aqui>]",
            "<ver> [<navegacion_solo>] [<todo>] <navegacion_carpetas> [que hay] " + _EN_RUTA,
            "que <navegacion_carpetas> hay [<aqui>]",
            "que <navegacion_carpetas> hay (en|dentro de) [<carpeta>] {ruta}",
        ],
        comando=_ls_carpetas,
        descripcion="Lista solo las carpetas, sin enseñar lo que tienen dentro",
        ejemplos=[
            ("ver solo las carpetas", "ls -d */"),
            ("qué carpetas hay", "ls -d */"),
            ("ver las carpetas", "ls -d */"),
            ("ver las subcarpetas de proyecto", "ls -d proyecto/*/"),
        ],
    ),
    Regla(
        id="navegacion.listar_extension",
        patrones=[
            "<ver> [<todo>] (archivos|ficheros) [<navegacion_ext>] {ext} [<aqui>]",
            "<ver> [<todo>] (archivos|ficheros) [<navegacion_ext>] {ext} " + _EN_RUTA,
            "<ver> <todo> {ext} [<aqui>]",
            "<ver> (los|las) {ext} [<aqui>]",
            "que (archivos|ficheros) {ext} hay [<aqui>]",
        ],
        comando=_ls_extension,
        descripcion="Lista solo los archivos con esa extensión, por ejemplo los que acaban en .py",
        ejemplos=[
            ("ver archivos .py", "ls *.py"),
            ("ver todos los .txt", "ls *.txt"),
            ("ver los archivos de tipo python", "ls *.py"),
            ("muestra los archivos .jpg de fotos", "ls fotos/*.jpg"),
        ],
    ),
    Regla(
        id="navegacion.arbol",
        patrones=[
            "[<ver>] [el] (arbol|estructura) [de <carpeta>|de directorios|de <archivo>|de <archivo> y <carpeta>|completo|completa] [<aqui>]",
            "<ver> [el] (arbol|estructura) [de <carpeta>] (de|del) {ruta}",
            "<ver> " + _DE_TODO + " [lo que hay] <navegacion_recursivo> [<aqui>]",
            "<ver> [<todo>] [<archivo>|carpeta|directorio] " + _EN_RUTA + " <navegacion_recursivo>",
        ],
        comando=_ls("-R"),
        descripcion="Lista también lo que hay dentro de cada subcarpeta, hasta el último nivel",
        ejemplos=[
            ("ver el árbol de carpetas", "ls -R"),
            ("ver todo con subcarpetas", "ls -R"),
            ("ver archivos recursivamente", "ls -R"),
            ("ver la estructura de proyecto", "ls -R proyecto"),
        ],
    ),
    Regla(
        id="navegacion.contar",
        patrones=[
            "cuantos (<archivo>|elementos) hay [<aqui>]",
            "cuantos (<archivo>|elementos) hay (en|dentro de) [<carpeta>] {ruta}",
            "cuantas cosas hay [<aqui>]",
            "(contar|cuenta|cuente|cuentame) [<todo>] (<archivo>|elementos|cosas) [que hay] [<aqui>]",
            "(contar|cuenta|cuente|cuentame) [<todo>] (<archivo>|elementos|cosas) [que hay] (en|dentro de) [<carpeta>] {ruta}",
            "[<dime>] (numero|total|cantidad) de <archivo> [<aqui>]",
        ],
        comando=_contar,
        descripcion="Dice cuántos archivos y carpetas hay, sin contar los ocultos",
        ejemplos=[
            ("cuántos archivos hay", "ls | wc -l"),
            ("contar los archivos", "ls | wc -l"),
            ("cuántos archivos hay en fotos", "ls fotos | wc -l"),
        ],
    ),
    Regla(
        id="navegacion.donde_estoy",
        patrones=[
            "[<dime>|<ver>] donde (estoy|me encuentro|estamos|me hallo|ando)",
            "[<dime>|<ver>] en que (<carpeta>|sitio|lugar|ruta|parte) (estoy|me encuentro|estamos|ando)",
            "[<dime>|<ver>] (<carpeta>|ruta) (actual|en la que estoy|donde estoy|de trabajo)",
            "[<dime>|<ver>] ruta (de|del) <carpeta> (actual|en la que estoy|donde estoy)",
            "que (carpeta|directorio) es (esta|este)",
        ],
        comando="pwd",
        descripcion="Dice en qué carpeta estás, con su ruta completa",
        ejemplos=[
            ("dónde estoy", "pwd"),
            ("en qué carpeta estoy", "pwd"),
            ("dime la ruta actual", "pwd"),
        ],
    ),
    Regla(
        id="navegacion.entrar",
        patrones=[
            "<entrar> (en|a|dentro de|hacia) [<carpeta>] [de] {ruta}",
            "(entrar|entra|entre|entrame|acceder|accede|acceda) [<carpeta>] {ruta}",
            "(cambiar|cambia|cambie|cambiate) de <carpeta> (a|hacia) [<carpeta>] {ruta}",
            "<abrir> <carpeta> {ruta}",
        ],
        comando=_entrar,
        descripcion="Entra en una carpeta",
        ejemplos=[
            ("entrar en fotos", "cd fotos"),
            ("ve a la carpeta proyectos", "cd proyectos"),
            ('entrar en "mis cosas"', "cd 'mis cosas'"),
            ("ir a descargas", "cd ~/Descargas"),
            ("abrir la carpeta fotos", "cd fotos"),
        ],
    ),
    Regla(
        id="navegacion.subir",
        patrones=[
            "<navegacion_volver> [para|hacia|pa] (atras|arriba)",
            "(<navegacion_subir>|ir|ve|vete|vamos|irse|irme) [para|hacia] (atras|arriba)",
            "[para|hacia] (atras|arriba)",
            "(salir|sal|salte|salirse|salirme) de [<aqui>|<carpeta>]",
            "(<navegacion_volver>|<navegacion_subir>|<entrar>) a <carpeta> (padre|de arriba|superior|contenedora|de encima|que la contiene|de mas arriba)",
            "(<navegacion_subir>|<navegacion_volver>) [un|1|una] (nivel|carpeta|directorio) [atras|arriba]",
            "<navegacion_subir>",
            "<navegacion_volver>",
        ],
        comando="cd ..",
        descripcion="Sube a la carpeta de arriba, la que contiene a la actual",
        ejemplos=[
            ("volver atrás", "cd .."),
            ("salir de la carpeta", "cd .."),
            ("subir a la carpeta de arriba", "cd .."),
            ("sube un nivel", "cd .."),
        ],
    ),
    Regla(
        id="navegacion.subir_niveles",
        patrones=[
            "<navegacion_subir> {n:num} <navegacion_niveles> [atras|arriba|mas arriba]",
            "(<navegacion_volver>|ir|ve|vete) {n:num} <navegacion_niveles> [para|hacia] (atras|arriba)",
            "(<navegacion_volver>|<navegacion_subir>|ir|ve|vete) [para|hacia] (atras|arriba) {n:num} <navegacion_niveles>",
        ],
        comando=_subir_niveles,
        descripcion="Sube de golpe tantas carpetas hacia arriba como digas",
        ejemplos=[
            ("subir dos niveles", "cd ../.."),
            ("volver 3 carpetas atrás", "cd ../../.."),
            ("ir dos carpetas hacia arriba", "cd ../.."),
        ],
    ),
    Regla(
        id="navegacion.anterior",
        patrones=[
            "<navegacion_volver> [a] (<carpeta>|sitio|lugar) <navegacion_anterior>",
            "<navegacion_volver> (a donde|adonde|donde) estaba",
            "<entrar> a (<carpeta>|sitio|lugar) <navegacion_anterior>",
            "<carpeta> (anterior|de antes|previa)",
        ],
        comando="cd -",
        descripcion="Vuelve a la carpeta en la que estabas antes, como el botón de «atrás»",
        ejemplos=[
            ("volver a la carpeta anterior", "cd -"),
            ("volver donde estaba", "cd -"),
            ("ir a la carpeta de antes", "cd -"),
        ],
    ),
    Regla(
        id="navegacion.inicio",
        patrones=[
            "(<entrar>|<navegacion_volver>) (a|en|hacia) (casa|inicio|home|principio|<carpeta> personal|<carpeta> de inicio|<carpeta> de usuario|<carpeta> principal|<carpeta> home|<carpeta> de casa)",
        ],
        comando="cd ~",
        descripcion="Vuelve a tu carpeta personal, la de tu usuario",
        ejemplos=[
            ("ir a casa", "cd ~"),
            ("volver al inicio", "cd ~"),
            ("ve a mi carpeta personal", "cd ~"),
        ],
    ),
    Regla(
        id="navegacion.raiz",
        patrones=[
            "(<entrar>|<navegacion_volver>) (a|en|hacia) (raiz|<carpeta> raiz) [del sistema|de todo|del disco]",
        ],
        comando="cd /",
        descripcion="Va a la raíz, la carpeta que contiene todo el sistema",
        ejemplos=[
            ("ir a la raíz", "cd /"),
            ("ve al directorio raíz del sistema", "cd /"),
        ],
    ),
]
