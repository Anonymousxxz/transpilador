"""Reglas de la categoría «Comprimir y descomprimir».

Para descomprimir basta con decir "descomprimir X": el programa adecuado se
elige por la extensión (.zip → unzip, .tar.gz → tar, .7z → 7z...).
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

from ..citar import citar_ruta
from ..contexto import Contexto
from ..motor import Arg, ErrorTraduccion, Regla, definir_macros
from ..normalizar import normalizar

CATEGORIA = "comprimir"
TITULO = "Comprimir y descomprimir"
DESCRIPCION = "Crear y abrir archivos .zip, .tar.gz y similares."

definir_macros(
    {
        "comprimir_comprimir": [
            "comprimir", "comprime", "comprima", "comprimeme", "comprimelo", "comprimela",
            "empaquetar", "empaqueta", "empaquete", "zipear", "zipea",
            "comprimes", "me comprimes", "empaquetas", "me empaquetas",
        ],
        "comprimir_extraer": [
            "descomprimir", "descomprime", "descomprima", "descomprimeme", "descomprimelo",
            "descomprimela", "extraer", "extrae", "extraiga", "extraeme", "extraelo",
            "desempaquetar", "desempaqueta", "deszipear", "deszipea", "unzipear", "unzipea",
            "descomprimes", "me descomprimes", "extraes", "me extraes",
        ],
        "comprimir_zip": ["zip", ".zip", "archivo zip"],
        "comprimir_targz": ["tar.gz", ".tar.gz", "tgz", ".tgz", "targz", "tar gz", "tar"],
        "comprimir_comprimido": [
            "zip", "comprimido", "archivo comprimido", "rar", "tar", "tar.gz", "tgz", "7z",
        ],
        "comprimir_llamado": ["llamado", "llamada", "que se llame", "con nombre", "de nombre"],
        "comprimir_contrasena": ["contrasena", "clave", "password", "contrasenas"],
        "comprimir_sin_extraer": [
            "sin descomprimir", "sin descomprimirlo", "sin descomprimirla", "sin extraer",
            "sin extraerlo", "sin extraerla", "sin abrir", "sin abrirlo", "sin abrirla",
        ],
    }
)

# Tipos de comprimido según la extensión (las largas primero: .tar.gz antes que .gz).
_TIPOS = [
    (".tar.gz", "tar"), (".tgz", "tar"), (".tar.xz", "tar"), (".txz", "tar"),
    (".tar.bz2", "tar"), (".tbz2", "tar"), (".tbz", "tar"), (".tar", "tar"),
    (".zip", "zip"), (".gz", "gz"), (".bz2", "bz2"), (".xz", "xz"), (".7z", "7z"), (".rar", "rar"),
]
_EXTENSIONES = frozenset(extension for extension, _ in _TIPOS)
_CONOZCO = ".zip, .tar.gz, .tgz, .tar.xz, .tar.bz2, .tar, .gz, .7z y .rar"

# Cómo se crea cada formato según la extensión del nombre que se pide.
_CREAR = [
    (".tar.gz", "tar -czvf"), (".tgz", "tar -czvf"),
    (".tar.xz", "tar -cJvf"), (".txz", "tar -cJvf"),
    (".tar.bz2", "tar -cjvf"), (".tbz2", "tar -cjvf"),
    (".tar", "tar -cvf"), (".zip", "zip -r"), (".7z", "7z a"),
]

# Palabras que, sueltas entre las cosas a comprimir, indican que no se entendió la frase.
_PALABRAS_SUELTAS = frozenset(["en", "como", "con", "a", "al", "de", "del", "para", "llamado", "zip", "tar"])


def _ruta_real(ruta: Any, ctx: Contexto) -> str:
    texto = str(ruta)
    if texto == "~" or texto.startswith("~/"):
        texto = ctx.home + texto[1:]
    return os.path.join(ctx.cwd, texto)


def _es_carpeta(ruta: Any, ctx: Contexto) -> bool:
    try:
        return os.path.isdir(_ruta_real(ruta, ctx))
    except (OSError, ValueError):
        return False


def _tipo(nombre: Any) -> Optional[str]:
    minusculas = str(nombre).lower()
    for extension, tipo in _TIPOS:
        if minusculas.endswith(extension):
            return tipo
    return None


def _buscar_por_extension(extension: str, ctx: Contexto) -> Arg:
    """Para "descomprimir .zip": el único archivo con esa extensión en la carpeta."""
    try:
        nombres = os.listdir(ctx.cwd)
    except OSError:
        nombres = []
    candidatos = sorted(
        n for n in nombres if n.lower().endswith(extension.lower()) and os.path.isfile(os.path.join(ctx.cwd, n))
    )
    if not candidatos:
        raise ErrorTraduccion("No hay ningún archivo %s en esta carpeta." % extension)
    if len(candidatos) > 1:
        raise ErrorTraduccion(
            "Hay varios archivos %s: %s. Dime cuál, por ejemplo: descomprimir %s"
            % (extension, ", ".join(candidatos), candidatos[0])
        )
    return Arg(candidatos[0])


def _comprimido(v: Dict[str, Any], ctx: Contexto) -> Tuple[Any, str]:
    """Devuelve ``(archivo, tipo)`` del comprimido que se quiere abrir."""
    archivo = v["archivo"]
    if not archivo.citado and str(archivo).lower() in _EXTENSIONES:
        archivo = _buscar_por_extension(str(archivo), ctx)  # ".zip" = el único .zip de aquí
    tipo = _tipo(archivo)
    if tipo is None:
        raise ErrorTraduccion("No sé abrir «%s»: conozco %s." % (archivo, _CONOZCO))
    return archivo, tipo


def _base(cosa: Any, ctx: Contexto) -> str:
    """Nombre para el comprimido a partir de lo que se comprime: fotos/ → fotos."""
    texto = str(cosa).rstrip("/")
    if texto in ("", ".", ".."):
        return os.path.basename(os.path.normpath(_ruta_real(texto or ".", ctx))) or "comprimido"
    if any(c in texto for c in "*?["):
        return "comprimido"
    nombre = os.path.basename(texto)
    if not _es_carpeta(texto, ctx):
        raiz, extension = os.path.splitext(nombre)
        if raiz and extension:
            nombre = raiz  # notas.txt → notas.zip
    return nombre or "comprimido"


def _cosas(v: Dict[str, Any]) -> List[Any]:
    cosas = v.get("cosas") or [Arg(".")]
    for cosa in cosas:
        if not getattr(cosa, "citado", False) and normalizar(str(cosa)) in _PALABRAS_SUELTAS:
            raise ErrorTraduccion(
                "No he entendido qué quieres comprimir. Ejemplos: comprimir fotos · comprimir fotos en vacaciones.zip"
            )
    return cosas


def _nombre(v: Dict[str, Any], ctx: Contexto, cosas: List[Any], extension: str) -> Arg:
    """Nombre del comprimido: el que se ha dicho, o uno sacado de lo que se comprime."""
    base = _base(cosas[0], ctx) if len(cosas) == 1 else "comprimido"
    if "carpeta_destino" in v:  # "en la carpeta backup" → backup/fotos.zip
        return Arg(os.path.join(str(v["carpeta_destino"]), base + extension), citado=v["carpeta_destino"].citado)
    if "destino" not in v:
        return Arg(base + extension)
    destino = v["destino"]
    if _es_carpeta(destino, ctx):
        return Arg(os.path.join(str(destino), base + extension))  # "en Descargas" → Descargas/fotos.zip
    if str(destino).lower().endswith(extension):
        return destino
    return Arg(str(destino) + extension, citado=destino.citado)


def _orden(creador: str, nombre: Arg, cosas: List[Any]) -> str:
    partes = [creador, citar_ruta(nombre)]
    if creador.startswith("tar") and [str(c) for c in cosas] == ["."]:
        partes.append("--exclude=" + citar_ruta(os.path.basename(str(nombre))))  # no meterse a sí mismo
    partes.extend(citar_ruta(c) for c in cosas)
    return " ".join(partes)


def _comprimir_como(creador: str, extension: str):
    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        cosas = _cosas(v)
        return _orden(creador, _nombre(v, ctx, cosas, extension), cosas)

    return generar


def _comprimir_con_nombre(v: Dict[str, Any], ctx: Contexto) -> str:
    cosas = _cosas(v)
    destino = str(v["destino"]).lower()
    for extension, creador in _CREAR:
        if destino.endswith(extension):
            return _orden(creador, _nombre(v, ctx, cosas, extension), cosas)
    if destino.endswith(".rar"):
        raise ErrorTraduccion("No se pueden crear .rar con programas libres. Usa .zip o .7z, por ejemplo: comprimir fotos en fotos.zip")
    if destino.endswith((".gz", ".bz2", ".xz")):
        raise ErrorTraduccion("Ese formato es para un solo archivo. Prueba: comprimir notas.txt en .gz, o usa .tar.gz")
    return _orden("zip -r", _nombre(v, ctx, cosas, ".zip"), cosas)  # sin extensión: .zip


def _gzip(v: Dict[str, Any], ctx: Contexto) -> str:
    archivo = v["archivo"]
    if _es_carpeta(archivo, ctx):
        raise ErrorTraduccion("El formato .gz solo sirve para archivos sueltos. Para una carpeta: comprimir %s en .tar.gz" % archivo)
    return "gzip -k " + citar_ruta(archivo)


_DESCOMPRIMIR = {
    "zip": "unzip %s",
    "tar": "tar -xf %s",
    "gz": "gunzip %s",
    "bz2": "bunzip2 %s",
    "xz": "unxz %s",
    "7z": "7z x %s",
    "rar": "unrar x %s",
}


def _descomprimir(v: Dict[str, Any], ctx: Contexto) -> str:
    archivo, tipo = _comprimido(v, ctx)
    return _DESCOMPRIMIR[tipo] % citar_ruta(archivo)


def _descomprimir_en(v: Dict[str, Any], ctx: Contexto) -> str:
    archivo, tipo = _comprimido(v, ctx)
    origen, destino = citar_ruta(archivo), citar_ruta(v["destino"])
    if tipo == "zip":
        return "unzip %s -d %s" % (origen, destino)
    if tipo == "tar":
        return "mkdir -p %s && tar -xf %s -C %s" % (destino, origen, destino)  # -C necesita que exista
    if tipo == "7z":
        return "7z x %s -o%s" % (origen, destino)  # -o va pegado a la carpeta
    if tipo == "rar":
        return "unrar x %s %s" % (origen, destino if destino.endswith("/") else destino + "/")
    raise ErrorTraduccion(
        "Un .%s guarda un solo archivo: descomprímelo aquí (descomprimir %s) y luego muévelo." % (tipo, archivo)
    )


_LISTAR = {"zip": "unzip -l %s", "tar": "tar -tf %s", "7z": "7z l %s", "rar": "unrar l %s", "gz": "gzip -l %s", "xz": "xz -l %s"}


def _listar(v: Dict[str, Any], ctx: Contexto) -> str:
    archivo, tipo = _comprimido(v, ctx)
    if tipo not in _LISTAR:
        raise ErrorTraduccion("Un .bz2 guarda un solo archivo, se llama igual pero sin el .bz2.")
    return _LISTAR[tipo] % citar_ruta(archivo)


_QUE = "[<carpeta>|<archivo>]"
_ESTO = "(<todo>|<carpeta>|<carpeta> actual|<todo> <aqui>|<aqui>)"

REGLAS: List[Regla] = [
    Regla(
        id="comprimir.zip",
        patrones=[
            "<comprimir_comprimir> %s {cosas...}" % _QUE,
            "<comprimir_comprimir> %s {cosas...} (en|a|como) <comprimir_zip>" % _QUE,
            "<comprimir_comprimir> %s {cosas...} (en|a|como) <comprimir_zip> <comprimir_llamado> {destino}" % _QUE,
            "<comprimir_comprimir> %s {cosas...} <comprimir_llamado> {destino}" % _QUE,
            "<comprimir_comprimir> %s {cosas...} [en zip] (en|dentro de) <carpeta> {carpeta_destino}" % _QUE,
            "<crear> <comprimir_zip> (con|de) %s {cosas...}" % _QUE,
            "<crear> <comprimir_zip> <comprimir_llamado> {destino} (con|de) %s {cosas...}" % _QUE,
            "<comprimir_comprimir> %s" % _ESTO,
            "<comprimir_comprimir> %s (en|a|como) <comprimir_zip>" % _ESTO,
        ],
        comando=_comprimir_como("zip -r", ".zip"),
        descripcion="Comprime archivos o carpetas en un .zip, con todo lo que tienen dentro",
        ejemplos=[
            ("comprimir fotos", "zip -r fotos.zip fotos"),
            ("comprime la carpeta proyecto en zip", "zip -r proyecto.zip proyecto"),
            ("crea un zip con notas.txt y foto.png", "zip -r comprimido.zip notas.txt foto.png"),
            ("comprime fotos en un zip llamado vacaciones", "zip -r vacaciones.zip fotos"),
        ],
    ),
    Regla(
        id="comprimir.tar_gz",
        patrones=[
            "<comprimir_comprimir> %s {cosas...} (en|a|como|con) <comprimir_targz>" % _QUE,
            "<comprimir_comprimir> %s {cosas...} (en|a|como) <comprimir_targz> <comprimir_llamado> {destino}" % _QUE,
            "<comprimir_comprimir> %s {cosas...} (en|a|como|con) <comprimir_targz> (en|dentro de) <carpeta> {carpeta_destino}" % _QUE,
            "<crear> <comprimir_targz> (con|de) %s {cosas...}" % _QUE,
            "<comprimir_comprimir> %s (en|a|como|con) <comprimir_targz>" % _ESTO,
        ],
        comando=_comprimir_como("tar -czvf", ".tar.gz"),
        descripcion="Comprime archivos o carpetas en un .tar.gz y va mostrando cada archivo que mete",
        ejemplos=[
            ("comprimir fotos en tar.gz", "tar -czvf fotos.tar.gz fotos"),
            ("comprime la carpeta web con tar", "tar -czvf web.tar.gz web"),
        ],
    ),
    Regla(
        id="comprimir.con_nombre",
        patrones=[
            "<comprimir_comprimir> %s {cosas...} (en|como|a) {destino}" % _QUE,
            "<crear> (comprimido|archivo comprimido) [<comprimir_llamado>] {destino} (con|de) %s {cosas...}" % _QUE,
        ],
        comando=_comprimir_con_nombre,
        descripcion="Comprime con el nombre que digas; el formato sale de la extensión (.zip, .tar.gz...)",
        ejemplos=[
            ("comprimir fotos en vacaciones.zip", "zip -r vacaciones.zip fotos"),
            ("comprime proyecto como copia.tar.gz", "tar -czvf copia.tar.gz proyecto"),
            ("comprimir documentos en copia.7z", "7z a copia.7z documentos"),
        ],
    ),
    Regla(
        id="comprimir.zip_contrasena",
        patrones=[
            "<comprimir_comprimir> %s {cosas...} con <comprimir_contrasena>" % _QUE,
            "<comprimir_comprimir> %s {cosas...} (en|a) <comprimir_zip> con <comprimir_contrasena>" % _QUE,
            "<crear> <comprimir_zip> con <comprimir_contrasena> (con|de) %s {cosas...}" % _QUE,
        ],
        comando=_comprimir_como("zip -er", ".zip"),
        descripcion="Comprime en un .zip con contraseña (te la pide); ojo: el cifrado de los .zip es flojo",
        ejemplos=[
            ("comprimir secretos con contraseña", "zip -er secretos.zip secretos"),
            ("comprime fotos en zip con clave", "zip -er fotos.zip fotos"),
        ],
    ),
    Regla(
        id="comprimir.gzip",
        patrones=[
            "<comprimir_comprimir> [<archivo>] {archivo} con (gzip|gz)",
            "<comprimir_comprimir> [<archivo>] {archivo} (en|a|como) (gz|.gz|gzip)",
        ],
        comando=_gzip,
        descripcion="Comprime un solo archivo en .gz y conserva el original",
        ejemplos=[
            ("comprimir registro.log con gzip", "gzip -k registro.log"),
            ("comprime datos.csv en gz", "gzip -k datos.csv"),
        ],
    ),
    Regla(
        id="comprimir.descomprimir",
        patrones=[
            "<comprimir_extraer> [<comprimir_comprimido>|<archivo>] {archivo} [<aqui>]",
            "(sacar|saca|saque) [<todo>] [lo que hay|<archivo>] de <comprimir_comprimido> {archivo}",
        ],
        comando=_descomprimir,
        descripcion="Descomprime archivos .zip, .tar.gz, .7z, .rar y otros; el formato sale de la extensión",
        ejemplos=[
            ("descomprimir fotos.zip", "unzip fotos.zip"),
            ("descomprime copia.tar.gz", "tar -xf copia.tar.gz"),
            ("extrae notas.txt.gz", "gunzip notas.txt.gz"),
            ("descomprimir el archivo programa.7z", "7z x programa.7z"),
            ("descomprimir libro.rar", "unrar x libro.rar"),
        ],
    ),
    Regla(
        id="comprimir.descomprimir_en",
        patrones=[
            "<comprimir_extraer> [<comprimir_comprimido>|<archivo>] {archivo} (en|dentro de|a) [<carpeta>] {destino}",
        ],
        comando=_descomprimir_en,
        descripcion="Descomprime dentro de la carpeta que digas",
        ejemplos=[
            ("descomprimir fotos.zip en la carpeta vacaciones", "unzip fotos.zip -d vacaciones"),
            ("extrae copia.tar.gz en restaurado", "mkdir -p restaurado && tar -xf copia.tar.gz -C restaurado"),
        ],
    ),
    Regla(
        id="comprimir.listar",
        patrones=[
            "<ver> [que hay|contenido|<archivo>] (dentro de|de|en) <comprimir_comprimido> {archivo}",
            "<ver> [que hay|contenido|<archivo>] (dentro de|de|en) [<archivo>] {archivo} <comprimir_sin_extraer>",
            "<ver> {archivo} <comprimir_sin_extraer>",
            "que (hay|tiene|contiene) (dentro de|en) <comprimir_comprimido> {archivo}",
            "que (hay|tiene|contiene) [dentro de|en] {archivo} <comprimir_sin_extraer>",
        ],
        comando=_listar,
        descripcion="Muestra lo que hay dentro de un comprimido sin sacarlo",
        ejemplos=[
            ("ver el contenido del zip fotos.zip", "unzip -l fotos.zip"),
            ("qué hay en copia.tar.gz sin descomprimir", "tar -tf copia.tar.gz"),
        ],
    ),
]
