"""Crear programas: «créame un programa que pida el nombre y salude», «hazme una
calculadora en python», «un juego del ahorcado».

Aquí se reconoce que se pide un programa, se decide cuál (uno del catálogo o
uno hecho a partir de la descripción) y se escribe el archivo ``.py`` en la
carpeta. Nunca se enseña el código: se dice qué se ha creado y cómo se usa.

Todo es nuestro: el catálogo son plantillas escritas a mano y la descripción
se convierte con reglas (:mod:`.describir`). No se usa ningún modelo ni
servicio de fuera.
"""

from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from ..normalizar import preparar
from .catalogo import PLANTILLAS, Plantilla, buscar_plantilla, cifras, juegos_que_se_saben, llano
from .describir import Descripcion, describir, verbo_de
from .exportar import NoSePuedeExportar, programa_python

__all__ = [
    "Creado",
    "Pedido",
    "Pregunta",
    "Programa",
    "entender_pedido",
    "escribir_programa",
    "nombre_de_archivo",
    "programa_de_lineas",
    "programa_para",
    "ruta_libre",
]


@dataclass
class Pedido:
    """Lo que se ha entendido de «créame un programa…»."""

    texto: str
    #: El nombre que se ha pedido para el archivo («hola.py»), si se ha dicho.
    archivo: str = ""
    #: La carpeta donde dejarlo («en la carpeta proyectos»), si se ha dicho.
    carpeta: str = ""
    #: Lo que tiene que hacer («pida el nombre y salude»), sin el «que».
    descripcion: str = ""
    #: Lo que se pide: «programa», «juego», «calculadora»...
    cosa: str = ""
    #: El resto de la frase (sin el verbo, el nombre ni la carpeta), ya llano.
    resto: str = ""
    #: True si se ha dicho «crea el programa hola.py:» (las líneas vienen después).
    bloque: bool = False

    @property
    def es_juego(self) -> bool:
        return self.cosa in ("juego", "juegos", "videojuego", "minijuego", "jueguito")


@dataclass
class Programa:
    """Un programa listo para escribirse."""

    archivo: str
    descripcion: str
    uso: str
    plantilla: Optional[Plantilla] = None
    pedido_llano: str = ""
    #: Para los programas que salen de una descripción (o de líneas en español):
    codigo_python: str = ""
    en_espanol: List[str] = field(default_factory=list)
    detalle: str = ""

    def codigo(self, archivo: str) -> str:
        """El código del programa, sabiendo ya cómo se llama su archivo (algunos lo dicen al empezar)."""
        if self.plantilla is not None:
            codigo, _ = self.plantilla.rellenar(self.pedido_llano, archivo=os.path.basename(archivo))
            return codigo
        return self.codigo_python


@dataclass
class Pregunta:
    """Falta algo para saber qué programa crear: se dice qué, con ejemplos de cómo pedirlo entero."""

    texto: str
    #: «juego» (qué juego), «descripcion» (qué tiene que hacer) o «no_entendido».
    tipo: str
    ejemplos: List[str] = field(default_factory=list)
    no_entendido: List[str] = field(default_factory=list)


@dataclass
class Creado:
    ruta: str
    programa: Programa
    #: El nombre que se pidió, si ya existía y se ha usado otro.
    ocupado: str = ""
    carpeta_nueva: bool = False


