"""Reglas de la categoría «Archivos y carpetas».

Crear, ver, editar, copiar, mover, renombrar, borrar y buscar. Lo que borra
o sobrescribe pide confirmación, y las frases raras («borrar todo», «borrar
la rama vieja», «tamaño del disco») dan un mensaje amable en vez de un ``rm``
o un comando sin sentido. Las ayudas para entender rutas («descargas»,
«Escritorio/fotos», «musica» → «Música») están en :mod:`navegacion`.
"""

from __future__ import annotations

import difflib
import os
import re
import shlex
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..contexto import Contexto
from ..motor import NUMEROS, Arg, ErrorTraduccion, Regla, definir_macros
from ..normalizar import normalizar
from .navegacion import (
    citar_ruta_usuario,
    corregir_nombre,
    es_archivo,
    es_carpeta,
    es_extension_conocida,
    existe,
    extension_buscada,
    resolver_carpeta,
    ruta_absoluta,
    sin_barra_final,
)

CATEGORIA = "archivos"
TITULO = "Archivos y carpetas"
DESCRIPCION = "Crear, copiar, mover, renombrar y borrar archivos y carpetas; ver y editar su contenido; buscarlos."

definir_macros(
    {
        "archivos_llamado": [
            "llamado", "llamada", "llamados", "llamadas", "que se llame", "que se llamen",
            "con nombre", "de nombre", "con nombre de", "nombrado", "nombrada",
            "cuyo nombre es", "cuyo nombre sea",
        ],
        "archivos_nuevo": ["nuevo", "nueva", "nuevos", "nuevas"],
        "archivos_vacio": ["vacio", "vacia", "vacios", "vacias", "en blanco"],
        "archivos_con_todo": [
            "con todo", "con todo lo que tiene", "con todo lo que hay dentro",
            "con todo su contenido", "con su contenido", "y todo lo que tiene",
            "y su contenido", "y todo", "entera", "enteras", "completa", "completas",
            "aunque tenga cosas", "aunque no este vacia",
        ],
        "archivos_paginado": [
            "poco a poco", "de a poco", "pagina a pagina", "por paginas", "con pausas",
            "despacio", "paginado", "con less", "con calma", "sin prisa", "por partes",
            "pantalla a pantalla",
        ],
        "archivos_editor": ["nano", "editor", "editor de texto", "editor nano"],
        "archivos_destino": ["a", "en", "dentro de", "hacia", "para"],
        "archivos_hacer": [
            "hacer", "haz", "hazme", "hacerme", "crear", "crea", "creame", "cree",
            "genera", "generar", "generame",
        ],
        "archivos_info": ["informacion", "info", "detalles", "propiedades", "metadatos", "datos"],
        "archivos_modificados": [
            "modificados", "modificadas", "cambiados", "cambiadas", "editados", "editadas",
            "tocados", "tocadas", "creados", "creadas", "guardados", "guardadas",
        ],
        "archivos_reciente": [
            "hoy", "recientemente", "ultimamente", "hace poco", "en el ultimo dia",
            "en las ultimas 24 horas", "en las ultimas veinticuatro horas", "de hoy",
        ],
        "archivos_grandes": [
            "grandes", "muy grandes", "enormes", "pesados", "pesadas", "gordos",
            "que ocupan mucho", "que pesan mucho", "que mas ocupan", "que mas pesan",
        ],
        "archivos_mayores": [
            "de mas de", "mayores de", "mayores que", "mas grandes de", "mas grandes que",
            "que ocupen mas de", "que ocupan mas de", "que pesen mas de", "que pesan mas de",
            "con mas de", "que superen", "que pasen de", "por encima de",
        ],
        "archivos_enlace": [
            "enlace", "enlace simbolico", "acceso directo", "atajo", "link", "symlink",
            "vinculo",
        ],
    }
)


# ---------------------------------------------------------------------------
# Comprobaciones: que una frase rara no acabe en un comando absurdo o peligroso
# ---------------------------------------------------------------------------

_TODO = frozenset(["todo", "todos", "toda", "todas", "*", "*.*"])
_CONECTORES = frozenset(
    "de del al en con para por que sin desde hasta como dentro sobre entre hacia".split()
)
_GENERICAS = frozenset(
    """archivo archivos fichero ficheros carpeta carpetas directorio directorios
    contenido cosa cosas algo nada esto eso aqui aca""".split()
)
_PISTAS = {
    "papelera": "En la terminal no hay papelera: lo que se borra desaparece para siempre.",
    "basura": "En la terminal no hay papelera: lo que se borra desaparece para siempre.",
    "seguridad": (
        "Para hacer una copia de seguridad, copia lo que quieras guardar a otro sitio: "
        "copiar la carpeta fotos a respaldo"
    ),
    "portapapeles": (
        "El portapapeles es cosa del escritorio y desde aquí no puedo usarlo. Mira el archivo "
        "(ver notas.txt) y copia el texto con el ratón."
    ),
}
_PISTAS_BORRAR = {"pantalla": "Para limpiar la pantalla escribe: limpiar la pantalla"}
# Cosas del ordenador que no son archivos: «tamaño del disco», «crear un usuario»...
_NO_SON_ARCHIVOS = frozenset(
    """contrasena contrasenas usuario usuarios red redes internet wifi disco discos memoria ram
    sistema procesador cpu bateria pantalla ventana ventanas raton teclado sonido volumen
    permisos proceso procesos paquete paquetes servicio servicios variable variables alias
    rama ramas commit commits hora fecha tiempo temperatura correo correos""".split()
)
_PISTAS_SISTEMA = {
    "disco": "Para ver cuánto espacio queda en el disco: espacio libre en disco",
    "memoria": "Para ver cuánta memoria hay libre: ver la memoria",
    "ram": "Para ver cuánta memoria hay libre: ver la memoria",
}
_NO_TODO = (
    "Por seguridad no borro todo de golpe. Dime qué archivos (borrar notas.txt foto.png) "
    "o de qué tipo (borrar todos los .tmp)."
)


def _comprobar_nombres(
    nombres: Sequence[Any], ejemplo: str, pistas: bool = True, borrando: bool = False
) -> None:
    """Lanza ErrorTraduccion si los «nombres» parecen trozos de una frase."""
    for nombre in nombres:
        if getattr(nombre, "citado", False):
            continue  # lo que va entre comillas se respeta tal cual
        clave = normalizar(str(nombre))
        if pistas and clave in _PISTAS:
            raise ErrorTraduccion(_PISTAS[clave])
        if borrando and clave in _PISTAS_BORRAR:
            raise ErrorTraduccion(_PISTAS_BORRAR[clave])
        if clave in _TODO:
            raise ErrorTraduccion(
                "Por seguridad no lo hago con todo de golpe. Dime los nombres, por ejemplo: %s" % ejemplo
            )
        if clave in _GENERICAS:
            raise ErrorTraduccion("Dime el nombre exacto, por ejemplo: %s" % ejemplo)
        if clave in _CONECTORES and len(nombres) > 1:
            raise ErrorTraduccion("No te he entendido bien. Prueba así: %s" % ejemplo)


def _palabra_suelta(nombre: Any) -> bool:
    """«fotos» sí; «notas.txt», «~/x», «*.log» o algo entre comillas, no."""
    return not getattr(nombre, "citado", False) and not _parece_archivo(nombre)


def _comprobar_cosas(nombres: Sequence[Any], ctx: Contexto) -> None:
    """«tamaño del disco» o «crear un usuario» no hablan de archivos de aquí."""
    for nombre in nombres:
        if not _palabra_suelta(nombre) or existe(nombre, ctx):
            continue
        clave = normalizar(str(nombre))
        if clave == "ayuda":
            raise ErrorTraduccion("Escribe «ayuda» para ver todo lo que sé hacer.")
        if clave in _PISTAS_SISTEMA:
            raise ErrorTraduccion(_PISTAS_SISTEMA[clave])
        if clave in _NO_SON_ARCHIVOS:
            raise ErrorTraduccion(
                "«%s» no es un archivo ni una carpeta de aquí. Escribe «ayuda» para ver todo lo que sé hacer."
                % nombre
            )


def _comprobar_si_se_puede(nombre: Any, ctx: Contexto) -> None:
    """Si se puede mirar la carpeta y esa palabra no está, avisar antes de un comando que fallaría."""
    if _palabra_suelta(nombre) and os.path.isdir(ctx.cwd) and not existe(nombre, ctx):
        raise _no_existe(nombre, ctx)


