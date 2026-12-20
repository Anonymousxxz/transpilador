"""Reglas de la categoría «Ejecutar programas».

Cómo se ejecuta cada tipo de archivo:

- Lenguajes interpretados: el intérprete y el archivo (``python3 hola.py``).
- TypeScript: ``npx tsx app.ts``. tsx ejecuta TypeScript directamente, sin
  compilar ni configurar nada, y funciona con cualquier versión de Node;
  ``npx`` lo descarga la primera vez si no lo tienes.
- C, C++ y Rust: primero se compila y después se ejecuta el programa
  (``gcc hola.c -o hola && ./hola``). En macOS y Termux se usa clang.
- Un programa de la carpeta actual: ``./programa``. Hace falta el ``./``
  porque bash solo busca programas en las carpetas del PATH.

``ejecutar .py`` (solo la extensión) usa el único archivo .py de la carpeta.

«Abrir» un archivo o una web usa la aplicación predeterminada del sistema:
``xdg-open`` en Linux, ``open`` en macOS y ``termux-open`` en Termux.
"""

from __future__ import annotations

import difflib
import os
import re
import shutil
from typing import Any, Dict, List, Tuple
from urllib.parse import quote

from ..citar import citar_bash, citar_lista, citar_ruta
from ..contexto import Contexto
from ..motor import Arg, ErrorTraduccion, Regla, definir_macros
from ..normalizar import normalizar

CATEGORIA = "ejecutar"
TITULO = "Ejecutar programas"
DESCRIPCION = "Ejecutar scripts de Python, de la terminal y de otros lenguajes, y abrir archivos."

definir_macros(
    {
        "ejecutar_que": ["archivo", "fichero", "script", "programa", "codigo", "binario", "ejecutable"],
        "ejecutar_consola": ["interprete", "consola", "repl", "shell", "terminal", "modo interactivo"],
        "ejecutar_explorador": [
            "explorador", "explorador de archivos", "gestor de archivos", "administrador de archivos",
            "navegador de archivos", "finder",
        ],
        "ejecutar_web": ["web", "pagina", "pagina web", "sitio", "sitio web", "url", "direccion", "enlace", "link"],
        # Como <ejecutar> y <abrir>, más la primera persona ("cómo ejecuto hola.py").
        "ejecutar_verbo": [
            "ejecutar", "ejecuta", "ejecute", "ejecutame", "ejecuto", "correr", "corre", "corra", "corro",
            "lanzar", "lanza", "lanzo", "arrancar", "arranca", "arranco", "iniciar", "inicia",
        ],
        "ejecutar_abrir": ["abrir", "abre", "abra", "abreme", "abro"],
        "ejecutar_compilar": ["compilar", "compila", "compile", "compilame", "compilo"],
        "ejecutar_buscar": [
            "buscar", "busca", "busque", "buscame", "busco", "googlear", "googlea", "googleo",
        ],
    }
)

# Programa que ejecuta cada tipo de archivo.
INTERPRETES = {
    # Programas escritos en español (Python telegráfico): los ejecuta este mismo
    # transpilador (la consola define «transpilador» aunque no esté instalado).
    ".es": "transpilador",
    ".py": "python3",
    ".sh": "bash",
    ".bash": "bash",
    ".zsh": "zsh",
    ".fish": "fish",
    ".js": "node",
    ".mjs": "node",
    ".cjs": "node",
    ".ts": "npx tsx",
    ".rb": "ruby",
    ".pl": "perl",
    ".php": "php",
    ".lua": "lua",
    ".go": "go run",
    ".java": "java",  # Java 11+ ejecuta un .java sin compilarlo antes
    ".r": "Rscript",
    ".jl": "julia",
    ".swift": "swift",
    ".dart": "dart run",
    ".exs": "elixir",
    ".hs": "runghc",
    ".ps1": "pwsh",
}