# ----------------------------------------------------------------------
# Reconocer el pedido
# ----------------------------------------------------------------------
_VERBOS = (
    r"crea(?:me|r|melo|mela|rme)?|haz(?:me)?|hacer(?:me)?|genera(?:me|r)?|escribe(?:me)?|escribir(?:me)?"
    r"|programa(?:me|r)?|construye(?:me)?|construir(?:me)?|desarrolla(?:me|r)?|monta(?:me|r)?|prepara(?:me|r)?"
    r"|dame|disena(?:me|r)?|codifica(?:me|r)?|implementa(?:me|r)?|inventa(?:me|r)?|fabrica(?:me|r)?"
    r"|quiero que (?:me )?(?:crees|hagas|programes|escribas|generes|montes|prepares|construyas)"
    r"|que (?:me )?(?:crees|hagas|programes|escribas|generes)"
)
#: Verbos con los que «una calculadora» ya es pedir un programa (sin decir «programa»).
_VERBOS_PARA_MI = re.compile(
    r"^(?:crea(?:me|r)?|hazme|genera(?:me|r)?|escribe(?:me)?|programa(?:me|r)?|construye(?:me)?|desarrolla(?:me|r)?"
    r"|monta(?:me|r)?|prepara(?:me|r)?|dame|disena(?:me|r)?|codifica(?:me|r)?|implementa(?:me|r)?)$"
)
_DETERMINANTES = (
    r"un|una|el|la|mi|nuevo|nueva|otro|otra|pequeno|pequena|sencillo|sencilla|simple|basico|basica|mini|buen|buena"
)
_COSAS = (
    r"programa|programas|programita|software|app|aplicacion|aplicaciones|script|juego|juegos|jueguito|videojuego"
    r"|minijuego|herramienta|utilidad|codigo|bot|archivo (?:de |en )?python|fichero (?:de |en )?python"
)
_RE_PEDIDO = re.compile(
    r"^(?:(?P<verbo>%s)\s+)?(?P<det>(?:(?:%s)\s+)*)(?P<cosa>%s)(?![\w.\-])(?P<resto>.*)$" % (_VERBOS, _DETERMINANTES, _COSAS)
)
_RE_SOLO_EN_PYTHON = re.compile(r"^(?:(?:%s)\s+)*(?P<resto>.+?\s+en python)$" % _DETERMINANTES)
_RE_PEDIDO_RELAJADO = re.compile(r"^(?P<verbo>\w+)\s+(?P<det>(?:(?:%s)\s+)+)(?P<resto>.+)$" % _DETERMINANTES)

_RE_LLAMADO = re.compile(
    r"\s*(?:,\s*)?\b(?:llamad[oa]|que se llame|que se llama|con (?:el )?nombre(?: de)?|de nombre|con nombre)\s+"
    r"(?P<nombre>\"[^\"]+\"|«[^»]+»|'[^']+'"
    r"|[\w\-./]+(?:\s+(?!(?:que|para|en|con|y|donde|el|la|de|del|al|a)\b)[\w\-./]+){0,3})"
)
_RE_ARCHIVO_PY = re.compile(r"(?<![\w./\-])(?P<nombre>[\w\-./]+\.py)(?![\w.])")
_RE_CARPETA = re.compile(
    r"\s*(?:,\s*)?\b(?:en|dentro de)\s+(?:la carpeta|el directorio|la carpeta llamada|el directorio llamado|mi carpeta)\s+"
    r"(?P<carpeta>\"[^\"]+\"|«[^»]+»|'[^']+'|[\w\-./~]+)"
)
_RE_EN_PYTHON = re.compile(r"\s*\b(?:en|con|de|para|usando|utilizando)\s+(?:el lenguaje\s+)?(?:python ?3?|py)\b")
_RE_DESCRIPCION = re.compile(
    r"\b(?:que|para que|para|con el que|con la que|en el que|en la que|donde|el cual|la cual|capaz de|con el cual"
    r"|que sirva para|que me sirva para|y que)\s+(?P<descripcion>.+)$"
)


def _sin_comillas(texto: str) -> str:
    return texto.strip().strip("\"'«»“”").strip()


def _quitar(texto: str, normal: str, m: "re.Match[str]") -> "tuple[str, str]":
    return (texto[: m.start()] + " " + texto[m.end():]), (normal[: m.start()] + " " + normal[m.end():])


