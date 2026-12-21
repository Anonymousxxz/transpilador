"""El sistema y los datos: carpetas («los archivos de la carpeta fotos»,
«entra en la carpeta fotos»), el programa («sal del programa», «el primer
argumento»), el ordenador («el sistema operativo»), JSON («guarda datos en
datos.json») y CSV («las filas de tabla.csv»).

(En Python: ``os``, ``os.path``, ``sys``, ``platform``, ``getpass``,
``json``, ``csv`` y ``pathlib``.)

Las rutas se entienden igual que en :mod:`.archivos`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ...normalizar import normalizar
from ..nodos import Nodo, Resultado, literal
from . import POSTFIJO, Entrada
from ..lexico import TEXTO
from .archivos import (
    _RE_RUTA,
    _cruda,
    _de_hueco_texto,
    _empieza_pegada,
    _explicita,
    _leer_expresion,
    _literal_ruta,
    _sin_articulos,
    carpeta_de_destino,
    nodo_de_codigo,
    palabras_fijas,
    preparar_rutas,
    ruta,
    rutas_enumeradas,
    unir_en_carpeta,
)

CATEGORIA = "Carpetas, sistema y datos"

Valores = Dict[str, Any]

# ---------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------


def con_texto(formas: List[str], hueco: str = "r") -> List[str]:
    """Las formas y, detrás, las mismas con la ruta del final tal cual (``{r:texto}``).

    Al final de una expresión, ``{r:texto}`` se queda una sola palabra: así
    «los archivos de la carpeta copia» se entiende aunque «copia» sea una
    palabra conocida.
    """
    final = "{%s}" % hueco
    return list(formas) + [f[: -len(final)] + "{%s:texto}" % hueco for f in formas if f.endswith(final)]


def con_articulo(formas: List[str]) -> List[str]:
    """Las formas y también con «los»/«las» delante, como palabra fija.

    Así «los archivos de la carpeta actual» es esto y no «los de la carpeta
    actual que son archivos» (una forma general de las listas).
    """
    return ["(los|las) " + f for f in formas] + list(formas)


def _carpeta(v: Valores, p: Any, clave: str = "r") -> Optional[Nodo]:
    """La carpeta del hueco (la frase ya dice que es una carpeta); sin hueco, la carpeta actual."""
    if clave not in v:
        return p.nodo("os.getcwd()", "str", importa=("os",))
    return ruta(v.get(clave), p, True)


def _listado(carpeta: Nodo) -> str:
    """``os.listdir(...)``; la carpeta actual sin escribirla."""
    if carpeta.codigo == "os.getcwd()":
        return "os.listdir()"
    return "os.listdir(%s)" % carpeta.codigo


def _extension_pedida(v: Valores, p: Any) -> Optional[str]:
    """«.txt», «txt», «png»... → ``'.txt'`` (o None si no parece una extensión)."""
    ext = v.get("ext")
    if not isinstance(ext, Nodo) or ext.fin <= ext.inicio:
        return None
    crudo = p.texto_original(ext.inicio, ext.fin).strip().strip("'\"").lstrip(".").lower()
    if not crudo or not crudo.isalnum() or len(crudo) > 8:
        return None
    return "." + crudo


def _listar(que: str):
    """Lo que hay en una carpeta: todo, solo carpetas, de una extensión, también dentro de las subcarpetas o cuántos."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        carpeta = _carpeta(v, p)
        if carpeta is None:
            return None
        if que == "todo":
            return p.nodo("_es.nombres(%s)" % _listado(carpeta), "list", [carpeta], importa=("os",))
        if que == "cuantos":
            return p.nodo("len(%s)" % _listado(carpeta), "int", [carpeta], importa=("os",))
        aqui = carpeta.codigo == "os.getcwd()"
        if que == "carpetas":
            return p.nodo(
                "_es.nombres(x.name for x in os.scandir(%s) if x.is_dir())" % ("" if aqui else carpeta.codigo),
                "list", [carpeta], importa=("os",),
            )
        if que == "extension":
            ext = _extension_pedida(v, p)
            if ext is None:
                return None
            return p.nodo(
                "_es.nombres(x for x in %s if x.lower().endswith(%r))" % (_listado(carpeta), ext),
                "list", [carpeta], importa=("os",),
            )
        # También lo que hay dentro de las subcarpetas.
        return p.nodo(
            "_es.nombres(x for x in pathlib.Path(%s).rglob('*') if x.is_file())" % ("'.'" if aqui else carpeta.codigo),
            "list", [carpeta], importa=("pathlib",),
        )

    return codigo


def _listar_orden(v: Valores, p: Any) -> Optional[Resultado]:
    """«lista los archivos de la carpeta fotos»: uno en cada línea."""
    if "r" in v:
        if not preparar_rutas(v, p, "r", explicita=True):
            return None
        carpeta = v["r"]
    else:
        carpeta = p.nodo("os.getcwd()", "str", importa=("os",))
    return Resultado("print(_es.nombres(%s))" % _listado(carpeta))  # vacía: «(ninguno)»


def con_comillas(formas: List[str]) -> List[str]:
    """Las formas y también con el nombre entre comillas («carga "mis datos.json"»).

    Entre comillas la extensión va dentro del texto, así que esas formas no
    la piden aparte: la mira ``_ruta_con``.
    """
    otras = []
    for forma in formas:
        for ext in (" . json", " . csv"):
            if "{r:texto}" + ext in forma:
                otras.append(forma.replace("{r:texto}" + ext, "{r:texto}"))
    return list(formas) + otras


def _entre_comillas(base: Nodo, p: Any, ext: str) -> Optional[Nodo]:
    """«"datos.json"»: un solo texto entre comillas que acaba en esa extensión."""
    i = _sin_articulos(p, base.inicio, base.fin)
    if base.fin != i + 1 or p.t[i].tipo != TEXTO:
        return None
    nombre = p.t[i].clave.strip()
    if "\n" in nombre or not nombre.lower().endswith("." + ext) or len(nombre) <= len(ext) + 1:
        return None
    return _literal_ruta(nombre, p, i, i + 1)