def _comprobar_mayusculas(nombres: Sequence[Any], ctx: Contexto, frase: str) -> None:
    """Para borrar no se adivina: si el nombre de verdad lleva otras mayúsculas o tildes, se avisa."""
    for nombre in nombres:
        real = corregir_nombre(nombre, ctx)
        if real is not nombre:
            raise ErrorTraduccion(
                "No hay nada llamado «%s», pero sí «%s». Para no borrar lo que no es, escríbelo tal cual: %s %s"
                % (nombre, real, frase, _mostrar(real))
            )


def _comprobar_existen(nombres: Sequence[Any], ctx: Contexto) -> None:
    """Para borrar: una palabra suelta que no es nada de aquí no es un archivo.

    «borrar la rama vieja» o «quitar el paquete vim» no deben acabar en un
    ``rm`` de palabras sueltas. Si el nombre tiene pinta de archivo (notas.txt,
    *.tmp, fotos/a.png) o existe de verdad, adelante.
    """
    for nombre in nombres:
        if _palabra_suelta(nombre) and not existe(nombre, ctx):
            raise _no_existe(nombre, ctx)


# Carpetas que no se borran ni se vacían desde una frase.
_INTOCABLES = frozenset(["/", "/*", "~", "~/", "~/*", "$home", "$home/", "*", "..", "../"])


def _comprobar_no_actual(nombre: Any, ejemplo: str) -> None:
    clave = normalizar(str(nombre))
    if clave in ("actual", "aqui", "aca", ".", "./"):
        raise ErrorTraduccion(
            "Por seguridad, sal primero de la carpeta (volver atrás) y luego dime su nombre: %s" % ejemplo
        )
    if clave in _INTOCABLES:
        raise ErrorTraduccion(
            "Por seguridad no borro ni vacío «%s»: sería demasiado (todo el sistema, tu carpeta "
            "personal o la carpeta de arriba)." % nombre
        )


def _mostrar(nombre: Any) -> str:
    """Un nombre tal y como habría que escribirlo en una frase."""
    texto = str(nombre)
    return '"%s"' % texto if " " in texto else texto


def _es_carpeta_real(ruta: Any, ctx: Contexto) -> bool:
    """Carpeta de verdad (un enlace a una carpeta se borra con rm normal)."""
    try:
        absoluta = ruta_absoluta(ruta, ctx)
        return os.path.isdir(absoluta) and not os.path.islink(absoluta)
    except (OSError, ValueError):
        return False


def _unir(base: Any, nombre: Any) -> Any:
    """«proyecto» + «fotos» → «proyecto/fotos», respetando las comillas."""
    texto_nombre = str(nombre)
    if texto_nombre.startswith(("/", "~")):
        return nombre
    texto_base = str(sin_barra_final(base))
    if texto_base in ("", "."):
        return nombre
    texto = ("/" if texto_base == "/" else texto_base + "/") + texto_nombre
    citado = getattr(base, "citado", False) or getattr(nombre, "citado", False)
    return Arg(texto, citado=citado)


def _citar_todos(valores: Sequence[Any]) -> str:
    return " ".join(citar_ruta_usuario(v) for v in valores)


# ---------------------------------------------------------------------------
# Ver archivos: cat, less, y avisos para lo que no es texto
# ---------------------------------------------------------------------------

_BINARIOS = frozenset(
    """png jpg jpeg gif bmp webp ico tif tiff heic psd mp3 wav ogg flac m4a aac opus mp4 mkv
    avi mov webm wmv flv pdf doc docx xls xlsx ppt pptx odt ods odp epub exe dll so o a bin
    class pyc jar apk deb rpm iso dmg img ttf otf woff woff2 sqlite db""".split()
)
# Qué decir para mirar dentro de cada tipo de archivo comprimido (frases de comprimir.py).
_LISTA = "Para ver la lista de lo que tiene dentro: ver %s sin descomprimir"
_COMPRIMIDOS = {
    ".zip": _LISTA,
    ".tar": _LISTA,
    ".tar.gz": _LISTA,
    ".tgz": _LISTA,
    ".tar.bz2": _LISTA,
    ".tar.xz": _LISTA,
    # Un .gz guarda un solo archivo: «sin descomprimir» solo diría su tamaño.
    ".gz": "Para ver lo que pone, primero descomprímelo: descomprimir %s",
    ".7z": _LISTA,
    ".rar": _LISTA,
}


def _extension(nombre: Any) -> str:
    """Extensión en minúsculas, con punto (también las dobles como .tar.gz)."""
    base = os.path.basename(str(nombre).rstrip("/")).lower()
    for doble in (".tar.gz", ".tar.bz2", ".tar.xz"):
        if base.endswith(doble) and len(base) > len(doble):
            return doble
    return os.path.splitext(base)[1]


def _comprobar_texto(archivo: Any) -> None:
    """Avisa en vez de volcar en la terminal un archivo que no es de texto."""
    ext = _extension(archivo)
    if ext in _COMPRIMIDOS:
        raise ErrorTraduccion("«%s» es un archivo comprimido. %s" % (archivo, _COMPRIMIDOS[ext] % _mostrar(archivo)))
    if ext[1:] in _BINARIOS:
        raise ErrorTraduccion(
            "«%s» no es un archivo de texto: en la terminal se vería como basura. "
            "Para abrirlo con su programa: abrir %s" % (archivo, _mostrar(archivo))
        )


def _parece_archivo(nombre: Any) -> bool:
    """«notas.txt», «.bashrc», «docs/a», «*.log»... (no una palabra suelta)."""
    texto = str(nombre)
    return any(c in texto for c in "./*?~") and not texto.endswith("/")


def _sugerencias(nombre: Any, ctx: Contexto) -> List[str]:
    try:
        entradas = sorted(os.listdir(ctx.cwd))
    except OSError:
        return []
    objetivo = normalizar(str(nombre))
    por_clave = {normalizar(e): e for e in entradas}
    resultado = [e for e in entradas if normalizar(e).startswith(objetivo + ".")]
    for clave in difflib.get_close_matches(objetivo, list(por_clave), n=3, cutoff=0.6):
        if por_clave[clave] not in resultado:
            resultado.append(por_clave[clave])
    return resultado[:3]


def _no_existe(nombre: Any, ctx: Contexto) -> ErrorTraduccion:
    mensaje = "No hay ningún archivo ni carpeta llamado «%s» aquí." % nombre
    sugerencias = _sugerencias(nombre, ctx)
    if sugerencias:
        mensaje += " ¿Quisiste decir %s?" % " o ".join(sugerencias)
    else:
        mensaje += " Escribe «ver archivos» para ver lo que hay, o «ayuda» para ver lo que sé hacer."
    return ErrorTraduccion(mensaje)


def _uno_con_extension(archivo: Any, ctx: Contexto, verbo: str, obligatorio: bool = True) -> Any:
    """«.py» → el único archivo .py de la carpeta (como «ejecutar .py»).

    Con ``obligatorio=False`` (para editar), si no hay ninguno se deja tal cual:
    «editar .gitignore» crea ese archivo.
    """
    texto = str(archivo)
    if not re.fullmatch(r"\.[A-Za-z0-9]+", texto) or existe(archivo, ctx):
        return archivo
    try:
        nombres = os.listdir(ctx.cwd)
    except OSError:
        nombres = []
    candidatos = sorted(
        n
        for n in nombres
        if n.lower().endswith(texto.lower())
        and n.lower() != texto.lower()
        and os.path.isfile(os.path.join(ctx.cwd, n))
    )
    if not candidatos:
        if not obligatorio and not es_extension_conocida(texto):
            return archivo
        raise ErrorTraduccion("No hay ningún archivo %s en esta carpeta." % texto)
    if len(candidatos) > 1:
        raise ErrorTraduccion(
            "Hay varios archivos %s: %s. Dime cuál, por ejemplo: %s %s"
            % (texto, ", ".join(candidatos[:6]), verbo, _mostrar(candidatos[0]))
        )
    return Arg(candidatos[0])


def ver_archivo(archivo: Any, ctx: Contexto) -> str:
    """Comando para ver lo que hay en ``archivo``: ``cat``, o ``ls`` si es una carpeta."""
    texto = str(archivo)
    if texto.startswith("$"):
        mensaje = "«%s» parece una variable." % texto
        variable = re.match(r"\$\{?(\w*)", texto).group(1)  # «$HOME» o «${HOME}» → «HOME»
        if variable:
            mensaje += " Para ver lo que vale: dime el valor de %s" % variable
        raise ErrorTraduccion(mensaje)
    if re.match(r"(?i)(https?://|www\.)", texto):
        raise ErrorTraduccion(
            "«%s» es una dirección web, no un archivo. Para descargar la página y verla: ver la página %s"
            % (texto, _mostrar(archivo))
        )
    archivo = corregir_nombre(_uno_con_extension(archivo, ctx, "ver"), ctx)
    if es_carpeta(archivo, ctx):
        return "ls " + citar_ruta_usuario(archivo)
    if not existe(archivo, ctx):
        personal = resolver_carpeta(archivo, ctx)
        if personal is not archivo:  # descargas, escritorio...
            return "ls " + citar_ruta_usuario(personal)
        if not _parece_archivo(archivo):
            raise _no_existe(archivo, ctx)
    _comprobar_texto(archivo)
    return "cat " + citar_ruta_usuario(archivo)


