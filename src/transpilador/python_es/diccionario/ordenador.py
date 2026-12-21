"""El día a día con el ordenador, dicho como órdenes sueltas: «dónde estoy»,
«ver archivos», «vuelve atrás», «ejecuta juego.es»...

Son las frases que se escriben en la consola para moverse y poner en marcha
programas. Todas se convierten en Python normal (``os``, ``shutil``...), igual
que el resto del diccionario.

Las rutas se entienden igual que en :mod:`.archivos`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..nodos import Nodo, Resultado, literal
from . import Entrada
from .archivos import con_extension, extension, juntar_extension, parece_archivo, preparar_rutas, ruta
from .sistema import _listar_orden, _subir

CATEGORIA = "El ordenador"

Valores = Dict[str, Any]

#: Los programas que se pueden poner en marcha: en español y en Python.
_EXTENSIONES_PROGRAMA = ("es", "py")

_VER = "(ver|ve|mira|mirar|ensena|ensename|muestrame|dime|a ver)"
_EJECUTAR = "(ejecuta|ejecutar|lanza|lanzar|arranca|arrancar|corre|correr|pon en marcha|poner en marcha|juega a|jugar a)"


def _listar_si_es_carpeta(v: Valores, p: Any) -> Optional[Resultado]:
    """«muestra lo que hay en fotos»: si el nombre no es de un archivo (eso es leerlo), es ver la carpeta."""
    r = v.get("r")
    if isinstance(r, Nodo) and r.fin > r.inicio:
        texto = p.texto_original(r.inicio, r.fin).strip()
        if parece_archivo(texto) or len(texto.split()) != 1:
            return None  # «lo que hay en la posición 2 de frutas» es otra cosa
        conocido = p.sim.buscar(texto) if texto.isidentifier() else None
        if conocido is not None and conocido[1] not in (None, "str"):
            v["r"] = p.nodo(conocido[0], conocido[1])
            return Resultado("print(%s)" % conocido[0])  # «qué hay en lista»: lo que tiene la lista
    return _listar_orden(v, p)


def _programa(v: Valores, p: Any) -> Optional[Resultado]:
    """«ejecuta juego.es»: pone en marcha otro programa y, cuando acaba, sigue."""
    if not juntar_extension(v, p, "r"):
        return None
    if not preparar_rutas(v, p, "r", explicita=True, especiales=False):
        return None
    r: Nodo = v["r"]
    if extension(r) not in _EXTENSIONES_PROGRAMA:
        return None  # «ejecuta saludar»: eso es usar una función
    return Resultado("_es.ejecutar_programa(%s)" % r.codigo)


def _archivos_de_aqui(v: Valores, p: Any) -> Optional[Nodo]:
    """«los archivos», sin decir de dónde: los de la carpeta en la que se está."""
    for nombre in ("archivos", "ficheros"):
        if p.sim.buscar(nombre) is not None:
            return None  # la persona tiene una variable que se llama así
    return p.nodo("_es.nombres(os.listdir())", "list", importa=("os",))


def _con_ruta(plantilla: str, origen_explicito: Optional[bool] = None):
    """Una orden con una ruta ``{r}`` y, si se dice, un destino ``{d}``."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        if not juntar_extension(v, p, "r", "d"):
            return None
        if not preparar_rutas(v, p, "r", explicita=origen_explicito, especiales=False):
            return None
        argumentos = [v["r"].codigo]
        if "d" in v:
            if not preparar_rutas(v, p, "d", explicita=True, especiales=False):
                return None
            argumentos.append(v["d"].codigo)
        return Resultado(plantilla % ", ".join(argumentos))

    return codigo


def _buscar_texto(v: Valores, p: Any) -> Optional[Resultado]:
    """«busca hola en notas.txt»: las líneas del archivo donde aparece."""
    if not juntar_extension(v, p, "r"):
        return None
    if not preparar_rutas(v, p, "r", especiales=False):
        return None
    return Resultado("_es.buscar_en_archivo(%s, %s)" % (v["r"].codigo, _lo_buscado(v["x"], p).codigo))


def _lo_buscado(x: Nodo, p: Any) -> Nodo:
    """Lo que se busca, tal como se ha escrito: «busca tres» busca la palabra, no el número 3."""
    if x.es_literal and x.fin > x.inicio:
        return literal(p.texto_original(x.inicio, x.fin).strip().strip("'\"«»"), inicio=x.inicio, fin=x.fin)
    return x