def _ruta_con(ext: str, clave: str = "r"):
    """Junta en ``v[clave]`` el nombre y la extensión fija de la forma («datos» + «.json»).

    Si la forma no lleva la extensión aparte, el nombre tiene que venir entre
    comillas y acabar en ella («"mis datos.json"»).
    """

    def juntar(v: Valores, p: Any) -> bool:
        base = v.get(clave)
        if not isinstance(base, Nodo) or base.fin <= base.inicio:
            return False
        punto = base.fin
        if punto + 1 >= p.n or p.t[punto].clave != "." or p.t[punto + 1].clave != ext:
            citado = _entre_comillas(base, p, ext)
            if citado is None:
                return False
            v[clave] = citado
            return True
        if not p.t[punto].pegado or not p.t[punto + 1].pegado or _empieza_pegada(p, base.inicio):
            return False
        explicita = _explicita(base, p)
        limpia = _cruda(p, base.inicio, punto + 2, explicita)
        if limpia is None:
            return False
        v[clave] = limpia
        return True

    return juntar


_JSON = _ruta_con("json")
_CSV = _ruta_con("csv")

#: Leer un JSON o un CSV entero sin dejar el archivo abierto.
_LEER = "pathlib.Path(%s).read_text(encoding='utf-8')"


def _codigo_json(r: Nodo) -> str:
    return "json.loads(%s)" % (_LEER % r.codigo)


def _codigo_csv(r: Nodo, columnas: bool) -> str:
    lector = "csv.DictReader" if columnas else "csv.reader"
    return "list(%s(io.StringIO(%s)))" % (lector, _LEER % r.codigo)


def _con_columnas(p: Any, v: Valores) -> bool:
    fijas = palabras_fijas(p, v)
    return bool(fijas & {"registros", "fichas", "cabecera", "encabezado", "encabezados", "titulos", "columnas"})


def _cargar(formato: str, como: str):
    """Leer un JSON o un CSV: como valor, como orden que lo enseña, o guardándolo en una variable."""
    juntar = _JSON if formato == "json" else _CSV
    importa = ("json", "pathlib") if formato == "json" else ("csv", "io", "pathlib")

    def codigo(v: Valores, p: Any) -> Any:
        if "r_ruta" in v:
            # «carga el json de ruta»: la ruta puede ser una variable o un nombre cualquiera.
            limpia = ruta(v.pop("r_ruta"), p, True)
            if limpia is None:
                return None
            v["r"] = limpia
        elif not juntar(v, p):
            return None
        r: Nodo = v["r"]
        datos = _codigo_json(r) if formato == "json" else _codigo_csv(r, _con_columnas(p, v))
        if como == "expresion":
            return p.nodo(datos, None if formato == "json" else "list", [r], importa=importa)
        if como == "variable":
            nombre: str = v["d"]
            return Resultado(
                "%s = %s" % (nombre, datos),
                define=[(nombre, None if formato == "json" else "list")],
                asigna=[nombre],
                importa=frozenset(importa),
            )
        return Resultado("_es.ver(%s)" % datos, importa=frozenset(importa))

    return codigo


def _guardar(formato: str):
    """Guardar un valor en un archivo JSON o CSV."""
    juntar = _JSON if formato == "json" else _CSV

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        if "r_ruta" in v:
            if not preparar_rutas(v, p, "r_ruta", explicita=True, especiales=False):
                return None
            v["r"] = v.pop("r_ruta")
        elif not juntar(v, p):
            return None
        x: Nodo = v["x"]
        r: Nodo = v["r"]
        if formato == "csv":
            return Resultado("_es.archivos_guardar_csv(%s, %s)" % (r.codigo, x.codigo))
        return Resultado(
            "pathlib.Path(%s).write_text(json.dumps(%s, ensure_ascii=False, indent=2), encoding='utf-8')"
            % (r.codigo, x.codigo),
            importa=frozenset(("json", "pathlib")),
        )

    return codigo


def _cada_fila(v: Valores, p: Any) -> Optional[Resultado]:
    """«para cada fila de tabla.csv»: de fila en fila (cada una, una lista de textos)."""
    variable: str = v["var"]
    if normalizar(variable) in ("linea", "lineas", "renglon", "renglones"):
        return None  # «para cada línea de tabla.csv»: las líneas de texto (eso es de archivos)
    if not _CSV(v, p):
        return None
    lector = "csv.DictReader" if _con_columnas(p, v) else "csv.reader"
    tipo = "dict" if lector == "csv.DictReader" else "list"
    return Resultado(
        "for %s in %s(io.StringIO(%s)):" % (variable, lector, _LEER % v["r"].codigo),
        define=[(variable, tipo)],
        asigna=[variable],
        bucle=variable,
        importa=frozenset(("csv", "io", "pathlib")),
    )


def _nombre_variable(v: Valores, p: Any) -> Optional[Nodo]:
    """El nombre de una variable de entorno: «HOME», «"PATH"» o una variable con el nombre dentro."""
    n = v.get("n")
    if not isinstance(n, Nodo):
        return None
    if _de_hueco_texto(n, p):
        crudo = p.texto_original(n.inicio, n.fin).strip()
        if crudo[:1] in ("'", '"'):
            leido = _leer_expresion(p, n.inicio, n.fin)
            return leido if leido is not None and leido.es_literal else None
        if crudo.isupper() or not crudo.isidentifier():
            return literal(crudo, inicio=n.inicio, fin=n.fin) if _RE_RUTA.fullmatch(crudo) else None
        leido = _leer_expresion(p, n.inicio, n.fin)
        if leido is not None and leido.nombre_simple and leido.tipo in (None, "str") and not leido.desconocidas:
            return leido  # una variable que guarda el nombre
        return literal(crudo, inicio=n.inicio, fin=n.fin)
    if n.tipo in (None, "str") and not n.desconocidas:
        return n
    return None


def _variable_entorno(v: Valores, p: Any) -> Optional[Nodo]:
    nombre = _nombre_variable(v, p)
    if nombre is None:
        return None
    return p.nodo("os.environ.get(%s, '')" % nombre.codigo, "str", [nombre], importa=("os",))


def _poner_variable_entorno(v: Valores, p: Any) -> Optional[Resultado]:
    nombre = _nombre_variable(v, p)
    if nombre is None:
        return None
    x: Nodo = v["x"]
    if x.es_literal and isinstance(x.valor, (int, float)) and not isinstance(x.valor, bool):
        valor = repr(str(x.valor))  # «a 3» → '3' (con punto decimal, como lo leen los programas)
    elif x.tipo in ("int", "float"):
        valor = "str(%s)" % x.codigo
    elif x.tipo == "str":
        valor = x.codigo
    else:
        valor = "_es.texto(%s)" % x.codigo
    return Resultado("os.environ[%s] = %s" % (nombre.codigo, valor), importa=frozenset(("os",)))


