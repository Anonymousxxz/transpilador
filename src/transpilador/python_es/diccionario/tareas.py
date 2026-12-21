"""Las tareas del día a día, dichas como se dicen: «busca los archivos .jpg»,
«mueve todas las fotos a la carpeta fotos», «cuánto ocupa la carpeta fotos»,
«abre youtube», «abre la calculadora», «cuánta batería tengo», «haz ping a
192.168.1.1», «cuál es mi wifi», «tira notas.txt a la papelera»...

Cada frase se convierte en una llamada a ``_es`` (ver :mod:`..tareas`), que lo
hace con lo que trae Python y con las herramientas del propio sistema.

Las rutas se entienden igual que en :mod:`.archivos`.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional

from ..nodos import Nodo, Resultado, literal
from ..tareas import PAGINAS, PROGRAMAS, TIPOS_DE_ARCHIVO, _ALIAS_DE_PROGRAMA, _OTROS_NOMBRES, _llano
from . import Entrada
from .archivos import con_extension, juntar_extension, palabras_fijas, preparar_rutas, ruta
from .ordenador import _con_ruta, _lo_buscado

CATEGORIA = "El ordenador"
#: Las que son de la red van con las de la red.
_RED = "La red y el sistema"

Valores = Dict[str, Any]

# ---------------------------------------------------------------------------
# Ayudas para leer los huecos
# ---------------------------------------------------------------------------


def _crudo(v: Valores, p: Any, clave: str) -> Optional[str]:
    """Lo que hay escrito en un hueco, tal cual (sin comillas)."""
    x = v.get(clave)
    if not isinstance(x, Nodo) or x.fin <= x.inicio:
        return None
    texto = p.texto_original(x.inicio, x.fin).strip()
    if len(texto) >= 2 and texto[0] in "\"'«“" and texto[-1] in "\"'»”":
        texto = texto[1:-1].strip()
    return texto or None


def _numero(v: Valores, clave: str = "n") -> Optional[Nodo]:
    """El número del hueco (escrito o en una variable)."""
    n = v.get(clave)
    if not isinstance(n, Nodo) or n.desconocido or n.desconocidas or n.tipo not in (None, "int", "float"):
        return None
    if n.es_literal and not isinstance(n.valor, (int, float)):
        return None
    return n


def _es_suya(p: Any, *nombres: str) -> bool:
    return any(p.sim.buscar(nombre) is not None for nombre in nombres)


def _llamada(codigo: str, tipo: Optional[str] = None, *suyas: str) -> Callable[[Valores, Any], Optional[Nodo]]:
    """Una expresión que siempre es la misma llamada (salvo que la persona tenga una variable que se llame así)."""

    def hacer(v: Valores, p: Any) -> Optional[Nodo]:
        if suyas and _es_suya(p, *suyas):
            return None
        return p.nodo(codigo, tipo)

    return hacer


def _orden(codigo: str, *suyas: str) -> Callable[[Valores, Any], Optional[Resultado]]:
    """Una orden que siempre es la misma llamada."""

    def hacer(v: Valores, p: Any) -> Optional[Resultado]:
        if suyas and _es_suya(p, *suyas):
            return None
        return Resultado(codigo)

    return hacer


def _carpeta_o_aqui(v: Valores, p: Any, clave: str = "r") -> Optional[List[str]]:
    """Los argumentos para la carpeta del hueco: ``[]`` si no se dice (la de aquí); None si no es una carpeta."""
    if clave not in v:
        return []
    if not preparar_rutas(v, p, clave, explicita=True):
        return None
    codigo = v[clave].codigo
    return [] if codigo == "os.getcwd()" else [codigo]


#: Las extensiones que se conocen («jpg», «txt»...): «busca los archivos jpg».
_EXTENSIONES = frozenset(e.lstrip(".") for tipo in TIPOS_DE_ARCHIVO.values() for e in tipo) | frozenset(
    "log json xml ini cfg yaml yml conf tmp bak old dat db sqlite iso dmg apk deb rpm".split()
)


def _tipo_de_archivos(texto: Optional[str]) -> Optional[str]:
    """«.tmp», «*.jpg», «jpg», «fotos», «imágenes» → lo que entiende ``_es`` (None si no es un tipo de archivo)."""
    if not texto:
        return None
    llano = _llano(texto.strip())
    if llano.startswith("archivos "):
        llano = llano[len("archivos "):]
    if _OTROS_NOMBRES.get(llano, llano) in TIPOS_DE_ARCHIVO:
        return _OTROS_NOMBRES.get(llano, llano)
    partes = [x.strip() for x in re.split(r"\s*(?:,|\by\b|\be\b|\bo\b)\s*", llano) if x.strip()]
    if not partes:
        return None
    extensiones = []
    for parte in partes:
        limpia = parte.lstrip("*")
        if limpia.startswith(".") and re.fullmatch(r"\.[a-z0-9]{1,8}", limpia):
            extensiones.append(limpia)
        elif limpia in _EXTENSIONES:
            extensiones.append("." + limpia)
        else:
            return None
    return " ".join(extensiones)


# ---------------------------------------------------------------------------
# Archivos
# ---------------------------------------------------------------------------


def _dice_archivo(v: Valores, p: Any) -> bool:
    """True si la frase dice «archivo», «fichero», «carpeta»... (no es una variable)."""
    return bool(palabras_fijas(p, v) & {"archivo", "fichero", "documento", "carpeta", "directorio"})


def _duplicar(v: Valores, p: Any) -> Optional[Resultado]:
    """«duplica notas.txt», «haz una copia de la carpeta fotos» (pero «duplica puntos» es ``puntos *= 2``)."""
    if not juntar_extension(v, p, "r"):
        return None
    if not preparar_rutas(v, p, "r", explicita=True, especiales=False):
        return None
    r = v["r"]
    if not _dice_archivo(v, p) and not (r.es_literal and isinstance(r.valor, str) and "." in r.valor.strip(".")):
        return None
    return Resultado("_es.duplicar(%s)" % r.codigo)


def _crear_varios(v: Valores, p: Any) -> Optional[Resultado]:
    """«crea 3 archivos de texto», «crea 5 carpetas»."""
    n = _numero(v)
    if n is None or (n.es_literal and not isinstance(n.valor, int)):
        return None
    fijas = palabras_fijas(p, v)
    if fijas & {"carpetas", "directorios", "subcarpetas"}:
        return Resultado("_es.crear_varios(%s, 'carpeta')" % n.codigo)
    extension = _crudo(v, p, "ext")
    if extension is not None:
        extension = extension.lstrip(".")
        if not re.fullmatch(r"[A-Za-z0-9]{1,8}", extension):
            return None
        return Resultado("_es.crear_varios(%s, 'archivo', %r)" % (n.codigo, extension.lower()))
    if fijas & {"texto", "txt"}:
        return Resultado("_es.crear_varios(%s, 'archivo', 'txt')" % n.codigo)
    return Resultado("_es.crear_varios(%s, 'archivo')" % n.codigo)


def _buscar_archivos(v: Valores, p: Any) -> Optional[Nodo]:
    """«busca los archivos .jpg», «busca las fotos», «busca el archivo c.jpg»."""
    if not juntar_extension(v, p, "que"):
        return None
    extension = _crudo(v, p, "ext")
    if extension is not None:
        if not re.fullmatch(r"[A-Za-z0-9]{1,8}", extension):
            return None
        v["que"] = literal("." + extension.lower(), inicio=v["ext"].inicio - 1, fin=v["ext"].fin)
    texto = _crudo(v, p, "que")
    if texto is None:
        for palabra in palabras_fijas(p, v):
            if _OTROS_NOMBRES.get(palabra, palabra) in TIPOS_DE_ARCHIVO:
                texto = palabra
                break
    if texto is None or texto.strip(".* ") == "" or (" " in texto and _tipo_de_archivos(texto) is None):
        return None
    argumentos = [repr(texto)]
    carpeta = _carpeta_o_aqui(v, p, "r")
    if carpeta is None:
        return None
    return p.nodo("_es.buscar_archivos(%s)" % ", ".join(argumentos + carpeta), "list")


def _buscar_en_todos(v: Valores, p: Any) -> Optional[Resultado]:
    """«busca hola en todos los archivos»."""
    carpeta = _carpeta_o_aqui(v, p, "r")
    if carpeta is None:
        return None
    return Resultado("_es.buscar_en_archivos(%s)" % ", ".join([_lo_buscado(v["x"], p).codigo] + carpeta))


def _archivos_con(v: Valores, p: Any) -> Optional[Nodo]:
    """«en qué archivos sale hola»."""
    carpeta = _carpeta_o_aqui(v, p, "r")
    if carpeta is None:
        return None
    x = _lo_buscado(v["x"], p)
    return p.nodo("_es.archivos_con(%s)" % ", ".join([x.codigo] + carpeta), "list", [x])


def _tamano(v: Valores, p: Any) -> Optional[Nodo]:
    """Lo que ocupa una carpeta entera (o la de aquí)."""
    carpeta = _carpeta_o_aqui(v, p, "r")
    if carpeta is None:
        return None
    return p.nodo("_es.tamano_de(%s)" % (carpeta[0] if carpeta else "'.'"), "int")


def _contar(que: str) -> Callable[[Valores, Any], Optional[Nodo]]:
    """«cuántos archivos hay», «cuántas carpetas hay en fotos»."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        carpeta = _carpeta_o_aqui(v, p, "r")
        if carpeta is None:
            return None
        return p.nodo("_es.contar(%s)" % ", ".join([repr(que)] + carpeta), "int")

    return codigo