def _lineas_con(v: Valores, p: Any) -> Optional[Nodo]:
    """«las líneas de notas.txt que contienen hola»."""
    if not juntar_extension(v, p, "r"):
        return None
    r = ruta(v.get("r"), p)
    if r is None:
        return None
    x = _lo_buscado(v["x"], p)
    return p.nodo(
        "[linea for linea in open(%s, encoding='utf-8').read().splitlines() if %s in linea]" % (r.codigo, p.texto_de(x)),
        "list",
        [r, x],
        desconocidas=(),  # lo que se busca es un texto: no hace falta que sea una palabra conocida
    )


def _direccion(v: Valores, p: Any) -> Optional[Nodo]:
    """La dirección de internet del hueco ``u``: escrita tal cual o guardada en una variable."""
    u = v.get("u")
    if not isinstance(u, Nodo) or u.fin <= u.inicio:
        return None
    if u.es_literal and isinstance(u.valor, str):
        texto = p.texto_original(u.inicio, u.fin).strip().strip("'\"«»").strip()
        if " " in texto or "." not in texto:
            return None  # «descarga la música»: eso no es una dirección
        return literal(texto, inicio=u.inicio, fin=u.fin)
    if u.desconocido or u.dudoso:
        return None
    return u


def _descargar(v: Valores, p: Any) -> Optional[Resultado]:
    """«descarga https://ejemplo.com/foto.png»: la guarda aquí con su nombre (o con el que se diga)."""
    if not juntar_extension(v, p, "d"):
        return None
    u = _direccion(v, p)
    if u is None:
        return None
    argumentos = [u.codigo]
    if "d" in v:
        if not preparar_rutas(v, p, "d", explicita=True, especiales=False):
            return None
        argumentos.append(v["d"].codigo)
    return Resultado("_es.descargar(%s)" % ", ".join(argumentos))


def _pagina(v: Valores, p: Any) -> Optional[Nodo]:
    u = _direccion(v, p)
    if u is None:
        return None
    return p.nodo("_es.pagina(%s)" % u.codigo, "str", [u])


def _instalar(v: Valores, p: Any) -> Optional[Resultado]:
    """«instala requests»: una librería de Python (el nombre, tal cual)."""
    m = v.get("m")
    if not isinstance(m, Nodo) or m.fin <= m.inicio:
        return None
    nombre = p.texto_original(m.inicio, m.fin).strip().strip("'\"")
    if not nombre or " " in nombre:
        return None
    return Resultado("_es.instalar(%r)" % nombre)