# Compiladores: (Linux, macOS/Termux). En macOS y Termux el de serie es clang.
COMPILADORES = {
    ".c": ("gcc", "clang"),
    ".cpp": ("g++", "clang++"),
    ".cc": ("g++", "clang++"),
    ".cxx": ("g++", "clang++"),
    ".rs": ("rustc", "rustc"),
}

# Lenguajes que se compilan pero que también se pueden ejecutar directamente.
SOLO_COMPILAR = {".java": "javac", ".go": "go build", ".ts": "npx tsc"}

# Consolas interactivas de cada lenguaje (para probar código línea a línea).
CONSOLAS = {
    "python": "python3",
    "python3": "python3",
    "py": "python3",
    "ipython": "ipython",
    "node": "node",
    "nodejs": "node",
    "javascript": "node",
    "js": "node",
    "ruby": "irb",
    "irb": "irb",
    "php": "php -a",
    "lua": "lua",
    "r": "R",
    "julia": "julia",
    "sqlite": "sqlite3",
    "sqlite3": "sqlite3",
    "bash": "bash",
}

# Nombres de programa que la gente dice y que en la terminal se escriben distinto.
PROGRAMAS = {
    "python": "python3",
    "py": "python3",
    "nodejs": "node",
    "javascript": "node",
    "typescript": "npx tsx",
    "vscode": "code",
}

# Abrir con la aplicación predeterminada según el sistema.
ABRIDORES = {"mac": "open", "termux": "termux-open"}

# Dominios de internet que se reconocen sin http:// ("abrir google.com").
# Faltan a propósito los que parecen extensiones de archivo (.py, .sh, .md...).
DOMINIOS = frozenset(
    """com org net edu gov mil int io dev info biz es mx ar co cl pe ve ec uy bo cr gt hn ni pa sv cu pr
    do eu uk us ca de fr it pt br me tv xyz online site tech store blog news wiki cat gal eus""".split()
)

# Primeras palabras de comandos que borran, sobrescriben o paran cosas.
DESTRUCTIVOS = frozenset(
    "rm rmdir dd shred kill pkill killall shutdown reboot poweroff halt truncate mv chmod chown".split()
)

# Palabras que no son nombres de archivo ("ejecutar el script" sin decir cuál).
NO_SON_ARCHIVOS = frozenset(
    "archivo archivos fichero ficheros script scripts programa programas codigo binario ejecutable "
    "aplicacion app todo todos esto eso algo".split()
)
NO_SON_DESTINOS = NO_SON_ARCHIVOS | frozenset("web pagina sitio url enlace link direccion".split())

# "abrir el navegador" abre el navegador en esta página.
NAVEGADORES = frozenset(["navegador", "internet"])
PAGINA_DE_INICIO = "https://www.google.com"

_RE_SOLO_EXTENSION = re.compile(r"\.[A-Za-z0-9+]+")
_RE_ESQUEMA = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://")
_RE_LOCAL = re.compile(r"^(?:localhost|\d{1,3}(?:\.\d{1,3}){3})(?::\d+)?(?:/\S*)?$", re.IGNORECASE)
_RE_DOMINIO = re.compile(r"^(?:[A-Za-z0-9-]+\.)+([A-Za-z]{2,})(?::\d+)?(?:[/?#]\S*)?$")
_RE_URL_SEGURA = re.compile(r"[\w\-./:@%+=,~#]+")


# ---------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------


def _buscar_por_extension(extension: str, ctx: Contexto) -> Arg:
    """Para "ejecutar .py": busca el único archivo con esa extensión."""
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
            "Hay varios archivos %s: %s. Dime cuál, por ejemplo: ejecutar %s"
            % (extension, ", ".join(candidatos), candidatos[0])
        )
    return Arg(candidatos[0])


def _resolver(archivo: Any, ctx: Contexto) -> Any:
    """Cambia ".py" (solo la extensión) por el único archivo .py de la carpeta."""
    if _RE_SOLO_EXTENSION.fullmatch(str(archivo)):
        return _buscar_por_extension(str(archivo), ctx)
    return archivo


def _existe(nombre: str, ctx: Contexto) -> bool:
    return os.path.exists(os.path.join(ctx.cwd, os.path.expanduser(nombre)))