def _ver(v: Dict[str, Any], ctx: Contexto) -> str:
    return ver_archivo(v["archivo"], ctx)


def _less(v: Dict[str, Any], ctx: Contexto) -> str:
    archivo = corregir_nombre(_uno_con_extension(v["archivo"], ctx, "ver"), ctx)
    if es_carpeta(archivo, ctx):
        raise ErrorTraduccion(
            "«%s» es una carpeta. Para ver lo que tiene: ver archivos de %s" % (archivo, _mostrar(archivo))
        )
    if not existe(archivo, ctx) and not _parece_archivo(archivo):
        raise _no_existe(archivo, ctx)
    _comprobar_texto(archivo)
    return "less " + citar_ruta_usuario(archivo)


def _nano(v: Dict[str, Any], ctx: Contexto) -> str:
    archivo = corregir_nombre(v["archivo"], ctx)  # «leeme.md» → «LEEME.md» si es el que hay
    _comprobar_cosas([archivo], ctx)
    archivo = _uno_con_extension(archivo, ctx, "editar", obligatorio=False)
    if es_carpeta(archivo, ctx):
        raise ErrorTraduccion(
            "«%s» es una carpeta, no un archivo. Para ver lo que tiene: ver archivos de %s"
            % (archivo, _mostrar(archivo))
        )
    _comprobar_texto(archivo)
    return "nano " + citar_ruta_usuario(archivo)


def _crear_y_editar(v: Dict[str, Any], ctx: Contexto) -> str:
    archivo = v["archivo"]
    _comprobar_nombres([archivo], "crear y editar notas.txt")
    return "nano " + citar_ruta_usuario(archivo)


# ---------------------------------------------------------------------------
# Crear
# ---------------------------------------------------------------------------


def _mkdir(v: Dict[str, Any], ctx: Contexto) -> str:
    nombres = v.get("nombres")
    if not nombres:
        raise ErrorTraduccion("¿Cómo se va a llamar la carpeta? Por ejemplo: crear carpeta fotos")
    _comprobar_nombres(nombres, "crear carpeta fotos")
    # Con / dentro ("proyecto/src") hacen falta también las carpetas de en medio: -p
    anidadas = any("/" in str(n).strip("/") for n in nombres)
    if "ruta" in v:
        base = resolver_carpeta(v["ruta"], ctx)
        nombres = [_unir(base, n) for n in nombres]
    return ("mkdir -p " if anidadas else "mkdir ") + _citar_todos(nombres)


def _touch(v: Dict[str, Any], ctx: Contexto) -> str:
    if "cosas" in v:
        # "crear notas.txt": sin decir «archivo», solo si tiene pinta de archivo.
        nombres = v["cosas"]
        _comprobar_nombres(nombres, "crear archivo notas.txt")
        _comprobar_cosas(nombres, ctx)
        raras = [n for n in nombres if not _parece_archivo(n)]
        if len(nombres) == 1 and raras:
            nombre = _mostrar(raras[0])
            raise ErrorTraduccion(
                "¿«%s» es un archivo o una carpeta? Di «crear archivo %s» o «crear carpeta %s»."
                % (raras[0], nombre, nombre)
            )
        if raras:
            raise ErrorTraduccion(
                "No sé qué quieres crear. Un archivo: crear archivo notas.txt; una carpeta: crear carpeta fotos"
            )
    else:
        nombres = v.get("nombres")
        if not nombres:
            raise ErrorTraduccion("¿Cómo se va a llamar el archivo? Por ejemplo: crear archivo notas.txt")
        _comprobar_nombres(nombres, "crear archivo notas.txt")
    if "ruta" in v:
        base = resolver_carpeta(v["ruta"], ctx)
        nombres = [_unir(base, n) for n in nombres]
    return "touch " + _citar_todos(nombres)


def _ln(v: Dict[str, Any], ctx: Contexto) -> str:
    origen = v["origen"]
    _comprobar_nombres([origen], "crear un enlace a notas.txt llamado atajo")
    destino: Optional[Any] = None
    otra_carpeta = False
    if "carpeta_destino" in v:
        destino = resolver_carpeta(v["carpeta_destino"], ctx)
        otra_carpeta = True
    elif "enlace" in v:
        destino = v["enlace"]
        otra_carpeta = "/" in str(destino).rstrip("/") or es_carpeta(destino, ctx)
    elif os.path.dirname(ruta_absoluta(origen, ctx)) == os.path.normpath(ctx.cwd):
        raise ErrorTraduccion(
            "¿Cómo se va a llamar el enlace? Por ejemplo: crear un enlace a %s llamado atajo" % _mostrar(origen)
        )
    # Un enlace guarda la ruta tal cual: si va a otra carpeta, la ruta tiene que ser completa.
    objetivo = _ruta_completa_legible(origen, ctx) if otra_carpeta else origen
    partes = ["ln -s", citar_ruta_usuario(objetivo)]
    if destino is not None:
        partes.append(citar_ruta_usuario(destino))
    return " ".join(partes)


def _ruta_completa_legible(ruta: Any, ctx: Contexto) -> Any:
    """Ruta absoluta, usando ~ si está dentro de tu carpeta personal."""
    if str(ruta).startswith(("/", "~")):
        return ruta
    absoluta = ruta_absoluta(ruta, ctx)
    casa = os.path.normpath(ctx.home).rstrip("/")
    if absoluta == casa:
        nuevo = "~"
    elif casa and absoluta.startswith(casa + "/"):
        nuevo = "~" + absoluta[len(casa):]
    else:
        nuevo = absoluta
    return Arg(nuevo, citado=getattr(ruta, "citado", False))


# ---------------------------------------------------------------------------
# Información, tamaños
# ---------------------------------------------------------------------------


def _objetivo(valor: Any, ctx: Contexto) -> Any:
    """Archivo o carpeta del que se pide información (stat, file, realpath, du)."""
    valor = corregir_nombre(valor, ctx)
    _comprobar_cosas([valor], ctx)
    valor = _uno_con_extension(valor, ctx, "ver")
    resuelto = resolver_carpeta(valor, ctx)
    if resuelto is valor:
        _comprobar_si_se_puede(valor, ctx)
    return resuelto


def _stat(v: Dict[str, Any], ctx: Contexto) -> str:
    # El stat de macOS es muy escueto; -x lo enseña como el de Linux.
    opcion = "-x " if ctx.sistema == "mac" else ""
    return "stat %s%s" % (opcion, citar_ruta_usuario(_objetivo(v["archivo"], ctx)))


def _file(v: Dict[str, Any], ctx: Contexto) -> str:
    return "file " + citar_ruta_usuario(_objetivo(v["archivo"], ctx))


def _realpath(v: Dict[str, Any], ctx: Contexto) -> str:
    return "realpath " + citar_ruta_usuario(_objetivo(v["archivo"], ctx))


def _du(v: Dict[str, Any], ctx: Contexto) -> str:
    archivos = v.get("archivos")
    if not archivos:
        return "du -sh ."
    _comprobar_nombres(archivos, "cuánto ocupa fotos", pistas=False)
    return "du -sh " + _citar_todos([_objetivo(a, ctx) for a in archivos])


def _du_todo(v: Dict[str, Any], ctx: Contexto) -> str:
    ruta = v.get("ruta")
    if ruta is None:
        return "du -sh * | sort -h"
    carpeta = citar_ruta_usuario(sin_barra_final(resolver_carpeta(ruta, ctx)))
    return "du -sh %s/* | sort -h" % carpeta


# ---------------------------------------------------------------------------
# Copiar, mover, renombrar
# ---------------------------------------------------------------------------


def _origenes(v: Dict[str, Any], ctx: Contexto, ejemplo: str) -> Tuple[List[Any], bool]:
    """Lo que se copia o mueve, y si hay que copiar carpetas enteras."""
    if "exts" in v:
        comodines: List[Any] = []
        for valor in v["exts"]:
            ext = extension_buscada(valor)
            if ext is None:
                raise ErrorTraduccion(
                    "No sé qué archivos son «%s». Dime sus nombres o su tipo (.jpg, .pdf...), por ejemplo: %s"
                    % (valor, ejemplo)
                )
            comodines.append(Arg("*." + ext))
        return comodines, False
    lista = [corregir_nombre(o, ctx) for o in v.get("carpetas") or v.get("origenes") or []]
    _comprobar_nombres(lista, ejemplo)
    if "carpetas" not in v:
        _comprobar_cosas(lista, ctx)
    return lista, "carpetas" in v