def entender_pedido(texto: str, relajado: bool = False) -> Optional[Pedido]:
    """El pedido de un programa que hay en la frase, o None si no se pide ningún programa.

    Con ``relajado`` también vale nombrar un programa del catálogo sin decir
    «programa» («créame una calculadora»): sirve cuando la frase no se
    entiende como orden.
    """
    if "\n" in texto.strip():
        return None
    limpio = preparar(texto)
    original, normal = limpio.original, limpio.normalizado
    if not original:
        return None
    carpeta = ""
    encontrado = _RE_CARPETA.search(normal)
    if encontrado:  # «crea en la carpeta proyectos un programa…»: la carpeta puede ir en cualquier sitio
        carpeta = _sin_comillas(original[encontrado.start("carpeta"):encontrado.end("carpeta")]).rstrip(":")
        original, normal = _quitar(original, normal, encontrado)
        original, normal = " ".join(original.split()), " ".join(normal.split())
    m = _RE_PEDIDO.match(normal)
    if m:
        if not m.group("verbo") and not (m.group("det") or original != texto.strip(" ¿?¡!.")):
            # «programa que pida el nombre»: sin verbo ni artículo solo vale si queda claro
            if not m.group("resto").strip():
                return None
            if m.group("cosa").endswith("s") and not re.match(r"\s*(?:,\s*)?(?:que|para|en python)\b", m.group("resto")):
                return None  # «programas abiertos», «aplicaciones activas»: es ver los que funcionan, no pedir uno
        cosa = re.sub(r"\s+", " ", m.group("cosa"))
        pedido = Pedido(texto=texto, cosa=cosa)
        resto_original, resto_normal = original[m.start("resto"):], normal[m.start("resto"):]
    elif relajado and _RE_SOLO_EN_PYTHON.match(normal):
        # «una calculadora en python», «(quiero) un juego del ahorcado en python»: sin verbo, pero dice «en python»
        m = _RE_SOLO_EN_PYTHON.match(normal)
        assert m is not None
        if buscar_plantilla(llano(m.group("resto"))) is None:
            return None
        pedido = Pedido(texto=texto, cosa="")
        resto_original, resto_normal = original[m.start("resto"):], normal[m.start("resto"):]
    elif relajado:
        m = _RE_PEDIDO_RELAJADO.match(normal)
        if not m or not _VERBOS_PARA_MI.match(m.group("verbo")):
            return None
        if buscar_plantilla(llano(normal[m.start("resto"):])) is None:
            return None
        pedido = Pedido(texto=texto, cosa="")
        resto_original, resto_normal = original[m.start("resto"):], normal[m.start("resto"):]
    else:
        return None
    pedido.carpeta = carpeta
    # El nombre: «llamado hola», «que se llame hola», «hola.py».
    encontrado = _RE_LLAMADO.search(resto_normal)
    if encontrado:
        pedido.archivo = _sin_comillas(resto_original[encontrado.start("nombre"):encontrado.end("nombre")]).rstrip(":")
        resto_original, resto_normal = _quitar(resto_original, resto_normal, encontrado)
    if not pedido.archivo:
        encontrado = _RE_ARCHIVO_PY.search(resto_normal)
        if encontrado:
            pedido.archivo = resto_original[encontrado.start("nombre"):encontrado.end("nombre")]
            resto_original, resto_normal = _quitar(resto_original, resto_normal, encontrado)
    encontrado = _RE_EN_PYTHON.search(resto_normal)
    if encontrado:
        resto_original, resto_normal = _quitar(resto_original, resto_normal, encontrado)
    if resto_original.rstrip().endswith(":"):
        pedido.bloque = True
        resto_original = resto_original.rstrip()[:-1]
        resto_normal = resto_normal.rstrip()[:-1]
    encontrado = _RE_DESCRIPCION.search(resto_normal)
    if encontrado:
        pedido.descripcion = resto_original[encontrado.start("descripcion"):].strip(" .")
    pedido.resto = llano(cifras(resto_original))
    if pedido.archivo and "/" in pedido.archivo and not pedido.carpeta:
        pedido.carpeta, pedido.archivo = os.path.split(pedido.archivo)
    return pedido


# ----------------------------------------------------------------------
# Decidir qué programa
# ----------------------------------------------------------------------
_RE_NOMBRE_DE_ARCHIVO = re.compile(
    r"(?<!\S)\S+\.(?:txt|csv|py|es|json|md|log|zip|jpg|jpeg|png|gif|pdf|html|htm|xml|docx?|xlsx?|odt|ods|mp3|mp4|wav)(?!\S)"
)