def _varios(accion: str) -> Callable[[Valores, Any], Optional[Resultado]]:
    """«mueve las fotos a la carpeta fotos», «copia todos los .txt a copias», «borra todos los .tmp»."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        texto = _crudo(v, p, "que")
        if texto is None:
            # «mueve todas las fotos a…»: el tipo es una de las palabras fijas
            for palabra in palabras_fijas(p, v):
                if _OTROS_NOMBRES.get(palabra, palabra) in TIPOS_DE_ARCHIVO:
                    texto = palabra
                    break
        tipo = _tipo_de_archivos(texto)
        if tipo is None or (texto and _es_suya(p, texto.split()[0])):
            return None  # «borra las fotos» con una variable «fotos»: es su lista
        if tipo in TIPOS_DE_ARCHIVO and not palabras_fijas(p, v) & {"los", "las", "todos", "todas", "archivos", "ficheros"}:
            return None  # «borra fotos»: puede ser la carpeta «fotos»
        argumentos = [repr(tipo)]
        if accion != "borrar":
            if not preparar_rutas(v, p, "d", explicita=True, especiales=False):
                return None
            argumentos.append(v["d"].codigo)
        carpeta = _carpeta_o_aqui(v, p, "r")
        if carpeta is None:
            return None
        if carpeta:
            argumentos.append("carpeta=" + carpeta[0] if accion != "borrar" else carpeta[0])
        funcion = {"mover": "mover_varios", "copiar": "copiar_varios", "borrar": "borrar_varios"}[accion]
        return Resultado("_es.%s(%s)" % (funcion, ", ".join(argumentos)))

    return codigo


def _mas_grande(pequeno: bool) -> Callable[[Valores, Any], Optional[Nodo]]:
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        carpeta = _carpeta_o_aqui(v, p, "r")
        if carpeta is None:
            return None
        argumentos = carpeta + (["pequeno=True"] if pequeno else [])
        return p.nodo("_es.archivo_mas_grande(%s)" % ", ".join(argumentos), "str")

    return codigo


def _por_fecha(v: Valores, p: Any) -> Optional[Nodo]:
    carpeta = _carpeta_o_aqui(v, p, "r")
    if carpeta is None:
        return None
    fijas = palabras_fijas(p, v)
    argumentos = carpeta + (["antiguos=True"] if fijas & {"antiguos", "viejos", "antiguo", "viejo"} else [])
    return p.nodo("_es.archivos_por_fecha(%s)" % ", ".join(argumentos), "list")


def _por_tamano(v: Valores, p: Any) -> Optional[Nodo]:
    carpeta = _carpeta_o_aqui(v, p, "r")
    if carpeta is None:
        return None
    fijas = palabras_fijas(p, v)
    argumentos = carpeta + (["pequenos=True"] if fijas & {"pequenos", "ligeros", "menos"} else [])
    return p.nodo("_es.archivos_por_tamano(%s)" % ", ".join(argumentos), "list")


def _arbol(v: Valores, p: Any) -> Optional[Nodo]:
    texto = _crudo(v, p, "r")
    if texto is not None and _llano(texto) in ("carpetas", "archivos", "directorios", "ficheros", "todo", "aqui"):
        v["r"] = p.nodo(repr(texto), "str")  # «el árbol de carpetas»: el de aquí
        return p.nodo("_es.arbol()", "str")
    carpeta = _carpeta_o_aqui(v, p, "r")
    return None if carpeta is None else p.nodo("_es.arbol(%s)" % ", ".join(carpeta), "str")


_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre")


def _calendario(v: Valores, p: Any) -> Optional[Nodo]:
    """«el calendario», «el calendario del mes que viene», «el calendario de marzo de 2027»."""
    fijas = palabras_fijas(p, v)
    argumentos: List[str] = []
    importa: tuple = ()
    if fijas & {"viene", "proximo", "siguiente"}:
        argumentos, importa = ["datetime.date.today().month + 1"], ("datetime",)
    elif fijas & {"pasado", "anterior"}:
        argumentos, importa = ["datetime.date.today().month - 1"], ("datetime",)
    texto = _crudo(v, p, "mes")
    if texto is not None:
        if _llano(texto) not in _MESES:
            return None
        argumentos = [str(_MESES.index(_llano(texto)) + 1)]
        v["mes"] = p.nodo(repr(texto), "str")
        anio = v.get("anio")
        if isinstance(anio, Nodo):
            if not (anio.es_literal and isinstance(anio.valor, int)):
                return None
            argumentos.append(str(anio.valor))
    return p.nodo("_es.calendario(%s)" % ", ".join(argumentos), "str", importa=importa)


def _de_hoy(v: Valores, p: Any) -> Optional[Nodo]:
    carpeta = _carpeta_o_aqui(v, p, "r")
    if carpeta is None:
        return None
    return p.nodo("_es.modificados_hoy(%s)" % ", ".join(carpeta), "list")


def _fecha_de(v: Valores, p: Any) -> Optional[Nodo]:
    """«cuándo se cambió notas.txt»."""
    if not juntar_extension(v, p, "r"):
        return None
    limpia = ruta(v.get("r"), p, True if palabras_fijas(p, v) & {"archivo", "fichero", "carpeta", "documento"} else None)
    if limpia is None:
        return None
    return p.nodo("_es.fecha_de_archivo(%s)" % limpia.codigo, "str", [limpia])


def _donde_esta(v: Valores, p: Any) -> Optional[Nodo]:
    """«dónde está notas.txt»."""
    if not juntar_extension(v, p, "r"):
        return None
    texto = _crudo(v, p, "r")
    if texto is None:
        return None
    if "r" in v and isinstance(v["r"], Nodo) and v["r"].es_literal and isinstance(v["r"].valor, str) and "." in v["r"].valor:
        texto = v["r"].valor  # el nombre ya juntado con su extensión
    if " " in texto.strip() or not texto.strip() or _es_suya(p, texto.strip()):
        return None
    return p.nodo("_es.donde_esta(%r)" % texto.strip(), "str")


def _cambiar_extension(v: Valores, p: Any) -> Optional[Resultado]:
    if not juntar_extension(v, p, "r"):
        return None
    if not preparar_rutas(v, p, "r", explicita=False, especiales=False):
        return None
    extension = _crudo(v, p, "ext")
    if extension is None or not re.fullmatch(r"\.?[A-Za-z0-9]{1,8}", extension):
        return None
    return Resultado("_es.cambiar_extension(%s, %r)" % (v["r"].codigo, extension.lstrip(".")))


def _lineas(funcion: str) -> Callable[[Valores, Any], Optional[Resultado]]:
    """«ordena las líneas de notas.txt», «quita las líneas repetidas de notas.txt»."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        if not juntar_extension(v, p, "r"):
            return None
        if not preparar_rutas(v, p, "r", explicita=True, especiales=False):
            return None
        r = v["r"]
        if not _dice_archivo(v, p) and not (r.es_literal and isinstance(r.valor, str) and "." in r.valor.strip(".")):
            return None  # «quita los repetidos de lista»: es la lista
        extra = ""
        if funcion == "ordenar_lineas" and palabras_fijas(p, v) & {"reves", "mayor", "z", "inverso", "descendente"}:
            extra = ", al_reves=True"
        return Resultado("_es.%s(%s%s)" % (funcion, v["r"].codigo, extra))

    return codigo


def _veces_en_archivo(v: Valores, p: Any) -> Optional[Nodo]:
    if not juntar_extension(v, p, "r"):
        return None
    limpia = ruta(v.get("r"), p, None, especiales=False)
    if limpia is None or not (limpia.es_literal and isinstance(limpia.valor, str) and "." in limpia.valor):
        return None  # «cuántas veces sale la a en texto»: eso es contar en un texto
    x = _lo_buscado(v["x"], p)
    return p.nodo("_es.veces_en_archivo(%s, %s)" % (limpia.codigo, x.codigo), "int", [limpia, x])


def _csv(r: Any, p: Any) -> Optional[Nodo]:
    """El nombre de un CSV («datos» + «.csv», o «"mis datos.csv"»)."""
    if not isinstance(r, Nodo) or r.fin <= r.inicio:
        return None
    punto = r.fin
    if punto + 1 < p.n and p.t[punto].clave == "." and p.t[punto + 1].clave == "csv":
        return literal(p.texto_original(r.inicio, punto + 2).strip(), inicio=r.inicio, fin=punto + 2)
    limpia = ruta(r, p, True, especiales=False)
    if limpia is not None and limpia.es_literal and str(limpia.valor).lower().endswith(".csv"):
        return limpia
    return None


def _columna(funcion: str, tipo: Optional[str]) -> Callable[[Valores, Any], Optional[Nodo]]:
    """«la columna precio de datos.csv», «suma la columna precio de datos.csv»."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        archivo = _csv(v.get("r"), p)
        columna = _crudo(v, p, "c")
        if archivo is None or columna is None or " " in columna:
            return None
        return p.nodo("_es.%s(%s, %r)" % (funcion, archivo.codigo, columna), tipo, [archivo])

    return codigo


def _csv_a_json(v: Valores, p: Any) -> Optional[Resultado]:
    archivo = _csv(v.get("r"), p)
    if archivo is None:
        return None
    return Resultado("_es.csv_a_json(%s)" % archivo.codigo)


def _meter(v: Valores, p: Any) -> Optional[Resultado]:
    """«mete a.jpg en fotos», «pon notas.txt en la carpeta viejo»: lo mueve allí."""
    if not juntar_extension(v, p, "r", "d"):
        return None
    if not preparar_rutas(v, p, "r", explicita=True, especiales=False):
        return None
    if not preparar_rutas(v, p, "d", explicita=True, especiales=False):
        return None
    r = v["r"]
    if not _dice_archivo(v, p) and not (r.es_literal and isinstance(r.valor, str) and "." in r.valor.strip(".")):
        return None
    return Resultado("shutil.move(%s, %s)" % (r.codigo, v["d"].codigo), importa=frozenset(["shutil"]))


def _ir_a(v: Valores, p: Any) -> Optional[Resultado]:
    """«ve a fotos», «ve al escritorio», «vete a descargas»."""
    texto = _crudo(v, p, "r")
    if texto is None or " " in texto or "," in texto or re.fullmatch(r"[-+\d.,]+", texto):
        return None  # «ve a 0, 0» es cosa de la tortuga
    if _es_suya(p, texto) and not palabras_fijas(p, v) & {"carpeta", "directorio"}:
        return None
    if not preparar_rutas(v, p, "r", explicita=True):
        return None
    codigo = v["r"].codigo
    if codigo.startswith(("os.", "tempfile.")) or codigo == "'..'":
        return Resultado("os.chdir(%s)" % codigo, importa=frozenset([codigo.split(".")[0]] if "." in codigo.split("(")[0] else []),
                         nombra=(("carpeta", "os.getcwd()"),))
    return Resultado("_es.ir_a(%s)" % codigo, nombra=(("carpeta", "os.getcwd()"),))


def _papelera(v: Valores, p: Any) -> Optional[Resultado]:
    if not juntar_extension(v, p, "r"):
        return None
    if not preparar_rutas(v, p, "r", explicita=True, especiales=False):
        return None
    return Resultado("_es.a_la_papelera(%s)" % v["r"].codigo)


#: Lo que no es el nombre de un programa ni de una página aunque vaya detrás de «abre».
_NO_SE_ABREN = frozenset("bloque archivo fichero carpeta directorio puerta ventana boca ojos".split())


def _abrir(v: Valores, p: Any) -> Optional[Resultado]:
    """«abre youtube», «abre google.com», «abre la calculadora», «abre firefox», «abre la carpeta fotos»."""
    fijas = palabras_fijas(p, v)
    if fijas & {"carpeta", "directorio"} or "r" in v:
        carpeta = _carpeta_o_aqui(v, p, "r")
        if carpeta is None:
            return None
        return Resultado("_es.abrir(%s)" % (carpeta[0] if carpeta else "'.'"))
    texto = _crudo(v, p, "m")
    if texto is None:
        return None
    llano = _llano(texto)
    llano = re.sub(r"^(el|la|los|las|un|una|mi)\s+", "", llano)
    conocido = (
        llano in PAGINAS or llano in PROGRAMAS or llano in _ALIAS_DE_PROGRAMA
        or llano in ("navegador", "internet", "explorador", "navegador web")
    )
    pide = fijas & {"programa", "aplicacion", "app", "pagina", "web", "direccion", "su"}
    direccion = re.fullmatch(r"(https?://)?[\w\-]+(\.[\w\-]+)*\.(com|es|org|net|io|dev|edu|gob|gov|info|me|tv|co|uk|eu|app)(/\S*)?", llano)
    if not (conocido or pide or direccion):
        return None
    if llano in _NO_SE_ABREN or _es_suya(p, texto):
        return None
    if " " in llano and not conocido:
        return None  # «entra en la web y crea index.html»: no es el nombre de nada
    return Resultado("_es.abrir(%r)" % texto)


def _abrir_archivo(v: Valores, p: Any) -> Optional[Resultado]:
    """«abre notas.txt con su programa»."""
    if not juntar_extension(v, p, "r"):
        return None
    if not preparar_rutas(v, p, "r", explicita=True, especiales=False):
        return None
    return Resultado("_es.abrir(%s)" % v["r"].codigo)


def _cerrar(v: Valores, p: Any) -> Optional[Resultado]:
    """«cierra el programa firefox», «mata el proceso 1234»."""
    texto = _crudo(v, p, "m")
    if texto is None or " " in texto.strip() or _es_suya(p, texto):
        return None
    if _llano(texto) in _NO_SE_ABREN | {"bucle", "programa", "proceso", "consola"}:
        return None
    return Resultado("_es.cerrar_programa(%r)" % texto)


def _ping(v: Valores, p: Any) -> Optional[Resultado]:
    texto = _crudo(v, p, "e")
    if texto is None or not re.fullmatch(r"[\w.\-:]+", texto):
        return None
    return Resultado("_es.ping(%r)" % texto)


def _responde(v: Valores, p: Any) -> Optional[Nodo]:
    texto = _crudo(v, p, "e")
    if texto is None or not re.fullmatch(r"(https?://)?[\w\-]+(\.[\w\-]+)+(/\S*)?|\d+\.\d+\.\d+\.\d+|localhost", texto):
        return None
    return p.nodo("_es.responde(%r)" % texto, "bool")


# ---------------------------------------------------------------------------
# Texto, cuentas y fechas
# ---------------------------------------------------------------------------


def _con_texto(plantilla: str, tipo: str) -> Callable[[Valores, Any], Optional[Nodo]]:
    """Una llamada con lo que se dice en ``x`` tal cual («murciélago», «"a,b,c"») o con una variable."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x = v.get("x")
        if not isinstance(x, Nodo):
            return None
        x = _lo_buscado(x, p)
        return p.nodo(plantilla % x.codigo, tipo, [x], desconocidas=())

    return codigo