def _extension(nombre: str) -> str:
    return os.path.splitext(nombre)[1].lower()


def _falta_el_nombre(destino: Any, ctx: Contexto, palabras: frozenset, ejemplo: str) -> None:
    """Error claro para "ejecutar el script" o "abrir el archivo": falta decir cuál."""
    nombre = str(destino)
    if getattr(destino, "citado", False) or _existe(nombre, ctx):
        return
    if normalizar(nombre) in palabras:
        raise ErrorTraduccion("Dime cuál, por ejemplo: %s" % ejemplo)


def _parecidos(nombre: str, ctx: Contexto) -> List[str]:
    """Archivos de aquí con un nombre parecido: «hola» → hola.py, «Hola.py» → hola.py."""
    try:
        entradas = os.listdir(ctx.cwd)
    except OSError:
        return []
    clave = normalizar(nombre)
    iguales = sorted(e for e in entradas if clave in (normalizar(e), normalizar(os.path.splitext(e)[0])))
    return iguales[:3] or difflib.get_close_matches(nombre, entradas, n=3, cutoff=0.75)


def _comprobar_que_existe(nombre: str, ctx: Contexto) -> None:
    """Si se puede mirar la carpeta y el archivo no está, se avisa (el comando fallaría)."""
    if not os.path.isdir(ctx.cwd) or _existe(nombre, ctx) or any(c in nombre for c in "$*?[{"):
        return
    que = "archivo" if _extension(nombre) or "/" in nombre else "archivo ni programa instalado"
    mensaje = "No hay ningún %s llamado «%s» aquí." % (que, nombre)
    parecidos = _parecidos(nombre, ctx) if "/" not in nombre else []
    if parecidos:
        mensaje += " ¿Quisiste decir %s?" % " o ".join(parecidos)
    else:
        mensaje += " Escribe «ver archivos» para ver lo que hay."
    raise ErrorTraduccion(mensaje)


def _compilar_partes(archivo: Any, ctx: Contexto) -> Tuple[str, str]:
    """``("gcc hola.c -o hola", "./hola")``: cómo compilar y cómo ejecutar el resultado."""
    nombre = str(archivo)
    base = os.path.splitext(nombre)[0]
    linux, otros = COMPILADORES[_extension(nombre)]
    compilador = otros if ctx.sistema in ("mac", "termux") else linux
    ejecutable = base if "/" in base else "./" + base
    return "%s %s -o %s" % (compilador, citar_ruta(archivo), citar_ruta(base)), citar_bash(ejecutable)


def _partes(archivo: Any, ctx: Contexto) -> Tuple[str, str]:
    """Devuelve ``(preparación, ejecución)``. La preparación es la compilación, si hace falta."""
    _falta_el_nombre(archivo, ctx, NO_SON_ARCHIVOS, "ejecutar hola.py (o ejecutar .py si solo hay uno)")
    archivo = _resolver(archivo, ctx)
    nombre = str(archivo)
    extension = _extension(nombre)
    if not extension and "/" not in nombre and not _existe(nombre, ctx) and shutil.which(nombre):
        return "", citar_bash(archivo)  # un programa instalado: "ejecutar htop" → htop
    _comprobar_que_existe(nombre, ctx)
    if os.path.isdir(os.path.join(ctx.cwd, os.path.expanduser(nombre))):
        raise ErrorTraduccion(
            "«%s» es una carpeta, no un programa. Para entrar en ella: entrar en %s" % (nombre, nombre)
        )
    if extension in COMPILADORES:
        return _compilar_partes(archivo, ctx)
    if extension in INTERPRETES:
        return "", "%s %s" % (INTERPRETES[extension], citar_ruta(archivo))
    if extension == ".jar":
        return "", "java -jar " + citar_ruta(archivo)
    if "/" in nombre:
        return "", citar_bash(archivo)
    return "", "./" + citar_bash(archivo)


def _unir(preparacion: str, ejecucion: str) -> str:
    return "%s && %s" % (preparacion, ejecucion) if preparacion else ejecucion


