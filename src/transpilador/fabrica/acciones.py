"""Las acciones que saben hacer las herramientas y cómo se reconocen en un pedido.

Cada :class:`Accion` tiene:

* sus *reglas*: expresiones que, si aparecen en el trozo del pedido, suman
  puntos (un verbo o un nombre claro suman 3, lo que solo lo apoya suma 1 o 2);
  con 3 puntos se entiende que se pide esa acción,
* sus *reglas en contra*: si aparecen, no es esa acción («copia de seguridad»
  no es copiar sin más),
* cómo se leen sus datos en la frase (carpetas, tipos de archivo, textos entre
  comillas, umbrales...) y qué preguntar a la persona si falta algo,
* el paso de :mod:`.pasos` que la hace y una frase que explica qué hace.

Todo son reglas escritas a mano: no hay ningún modelo ni servicio de fuera.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import lectura as L
from .lectura import NUMERO, P, Frase

__all__ = ["ACCIONES", "Accion", "Ajuste", "accion", "bonito"]

Valores = Dict[str, Any]


@dataclass(frozen=True)
class Ajuste:
    pregunta: str
    tipo: str = "texto"


@dataclass
class Accion:
    clave: str
    paso: str
    #: Lo que hace, para la ayuda («Organizar archivos por tipo o fecha»).
    titulo: str
    #: «fuente» (de donde salen los datos), «filtro», «medida», «accion» o «salida».
    papel: str
    reglas: List[Tuple[str, int]]
    leer: Callable[[Frase, Dict[str, Any]], Valores]
    explicar: Callable[[Valores], str]
    entra: str = "nada"  # «archivos», «lineas» o «nada»
    sale: str = "igual"  # «archivos», «filas», «medida», «texto», «lineas» o «igual»
    ajustes: Dict[str, Ajuste] = field(default_factory=dict)
    obligatorios: Tuple[str, ...] = ()
    contra: Tuple[str, ...] = ()
    archivo: str = "herramienta"
    #: Cambia cosas (mueve, borra, apaga...): la prueba sin terminal se hace en simulacro.
    cambia: bool = False
    #: Hace algo que no se puede deshacer (pregunta antes, salvo con --si).
    peligrosa: bool = False
    #: El modo que pide si no se dice otro («cada» para lo que se vigila) y cada cuánto.
    modo: str = ""
    intervalo: int = 0
    ejemplos: Tuple[str, ...] = ()
    categoria: str = ""

    def __post_init__(self) -> None:
        self._reglas = [(L.patron(r), peso) for r, peso in self.reglas]
        self._contra = [L.patron(r) for r in self.contra]

    def puntos(self, frase: Frase) -> Tuple[int, Optional[Tuple[int, int]]]:
        """(puntos, dónde está lo más claro) de esta acción en la frase."""
        if any(r.search(frase.n) for r in self._contra):
            return 0, None
        total = 0
        mejor: Optional[Tuple[int, int, int]] = None
        for regla, peso in self._reglas:
            m = regla.search(frase.n)
            if m:
                total += peso
                if mejor is None or peso > mejor[0]:
                    mejor = (peso, m.start(), m.end())
        return total, (mejor[1], mejor[2]) if mejor else None


# ======================================================================
# Verbos: todas las formas con las que se pide algo
# ======================================================================
_CLITICOS = ("", "me", "te", "lo", "la", "los", "las", "le", "les", "nos", "melo", "mela", "melos", "melas", "selo",
             "sela", "selos", "selas")


#: Formas que también son palabras corrientes («una» de unir, «lista» de listar).
_NO_SON_VERBOS = {"una", "unas", "lista", "listas", "sale", "nada", "toma", "como", "vela", "velas", "cara", "pasa"}


def formas(infinitivo: str, *irregulares: str) -> List[str]:
    """«organizar» → organiza, organice, organizar, organizando, organizalos, organizados...

    Los ``irregulares`` son raíces que cambian («muev» para «mover»: mueve, mueva, muévelo).
    """
    raiz, final = infinitivo[:-2], infinitivo[-2:]
    salida = set()
    if final == "ar":
        if raiz.endswith("c"):
            subj = raiz[:-1] + "qu"
        elif raiz.endswith("g"):
            subj = raiz + "u"
        elif raiz.endswith("z"):
            subj = raiz[:-1] + "c"
        else:
            subj = raiz
        bases = [raiz + "a", infinitivo, raiz + "ando", subj + "e"]
        salida |= {raiz + "ado", raiz + "ados", raiz + "ada", raiz + "adas", subj + "en", raiz + "an", raiz + "ad",
                   raiz + "amos", raiz + "aras", raiz + "ara", subj + "es"}
    else:
        vocal = "i" if final == "ir" else "e"
        bases = [raiz + "e", infinitivo, raiz + "iendo", raiz + "a"]
        salida |= {raiz + "ido", raiz + "idos", raiz + "ida", raiz + "idas", raiz + "en", raiz + "an", raiz + vocal + "d",
                   raiz + "as"}
    for irregular in irregulares:
        bases += [irregular + "e", irregular + "a"]
        salida |= {irregular + "en", irregular + "an", irregular + "es", irregular + "as"}
    for base in bases:
        for cl in _CLITICOS:
            salida.add(base + cl)
    return sorted(salida - _NO_SON_VERBOS, key=len, reverse=True)


#: Todas las formas de verbo que salen en las reglas (para saber si un trozo de pedido tiene verbo).
VERBOS: set = set()


def V(*verbos: str) -> str:
    """Una regla que encuentra cualquiera de esos verbos, en cualquiera de sus formas."""
    todas: List[str] = []
    for verbo in verbos:
        partes = verbo.split("/")
        if partes[0].endswith(("ar", "er", "ir")):
            todas.extend(formas(partes[0], *partes[1:]))
        else:
            todas.extend(partes)
    VERBOS.update(todas)
    return r"\b(?:%s)\b" % "|".join(sorted(set(todas), key=len, reverse=True))


_ARCH = r"(?:archivos?|ficheros?|documentos?|fotos?|imagenes|videos?|canciones|pdfs?|cosas|elementos)"
_FOLDER = (r"(?:\ue003\ue000*|\ue001\ue000*|(?:la )?carpeta|el directorio|descargas|documentos|escritorio|imagenes|fotos"
           r"|musica|videos|temporales)")
_PROGRAMAS = (
    "chrome|google chrome|chromium|firefox|edge|safari|opera|brave|spotify|discord|steam|zoom|teams|skype|slack|telegram"
    "|whatsapp|signal|vlc|obs|word|excel|powerpoint|outlook|thunderbird|libreoffice|code|vscode|visual studio code"
    "|notepad|bloc de notas|gimp|blender|minecraft|calculadora|terminal|explorador|navegador|editor|dropbox|onedrive"
)


# ======================================================================
# Cómo se dicen las cosas en la explicación
# ======================================================================
_NOMBRES_DE_CARPETA = {"descargas": "Descargas", "documentos": "Documentos", "escritorio": "el Escritorio",
                       "imagenes": "Imágenes", "musica": "Música", "videos": "Vídeos",
                       "temporales": "la carpeta de archivos temporales", "personal": "tu carpeta personal",
                       "aqui": "la carpeta desde donde la pongas en marcha"}


def bonito(valor: Any, tipo: str = "texto") -> str:
    """Un valor como se diría: «descargas» → «Descargas»; [".pdf"] → «.pdf»; 104857600 → «100 MB»."""
    if valor in (None, "", []):
        return "(la que elijas)" if tipo == "carpeta" else "(lo que elijas)"
    if tipo == "carpeta":
        return _NOMBRES_DE_CARPETA.get(str(valor).lower(), "«%s»" % valor)
    if tipo == "tamano":
        from .base import tamano_legible
        return tamano_legible(valor)
    if tipo == "extensiones":
        nombres = {"imagenes": "fotos", "videos": "vídeos", "musica": "música", "documentos": "documentos",
                   "comprimidos": "comprimidos", "programas": "programas", "codigo": "código"}
        return ", ".join(nombres.get(v, v) for v in valor)
    return str(valor)


def _cond(v: Valores, unidad: str = "%") -> str:
    if v.get("umbral") in (None, ""):
        return ""
    palabras = {"mas": "pasa de", "menos": "baja de", "minimo": "llega a", "maximo": "no pasa de"}
    return " y comprueba si %s %g%s" % (palabras.get(v.get("_sentido"), "pasa de"), float(v["umbral"]), unidad)


# ======================================================================
# Lectores que usan varias acciones
# ======================================================================
def _umbral(frase: Frase, defecto: Optional[float], sentido_defecto: str, palabras_alto: str, palabras_bajo: str) -> Valores:
    valor, sentido, _ = L.umbral(frase)
    if valor is not None:
        return {"umbral": valor, "_sentido": sentido}
    if palabras_bajo and frase.buscar(r"\b(?:%s)\b" % palabras_bajo):
        return {"umbral": defecto if sentido_defecto == "menos" else defecto, "_sentido": "menos"} if defecto is not None else {}
    if palabras_alto and frase.buscar(r"\b(?:%s)\b" % palabras_alto):
        return {"umbral": defecto, "_sentido": "mas"} if defecto is not None else {}
    return {}


def _primero(lista: List[str]) -> Optional[str]:
    return lista[0] if lista else None


def _texto_tras(frase: Frase, regla: str) -> Optional[str]:
    """El texto original que va después de la regla (hasta el final del trozo), sin signos sueltos."""
    m = frase.buscar(regla)
    if not m:
        return None
    texto = frase.texto(m.end(), len(frase.original)).strip(" .,;:!¡?¿")
    return texto or None


def _con_mayuscula(texto: Optional[str]) -> Optional[str]:
    return texto[:1].upper() + texto[1:] if texto else texto


# ----------------------------------------------------------------- archivos
#: Palabras que van detrás de «los pdf de...» y no son una carpeta.
_NO_ES_CARPETA_SUELTA = {
    "mas", "menos", "hoy", "ayer", "antes", "hace", "tipo", "texto", "nombre", "tamano", "fecha", "todo", "todos", "todas",
    "cada", "esta", "este", "estos", "estas", "ese", "esa", "esos", "esas", "aqui", "otro", "otra", "otros", "otras",
    "dentro", "fuera", "nuevo", "nueva", "nuevos", "nuevas", "una", "uno", "dos", "tres", "manera", "forma", "modo",
    "golpe", "repente", "momento", "vez", "veces", "semana", "mes", "ano", "dia", "dias", "semanas", "meses", "anos",
    "hora", "horas", "minutos", "segundos", "red", "internet", "web", "pagina", "correo", "verdad", "ahora", "siempre",
    "nada", "algo", "ellos", "ellas", "eso", "esto", "cualquier", "alli", "ahi", "donde", "cuando", "como", "que",
    "golpe", "uno", "mio", "mia", "tuyo", "tuya", "trabajo", "clase",
}


def leer_seleccion(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    """La carpeta y los filtros de los archivos: «los pdf de descargas de más de 30 días»."""
    v: Valores = {}
    origen, _ = L.origen_y_destino(frase, con_destino=bool(ctx.get("con_destino")))
    tipos, sitios = L.tipos(frase)
    nombrados = [a for a in L.archivos_nombrados(frase) if os.path.splitext(a)[1] and not a.endswith(("/", "\\"))]
    if origen is not None and not origen.preposicion and origen.articulo in ("los", "las") \
            and origen.valor in L._TAMBIEN_TIPOS:
        # «las fotos de vacaciones»: «las fotos» es la clase de archivo y «vacaciones», la carpeta
        m = re.match(r"\s+(?:de|del)\s+(?P<x>[a-z\u00f1][\w\-]{2,})(?![\w\ue000])", frase.n[origen.fin:])
        if m and m.group("x") not in _NO_ES_CARPETA_SUELTA and m.group("x") not in L.TIPOS_DE_ARCHIVO \
                and m.group("x") not in VERBOS:
            v["carpeta"] = frase.texto(origen.fin + m.start("x"), origen.fin + m.end("x"))
            origen = None
    if "carpeta" in v:
        pass
    elif origen is not None:
        v["carpeta"] = origen.valor
        if any(origen.inicio <= a < origen.fin for a, _ in sitios):
            # «organiza los documentos»: «los documentos» es la carpeta, no la clase de archivo
            tipos = [t for t in tipos if t != origen.valor]
    elif nombrados and not ctx.get("no_nombrados"):
        carpeta, nombre = os.path.split(nombrados[0])
        v["carpeta"] = carpeta or "aqui"
        v["nombre"] = nombre
    elif sitios:
        # «los csv de ventas»: lo que va detrás de la clase de archivo, con «de», es una carpeta
        fin = max(f for _, f in sitios)
        m = re.match(r"\s+(?:de|del|en)\s+(?:la\s+|el\s+)?(?P<x>[a-z\u00f1][\w\-]{2,})(?![\w\ue000])", frase.n[fin:])
        if m and m.group("x") not in _NO_ES_CARPETA_SUELTA and m.group("x") not in L.TIPOS_DE_ARCHIVO \
                and m.group("x") not in VERBOS:
            v["carpeta"] = frase.texto(fin + m.start("x"), fin + m.end("x"))
    if tipos:
        v["extensiones"] = tipos
    if frase.buscar(r"\b(?:subcarpetas|recursivamente|en todas las carpetas|dentro de las carpetas|incluidas las carpetas|y sus carpetas|todo lo que hay dentro)\b"):
        v["subcarpetas"] = True
    elif frase.buscar(r"\bsin (?:las )?subcarpetas\b|\bsolo (?:en )?(?:esa|la) carpeta\b"):
        v["subcarpetas"] = False
    v.update(L.antiguedad(frase))
    v.update(L.tamanos(frase))
    nombre = L.nombre_de_archivo(frase)
    if nombre:
        v["nombre"] = nombre
    if frase.buscar(r"\b(?:archivos|ficheros) vacios\b|\bvacios\b(?! de)"):
        v["_vacios"] = True
    return v


def _explicar_seleccion(v: Valores) -> str:
    partes = ["los archivos"]
    if v.get("extensiones"):
        partes = ["los archivos (%s)" % bonito(v["extensiones"], "extensiones")]
    if v.get("_nuevos"):
        partes.append("nuevos que llegan a %s" % bonito(v.get("carpeta"), "carpeta"))
    else:
        partes.append("de %s" % bonito(v.get("carpeta"), "carpeta"))
    if v.get("subcarpetas"):
        partes.append("(y sus subcarpetas)")
    filtros = []
    if v.get("nombre"):
        filtros.append("cuyo nombre es o contiene «%s»" % v["nombre"])
    if v.get("mas_de_dias"):
        filtros.append("de más de %g días" % v["mas_de_dias"])
    if v.get("menos_de_dias"):
        filtros.append("de menos de %g días" % v["menos_de_dias"])
    if v.get("mayor_que"):
        filtros.append("de más de %s" % bonito(v["mayor_que"], "tamano"))
    if v.get("menor_que"):
        filtros.append("de menos de %s" % bonito(v["menor_que"], "tamano"))
    if v.get("_vacios"):
        filtros.append("vacíos")
    return "Mira " + " ".join(partes) + ((", " + ", ".join(filtros)) if filtros else "")


def _destino(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    _, destino = L.origen_y_destino(frase, con_destino=True)
    return {"destino": destino.valor if destino is not None else None}


def _destino_si_hay(frase: Frase) -> Valores:
    _, destino = L.origen_y_destino(frase, con_destino=True)
    return {"destino": destino.valor} if destino is not None else {}


def _carpeta_de(frase: Frase) -> Valores:
    origen, _ = L.origen_y_destino(frase, con_destino=False)
    return {"carpeta": origen.valor if origen is not None else None}


def _leer_renombrar(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    textos = L.comillas(frase)
    v: Valores = {}
    if frase.buscar(r"\bfecha|\bdia\b"):
        v["_forma"] = "fecha"
    elif frase.buscar(r"\bnumer|\bnumero|\bcontador|\b001\b"):
        v["_forma"] = "numerar"
        if textos:
            v["texto"] = textos[0]
    elif frase.buscar(r"\bminusculas\b"):
        v["_forma"] = "minusculas"
    elif frase.buscar(r"\bmayusculas\b"):
        v["_forma"] = "mayusculas"
    elif frase.buscar(r"\bespacios\b|\bguion(?:es)? bajos?\b"):
        v["_forma"] = "sin_espacios"
    elif frase.buscar(r"\btildes\b|\bacentos\b"):
        v["_forma"] = "sin_tildes"
    elif textos and len(textos) >= 2 or frase.buscar(r"\bpor %s" % P):
        v["_forma"] = "reemplazar"
        v["texto"] = textos[0] if textos else ""
        v["por"] = textos[1] if len(textos) > 1 else ""
    elif frase.buscar(r"\b(?:delante|al principio|antes del nombre|prefijo|al inicio|al comienzo)\b"):
        v["_forma"] = "prefijo"
        v["texto"] = textos[0] if textos else None
    elif frase.buscar(r"\b(?:detras|al final|despues del nombre|sufijo)\b"):
        v["_forma"] = "sufijo"
        v["texto"] = textos[0] if textos else None
    else:
        v["_forma"] = "fecha"
    return v


_FORMAS_RENOMBRAR = {"fecha": "les pone delante la fecha", "numerar": "los numera (001, 002...)",
                     "minusculas": "los pone en minúsculas", "mayusculas": "los pone en mayúsculas",
                     "sin_espacios": "cambia los espacios por guiones bajos", "sin_tildes": "les quita las tildes",
                     "prefijo": "les pone delante un texto", "sufijo": "les pone detrás un texto",
                     "reemplazar": "cambia un texto por otro"}


def _leer_organizar(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    v: Valores = {"_por": "tipo"}
    if frase.buscar(r"\bpor (?:la )?(?:fecha|fechas|mes|meses|ano|anos|dia|dias)\b|\bpor cuando\b"):
        v["_por"] = "fecha"
    elif frase.buscar(r"\bpor (?:la |su )?extension(?:es)?\b"):
        v["_por"] = "extension"
    elif frase.buscar(r"\bpor (?:el |su )?tamano\b|\bpor lo que ocupan\b"):
        v["_por"] = "tamano"
    elif frase.buscar(r"\bpor (?:el |su )?nombre\b|\bpor (?:la )?letra\b|\balfabetic"):
        v["_por"] = "nombre"
    _, destino = L.origen_y_destino(frase, con_destino=True)
    if destino is not None and destino.preposicion in ("a", "al", "hacia", "para", "en") and ctx.get("hay_origen", True):
        v["destino"] = destino.valor
    return v


_POR = {"tipo": "su tipo (Imágenes, Documentos, Vídeos...)", "fecha": "su fecha (año y mes)",
        "extension": "su extensión", "tamano": "su tamaño", "nombre": "la primera letra de su nombre"}


def _leer_comprimir(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    v: Valores = {}
    zips = [a for a in L.archivos_nombrados(frase) if a.lower().endswith(".zip")]
    if zips:
        v["zip"] = zips[0]
    _, destino = L.origen_y_destino(frase, con_destino=True)
    if destino is not None and destino.preposicion in ("a", "al", "en", "hacia", "para"):
        v["destino"] = destino.valor
    return v


def _carpeta_suelta(frase: Frase, preposiciones: str, sin: Optional[L.Carpeta] = None) -> Optional[str]:
    """«... en copias_usb», «... con copia_docs»: la última palabra detrás de esas preposiciones que puede ser una carpeta."""
    hallada = None
    for m in frase.todos(r"\b(?:%s) (?:la |el |una |un |mi )?(?:carpeta |disco |memoria |pendrive |usb )?(?P<x>[a-z\u00f1][\w\-]{2,})(?![\w\ue000])"
                         % preposiciones):
        x = m.group("x")
        if x in _NO_ES_CARPETA_SUELTA or x in L.TIPOS_DE_ARCHIVO or x in VERBOS or x in L.CARPETAS_CONOCIDAS:
            continue
        if sin is not None and sin.inicio <= m.start("x") < sin.fin:
            continue
        hallada = frase.valor(m, "x")
    return hallada


def _leer_copia(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    origen, destino = L.origen_y_destino(frase, con_destino=True)
    v: Valores = {"origen": origen.valor if origen else None, "destino": destino.valor if destino else None}
    if destino is None:
        v["destino"] = _carpeta_suelta(frase, "en|a|al|hacia|para|dentro de", origen)
    cuantas = L.numero_antes(frase, r"copias|ultimas|ultimos|versiones|mas recientes")
    if cuantas is None:
        m = frase.buscar(r"(?:las|los) ultim[oa]s (?P<n>%s)" % NUMERO)
        cuantas = L.entero(frase.valor(m, "n")) if m else None
    v["cuantas"] = cuantas if cuantas is not None else 7
    v["comprimida"] = not frase.buscar(r"\bsin comprimir\b|\btal cual\b|\bcarpeta normal\b")
    return v


def _leer_tamano_carpeta(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    v = _carpeta_de(frase)
    limite = L.tamanos(frase).get("mayor_que")
    if limite:
        v.update({"umbral": limite, "_sentido": "mas"})
    return v


def _leer_sincronizar(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    origen, destino = L.origen_y_destino(frase, con_destino=True)
    if origen is None or destino is None:
        lista = L.carpetas(frase)
        if len(lista) >= 2:
            origen, destino = lista[0], lista[1]
    v: Valores = {"origen": origen.valor if origen else None, "destino": destino.valor if destino else None}
    if destino is None:
        v["destino"] = _carpeta_suelta(frase, "con|en|a|al|hacia|para", origen)
    if frase.buscar(r"\b(?:exacta|exactamente|borra lo que sobre|quita lo que sobre|espejo|identicas|identica)\b"):
        v["_borrar_sobrantes"] = True
    return v


#: A qué se puede convertir: lo que se dice → la extensión.
FORMATOS = {
    "json": "json", "csv": "csv", "html": "html", "web": "html", "utf8": "utf8", "utf 8": "utf8", "unicode": "utf8",
    "texto": "txt", "txt": "txt", "texto plano": "txt",
    "jpg": "jpg", "jpeg": "jpg", "png": "png", "webp": "webp", "gif": "gif", "bmp": "bmp", "tiff": "tiff", "tif": "tiff",
    "ico": "ico", "icono": "ico", "avif": "avif",
    "mp3": "mp3", "wav": "wav", "ogg": "ogg", "flac": "flac", "m4a": "m4a", "aac": "aac", "opus": "opus",
    "mp4": "mp4", "mkv": "mkv", "avi": "avi", "mov": "mov", "webm": "webm",
    "pdf": "pdf", "docx": "docx", "word": "docx", "odt": "odt", "rtf": "rtf", "xlsx": "xlsx", "excel": "xlsx",
    "ods": "ods", "pptx": "pptx", "powerpoint": "pptx", "epub": "epub",
}
_FORMATO = "|".join(sorted(FORMATOS, key=len, reverse=True)).replace(" ", r"\s")
_CON_PROGRAMA = {"jpg": "imagen", "png": "imagen", "webp": "imagen", "gif": "imagen", "bmp": "imagen", "tiff": "imagen",
                 "ico": "imagen", "avif": "imagen", "mp3": "audio", "wav": "audio", "ogg": "audio", "flac": "audio",
                 "m4a": "audio", "aac": "audio", "opus": "audio", "mp4": "video", "mkv": "video", "avi": "video",
                 "mov": "video", "webm": "video", "pdf": "oficina", "docx": "oficina", "odt": "oficina", "rtf": "oficina",
                 "xlsx": "oficina", "ods": "oficina", "pptx": "oficina", "epub": "oficina"}
_PROGRAMA_PARA = {"imagen": "ImageMagick o ffmpeg", "audio": "ffmpeg", "video": "ffmpeg", "oficina": "LibreOffice"}


def _leer_convertir(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    m = frase.buscar(r"\b(?:a|en|como) (?:formato |un |una |archivos? |ficheros? )?(?P<x>%s)\b(?![\w.])" % _FORMATO)
    a = "json"
    if m:
        a = FORMATOS.get(" ".join(m.group("x").split()), m.group("x"))
    return {"_a": a}


def _explicar_convertir(v: Valores) -> str:
    a = v.get("_a", "json")
    nombre = {"utf8": "UTF-8", "txt": "texto"}.get(a, a.upper())
    programa = _PROGRAMA_PARA.get(_CON_PROGRAMA.get(a, ""))
    return "Los convierte a %s" % nombre + (" (con %s, si está instalado)" % programa if programa else "")


def _leer_unir(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    nombrados = [a for a in L.archivos_nombrados(frase) if os.path.splitext(a)[1]]
    destino = None
    m = frase.buscar(r"\ben (?:un|el)? ?(?:archivo|fichero)?(?: llamado)? (?P<x>\ue004\ue000*)")
    if m:
        destino = frase.valor(m, "x")
    elif nombrados and frase.buscar(r"\ben \ue004"):
        destino = nombrados[-1]
    return {"archivo": destino or ("unidos_{fecha}.csv" if frase.buscar(r"\bcsv\b") else "unidos_{fecha}.txt")}


def _leer_reemplazar(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    textos = L.comillas(frase)
    if not textos:
        m = frase.buscar(r"\b(?:cambia|cambiar|reemplaza|reemplazar|sustituye|sustituir)\w* (?:la palabra |el texto )?(?P<a>\w+) por (?P<b>\w+)")
        if m:
            return {"buscar": frase.valor(m, "a"), "poner": frase.valor(m, "b")}
        return {"buscar": None, "poner": ""}
    quitar = bool(frase.buscar(r"\b(?:quita|quitar|borra|borrar|elimina|eliminar)\w*\b")) and len(textos) == 1
    return {"buscar": textos[0], "poner": "" if quitar else (textos[1] if len(textos) > 1 else None)}


def _leer_buscar_texto(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    textos = L.comillas(frase)
    texto = textos[0] if textos else None
    if texto is None:
        m = frase.buscar(r"\b(?:la palabra|el texto|la frase|la cadena) (?P<x>[\w\-]+)")
        texto = frase.valor(m, "x") if m else None
    v: Valores = {"texto": texto}
    if frase.buscar(r"\bdistinguiendo mayusculas\b|\bmayusculas exactas\b|\btal cual\b"):
        v["_mayusculas"] = True
    return v


_QUE_EXTRAER = [("emails", r"emails?|e-?mails?|correos?|direcciones de correo|mails?"),
                ("urls", r"urls?|enlaces|links|webs|paginas web|direcciones web"),
                ("ips", r"ips|direcciones ip"), ("telefonos", r"telefonos|numeros de telefono|moviles|telefono"),
                ("fechas", r"fechas"), ("precios", r"precios|importes|cantidades de dinero"), ("numeros", r"numeros|cifras")]


def _leer_extraer(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    for que, regla in _QUE_EXTRAER:
        if frase.buscar(r"\b(?:%s)\b" % regla):
            return {"_que": que}
    return {"_que": "emails"}


_NOMBRE_EXTRAER = {"emails": "los correos electrónicos", "urls": "las direcciones web", "ips": "las direcciones IP",
                   "telefonos": "los teléfonos", "fechas": "las fechas", "precios": "los precios", "numeros": "los números"}


def _leer_lineas(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    if frase.buscar(r"\b(?:repetidas|duplicadas|iguales|repetidos|duplicados)\b"):
        return {"_forma": "unicas"}
    if frase.buscar(r"\b(?:vacias|en blanco)\b"):
        return {"_forma": "sin_vacias"}
    if frase.buscar(r"\b(?:da la vuelta|dale la vuelta|invierte|invertir|al reves)\b"):
        return {"_forma": "invertir"}
    if frase.buscar(r"\bmayusculas\b"):
        return {"_forma": "mayusculas"}
    if frase.buscar(r"\bminusculas\b"):
        return {"_forma": "minusculas"}
    return {"_forma": "ordenar"}


_FORMAS_LINEAS = {"unicas": "Quita las líneas repetidas", "sin_vacias": "Quita las líneas vacías",
                  "invertir": "Da la vuelta a las líneas", "mayusculas": "Pone las líneas en mayúsculas",
                  "minusculas": "Pone las líneas en minúsculas", "ordenar": "Ordena las líneas alfabéticamente"}


def _leer_csv(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    m = frase.buscar(r"\bcolumna (?:de |del |llamada )?(?P<x>%s|[\w\-]+)" % P)
    return {"columna": frase.valor(m, "x")} if m else {}


def _leer_ordenar_archivos(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    v: Valores = {"_por": "tamano"}
    if frase.buscar(r"\bmas (?:recientes|nuevos|nuevas)\b|\bultim[oa]s\b|\bpor fecha\b|\brecientes\b"):
        v["_por"] = "fecha"
    elif frase.buscar(r"\bmas (?:antiguos|viejos|antiguas|viejas)\b"):
        v["_por"] = "fecha"
        v["_al_reves"] = True
    elif frase.buscar(r"\bpor nombre\b|\balfabetic"):
        v["_por"] = "nombre"
    elif frase.buscar(r"\bmas (?:pequenos|ligeros)\b|\bde menor a mayor\b"):
        v["_al_reves"] = True
    cuantos = L.numero_antes(frase, r"archivos|ficheros|mas|primeros|ultimos|ultimas|fotos|documentos|videos|canciones|pdf|pdfs")
    if cuantos is None:
        m = frase.buscar(r"\b(?:los|las) (?P<n>%s) " % NUMERO)
        cuantos = L.entero(frase.valor(m, "n")) if m else None
    v["cuantos"] = cuantos if cuantos is not None else 10
    return v


def _leer_seguir(frase: Frase, ctx: Dict[str, Any]) -> Valores:
    nombrados = L.archivos_nombrados(frase)
    v: Valores = {"archivo": nombrados[0] if nombrados else None}
    textos = L.comillas(frase)
    if textos:
        v["texto"] = textos[0]
    else:
        m = frase.buscar(r"\b(?:la palabra|la frase|el texto) (?P<x>[\w\-]+)|\b(?:aparezca|aparece|salga|sale|ponga|pone|diga|dice) (?P<y>error|errores|fallo|warning|aviso|critical|critico)\b")
        if m:
            v["texto"] = frase.valor(m, "x" if m.group("x") else "y")
    return v


# ----------------------------------------------------------------- el ordenador
def _leer_cpu(frase, ctx):
    return _umbral(frase, 90, "mas", r"alto|alta|mucho|demasiado|lento|al maximo|a tope|se dispara|disparado", "")


def _leer_memoria(frase, ctx):
    return _umbral(frase, 90, "mas", r"llena|lleno|se llena|se llene|alta|mucha|demasiada|a tope|se acaba|se acabe|poca", "")


def _leer_disco(frase, ctx):
    v = _umbral(frase, 90, "mas", r"lleno|llena|se llena|se llene|se esta llenando|sin espacio|poco espacio|queda poco", "")
    origen, _ = L.origen_y_destino(frase, con_destino=False)
    if origen is not None:
        v["carpeta"] = origen.valor
    return v


def _leer_bateria(frase, ctx):
    valor, sentido, _ = L.umbral(frase)
    if valor is not None:
        return {"umbral": valor, "_sentido": sentido}
    if frase.buscar(r"\b(?:cargada|llena|completa|al cien|al 100|termine de cargar|se cargue)\b"):
        return {"umbral": 100, "_sentido": "minimo"}
    if frase.buscar(r"\b(?:baja|poca|se acabe|se acaba|se este acabando|se agote|se agota|queda poca|descargada|se descargue)\b"):
        return {"umbral": 20, "_sentido": "menos"}
    return {}


def _leer_temperatura(frase, ctx):
    return _umbral(frase, 80, "mas", r"alta|calienta|caliente|calentando|demasiado|mucho calor|se recaliente|recalienta", "")


def _leer_cuantos(frase, ctx):
    cuantos = L.numero_antes(frase, r"procesos|programas|aplicaciones|que mas")
    v: Valores = {"cuantos": cuantos or 10, "_por": "memoria"}
    if frase.buscar(r"\b(?:cpu|procesador)\b"):
        v["_por"] = "cpu"
    return v


def _programa_en(frase: Frase) -> Optional[str]:
    m = frase.buscar(r"\b(?P<x>%s)\b" % _PROGRAMAS)
    if m:
        return frase.valor(m, "x")
    m = frase.buscar(r"\b(?:el programa|la aplicacion|la app|el proceso|el juego) (?P<x>%s|[\w.\-]+)" % P)
    if m:
        return frase.valor(m, "x")
    textos = L.comillas(frase)
    return textos[0] if textos else None


def _leer_programa_abierto(frase, ctx):
    sentido = "cerrado" if frase.buscar(r"\b(?:se cierre|se cierra|este cerrado|esta cerrado|deje de funcionar|se cuelgue|se cuelga|no este abierto|no esta abierto|se caiga|se cae)\b") else "abierto"
    return {"programa": _programa_en(frase), "_sentido": sentido}


def _leer_programa(frase, ctx):
    return {"programa": _programa_en(frase)}


def _leer_abrir(frase, ctx):
    que = _primero(L.urls(frase)) or _programa_en(frase) or _primero(L.archivos_nombrados(frase))
    if que is None:
        origen, _ = L.origen_y_destino(frase, con_destino=False)
        if origen is not None:
            que = origen.valor
    return {"que": que}


def _leer_apagar(frase, ctx):
    if frase.buscar(r"\breinici"):
        return {"_como": "reiniciar"}
    if frase.buscar(r"\b(?:suspend|hibern|a dormir|en reposo)"):
        return {"_como": "suspender"}
    if frase.buscar(r"\bbloque"):
        return {"_como": "bloquear"}
    return {"_como": "apagar"}


def _leer_ejecutar(frase, ctx):
    textos = L.comillas(frase)
    if textos:
        return {"orden": textos[0]}
    for archivo in L.archivos_nombrados(frase):
        if archivo.endswith(".py"):
            return {"orden": 'python3 "%s"' % archivo}
        if archivo.endswith((".sh", ".bat")):
            return {"orden": archivo if archivo.endswith(".bat") else 'sh "%s"' % archivo}
    return {"orden": None}


# ----------------------------------------------------------------- la red
def _leer_url(frase, ctx):
    return {"url": _primero(L.urls(frase))}


def _leer_web_funciona(frase, ctx):
    v = _leer_url(frase, ctx)
    v["_sentido"] = "funciona" if frase.buscar(r"\b(?:vuelva|vuelve|cuando funcione|cuando responda|este disponible|este activa|este online|cuando arranque|se levante)\b") else "caida"
    return v


def _leer_ping(frase, ctx):
    host = _primero(L.hosts(frase))
    v: Valores = {"host": host}
    if host is None and frase.buscar(r"\brouter\b|\bpuerta de enlace\b|\bmodem\b"):
        v["host"] = "router"
    valor, sentido, _ = L.umbral(frase)
    if valor is not None and frase.buscar(r"\b(?:ms|milisegundos|tarda|tarde|latencia|lento)\b"):
        v["umbral"] = valor
    if frase.buscar(r"\b(?:vuelva|vuelve|cuando responda|este encendido|se encienda|se conecte)\b"):
        v["_sentido"] = "responde"
    return v


def _leer_puertos(frase, ctx):
    v: Valores = {"host": _primero(L.hosts(frase)) or "127.0.0.1"}
    m = frase.buscar(r"\b(?:del|de|desde el|desde) (?P<a>\d+) (?:al|a|hasta el|hasta) (?P<b>\d+)\b")
    if m:
        v["puertos"] = "%s-%s" % (m.group("a"), m.group("b"))
    elif frase.buscar(r"\btodos los puertos\b"):
        v["puertos"] = "1-65535"
    else:
        lista = re.findall(r"\b(\d{2,5})\b", frase.n)
        if lista and frase.buscar(r"\bpuertos? (?:\d+)"):
            v["puertos"] = ", ".join(lista)
    return v


def _leer_descargar(frase, ctx):
    v = _leer_url(frase, ctx)
    origen, destino = L.origen_y_destino(frase, con_destino=True)
    carpeta = destino or origen
    if carpeta is not None:
        v["carpeta"] = carpeta.valor
    if ctx.get("repite"):
        v["_con_fecha"] = True
    return v


def _leer_web_contiene(frase, ctx):
    v = _leer_url(frase, ctx)
    textos = L.comillas(frase)
    v["texto"] = textos[0] if textos else None
    if frase.buscar(r"\b(?:desaparezca|desaparece|ya no (?:aparezca|aparece|salga|sale|este|esta)|deje de (?:aparecer|salir|estar))\b"):
        v["_sentido"] = "desaparece"
    return v


def _leer_numero_web(frase, ctx):
    v = _leer_url(frase, ctx)
    textos = L.comillas(frase)
    if textos:
        v["cerca_de"] = textos[0]
    valor, sentido, _ = L.umbral(frase)
    if valor is not None:
        v["umbral"], v["_sentido"] = valor, sentido
    elif frase.buscar(r"\bcambi"):
        v["_sentido"] = "cambia"
    elif frase.buscar(r"\bbaj"):
        v["_sentido"] = "cambia"
    return v


# ----------------------------------------------------------------- el tiempo
def _leer_recordatorio(frase, ctx):
    textos = L.comillas(frase)
    if textos:
        return {"mensaje": textos[0]}
    texto = _texto_tras(frase, r"\b(?:recuerdame|recuerdanos|recuerde|recordarme|recuerda|acuerdame|acuerdate de|recordatorio(?: de| para)?|alarma(?: que diga| para| de)?|avisame (?:de|para)|avise (?:de|para)|avisarme (?:de|para)|aviso (?:de|para))(?: (?:que|de|para))?\b")
    return {"mensaje": _con_mayuscula(texto) if texto else None}


_RE_DURACION = r"(?:de|durante|por|para) (?P<n>%s) (?P<u>%s)(?P<media> y media)?\b" % (NUMERO, L.UNIDAD_DE_TIEMPO)


def _leer_temporizador(frase, ctx):
    m = frase.buscar(r"\b" + _RE_DURACION) or frase.buscar(
        r"\b(?P<n>%s) (?P<u>%s)(?P<media> y media)?\b" % (NUMERO, L.UNIDAD_DE_TIEMPO))
    v: Valores = {"duracion": L.segundos(m.group("n"), m.group("u"), bool(m.group("media"))) if m else None}
    textos = L.comillas(frase)
    if textos:
        v["mensaje"] = textos[0]
    return v


def _texto_duracion(segundos):
    from .base import texto_intervalo
    return texto_intervalo(segundos) if segundos else "el tiempo que elijas"


def _leer_cuenta_atras(frase, ctx):
    textos = L.comillas(frase)
    if textos:
        return {"fecha": textos[0]}
    m = frase.buscar(r"\b(?:para|hasta) (?:el |la )?(?:dia )?(?P<x>\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|\d{4}-\d{2}-\d{2}|navidad|nochebuena|nochevieja|ano nuevo|reyes|san valentin|halloween)")
    return {"fecha": frase.valor(m, "x") if m else None}


def _leer_escribir_archivo(frase, ctx):
    nombrados = [a for a in L.archivos_nombrados(frase) if os.path.splitext(a)[1]]
    textos = L.comillas(frase)
    con_hora = bool(frase.buscar(r"\bcon (?:la )?hora\b|\bfecha y (?:la )?hora\b|\bla hora\b"))
    con_fecha = con_hora or bool(frase.buscar(r"\bcon (?:la )?fecha\b|\bfecha de hoy\b|\bla fecha\b"))
    anadir = bool(frase.buscar(r"\b(?:apunta|apuntar|apuntame|anota|anotar|anotame|anade|anadir|anademe|agrega|agregar)\w*\b|\bal final\b"))
    v: Valores = {"_anadir": anadir}
    if nombrados:
        v["archivo"] = nombrados[0]
    elif con_fecha and not anadir:
        v["archivo"] = "{fecha}_{hora}.txt"  # «crea un archivo con la fecha»: uno nuevo cada vez
    else:
        v["archivo"] = "notas.txt"
    if textos:
        v["texto"] = textos[0]
    else:
        v["texto"] = "{fecha} {hora}" if con_hora or not con_fecha else "{fecha}"
    return v


def _explicar_escribir_archivo(v: Valores) -> str:
    def bonito_(texto: str) -> str:
        return str(texto).replace("{fecha}_{hora}", "<fecha y hora>").replace("{fecha}", "<fecha>").replace("{hora}", "<hora>")
    if v.get("_anadir"):
        return "Añade «%s» al final de %s" % (bonito_(v.get("texto") or ""), bonito_(v.get("archivo") or "notas.txt"))
    return "Crea el archivo %s con «%s»" % (bonito_(v.get("archivo") or "notas.txt"), bonito_(v.get("texto") or ""))


# ----------------------------------------------------------------- enseñar y avisar
def _leer_guardar(frase, ctx):
    nombrados = [a for a in L.archivos_nombrados(frase) if os.path.splitext(a)[1].lower() in (".csv", ".json", ".txt", ".log", ".md", ".tsv")]
    if nombrados:
        return {"archivo": nombrados[0]}
    extension = ".csv"
    if frase.buscar(r"\bjson\b"):
        extension = ".json"
    elif frase.buscar(r"\b(?:txt|texto)\b"):
        extension = ".txt"
    return {"archivo": "{nombre}" + extension}


def _leer_avisar(frase, ctx):
    """El mensaje del aviso, si se dice («con el mensaje "..."», «que diga "..."»)."""
    v: Valores = {}
    m = frase.buscar(r"\b(?:que diga|que ponga|diciendo|diciendome|con el (?:mensaje|texto|aviso)|el mensaje|con un mensaje|con este mensaje|poniendo)\b:? (?P<x>\ue001\ue000*)")
    if m:
        v["mensaje"] = frase.valor(m, "x")
    elif ctx.get("solo_salidas") and L.comillas(frase):
        v["mensaje"] = L.comillas(frase)[0]
    if frase.buscar(r"\b(?:mientras|todo el rato|sin parar|una y otra vez|repetidamente|cada vez)\b"):
        v["_mientras"] = True
    return v


def _leer_hablar(frase, ctx):
    textos = L.comillas(frase)
    return {"mensaje": textos[0]} if textos else {}


def _nada(frase, ctx):
    return {}


# ======================================================================
# El catálogo
# ======================================================================
_EN_PAPELERA = r"\b(?:tira|tirar|tiralos|tiralas|echa|echar|echalos|echalas|manda|mandar|mandalos|mandalas|mueve|mover|muevelos|muevelas|envia|enviar|envialos|envialas|lleva|llevar|llevalos|llevalas)\b (?:\w+ ){0,6}?a la papelera\b"

ACCIONES: List[Accion] = [
    # ---------------------------------------------------------------- elegir archivos
    Accion(
        "seleccionar", "seleccionar", "Elegir archivos (por carpeta, tipo, tamaño, fecha o nombre)", "fuente",
        reglas=[(V("buscar", "encontrar", "localizar", "seleccionar", "coger", "tomar", "mirar", "revisar", "recorrer",
                   "repasar", "listar", "filtrar", "detectar", "comprobar/comprueb") + r" (?:\w+ ){0,4}?" + _ARCH, 3),
                (r"\b(?:archivos|ficheros)\b", 2), (r"\b(?:los|las|todos los|todas las) (?:%s)\b" % L._TIPO, 1),
                (r"\b(?:de|en|que hay en) %s" % _FOLDER, 1)],
        leer=leer_seleccion, explicar=_explicar_seleccion, sale="archivos",
        ajustes={"carpeta": Ajuste("¿De qué carpeta?", "carpeta"), "extensiones": Ajuste("¿Qué tipos de archivo? (pdf, fotos, vídeos... o todos)", "extensiones"),
                 "subcarpetas": Ajuste("¿Mirar también dentro de las subcarpetas? (s/n)", "si_no"),
                 "nombre": Ajuste("¿Qué tiene que llevar el nombre? (se puede usar *)", "texto"),
                 "mas_de_dias": Ajuste("¿Solo los de más de cuántos días?", "decimal"),
                 "menos_de_dias": Ajuste("¿Solo los de menos de cuántos días?", "decimal"),
                 "mayor_que": Ajuste("¿Solo los que ocupan más de? (por ejemplo 100MB)", "tamano"),
                 "menor_que": Ajuste("¿Solo los que ocupan menos de? (por ejemplo 1MB)", "tamano")},
        obligatorios=("carpeta",), archivo="archivos_de_{carpeta}", categoria="archivos",
        ejemplos=("busca los pdf de descargas de más de 30 días", "lista los archivos de más de 100 MB de documentos"),
    ),
    Accion(
        "duplicados", "duplicados", "Encontrar archivos repetidos (mismo contenido)", "filtro",
        reglas=[(r"\b(?:duplicad[oa]s|repetid[oa]s|iguales|clones|copias (?:repetidas|duplicadas|iguales))\b", 3)],
        contra=(r"\b(?:lineas|renglones|palabras|filas)\b",),
        leer=_nada, explicar=lambda v: "Busca los que están repetidos (mismo contenido) y se queda con las copias de más (el primero de cada uno no se toca)",
        entra="archivos", sale="archivos", archivo="duplicados_{carpeta}", categoria="archivos",
        ejemplos=("busca las fotos repetidas en imágenes y mándalas a la papelera",),
    ),
    Accion(
        "ordenar_archivos", "ordenar_archivos", "Los archivos más grandes o más recientes", "filtro",
        reglas=[(r"\bmas (?:grandes|pesados|gordos|pequenos|recientes|nuevos|nuevas|antiguos|viejos|antiguas|viejas)\b(?! (?:de|que) (?:%s|\d))" % NUMERO, 3),
                (r"\bque mas (?:ocupan|pesan)\b", 3), (r"\bordenad[oa]s por (?:tamano|fecha|nombre)\b", 3),
                (r"\bultim[oa]s (?:\d+ )?(?:archivos|ficheros|descargas|fotos|documentos)?\s*(?:descargad|modificad|cread|guardad|que he)\w*", 3),
                (r"\bde (?:mayor a menor|menor a mayor)\b", 2)],
        leer=_leer_ordenar_archivos,
        explicar=lambda v: "Se queda con los %s %s" % (v.get("cuantos") or "", {"tamano": "más pequeños" if v.get("_al_reves") else "más grandes",
                                                                             "fecha": "más antiguos" if v.get("_al_reves") else "más recientes",
                                                                             "nombre": "primeros por nombre"}[v.get("_por", "tamano")]),
        entra="archivos", sale="archivos", ajustes={"cuantos": Ajuste("¿Cuántos? (0 = todos)", "entero")},
        archivo="archivos_mas_grandes", categoria="archivos",
        ejemplos=("muestra los 10 archivos más grandes de mi carpeta personal",),
    ),
    Accion(
        "carpetas_vacias", "carpetas_vacias", "Encontrar carpetas vacías", "fuente",
        reglas=[(r"\b(?:carpetas|directorios|subcarpetas) vaci[oa]s\b", 4)],
        leer=lambda f, c: _carpeta_de(f),
        explicar=lambda v: "Busca las carpetas vacías de %s" % bonito(v.get("carpeta"), "carpeta"),
        sale="archivos", ajustes={"carpeta": Ajuste("¿En qué carpeta busco?", "carpeta")}, obligatorios=("carpeta",),
        archivo="carpetas_vacias", categoria="archivos", ejemplos=("borra las carpetas vacías de documentos",),
    ),
    Accion(
        "contar_archivos", "contar_archivos", "Contar archivos (y avisar si pasan de un número)", "medida",
        reglas=[(r"\bcuant[oa]s (?:archivos|ficheros|fotos|documentos|pdfs?|videos|canciones|cosas)\b", 4),
                (r"\b(?:numero|cantidad) de (?:archivos|ficheros)\b", 3),
                (r"\bhay (?:mas|menos) de %s (?:archivos|ficheros)\b" % NUMERO, 4)],
        leer=lambda f, c: (lambda u: {"umbral": u[0], "_sentido": u[1]} if u[0] is not None else {})(L.umbral(f)),
        explicar=lambda v: "Cuenta cuántos hay" + _cond(v, ""), entra="archivos", sale="medida",
        ajustes={"umbral": Ajuste("¿Avisar a partir de cuántos?", "decimal")}, archivo="contar_archivos", modo="cada",
        intervalo=300, categoria="archivos", ejemplos=("avísame si hay más de 50 archivos en descargas",),
    ),
    Accion(
        "tamano_carpeta", "tamano_carpeta", "Lo que ocupa una carpeta", "medida",
        reglas=[(r"\b(?:cuanto ocupa|lo que ocupa|tamano de|espacio que ocupa|cuanto pesa|lo que pesa|ocupa mas de|pesa mas de)\b", 4)],
        contra=(r"\b(?:archivos|ficheros) (?:que|de) (?:ocupen|pesen|mas de)\b",),
        leer=_leer_tamano_carpeta,
        explicar=lambda v: "Mira cuánto ocupa %s%s" % (bonito(v.get("carpeta"), "carpeta"),
                                                     " y comprueba si pasa de %s" % bonito(v["umbral"], "tamano") if v.get("umbral") else ""),
        sale="medida", ajustes={"carpeta": Ajuste("¿Qué carpeta?", "carpeta"), "umbral": Ajuste("¿Avisar si pasa de? (por ejemplo 10GB)", "tamano")},
        obligatorios=("carpeta",), archivo="tamano_de_{carpeta}", categoria="archivos",
        ejemplos=("avísame si la carpeta descargas ocupa más de 10 GB",),
    ),
    # ---------------------------------------------------------------- hacer cosas con archivos
    Accion(
        "mover", "mover", "Mover archivos a otra carpeta", "accion",
        reglas=[(V("mover/muev", "trasladar"), 3),
                (V("llevar", "pasar", "mandar", "enviar", "meter", "colocar", "guardar") + "|\\b(?:pon|ponlos|ponlas|ponga|ponerlos|ponerlas)\\b", 2),
                (r"\b(?:a|al|hacia|en|dentro de) %s" % _FOLDER, 1)],
        contra=(r"\bpapelera\b", r"\ba (?:json|csv|html|utf ?8|texto|txt|pdf)\b",
                r"\b(?:csv|json|excel|registro|historial|resultado|resultados|informe)\b",
                r"\b(?:en|a|al) (?:el |un )?(?:archivo |fichero )?\ue004"),
        leer=_destino, explicar=lambda v: "Los mueve a %s" % bonito(v.get("destino"), "carpeta"),
        entra="archivos", sale="archivos", ajustes={"destino": Ajuste("¿A qué carpeta los muevo?", "carpeta")},
        obligatorios=("destino",), archivo="mover_a_{destino}", cambia=True, categoria="archivos",
        ejemplos=("mueve los pdf de descargas a documentos",),
    ),
    Accion(
        "copiar", "copiar", "Copiar archivos a otra carpeta", "accion",
        reglas=[(V("copiar"), 3), (r"\b(?:haz|hacer|hazme|crea|crear|saca|sacar|guarda|guardar) (?:una )?copias? (?:de|del)\b", 3)],
        contra=(r"\bcopias? de (?:seguridad|respaldo)\b", r"\bbackups?\b", r"\brespald", r"\bpapelera\b",
                r"\bcopias? (?:repetidas|duplicadas|iguales)\b"),
        leer=_destino, explicar=lambda v: "Los copia en %s" % bonito(v.get("destino"), "carpeta"),
        entra="archivos", sale="archivos", ajustes={"destino": Ajuste("¿A qué carpeta los copio?", "carpeta")},
        obligatorios=("destino",), archivo="copiar_a_{destino}", cambia=True, categoria="archivos",
        ejemplos=("copia las fotos nuevas de descargas a imágenes",),
    ),
    Accion(
        "borrar", "borrar", "Borrar archivos (a la papelera, o para siempre)", "accion",
        reglas=[(V("borrar", "eliminar", "suprimir", "quitar", "limpiar", "deshacer"), 3), (_EN_PAPELERA, 4)],
        contra=(r"\b(?:lineas|renglones|filas) (?:repetidas|duplicadas|vacias|en blanco)\b", r"\bvacia\w* la papelera\b",
                r"\b(?:de|en) la papelera\b",
                r"\blimpia\w* la papelera\b", r"\b(?:quita|quitar|quitale|quitales)\w* (?:las |los )?(?:tildes|acentos|espacios|mayusculas)\b",
                r"\b(?:quita|quitar|borra|borrar|elimina|eliminar)\w* (?:la palabra|el texto|la frase) \ue001"),
        leer=lambda f, c: {"_definitivo": True} if f.buscar(r"\b(?:para siempre|definitivamente|sin (?:pasar por la )?papelera|de forma permanente|permanentemente|del todo)\b") else {},
        explicar=lambda v: "Los borra para siempre (pregunta antes; sin preguntar solo con --si)" if v.get("_definitivo") else "Los manda a la papelera (se pueden recuperar)",
        entra="archivos", sale="archivos", archivo="borrar_{carpeta}", cambia=True, categoria="archivos",
        ejemplos=("borra los archivos de más de 30 días de la carpeta temporal",),
    ),
    Accion(
        "renombrar", "renombrar", "Cambiar el nombre de archivos (fecha, números, minúsculas...)", "accion",
        reglas=[(V("renombrar", "numerar"), 3), (r"\bcambi\w* (?:\w+ ){0,3}?(?:el |los |de |su |sus )?nombres?\b", 3),
                (r"\b(?:pon|ponles|ponle|poner|ponerles|anade|anadir|anadeles)\b (?:\w+ ){0,3}?(?:la fecha|el numero|un numero|numeros|prefijo|sufijo)\b", 3),
                (r"\b(?:quita|quitar|quitale|quitales)\w* (?:las |los )?(?:tildes|acentos|espacios)\b", 3)],
        leer=_leer_renombrar, explicar=lambda v: "Les cambia el nombre: %s" % _FORMAS_RENOMBRAR.get(v.get("_forma"), "")
        + (" («%s»)" % v["texto"] if v.get("texto") and v.get("_forma") in ("prefijo", "sufijo", "numerar") else "")
        + (" («%s» → «%s»)" % (v.get("texto"), v.get("por")) if v.get("_forma") == "reemplazar" else ""),
        entra="archivos", sale="archivos",
        ajustes={"texto": Ajuste("¿Qué texto?", "texto"), "por": Ajuste("¿Por qué texto lo cambio?", "texto")},
        archivo="renombrar_archivos", cambia=True, categoria="archivos",
        ejemplos=("renombra las fotos de imágenes poniendo la fecha delante",),
    ),
    Accion(
        "organizar", "organizar", "Organizar archivos en carpetas por tipo, fecha o extensión", "accion",
        reglas=[(V("organizar", "clasificar", "ordenar", "agrupar", "separar", "colocar", "repartir"), 3),
                (r"\b(?:por|segun) (?:su |el |la )?(?:tipo|tipos|fecha|extension|extensiones|meses|mes|ano|anos|tamano)\b", 1),
                (r"\ben (?:sus )?carpetas\b|\b(?:en|a) (?:su|sus) (?:sitio|sitios|carpeta|carpetas|lugar)\b", 2)],
        contra=(r"\b(?:lineas|renglones|palabras|filas|numeros|lista|alfabeticamente las)\b", r"\bordenad[oa]s por\b",
                r"\bde (?:mayor a menor|menor a mayor)\b"),
        leer=_leer_organizar,
        explicar=lambda v: "Pone cada uno en una carpeta según %s%s" % (_POR[v.get("_por", "tipo")],
                                                                       " dentro de %s" % bonito(v["destino"], "carpeta") if v.get("destino") else ""),
        entra="archivos", sale="archivos", ajustes={"destino": Ajuste("¿Dónde creo las carpetas? (vacío = en la misma carpeta)", "carpeta")},
        archivo="organizar_{carpeta}", cambia=True, categoria="archivos",
        ejemplos=("organiza mis descargas por tipo", "cada vez que llegue un archivo a descargas, ponlo en su carpeta según su tipo"),
    ),
    Accion(
        "comprimir", "comprimir", "Comprimir archivos en un .zip", "accion",
        reglas=[(V("comprimir", "zipear", "empaquetar"), 3), (r"\b(?:un|en un|en una) (?:zip|comprimido|archivo comprimido)\b", 3)],
        contra=(r"\bdescomprim",),
        leer=_leer_comprimir, explicar=lambda v: "Los mete en un .zip%s" % (" (%s)" % v["zip"] if v.get("zip") else " con la fecha en el nombre"),
        entra="archivos", sale="archivos",
        ajustes={"zip": Ajuste("¿Cómo se llama el .zip? ({fecha} se cambia por la fecha)", "texto"),
                 "destino": Ajuste("¿En qué carpeta dejo el .zip? (vacío = junto a la herramienta)", "carpeta")},
        archivo="comprimir_{carpeta}", cambia=True, categoria="archivos",
        ejemplos=("comprime los archivos de documentos de esta semana en un zip",),
    ),
    Accion(
        "descomprimir", "descomprimir", "Descomprimir .zip, .tar, .gz...", "accion",
        reglas=[(V("descomprimir", "desempaquetar"), 3),
                (r"\b(?:extrae|extraer|extraelos|saca|sacar|abre|abrir)\w* (?:\w+ ){0,4}?(?:zip|zips|rar|comprimidos|archivos comprimidos|tar)\b", 3)],
        leer=lambda f, c: _destino_si_hay(f),
        explicar=lambda v: "Saca lo que hay dentro de cada comprimido (en su propia carpeta)", entra="archivos", sale="archivos",
        ajustes={"destino": Ajuste("¿Dónde los descomprimo? (vacío = junto a cada uno)", "carpeta")},
        archivo="descomprimir", cambia=True, categoria="archivos",
        ejemplos=("cuando llegue un zip a descargas, descomprímelo",),
    ),
    Accion(
        "copia_de_seguridad", "copia_de_seguridad", "Copias de seguridad de una carpeta (guarda las últimas)", "fuente",
        reglas=[(r"\bcopias? de (?:seguridad|respaldo)\b", 4), (r"\b(?:backup|backups|respaldo|respaldos)\b", 4), (V("respaldar"), 4)],
        leer=_leer_copia,
        explicar=lambda v: "Hace una copia de seguridad de %s en %s (%s; guarda las últimas %s)" % (
            bonito(v.get("origen"), "carpeta"), bonito(v.get("destino"), "carpeta"),
            "en un .zip con la fecha" if v.get("comprimida", True) else "en una carpeta con la fecha", v.get("cuantas") or "todas"),
        sale="archivos",
        ajustes={"origen": Ajuste("¿De qué carpeta hago la copia?", "carpeta"),
                 "destino": Ajuste("¿Dónde guardo las copias? (por ejemplo, una carpeta del disco externo)", "carpeta"),
                 "cuantas": Ajuste("¿Cuántas copias guardo? (0 = todas)", "entero"),
                 "comprimida": Ajuste("¿Comprimirlas en .zip? (s/n)", "si_no")},
        obligatorios=("origen", "destino"), archivo="copia_de_seguridad_{origen}", cambia=True, categoria="archivos",
        ejemplos=("haz una copia de seguridad de documentos cada día a las 22:00",),
    ),
    Accion(
        "sincronizar", "sincronizar", "Mantener dos carpetas iguales", "fuente",
        reglas=[(V("sincronizar"), 4), (r"\b(?:espejo|mismo contenido|igual que|iguales las carpetas|mantenga igual|mantener igual)\b", 3)],
        leer=_leer_sincronizar,
        explicar=lambda v: "Deja %s igual que %s (copia lo nuevo y lo que ha cambiado%s)" % (
            bonito(v.get("destino"), "carpeta"), bonito(v.get("origen"), "carpeta"), "; lo que sobra va a la papelera" if v.get("_borrar_sobrantes") else ""),
        sale="archivos", ajustes={"origen": Ajuste("¿Qué carpeta se copia?", "carpeta"), "destino": Ajuste("¿En qué carpeta se deja igual?", "carpeta")},
        obligatorios=("origen", "destino"), archivo="sincronizar_{origen}", cambia=True, categoria="archivos",
        ejemplos=("sincroniza la carpeta proyectos con la carpeta /media/usb/proyectos cada hora",),
    ),
    Accion(
        "convertir", "convertir", "Convertir archivos (CSV ↔ JSON, a HTML o UTF-8; imágenes, audio, vídeo, PDF y Word con programas gratuitos)", "accion",
        reglas=[(V("convertir/conviert", "transformar", "exportar"), 3),
                (r"\b(?:pasa|pasar|pasalos|pasalas|cambia|cambiar|cambialos|cambialas|guarda|guardalos|guardalas)\w* (?:\w+ ){0,5}?(?:a|en) (?:formato )?(?:%s)\b(?![\w.])" % _FORMATO, 3)],
        leer=_leer_convertir, explicar=_explicar_convertir,
        entra="archivos", sale="archivos", archivo="convertir_a_{_a}", cambia=True, categoria="datos",
        ejemplos=("convierte los csv de documentos a json", "convierte las imágenes png de escritorio a jpg"),
    ),
    Accion(
        "unir", "unir", "Juntar varios archivos en uno", "accion",
        reglas=[(V("unir", "juntar", "combinar", "fusionar", "concatenar"), 3), (r"\ben uno solo\b|\ben un solo (?:archivo|fichero)\b", 2)],
        contra=(r"\bcarpetas\b",),
        leer=_leer_unir, explicar=lambda v: "Los junta en %s" % v.get("archivo", "un solo archivo").replace("{fecha}", "<fecha>"),
        entra="archivos", sale="archivos", ajustes={"archivo": Ajuste("¿Cómo se llama el archivo con todo?", "texto")},
        archivo="unir_archivos", cambia=True, categoria="datos",
        ejemplos=("junta todos los csv de la carpeta ventas en uno solo",),
    ),
    Accion(
        "reemplazar", "reemplazar", "Cambiar un texto por otro dentro de archivos", "accion",
        reglas=[(V("reemplazar", "sustituir"), 3), (r"\bcambi\w* (?:\w+ ){0,3}?\ue001\ue000* por\b", 4),
                (r"\b(?:quita|quitar|borra|borrar|elimina|eliminar)\w* (?:la palabra|el texto|la frase) \ue001", 3)],
        contra=(r"\ben (?:el|los|su|sus) nombres?\b", r"\bnombres? de\b"),
        leer=_leer_reemplazar, explicar=lambda v: "Cambia «%s» por «%s» dentro de ellos (pregunta antes)" % (v.get("buscar") or "...", v.get("poner") or ""),
        entra="archivos", sale="archivos",
        ajustes={"buscar": Ajuste("¿Qué texto cambio?", "texto"), "poner": Ajuste("¿Por qué texto?", "texto")},
        obligatorios=("buscar",), archivo="reemplazar_texto", cambia=True, peligrosa=True, categoria="datos",
        ejemplos=('cambia "2025" por "2026" en todos los txt de la carpeta informes',),
    ),
    Accion(
        "buscar_texto", "buscar_texto", "Buscar un texto dentro de archivos (también en PDF, Word y LibreOffice)", "filtro",
        reglas=[(r"\b(?:busca|buscar|buscame|encuentra|encontrar|encuentrame|localiza|localizar)\w* (?:la palabra |el texto |la frase |la cadena )?\ue001", 4),
                (r"\b(?:que contengan|que contenga|donde aparezca|donde salga|que digan|que pongan|con la palabra|con el texto) \ue001", 3),
                (r"\bgrep\b", 3), (r"\b(?:busca|buscar|encuentra) (?:la palabra|el texto|la frase) \w+", 3)],
        contra=(r"\ben (?:el|su) nombre\b",),
        leer=_leer_buscar_texto, explicar=lambda v: "Busca «%s» dentro de ellos" % (v.get("texto") or "..."),
        entra="archivos", sale="filas", ajustes={"texto": Ajuste("¿Qué texto busco?", "texto")}, obligatorios=("texto",),
        archivo="buscar_texto", categoria="datos", ejemplos=('busca "error" en los archivos .log de la carpeta registros',),
    ),
    Accion(
        "contar_texto", "contar_texto", "Contar líneas, palabras y letras", "filtro",
        reglas=[(r"\bcuenta\w* (?:las |los )?(?:lineas|palabras|letras|caracteres|renglones)\b", 4),
                (r"\b(?:cuantas|numero de) (?:lineas|palabras|letras|caracteres)\b", 4)],
        leer=_nada, explicar=lambda v: "Cuenta sus líneas, palabras y letras", entra="archivos", sale="filas",
        archivo="contar_texto_{carpeta}", categoria="datos", ejemplos=("cuenta las palabras de los txt de documentos",),
    ),
    Accion(
        "huellas", "huellas", "Huella (hash SHA-256) de archivos", "filtro",
        reglas=[(r"\b(?:hash|hashes|huellas?|sha ?256|sha1|md5|checksums?|suma de comprobacion)\b", 4)],
        leer=_nada, explicar=lambda v: "Calcula su huella (SHA-256)", entra="archivos", sale="filas",
        archivo="huellas", categoria="datos", ejemplos=("calcula el hash de los archivos de descargas",),
    ),
    Accion(
        "extraer", "extraer", "Sacar correos, webs, IP, teléfonos o fechas de archivos", "filtro",
        reglas=[(r"\b(?:extrae|extraer|extraeme|saca|sacar|sacame|busca|buscar|encuentra|recoge|recopila|lista|listar|obten|obtener|dame)\w* (?:\w+ ){0,3}?(?:%s)\b"
                 % "|".join(r for _, r in _QUE_EXTRAER), 4)],
        contra=(r"\ue002",),
        leer=_leer_extraer, explicar=lambda v: "Saca %s" % _NOMBRE_EXTRAER.get(v.get("_que"), "lo que se pide"),
        entra="archivos", sale="filas", archivo="extraer_{_que}", categoria="datos",
        ejemplos=("saca los correos de los txt de la carpeta clientes y guárdalos en correos.csv",),
    ),
    Accion(
        "seguir_archivo", "seguir_archivo", "Leer las líneas nuevas de un archivo (registros, logs)", "fuente",
        reglas=[(V("vigilar", "seguir/sigu/sig", "observar", "monitorizar", "leer", "mirar", "revisar") + r" (?:\w+ ){0,3}?(?:el |los |un )?(?:log|logs|registro|registros|archivo de registro|fichero de registro)\b", 3),
                (V("vigilar", "seguir/sigu/sig", "observar", "monitorizar") + r" (?:\w+ ){0,2}?\ue004", 3),
                (r"\blineas nuevas\b", 3), (r"\b(?:cuando|si|en cuanto) (?:aparezca|salga|se escriba|aparece|sale) (?:\w+ ){0,3}?en (?:el )?(?:archivo |fichero |log |registro )?\ue004", 4),
                (r"\ue004\ue000*", 1)],
        contra=(r"\b(?:cuenta|contar|cuentame)\w* (?:las )?lineas\b",),
        leer=_leer_seguir, explicar=lambda v: "Lee las líneas nuevas de %s" % (v.get("archivo") or "(el archivo que elijas)"),
        sale="lineas", ajustes={"archivo": Ajuste("¿Qué archivo leo?", "archivo")}, obligatorios=("archivo",),
        archivo="vigilar_{archivo}", modo="cada", intervalo=10, categoria="archivos",
        ejemplos=('vigila el archivo servidor.log y avísame cuando aparezca "ERROR"',),
    ),
    Accion(
        "filtrar_lineas", "filtrar_lineas", "Quedarse con las líneas que dicen algo", "filtro",
        reglas=[], leer=_nada, explicar=lambda v: "Se queda con las líneas que dicen «%s»" % (v.get("texto") or "..."),
        entra="lineas", sale="lineas", ajustes={"texto": Ajuste("¿Qué texto tienen que tener?", "texto")}, categoria="datos",
    ),
    Accion(
        "lineas", "lineas", "Ordenar líneas, quitar repetidas o vacías", "accion",
        reglas=[(r"\b(?:ordena|ordenar|ordenalas|ordenalos|clasifica)\w* (?:\w+ ){0,3}?(?:lineas|renglones|palabras|lista)\b", 4),
                (r"\b(?:quita|quitar|elimina|eliminar|borra|borrar)\w* (?:\w+ ){0,3}?(?:lineas|renglones|filas) (?:repetidas|duplicadas|iguales|vacias|en blanco)\b", 4),
                (r"\b(?:da|dar|dale) la vuelta (?:a )?(?:las )?lineas\b|\binvierte\w* (?:las )?lineas\b", 4),
                (r"\b(?:lineas|texto|textos) (?:a|en) (?:mayusculas|minusculas)\b|\b(?:pasa|pon)\w* (?:\w+ ){0,3}?(?:en|a) (?:mayusculas|minusculas)\b(?! (?:los|el|sus) nombres?)", 3)],
        contra=(r"\bnombres?\b",),
        leer=_leer_lineas, explicar=lambda v: "%s (deja el resultado en un archivo nuevo junto al original)" % _FORMAS_LINEAS[v.get("_forma", "ordenar")],
        entra="archivos", sale="archivos", archivo="lineas_{_forma}", cambia=True, categoria="datos",
        ejemplos=("quita las líneas repetidas de lista.txt",),
    ),
    Accion(
        "resumen_csv", "resumen_csv", "Sumas, medias, máximos y mínimos de un CSV", "filtro",
        reglas=[(r"\b(?:media|medias|promedio|promedios|suma|sumas|total|totales|maximo|minimo|estadisticas|resumen)\b", 2),
                (r"\b(?:columna|columnas|csv|excel|hoja de calculo|tabla)\b", 2)],
        leer=_leer_csv, explicar=lambda v: "Calcula la suma, la media, el mínimo y el máximo de %s" % (
            "la columna «%s»" % v["columna"] if v.get("columna") else "cada columna con números"),
        entra="archivos", sale="filas", ajustes={"columna": Ajuste("¿De qué columna? (vacío = de todas)", "texto")},
        archivo="resumen_csv", categoria="datos", ejemplos=("calcula la media de la columna precio de ventas.csv",),
    ),
    # ---------------------------------------------------------------- el ordenador
    Accion(
        "cpu", "cpu", "Uso del procesador", "medida",
        reglas=[(r"\b(?:cpu|procesador|uso del procesador|carga del (?:ordenador|sistema|procesador))\b", 3),
                (r"\b(?:va|vaya|esta|este) (?:muy )?lento\b", 3)],
        leer=_leer_cpu, explicar=lambda v: "Mira el uso del procesador" + _cond(v), sale="medida",
        ajustes={"umbral": Ajuste("¿Avisar a partir de qué uso? (%)", "decimal")},
        archivo="vigilar_procesador", modo="cada", intervalo=60, categoria="sistema",
        ejemplos=("avísame si el procesador pasa del 90%",),
    ),
    Accion(
        "memoria", "memoria", "Memoria RAM usada", "medida",
        reglas=[(r"\b(?:memoria(?: ram)?|ram)\b", 3)],
        contra=(r"\bmemoria usb\b", r"\bpendrive\b", r"\bmemoria externa\b", r"\bque (?:mas|menos) memoria\b",
                r"\b(?:procesos|programas|aplicaciones) (?:\w+ ){0,3}?memoria\b"),
        leer=_leer_memoria, explicar=lambda v: "Mira la memoria RAM que se usa" + _cond(v), sale="medida",
        ajustes={"umbral": Ajuste("¿Avisar a partir de qué uso? (%)", "decimal")},
        archivo="vigilar_memoria", modo="cada", intervalo=60, categoria="sistema",
        ejemplos=("cada 5 minutos apunta la memoria usada en memoria.csv",),
    ),
    Accion(
        "disco", "disco", "Espacio en el disco", "medida",
        reglas=[(r"\b(?:disco(?: duro)?|espacio (?:libre|en (?:el )?disco|del disco|que queda)|almacenamiento)\b", 3)],
        contra=(r"\bdisco (?:duro )?externo\b", r"\bdisco usb\b"),
        leer=_leer_disco, explicar=lambda v: "Mira lo lleno que está el disco" + _cond(v), sale="medida",
        ajustes={"umbral": Ajuste("¿Avisar a partir de qué uso? (%)", "decimal"), "carpeta": Ajuste("¿De qué disco (una carpeta suya)?", "carpeta")},
        archivo="vigilar_disco", modo="cada", intervalo=600, categoria="sistema",
        ejemplos=("avísame si el disco está lleno al 90%",),
    ),
    Accion(
        "bateria", "bateria_", "Batería", "medida",
        reglas=[(r"\bbateria\b", 3), (r"\bcargador\b", 1)],
        leer=_leer_bateria, explicar=lambda v: "Mira la batería" + _cond(v), sale="medida",
        ajustes={"umbral": Ajuste("¿Avisar a partir de qué carga? (%)", "decimal")},
        archivo="vigilar_bateria", modo="cada", intervalo=60, categoria="sistema",
        ejemplos=("avísame cuando la batería baje del 20%",),
    ),
    Accion(
        "temperatura", "temperatura_", "Temperatura del ordenador", "medida",
        reglas=[(r"\b(?:temperatura|se calienta|se esta calentando|se recalienta|grados|calor)\b", 3)],
        leer=_leer_temperatura, explicar=lambda v: "Mira la temperatura" + _cond(v, " °C"), sale="medida",
        ajustes={"umbral": Ajuste("¿Avisar a partir de cuántos grados?", "decimal")},
        archivo="vigilar_temperatura", modo="cada", intervalo=60, categoria="sistema",
        ejemplos=("avísame si el ordenador pasa de 80 grados",),
    ),
    Accion(
        "encendido", "encendido", "Tiempo que lleva encendido", "medida",
        reglas=[(r"\b(?:cuanto (?:tiempo )?lleva encendido|tiempo (?:que lleva )?encendido|lleva encendido|uptime)\b", 4)],
        leer=lambda f, c: (lambda u: {"umbral": u[0], "_sentido": u[1]} if u[0] is not None else {})(L.umbral(f)),
        explicar=lambda v: "Mira cuánto tiempo lleva encendido el ordenador" + _cond(v, " horas"), sale="medida",
        ajustes={"umbral": Ajuste("¿Avisar a partir de cuántas horas?", "decimal")}, archivo="tiempo_encendido", categoria="sistema",
        modo="cada", intervalo=600,
        ejemplos=("avísame si el ordenador lleva encendido más de 8 horas",),
    ),
    Accion(
        "info_sistema", "info_sistema", "Información del ordenador", "fuente",
        reglas=[(r"\b(?:informacion|info|datos|caracteristicas|especificaciones|resumen) (?:del|de mi|de este) (?:sistema|ordenador|equipo|pc|portatil)\b", 4),
                (r"\bque ordenador tengo\b", 4)],
        leer=_nada, explicar=lambda v: "Reúne la información del ordenador (sistema, memoria, disco, IP)", sale="filas",
        archivo="info_del_ordenador", categoria="sistema", ejemplos=("muestra la información del ordenador",),
    ),
    Accion(
        "procesos", "procesos_", "Programas que más gastan", "fuente",
        reglas=[(r"\b(?:procesos|programas abiertos|aplicaciones abiertas|tareas abiertas|(?:programas|aplicaciones) que (?:mas )?(?:\w+ )?(?:gastan|consumen|usan|chupan)|lo que (?:mas )?(?:gasta|consume))\b", 4),
                (r"\bque (?:programas?|aplicaciones?) (?:\w+ )?(?:gastan?|consumen?|usan?) mas\b", 4)],
        leer=_leer_cuantos, explicar=lambda v: "Mira los %s programas que más %s gastan" % (v.get("cuantos") or 10, "procesador" if v.get("_por") == "cpu" else "memoria"),
        sale="filas", ajustes={"cuantos": Ajuste("¿Cuántos programas enseño?", "entero")}, archivo="programas_que_mas_gastan",
        categoria="sistema", ejemplos=("muestra los 5 programas que más memoria gastan",),
    ),
    Accion(
        "programa_abierto", "programa_abierto", "Saber si un programa está abierto (o se ha cerrado)", "medida",
        reglas=[(r"\b(?:si|cuando|en cuanto) (?:\w+ ){0,3}?(?:esta abierto|este abierto|se abra|se abre|se cierre|se cierra|esta cerrado|este cerrado|deje de funcionar|se cuelgue|se cuelga|no este abierto|no esta abierto)\b", 4)],
        contra=(r"\b(?:web|pagina|servidor)\b", r"\ue002"),
        leer=_leer_programa_abierto, explicar=lambda v: "Mira si %s está %s" % (v.get("programa") or "el programa", "cerrado" if v.get("_sentido") == "cerrado" else "abierto"),
        sale="medida", ajustes={"programa": Ajuste("¿Qué programa?", "texto")}, obligatorios=("programa",),
        archivo="vigilar_{programa}", modo="cada", intervalo=30, categoria="sistema",
        ejemplos=("avísame si se cierra spotify",),
    ),
    Accion(
        "cerrar_programa", "cerrar_programa", "Cerrar un programa", "accion",
        reglas=[(V("cerrar/cierr", "matar", "finalizar") + r" (?:\w+ ){0,2}?(?:el programa|la aplicacion|el proceso|la app|el juego|%s)\b" % _PROGRAMAS, 4)],
        contra=(r"\bse (?:cierre|cierra)\b", r"\bcerrad[oa]\b"),
        leer=_leer_programa, explicar=lambda v: "Cierra %s (pregunta antes)" % (v.get("programa") or "el programa"),
        ajustes={"programa": Ajuste("¿Qué programa cierro?", "texto")}, obligatorios=("programa",),
        archivo="cerrar_{programa}", cambia=True, peligrosa=True, categoria="sistema",
        ejemplos=("a las 23:00 cierra steam",),
    ),
    Accion(
        "abrir", "abrir", "Abrir una web, un archivo, una carpeta o un programa", "accion",
        reglas=[(V("abrir", "lanzar", "arrancar", "iniciar") + r" (?:\w+ ){0,3}?(?:\ue002|\ue004|\ue003|la web|la pagina|el programa|la aplicacion|%s)" % _PROGRAMAS, 4)],
        contra=(r"\b(?:zip|zips|rar|comprimidos?)\b", r"\b(?:comando|orden|script)\b"),
        leer=_leer_abrir, explicar=lambda v: "Abre %s" % (v.get("que") or "lo que elijas"),
        ajustes={"que": Ajuste("¿Qué abro? (una web, un archivo o un programa)", "texto")}, obligatorios=("que",),
        archivo="abrir_{que}", cambia=True, categoria="sistema",
        ejemplos=("cada día a las 9:00 abre https://calendar.example.com",),
    ),
    Accion(
        "apagar", "apagar", "Apagar, reiniciar, suspender o bloquear el ordenador", "accion",
        reglas=[(r"\b(?:apaga|apagar|apague|apagalo|apagues|reinicia|reiniciar|reinicie|reinicialo|suspende|suspender|suspenda|hiberna|hibernar|bloquea|bloquear|bloquee)\b(?: (?:\w+ ){0,2}?(?:ordenador|equipo|pc|portatil|pantalla|sesion|maquina))?", 4)],
        contra=(r"\b(?:luz|luces|wifi|bluetooth|alarma)\b",),
        leer=_leer_apagar, explicar=lambda v: "%s el ordenador (pregunta antes; sin preguntar solo con --si)" % {
            "apagar": "Apaga", "reiniciar": "Reinicia", "suspender": "Suspende", "bloquear": "Bloquea"}[v.get("_como", "apagar")],
        archivo="{_como}_ordenador", cambia=True, peligrosa=True, categoria="sistema",
        ejemplos=("apaga el ordenador a las 23:30",),
    ),
    Accion(
        "vaciar_papelera", "vaciar_papelera", "Vaciar la papelera", "accion",
        reglas=[(r"\b(?:vacia|vaciar|vacie|vacies|limpia|limpiar|limpie)\w* (?:la )?papelera\b", 5),
                (V("borrar", "eliminar", "limpiar") + r" (?:\w+ ){0,4}?(?:de|en) la papelera\b", 6)],
        leer=_nada, explicar=lambda v: "Vacía la papelera (pregunta antes)", archivo="vaciar_papelera", cambia=True,
        peligrosa=True, categoria="sistema", ejemplos=("vacía la papelera todos los lunes",),
    ),
    Accion(
        "ejecutar", "ejecutar", "Ejecutar una orden del sistema", "accion",
        reglas=[(r"\b(?:ejecuta|ejecutar|ejecute|lanza|lanzar|corre|correr)\w* (?:el |la |este |esta )?(?:comando |orden |script |programa )?(?:\ue001|\ue004)", 4)],
        leer=_leer_ejecutar, explicar=lambda v: "Ejecuta «%s»" % (v.get("orden") or "..."), sale="texto",
        ajustes={"orden": Ajuste("¿Qué orden ejecuto?", "texto")}, obligatorios=("orden",), archivo="ejecutar_orden",
        cambia=True, categoria="sistema", ejemplos=('cada hora ejecuta "git pull" y guarda lo que salga en git.txt',),
    ),
    # ---------------------------------------------------------------- la red
    Accion(
        "web_funciona", "web_funciona", "Comprobar si una web funciona (y avisar si se cae)", "medida",
        reglas=[(r"\b(?:funciona|funcione|esta caida|este caida|se cae|se caiga|caida|responde|responda|activa|disponible|online|en linea|arriba|operativa|deja de funcionar|no funciona|falla|falle|vuelva)\b", 2),
                (r"\ue002", 2), (V("vigilar", "monitorizar", "comprobar", "revisar", "controlar") + r" (?:\w+ ){0,3}?(?:la web|la pagina|el servidor|\ue002)", 1)],
        contra=(r"\bcambi", r"\bprecio\b", r"\b(?:enlaces|links|titulares|titulos|noticias)\b", V("descargar", "bajar"),
                r"\b(?:aparezca|aparece|salga|sale|ponga|pone|diga|dice|contenga|contiene) (?:\w+ ){0,3}?\ue001"),
        leer=_leer_web_funciona, explicar=lambda v: "Comprueba si %s funciona" % (v.get("url") or "la web"), sale="medida",
        ajustes={"url": Ajuste("¿Qué web? (por ejemplo https://ejemplo.com)", "url")}, obligatorios=("url",),
        archivo="vigilar_web", modo="cada", intervalo=300, categoria="red",
        ejemplos=("comprueba cada 5 minutos si https://ejemplo.com funciona y avísame si se cae",),
    ),
    Accion(
        "ping", "hacer_ping", "Hacer ping (saber si un ordenador o el router responde)", "medida",
        reglas=[(r"\bping\b", 4), (r"\b(?:responde|esta encendido|este encendido|sigue conectado|esta conectado)\b(?: (?:\w+ ){0,3}?)?(?:\ue008|\ue002|router)", 3),
                (r"\b(?:hay|tengo|haya|tenga|se va|se vaya|se cae|se caiga|se corta|se corte|falla|falle|vuelve|vuelva) (?:la )?(?:conexion(?: a)? )?internet\b|\bconexion a internet\b", 4),
                (r"\brouter\b", 2),
                (r"\b(?:router|modem|servidor|ordenador|equipo|\ue008\ue000*|\ue002\ue000*) (?:\w+ ){0,3}?(?:responde|responda|responder|deja de responder|no responde|se cae|se caiga|caido)\b", 2)],
        leer=_leer_ping, explicar=lambda v: "Hace ping a %s" % (v.get("host") or "el ordenador que elijas"), sale="medida",
        ajustes={"host": Ajuste("¿A qué ordenador o web hago ping? (una IP, un nombre o router)", "texto"),
                 "umbral": Ajuste("¿Avisar si tarda más de cuántos milisegundos?", "decimal")},
        obligatorios=("host",), archivo="ping_{host}", modo="cada", intervalo=60, categoria="red",
        ejemplos=("avísame si el router deja de responder",),
    ),
    Accion(
        "puertos", "puertos", "Ver los puertos abiertos (de tu ordenador o de otro)", "fuente",
        reglas=[(r"\bpuertos?\b", 4), (V("escanear"), 3)],
        leer=_leer_puertos, explicar=lambda v: "Mira qué puertos están abiertos en %s" % ("tu ordenador" if v.get("host") in (None, "127.0.0.1") else v["host"]),
        sale="filas", ajustes={"host": Ajuste("¿Qué ordenador miro? (127.0.0.1 es el tuyo)", "texto"),
                               "puertos": Ajuste("¿Qué puertos? (22, 80, 443 o 1-1024; vacío = los comunes)", "puertos")},
        archivo="puertos_abiertos", categoria="red", ejemplos=("avísame si se abre un puerto nuevo en mi ordenador",),
    ),
    Accion(
        "dispositivos", "dispositivos", "Aparatos conectados a tu red", "fuente",
        reglas=[(r"\b(?:dispositivos?|aparatos?|equipos?|moviles?|ordenadores?|cacharros?|maquinas?) (?:\w+ ){0,4}?(?:red|wifi|conectados?)\b", 4),
                (r"\bse (?:conecta|conecte|conectan|conecten|mete|meta) (?:\w+ ){0,3}?(?:a|en) (?:mi|la) (?:red|wifi)\b", 4),
                (r"\bquien (?:esta|se conecta|se ha conectado|hay|se mete) (?:en|a) (?:mi|la) (?:red|wifi)\b", 4), (r"\bintrusos\b", 3)],
        leer=_nada, explicar=lambda v: "Busca los aparatos conectados a tu red (solo la red de casa)", sale="filas",
        archivo="dispositivos_de_la_red", categoria="red", ejemplos=("avísame si se conecta un aparato nuevo a mi red",),
    ),
    Accion(
        "descargar", "descargar", "Descargar un archivo de internet", "fuente",
        reglas=[(V("descargar") + r"|\b(?:bajame|bajate|bajar|bajalo|bajala|bajalos|bajalas|baja)\b(?! (?:de|del|a|al|por|un|una|el|la|mas|menos|hasta) )", 2),
                (r"\ue002", 2)],
        leer=_leer_descargar, explicar=lambda v: "Descarga %s en %s" % (v.get("url") or "la dirección que elijas", bonito(v.get("carpeta") or "descargas", "carpeta")),
        sale="archivos", ajustes={"url": Ajuste("¿Qué dirección descargo?", "url"), "carpeta": Ajuste("¿En qué carpeta lo guardo?", "carpeta")},
        obligatorios=("url",), archivo="descargar", cambia=True, categoria="red",
        ejemplos=("cada día a las 8:00 descarga https://ejemplo.com/informe.pdf en documentos",),
    ),
    Accion(
        "cambios_web", "cambios_web", "Avisar cuando cambia una página web", "medida",
        reglas=[(r"\bcambi\w*\b", 2), (r"\ue002", 2), (r"\b(?:se actualice|se actualiza|actualicen|novedades|algo nuevo)\b", 2)],
        contra=(r"\bprecio\b", r"\ue001"),
        leer=_leer_url, explicar=lambda v: "Mira si ha cambiado %s (y dice qué ha cambiado)" % (v.get("url") or "la página"), sale="medida",
        ajustes={"url": Ajuste("¿Qué página vigilo?", "url")}, obligatorios=("url",), archivo="cambios_en_web",
        modo="cada", intervalo=900, categoria="red", ejemplos=("avísame cuando cambie https://ejemplo.com/noticias",),
    ),
    Accion(
        "web_contiene", "web_contiene", "Avisar cuando aparece (o desaparece) un texto en una web", "medida",
        reglas=[(r"\b(?:aparezca|aparece|salga|sale|ponga|pone|diga|dice|contenga|contiene|desaparezca|desaparece|haya)\b (?:\w+ ){0,3}?\ue001", 2), (r"\ue002", 2)],
        leer=_leer_web_contiene, explicar=lambda v: "Mira si %s «%s» en %s" % ("desaparece" if v.get("_sentido") == "desaparece" else "aparece", v.get("texto") or "...", v.get("url") or "la página"),
        sale="medida", ajustes={"url": Ajuste("¿Qué página miro?", "url"), "texto": Ajuste("¿Qué texto busco?", "texto")},
        obligatorios=("url", "texto"), archivo="texto_en_web", modo="cada", intervalo=600, categoria="red",
        ejemplos=('avísame cuando en https://tienda.example.com/producto aparezca "disponible"',),
    ),
    Accion(
        "numero_web", "numero_web", "Vigilar un precio o un número de una web", "medida",
        reglas=[(r"\b(?:precio|precios|cotizacion|valor)\b", 2), (r"\ue002", 2)],
        leer=_leer_numero_web, explicar=lambda v: "Lee el precio de %s%s" % (v.get("url") or "la página", _cond(v, "")), sale="medida",
        ajustes={"url": Ajuste("¿Qué página?", "url"), "cerca_de": Ajuste("¿Qué texto va justo antes del número? (vacío = el primer precio)", "texto"),
                 "umbral": Ajuste("¿Avisar si baja de (o pasa de) cuánto?", "decimal")},
        obligatorios=("url",), archivo="vigilar_precio", modo="cada", intervalo=3600, categoria="red",
        ejemplos=("vigila el precio de https://tienda.example.com/tele y avísame si baja de 300",),
    ),
    Accion(
        "enlaces_web", "enlaces_web", "Sacar los enlaces de una web", "fuente",
        reglas=[(r"\b(?:enlaces|links|vinculos)\b", 3), (r"\ue002", 2)],
        leer=_leer_url, explicar=lambda v: "Saca los enlaces de %s" % (v.get("url") or "la página"), sale="filas",
        ajustes={"url": Ajuste("¿De qué página?", "url")}, obligatorios=("url",), archivo="enlaces_de_web", categoria="red",
        ejemplos=("guarda los enlaces de https://ejemplo.com en enlaces.csv",),
    ),
    Accion(
        "titulares_web", "titulares_web", "Sacar los titulares de una web", "fuente",
        reglas=[(r"\b(?:titulares|titulos|noticias|cabeceras)\b", 3), (r"\ue002", 2)],
        leer=_leer_url, explicar=lambda v: "Saca los titulares de %s" % (v.get("url") or "la página"), sale="filas",
        ajustes={"url": Ajuste("¿De qué página?", "url")}, obligatorios=("url",), archivo="titulares_de_web", categoria="red",
        ejemplos=("cada mañana enséñame los titulares de https://ejemplo.com",),
    ),
    Accion(
        "texto_web", "texto_web", "Leer el texto de una web", "fuente",
        reglas=[(r"\btexto (?:de|del|de la) (?:\w+ ){0,2}?\ue002", 4), (r"\b(?:lee|leer|leeme|copia|copiar|guarda|guardar)\w* (?:\w+ ){0,2}?(?:la web|la pagina) \ue002", 4)],
        leer=_leer_url, explicar=lambda v: "Lee el texto de %s" % (v.get("url") or "la página"), sale="texto",
        ajustes={"url": Ajuste("¿De qué página?", "url")}, obligatorios=("url",), archivo="texto_de_web", categoria="red",
        ejemplos=("guarda el texto de https://ejemplo.com en pagina.txt",),
    ),
    Accion(
        "mi_ip", "mi_ip", "Tu IP en la red", "medida",
        reglas=[(r"\b(?:mi )?(?:ip|direccion ip)(?: local)?\b", 3)],
        contra=(r"\ue008", r"\bips\b"),
        leer=_nada, explicar=lambda v: "Mira tu IP en la red", sale="medida", archivo="mi_ip", categoria="red",
        ejemplos=("dime mi ip",),
    ),
    Accion(
        "solo_nuevos", "solo_nuevos", "Quedarse solo con lo nuevo", "filtro",
        reglas=[], leer=_nada, explicar=lambda v: "Se queda solo con lo nuevo (lo que no había la vez anterior)",
        entra="nada", sale="igual", categoria="datos",
    ),
    # ---------------------------------------------------------------- el tiempo
    Accion(
        "recordatorio", "recordatorio", "Recordatorios y alarmas", "fuente",
        reglas=[(V("recordar/recuerd", "acordar/acuerd"), 4), (r"\b(?:recordatorio|recordatorios|alarma|despertador)\b", 4),
                (r"\b(?:avisame|avise|avisarme|avisanos|aviso) (?:de que|para que|para) \w+", 4)],
        contra=(r"\b(?:bateria|disco|memoria|cpu|procesador|temperatura|web|pagina|archivo|archivos|carpeta)\b",),
        leer=_leer_recordatorio, explicar=lambda v: "Te recuerda: «%s»" % (v.get("mensaje") or "¡Recordatorio!"), sale="texto",
        ajustes={"mensaje": Ajuste("¿Qué te recuerdo?", "texto")}, archivo="recordar_{mensaje}", modo="cada", intervalo=3600,
        categoria="tiempo", ejemplos=("recuérdame beber agua cada hora", "una alarma a las 7:30 de lunes a viernes que diga levántate"),
    ),
    Accion(
        "cuenta_atras", "cuenta_atras", "Cuántos días faltan para una fecha", "medida",
        reglas=[(r"\bcuant[oa]s? (?:dias )?(?:faltan?|quedan?)\b", 4), (r"\bcuenta atras\b", 4)],
        contra=(r"\b(?:cuenta atras|temporizador) " + _RE_DURACION, r"\btemporizador\b"),
        leer=_leer_cuenta_atras, explicar=lambda v: "Cuenta los días que faltan para %s" % (v.get("fecha") or "la fecha que elijas"), sale="medida",
        ajustes={"fecha": Ajuste("¿Para qué fecha? (25/12/2027, navidad...)", "texto")}, obligatorios=("fecha",),
        archivo="cuenta_atras", categoria="tiempo", ejemplos=("cada mañana dime cuántos días faltan para navidad",),
    ),
    Accion(
        "escribir_archivo", "escribir_archivo", "Crear un archivo de texto o apuntar algo en él (con la fecha, la hora...)", "accion",
        reglas=[(V("crear", "escribir", "generar") + r" (?:\w+ ){0,2}?(?:un |una |el |la |nuevo |nueva )?(?:archivo|fichero|documento|nota|txt)s?\b", 3),
                (V("crear", "escribir", "generar") + r" (?:el |un )?(?:archivo |fichero )?\ue004", 4),
                (V("apuntar", "anotar", "anadir", "agregar", "escribir") + r" (?:\w+ ){0,3}?(?:\ue001|la fecha|la hora)", 4)],
        contra=(r"\bcarpetas?\b", r"\b(?:zip|comprimido|copia de seguridad|copias de seguridad)\b",
                r"\b(?:memoria|cpu|procesador|disco|bateria|temperatura|precio|ip)\b"),
        leer=_leer_escribir_archivo, explicar=_explicar_escribir_archivo,
        ajustes={"archivo": Ajuste("¿En qué archivo escribo? ({fecha} y {hora} se cambian solas)", "texto"),
                 "texto": Ajuste("¿Qué escribo? ({fecha} y {hora} se cambian solas)", "texto")},
        archivo="crear_archivo", cambia=True, categoria="archivos",
        ejemplos=("cada hora crea un archivo con la fecha", 'cada día a las 9 apunta "buenos días" en diario.txt'),
    ),
    Accion(
        "temporizador", "temporizador", "Temporizador: cuenta hacia atrás y avisa al terminar", "fuente",
        reglas=[(r"\btemporizador\b", 4), (r"\b(?:cuenta atras|cronometro|alarma|reloj) " + _RE_DURACION, 5),
                (r"\b(?:cuenta|cuentame|cuente|contar) (?:hacia atras )?(?:%s) %s\b" % (NUMERO, L.UNIDAD_DE_TIEMPO), 4)],
        leer=_leer_temporizador, explicar=lambda v: "Cuenta %s hacia atrás (lo ves en la pantalla) y avisa al terminar" % _texto_duracion(v.get("duracion")),
        sale="medida", ajustes={"duracion": Ajuste("¿Cuánto tiempo? (25m, 30s, 1h...)", "intervalo"),
                                "mensaje": Ajuste("¿Qué digo al terminar?", "texto")},
        obligatorios=("duracion",), archivo="temporizador", categoria="tiempo",
        ejemplos=("un temporizador de 25 minutos", "cuenta atrás de 5 minutos"),
    ),
    Accion(
        "decir_hora", "decir_hora", "La hora", "medida",
        reglas=[(r"\b(?:la hora|que hora es|hora que es)\b", 3)],
        leer=_nada, explicar=lambda v: "Mira la hora", sale="medida", archivo="decir_la_hora", categoria="tiempo",
        ejemplos=("dime la hora en voz alta cada hora",),
    ),
    # ---------------------------------------------------------------- enseñar, guardar y avisar
    Accion(
        "mostrar", "mostrar", "Enseñarlo en la pantalla", "salida",
        reglas=[(V("mostrar/muestr", "ensenar", "listar", "imprimir", "visualizar") + r"|\b(?:dime|di|dinos|diga|digame|dimelo|ver|veo|pantalla|en pantalla|por pantalla)\b", 3)],
        leer=_nada, explicar=lambda v: "Lo enseña en la pantalla", archivo="mostrar", categoria="avisos",
    ),
    Accion(
        "guardar", "guardar", "Guardarlo en un archivo (CSV, JSON o texto)", "salida",
        reglas=[(V("guardar", "apuntar", "anotar", "registrar", "exportar", "almacenar"), 2),
                (r"\b(?:en|a) (?:un |una |el |la )?(?:archivo|fichero|csv|json|excel|txt|registro|hoja|tabla|informe)\b", 2),
                (r"\ue004", 2), (r"\blleva\w* (?:un )?registro\b|\bhistorial\b", 4)],
        contra=(r"\bcopias? de (?:seguridad|respaldo)\b",),
        leer=_leer_guardar, explicar=lambda v: "Lo apunta en %s" % str(v.get("archivo", "un archivo")).replace("{nombre}", "un archivo junto a la herramienta "),
        ajustes={"archivo": Ajuste("¿En qué archivo lo guardo? (.csv, .json o .txt)", "texto")}, archivo="guardar", categoria="avisos",
    ),
    Accion(
        "avisar", "avisar", "Avisarte (notificación, pitido y mensaje)", "salida",
        reglas=[(r"\b(?:avisa|avisame|avise|avises|avisen|avisar|avisarme|avisanos|aviso|avisos|notifica|notificame|notifique|notifiques|notificar|notificarme|notificacion|notificaciones|alerta|alertame|alerte|alertes|alertar|alertarme|pitido|que suene|suene|pite)\b", 3)],
        leer=_leer_avisar, explicar=lambda v: "Te avisa (notificación, pitido y mensaje)" + (": «%s»" % v["mensaje"] if v.get("mensaje") else ""),
        ajustes={"mensaje": Ajuste("¿Qué mensaje? (vacío = lo que haya pasado)", "texto")}, archivo="avisos", categoria="avisos",
    ),
    Accion(
        "hablar", "hablar", "Decirlo en voz alta", "salida",
        reglas=[(r"\b(?:en voz alta|hablando|que hable|con voz|por voz|por los altavoces|que lo diga|que me lo diga|leemelo|dilo)\b", 4), (V("hablar"), 3)],
        leer=_leer_hablar, explicar=lambda v: "Lo dice en voz alta" + (": «%s»" % v["mensaje"] if v.get("mensaje") else ""),
        ajustes={"mensaje": Ajuste("¿Qué digo? (vacío = lo que haya salido)", "texto")}, archivo="hablar", categoria="avisos",
    ),
]

ACCIONES.append(Accion(
    "codigo", "codigo", "Lo que se dice en español telegráfico (crear carpetas y archivos, cuentas, preguntar...)",
    "accion", reglas=[], leer=_nada, explicar=lambda v: "Hace: «%s»" % v.get("_frase", "..."),
    archivo="herramienta", cambia=True, categoria="otros",
))

_POR_CLAVE = {a.clave: a for a in ACCIONES}


def accion(clave: str) -> Accion:
    return _POR_CLAVE[clave]