def _texto_dicho(v: Valores, p: Any, clave: str = "x") -> Optional[Nodo]:
    """El texto que se dice tal cual («hola», «"  hola  "»): no una variable (eso ya lo hacen otras entradas)."""
    x = v.get(clave)
    if not isinstance(x, Nodo) or not x.es_literal or not isinstance(x.valor, str) or x.fin <= x.inicio:
        return None
    crudo = p.texto_original(x.inicio, x.fin).strip()
    if len(crudo) >= 2 and crudo[0] in "\"'«“" and crudo[-1] in "\"'»”":
        limpio = x.con(desconocido=False, desconocidas=())  # entre comillas: tal cual
    elif any(_es_suya(p, palabra) for palabra in re.findall(r"\w+", crudo)):
        return None
    else:
        limpio = literal(crudo, inicio=x.inicio, fin=x.fin)
    v[clave] = limpio  # las palabras dichas son el texto: ya no son palabras que no se entienden
    return limpio


def _con_texto_dicho(plantilla: str) -> Callable[[Valores, Any], Optional[Resultado]]:
    """«pon hola en mayúsculas» → ``print('hola'.upper())``: el resultado se enseña."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        x = _texto_dicho(v, p)
        if x is None:
            return None
        return Resultado("print(%s)" % plantilla.replace("{x}", x.codigo))

    return codigo


def _repetir_texto(v: Valores, p: Any) -> Optional[Resultado]:
    """«repite hola 3 veces»: lo escribe 3 veces, una en cada línea."""
    x = _texto_dicho(v, p)
    n = _numero(v)
    if x is None or n is None or (n.es_literal and not isinstance(n.valor, int)):
        return None
    return Resultado("print(*[%s] * %s, sep='\\n')" % (x.codigo, p.envolver(n)))


def _separar_texto(v: Valores, p: Any) -> Optional[Resultado]:
    """«separa "a,b,c" por las comas» → ``print('a,b,c'.split(','))``."""
    x = _texto_dicho(v, p)
    if x is None:
        return None
    signos = {"comas": ",", "coma": ",", "puntos": ".", "punto": ".", "guiones": "-", "guion": "-",
              "barras": "/", "barra": "/", "puntos y comas": ";", "punto y coma": ";", "espacios": None,
              "palabras": None, "espacio": None}
    fijas = palabras_fijas(p, v)
    signo = "' '"
    for nombre, valor in signos.items():
        if nombre.split()[0] in fijas:
            signo = "" if valor is None else repr(valor)
            break
    return Resultado("print(%s.split(%s))" % (x.codigo, signo))


def _hablar(v: Valores, p: Any) -> Optional[Resultado]:
    """«di hola en voz alta»: con la voz del ordenador."""
    x = v.get("x")
    if not isinstance(x, Nodo):
        return None
    x = _texto_dicho(v, p) or x
    return Resultado("_es.hablar(%s)" % x.codigo)


def _resumen(v: Valores, p: Any) -> Optional[Nodo]:
    tipo = None
    for palabra in palabras_fijas(p, v):
        if palabra in ("md5", "sha1", "sha256", "sha512", "sha224", "sha384"):
            tipo = palabra
    x = _lo_buscado(v["x"], p)
    if tipo is None:
        tipo = "sha256"
    return p.nodo("_es.resumen(%s, %r)" % (x.codigo, tipo), "str", [x], desconocidas=())


def _fibonacci(funcion: str, tipo: str) -> Callable[[Valores, Any], Optional[Nodo]]:
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        n = _numero(v)
        if n is None:
            return None
        return p.nodo("_es.%s(%s)" % (funcion, n.codigo), tipo, [n])

    return codigo


def _tabla(v: Valores, p: Any) -> Optional[Resultado]:
    n = _numero(v)
    if n is None:
        return None
    return Resultado("_es.tabla_de_multiplicar(%s)" % n.codigo)


def _iva(como: str) -> Callable[[Valores, Any], Optional[Nodo]]:
    """El IVA (21 %) de un precio, el precio con IVA o sin él."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x = _numero(v, "x")
        if x is None:
            return None
        cuenta = {"iva": "%s * 21 / 100", "con": "%s * 121 / 100", "sin": "%s * 100 / 121"}[como]
        return p.nodo("round(%s, 2)" % (cuenta % p.envolver(x)), "float", [x])

    return codigo


def _descuento(v: Valores, p: Any) -> Optional[Nodo]:
    """«80 con un 15 % de descuento»."""
    x = _numero(v, "x")
    d = _numero(v, "d")
    if x is None or d is None:
        return None
    return p.nodo("round(%s * (100 - %s) / 100, 2)" % (p.envolver(x), p.envolver(d)), "float", [x, d])


def _avisar(v: Valores, p: Any) -> Optional[Resultado]:
    """«avísame en 5 minutos», «pon una alarma dentro de 10 segundos», «temporizador de 1 minuto»."""
    n = _numero(v)
    if n is None:
        return None
    fijas = palabras_fijas(p, v)
    if fijas & {"hora", "horas"}:
        segundos = "%s * 3600" % p.envolver(n)
    elif fijas & {"minuto", "minutos", "min"}:
        segundos = "%s * 60" % p.envolver(n)
    else:
        segundos = n.codigo
    return Resultado("_es.avisar(%s)" % segundos)


def _que_dia(v: Valores, p: Any) -> Optional[Resultado]:
    """«qué día es mañana», «qué día será dentro de 10 días», «qué día fue hace una semana»."""
    f = v.get("f")
    if not isinstance(f, Nodo) or f.tipo != "fecha":
        return None
    return Resultado("print(_es.fecha_en_letra(%s, completa=True))" % f.codigo, importa=f.importa)


def _que_hora(v: Valores, p: Any) -> Optional[Resultado]:
    """«qué hora será dentro de 2 horas»."""
    f = v.get("f")
    if not isinstance(f, Nodo) or f.tipo != "fecha" or "datetime.now()" not in f.codigo:
        return None
    return Resultado("print(%s.strftime('%%H:%%M'))" % p.envolver(f), importa=f.importa)


def _edad(v: Valores, p: Any) -> Optional[Nodo]:
    """«cuántos años tiene alguien que nació en 1990»: los que cumple este año."""
    n = _numero(v)
    if n is None:
        return None
    return p.nodo("datetime.date.today().year - %s" % p.envolver(n), "int", [n], importa=("datetime",))


def _ordenar_numeros(v: Valores, p: Any) -> Optional[Nodo]:
    """«ordena 5, 3, 8 y 1», «ordena de mayor a menor 5, 3, 8 y 1»."""
    elementos = v.get("valores")
    if not isinstance(elementos, list) or len(elementos) < 2:
        return None
    if any(not isinstance(e, Nodo) or e.desconocido or e.desconocidas for e in elementos):
        return None
    al_reves = bool(palabras_fijas(p, v) & {"mayor", "reves", "descendente", "grande"})
    lista = "[%s]" % ", ".join(e.codigo for e in elementos)
    return p.nodo("sorted(%s%s)" % (lista, ", reverse=True" if al_reves else ""), "list", elementos)


def _lista_nueva(v: Valores, p: Any) -> Optional[Resultado]:
    """«crea una lista con 3, 1 y 2»: se guarda como «lista»."""
    elementos = v.get("valores")
    if not isinstance(elementos, list) or not elementos:
        return None
    if len(elementos) < 2 and not (elementos[0].es_literal and isinstance(elementos[0].valor, (int, float))):
        return None  # «crea una lista de tareas»: eso es pedir un programa
    if any(e.desconocido for e in elementos) and "con" not in palabras_fijas(p, v):
        return None
    return Resultado("lista = [%s]" % ", ".join(e.codigo for e in elementos), define=[("lista", "list")], asigna=["lista"])


_RE_NUMEROS_SUELTOS = re.compile(r"^-?\d+(?:[.,]\d+)?(?:\s+-?\d+(?:[.,]\d+)?)+$")


def _lista_de_numeros_sueltos(v: Valores, p: Any) -> Optional[Resultado]:
    """«crea una lista con 1 2 3»: los números dichos uno detrás de otro, sin comas."""
    texto = _crudo(v, p, "sueltos")
    if not texto or not _RE_NUMEROS_SUELTOS.match(texto):
        return None
    numeros = [n.replace(",", ".") for n in texto.split()]
    v["sueltos"] = p.nodo(repr(texto), "str")
    return Resultado("lista = [%s]" % ", ".join(numeros), define=[("lista", "list")], asigna=["lista"])


# ---------------------------------------------------------------------------
# Entradas
# ---------------------------------------------------------------------------

_BUSCAR = "(busca|buscar|buscame|encuentra|encontrar|encuentrame|localiza|localizar)"
_AQUI = "[de aqui|que hay aqui|aqui|de esta carpeta|en esta carpeta|de la carpeta actual|en la carpeta actual]"
#: Lo mismo, pero obligatorio: detrás de un hueco no puede ir un trozo opcional (el hueco se quedaría en una palabra).
_AQUI_SI = _AQUI.replace("[", "(").replace("]", ")")
_DE_CARPETA = "(de|en|dentro de) [la] [<archivos_carpeta>] {r:texto}"
_MOVER = "(mueve|mover|muevelos|muevelas|pasa|pasar|lleva|llevar|mete|meter)"
_COPIAR = "(copia|copiar|copialos|copialas)"
_BORRAR = "(borra|borrar|borralos|borralas|elimina|eliminar|suprime|suprimir|quita|quitar)"
_A_CARPETA = "(a|en|dentro de|hacia) [la] [<archivos_carpeta>] {d:texto}"
_TIPOS = "(fotos|imagenes|fotografias|videos|peliculas|canciones|musica|documentos|pdfs|comprimidos)"
_ABRIR = "(abre|abrir|abreme|abrime)"