ENTRADAS: List[Entrada] = [
    Entrada(
        python="print(os.getcwd())",
        formas=[
            "(donde|en que sitio|en que lugar) (estoy|estamos|me encuentro|nos encontramos)",
            "(dime|di|muestra|muestrame|ensename) (donde|en que sitio|en que lugar) (estoy|estamos|me encuentro)",
        ],
        codigo="print(os.getcwd())",
        clase="sentencia",
        importa=("os",),
        descripcion="Dice en qué carpeta se está trabajando",
        ejemplos=[("dónde estoy", "print(os.getcwd())"), ("dime dónde estoy", "print(os.getcwd())")],
    ),
    Entrada(
        python="print(_es.nombres(os.listdir()))",
        formas=[
            _VER + " [los|las] (archivos|ficheros|cosas) (de|que hay en|dentro de) [la] [<archivos_carpeta>] {r:texto}",
            _VER + " (que|lo que) hay (en|dentro de) [la] [<archivos_carpeta>] {r:texto}",
            "que hay (en|dentro de) [la] <archivos_carpeta> {r:texto}",
            _VER + " [los|las] (archivos|ficheros|cosas) [de aqui|que hay aqui|que hay|de esta carpeta|de la carpeta actual]",
            "(ver|ve|mira|mirar|ensena|ensename|muestra|muestrame|dime|a ver) (que|lo que) hay [aqui|en esta carpeta|en la carpeta actual]",
            "que hay (aqui|en esta carpeta|en la carpeta actual)",
        ],
        codigo=_listar_orden,
        clase="sentencia",
        importa=("os",),
        descripcion="Enseña lo que hay en la carpeta en la que se está (o en la que se diga), un nombre en cada línea",
        ejemplos=[
            ("ver archivos", "print(_es.nombres(os.listdir()))"),
            ("mira qué hay", "print(_es.nombres(os.listdir()))"),
            ("qué hay aquí", "print(_es.nombres(os.listdir()))"),
            ("ver los archivos de la carpeta fotos", "print(_es.nombres(os.listdir('fotos')))"),
        ],
    ),
    Entrada(
        python="print(_es.nombres(os.listdir(r)))",
        formas=[
            "(muestra|mostrar|ensena|muestrame|ensename) [todo] (lo que hay|que hay|lo que tiene|que tiene) (en|dentro de) {r:texto}",
            "(que|lo que) hay (en|dentro de) {r:texto}",
        ],
        codigo=_listar_si_es_carpeta,
        clase="sentencia",
        importa=("os",),
        descripcion="Enseña lo que hay dentro de una carpeta dicha por su nombre (si es un archivo, lo que pone)",
        ejemplos=[
            ("muestra lo que hay en fotos", "print(_es.nombres(os.listdir('fotos')))"),
            ("qué hay en fotos", "print(_es.nombres(os.listdir('fotos')))"),
        ],
    ),
    Entrada(
        python="sorted(os.listdir())",
        formas=["(los|las) (archivos|ficheros)"],
        codigo=_archivos_de_aqui,
        tipo="list",
        importa=("os",),
        descripcion="Los nombres de lo que hay en la carpeta en la que se está, por orden alfabético",
        ejemplos=[
            ("muestra los archivos", "print(_es.nombres(os.listdir()))"),
            ("para cada archivo de los archivos muestra archivo", "for archivo in _es.nombres(os.listdir()):\n    print(archivo)"),
        ],
    ),
    Entrada(
        python="os.chdir('..')",
        formas=[
            "(vuelve|volver|regresa|regresar|ve|vete|ir) (atras|hacia atras|para atras)",
            "(vuelve|volver|regresa|regresar) a [la] <archivos_carpeta> (anterior|de antes)",
        ],
        codigo=_subir,  # como «sal de la carpeta»: luego «ahí» ya no se sabe qué carpeta es
        clase="sentencia",
        importa=("os",),
        descripcion="Vuelve a la carpeta de arriba (la que contiene a la actual)",
        ejemplos=[("vuelve atrás", "os.chdir('..')")],
    ),
    Entrada(
        python="exec(open(r).read())",
        formas=[
            _EJECUTAR + " [el|al] [programa|juego|archivo|fichero] {r:texto} . {r_ext:texto}",
            _EJECUTAR + " [el|al] [programa|juego|archivo|fichero] {r:texto}",
        ],
        codigo=_programa,
        clase="sentencia",
        descripcion="Pone en marcha un programa guardado en un archivo (escrito en español o en Python) y, cuando acaba, sigue",
        nota="Los programas en español se guardan en archivos que acaban en «.es».",
        ejemplos=[
            ("ejecuta juego.es", "_es.ejecutar_programa('juego.es')"),
            ("lanza el programa cuentas.py", "_es.ejecutar_programa('cuentas.py')"),
        ],
    ),
    # --- Buscar dentro de un archivo ----------------------------------------------
    Entrada(
        python="[linea for linea in open(r) if x in linea] (enseñándolas)",
        formas=con_extension(
            [
                "(busca|buscar|encuentra|encontrar|localiza|localizar) [el texto|la palabra|las palabras|la frase] {x:valor} (en|dentro de|dentro del) [el] [<archivos_fichero>] {r:texto}",
                "(busca|buscar|mira|mirar|dime) (donde|en que lineas|en que linea) (pone|aparece|sale|dice|esta) {x:valor} (en|dentro de|dentro del) [el] [<archivos_fichero>] {r:texto}",
            ]
        ),
        codigo=_buscar_texto,
        clase="sentencia",
        texto_en=("x",),
        descripcion="Busca un texto dentro de un archivo y enseña las líneas donde aparece, con su número",
        nota="No distingue mayúsculas de minúsculas.",
        ejemplos=[
            ("busca hola en notas.txt", "_es.buscar_en_archivo('notas.txt', 'hola')"),
            ("busca la palabra error en el archivo registro.txt", "_es.buscar_en_archivo('registro.txt', 'error')"),
        ],
    ),
    Entrada(
        python="[linea for linea in open(r) if x in linea]",
        formas=con_extension(
            [
                "(lineas|las lineas) (con|que contienen|que contengan|que tienen|que tengan|donde aparece|donde sale|donde pone) [el texto|la palabra] {x:valor} (de|del|en|en el) [<archivos_fichero>] {r}",
            ]
        ),
        codigo=_lineas_con,
        tipo="list",
        texto_en=("x",),
        descripcion="Las líneas de un archivo en las que aparece un texto",
        ejemplos=[
            (
                "muestra las líneas con hola de notas.txt",
                "print([linea for linea in open('notas.txt', encoding='utf-8').read().splitlines() if 'hola' in linea])",
            ),
        ],
    ),
    # --- Comprimir ------------------------------------------------------------------
    Entrada(
        python="shutil.make_archive(r, 'zip', r)",
        formas=con_extension(
            [
                "(comprime|comprimir|empaqueta|empaquetar) [el|la] [<archivos_carpeta>|<archivos_fichero>] {r:texto} (en|como|a) [el] [<archivos_fichero>] {d:texto}",
            ],
            "d",
        )
        + [
            "(comprime|comprimir|empaqueta|empaquetar) [el|la] [<archivos_carpeta>|<archivos_fichero>] {r:texto} . {r_ext:texto}",
            "(comprime|comprimir|empaqueta|empaquetar) [el|la] [<archivos_carpeta>|<archivos_fichero>] {r:texto}",
            "(haz|hazme|crea|creame|genera|prepara) un (zip|comprimido|archivo comprimido) (de|con) [el|la] "
            "[<archivos_carpeta>|<archivos_fichero>] {r:texto} . {r_ext:texto}",
            "(haz|hazme|crea|creame|genera|prepara) un (zip|comprimido|archivo comprimido) (de|con) [el|la] "
            "[<archivos_carpeta>|<archivos_fichero>] {r:texto}",
        ],
        codigo=_con_ruta("_es.comprimir(%s)", origen_explicito=True),
        clase="sentencia",
        descripcion="Guarda una carpeta entera (o un archivo) en un solo archivo comprimido, que ocupa menos",
        nota="Si no se dice el nombre, el archivo comprimido se llama como la carpeta, acabado en «.zip».",
        ejemplos=[
            ("comprime la carpeta fotos", "_es.comprimir('fotos')"),
            ("comprime la carpeta fotos en copia.zip", "_es.comprimir('fotos', 'copia.zip')"),
        ],
    ),
    Entrada(
        python="shutil.unpack_archive(r)",
        formas=[
            "(descomprime|descomprimir|desempaqueta|desempaquetar|extrae|extraer) [el] [<archivos_fichero>] {r:texto} . {r_ext:texto} (en|a|dentro de) [la] [<archivos_carpeta>] {d:texto}",
            "(descomprime|descomprimir|desempaqueta|desempaquetar|extrae|extraer) [el] [<archivos_fichero>] {r:texto} . {r_ext:texto}",
            "(descomprime|descomprimir|desempaqueta|desempaquetar) [el] [<archivos_fichero>] {r:texto}",
        ],
        codigo=_con_ruta("_es.descomprimir(%s)", origen_explicito=True),
        clase="sentencia",
        descripcion="Saca lo que hay dentro de un archivo comprimido (aquí, o en la carpeta que se diga)",
        ejemplos=[
            ("descomprime fotos.zip", "_es.descomprimir('fotos.zip')"),
            ("descomprime fotos.zip en la carpeta viaje", "_es.descomprimir('fotos.zip', 'viaje')"),
        ],
    ),
    # --- Borrar una carpeta con lo que tenga --------------------------------------
    Entrada(
        python="shutil.rmtree(r)",
        formas=[
            "(borra|borrar|elimina|eliminar|suprime) [toda] [la] <archivos_carpeta> {r:texto} (con todo lo que tiene dentro|con todo lo que tiene|con todo lo que hay dentro|con todo lo de dentro|con todo|entera|completa|y todo lo que tiene dentro|y todo lo que tiene|y todo su contenido|y lo de dentro|aunque tenga cosas|aunque no este vacia)",
        ],
        codigo=_con_ruta("_es.borrar_carpeta_entera(%s)", origen_explicito=True),
        clase="sentencia",
        descripcion="Borra una carpeta con todo lo que tiene dentro (no se puede deshacer)",
        nota="En la consola se pregunta antes de hacerlo.",
        ejemplos=[
            ("borra la carpeta fotos con todo lo que tiene", "_es.borrar_carpeta_entera('fotos')"),
            ("borra la carpeta viejo entera", "_es.borrar_carpeta_entera('viejo')"),
        ],
    ),
    # --- El disco -------------------------------------------------------------------
    Entrada(
        python="shutil.disk_usage('.').free",
        formas=[
            "(espacio libre|el espacio libre|sitio libre|el sitio libre) [(del|en el) (disco|ordenador)]",
            "(espacio|el espacio|sitio|el sitio) que queda [libre] [(en el|del) (disco|ordenador)]",
        ],
        codigo="shutil.disk_usage('.').free",
        tipo="int",
        importa=("shutil",),
        descripcion="Lo que queda libre en el disco, en bytes",
        ejemplos=[("libre vale el espacio libre", "libre = shutil.disk_usage('.').free")],
    ),
    Entrada(
        python="print(shutil.disk_usage('.').free)",
        formas=[
            "(cuanto|que) (espacio|sitio) (queda|hay|tengo|me queda) [libre] [(en el|del) (disco|ordenador)]",
            "(cuanto|cuanta) (disco|disco duro) (queda|hay|tengo|me queda) [libre]",
            "(dime|muestra|muestrame|ensename|mira) (cuanto|que) (espacio|sitio) (queda|hay|tengo|me queda) [libre] [(en el|del) (disco|ordenador)]",
            "(dime|muestra|muestrame|ensename|mira) (el espacio libre|el sitio libre) [(del|en el) (disco|ordenador)]",
        ],
        codigo="print(_es.espacio_libre())",
        clase="sentencia",
        descripcion="Dice cuánto sitio queda libre en el disco",
        ejemplos=[("cuánto espacio queda", "print(_es.espacio_libre())")],
    ),
    # --- Internet ---------------------------------------------------------------------
    Entrada(
        python="urllib.request.urlretrieve(u, r)",
        formas=[
            "(descarga|descargar|baja|bajar|bajate|descargate) [el archivo|la pagina|la imagen|la foto] [de] {u:texto} (como|en|a) [el] [<archivos_fichero>] {d:texto} . {d_ext:texto}",
            "(descarga|descargar|baja|bajar|bajate|descargate) [el archivo|la pagina|la imagen|la foto] [de] {u:texto}",
            "(descarga|descargar|baja|bajar|bajate|descargate) {u} (como|en) [el] [<archivos_fichero>] {d:texto} . {d_ext:texto}",
            "(descarga|descargar|bajate|descargate) {u}",
        ],
        codigo=_descargar,
        clase="sentencia",
        descripcion="Guarda aquí un archivo que está en una dirección de internet",
        nota="Si no se dice con qué nombre guardarlo, se usa el que tiene en la dirección.",
        ejemplos=[
            ("descarga https://ejemplo.com/foto.png", "_es.descargar('https://ejemplo.com/foto.png')"),
            ("descarga https://ejemplo.com/datos.csv como datos.csv", "_es.descargar('https://ejemplo.com/datos.csv', 'datos.csv')"),
        ],
    ),
    Entrada(
        python="urllib.request.urlopen(u).read().decode()",
        formas=[
            "(contenido|el contenido|texto|el texto) de [la] (pagina|web|direccion) [web|de internet] {u}",
            "(lo que hay en|lo que pone en) [la] (pagina|web|direccion) [web|de internet] {u}",
            "(pagina|la pagina|web|la web) [web|de internet] {u}",
        ],
        codigo=_pagina,
        tipo="str",
        descripcion="El texto que hay en una dirección de internet",
        ejemplos=[
            ("texto vale el contenido de la página https://ejemplo.com", "texto = _es.pagina('https://ejemplo.com')"),
        ],
    ),
    # --- Librerías --------------------------------------------------------------------
    Entrada(
        python="pip install m",
        formas=[
            "(instala|instalar|instalame|instalate) [la|el|una|un] [libreria|biblioteca|modulo|paquete] [de python] {m:texto}",
        ],
        codigo=_instalar,
        clase="sentencia",
        descripcion="Añade a Python una librería hecha por otras personas, para poder usarla con «importa»",
        nota="Hace falta internet. Después se usa como cualquier otra: «importa requests».",
        ejemplos=[
            ("instala requests", "_es.instalar('requests')"),
            ("instala la librería numpy", "_es.instalar('numpy')"),
        ],
    ),
]