def _sin_archivos(n: str) -> str:
    """Sin los nombres de archivo («contactos.txt» no es pedir una agenda; «192.168.1.1» sí se queda)."""
    return _RE_NOMBRE_DE_ARCHIVO.sub(" ", n)


def _plantilla_y_frase(n: str) -> Optional[Tuple[Plantilla, str]]:
    """Como :func:`buscar_plantilla` (sin pistas), pero diciendo también con qué nombre se ha encontrado."""
    mejor: Optional[Tuple[Plantilla, str]] = None
    for candidata in PLANTILLAS:
        for frase in candidata.nombres:
            if (mejor is None or len(frase) > len(mejor[1])) and re.search(r"(?<!\w)%s(?!\w)" % re.escape(frase), n):
                mejor = (candidata, frase)
    return mejor


def _programa_de_plantilla(plantilla: Plantilla, pedido: Pedido) -> Programa:
    n = _sin_archivos(llano(cifras(pedido.texto)))
    _, valores = plantilla.rellenar(n)
    detalle = plantilla.detalle(valores) if plantilla.detalle is not None else ""
    return Programa(
        archivo=plantilla.archivo + ".py",
        descripcion=plantilla.descripcion,
        uso=plantilla.uso,
        plantilla=plantilla,
        pedido_llano=n,
        detalle=detalle,
    )


def programa_de_lineas(lineas: List[str], descripcion: str, nombre: str = "programa", traduccion=None) -> Programa:
    """Un programa de Python hecho con líneas en español telegráfico (las de una descripción o las que se escriben).

    :raises NoSePuedeExportar: si usa algo que solo funciona dentro del transpilador.
    """
    if traduccion is None:
        from ..python_es import Traductor

        traduccion = Traductor().traducir("\n".join(lineas))
    codigo = programa_python(
        traduccion.codigo,
        titulo=_con_mayuscula(descripcion) if descripcion else "Programa creado con el Transpilador",
        explicacion="Lo creó el Transpilador a partir de lo que se le pidió.",
        en_espanol="\n".join(lineas),
    )
    pide = "pedir" in traduccion.codigo or "input(" in traduccion.codigo
    bucle = "while True" in traduccion.codigo
    if bucle:
        uso = "Ejecútalo y verás cómo funciona; para pararlo, pulsa Ctrl+C."
    elif pide:
        uso = "Ejecútalo y contesta a lo que te pregunte."
    else:
        uso = "Ejecútalo y verás el resultado."
    return Programa(archivo=nombre + ".py", descripcion=descripcion, uso=uso, codigo_python=codigo, en_espanol=list(lineas))


def _con_mayuscula(texto: str) -> str:
    return texto[:1].upper() + texto[1:]


def _ejemplos_de_juegos() -> List[str]:
    return [p.titulo.lower() for p in juegos_que_se_saben()]