ENTRADAS: List[Entrada] = [
    # --- Copias y muchos archivos a la vez ---------------------------------------------
    Entrada(
        python="shutil.copy(r, 'r (copia)')",
        formas=con_extension(
            [
                "(duplica|duplicar|duplicame|haz una copia de|hazme una copia de|haz copia de|crea una copia de"
                "|haz una copia de seguridad de|copia de seguridad de) [el|la] [<archivos_fichero>|<archivos_carpeta>] {r:texto}",
            ]
        ),
        codigo=_duplicar,
        clase="sentencia",
        descripcion="Hace una copia de un archivo o de una carpeta al lado, con «(copia)» en el nombre",
        ejemplos=[
            ("duplica notas.txt", "_es.duplicar('notas.txt')"),
            ("haz una copia de la carpeta fotos", "_es.duplicar('fotos')"),
        ],
    ),
    Entrada(
        python="for n in range(1, 4): open(f'archivo{n}.txt', 'a').close()",
        formas=[
            "(crea|crear|haz|hazme|creame) {n} (archivos|ficheros|documentos) [nuevos|vacios] [de texto|de tipo texto|txt]",
            "(crea|crear|haz|hazme|creame) {n} (archivos|ficheros|documentos) [nuevos|vacios] (acabados en|con extension|con la extension|de extension|de tipo) [.] {ext:texto}",
            "(crea|crear|haz|hazme|creame) {n} (carpetas|directorios|subcarpetas) [nuevas|vacias]",
        ],
        codigo=_crear_varios,
        clase="sentencia",
        descripcion="Crea varios archivos (o carpetas) de una vez, numerados: archivo1.txt, archivo2.txt...",
        nota="No pisa los que ya hay: si existe archivo1.txt, empieza por el siguiente número libre.",
        ejemplos=[
            ("crea 3 archivos de texto", "_es.crear_varios(3, 'archivo', 'txt')"),
            ("crea 5 carpetas", "_es.crear_varios(5, 'carpeta')"),
            ("crea 2 archivos con extensión .py", "_es.crear_varios(2, 'archivo', 'py')"),
        ],
    ),
    Entrada(
        python="[x for x in pathlib.Path('.').rglob('*.jpg')]",
        formas=[
            _BUSCAR + " [todos] [los|las] (archivos|ficheros|documentos) [de tipo|del tipo|que acaben en|acabados en|con extension|con la extension|de extension] {que:texto} " + _DE_CARPETA,
            _BUSCAR + " [todos] [los|las] (archivos|ficheros|documentos) [de tipo|del tipo|que acaben en|acabados en|con extension|con la extension|de extension] {que:texto}",
            _BUSCAR + " [todos] [los|las] [archivos|ficheros|documentos] [de tipo|del tipo|que acaben en|acabados en|con extension|con la extension|de extension] [*] . {ext:texto}",
            _BUSCAR + " [todos] [los|las] [archivos|ficheros|documentos] [de tipo|del tipo|que acaben en|acabados en|con extension|con la extension|de extension] [*] . {ext:texto} " + _DE_CARPETA,
            _BUSCAR + " [todos] [los|las] (archivos|ficheros|documentos) [de tipo|del tipo|que acaben en|acabados en|con extension|con la extension|de extension] {que:texto} " + _AQUI_SI,
            _BUSCAR + " [todas] [las|los] " + _TIPOS + " " + _DE_CARPETA,
            _BUSCAR + " [todas] [las|los] " + _TIPOS + " " + _AQUI,
            _BUSCAR + " [el|la] [<archivos_fichero>] {que:texto} . {que_ext:texto}",
            "(donde hay|donde tengo|donde estan) [los|las] (archivos|ficheros) {que:texto}",
        ],
        codigo=_buscar_archivos,
        tipo="list",
        descripcion="Busca archivos por su nombre, su extensión o su tipo (fotos, vídeos, música...), aquí y en todas las carpetas de dentro",
        ejemplos=[
            ("busca los archivos .jpg", "_es.buscar_archivos('.jpg')"),
            ("busca las fotos", "_es.buscar_archivos('fotos')"),
            ("busca el archivo c.jpg", "_es.buscar_archivos('c.jpg')"),
            ("busca los archivos pdf de la carpeta descargas", "_es.buscar_archivos('pdf', 'descargas')"),
        ],
    ),
    Entrada(
        python="for archivo in pathlib.Path('.').rglob('*'): ... if x in linea",
        formas=[
            _BUSCAR + " [el texto|la palabra|la frase] {x:valor} en (todos los archivos|todos los ficheros|todas partes|todos lados"
            "|cualquier archivo|todos los documentos|los archivos|los ficheros) " + _AQUI,
            _BUSCAR + " [el texto|la palabra|la frase] {x:valor} en [todos] [los] (archivos|ficheros) de [la] [<archivos_carpeta>] {r:texto}",
        ],
        codigo=_buscar_en_todos,
        clase="sentencia",
        texto_en=("x",),
        descripcion="Busca un texto dentro de todos los archivos de la carpeta (y de las de dentro), y enseña dónde sale",
        ejemplos=[
            ("busca hola en todos los archivos", "_es.buscar_en_archivos('hola')"),
            ("busca la palabra error en los archivos de la carpeta registros", "_es.buscar_en_archivos('error', 'registros')"),
        ],
    ),
    Entrada(
        python="[archivo for archivo in pathlib.Path('.').rglob('*') if x in archivo.read_text()]",
        formas=[
            "(en que|que) (archivos|ficheros|documentos) (sale|aparece|esta|pone|hay|se dice|se menciona) {x:valor}",
            "(en que|que) (archivos|ficheros|documentos) (sale|aparece|esta|pone|hay|se dice|se menciona) {x:valor} " + _AQUI_SI,
            "(en que|que) (archivos|ficheros|documentos) (sale|aparece|esta|pone|hay|se dice) {x:valor} " + _DE_CARPETA,
            "(que|los) (archivos|ficheros|documentos) (tienen|contienen|llevan|que tienen|que contienen|donde sale|donde aparece) {x:valor}",
        ],
        codigo=_archivos_con,
        tipo="list",
        texto_en=("x",),
        descripcion="Los archivos en los que aparece un texto (de aquí y de las carpetas de dentro)",
        ejemplos=[
            ("en qué archivos sale hola", "_es.archivos_con('hola')"),
            ("muestra los archivos que contienen error", "print(_es.archivos_con('error'))"),
        ],
    ),
    Entrada(
        python="sum(f.stat().st_size for f in pathlib.Path(r).rglob('*'))",
        formas=[
            "(cuanto ocupa|cuanto pesa|que tamaño tiene|que tamaño ocupa|cuanto espacio ocupa|lo que ocupa|tamaño de|el tamaño de|peso de) [toda] [la] <archivos_carpeta> {r:texto}",
            "(cuanto ocupa|cuanto pesa|que tamaño tiene|cuanto espacio ocupa|lo que ocupa|tamaño de) (esta carpeta|la carpeta actual|la carpeta de aqui|todo esto|todo lo de aqui|lo de aqui|esta)",
        ],
        codigo=_tamano,
        tipo="int",
        descripcion="Lo que ocupa una carpeta con todo lo que tiene dentro (se enseña en KB, MB o GB)",
        ejemplos=[
            ("cuánto ocupa la carpeta fotos", "_es.tamano_de('fotos')"),
            ("cuánto ocupa esta carpeta", "_es.tamano_de('.')"),
        ],
    ),
    Entrada(
        python="len([x for x in os.listdir() if os.path.isfile(x)])",
        formas=[
            "(cuantos|cuantas) (archivos|ficheros|documentos) (hay|tengo|tiene|existen) " + _AQUI,
            "(numero de|el numero de|cantidad de|la cantidad de) (archivos|ficheros) " + _AQUI,
        ],
        codigo=_contar("archivos"),
        tipo="int",
        descripcion="Cuántos archivos hay en la carpeta (sin contar carpetas ni lo que hay dentro de ellas)",
        ejemplos=[
            ("cuántos archivos hay", "_es.contar('archivos')"),
            ("cuántos archivos hay aquí", "_es.contar('archivos')"),
        ],
    ),
    Entrada(
        python="len([x for x in os.listdir() if os.path.isdir(x)])",
        formas=[
            "(cuantas|cuantos) (carpetas|subcarpetas|directorios) (hay|tengo|tiene|existen) " + _AQUI,
            "(cuantas|cuantos) (carpetas|subcarpetas|directorios) (hay|tengo|existen) " + _DE_CARPETA,
            "(numero de|el numero de|cantidad de) (carpetas|directorios) " + _AQUI,
        ],
        codigo=_contar("carpetas"),
        tipo="int",
        descripcion="Cuántas carpetas hay dentro de una carpeta",
        ejemplos=[
            ("cuántas carpetas hay", "_es.contar('carpetas')"),
            ("cuántas carpetas hay en fotos", "_es.contar('carpetas', 'fotos')"),
        ],
    ),
    Entrada(
        python="for x in glob.glob('*.jpg'): shutil.move(x, d)",
        formas=[
            _MOVER + " [todos] [los|las] [archivos|ficheros] {que:texto} " + _A_CARPETA,
            _MOVER + " [todas] [las|los] " + _TIPOS + " " + _A_CARPETA,
            _MOVER + " [todos] [los|las] [archivos|ficheros] {que:texto} (de|desde) [la] [<archivos_carpeta>] {r:texto} " + _A_CARPETA,
        ],
        codigo=_varios("mover"),
        clase="sentencia",
        descripcion="Mueve de golpe todos los archivos de un tipo (una extensión, o fotos, vídeos, música, documentos...) a una carpeta",
        nota="Si la carpeta no existe, la crea. Si allí ya hay un archivo con el mismo nombre, para sin pisarlo.",
        ejemplos=[
            ("mueve los .jpg a fotos", "_es.mover_varios('.jpg', 'fotos')"),
            ("mueve todas las fotos a la carpeta fotos", "_es.mover_varios('fotos', 'fotos')"),
            ("mueve los archivos .pdf y .doc a documentos", "_es.mover_varios('.pdf .doc', 'documentos')"),
        ],
    ),
    Entrada(
        python="for x in glob.glob('*.txt'): shutil.copy(x, d)",
        formas=[
            _COPIAR + " [todos] [los|las] [archivos|ficheros] {que:texto} " + _A_CARPETA,
            _COPIAR + " [todas] [las|los] " + _TIPOS + " " + _A_CARPETA,
        ],
        codigo=_varios("copiar"),
        clase="sentencia",
        descripcion="Copia de golpe todos los archivos de un tipo a una carpeta",
        ejemplos=[
            ("copia todos los .txt a copias", "_es.copiar_varios('.txt', 'copias')"),
            ("copia las fotos a la carpeta respaldo", "_es.copiar_varios('fotos', 'respaldo')"),
        ],
    ),
    Entrada(
        python="for x in glob.glob('*.tmp'): os.remove(x)",
        formas=[
            _BORRAR + " [todos] [los|las] [archivos|ficheros] {que:texto}",
            _BORRAR + " [todos] [los|las] [archivos|ficheros] {que:texto} " + _AQUI_SI,
            _BORRAR + " [todos] [los|las] [archivos|ficheros] {que:texto} " + _DE_CARPETA,
            _BORRAR + " (todas|todos) [las|los] " + _TIPOS + " " + _AQUI,
            _BORRAR + " (todas|todos) [las|los] " + _TIPOS + " " + _DE_CARPETA,
        ],
        codigo=_varios("borrar"),
        clase="sentencia",
        descripcion="Borra de golpe todos los archivos de un tipo (las carpetas no se tocan)",
        nota="En la consola se pregunta antes de hacerlo.",
        ejemplos=[
            ("borra todos los .tmp", "_es.borrar_varios('.tmp')"),
            ("borra los archivos .log de la carpeta registros", "_es.borrar_varios('.log', 'registros')"),
        ],
    ),
    Entrada(
        python="max(os.listdir(), key=os.path.getsize)",
        formas=[
            "[el] (archivo|fichero) (mas grande|que mas ocupa|mas pesado|que mas pesa|mas gordo) " + _AQUI,
            "[el] (archivo|fichero) (mas grande|que mas ocupa|mas pesado|que mas pesa) " + _DE_CARPETA,
        ],
        codigo=_mas_grande(False),
        tipo="str",
        descripcion="El archivo que más ocupa de una carpeta (con lo que ocupa)",
        ejemplos=[("muestra el archivo más grande", "print(_es.archivo_mas_grande())")],
    ),
    Entrada(
        python="min(os.listdir(), key=os.path.getsize)",
        formas=[
            "[el] (archivo|fichero) (mas pequeño|que menos ocupa|mas ligero|que menos pesa|mas chico) " + _AQUI,
            "[el] (archivo|fichero) (mas pequeño|que menos ocupa|mas ligero|que menos pesa) " + _DE_CARPETA,
        ],
        codigo=_mas_grande(True),
        tipo="str",
        descripcion="El archivo que menos ocupa de una carpeta",
        ejemplos=[("muestra el archivo más pequeño de fotos", "print(_es.archivo_mas_grande('fotos', pequeno=True))")],
    ),
    Entrada(
        python="sorted(os.listdir(), key=os.path.getmtime, reverse=True)",
        formas=[
            "[los] (archivos|ficheros) (por fecha|ordenados por fecha|por orden de fecha|mas recientes|mas nuevos|del mas nuevo al mas viejo"
            "|mas antiguos|mas viejos|del mas viejo al mas nuevo|por antiguedad) " + _AQUI,
            "[los] (archivos|ficheros) (por fecha|ordenados por fecha|mas recientes|mas nuevos|mas antiguos|mas viejos) " + _DE_CARPETA,
        ],
        codigo=_por_fecha,
        tipo="list",
        descripcion="Lo que hay en una carpeta ordenado por la fecha en que se cambió (primero lo último), con su fecha",
        ejemplos=[
            ("muestra los archivos por fecha", "print(_es.archivos_por_fecha())"),
            ("muestra los archivos más antiguos de fotos", "print(_es.archivos_por_fecha('fotos', antiguos=True))"),
        ],
    ),
    Entrada(
        python="sorted(os.listdir(), key=os.path.getsize, reverse=True)",
        formas=[
            "[los] (archivos|ficheros) (mas grandes|que mas ocupan|mas pesados|que mas pesan|por tamaño|ordenados por tamaño"
            "|mas pequenos|que menos ocupan|mas ligeros) " + _AQUI,
            "[los] (archivos|ficheros) (mas grandes|que mas ocupan|mas pesados|por tamaño|mas pequenos|que menos ocupan) "
            + _DE_CARPETA,
        ],
        codigo=_por_tamano,
        tipo="list",
        descripcion="Los archivos de una carpeta ordenados por lo que ocupan (primero los más grandes), con su tamaño",
        ejemplos=[
            ("muestra los archivos más grandes", "print(_es.archivos_por_tamano())"),
            ("muestra los archivos más pequeños de fotos", "print(_es.archivos_por_tamano('fotos', pequenos=True))"),
        ],
    ),
    Entrada(
        python="os.walk(r)",
        formas=[
            "el arbol (de carpetas|de archivos|de directorios|de la carpeta actual|de aqui|de esta carpeta|de todo)",
            "el arbol",
            "el arbol (de|de la carpeta) {r:texto}",
        ],
        codigo=_arbol,
        tipo="str",
        descripcion="Lo que hay en una carpeta y dentro de cada una de sus carpetas, dibujado como un árbol",
        ejemplos=[
            ("muestra el árbol de carpetas", "print(_es.arbol())"),
            ("muestra el árbol de la carpeta fotos", "print(_es.arbol('fotos'))"),
        ],
    ),
    Entrada(
        python="[x for x in os.listdir() if date.fromtimestamp(os.path.getmtime(x)) == date.today()]",
        formas=[
            "[los] (archivos|ficheros) (modificados|cambiados|tocados|creados|nuevos|de) hoy " + _AQUI,
            "[los] (archivos|ficheros) (modificados|cambiados|creados) hoy " + _DE_CARPETA,
        ],
        codigo=_de_hoy,
        tipo="list",
        descripcion="Los archivos de una carpeta que se han cambiado hoy",
        ejemplos=[("muestra los archivos modificados hoy", "print(_es.modificados_hoy())")],
    ),
    Entrada(
        python="for x in os.listdir(r): borrar x",
        formas=[
            "(vacia|vaciar|vaciame|limpia|limpiar) [toda] [la] <archivos_carpeta> {r:texto}",
            "(borra|borrar|elimina|eliminar) (todo lo que hay en|todo lo que hay dentro de|el contenido de|todo el contenido de|lo que hay dentro de) [la] <archivos_carpeta> {r:texto}",
        ],
        codigo=_con_ruta("_es.vaciar_carpeta(%s)", origen_explicito=True),
        clase="sentencia",
        descripcion="Borra todo lo que hay dentro de una carpeta, pero la carpeta se queda (vacía)",
        nota="En la consola se pregunta antes de hacerlo.",
        ejemplos=[
            ("vacía la carpeta fotos", "_es.vaciar_carpeta('fotos')"),
            ("borra todo lo que hay en la carpeta temporal", "_es.vaciar_carpeta('temporal')"),
        ],
    ),
    Entrada(
        python="datetime.fromtimestamp(os.path.getmtime(r))",
        formas=con_extension(
            [
                "(cuando se modifico|cuando se cambio|cuando se creo|cuando se guardo|cuando se toco|cuando cambio|cuando se edito"
                "|fecha de modificacion de|la fecha de modificacion de|ultima modificacion de|la ultima modificacion de|ultimo cambio de"
                "|cuando fue la ultima vez que se cambio) [el|la] [<archivos_fichero>|<archivos_carpeta>] {r}",
            ]
        )
        + ["(fecha|la fecha|fecha y hora) de [el] [<archivos_fichero>] {r:texto} . {r_ext:texto}",
           "(fecha|la fecha) de [el] <archivos_fichero> {r:texto}"],
        codigo=_fecha_de,
        tipo="str",
        descripcion="Cuándo se cambió un archivo por última vez (el día y la hora)",
        ejemplos=[
            ("cuándo se modificó notas.txt", "_es.fecha_de_archivo('notas.txt')"),
            ("muestra la fecha de notas.txt", "print(_es.fecha_de_archivo('notas.txt'))"),
        ],
    ),
    Entrada(
        python="os.path.abspath(r)",
        formas=[
            "(donde esta|donde se encuentra|donde tengo|en que carpeta esta|donde se guarda|donde guarde|donde esta guardado) [el|la] [<archivos_fichero>|<archivos_carpeta>] {r:texto} . {r_ext:texto}",
            "(donde esta|donde se encuentra|donde tengo|en que carpeta esta) [el|la] (<archivos_fichero>|<archivos_carpeta>) {r:texto}",
        ],
        codigo=_donde_esta,
        tipo="str",
        descripcion="Dónde está un archivo o una carpeta (su ruta completa): lo busca aquí y en las carpetas de dentro",
        ejemplos=[
            ("dónde está notas.txt", "_es.donde_esta('notas.txt')"),
            ("dónde está la carpeta fotos", "_es.donde_esta('fotos')"),
        ],
    ),
    Entrada(
        python="os.rename(r, os.path.splitext(r)[0] + '.md')",
        formas=con_extension(
            [
                "(cambia|cambiar|cambiale|pon|ponle) la extension (de|a) [el] [<archivos_fichero>] {r:texto} . {r_ext:texto} (a|por|en) [.] {ext:texto}",
            ]
        )
        + ["(cambia|cambiar|cambiale|pon|ponle) la extension (de|a) [el] <archivos_fichero> {r:texto} (a|por|en) [.] {ext:texto}"],
        codigo=_cambiar_extension,
        clase="sentencia",
        descripcion="Cambia la extensión de un archivo (lo que va detrás del punto)",
        ejemplos=[("cambia la extensión de notas.txt a .md", "_es.cambiar_extension('notas.txt', 'md')")],
    ),
    Entrada(
        python="open(r, 'w').writelines(sorted(open(r)))",
        formas=con_extension(
            [
                "(ordena|ordenar|ordename) [las] lineas (de|del) [el] [<archivos_fichero>] {r}",
                "(ordena|ordenar|ordename) [las] lineas (de|del) [el] [<archivos_fichero>] {r} (al reves|de mayor a menor|de la z a la a|en orden inverso)",
            ]
        ),
        codigo=_lineas("ordenar_lineas"),
        clase="sentencia",
        descripcion="Ordena por orden alfabético las líneas de un archivo (en el propio archivo)",
        ejemplos=[("ordena las líneas de notas.txt", "_es.ordenar_lineas('notas.txt')")],
    ),
    Entrada(
        python="open(r, 'w').writelines(dict.fromkeys(open(r)))",
        formas=con_extension(
            [
                "(quita|quitar|borra|borrar|elimina|eliminar|suprime) [las] lineas (repetidas|duplicadas|que se repiten|iguales) (de|del|en) [el] [<archivos_fichero>] {r}",
                "(quita|quitar|borra|borrar|elimina|eliminar) [los] (repetidos|duplicados) (de|del) [el] [<archivos_fichero>] {r}",
            ]
        ),
        codigo=_lineas("quitar_lineas_repetidas"),
        clase="sentencia",
        descripcion="Quita las líneas repetidas de un archivo (se queda la primera vez que sale cada una)",
        ejemplos=[("quita las líneas repetidas de notas.txt", "_es.quitar_lineas_repetidas('notas.txt')")],
    ),
    Entrada(
        python="open(r).read().count(x)",
        formas=con_extension(
            [
                "(cuantas veces) (sale|aparece|esta|pone|se repite|se dice|hay) [la palabra|el texto] {x:valor} (en|dentro de) [el] [<archivos_fichero>] {r}",
                "(cuenta|contar|cuentame) [las] veces que (sale|aparece|pone) [la palabra|el texto] {x:valor} (en|dentro de) [el] [<archivos_fichero>] {r}",
            ]
        ),
        codigo=_veces_en_archivo,
        tipo="int",
        texto_en=("x",),
        descripcion="Cuántas veces aparece un texto en un archivo (sin mirar mayúsculas)",
        ejemplos=[("cuántas veces sale hola en notas.txt", "_es.veces_en_archivo('notas.txt', 'hola')")],
    ),
    Entrada(
        python="[fila['precio'] for fila in csv.DictReader(open(r))]",
        formas=[
            "[la] columna {c:texto} (de|del) [el] [<archivos_fichero>] [csv] {r:texto} . csv",
            "[los] (valores|datos|numeros) de la columna {c:texto} (de|del) [el] [<archivos_fichero>] [csv] {r:texto} . csv",
        ],
        codigo=_columna("columna_csv", "list"),
        tipo="list",
        descripcion="Los valores de una columna de un CSV (por su nombre o por su número), como números si lo son",
        ejemplos=[
            ("muestra la columna precio de datos.csv", "print(_es.columna_csv('datos.csv', 'precio'))"),
            ("suma la columna nota de clase.csv", "_es.suma_columna('clase.csv', 'nota')"),
        ],
    ),
    Entrada(
        python="sum(float(fila['precio']) for fila in csv.DictReader(open(r)))",
        formas=[
            "(suma|sumar|sumame|suma todos los valores de|suma todo lo de|total de|el total de) [la] columna {c:texto} (de|del) [el] [<archivos_fichero>] [csv] {r:texto} . csv",
        ],
        codigo=_columna("suma_columna", None),
        descripcion="Suma los números de una columna de un CSV",
        ejemplos=[("suma la columna precio de datos.csv", "_es.suma_columna('datos.csv', 'precio')")],
    ),
    Entrada(
        python="json.dump(list(csv.DictReader(open(r))), open('r.json', 'w'))",
        formas=[
            "(convierte|convertir|conviertelo|pasa|pasar|transforma|transformar|exporta|exportar) [el] [<archivos_fichero>] [csv] {r:texto} . csv (a|en) [un] [<archivos_fichero>] json",
        ],
        codigo=_csv_a_json,
        clase="sentencia",
        descripcion="Convierte un CSV en un JSON con una ficha por fila (datos.csv → datos.json)",
        ejemplos=[("convierte datos.csv a json", "_es.csv_a_json('datos.csv')")],
    ),
    Entrada(
        python="shutil.move(r, d)",
        formas=[
            "(mete|meter|metelo|pon|poner|ponlo|coloca|colocar|deja|dejar) [el|la] [<archivos_fichero>] {r:texto} . {r_ext:texto} (en|dentro de) [la] [<archivos_carpeta>] {d:texto}",
            "(mete|meter|pon|poner|coloca|colocar|deja|dejar) [el|la] (<archivos_fichero>|<archivos_carpeta>) {r:texto} (en|dentro de) [la] [<archivos_carpeta>] {d:texto}",
            "(cambia el nombre a|cambiale el nombre a|cambia el nombre de|cambiale el nombre de|ponle de nombre a) [el|la] [<archivos_fichero>|<archivos_carpeta>] {r:texto} . {r_ext:texto} (por|a|en) {d:texto}",
        ],
        codigo=_meter,
        clase="sentencia",
        importa=("shutil",),
        descripcion="Mete un archivo en una carpeta (lo mueve allí), o le cambia el nombre",
        ejemplos=[
            ("mete a.jpg en fotos", "shutil.move('a.jpg', 'fotos')"),
            ("pon notas.txt en la carpeta viejo", "shutil.move('notas.txt', 'viejo')"),
            ("cambia el nombre a notas.txt por apuntes.txt", "shutil.move('notas.txt', 'apuntes.txt')"),
        ],
    ),
    # --- Moverse y abrir --------------------------------------------------------------
    Entrada(
        python="os.chdir(os.path.expanduser('~/Escritorio'))",
        formas=[
            "(ve|vete|ir|vamos|llevame|muevete|pasate|cambiate|cambia) a [la|el|mi|mis] [<archivos_carpeta>] [de] {r:texto}",
        ],
        codigo=_ir_a,
        clase="sentencia",
        descripcion="Va a una carpeta: la de aquí con ese nombre o, si no hay, la del usuario (escritorio, descargas, documentos...)",
        ejemplos=[
            ("ve a fotos", "_es.ir_a('fotos')"),
            ("ve al escritorio", "_es.ir_a('escritorio')"),
            ("vete a descargas", "_es.ir_a('descargas')"),
        ],
    ),
    Entrada(
        python="enviar r a la papelera",
        formas=con_extension(
            [
                "(tira|tirar|manda|mandar|envia|enviar|mueve|mover|lleva|llevar|echa|echar) [el|la] [<archivos_fichero>|<archivos_carpeta>] {r:texto} a la (papelera|basura|papelera de reciclaje)",
            ]
        )
        + ["(tira|tirar|echa|echar) a la (papelera|basura) [el|la] [<archivos_fichero>|<archivos_carpeta>] {r:texto}"],
        codigo=_papelera,
        clase="sentencia",
        descripcion="Manda un archivo o una carpeta a la papelera del ordenador (de ahí se puede recuperar)",
        ejemplos=[
            ("tira notas.txt a la papelera", "_es.a_la_papelera('notas.txt')"),
            ("manda la carpeta viejo a la papelera", "_es.a_la_papelera('viejo')"),
        ],
    ),
    Entrada(
        python="webbrowser.open(u) / abrir el programa",
        formas=[
            _ABRIR + " [el|la] (programa|aplicacion|app|pagina|web|pagina web|direccion) [de] {m:texto}",
            _ABRIR + " [el|la|mi] {m:texto}",
            "(lanza|arranca|inicia|ejecuta|pon en marcha) [el|la] (programa|aplicacion|app) {m:texto}",
            "(entra en|ve a|vete a|llevame a|navega a|visita) [la] (pagina|web|pagina web) [de] {m:texto}",
        ],
        codigo=_abrir,
        clase="sentencia",
        descripcion="Abre una página en el navegador (por su dirección o su nombre: youtube, google...) o un programa (firefox, la calculadora...)",
        nota="Hace falta un escritorio: en un servidor sin pantalla no se puede abrir nada.",
        ejemplos=[
            ("abre youtube", "_es.abrir('youtube')"),
            ("abre google.com", "_es.abrir('google.com')"),
            ("abre la calculadora", "_es.abrir('calculadora')"),
            ("abre el programa firefox", "_es.abrir('firefox')"),
        ],
    ),
    Entrada(
        python="abrir la carpeta r en el explorador",
        formas=[
            _ABRIR + " [la] <archivos_carpeta> {r:texto}",
            _ABRIR + " (esta carpeta|la carpeta actual|la carpeta de aqui|aqui)",
        ],
        codigo=_abrir,
        clase="sentencia",
        descripcion="Abre una carpeta en el explorador de archivos del ordenador",
        ejemplos=[
            ("abre la carpeta fotos", "_es.abrir('fotos')"),
            ("abre esta carpeta", "_es.abrir('.')"),
        ],
    ),
    Entrada(
        python="abrir r con su programa",
        formas=con_extension(
            [
                _ABRIR + " [el] [<archivos_fichero>] {r:texto} (con su programa|en su programa|con el programa que toque|fuera|en el escritorio)",
            ]
        ),
        codigo=_abrir_archivo,
        clase="sentencia",
        descripcion="Abre un archivo con el programa que le toca (el texto en el editor, la foto en el visor...)",
        nota="En la consola, «abre notas.txt» a secas hace esto.",
        ejemplos=[("abre notas.txt con su programa", "_es.abrir('notas.txt')")],
    ),
    # --- El ordenador ----------------------------------------------------------------
    Entrada(
        python="_es.bateria()",
        formas=[
            "(la|mi) bateria [del ordenador|del portatil|que queda|que me queda]",
            "(bateria|nivel de bateria|el nivel de bateria|la carga|carga de la bateria|la carga de la bateria)",
        ],
        codigo=_llamada("_es.bateria()", "str", "bateria"),
        tipo="str",
        categoria=_RED,
        descripcion="Lo que le queda a la batería, y si se está cargando",
        ejemplos=[("muestra la batería", "print(_es.bateria())")],
    ),
    Entrada(
        python="print(_es.bateria())",
        formas=["(cuanta|que) bateria (tengo|me queda|queda|hay|tiene el ordenador|le queda)"],
        codigo=_orden("print(_es.bateria())", "bateria"),
        clase="sentencia",
        categoria=_RED,
        descripcion="Dice cuánta batería queda",
        ejemplos=[("cuánta batería tengo", "print(_es.bateria())")],
    ),
    Entrada(
        python="_es.tiempo_encendido()",
        formas=[
            "(cuanto tiempo lleva|cuanto lleva|cuanto hace que esta|desde cuando esta) (encendido|funcionando|en marcha) [el ordenador|el equipo|el pc]",
            "(tiempo encendido|el tiempo encendido|tiempo que lleva encendido|el tiempo que lleva encendido) [el ordenador]",
        ],
        codigo=_llamada("_es.tiempo_encendido()", "str"),
        tipo="str",
        categoria=_RED,
        descripcion="Cuánto tiempo lleva encendido el ordenador",
        ejemplos=[("cuánto tiempo lleva encendido el ordenador", "_es.tiempo_encendido()")],
    ),
    Entrada(
        python="platform.processor()",
        formas=[
            "(el procesador|mi procesador|la cpu|mi cpu|el modelo del procesador|el micro) [del ordenador|de mi ordenador]",
            "(que|cual es mi|cual es el) (procesador|cpu|micro) (tengo|tiene el ordenador|tiene mi ordenador|lleva el ordenador)",
        ],
        codigo=_llamada("_es.procesador()", "str", "procesador", "cpu"),
        tipo="str",
        categoria=_RED,
        descripcion="El procesador del ordenador (el modelo y cuántos núcleos tiene)",
        ejemplos=[("qué procesador tengo", "_es.procesador()"), ("muestra el procesador", "print(_es.procesador())")],
    ),
    Entrada(
        python="_es.uso_cpu()",
        formas=[
            "(uso|el uso|consumo|el consumo|carga|la carga) (de la cpu|del procesador|de cpu|de procesador)",
            "(cuanta|que) (cpu|procesador) (se esta usando|se usa|estoy usando|uso|esta usando el ordenador|se esta gastando|gasto)",
            "(cuanto trabaja|cuanto esta trabajando|como de ocupado esta) el (procesador|ordenador)",
        ],
        codigo=_llamada("_es.uso_cpu()", "str"),
        tipo="str",
        categoria=_RED,
        descripcion="Cuánto está trabajando el procesador ahora mismo (en %)",
        ejemplos=[("uso de la cpu", "_es.uso_cpu()"), ("cuánta cpu se está usando", "_es.uso_cpu()")],
    ),
    Entrada(
        python="os.cpu_count()",
        formas=[
            "(cuantos) (nucleos|procesadores|cores|hilos) (tiene|tengo|hay en) [el|mi] [procesador|ordenador|cpu|equipo]",
        ],
        codigo="os.cpu_count()",
        tipo="int",
        importa=("os",),
        categoria=_RED,
        descripcion="Cuántos núcleos tiene el procesador",
        ejemplos=[("cuántos núcleos tiene mi procesador", "os.cpu_count()")],
    ),
    Entrada(
        python="getpass.getuser()",
        formas=[
            "(quien soy|quien soy yo|con que usuario estoy|con que usuario he entrado|que usuario soy)",
            "(mi usuario|mi nombre de usuario|el nombre de usuario|el usuario del ordenador|mi cuenta|el usuario)",
            "(cual es|como se llama) (mi usuario|mi nombre de usuario|el usuario|mi cuenta)",
        ],
        codigo=_llamada("getpass.getuser()", "str", "usuario"),
        tipo="str",
        importa=("getpass",),
        categoria=_RED,
        descripcion="El usuario con el que se ha entrado en el ordenador",
        ejemplos=[("quién soy", "getpass.getuser()"), ("cuál es mi usuario", "print(getpass.getuser())")],
    ),
    Entrada(
        python="_es.informacion_del_sistema()",
        formas=[
            "(informacion|la informacion|datos|los datos|caracteristicas|las caracteristicas|detalles|resumen) (del sistema|del ordenador|de mi ordenador|del equipo|de mi equipo|de mi pc|del pc)",
            "(como es|que tiene) (mi ordenador|el ordenador|este ordenador|mi equipo|mi pc)",
            "(que|cual) (sistema|sistema operativo) (tengo|hay|uso|es este|es|tiene el ordenador|tiene este ordenador|tiene mi ordenador)",
        ],
        codigo=_llamada("_es.informacion_del_sistema()", "list"),
        tipo="list",
        categoria=_RED,
        descripcion="Todo sobre el ordenador en una tabla: sistema, procesador, memoria, disco, batería...",
        ejemplos=[("información del sistema", "_es.informacion_del_sistema()")],
    ),
    Entrada(
        python="os.kill(pid, signal.SIGTERM)",
        formas=[
            "(cierra|cerrar|cierrame|mata|matar|termina|terminar|finaliza|finalizar|para|parar|deten|detener) [el|la] (programa|proceso|aplicacion|app) {m:texto}",
            "(cierra|cerrar|cierrame|mata|matar) {m:texto}",
        ],
        codigo=_cerrar,
        clase="sentencia",
        categoria=_RED,
        descripcion="Cierra un programa que está abierto (por su nombre o por su número)",
        nota="En la consola se pregunta antes de hacerlo. Se le pide que se cierre: no se le obliga.",
        ejemplos=[
            ("cierra el programa firefox", "_es.cerrar_programa('firefox')"),
            ("mata el proceso 1234", "_es.cerrar_programa('1234')"),
        ],
    ),
    Entrada(
        python="print('\\a', end='')",
        formas=["(pita|pitame|haz un pitido|haz un sonido|haz ruido|suena|haz que suene|emite un pitido|un pitido|pitido|beep)"],
        codigo=_orden("_es.pitido()"),
        clase="sentencia",
        categoria=_RED,
        descripcion="Hace el sonido de aviso de la terminal",
        ejemplos=[("haz un pitido", "_es.pitido()")],
    ),
    Entrada(
        python="subprocess.run(['shutdown', ...])",
        formas=[
            "(apaga|apagar|apagame) (el ordenador|el equipo|el pc|el sistema|la maquina|el portatil)",
            "(reinicia|reiniciar|reiniciame) (el ordenador|el equipo|el pc|el sistema|la maquina|el portatil)",
            "(suspende|suspender|duerme|dormir|pon a dormir) (el ordenador|el equipo|el pc|el sistema|el portatil)",
        ],
        codigo=lambda v, p: Resultado(
            "_es.%s()" % ("reiniciar" if palabras_fijas(p, v) & {"reinicia", "reiniciar", "reiniciame"}
                          else "suspender" if palabras_fijas(p, v) & {"suspende", "suspender", "duerme", "dormir"} else "apagar")
        ),
        clase="sentencia",
        categoria=_RED,
        descripcion="Apaga, reinicia o suspende el ordenador",
        nota="En la consola se pregunta antes de apagar o reiniciar.",
        ejemplos=[
            ("apaga el ordenador", "_es.apagar()"),
            ("reinicia el ordenador", "_es.reiniciar()"),
            ("suspende el ordenador", "_es.suspender()"),
        ],
    ),
    # --- La red ----------------------------------------------------------------------
    Entrada(
        python="subprocess.run(['ping', '-c', '4', e])",
        formas=[
            "(haz|hazme|haz un) ping (a|al|contra) [la direccion|el equipo|el servidor|el router|la ip] {e:texto}",
            "(ping|pinguea|pinguear|haz ping) [a] {e:texto}",
        ],
        codigo=_ping,
        clase="sentencia",
        categoria=_RED,
        descripcion="Mira si un aparato o una página contesta, y cuánto tarda (como la orden «ping»)",
        ejemplos=[("haz ping a 192.168.1.1", "_es.ping('192.168.1.1')"), ("ping google.com", "_es.ping('google.com')")],
    ),
    Entrada(
        python="socket.create_connection((e, 443))",
        formas=[
            "(esta funcionando|funciona|esta caida|esta caido|esta activa|esta activo|esta en marcha|va|anda|contesta|responde|esta viva|esta vivo|se puede entrar en) [la pagina|la web|el servidor] {e:texto}",
            "{e:texto} (esta funcionando|funciona|esta caida|esta caido|contesta|responde|esta activa)",
        ],
        codigo=_responde,
        tipo="bool",
        categoria=_RED,
        descripcion="Si una página o un aparato de la red contesta",
        ejemplos=[("está funcionando google.com", "_es.contestar(_es.responde('google.com'))")],
    ),
    Entrada(
        python="_es.wifi()",
        formas=[
            "(mi wifi|la wifi|mi red wifi|la red wifi|el nombre de mi wifi|el nombre de la wifi|nombre de mi red wifi"
            "|el nombre de mi red wifi|nombre de mi wifi|la red a la que estoy conectado|mi red)",
            "(cual es|como se llama|que) (mi wifi|la wifi|mi red wifi|la red wifi|mi red|wifi tengo)",
            "(a que wifi|a que red wifi|a que red) estoy conectado",
        ],
        codigo=_llamada("_es.wifi()", "str", "wifi"),
        tipo="str",
        categoria=_RED,
        descripcion="El nombre de la red wifi a la que está conectado el ordenador",
        ejemplos=[("cuál es mi wifi", "print(_es.wifi())"), ("nombre de mi red wifi", "_es.wifi()")],
    ),
    Entrada(
        python="uuid.getnode()",
        formas=[
            "(mi|la) (direccion mac|mac) [del ordenador|de mi ordenador|de la tarjeta de red]",
            "(direccion mac|la direccion fisica)",
            "(cual es) (mi direccion mac|mi mac|la direccion mac)",
        ],
        codigo=_llamada("_es.direccion_mac()", "str", "mac"),
        tipo="str",
        categoria=_RED,
        descripcion="La dirección MAC del ordenador (el número de fábrica de su tarjeta de red)",
        ejemplos=[("mi dirección mac", "_es.direccion_mac()")],
    ),
    # --- Texto -----------------------------------------------------------------------
    Entrada(
        python="hashlib.sha256(x.encode()).hexdigest()",
        formas=[
            "[el|la] (md5|sha1|sha256|sha512|sha224|sha384) (de|del) [el texto|la palabra|el archivo] {x:valor}",
            "(calcula|calcular|saca|sacame|dame) [el|la] (md5|sha1|sha256|sha512|hash|huella|resumen) (de|del) [el texto|la palabra|el archivo] {x:valor}",
            "[el|la] (hash|huella) (de|del) [el texto|la palabra|el archivo] {x:valor}",
        ],
        codigo=_resumen,
        tipo="str",
        texto_en=("x",),
        categoria="Texto",
        descripcion="La huella (md5, sha256...) de un texto, o de un archivo si se dice su nombre",
        ejemplos=[
            ("calcula el md5 de hola", "print(_es.resumen('hola', 'md5'))"),
            ("sha256 de hola", "_es.resumen('hola', 'sha256')"),
        ],
    ),
    Entrada(
        python="base64.b64encode(x.encode()).decode()",
        formas=[
            "(codifica|codificar|pasa|pasar|convierte|convertir) [el texto|la palabra] {x:valor} (en|a) base64",
            "{x:valor} (en|a) base64",
        ],
        codigo=_con_texto("_es.a_base64(%s)", "str"),
        tipo="str",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Un texto escrito en base64 (como se mandan los datos en algunos sitios)",
        ejemplos=[("codifica hola en base64", "_es.a_base64('hola')")],
    ),
    Entrada(
        python="base64.b64decode(x).decode()",
        formas=[
            "(decodifica|decodificar|descodifica|descodificar|traduce) [el texto] {x:valor} (de|desde) base64",
            "(decodifica|decodificar|descodifica|descodificar) [el] base64 {x:valor}",
            "{x:valor} (de|desde) base64",
        ],
        codigo=_con_texto("_es.de_base64(%s)", "str"),
        tipo="str",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Lo que pone un texto escrito en base64",
        ejemplos=[("decodifica aG9sYSBhIHRp de base64", "_es.de_base64('aG9sYSBhIHRp')")],
    ),
    Entrada(
        python="print('¡Hola!')",
        formas=["(saluda|saludame|saludar)"],
        codigo=_orden("print('¡Hola!')", "saluda", "saludar"),
        clase="sentencia",
        categoria="Texto",
        descripcion="Saluda",
        ejemplos=[("saluda", "print('¡Hola!')")],
    ),
    # --- Texto dicho tal cual («pon hola en mayúsculas»): con una variable lo hacen las de Texto ---
    Entrada(
        python="print(x.upper())",
        formas=[
            "<texto_pasar> {x:valor} (a|en) <texto_mayus>",
            "(escribe|escribeme|dime|di|muestra|muestrame|ensename) {x:valor} en <texto_mayus>",
        ],
        codigo=_con_texto_dicho("{x}.upper()"),
        clase="sentencia",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Enseña un texto en mayúsculas",
        ejemplos=[("pon hola en mayúsculas", "print('hola'.upper())"), ("muestra hola en mayúsculas", "print('hola'.upper())")],
    ),
    Entrada(
        python="print(x.lower())",
        formas=[
            "<texto_pasar> {x:valor} (a|en) <texto_minus>",
            "(escribe|escribeme|dime|di|muestra|muestrame|ensename) {x:valor} en <texto_minus>",
        ],
        codigo=_con_texto_dicho("{x}.lower()"),
        clase="sentencia",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Enseña un texto en minúsculas",
        ejemplos=[("convierte HOLA a minúsculas", "print('HOLA'.lower())")],
    ),
    Entrada(
        python="print(x.capitalize())",
        formas=[
            "(pon|poner|escribe) (en mayuscula|con mayuscula) la (primera letra|primera|inicial) de {x:valor}",
            "(pon|poner) (mayuscula inicial|la primera letra en mayuscula|la primera en mayuscula|la inicial en mayuscula) (a|en) {x:valor}",
            "<texto_pasar> {x:valor} (con mayuscula inicial|con la primera en mayuscula|con la primera letra en mayuscula)",
        ],
        codigo=_con_texto_dicho("{x}.capitalize()"),
        clase="sentencia",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Enseña un texto con la primera letra en mayúscula",
        ejemplos=[("pon en mayúscula la primera letra de hola", "print('hola'.capitalize())")],
    ),
    Entrada(
        python="print(x[::-1])",
        formas=[
            "(invierte|invertir|da la vuelta a|dale la vuelta a|pon al reves|escribe al reves|di al reves|dime al reves) [la palabra|el texto|la frase] {x:valor}",
            "(escribe|di|dime|pon|muestra|muestrame) [la palabra|el texto|la frase] {x:valor} (al reves|del reves|invertido|invertida)",
        ],
        codigo=_con_texto_dicho("{x}[::-1]"),
        clase="sentencia",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Enseña un texto al revés (de la última letra a la primera)",
        ejemplos=[("da la vuelta a hola", "print('hola'[::-1])"), ("invierte la palabra hola", "print('hola'[::-1])")],
    ),
    Entrada(
        python="print(x.replace(' ', ''))",
        formas=[
            "(quita|quitar|quitale|elimina|eliminar|borra|borrar) [todos] [los] espacios (de|a|en|del texto) {x:valor}",
        ],
        codigo=_con_texto_dicho("{x}.replace(' ', '')"),
        clase="sentencia",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Enseña un texto sin ningún espacio",
        ejemplos=[('quita los espacios de "  hola  mundo "', "print('  hola  mundo '.replace(' ', ''))")],
    ),
    Entrada(
        python="print(''.join(sorted(x)))",
        formas=["(ordena|ordenar|ordename) [las] letras (de|del texto|de la palabra) {x:valor}"],
        codigo=_con_texto_dicho("''.join(sorted({x}))"),
        clase="sentencia",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Enseña las letras de un texto ordenadas",
        ejemplos=[("ordena las letras de hola", "print(''.join(sorted('hola')))")],
    ),
    Entrada(
        python="print(len(x))",
        formas=["(cuenta|contar|cuentame) [las] (letras|caracteres) (de|del texto|de la palabra|que tiene) {x:valor}"],
        codigo=_con_texto_dicho("len({x})"),
        clase="sentencia",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Cuántas letras tiene un texto",
        ejemplos=[("cuenta las letras de hola", "print(len('hola'))")],
    ),
    Entrada(
        python="print(sum(1 for c in x.lower() if c in 'aeiouáéíóúü'))",
        formas=[
            "(cuantas) vocales (tiene|hay en|lleva) [la palabra|el texto|la frase] {x:valor}",
            "(cuenta|contar|cuentame) [las] vocales (de|que tiene) [la palabra|el texto|la frase] {x:valor}",
        ],
        codigo=_con_texto_dicho("sum(1 for letra in {x}.lower() if letra in 'aeiouáéíóúü')"),
        clase="sentencia",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Cuántas vocales tiene una palabra dicha tal cual",
        ejemplos=[("cuántas vocales tiene murciélago", "print(sum(1 for letra in 'murciélago'.lower() if letra in 'aeiouáéíóúü'))")],
    ),
    Entrada(
        python="print(x.split(','))",
        formas=[
            "(separa|separar|separame|divide|dividir|parte|partir|trocea|trocear) {x:valor} (por|en) [las|los] (comas|coma|puntos|punto|guiones|guion|barras|barra|espacios|espacio|palabras)",
        ],
        codigo=_separar_texto,
        clase="sentencia",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Enseña los trozos de un texto separado por comas, espacios...",
        ejemplos=[('separa "a,b,c" por las comas', "print('a,b,c'.split(','))")],
    ),
    Entrada(
        python="print(*[x] * n, sep='\\n')",
        formas=[
            "(repite|repetir|repiteme) {x:valor} {n} veces",
        ],
        codigo=_repetir_texto,
        clase="sentencia",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Escribe un texto varias veces, una en cada línea",
        ejemplos=[("repite hola 3 veces", "print(*['hola'] * 3, sep='\\n')")],
    ),
    Entrada(
        python="_es.hablar(x)",
        formas=[
            "(di|dime|lee|leeme|pronuncia) {x:valor} en voz alta",
            "(di|dime|lee|leeme) en voz alta {x:valor}",
            "(habla|hablame) [y di] {x:valor}",
        ],
        codigo=_hablar,
        clase="sentencia",
        texto_en=("x",),
        categoria="Texto",
        descripcion="Dice un texto en voz alta con la voz del ordenador (si tiene un programa para hablar)",
        nota="En Linux hace falta espeak o speech-dispatcher; en Mac y Windows ya viene.",
        ejemplos=[("di hola en voz alta", "_es.hablar('hola')")],
    ),
    # --- Cuentas ---------------------------------------------------------------------
    Entrada(
        python="for i in range(1, 11): print(n, 'x', i, '=', n * i)",
        formas=[
            "[la] tabla (del|de) {n}",
            "[la] tabla de multiplicar (del|de) {n}",
            "(dime|di|muestra|muestrame|ensename|escribe) [la] tabla [de multiplicar] (del|de) {n}",
        ],
        codigo=_tabla,
        clase="sentencia",
        categoria="Cuentas y comparaciones",
        descripcion="Enseña la tabla de multiplicar de un número (del 1 al 10)",
        ejemplos=[("la tabla del 7", "_es.tabla_de_multiplicar(7)"), ("tabla de multiplicar del 9", "_es.tabla_de_multiplicar(9)")],
    ),
    Entrada(
        python="fibonacci(n)",
        formas=["[el] (fibonacci|numero de fibonacci|termino de fibonacci) (de|del|numero) {n}", "[el] {n} de fibonacci"],
        codigo=_fibonacci("fibonacci", "int"),
        tipo="int",
        categoria="Cuentas y comparaciones",
        descripcion="El número de Fibonacci que va en ese puesto (0, 1, 1, 2, 3, 5, 8...: el 10 es 55)",
        ejemplos=[("fibonacci de 10", "_es.fibonacci(10)")],
    ),
    Entrada(
        python="[fibonacci(i) for i in range(n)]",
        formas=[
            "[los] {n} primeros (numeros|terminos) de fibonacci",
            "[los] primeros {n} (numeros|terminos) de fibonacci",
            "[la] (sucesion|serie) de fibonacci (hasta|de) {n} [numeros|terminos]",
        ],
        codigo=_fibonacci("primeros_fibonacci", "list"),
        tipo="list",
        categoria="Cuentas y comparaciones",
        descripcion="Los primeros números de la sucesión de Fibonacci",
        ejemplos=[("los 10 primeros números de fibonacci", "_es.primeros_fibonacci(10)")],
    ),
    Entrada(
        python="round(x * 21 / 100, 2)",
        formas=["[el] iva (de|del|a) {x}", "(calcula|calcular|cuanto es) el iva (de|del|a) {x}"],
        codigo=_iva("iva"),
        tipo="float",
        categoria="Cuentas y comparaciones",
        descripcion="El IVA de un precio (el 21 %)",
        ejemplos=[("calcula el iva de 100", "print(round(100 * 21 / 100, 2))")],
    ),
    Entrada(
        python="round(x * 121 / 100, 2)",
        formas=["{x} (mas iva|con iva|con el iva|iva incluido|mas el iva)"],
        codigo=_iva("con"),
        tipo="float",
        sufijo=7,
        categoria="Cuentas y comparaciones",
        descripcion="Un precio con el IVA (21 %) sumado",
        ejemplos=[("100 más iva", "round(100 * 121 / 100, 2)")],
    ),
    Entrada(
        python="round(x * 100 / 121, 2)",
        formas=["{x} (sin iva|sin el iva|quitando el iva|menos el iva)"],
        codigo=_iva("sin"),
        tipo="float",
        sufijo=7,
        categoria="Cuentas y comparaciones",
        descripcion="Un precio con IVA, sin él (quitando el 21 %)",
        ejemplos=[("121 sin iva", "round(121 * 100 / 121, 2)")],
    ),
    Entrada(
        python="round(x * (100 - d) / 100, 2)",
        formas=[
            "{x} con [un|el] {d} [%|por ciento] de descuento",
            "{x} (menos|quitando) [un|el] {d} (%|por ciento)",
            "{x} rebajado [un|el] {d} (%|por ciento)",
        ],
        codigo=_descuento,
        tipo="float",
        sufijo=7,
        categoria="Cuentas y comparaciones",
        descripcion="Un precio con un descuento (en tanto por ciento)",
        ejemplos=[("80 con un 15% de descuento", "round(80 * (100 - 15) / 100, 2)")],
    ),
    # --- Fechas y avisos ---------------------------------------------------------------
    Entrada(
        python="print(_es.fecha_en_letra(fecha, completa=True))",
        formas=[
            "(que dia|que fecha|que dia de la semana|en que dia|que dia del mes) (es|sera|fue|era|cae|caera|cayo|caia) {f}",
            "{f} (que dia|que fecha|que dia de la semana) (es|sera|fue|era|cae|caera|cayo)",
        ],
        codigo=_que_dia,
        clase="sentencia",
        categoria="Fechas y horas",
        descripcion="Qué día es (o fue, o será) una fecha: mañana, ayer, dentro de unos días, hace unas semanas...",
        ejemplos=[
            ("qué día es mañana", "print(_es.fecha_en_letra(datetime.date.today() + datetime.timedelta(days=1), completa=True))"),
            ("qué día será dentro de 10 días", "print(_es.fecha_en_letra(datetime.date.today() + datetime.timedelta(days=10), completa=True))"),
        ],
    ),
    Entrada(
        python="print((datetime.now() + timedelta(hours=2)).strftime('%H:%M'))",
        formas=["(que hora) (sera|es|era|fue|seran|son) {f}"],
        codigo=_que_hora,
        clase="sentencia",
        categoria="Fechas y horas",
        descripcion="Qué hora será dentro de un rato (o qué hora era hace un rato)",
        ejemplos=[(
            "qué hora será dentro de 2 horas",
            "print((datetime.datetime.now().replace(microsecond=0) + datetime.timedelta(hours=2)).strftime('%H:%M'))",
        )],
    ),
    Entrada(
        python="date.today().year - n",
        formas=[
            "(cuantos) años (tiene|tendra|cumple) (alguien|una persona|uno|el que|la que|quien) (que nacio|nacido|nacida|que ha nacido) en [el] [año] {n}",
            "[la] edad de (alguien|una persona|quien) (que nacio|nacido|nacida) en [el] [año] {n}",
            "(si naci|si nacio|naciendo) en [el] [año] {n} (cuantos años tengo|cuantos años tiene|que edad tengo|que edad tiene)",
        ],
        codigo=_edad,
        tipo="int",
        categoria="Fechas y horas",
        descripcion="Los años que cumple este año alguien que nació en un año",
        ejemplos=[("cuántos años tiene alguien que nació en 1990", "datetime.date.today().year - 1990")],
    ),
    Entrada(
        python="time.sleep(segundos); print('¡Ya!')",
        formas=[
            "(avisame|avisa|avisanos|despiertame|recuerdame|llamame) (en|dentro de|cuando pasen) {n} (segundos|segundo|minutos|minuto|min|horas|hora)",
            "(pon|ponme|crea|creame) [una|un] (alarma|aviso|temporizador|cuenta atras) (en|dentro de|de|para dentro de) {n} (segundos|segundo|minutos|minuto|min|horas|hora)",
            "(alarma|temporizador|aviso|cuenta atras) (de|en|dentro de|para dentro de) {n} (segundos|segundo|minutos|minuto|min|horas|hora)",
        ],
        codigo=_avisar,
        clase="sentencia",
        categoria="Fechas y horas",
        descripcion="Espera el tiempo que se diga y avisa (con un pitido). Se para con Ctrl+C",
        ejemplos=[
            ("avísame en 5 minutos", "_es.avisar(5 * 60)"),
            ("temporizador de 30 segundos", "_es.avisar(30)"),
        ],
    ),
    # --- Listas ----------------------------------------------------------------------
    Entrada(
        python="sorted([5, 3, 8, 1])",
        formas=[
            "(ordena|ordenar|ordename) [de menor a mayor|de mayor a menor|al reves|de forma descendente] [los numeros] {valores:lista}",
            "(ordena|ordenar|ordename) [los numeros] {valores:lista} (de menor a mayor|de mayor a menor|al reves|de forma descendente)",
        ],
        codigo=_ordenar_numeros,
        tipo="list",
        categoria="Listas y colecciones",
        descripcion="Ordena unos números (o palabras) dichos en la misma frase",
        ejemplos=[
            ("ordena 5, 3, 8 y 1", "sorted([5, 3, 8, 1])"),
            ("ordena de mayor a menor 5, 3, 8 y 1", "sorted([5, 3, 8, 1], reverse=True)"),
        ],
    ),
    Entrada(
        python="calendar.month(año, mes)",
        formas=[
            "el calendario (de este mes|del mes|de hoy|del mes actual|de ahora)",
            "el calendario (del mes que viene|del proximo mes|del mes siguiente|del mes pasado|del mes anterior)",
            "el calendario",
            "el calendario (de|del mes de) {mes:texto} (de|del) [ano] {anio}",
            "el calendario (de|del mes de) {mes:texto}",
        ],
        codigo=_calendario,
        tipo="str",
        categoria="Fechas y horas",
        descripcion="El calendario de un mes, con los días de la semana (el de este mes si no se dice cuál)",
        ejemplos=[
            ("muestra el calendario", "print(_es.calendario())"),
            ("muestra el calendario del mes que viene", "import datetime\nprint(_es.calendario(datetime.date.today().month + 1))"),
            ("muestra el calendario de marzo de 2027", "print(_es.calendario(3, 2027))"),
        ],
    ),
    Entrada(
        python="os.environ['PATH'].split(os.pathsep)",
        formas=["(el|la variable) (path|camino de busqueda)", "las carpetas del path"],
        codigo=lambda v, p: p.nodo("_es.nombres(os.environ.get('PATH', '').split(os.pathsep))", "list", importa=("os",)),
        tipo="list",
        categoria=_RED,
        descripcion="Las carpetas donde el ordenador busca los programas (la variable PATH)",
        ejemplos=[("muestra el path", "import os\nprint(_es.nombres(os.environ.get('PATH', '').split(os.pathsep)))")],
    ),
    Entrada(
        python="lista = [3, 1, 2]",
        formas=["(crea|crear|haz|hazme|creame) [una|la] lista (con|de) {valores:lista}"],
        codigo=_lista_nueva,
        clase="sentencia",
        categoria="Listas y colecciones",
        descripcion="Crea una lista con lo que se diga y la guarda con el nombre «lista»",
        nota="Para darle otro nombre: «crea una lista llamada compras con pan y leche».",
        ejemplos=[("crea una lista con 3, 1 y 2", "lista = [3, 1, 2]")],
    ),
    Entrada(
        python="lista = [1, 2, 3]",
        formas=["(crea|crear|haz|hazme|creame) [una|la] lista (con|de) {sueltos:texto}"],
        codigo=_lista_de_numeros_sueltos,
        clase="sentencia",
        categoria="Listas y colecciones",
        descripcion="Crea una lista con números dichos uno detrás de otro, sin comas",
        ejemplos=[("crea una lista con 1 2 3", "lista = [1, 2, 3]")],
    ),
]