def _destino(v: Dict[str, Any], ctx: Contexto, ejemplo: str) -> Any:
    destino = v["destino"]
    # «mover x a fotos» con una carpeta «Fotos»: sin corregirlo, mv le cambiaría el nombre a x.
    # Solo se corrige hacia carpetas: «copiar x como Notas.txt» es un nombre nuevo.
    corregido = corregir_nombre(destino, ctx)
    if corregido is not destino and es_carpeta(corregido, ctx):
        destino = corregido
    _comprobar_nombres([destino], ejemplo)
    return resolver_carpeta(destino, ctx)


def _cp(v: Dict[str, Any], ctx: Contexto) -> str:
    ejemplo = "copiar notas.txt a fotos"
    origenes, recursivo = _origenes(v, ctx, ejemplo)
    destino = _destino(v, ctx, ejemplo)
    recursivo = recursivo or any(es_carpeta(o, ctx) for o in origenes)
    return "cp %s %s %s" % ("-ri" if recursivo else "-i", _citar_todos(origenes), citar_ruta_usuario(destino))


def _nombre_copia(nombre: str) -> str:
    """foto.png → foto_copia.png ; datos.tar.gz → datos_copia.tar.gz ; .bashrc → .bashrc_copia"""
    carpeta, base = os.path.split(nombre.rstrip("/"))
    ext = _extension(base)
    if ext and base.lower().endswith(ext) and len(base) > len(ext):
        raiz, ext = base[: -len(ext)], base[-len(ext):]
    else:
        raiz, ext = base, ""
    nuevo = raiz + "_copia" + ext
    return os.path.join(carpeta, nuevo) if carpeta else nuevo


def _duplicar(v: Dict[str, Any], ctx: Contexto) -> str:
    original = corregir_nombre(v["carpeta"] if "carpeta" in v else v["archivo"], ctx)
    _comprobar_nombres([original], "duplicar notas.txt")
    if "carpeta" not in v:
        _comprobar_cosas([original], ctx)
    copia = Arg(_nombre_copia(str(original)), citado=getattr(original, "citado", False))
    recursivo = "carpeta" in v or es_carpeta(original, ctx)
    return "cp %s %s %s" % ("-ri" if recursivo else "-i", citar_ruta_usuario(original), citar_ruta_usuario(copia))


def _mv(v: Dict[str, Any], ctx: Contexto) -> str:
    ejemplo = "mover notas.txt a fotos"
    origenes, _ = _origenes(v, ctx, ejemplo)
    destino = _destino(v, ctx, ejemplo)
    return "mv -i %s %s" % (_citar_todos(origenes), citar_ruta_usuario(destino))


def _renombrar(v: Dict[str, Any], ctx: Contexto) -> str:
    origen = corregir_nombre(v["origen"], ctx)
    destino = v.get("destino")
    if destino is None:
        raise ErrorTraduccion(
            "¿Qué nombre nuevo le pongo? Por ejemplo: renombrar %s a nuevo_nombre" % _mostrar(origen)
        )
    _comprobar_nombres([origen, destino], "renombrar notas.txt a apuntes.txt")
    # "renombrar fotos/a.png a b.png" cambia el nombre sin sacarlo de su carpeta.
    carpeta = os.path.dirname(str(origen).rstrip("/"))
    if carpeta and "/" not in str(destino):
        destino = Arg(carpeta + "/" + str(destino), citado=getattr(destino, "citado", False))
    return "mv -i %s %s" % (citar_ruta_usuario(origen), citar_ruta_usuario(destino))


# ---------------------------------------------------------------------------
# Borrar y vaciar
# ---------------------------------------------------------------------------


def _rm(v: Dict[str, Any], ctx: Contexto) -> str:
    archivos = v["archivos"]
    _comprobar_nombres(archivos, "borrar notas.txt foto.png", borrando=True)
    if "ruta" in v:
        archivos = [_unir(v["ruta"], a) for a in archivos]
    _comprobar_mayusculas(archivos, ctx, "borrar")
    _comprobar_existen(archivos, ctx)
    for archivo in archivos:
        if _es_carpeta_real(archivo, ctx):
            raise ErrorTraduccion(
                "«%s» es una carpeta. Para borrarla con todo lo que tiene: borrar la carpeta %s"
                % (archivo, _mostrar(archivo))
            )
    return "rm " + _citar_todos(archivos)


def _rm_extension(v: Dict[str, Any], ctx: Contexto) -> str:
    exts = v.get("exts")
    if not exts:
        raise ErrorTraduccion(_NO_TODO)
    comodines = []
    for valor in exts:
        ext = extension_buscada(valor)
        if ext is None:
            raise ErrorTraduccion(_NO_TODO)
        comodines.append("*." + ext)
    return "rm " + " ".join(comodines)


def _rm_carpeta(v: Dict[str, Any], ctx: Contexto) -> str:
    carpetas = v.get("carpetas") or v.get("cosas")
    if not carpetas:
        raise ErrorTraduccion("¿Qué carpeta? Dime su nombre, por ejemplo: borrar la carpeta fotos")
    for carpeta in carpetas:
        _comprobar_no_actual(carpeta, "borrar la carpeta fotos")
    _comprobar_nombres(carpetas, "borrar la carpeta fotos", borrando=True)
    _comprobar_mayusculas(carpetas, ctx, "borrar la carpeta")
    if "cosas" in v:  # "borrar fotos con todo": sin decir «carpeta»
        _comprobar_existen(carpetas, ctx)
    return "rm -r " + _citar_todos(carpetas)


def _rmdir(v: Dict[str, Any], ctx: Contexto) -> str:
    carpetas = v["carpetas"]
    for carpeta in carpetas:
        _comprobar_no_actual(carpeta, "borrar la carpeta vacía fotos")
    _comprobar_nombres(carpetas, "borrar la carpeta vacía fotos")
    _comprobar_mayusculas(carpetas, ctx, "borrar la carpeta vacía")
    return "rmdir " + _citar_todos(carpetas)


def _vaciar(v: Dict[str, Any], ctx: Contexto) -> str:
    archivo = v["archivo"]
    _comprobar_nombres([archivo], "vaciar notas.txt", borrando=True)
    _comprobar_mayusculas([archivo], ctx, "vaciar")
    _comprobar_existen([archivo], ctx)
    if _es_carpeta_real(archivo, ctx):
        raise ErrorTraduccion(
            "«%s» es una carpeta. Para borrar lo que tiene dentro: vaciar la carpeta %s"
            % (archivo, _mostrar(archivo))
        )
    return "> " + citar_ruta_usuario(archivo)


def _vaciar_carpeta(v: Dict[str, Any], ctx: Contexto) -> str:
    carpeta = v["carpeta"]
    _comprobar_no_actual(carpeta, "vaciar la carpeta fotos")
    _comprobar_nombres([carpeta], "vaciar la carpeta fotos", borrando=True)
    _comprobar_mayusculas([carpeta], ctx, "vaciar la carpeta")
    if es_archivo(carpeta, ctx):
        raise ErrorTraduccion(
            "«%s» es un archivo, no una carpeta. Para dejarlo vacío: vaciar %s" % (carpeta, _mostrar(carpeta))
        )
    return "rm -r %s/*" % citar_ruta_usuario(sin_barra_final(carpeta))


# ---------------------------------------------------------------------------
# Buscar (find)
# ---------------------------------------------------------------------------


def _donde(v: Dict[str, Any], ctx: Contexto) -> str:
    ruta = v.get("ruta")
    if ruta is None:
        return "."
    return citar_ruta_usuario(sin_barra_final(resolver_carpeta(ruta, ctx)))


def _patron_nombre(nombre: Any) -> Tuple[str, str]:
    """Opción y patrón de find para buscar por nombre."""
    texto = str(nombre)
    if re.fullmatch(r"\*?\.[A-Za-z0-9]{1,10}", texto):
        return "-name", "*" + texto.lstrip("*")  # «.py»: por extensión
    if any(c in texto for c in "*?["):
        return "-iname", texto  # ya trae comodines
    if "." in texto.strip("."):
        return "-iname", texto  # nombre completo: notas.txt
    return "-iname", "*%s*" % texto  # parte del nombre


_QUE_BUSCO = "¿Qué busco? Por ejemplo: buscar notas.txt, buscar archivos .py o buscar la carpeta fotos"