def _abridor(ctx: Contexto) -> str:
    return ABRIDORES.get(ctx.sistema, "xdg-open")


def _parece_url(texto: str) -> bool:
    if _RE_ESQUEMA.match(texto) or texto.lower().startswith("www.") or _RE_LOCAL.match(texto):
        return True
    m = _RE_DOMINIO.match(texto)
    return bool(m and m.group(1).lower() in DOMINIOS)


def _url(texto: str) -> str:
    """Añade http(s):// si falta: ``google.com`` → ``https://google.com``."""
    if _RE_ESQUEMA.match(texto):
        return texto
    if _RE_LOCAL.match(texto):
        return "http://" + texto
    return "https://" + texto


def _citar_url(url: str) -> str:
    """Las URL con ? & * se ponen entre comillas para que bash no las toque."""
    if _RE_URL_SEGURA.fullmatch(url):
        return url
    return "'%s'" % url.replace("'", "%27")


def _abrir_url(texto: str, ctx: Contexto) -> str:
    return "%s %s" % (_abridor(ctx), _citar_url(_url(texto)))


def _codificar_busqueda(texto: str) -> str:
    """Texto para poner en una URL de búsqueda, legible: «cómo hacer» → «cómo+hacer»."""
    return "".join(
        "+" if c == " " else c if c.isalnum() or c in "-_.~" else quote(c, safe="") for c in texto.strip()
    )


# ---------------------------------------------------------------------------
# Funciones de las reglas
# ---------------------------------------------------------------------------


def _ejecutar(v: Dict[str, Any], ctx: Contexto) -> str:
    return _unir(*_partes(v["archivo"], ctx))


def _ejecutar_con_argumentos(v: Dict[str, Any], ctx: Contexto) -> str:
    preparacion, ejecucion = _partes(v["archivo"], ctx)
    return _unir(preparacion, "%s %s" % (ejecucion, citar_lista(v["argumentos"])))


def _ejecutar_en_segundo_plano(v: Dict[str, Any], ctx: Contexto) -> str:
    preparacion, ejecucion = _partes(v["archivo"], ctx)
    return _unir(preparacion, "nohup %s &" % ejecucion)


def _ejecutar_como_administrador(v: Dict[str, Any], ctx: Contexto) -> str:
    if ctx.sistema == "termux":
        raise ErrorTraduccion(
            "En Termux no se pueden usar permisos de administrador, salvo que el móvil esté rooteado."
        )
    preparacion, ejecucion = _partes(v["archivo"], ctx)
    return _unir(preparacion, ctx.sudo + ejecucion)


def _compilar(v: Dict[str, Any], ctx: Contexto) -> str:
    _falta_el_nombre(v["archivo"], ctx, NO_SON_ARCHIVOS, "compilar hola.c")
    archivo = _resolver(v["archivo"], ctx)
    extension = _extension(str(archivo))
    if extension in COMPILADORES:
        return _compilar_partes(archivo, ctx)[0]
    if extension in SOLO_COMPILAR:
        return "%s %s" % (SOLO_COMPILAR[extension], citar_ruta(archivo))
    raise ErrorTraduccion(
        "No sé compilar archivos %s. Sé compilar .c, .cpp, .rs, .java, .go y .ts "
        "(los .py y .sh no se compilan: di «ejecutar»)." % (extension or "sin extensión")
    )


def _abrir_con(v: Dict[str, Any], ctx: Contexto) -> str:
    _falta_el_nombre(v["archivo"], ctx, NO_SON_DESTINOS, "abrir foto.png con gimp")
    archivo = _resolver(v["archivo"], ctx)
    programa = v["programa"]
    clave = normalizar(str(programa))
    if clave in ("navegador", "navegador web", "predeterminado", "aplicacion predeterminada"):
        orden = _abridor(ctx)
    else:
        orden = PROGRAMAS.get(clave) or citar_bash(programa)
    return "%s %s" % (orden, citar_ruta(archivo))