#: «el primer argumento» → 1...
_ORDINALES = {"primer": 1, "primero": 1, "segundo": 2, "tercer": 3, "tercero": 3, "cuarto": 4, "quinto": 5}


def _argumento(v: Valores, p: Any) -> Optional[Nodo]:
    if "n" in v:
        n: Nodo = v["n"]
        if n.tipo not in (None, "int") or n.desconocido or n.desconocidas:
            return None
        return p.nodo("sys.argv[%s]" % n.codigo, "str", [n], importa=("sys",))
    for palabra in palabras_fijas(p, v):
        if palabra in _ORDINALES:
            return p.nodo("sys.argv[%d]" % _ORDINALES[palabra], "str", importa=("sys",))
    return None


def _salir(v: Valores, p: Any) -> Optional[Resultado]:
    if "n" in v:
        n: Nodo = v["n"]
        if n.tipo not in (None, "int") or n.desconocido or n.desconocidas:
            return None
        return Resultado("sys.exit(%s)" % n.codigo, importa=frozenset(("sys",)))
    fijas = palabras_fijas(p, v)
    if fijas & {"error", "fallo", "problema"}:
        return Resultado("sys.exit(1)", importa=frozenset(("sys",)))
    return Resultado("sys.exit()", importa=frozenset(("sys",)))


#: Desde dentro, la carpeta en la que se ha entrado es la actual (para un «ahí» de después).
_YA_DENTRO = (("carpeta", "os.getcwd()"),)


def _entrar(v: Valores, p: Any) -> Optional[Resultado]:
    """«entra en la carpeta fotos»; «entra», «entra ahí»: en la última carpeta nombrada."""
    if "r" not in v:
        codigo = p.sim.rutas.get("carpeta")
        if not codigo or codigo == "os.getcwd()":
            return None  # «entra» sin haber nombrado ninguna carpeta: ¿en cuál?
        inicio, fin = p.actual
        v["r"] = nodo_de_codigo(codigo, p, inicio, fin)
    elif not preparar_rutas(v, p, "r", explicita=True):
        return None
    return Resultado("os.chdir(%s)" % v["r"].codigo, importa=frozenset(("os",)), nombra=_YA_DENTRO)


def _subir(v: Valores, p: Any) -> Resultado:
    # Al salir, «ahí» ya no se sabe qué carpeta es: hay que volver a nombrarla.
    return Resultado("os.chdir('..')", importa=frozenset(("os",)), nombra=(("carpeta", ""),))


def _varias_carpetas(v: Valores, p: Any) -> Optional[List[Nodo]]:
    """La carpeta del hueco ``r``, o varias («crea las carpetas a, b y c»)."""
    una = ruta(v.get("r"), p, True, especiales=False)
    if una is not None:
        return [una]
    return rutas_enumeradas(v.get("r"), p, True, especiales=False)


def _crear_carpeta(v: Valores, p: Any) -> Optional[Resultado]:
    """«crea la carpeta fotos», «crea las carpetas a, b y c», «crea la carpeta fotos en prueba»."""
    carpetas = _varias_carpetas(v, p)
    hay_destino, destino = carpeta_de_destino(v, p)
    if not carpetas or (hay_destino and destino is None):
        return None
    v["r"] = carpetas[0]
    rutas = [unir_en_carpeta(destino, x) if destino is not None else x.codigo for x in carpetas]
    return Resultado(
        "\n".join("os.makedirs(%s, exist_ok=True)" % r for r in rutas),
        importa=frozenset(("os",)),
        nombra=(("carpeta", rutas[-1]),),
    )


def _borrar_carpeta(v: Valores, p: Any) -> Optional[Resultado]:
    carpetas = _varias_carpetas(v, p)
    if not carpetas:
        return None
    v["r"] = carpetas[0]
    return Resultado("\n".join("os.rmdir(%s)" % x.codigo for x in carpetas), importa=frozenset(("os",)))


#: Nombres de la variable de un «para cada» que dicen que se recorren carpetas, no archivos.
_VARIABLES_CARPETA = frozenset("carpeta carpetas subcarpeta subcarpetas directorio directorios".split())


def _cada_archivo(v: Valores, p: Any) -> Optional[Resultado]:
    """«para cada archivo de la carpeta fotos»: uno a uno, con la carpeta delante («fotos/a.png»)."""
    variable: str = v.get("var") or "archivo"
    if "r" in v:
        if not preparar_rutas(v, p, "r", explicita=True):
            return None
        carpeta = v["r"].codigo
    else:
        carpeta = ""
    argumentos = [carpeta] if carpeta and carpeta != "os.getcwd()" else []
    ext = _extension_pedida(v, p)
    if "ext" in v and ext is None:
        return None
    if ext is not None:
        argumentos = (argumentos or ["None"]) + [repr(ext)]
    if normalizar(variable) in _VARIABLES_CARPETA:
        argumentos.append("carpetas=True")
    return Resultado(
        "for %s in _es.archivos_de(%s):" % (variable, ", ".join(argumentos)),
        define=[(variable, "str")],
        asigna=[variable],
        bucle=variable,
    )


# ---------------------------------------------------------------------------
# Entradas
# ---------------------------------------------------------------------------

#: «la carpeta fotos», «fotos», «la carpeta llamada fotos».
_CARPETA = "[la] [<archivos_carpeta>] [llamada|que se llama]"
#: «del archivo», «el json»...
_ARCHIVO_JSON = "[el] [<archivos_fichero>] [json]"
_ARCHIVO_CSV = "[el] [<archivos_fichero>] [csv]"

_LIMPIAR = "print('\\x1b[2J\\x1b[H', end='')"


def _limpiar_terminal(v: Valores, p: Any) -> Optional[str]:
    inicio, fin = p.actual
    claves = [x.clave for x in p.t[inicio:fin]]
    if "terminal" not in claves and "consola" not in claves:
        encontrado = p.sim.buscar("turtle")
        if encontrado is not None and encontrado[1] == "modulo":
            return None  # se está dibujando: «limpia la pantalla» borra el dibujo
    return _LIMPIAR