def programa_para(pedido: Pedido):
    """El programa que se pide (:class:`Programa`), o una :class:`Pregunta` si falta saber algo."""
    descripcion = pedido.descripcion
    n_todo = _sin_archivos(llano(cifras(" ".join((pedido.cosa, pedido.resto)))))
    n_desc = _sin_archivos(llano(cifras(descripcion))) if descripcion else ""
    n_cosa = n_todo
    if n_desc and n_todo.endswith(n_desc):
        n_cosa = n_todo[: len(n_todo) - len(n_desc)]
    # 1. Un programa del catálogo nombrado antes de la descripción («una calculadora que…», «un juego del ahorcado»),
    #    o nombrado en ella con lo que hace («que escanee los puertos», «que ordene los archivos»).
    plantilla = buscar_plantilla(n_cosa)
    if plantilla is None and n_desc:
        encontrada = _plantilla_y_frase(n_desc)
        if encontrada is not None and verbo_de(encontrada[1].split()[0]):
            plantilla = encontrada[0]
    if plantilla is not None:
        return _programa_de_plantilla(plantilla, pedido)
    # 2. La descripción, si se entiende entera.
    hecha: Optional[Descripcion] = None
    if descripcion:
        hecha = describir(descripcion)
        if hecha.entendida:
            conector = re.match(r"(?:para que|para|que)\b", pedido.resto)  # «un programa para calcular...»
            try:
                return programa_de_lineas(
                    hecha.lineas,
                    "%s %s %s %s" % (_articulo(pedido.cosa), pedido.cosa or "programa",
                                     conector.group(0) if conector else "que", descripcion),
                    hecha.nombre, hecha.traduccion,
                )
            except NoSePuedeExportar:
                hecha = None
    # 3. Un programa del catálogo nombrado en la descripción, o del que se dan pistas.
    plantilla = buscar_plantilla(n_todo) or buscar_plantilla(n_todo, con_pistas=True)
    if plantilla is not None and (not pedido.es_juego or plantilla.juego or not hecha):
        return _programa_de_plantilla(plantilla, pedido)
    # 4. Falta saber algo: se pregunta.
    if hecha is not None and hecha.no_entendido:
        return Pregunta(
            "No sé hacer todavía esta parte: %s." % "; ".join("«%s»" % t for t in hecha.no_entendido),
            "no_entendido",
            ["crea un programa que pida dos números y muestre la suma", "crea un programa que cuente del 1 al 10"],
            hecha.no_entendido,
        )
    if pedido.es_juego:
        return Pregunta("No me has dicho qué juego quieres.", "juego", _ejemplos_de_juegos())
    return Pregunta(
        "No me has dicho qué tiene que hacer el programa.",
        "descripcion",
        ["crea un programa que pida el nombre y salude", "créame una calculadora", "hazme un temporizador de 5 minutos"],
    )


def _articulo(cosa: str) -> str:
    return "una" if cosa in ("app", "aplicacion", "herramienta", "utilidad") else "un"


# ----------------------------------------------------------------------
# Escribir el archivo
# ----------------------------------------------------------------------
def nombre_de_archivo(nombre: str, extension: str = ".py") -> str:
    """Un nombre de archivo sencillo: sin tildes ni espacios y con su extensión («Mi juego» → «Mi_juego.py»)."""
    nombre = _sin_comillas(nombre)
    if nombre.lower().endswith(extension):
        nombre = nombre[: -len(extension)]
    sin_tildes = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode("ascii")
    sencillo = re.sub(r"[^A-Za-z0-9_\-]+", "_", sin_tildes).strip("_-")
    return (sencillo or "programa") + extension


def ruta_libre(ruta: str) -> str:
    """La ruta si no existe; si existe, la misma con _2, _3... (nunca se pisa un archivo)."""
    if not os.path.exists(ruta):
        return ruta
    base, extension = os.path.splitext(ruta)
    i = 2
    while os.path.exists("%s_%d%s" % (base, i, extension)):
        i += 1
    return "%s_%d%s" % (base, i, extension)


def escribir_programa(programa: Programa, pedido: Pedido) -> Creado:
    """Escribe el programa en su archivo (en la carpeta pedida, que se crea si hace falta).

    :raises OSError: si no se puede escribir.
    """
    carpeta = os.path.expanduser(pedido.carpeta) if pedido.carpeta else ""
    carpeta_nueva = bool(carpeta) and not os.path.isdir(carpeta)
    if carpeta_nueva:
        os.makedirs(carpeta, exist_ok=True)
    nombre = nombre_de_archivo(pedido.archivo or programa.archivo)
    deseada = os.path.join(carpeta, nombre) if carpeta else nombre
    ruta = ruta_libre(deseada)
    codigo = programa.codigo(ruta)
    with open(ruta, "w", encoding="utf-8", newline="\n") as archivo:
        archivo.write(codigo)
    try:
        os.chmod(ruta, os.stat(ruta).st_mode | 0o111)
    except OSError:
        pass  # en algunos sistemas no se puede: se ejecuta igual con «python3 archivo.py»
    return Creado(ruta=ruta, programa=programa, ocupado=deseada if ruta != deseada else "", carpeta_nueva=carpeta_nueva)