def _solo_extension(destino: Any, ctx: Contexto) -> bool:
    """True para ".pdf" (solo la extensión) si no hay un archivo que se llame así."""
    return bool(_RE_SOLO_EXTENSION.fullmatch(str(destino))) and not _existe(str(destino), ctx)


def _abrir(v: Dict[str, Any], ctx: Contexto) -> str:
    if not any(clave in v for clave in ("archivo", "web", "navegar")):
        return "%s %s" % (_abridor(ctx), PAGINA_DE_INICIO)  # "abrir el navegador web"
    if "web" in v or "navegar" in v:
        destino = v.get("web", v.get("navegar"))
        if "navegar" in v and _solo_extension(destino, ctx):
            destino = _resolver(destino, ctx)  # "abrir .html en el navegador"
        texto = str(destino)
        if "navegar" in v and (_existe(texto, ctx) or (_extension(texto) and not _parece_url(texto))):
            return "%s %s" % (_abridor(ctx), citar_ruta(destino))  # "abrir index.html en el navegador"
        if "." not in texto and ":" not in texto:
            raise ErrorTraduccion("Escribe la dirección completa, por ejemplo: abrir la web %s.com" % texto)
        return _abrir_url(texto, ctx)
    destino = v["archivo"]
    citado = getattr(destino, "citado", False)
    if not citado and normalizar(str(destino)) in NAVEGADORES and not _existe(str(destino), ctx):
        return "%s %s" % (_abridor(ctx), PAGINA_DE_INICIO)  # "abrir el navegador"
    _falta_el_nombre(destino, ctx, NO_SON_DESTINOS, "abrir foto.png o abrir google.com")
    if _solo_extension(destino, ctx):
        destino = _resolver(destino, ctx)  # "abrir .pdf": el único PDF de la carpeta
    texto = str(destino)
    if _existe(texto, ctx):
        return "%s %s" % (_abridor(ctx), citar_ruta(destino))
    if _parece_url(texto):
        return _abrir_url(texto, ctx)
    if not _extension(texto) and "/" not in texto and shutil.which(texto):
        return citar_bash(destino)  # un programa instalado: "abrir htop" → htop
    _comprobar_que_existe(texto, ctx)
    return "%s %s" % (_abridor(ctx), citar_ruta(destino))


def _abrir_explorador(v: Dict[str, Any], ctx: Contexto) -> str:
    if ctx.sistema == "termux":
        raise ErrorTraduccion(
            "Termux no tiene explorador de archivos. Usa «ver archivos» o la app Archivos del móvil."
        )
    return "%s %s" % (_abridor(ctx), citar_ruta(v["ruta"]) if "ruta" in v else ".")


def _consola(v: Dict[str, Any], ctx: Contexto) -> str:
    if "lenguaje" not in v:
        return "python3"
    clave = normalizar(str(v["lenguaje"]))
    if clave in CONSOLAS:
        return CONSOLAS[clave]
    raise ErrorTraduccion(
        "No conozco la consola de «%s». Conozco las de Python, JavaScript, Ruby, PHP, Lua, R, Julia y SQLite."
        % v["lenguaje"]
    )


def _buscar_en_internet(v: Dict[str, Any], ctx: Contexto) -> str:
    url = "https://www.google.com/search?q=" + _codificar_busqueda(str(v["consulta"]))
    return "%s %s" % (_abridor(ctx), _citar_url(url))


def _comando(v: Dict[str, Any], ctx: Contexto) -> str:
    return str(v["comando"])


def _comando_peligroso(v: Dict[str, Any], ctx: Contexto) -> bool:
    palabras = str(v["comando"]).split()
    while palabras and palabras[0] in ("sudo", "doas", "command", "nohup"):
        palabras.pop(0)
    return bool(palabras) and (palabras[0] in DESTRUCTIVOS or palabras[0].startswith("mkfs"))


# ---------------------------------------------------------------------------
# Reglas
# ---------------------------------------------------------------------------