ENTRADAS: List[Entrada] = [
    # --- Carpetas -----------------------------------------------------------
    Entrada(
        python="os.getcwd()",
        formas=[
            "(carpeta|directorio) (actual|de trabajo|en la que estoy|en la que estamos|donde estoy|donde estamos)",
            "(ruta|camino) (actual|de la carpeta actual|de la carpeta de trabajo)",
            "(en que|en cual) (carpeta|directorio) (estoy|estamos)",
        ],
        codigo="os.getcwd()",
        tipo="str",
        importa=("os",),
        descripcion="La carpeta en la que se está trabajando (donde se buscan los archivos sin carpeta)",
        ejemplos=[
            ("muestra la carpeta actual", "print(os.getcwd())"),
            ("sitio vale la carpeta de trabajo", "sitio = os.getcwd()"),
        ],
    ),
    Entrada(
        python="os.path.expanduser('~')",
        formas=["(carpeta|directorio) (personal|de usuario|de inicio|de casa)", "mi carpeta personal"],
        codigo="os.path.expanduser('~')",
        tipo="str",
        importa=("os",),
        descripcion="La carpeta personal del usuario (la de sus documentos, fotos...)",
        ejemplos=[("muestra la carpeta personal", "print(os.path.expanduser('~'))")],
    ),
    Entrada(
        python="tempfile.gettempdir()",
        formas=["(carpeta|directorio) (temporal|de temporales|de archivos temporales)"],
        codigo="tempfile.gettempdir()",
        tipo="str",
        importa=("tempfile",),
        descripcion="La carpeta de los archivos temporales (los que se pueden borrar sin pena)",
        ejemplos=[("muestra la carpeta temporal", "print(tempfile.gettempdir())")],
    ),
    Entrada(
        python="sorted(os.listdir(r))",
        formas=con_texto(
            con_articulo(["(archivos|ficheros|cosas) (de|que hay en|que tiene|dentro de) " + _CARPETA + " {r}"])
            + [
                "(lo que hay en|que hay en|contenido de) [la] <archivos_carpeta> {r}",
                "(nombres de los archivos|lista de archivos) (de|que hay en) " + _CARPETA + " {r}",
            ]
        )
        + con_articulo(["(archivos|ficheros|cosas) (de|que hay en|dentro de) (esta|este) (carpeta|directorio)"]),
        codigo=_listar("todo"),
        tipo="list",
        importa=("os",),
        descripcion="Los nombres de lo que hay en una carpeta (archivos y carpetas), por orden alfabético",
        nota="«los archivos de aquí» o «de la carpeta actual»: los de la carpeta en la que se está.",
        ejemplos=[
            ("muestra los archivos de la carpeta fotos", "print(_es.nombres(os.listdir('fotos')))"),
            ("nombres vale los archivos de fotos", "nombres = _es.nombres(os.listdir('fotos'))"),
            ("muestra los archivos de aquí", "print(_es.nombres(os.listdir()))"),
            ("para cada archivo en los archivos de la carpeta fotos muestra archivo", "for archivo in _es.nombres(os.listdir('fotos')):\n    print(archivo)"),
        ],
    ),
    Entrada(
        python="[x for x in os.listdir(r) if x.endswith('.txt')]",
        formas=con_texto(
            con_articulo(
                [
                    "(archivos|ficheros) . {ext:texto} (de|que hay en|dentro de) " + _CARPETA + " {r}",
                    "(archivos|ficheros) (con extension|con la extension|acabados en|terminados en|que acaban en|que terminan en|de tipo|del tipo) [.] {ext:texto} (de|que hay en|dentro de) " + _CARPETA + " {r}",
                ]
            )
        ),
        codigo=_listar("extension"),
        tipo="list",
        importa=("os",),
        descripcion="Los archivos de una carpeta que acaban en una extensión («.txt», «.png»...)",
        ejemplos=[
            ("muestra los archivos .txt de la carpeta notas", "print(_es.nombres(x for x in os.listdir('notas') if x.lower().endswith('.txt')))"),
            ("fotos vale los archivos con extensión png de la carpeta viaje", "fotos = _es.nombres(x for x in os.listdir('viaje') if x.lower().endswith('.png'))"),
        ],
    ),
    Entrada(
        python="[x.name for x in os.scandir(r) if x.is_dir()]",
        formas=con_texto(
            con_articulo(["(carpetas|subcarpetas|directorios|subdirectorios) (de|que hay en|que tiene|dentro de) " + _CARPETA + " {r}"])
        )
        # «muestra las carpetas», «muestra solo las carpetas de aquí»
        + ["(las|solo las|todas las|mis) (carpetas|subcarpetas|directorios) [que hay] [aqui|de aqui|en esta carpeta|de esta carpeta]"],
        codigo=_listar("carpetas"),
        tipo="list",
        importa=("os",),
        descripcion="Las carpetas que hay dentro de una carpeta",
        ejemplos=[
            ("muestra las carpetas de fotos", "print(_es.nombres(x.name for x in os.scandir('fotos') if x.is_dir()))"),
            ("muestra solo las carpetas", "print(_es.nombres(x.name for x in os.scandir() if x.is_dir()))"),
        ],
    ),
    Entrada(
        python="pathlib.Path(r).rglob('*')",
        formas=con_articulo(
            [
                "(archivos|ficheros) de " + _CARPETA + " {r:texto} (y sus subcarpetas|y de sus subcarpetas|con sus subcarpetas|y todas sus subcarpetas|incluidas las subcarpetas|contando las subcarpetas|y lo que hay dentro)",
                "(archivos|ficheros) de [la] <archivos_carpeta> {r:texto} y de (todas|las) [las] (carpetas|subcarpetas) que tiene dentro",
            ]
        ),
        codigo=_listar("dentro"),
        tipo="list",
        importa=("pathlib",),
        descripcion="Todos los archivos de una carpeta y de las carpetas que tiene dentro (con su ruta)",
        ejemplos=[
            (
                "muestra los archivos de la carpeta fotos y sus subcarpetas",
                "print(_es.nombres(x for x in pathlib.Path('fotos').rglob('*') if x.is_file()))",
            )
        ],
    ),
    Entrada(
        python="len(os.listdir(r))",
        formas=con_texto(
            [
                "(cuantos archivos hay en|cuantos archivos tiene|cuantas cosas hay en|numero de archivos de|numero de archivos en|cantidad de archivos de|cantidad de archivos en) " + _CARPETA + " {r}",
            ]
        ),
        codigo=_listar("cuantos"),
        tipo="int",
        importa=("os",),
        descripcion="Cuántas cosas (archivos y carpetas) hay en una carpeta",
        ejemplos=[("muestra cuántos archivos hay en la carpeta fotos", "print(len(os.listdir('fotos')))")],
    ),
    Entrada(
        python="print(*os.listdir(r), sep='\\n')",
        formas=[
            "(lista|enumera|listar) [los] (archivos|ficheros) (de|que hay en|dentro de) " + _CARPETA + " {r:texto}",
            "(lista|enumera|listar) [lo que hay en] [la] <archivos_carpeta> {r:texto}",
            "(lista|enumera|listar) [los] (archivos|ficheros) [de aqui|que hay aqui|de esta carpeta|de la carpeta actual]",
        ],
        codigo=_listar_orden,
        clase="sentencia",
        importa=("os",),
        descripcion="Enseña lo que hay en una carpeta, un nombre en cada línea",
        ejemplos=[
            ("lista los archivos de la carpeta fotos", "print(_es.nombres(os.listdir('fotos')))"),
            ("lista los archivos", "print(_es.nombres(os.listdir()))"),
        ],
    ),
    Entrada(
        python="for archivo in os.listdir(r)",
        formas=[
            "(para|por) cada {var:nombre} (de|en|dentro de|que hay en|que hay dentro de) [la] <archivos_carpeta> [llamada|que se llama] {r:texto}",
            "(para|por) cada {var:nombre} . {ext:texto} (de|en|dentro de|que hay en) [la] <archivos_carpeta> [llamada|que se llama] {r:texto}",
            "(para|por) cada {var:nombre} (con extension|acabado en|terminado en|de tipo) [.] {ext:texto} (de|en|dentro de|que hay en) [la] <archivos_carpeta> [llamada|que se llama] {r:texto}",
            "(para|por) cada {var:nombre} (de|en|que hay en) (aqui|esta carpeta|este directorio|la carpeta actual|el directorio actual|la carpeta en la que estoy)",
            "(para|por) cada {var:nombre} . {ext:texto} (de|en|que hay en) (aqui|esta carpeta|este directorio|la carpeta actual|el directorio actual)",
            "(para|por) cada {var:nombre} (con extension|acabado en|terminado en|de tipo) [.] {ext:texto} (de|en|que hay en) (aqui|esta carpeta|este directorio|la carpeta actual|el directorio actual)",
            # «para cada archivo .jpg, …»: sin decir carpeta, los de aquí
            "(para|por) cada {var:nombre} . {ext:texto}",
            "(para|por) cada {var:nombre} (con extension|acabado en|terminado en|de tipo) [.] {ext:texto}",
            "(recorre|recorrer|repasa|repasar) [los] (archivos|ficheros) de [la] <archivos_carpeta> {r:texto}",
        ],
        codigo=_cada_archivo,
        clase="bloque",
        bloque="para",
        importa=(),
        descripcion="Repite algo con cada archivo de una carpeta (o con cada carpeta, si se dice «para cada carpeta»)",
        nota="Cada archivo lleva delante su carpeta («fotos/a.png»), así se puede copiar, mover o leer desde donde se está.",
        ejemplos=[
            ("para cada archivo de la carpeta fotos muestra archivo", "for archivo in _es.archivos_de('fotos'):\n    print(archivo)"),
            ("para cada archivo de aquí muestra archivo", "for archivo in _es.archivos_de():\n    print(archivo)"),
            ("para cada foto .png de la carpeta viaje muestra foto", "for foto in _es.archivos_de('viaje', '.png'):\n    print(foto)"),
            ("para cada archivo .txt muestra archivo", "for archivo in _es.archivos_de(None, '.txt'):\n    print(archivo)"),
            ("para cada carpeta de la carpeta fotos muestra carpeta", "for carpeta in _es.archivos_de('fotos', carpetas=True):\n    print(carpeta)"),
        ],
    ),
    Entrada(
        python="os.chdir(r)",
        formas=[
            "(entra|entrar|metete|meterse|accede|acceder|situate|colocate) (en|a|al) " + _CARPETA + " {r:texto}",
            "(ve|vete|ir|vamos|pasa|pasate|cambia|cambiate|muevete) (a|al) [la] <archivos_carpeta> [llamada|que se llama] {r:texto}",
            "(cambia|cambiar) [de] <archivos_carpeta> (a|por) " + _CARPETA + " {r:texto}",
            "(cambia|cambiar) la <archivos_carpeta> de trabajo (a|por) " + _CARPETA + " {r:texto}",
            "(trabaja|trabajar) en [la] <archivos_carpeta> [llamada|que se llama] {r:texto}",
            # «crea la carpeta prueba y entra»: en la última carpeta nombrada
            "(entra|entrar|metete|meterse|accede|acceder|situate|colocate) [dentro|ahi|alli|alla|ahi dentro|alli dentro]",
            "(ve|vete|ir|vamos|pasa|pasate|muevete) (ahi|alli|alla)",
        ],
        codigo=_entrar,
        clase="sentencia",
        importa=("os",),
        descripcion="Entra en una carpeta: desde ahí se buscan los archivos que no dicen su carpeta",
        nota="«entra en la carpeta de arriba» sube a la carpeta que contiene a la actual.",
        ejemplos=[
            ("entra en la carpeta fotos", "os.chdir('fotos')"),
            ("ve a la carpeta personal", "os.chdir(os.path.expanduser('~'))"),
            ("entra en la carpeta de arriba", "os.chdir('..')"),
            ("crea la carpeta prueba, entra en ella", "os.makedirs('prueba', exist_ok=True)\nos.chdir('prueba')"),
            ("crea la carpeta prueba y entra", "os.makedirs('prueba', exist_ok=True)\nos.chdir('prueba')"),
        ],
    ),
    Entrada(
        python="os.chdir('..')",
        formas=[
            "(sube|subir) (una|un) (carpeta|directorio|nivel)",
            "(sube|subir|vuelve|volver|regresa|regresar) a [la] <archivos_carpeta> (de arriba|padre|superior|de encima)",
            "(sal|salir|salte) de [la|esta] <archivos_carpeta> [actual|en la que estoy]",
        ],
        codigo=_subir,
        clase="sentencia",
        importa=("os",),
        descripcion="Sale de la carpeta actual a la de arriba (la que la contiene)",
        ejemplos=[("sube una carpeta", "os.chdir('..')"), ("sal de la carpeta", "os.chdir('..')")],
    ),
    Entrada(
        python="os.makedirs(r, exist_ok=True)",
        formas=[
            "(crea|crear|haz|hacer) [una|la] [nueva] <archivos_carpeta> [nueva|vacia] [llamada|que se llame|de nombre|con el nombre] {r:texto}",
            "(crea|crear|haz|hacer) [las|unas] [nuevas] (carpetas|directorios) [nuevas|vacias] [llamadas|que se llamen|de nombre|con el nombre] {r:texto}",
            "(crea|crear) [la] <archivos_carpeta> {r:texto} si no (existe|esta)",
            # «crea la carpeta fotos en prueba», «crea la carpeta fotos ahí»
            "(crea|crear|haz|hacer) [una|la|las|unas] [nueva|nuevas] (<archivos_carpeta>|carpetas|directorios) [nueva|vacia|nuevas|vacias] [llamada|que se llame|llamadas] {r:texto} (en|dentro de) [la] [<archivos_carpeta>] {d:texto}",
            "(crea|crear|haz|hacer) [una|la|las|unas] [nueva|nuevas] (<archivos_carpeta>|carpetas|directorios) [nueva|vacia|nuevas|vacias] [llamada|que se llame|llamadas] {r:texto} (ahi|alli|alla|dentro|ahi dentro|alli dentro)",
        ],
        codigo=_crear_carpeta,
        clase="sentencia",
        importa=("os",),
        descripcion="Crea una carpeta (y las de delante si hace falta); si ya existe, no pasa nada",
        ejemplos=[
            ("crea la carpeta fotos", "os.makedirs('fotos', exist_ok=True)"),
            ("haz una carpeta llamada copias", "os.makedirs('copias', exist_ok=True)"),
            ("crea la carpeta fotos/2024", "os.makedirs('fotos/2024', exist_ok=True)"),
            ("crea las carpetas a, b y c", "os.makedirs('a', exist_ok=True)\nos.makedirs('b', exist_ok=True)\nos.makedirs('c', exist_ok=True)"),
            ("crea la carpeta fotos en prueba", "os.makedirs(os.path.join('prueba', 'fotos'), exist_ok=True)"),
        ],
    ),
    Entrada(
        python="os.rmdir(r)",
        formas=[
            "(borra|borrar|elimina|eliminar|suprime|quita) [la] <archivos_carpeta> [vacia] {r:texto}",
            "(borra|borrar|elimina|eliminar|suprime|quita) [las] (carpetas|directorios) [vacias] {r:texto}",
        ],
        codigo=_borrar_carpeta,
        clase="sentencia",
        importa=("os",),
        descripcion="Borra una carpeta vacía (si tiene algo dentro, no la borra y da un error)",
        nota="Primero hay que borrar lo que tenga dentro: así nunca se pierde nada sin querer.",
        ejemplos=[("borra la carpeta fotos", "os.rmdir('fotos')")],
    ),
    # --- Variables de entorno y argumentos -------------------------------------
    Entrada(
        python="os.environ.get(nombre, '')",
        formas=[
            "(variable de entorno|variable del sistema|valor de la variable de entorno|variable de entorno llamada) {n:texto}",
        ],
        codigo=_variable_entorno,
        tipo="str",
        importa=("os",),
        descripcion="El valor de una variable de entorno del sistema (vacío si no existe)",
        ejemplos=[
            ("muestra la variable de entorno HOME", "print(os.environ.get('HOME', ''))"),
            ("idioma vale la variable de entorno LANG", "idioma = os.environ.get('LANG', '')"),
        ],
    ),
    Entrada(
        python="os.environ[nombre] = valor",
        formas=[
            "(pon|cambia|asigna|define|fija) [la] variable de entorno {n:texto} (a|en|con el valor|como|igual a|al valor) {x:valor}",
        ],
        codigo=_poner_variable_entorno,
        clase="sentencia",
        texto_en=("x",),
        importa=("os",),
        descripcion="Da un valor a una variable de entorno (solo para este programa y los que lance)",
        ejemplos=[("pon la variable de entorno MODO a prueba", "os.environ['MODO'] = 'prueba'")],
    ),
    Entrada(
        python="dict(os.environ)",
        formas=["(variables de entorno|todas las variables de entorno|variables del sistema)"],
        codigo="dict(os.environ)",
        tipo="dict",
        importa=("os",),
        descripcion="Todas las variables de entorno, en un diccionario",
        ejemplos=[("entorno vale las variables de entorno", "entorno = dict(os.environ)")],
    ),
    Entrada(
        python="sys.argv[1:]",
        formas=[
            "(argumentos|parametros) (del programa|de la linea de ordenes|de la linea de comandos|que recibe el programa|que ha recibido el programa|que le pasan al programa|que le han pasado al programa)",
        ],
        codigo="sys.argv[1:]",
        tipo="list",
        importa=("sys",),
        descripcion="Lo que se escribió detrás del nombre del programa al lanzarlo, en una lista",
        ejemplos=[("muestra los argumentos del programa", "print(sys.argv[1:])")],
    ),
    Entrada(
        python="sys.argv[1]",
        formas=[
            "(primer|primero|segundo|tercer|tercero|cuarto|quinto) (argumento|parametro) [del programa|de la linea de ordenes|de la linea de comandos]",
            "(argumento|parametro) [numero] {n} (del programa|de la linea de ordenes|de la linea de comandos)",
        ],
        codigo=_argumento,
        tipo="str",
        importa=("sys",),
        descripcion="Uno de los argumentos del programa (el primero es el 1)",
        ejemplos=[
            ("muestra el primer argumento", "print(sys.argv[1])"),
            ("nombre vale el segundo argumento del programa", "nombre = sys.argv[2]"),
            ("muestra el argumento 3 del programa", "print(sys.argv[3])"),
        ],
    ),
    Entrada(
        python="len(sys.argv) - 1",
        formas=[
            "(cuantos argumentos|cuantos parametros|numero de argumentos|cantidad de argumentos) (hay|tiene el programa|ha recibido el programa|recibe el programa|del programa|me han pasado)",
        ],
        codigo="len(sys.argv) - 1",
        tipo="int",
        importa=("sys",),
        descripcion="Cuántos argumentos se le han dado al programa",
        ejemplos=[("muestra cuántos argumentos hay", "print(len(sys.argv) - 1)")],
    ),
    # --- El programa ----------------------------------------------------------
    Entrada(
        python="sys.exit()",
        formas=[
            "(sal|salir|salte|acaba|acabar|finaliza|finalizar|para|parar|deten|detener|interrumpe|aborta|abortar) [de] [el] programa [ya|ahora|aqui]",
            "(sal|salir|salte|acaba|acabar|finaliza|finalizar|para|parar|deten|detener|aborta|abortar) [de] [el] programa con [un] (error|fallo|problema)",
            "(sal|salir|salte|acaba|acabar|finaliza|finalizar|para|parar|deten|detener|aborta|abortar) [de] [el] programa con [el] codigo [de salida] {n}",
        ],
        codigo=_salir,
        clase="sentencia",
        importa=("sys",),
        descripcion="Acaba el programa aquí (con «con error», avisa de que ha ido mal)",
        ejemplos=[
            ("sal del programa", "sys.exit()"),
            ("acaba el programa con error", "sys.exit(1)"),
            ("para el programa con el código 3", "sys.exit(3)"),
        ],
    ),
    # --- El ordenador ---------------------------------------------------------
    Entrada(
        python="platform.system()",
        formas=["[que] sistema operativo [tengo|uso|estoy usando|hay|es]", "nombre del sistema operativo"],
        codigo="platform.system()",
        tipo="str",
        importa=("platform",),
        descripcion="El sistema operativo del ordenador: «Linux», «Windows» o «Darwin» (el de los Mac)",
        ejemplos=[("muestra el sistema operativo", "print(platform.system())")],
    ),
    Entrada(
        python="getpass.getuser()",
        formas=[
            "(usuario|nombre de usuario) (del sistema|del ordenador|de la sesion|conectado)",
            "(quien soy|quien soy yo) [en el ordenador|en el sistema]",
        ],
        codigo="getpass.getuser()",
        tipo="str",
        importa=("getpass",),
        descripcion="El nombre del usuario con el que se ha entrado en el ordenador",
        ejemplos=[("muestra el usuario del sistema", "print(getpass.getuser())")],
    ),
    Entrada(
        python="platform.node()",
        formas=["nombre (del ordenador|del equipo|de la maquina|del pc)"],
        codigo="platform.node()",
        tipo="str",
        importa=("platform",),
        descripcion="El nombre del ordenador (el que tiene en la red)",
        ejemplos=[("muestra el nombre del ordenador", "print(platform.node())")],
    ),
    Entrada(
        python="platform.python_version()",
        formas=["version de python", "que version de python (tengo|hay|uso)"],
        codigo="platform.python_version()",
        tipo="str",
        importa=("platform",),
        descripcion="La versión de Python con la que funciona el programa («3.11.4»)",
        ejemplos=[("muestra la versión de python", "print(platform.python_version())")],
    ),
    Entrada(
        python="os.cpu_count()",
        formas=[
            "(cuantos procesadores|cuantos nucleos) (tiene el ordenador|tiene el equipo|hay)",
            "(numero de procesadores|numero de nucleos) [del ordenador|del equipo]",
        ],
        codigo="os.cpu_count()",
        tipo="int",
        importa=("os",),
        descripcion="Cuántos procesadores (núcleos) tiene el ordenador",
        ejemplos=[("muestra cuántos procesadores tiene el ordenador", "print(os.cpu_count())")],
    ),
    Entrada(
        python="print('\\x1b[2J\\x1b[H', end='')",
        formas=[
            "(limpia|limpiar|borra|borrar|despeja|despejar) [la|el] (terminal|consola)",
            "(limpia|limpiar|borra|borrar|despeja|despejar) la pantalla de la (terminal|consola)",
            "(limpia|limpiar|borra|borrar|despeja|despejar) [toda] la pantalla",
        ],
        codigo=_limpiar_terminal,
        clase="sentencia",
        descripcion="Deja la terminal en blanco (lo de antes se va hacia arriba)",
        nota="Si se está dibujando con la tortuga, «limpia la pantalla» borra el dibujo.",
        ejemplos=[
            ("limpia la pantalla", "print('\\x1b[2J\\x1b[H', end='')"),
            ("limpia la terminal", "print('\\x1b[2J\\x1b[H', end='')"),
        ],
    ),
    # --- JSON -----------------------------------------------------------------
    Entrada(
        python="json.loads(open(r).read())",
        formas=con_comillas([
            "(carga|cargar|lee|leer|datos de|contenido de) " + _ARCHIVO_JSON + " {r:texto} . json",
            "(carga|cargar|lee|leer) [los datos de] [el] json (de|desde) [el] [<archivos_fichero>] {r_ruta}",
        ]),
        codigo=_cargar("json", "expresion"),
        importa=("json", "pathlib"),
        descripcion="Los datos guardados en un archivo JSON (un diccionario, una lista...)",
        ejemplos=[
            ("datos vale carga datos.json", "datos = json.loads(pathlib.Path('datos.json').read_text(encoding='utf-8'))"),
            ("muestra los datos de config.json", "print(json.loads(pathlib.Path('config.json').read_text(encoding='utf-8')))"),
            ("datos vale carga el json de ruta", "datos = json.loads(pathlib.Path(ruta).read_text(encoding='utf-8'))"),
        ],
    ),
    Entrada(
        python="print(json.load(open(r)))",
        formas=con_comillas(["(carga|cargar|lee|leer) " + _ARCHIVO_JSON + " {r:texto} . json"]),
        codigo=_cargar("json", "orden"),
        clase="sentencia",
        importa=("json", "pathlib"),
        descripcion="Lee un archivo JSON y enseña lo que tiene",
        ejemplos=[("carga datos.json", "json.loads(pathlib.Path('datos.json').read_text(encoding='utf-8'))")],
    ),
    Entrada(
        python="d = json.loads(open(r).read())",
        formas=con_comillas([
            "(carga|cargar|lee|leer) " + _ARCHIVO_JSON + " {r:texto} . json (en|como|dentro de) {d:nombre}",
            "(guarda|mete|pon) en {d:nombre} [los datos de] " + _ARCHIVO_JSON + " {r:texto} . json",
        ]),
        codigo=_cargar("json", "variable"),
        clase="sentencia",
        importa=("json", "pathlib"),
        descripcion="Lee un archivo JSON y guarda sus datos en una variable",
        ejemplos=[("carga datos.json en agenda", "agenda = json.loads(pathlib.Path('datos.json').read_text(encoding='utf-8'))")],
    ),
    Entrada(
        python="json.dump(x, open(r, 'w'))",
        formas=con_comillas([
            "(guarda|graba|escribe|exporta|vuelca) {x:valor} en " + _ARCHIVO_JSON + " {r:texto} . json",
            "(guarda|graba|escribe|exporta|vuelca) {x:valor} (en formato json|como json) en [el] [<archivos_fichero>] {r_ruta:texto}",
        ]),
        codigo=_guardar("json"),
        clase="sentencia",
        importa=("json", "pathlib"),
        descripcion="Guarda un valor (un diccionario, una lista...) en un archivo JSON, para leerlo otro día",
        ejemplos=[
            (
                "guarda datos en datos.json",
                "pathlib.Path('datos.json').write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')",
            ),
            (
                "guarda persona en ficha.json",
                "pathlib.Path('ficha.json').write_text(json.dumps(persona, ensure_ascii=False, indent=2), encoding='utf-8')",
            ),
        ],
    ),
    Entrada(
        python="json.dumps(x)",
        formas=["{x} (en formato json|como texto json|convertido a json|pasado a json)", "(texto json de|json de) {x}"],
        codigo="json.dumps({x}, ensure_ascii=False)",
        tipo="str",
        precedencia=POSTFIJO,
        importa=("json",),
        descripcion="Un valor escrito como texto JSON (el formato con el que se guardan y se envían datos)",
        ejemplos=[("muestra persona en formato json", "print(json.dumps(persona, ensure_ascii=False))")],
    ),
    # --- CSV ------------------------------------------------------------------
    Entrada(
        python="list(csv.reader(open(r)))",
        formas=con_comillas([
            "(filas|tabla|datos|celdas|registros|fichas) de " + _ARCHIVO_CSV + " {r:texto} . csv",
            "(filas|tabla|datos) de " + _ARCHIVO_CSV + " {r:texto} . csv (con cabecera|con encabezado|con encabezados|con titulos|por columnas)",
            "(carga|cargar|lee|leer) [la tabla de] " + _ARCHIVO_CSV + " {r:texto} . csv",
        ]),
        codigo=_cargar("csv", "expresion"),
        tipo="list",
        importa=("csv", "io", "pathlib"),
        descripcion="Las filas de un archivo CSV (una tabla): cada fila, una lista de textos",
        nota="«los registros de tabla.csv» o «con cabecera»: cada fila es un diccionario con los nombres de la primera fila.",
        ejemplos=[
            ("muestra las filas de tabla.csv", "print(list(csv.reader(io.StringIO(pathlib.Path('tabla.csv').read_text(encoding='utf-8')))))"),
            ("filas vale carga notas.csv", "filas = list(csv.reader(io.StringIO(pathlib.Path('notas.csv').read_text(encoding='utf-8'))))"),
            ("gente vale los registros de alumnos.csv", "gente = list(csv.DictReader(io.StringIO(pathlib.Path('alumnos.csv').read_text(encoding='utf-8'))))"),
        ],
    ),
    Entrada(
        python="print(list(csv.reader(open(r))))",
        formas=con_comillas(["(carga|cargar|lee|leer) [la tabla de] " + _ARCHIVO_CSV + " {r:texto} . csv"]),
        codigo=_cargar("csv", "orden"),
        clase="sentencia",
        importa=("csv", "io", "pathlib"),
        descripcion="Lee un archivo CSV y enseña sus filas",
        ejemplos=[("lee tabla.csv", "list(csv.reader(io.StringIO(pathlib.Path('tabla.csv').read_text(encoding='utf-8'))))")],
    ),
    Entrada(
        python="t = list(csv.reader(open(r)))",
        formas=con_comillas(["(carga|cargar|lee|leer) [la tabla de] " + _ARCHIVO_CSV + " {r:texto} . csv (en|como|dentro de) {d:nombre}"]),
        codigo=_cargar("csv", "variable"),
        clase="sentencia",
        importa=("csv", "io", "pathlib"),
        descripcion="Lee un archivo CSV y guarda sus filas en una variable",
        ejemplos=[("carga tabla.csv en filas", "filas = list(csv.reader(io.StringIO(pathlib.Path('tabla.csv').read_text(encoding='utf-8'))))")],
    ),
    Entrada(
        python="for fila in csv.reader(open(r))",
        formas=con_comillas([
            "(para|por) cada {var:nombre} (de|en|dentro de) " + _ARCHIVO_CSV + " {r:texto} . csv",
            "(para|por) cada {var:nombre} (de|en|dentro de) " + _ARCHIVO_CSV + " {r:texto} . csv (con cabecera|con encabezado|con encabezados|con titulos|por columnas)",
        ]),
        codigo=_cada_fila,
        clase="bloque",
        bloque="para",
        importa=("csv", "io", "pathlib"),
        descripcion="Repite algo con cada fila de un archivo CSV (cada fila, una lista de textos)",
        ejemplos=[
            (
                "para cada fila de tabla.csv muestra fila",
                "for fila in csv.reader(io.StringIO(pathlib.Path('tabla.csv').read_text(encoding='utf-8'))):\n    print(fila)",
            )
        ],
    ),
    Entrada(
        python="csv.writer(open(r, 'w')).writerows(filas)",
        formas=con_comillas([
            "(guarda|graba|escribe|exporta|vuelca) {x:valor} en " + _ARCHIVO_CSV + " {r:texto} . csv",
            "(guarda|graba|escribe|exporta) {x:valor} (en formato csv|como csv|como tabla) en [el] [<archivos_fichero>] {r_ruta:texto}",
        ]),
        codigo=_guardar("csv"),
        clase="sentencia",
        descripcion="Guarda una tabla (una lista de filas, o de diccionarios) en un archivo CSV",
        ejemplos=[("guarda palabras en tabla.csv", "_es.archivos_guardar_csv('tabla.csv', palabras)")],
    ),
]