def _comprobar_busqueda(nombre: Any) -> None:
    if getattr(nombre, "citado", False):
        return
    clave = normalizar(str(nombre))
    if clave in _GENERICAS or clave in _TODO:
        raise ErrorTraduccion(_QUE_BUSCO)
    if clave == "actualizaciones":
        raise ErrorTraduccion("Para buscar actualizaciones de los programas: actualizar la lista de paquetes")


def _find_nombre(v: Dict[str, Any], ctx: Contexto) -> str:
    _comprobar_busqueda(v["nombre"])
    _comprobar_cosas([v["nombre"]], ctx)
    opcion, patron = _patron_nombre(v["nombre"])
    return "find %s %s %s" % (_donde(v, ctx), opcion, shlex.quote(patron))


def _find_carpeta(v: Dict[str, Any], ctx: Contexto) -> str:
    _comprobar_busqueda(v["nombre"])
    texto = str(v["nombre"])
    patron = texto if any(c in texto for c in "*?[") else "*%s*" % texto
    return "find %s -type d -iname %s" % (_donde(v, ctx), shlex.quote(patron))


def _find_extension(v: Dict[str, Any], ctx: Contexto) -> str:
    valor = v["tipo"] if "tipo" in v else v["ext"]
    ext = extension_buscada(valor)
    if ext is None:
        if "tipo" in v:
            raise ErrorTraduccion(
                "No sé qué tipo de archivo es «%s». Dime su extensión, por ejemplo: buscar archivos .pdf" % valor
            )
        return _find_nombre({"nombre": valor, **({"ruta": v["ruta"]} if "ruta" in v else {})}, ctx)
    return "find %s -name %s" % (_donde(v, ctx), shlex.quote("*." + ext))


_PERIODOS = {"dia": 1, "semana": 7, "mes": 30, "ano": 365}


def _find_recientes(v: Dict[str, Any], ctx: Contexto) -> str:
    if "horas" in v:
        horas = v["horas"]
        if horas < 1:
            raise ErrorTraduccion("Dime cuántas horas, por ejemplo: buscar archivos modificados en las últimas 2 horas")
        return "find . -type f -mmin -%d" % (horas * 60)
    if "periodo" in v:
        clave = normalizar(str(v["periodo"]))
        if clave == "hora":
            return "find . -type f -mmin -60"
        if clave not in _PERIODOS:
            raise ErrorTraduccion(
                "No entiendo «%s». Prueba: modificados hoy, esta semana o en los últimos 3 días" % v["periodo"]
            )
        dias = _PERIODOS[clave]
    else:
        dias = v.get("dias", 1)
    if dias < 1:
        raise ErrorTraduccion("Dime cuántos días, por ejemplo: buscar archivos modificados en los últimos 3 días")
    return "find . -type f -mtime -%d" % dias


_UNIDADES = {
    "k": "k", "kb": "k", "kib": "k", "kilo": "k", "kilos": "k", "kilobyte": "k", "kilobytes": "k",
    "m": "M", "mb": "M", "mib": "M", "mega": "M", "megas": "M", "megabyte": "M", "megabytes": "M",
    "g": "G", "gb": "G", "gib": "G", "giga": "G", "gigas": "G", "gigabyte": "G", "gigabytes": "G",
}


def _tamano_find(tam: Any, unidad: Optional[Any]) -> str:
    """«100» + «megas» o «100M» → ``+100M`` (lo que entiende find -size)."""
    texto = normalizar(str(tam)).strip()
    m = re.fullmatch(r"(\d+)\s*([a-z]*)", texto)
    if m:
        numero, letras = m.group(1), m.group(2)
    elif texto in NUMEROS:
        numero, letras = str(NUMEROS[texto]), ""
    else:
        raise ErrorTraduccion("Dime el tamaño con un número entero, por ejemplo: buscar archivos de más de 500 megas")
    if unidad is not None:
        if letras:
            raise ErrorTraduccion("No entiendo el tamaño «%s %s». Prueba así: 500 megas" % (tam, unidad))
        letras = normalizar(str(unidad))
    letras = letras or "m"
    if letras not in _UNIDADES:
        raise ErrorTraduccion("No entiendo la unidad «%s». Usa kilos (k), megas (M) o gigas (G)." % letras)
    if int(numero) < 1:
        raise ErrorTraduccion("El tamaño tiene que ser mayor que cero, por ejemplo: 100 megas")
    return "+%s%s" % (int(numero), _UNIDADES[letras])


def _find_grandes(v: Dict[str, Any], ctx: Contexto) -> str:
    limite = _tamano_find(v["tam"], v.get("unidad")) if "tam" in v else "+100M"
    return "find . -size %s" % limite


# ---------------------------------------------------------------------------
# Las reglas
# ---------------------------------------------------------------------------

_SIN_NOMBRE = "<crear> [<archivos_nuevo>] %s [<archivos_nuevo>] [<archivos_vacio>]"
_EN_CARPETA = "(en|dentro de) [<carpeta>] {ruta}"
_UNO = "(archivo|fichero)"
_UNO_OPC = "[archivo|fichero]"