REGLAS: List[Regla] = [
    Regla(
        id="ejecutar.archivo",
        patrones=[
            "<ejecutar_verbo> [<ejecutar_que>] {archivo}",
            "<ejecutar_compilar> y <ejecutar_verbo> [<ejecutar_que>] {archivo}",
        ],
        comando=_ejecutar,
        descripcion="Ejecuta un script con el programa adecuado según su extensión",
        ejemplos=[
            ("ejecutar hola.py", "python3 hola.py"),
            ("ejecuta juego.es", "transpilador juego.es"),
            ("ejecuta el script instalar.sh", "bash instalar.sh"),
            ("corre servidor.js", "node servidor.js"),
            ("ejecutar juego.c", "gcc juego.c -o juego && ./juego"),
            ("ejecuta Hola.java", "java Hola.java"),
            ("ejecuta el programa configurar", "./configurar"),
        ],
    ),
    Regla(
        id="ejecutar.con_argumentos",
        patrones=[
            "<ejecutar_verbo> [<ejecutar_que>] {archivo} con "
            "(argumentos|argumento|parametros|parametro|opciones|datos) {argumentos...}",
            "<ejecutar_verbo> [<ejecutar_que>] {archivo} (pasandole|pasando|dandole) "
            "[argumentos|parametros] {argumentos...}",
        ],
        comando=_ejecutar_con_argumentos,
        descripcion="Ejecuta un script pasándole datos (argumentos) que el programa recibe al empezar",
        ejemplos=[
            ("ejecutar saludo.py con los argumentos Ana 25", "python3 saludo.py Ana 25"),
            ("ejecuta copia.sh pasándole fotos copia", "bash copia.sh fotos copia"),
        ],
    ),
    Regla(
        id="ejecutar.segundo_plano",
        patrones=[
            "<ejecutar_verbo> [<ejecutar_que>] {archivo} en (segundo plano|background|fondo)",
            "<ejecutar_verbo> en (segundo plano|background) [<ejecutar_que>] {archivo}",
            "<ejecutar_verbo> [<ejecutar_que>] {archivo} sin bloquear [terminal|consola]",
        ],
        comando=_ejecutar_en_segundo_plano,
        descripcion="Deja un script funcionando aunque cierres la terminal (lo que escriba va a un archivo)",
        ejemplos=[
            ("ejecutar servidor.py en segundo plano", "nohup python3 servidor.py &"),
            ("lanza bot.js en segundo plano", "nohup node bot.js &"),
        ],
    ),
    Regla(
        id="ejecutar.como_administrador",
        patrones=[
            "<ejecutar_verbo> [<ejecutar_que>] {archivo} (como|con permisos de) "
            "(administrador|admin|root|superusuario)",
            "<ejecutar_verbo> [<ejecutar_que>] {archivo} con sudo",
            "<ejecutar_verbo> como (administrador|admin|root|superusuario) [<ejecutar_que>] {archivo}",
        ],
        comando=_ejecutar_como_administrador,
        descripcion="Ejecuta un script con permisos de administrador (puede pedirte tu contraseña)",
        ejemplos=[
            ("ejecutar instalar.sh como administrador", "sudo bash instalar.sh"),
            ("ejecuta configurar.py con sudo", "sudo python3 configurar.py"),
        ],
    ),
    Regla(
        id="ejecutar.compilar",
        patrones=["<ejecutar_compilar> [<ejecutar_que>] {archivo}"],
        comando=_compilar,
        descripcion="Convierte código C, C++, Rust, Java, Go o TypeScript en un programa que puedes ejecutar",
        ejemplos=[
            ("compilar hola.c", "gcc hola.c -o hola"),
            ("compila juego.cpp", "g++ juego.cpp -o juego"),
            ("compilar Main.java", "javac Main.java"),
        ],
    ),
    Regla(
        id="ejecutar.consola",
        patrones=[
            "(<ejecutar_abrir>|<ejecutar_verbo>|usar|usa) [<ejecutar_consola>] [de] (python|python3)",
            "(<ejecutar_abrir>|<ejecutar_verbo>|usar|usa) <ejecutar_consola> de {lenguaje}",
            "(<ejecutar_abrir>|<ejecutar_verbo>) {lenguaje} (en modo interactivo|interactivo)",
        ],
        comando=_consola,
        descripcion="Abre la consola de un lenguaje para probar código línea a línea (sal con Ctrl+D)",
        ejemplos=[
            ("abrir python", "python3"),
            ("abre la consola de node", "node"),
            ("abrir el intérprete de ruby", "irb"),
        ],
    ),
    Regla(
        id="ejecutar.abrir",
        patrones=[
            "<ejecutar_abrir> [<archivo>] {archivo}",
            "(<ejecutar_abrir>|<entrar> a|<entrar> en|navegar a|navega a|navegar por) <ejecutar_web> [de] {web}",
            "<ejecutar_abrir> {navegar} en (navegador|navegador web)",
            "<ejecutar_abrir> (navegador web|navegador de internet)",
        ],
        comando=_abrir,
        descripcion="Abre un archivo o una web con su aplicación predeterminada",
        ejemplos=[
            ("abrir foto.png", "xdg-open foto.png"),
            ("abrir google.com", "xdg-open https://google.com"),
            ("abre la web wikipedia.org", "xdg-open https://wikipedia.org"),
        ],
    ),
    Regla(
        id="ejecutar.abrir_con",
        patrones=[
            "<ejecutar_abrir> [<archivo>] {archivo} con [programa|aplicacion|app] {programa}",
            "<ejecutar_verbo> [<ejecutar_que>] {archivo} con [programa|aplicacion|app] {programa}",
        ],
        comando=_abrir_con,
        descripcion="Abre un archivo con el programa que tú digas",
        ejemplos=[
            ("abrir foto.png con gimp", "gimp foto.png"),
            ("ejecutar hola.py con python", "python3 hola.py"),
            ("abre index.html con el navegador", "xdg-open index.html"),
        ],
    ),
    Regla(
        id="ejecutar.explorador",
        patrones=[
            "<ejecutar_abrir> <ejecutar_explorador> [<aqui>]",
            "<ejecutar_abrir> (<aqui>|<carpeta>|<carpeta> actual) en <ejecutar_explorador>",
            "<ejecutar_abrir> [<carpeta>] {ruta} en <ejecutar_explorador>",
            "<ejecutar_abrir> <ejecutar_explorador> (en|de) [<carpeta>] {ruta}",
        ],
        comando=_abrir_explorador,
        descripcion="Abre esta carpeta, u otra que digas, en el explorador de archivos",
        ejemplos=[
            ("abrir el explorador de archivos aquí", "xdg-open ."),
            ("abre la carpeta Descargas en el explorador", "xdg-open Descargas"),
        ],
    ),
    Regla(
        id="ejecutar.buscar_en_internet",
        patrones=[
            "<ejecutar_buscar> {consulta*} en (google|internet|web|navegador)",
            "<ejecutar_buscar> en (google|internet) {consulta*}",
        ],
        comando=_buscar_en_internet,
        descripcion="Abre el navegador con una búsqueda de Google",
        ejemplos=[
            (
                "buscar cómo instalar python en google",
                "xdg-open 'https://www.google.com/search?q=cómo+instalar+python'",
            ),
            (
                "busca en internet recetas de tortilla",
                "xdg-open 'https://www.google.com/search?q=recetas+de+tortilla'",
            ),
        ],
    ),
    Regla(
        id="ejecutar.comando",
        patrones=["<ejecutar_verbo> (comando|orden|instruccion) {comando*}"],
        comando=_comando,
        descripcion="Ejecuta tal cual una orden escrita en el idioma de la terminal",
        en_ayuda=False,  # la ayuda solo enseña español
        ejemplos=[
            ("ejecutar el comando ls -la", "ls -la"),
            ("ejecuta la orden echo hola", "echo hola"),
        ],
        peligroso=_comando_peligroso,
        aviso="Ese comando puede borrar, sobrescribir o parar cosas: {comando}",
    ),
]