REGLAS: List[Regla] = [
    # --- crear -----------------------------------------------------------------------
    Regla(
        id="archivos.crear_carpeta",
        patrones=[
            "<crear> [<archivos_nuevo>] <carpeta> [<archivos_nuevo>|anidadas|anidada] [<archivos_llamado>] {nombres...}",
            "<crear> [<archivos_nuevo>] <carpeta> [<archivos_nuevo>] [<archivos_llamado>] {nombres...} " + _EN_CARPETA,
            "<archivos_nuevo> <carpeta> [<archivos_llamado>] {nombres...}",
            _SIN_NOMBRE % "<carpeta>",
        ],
        comando=_mkdir,
        descripcion="Crea carpetas; si le das una ruta (proyecto/fotos), crea también las de en medio",
        ejemplos=[
            ("crear carpeta fotos", "mkdir fotos"),
            ("crea una carpeta nueva llamada proyectos", "mkdir proyectos"),
            ("crear las carpetas fotos, videos y música", "mkdir fotos videos música"),
            ("crear carpeta proyecto/src/datos", "mkdir -p proyecto/src/datos"),
            ('crear carpeta "mis fotos"', "mkdir 'mis fotos'"),
            ("crear la carpeta fotos dentro de proyecto", "mkdir proyecto/fotos"),
        ],
    ),
    Regla(
        id="archivos.crear_archivo",
        patrones=[
            "<crear> [<archivos_nuevo>] <archivo> [<archivos_nuevo>] [<archivos_vacio>] [<archivos_llamado>] {nombres...}",
            "<crear> [<archivos_nuevo>] <archivo> [<archivos_nuevo>] [<archivos_vacio>] [<archivos_llamado>] {nombres...} " + _EN_CARPETA,
            "<archivos_nuevo> <archivo> [<archivos_vacio>] [<archivos_llamado>] {nombres...}",
            _SIN_NOMBRE % "<archivo>",
            "(crear|crea|creame|cree) {cosas...}",
        ],
        comando=_touch,
        descripcion="Crea un archivo vacío; si ya existe, no cambia lo que pone, solo su fecha",
        ejemplos=[
            ("crear archivo notas.txt", "touch notas.txt"),
            ("crea un archivo vacío llamado index.html", "touch index.html"),
            ("crear hola.py", "touch hola.py"),
            ("crear los archivos a.txt b.txt", "touch a.txt b.txt"),
            ("crear archivo notas.txt en el escritorio", "touch ~/Escritorio/notas.txt"),
        ],
    ),
    Regla(
        id="archivos.crear_y_editar",
        patrones=[
            "<crear> y <editar> [<archivo>] {archivo}",
            "<crear> [<archivos_nuevo>] [<archivo>] [<archivos_nuevo>] {archivo} y (editarlo|editarla|editalo|editala|editar|abrirlo|abrirla|abrelo|abrela|escribir en el|escribirlo|rellenarlo)",
            "<crear> [<archivos_nuevo>] [<archivo>] [<archivos_nuevo>] {archivo} (con|en) <archivos_editor>",
            "<crear> [<archivos_nuevo>] [<archivo>] [<archivos_nuevo>] {archivo} para (editarlo|editar|escribir|escribir en el)",
        ],
        comando=_crear_y_editar,
        descripcion="Crea el archivo y lo abre en el editor de texto (guardar: Ctrl+O, salir: Ctrl+X)",
        ejemplos=[
            ("crear y editar notas.txt", "nano notas.txt"),
            ("crea el archivo hola.py y ábrelo", "nano hola.py"),
            ("crear el archivo hola.py y editarlo", "nano hola.py"),
            ("crear script.sh con nano", "nano script.sh"),
        ],
    ),
    # --- ver y editar ----------------------------------------------------------------
    Regla(
        id="archivos.ver",
        patrones=[
            "<ver> {archivo}",
            "<ver> " + _UNO + " {archivo}",
            "<leer> " + _UNO_OPC + " {archivo}",
            "[<ver>] contenido (de|del) " + _UNO_OPC + " {archivo}",
            "[<dime>] que (pone|dice|contiene|tiene) [en|dentro de] " + _UNO_OPC + " {archivo}",
            "que hay escrito (en|dentro de) " + _UNO_OPC + " {archivo}",
            "<ver> lo que (pone|dice|tiene|contiene|hay escrito) [en|dentro de] " + _UNO_OPC + " {archivo}",
            "<abrir> " + _UNO_OPC + " {archivo} en (terminal|consola)",
            "(imprimir|imprime|imprima) contenido (de|del) " + _UNO_OPC + " {archivo}",
        ],
        comando=_ver,
        descripcion="Muestra lo que pone en un archivo; si es una carpeta, lo que hay dentro",
        ejemplos=[
            ("ver notas.txt", "cat notas.txt"),
            ("ver el contenido de notas.txt", "cat notas.txt"),
            ("leer hola.py", "cat hola.py"),
            ("qué pone en notas.txt", "cat notas.txt"),
            ('muestra "lista de la compra.txt"', "cat 'lista de la compra.txt'"),
            ("ver mis descargas", "ls ~/Descargas"),
        ],
    ),
    Regla(
        id="archivos.ver_paginado",
        patrones=[
            "<ver> " + _UNO_OPC + " {archivo} <archivos_paginado>",
            "<leer> " + _UNO_OPC + " {archivo} <archivos_paginado>",
            "(<ver>|<leer>) <archivos_paginado> " + _UNO_OPC + " {archivo}",
            "<abrir> " + _UNO_OPC + " {archivo} con less",
        ],
        comando=_less,
        descripcion="Muestra un archivo largo página a página: espacio para avanzar, q para salir",
        ejemplos=[
            ("ver notas.txt poco a poco", "less notas.txt"),
            ("leer el archivo registro.log página a página", "less registro.log"),
            ("ver despacio notas.txt", "less notas.txt"),
        ],
    ),
    Regla(
        id="archivos.editar",
        patrones=[
            "<editar> " + _UNO_OPC + " {archivo}",
            "<editar> " + _UNO_OPC + " {archivo} (con|en) <archivos_editor>",
            "<editar> (con|en) <archivos_editor> " + _UNO_OPC + " {archivo}",
            "<abrir> " + _UNO_OPC + " {archivo} (con|en) <archivos_editor>",
            "<abrir> (con|en) <archivos_editor> " + _UNO_OPC + " {archivo}",
            "<abrir> " + _UNO_OPC + " {archivo} para (editarlo|editarla|editar|modificarlo|modificar|escribir|cambiarlo)",
            "(escribir|escribe|escriba) (en|dentro de) " + _UNO_OPC + " {archivo}",
        ],
        comando=_nano,
        descripcion="Abre el archivo en el editor de texto (guardar: Ctrl+O, salir: Ctrl+X)",
        ejemplos=[
            ("editar notas.txt", "nano notas.txt"),
            ("abre notas.txt con nano", "nano notas.txt"),
            ("modificar el archivo config.ini", "nano config.ini"),
            ("escribir en notas.txt", "nano notas.txt"),
        ],
    ),
    # --- copiar, mover, renombrar ----------------------------------------------------
    Regla(
        id="archivos.copiar",
        patrones=[
            "<copiar> [<archivo>] {origenes...} <archivos_destino> [<carpeta>] {destino}",
            "<copiar> [<archivo>] {origenes...} como {destino}",
            "<copiar> <carpeta> {carpetas...} (<archivos_destino>|como) [<carpeta>] {destino}",
            "<copiar> <todo> [<archivo>] [<navegacion_ext>] {exts...} <archivos_destino> [<carpeta>] {destino}",
            "<archivos_hacer> [una] copia (de|del) [<archivo>] {origenes...} (en|a|dentro de) [<carpeta>] {destino}",
            "<archivos_hacer> [una] copia (de|del) [<archivo>] {origenes...} (<archivos_llamado>|como) {destino}",
        ],
        comando=_cp,
        descripcion="Copia archivos o carpetas enteras; pregunta antes de sobrescribir",
        ejemplos=[
            ("copiar notas.txt a fotos", "cp -i notas.txt fotos"),
            ("copia la carpeta fotos a copias", "cp -ri fotos copias"),
            ("copiar a.txt y b.txt en la carpeta respaldo", "cp -i a.txt b.txt respaldo"),
            ("copiar todos los .jpg a fotos", "cp -i *.jpg fotos"),
            ("copiar informe.pdf al escritorio", "cp -i informe.pdf ~/Escritorio"),
            ("hacer una copia de notas.txt llamada notas_viejas.txt", "cp -i notas.txt notas_viejas.txt"),
        ],
    ),
    Regla(
        id="archivos.duplicar",
        patrones=[
            "(duplicar|duplica|duplique|duplicame) [<archivo>] {archivo}",
            "(duplicar|duplica|duplique|duplicame) <carpeta> {carpeta}",
            "<archivos_hacer> [una] copia (de|del) [<archivo>] {archivo}",
            "<archivos_hacer> [una] copia (de|del) <carpeta> {carpeta}",
            "<copiar> [<archivo>] {archivo}",
            "<copiar> <carpeta> {carpeta}",
        ],
        comando=_duplicar,
        descripcion="Hace una copia al lado, con _copia en el nombre; pregunta antes de sobrescribir",
        ejemplos=[
            ("duplicar foto.png", "cp -i foto.png foto_copia.png"),
            ("hacer una copia de notas.txt", "cp -i notas.txt notas_copia.txt"),
            ("duplica la carpeta proyecto", "cp -ri proyecto proyecto_copia"),
        ],
    ),
    Regla(
        id="archivos.mover",
        patrones=[
            "<mover> [<archivo>|<carpeta>] {origenes...} <archivos_destino> [<carpeta>] {destino}",
            "<mover> <todo> [<archivo>] [<navegacion_ext>] {exts...} <archivos_destino> [<carpeta>] {destino}",
            "(meter|mete|meta|metele) [<archivo>] {origenes...} (en|dentro de) <carpeta> {destino}",
            "(pasar|pasa|pase) [<archivo>] {origenes...} (a|en|dentro de) <carpeta> {destino}",
        ],
        comando=_mv,
        descripcion="Mueve archivos o carpetas a otro sitio; pregunta antes de sobrescribir",
        ejemplos=[
            ("mover notas.txt a fotos", "mv -i notas.txt fotos"),
            ("mover notas.txt a documentos", "mv -i notas.txt ~/Documentos"),
            ("mover todos los .pdf a la carpeta libros", "mv -i *.pdf libros"),
            ("mete a.txt y b.txt en la carpeta viejos", "mv -i a.txt b.txt viejos"),
            ("mueve foto.png a la carpeta fotos", "mv -i foto.png fotos"),
        ],
    ),
    Regla(
        id="archivos.renombrar",
        patrones=[
            "<renombrar> [<archivo>|<carpeta>] {origen} (a|como|por|en) {destino}",
            "(cambiar|cambia|cambie|cambiale|cambiarle) nombre [de|a] [<archivo>|<carpeta>] {origen} (a|por|como) {destino}",
            "(ponle|ponerle|pon|ponga|ponerle) [de|como] nombre {destino} (a|al) [<archivo>|<carpeta>] {origen}",
            "<renombrar> [<archivo>|<carpeta>] {origen}",
        ],
        comando=_renombrar,
        descripcion="Cambia el nombre de un archivo o carpeta; si el nombre nuevo ya existe, pregunta antes",
        ejemplos=[
            ("renombrar notas.txt a apuntes.txt", "mv -i notas.txt apuntes.txt"),
            ("cambiar el nombre de foto.png a playa.png", "mv -i foto.png playa.png"),
            ("renombra la carpeta fotos como imagenes", "mv -i fotos imagenes"),
            ("renombrar fotos/a.png a b.png", "mv -i fotos/a.png fotos/b.png"),
        ],
    ),
    # --- borrar y vaciar -------------------------------------------------------------
    Regla(
        id="archivos.borrar",
        patrones=[
            "<borrar> [<archivo>] {archivos...}",
            "<borrar> [<archivo>] {archivos...} (de|en|dentro de) <carpeta> {ruta}",
        ],
        comando=_rm,
        descripcion="Borra archivos para siempre, sin pasar por la papelera",
        ejemplos=[
            ("borrar notas.txt", "rm notas.txt"),
            ("elimina a.txt, b.txt y c.txt", "rm a.txt b.txt c.txt"),
            ('borra el archivo "foto vieja.jpg"', "rm 'foto vieja.jpg'"),
            ("quitar el fichero copia.tmp", "rm copia.tmp"),
            ("borrar notas.txt de la carpeta viejos", "rm viejos/notas.txt"),
        ],
        peligroso=True,
        aviso="Vas a borrar {archivos} para siempre (no van a la papelera)",
    ),
    Regla(
        id="archivos.borrar_extension",
        patrones=[
            "<borrar> <todo> [<archivo>] [<navegacion_ext>] {exts...}",
            "<borrar> <todo> [<archivo>|lo que hay] [<aqui>]",
        ],
        comando=_rm_extension,
        descripcion="Borra todos los archivos de un tipo (por ejemplo, los .tmp) que hay en esta carpeta",
        ejemplos=[
            ("borrar todos los .tmp", "rm *.tmp"),
            ("elimina todos los archivos .log", "rm *.log"),
            ("borrar todos los archivos con extensión .bak y .old", "rm *.bak *.old"),
        ],
        peligroso=True,
        aviso="Vas a borrar todos los archivos {exts} de esta carpeta, para siempre",
    ),
    Regla(
        id="archivos.borrar_carpeta",
        patrones=[
            "<borrar> <carpeta> {carpetas...}",
            "<borrar> <carpeta> {carpetas...} <archivos_con_todo>",
            "<borrar> {cosas...} <archivos_con_todo>",
            "<borrar> <carpeta>",
        ],
        comando=_rm_carpeta,
        descripcion="Borra una carpeta y todo lo que tiene dentro, para siempre",
        ejemplos=[
            ("borrar la carpeta fotos", "rm -r fotos"),
            ("elimina la carpeta proyecto con todo lo que tiene", "rm -r proyecto"),
            ("borrar las carpetas temporal y cache", "rm -r temporal cache"),
        ],
        peligroso=True,
        aviso="Vas a borrar la carpeta {carpetas} y TODO lo que contiene, para siempre",
    ),
    Regla(
        id="archivos.borrar_carpeta_vacia",
        patrones=[
            "<borrar> <carpeta> <archivos_vacio> {carpetas...}",
            "<borrar> <carpeta> {carpetas...} (que esta vacia|que estan vacias|vacia|vacias|si esta vacia)",
        ],
        comando=_rmdir,
        descripcion="Borra una carpeta vacía; si tiene algo dentro, no la borra",
        ejemplos=[
            ("borrar la carpeta vacía fotos", "rmdir fotos"),
            ("elimina la carpeta temporal si está vacía", "rmdir temporal"),
        ],
    ),
    Regla(
        id="archivos.vaciar",
        patrones=[
            "(vaciar|vacia|vacie|vaciame) " + _UNO_OPC + " {archivo}",
            "<borrar> [<todo>] contenido (de|del) " + _UNO_OPC + " {archivo}",
            "(dejar|deja|deje) " + _UNO_OPC + " {archivo} (vacio|vacia|en blanco)",
            "<borrar> <todo> lo que (hay|pone|tiene) (en|dentro de) " + _UNO + " {archivo}",
        ],
        comando=_vaciar,
        descripcion="Deja un archivo vacío: se pierde lo que tenía, pero el archivo sigue ahí",
        ejemplos=[
            ("vaciar registro.log", "> registro.log"),
            ("borrar todo el contenido de notas.txt", "> notas.txt"),
            ("deja el archivo errores.txt vacío", "> errores.txt"),
        ],
        peligroso=True,
        aviso="Vas a borrar todo lo que pone en {archivo}; el archivo quedará vacío",
    ),
    Regla(
        id="archivos.vaciar_carpeta",
        patrones=[
            "(vaciar|vacia|vacie|vaciame) <carpeta> {carpeta}",
            "<borrar> <todo> [lo que hay|contenido|<archivo>] (de|en|dentro de) <carpeta> {carpeta}",
            "<borrar> [<todo>] contenido (de|del) <carpeta> {carpeta}",
            "<borrar> <todo> lo que (hay|tiene) (en|dentro de) {carpeta}",
        ],
        comando=_vaciar_carpeta,
        descripcion="Borra lo que hay dentro de una carpeta, pero no la carpeta ni sus archivos ocultos",
        ejemplos=[
            ("vaciar la carpeta temporal", "rm -r temporal/*"),
            ("borrar todo lo que hay en la carpeta cache", "rm -r cache/*"),
            ("borrar el contenido de la carpeta descargas_viejas", "rm -r descargas_viejas/*"),
        ],
        peligroso=True,
        aviso="Vas a borrar TODO lo que hay dentro de {carpeta}, para siempre",
    ),
    # --- buscar (la de extensión va antes que la de nombre: desempata a su favor) ----
    Regla(
        id="archivos.buscar_extension",
        patrones=[
            "<buscar> [<todo>] (archivos|ficheros) (de tipo|tipo) {tipo} [<aqui>]",
            "<buscar> [<todo>] (archivos|ficheros) [<navegacion_ext>] {ext} [<aqui>]",
            "<buscar> [<todo>] (archivos|ficheros) [<navegacion_ext>] {ext} " + _EN_CARPETA,
            "<buscar> [<todo>] (archivos|ficheros) de {tipo} [<aqui>]",
            "<buscar> <todo> {ext} [<aqui>]",
            "<buscar> <todo> {ext} " + _EN_CARPETA,
            "donde (estan|hay) [<todo>] (archivos|ficheros) {ext}",
        ],
        comando=_find_extension,
        descripcion="Busca archivos por su extensión, aquí y en las subcarpetas (distingue mayúsculas)",
        ejemplos=[
            ("buscar archivos .py", "find . -name '*.py'"),
            ("busca todos los .pdf en documentos", "find ~/Documentos -name '*.pdf'"),
            ("buscar archivos de python", "find . -name '*.py'"),
            ("buscar los archivos terminados en .log", "find . -name '*.log'"),
        ],
    ),
    Regla(
        id="archivos.buscar_nombre",
        patrones=[
            "<buscar> {nombre}",
            "<buscar> " + _UNO + " {nombre} [<aqui>]",
            "<buscar> [<archivo>] <archivos_llamado> {nombre} [<aqui>]",
            "<buscar> " + _UNO + " {nombre} " + _EN_CARPETA,
            "<buscar> [<archivo>] <archivos_llamado> {nombre} " + _EN_CARPETA,
            "donde (esta|estan|anda|se encuentra) " + _UNO_OPC + " {nombre}",
        ],
        comando=_find_nombre,
        descripcion="Busca por nombre, aquí y en las subcarpetas, sin distinguir mayúsculas",
        ejemplos=[
            ("buscar notas.txt", "find . -iname notas.txt"),
            ("buscar archivos llamados informe", "find . -iname '*informe*'"),
            ("dónde está foto.png", "find . -iname foto.png"),
            ("busca el archivo notas.txt en documentos", "find ~/Documentos -iname notas.txt"),
        ],
    ),
    Regla(
        id="archivos.buscar_carpeta",
        patrones=[
            "<buscar> <carpeta> [<archivos_llamado>] {nombre} [<aqui>]",
            "<buscar> <carpeta> [<archivos_llamado>] {nombre} " + _EN_CARPETA,
            "donde (esta|estan) <carpeta> {nombre}",
        ],
        comando=_find_carpeta,
        descripcion="Busca solo carpetas por su nombre, aquí y en las subcarpetas, sin distinguir mayúsculas",
        ejemplos=[
            ("buscar la carpeta fotos", "find . -type d -iname '*fotos*'"),
            ("dónde está la carpeta proyecto", "find . -type d -iname '*proyecto*'"),
            ("buscar carpetas llamadas src en proyecto", "find proyecto -type d -iname '*src*'"),
        ],
    ),
    Regla(
        id="archivos.buscar_recientes",
        patrones=[
            "<buscar> [<archivo>] <archivos_modificados> <archivos_reciente> [<aqui>]",
            "<buscar> [<archivo>] <archivos_modificados> (en los ultimos|los ultimos|durante los ultimos|hace menos de|en) {dias:num} (dias|dia)",
            "<buscar> [<archivo>] <archivos_modificados> (en las ultimas|las ultimas|durante las ultimas|hace menos de) {horas:num} (horas|hora)",
            "<buscar> [<archivo>] <archivos_modificados> (esta|este|en la ultima|en el ultimo|la ultima|el ultimo|durante la ultima|durante el ultimo) {periodo}",
            "<buscar> <archivo> de hoy",
            "que <archivo> (he modificado|he cambiado|he tocado|he editado|he creado|se han modificado|han cambiado) <archivos_reciente>",
            "<ver> [<archivo>] <archivos_modificados> <archivos_reciente>",
        ],
        comando=_find_recientes,
        descripcion="Busca archivos (no carpetas) cambiados en las últimas 24 horas o en el plazo que digas",
        ejemplos=[
            ("buscar archivos modificados hoy", "find . -type f -mtime -1"),
            ("buscar archivos modificados en los últimos 7 días", "find . -type f -mtime -7"),
            ("qué archivos he cambiado hoy", "find . -type f -mtime -1"),
            ("buscar archivos modificados en las últimas 2 horas", "find . -type f -mmin -120"),
            ("busca archivos modificados esta semana", "find . -type f -mtime -7"),
        ],
    ),
    Regla(
        id="archivos.buscar_grandes",
        patrones=[
            "<buscar> [<archivo>] <archivos_grandes> [<aqui>]",
            "<buscar> [<archivo>] <archivos_mayores> {tam} [<aqui>]",
            "<buscar> [<archivo>] <archivos_mayores> {tam} {unidad} [<aqui>]",
            "que <archivo> (ocupan|pesan) mas de {tam} {unidad}",
        ],
        comando=_find_grandes,
        descripcion="Busca archivos que ocupan mucho: más de 100 megas, o más del tamaño que digas",
        ejemplos=[
            ("buscar archivos grandes", "find . -size +100M"),
            ("buscar archivos de más de 500 megas", "find . -size +500M"),
            ("busca archivos mayores de 1G", "find . -size +1G"),
        ],
    ),
    Regla(
        id="archivos.buscar_vacios",
        patrones=[
            "<buscar> [<archivo>|<carpeta>] <archivos_vacio> [<aqui>]",
            "<buscar> <archivo> y <carpeta> <archivos_vacio> [<aqui>]",
            "<ver> (<archivo>|<carpeta>) <archivos_vacio> [<aqui>]",
            "que (<archivo>|<carpeta>) (estan vacios|estan vacias|hay vacios|hay vacias) [<aqui>]",
        ],
        comando="find . -empty",
        descripcion="Busca archivos y carpetas vacíos, aquí y en las subcarpetas",
        ejemplos=[
            ("buscar archivos vacíos", "find . -empty"),
            ("buscar carpetas vacías", "find . -empty"),
        ],
    ),
    # --- información y tamaños -------------------------------------------------------
    Regla(
        id="archivos.info",
        patrones=[
            "[<ver>|<dime>] <archivos_info> (de|del|sobre) [<archivo>|<carpeta>] {archivo}",
            "[<ver>|<dime>] todo sobre [<archivo>|<carpeta>] {archivo}",
            "cuando (se modifico|se creo|se cambio|cambio|fue modificado|fue creado) [<archivo>|<carpeta>] {archivo}",
        ],
        comando=_stat,
        descripcion="Información de un archivo: tamaño, permisos, dueño y fechas de cambio",
        ejemplos=[
            ("información de notas.txt", "stat notas.txt"),
            ("ver los detalles del archivo foto.png", "stat foto.png"),
            ("cuándo se modificó notas.txt", "stat notas.txt"),
        ],
    ),
    Regla(
        id="archivos.tipo",
        patrones=[
            "[<dime>] que tipo de (<archivo>|<carpeta>|cosa) es {archivo}",
            "[<dime>] (de que tipo|que tipo|que clase de archivo|que clase) es " + _UNO_OPC + " {archivo}",
            "[<dime>|<ver>] tipo (de|del) [<archivo>] [de|del] {archivo}",
            "[<dime>|<ver>] formato (de|del) " + _UNO_OPC + " {archivo}",
            "[<dime>] que formato tiene " + _UNO_OPC + " {archivo}",
        ],
        comando=_file,
        descripcion="Dice qué tipo de archivo es mirando lo que tiene dentro, no su nombre",
        ejemplos=[
            ("qué tipo de archivo es foto.png", "file foto.png"),
            ("de qué tipo es datos", "file datos"),
            ("tipo de archivo de programa", "file programa"),
        ],
    ),
    Regla(
        id="archivos.ruta_completa",
        patrones=[
            "[<ver>|<dime>] ruta [completa|absoluta|entera|real] (de|del) [<archivo>|<carpeta>] {archivo}",
            "[<dime>] (donde|en que carpeta) (esta guardado|esta guardada|se guarda|esta exactamente) [<archivo>|<carpeta>] {archivo}",
        ],
        comando=_realpath,
        descripcion="Muestra la ruta completa de un archivo o carpeta, desde la raíz del sistema",
        ejemplos=[
            ("ruta completa de notas.txt", "realpath notas.txt"),
            ("dime la ruta absoluta de la carpeta fotos", "realpath fotos"),
            ("dónde está guardado notas.txt", "realpath notas.txt"),
        ],
    ),
    Regla(
        id="archivos.tamano",
        patrones=[
            "cuanto (ocupa|ocupan|pesa|pesan) [<archivo>|<carpeta>] {archivos...}",
            "[<ver>|<dime>] (tamano|peso|espacio que ocupa|espacio que ocupan|lo que ocupa|lo que ocupan|lo que pesa) (de|del) [<archivo>|<carpeta>] {archivos...}",
            "que (tamano|peso) (tiene|tienen) [<archivo>|<carpeta>] {archivos...}",
            "cuanto (ocupa|pesa) [<todo>] (<carpeta>|<aqui>|<carpeta> actual|<carpeta> en la que estoy)",
            "cuanto (ocupa|pesa) <todo> [lo que hay] [<aqui>]",
            "[<ver>|<dime>] (tamano|peso) (de|del) <carpeta> (actual|en la que estoy)",
        ],
        comando=_du,
        descripcion="Dice cuánto ocupa en total un archivo o carpeta, en kilos, megas o gigas",
        ejemplos=[
            ("cuánto ocupa fotos", "du -sh fotos"),
            ("tamaño de la carpeta proyecto", "du -sh proyecto"),
            ("cuánto pesa video.mp4", "du -sh video.mp4"),
            ("cuánto ocupa esta carpeta", "du -sh ."),
        ],
    ),
    Regla(
        id="archivos.tamanos_todo",
        patrones=[
            "que (ocupa|pesa|ocupan) mas [espacio] [<aqui>]",
            "[<dime>] que es lo que mas (ocupa|pesa|espacio ocupa) [espacio] [<aqui>]",
            "[<ver>|<dime>] (que|lo que) mas (ocupa|pesa|ocupan|espacio ocupa) [<aqui>]",
            "[<ver>|<dime>] (que|lo que|cuanto) (ocupa|pesa) cada (cosa|archivo|carpeta|uno|elemento) [<aqui>]",
            "[<ver>|<dime>] (tamano|peso|tamanos|pesos) de <todo> [lo que hay] [<aqui>]",
            "(que|lo que) (ocupa|pesa) mas (en|dentro de) [<carpeta>] {ruta}",
            "[<ver>|<dime>] (que|lo que) mas (ocupa|pesa) (en|dentro de) [<carpeta>] {ruta}",
        ],
        comando=_du_todo,
        descripcion="Dice cuánto ocupa cada cosa de la carpeta, de menor a mayor (sin los archivos ocultos)",
        ejemplos=[
            ("qué ocupa más espacio", "du -sh * | sort -h"),
            ("ver el tamaño de todo", "du -sh * | sort -h"),
            ("cuánto ocupa cada cosa", "du -sh * | sort -h"),
            ("qué ocupa más en Descargas", "du -sh ~/Descargas/* | sort -h"),
        ],
    ),
    # --- enlaces ---------------------------------------------------------------------
    Regla(
        id="archivos.enlace",
        patrones=[
            "<crear> <archivos_enlace> (a|de|hacia|para) [<archivo>|<carpeta>] {origen}",
            "<crear> <archivos_enlace> (a|de|hacia|para) [<archivo>|<carpeta>] {origen} (<archivos_llamado>|como) {enlace}",
            "(<crear>|poner|pon|ponme) <archivos_enlace> (a|de|hacia|para) [<archivo>|<carpeta>] {origen} (en|dentro de) [<carpeta>] {carpeta_destino}",
            "(enlazar|enlaza|enlace) [<archivo>|<carpeta>] {origen} (como|<archivos_llamado>) {enlace}",
            "(enlazar|enlaza|enlace) [<archivo>|<carpeta>] {origen} (en|dentro de) [<carpeta>] {carpeta_destino}",
        ],
        comando=_ln,
        descripcion="Crea un enlace (como un acceso directo) a un archivo o carpeta",
        ejemplos=[
            ("crear un enlace a notas.txt llamado atajo", "ln -s notas.txt atajo"),
            ("crear un acceso directo a proyecto en el escritorio", "ln -s ~/proyecto ~/Escritorio"),
            ("crear un enlace a /etc/hosts", "ln -s /etc/hosts"),
        ],
    ),
]
