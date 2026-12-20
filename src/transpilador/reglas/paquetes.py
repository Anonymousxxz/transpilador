"""Reglas de la categoría «Instalar programas».

Cada sistema tiene su gestor de paquetes: ``apt`` (Ubuntu, Debian, Mint),
``dnf``/``yum`` (Fedora, Red Hat), ``pacman`` (Arch), ``zypper`` (openSUSE),
``apk`` (Alpine), ``xbps-install`` (Void), ``pkg`` (Termux), ``brew``
(macOS)... Las reglas generan la orden del gestor detectado en ``ctx.gestor``.

Las librerías de Python se instalan con ``python3 -m pip`` (así se usa el pip
del mismo Python que ejecuta tus scripts) y, mejor, dentro de un entorno
virtual (``python3 -m venv .venv``).
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from ..citar import citar_bash, citar_lista, citar_ruta
from ..contexto import Contexto
from ..motor import MACROS, ErrorTraduccion, Regla, definir_macros
from ..normalizar import normalizar

CATEGORIA = "paquetes"
TITULO = "Instalar programas"
DESCRIPCION = "Instalar, quitar, buscar y actualizar programas y paquetes de Python."


def _mas(macro: str, *formas: str) -> List[str]:
    """Una macro del motor más formas en primera persona ("cómo busco un paquete")."""
    return list(MACROS[macro]) + list(formas)


definir_macros(
    {
        "paquetes_programa": [
            "programa", "programas", "paquete", "paquetes", "aplicacion", "aplicaciones", "app", "apps",
        ],
        "paquetes_libreria": [
            "libreria", "librerias", "biblioteca", "bibliotecas", "modulo", "modulos",
            "libreria de python", "librerias de python", "biblioteca de python", "bibliotecas de python",
            "modulo de python", "modulos de python", "paquete de python", "paquetes de python",
            "dependencia de python", "dependencias de python",
        ],
        "paquetes_entorno": ["entorno virtual", "entornos virtuales", "venv", "virtualenv", "entorno de python"],
        "paquetes_dependencias": ["dependencias", "requisitos", "requerimientos", "requirements"],
        "paquetes_guardar": ["guardar", "guarda", "guarde", "apuntar", "apunta", "exportar", "exporta"],
        # Como <instalar>, <desinstalar> y <actualizar>, más la primera persona
        # ("cómo instalo git" llega aquí como "instalo git").
        "paquetes_instalar": ["instalar", "instala", "instale", "instalame", "instalo"],
        "paquetes_desinstalar": ["desinstalar", "desinstala", "desinstale", "desinstalo"],
        "paquetes_actualizar": ["actualizar", "actualiza", "actualice", "actualizame", "actualizo"],
        "paquetes_crear": _mas("crear", "creo", "hago", "genero"),
        "paquetes_borrar": _mas("borrar", "borro", "elimino", "quito"),
        "paquetes_buscar": _mas("buscar", "busco", "encuentro"),
        "paquetes_comprobar": _mas("comprobar", "compruebo", "miro"),
        "paquetes_activar": ["activar", "activa", "active", "activame", "activo", "usar", "usa", "uso"],
    }
)

PIP = "python3 -m pip"

# Órdenes de cada gestor. {sudo} se cambia por "sudo " (o nada si ya eres
# root) y {p} por los paquetes. Si falta una acción, se avisa al usuario.
GESTORES: Dict[str, Dict[str, str]] = {
    "apt": {
        "instalar": "{sudo}apt install {p}",
        "desinstalar": "{sudo}apt remove {p}",
        "buscar": "apt search {p}",
        "actualizar_listas": "{sudo}apt update",
        "actualizar_todo": "{sudo}apt update && {sudo}apt upgrade",
        "actualizar_paquete": "{sudo}apt install --only-upgrade {p}",
        "listar": "apt list --installed",
        "info": "apt show {p}",
        "limpiar": "{sudo}apt autoremove",
    },
    "dnf": {
        "instalar": "{sudo}dnf install {p}",
        "desinstalar": "{sudo}dnf remove {p}",
        "buscar": "dnf search {p}",
        "actualizar_listas": "{sudo}dnf makecache",
        "actualizar_todo": "{sudo}dnf upgrade",
        "actualizar_paquete": "{sudo}dnf upgrade {p}",
        "listar": "dnf list --installed",
        "info": "dnf info {p}",
        "limpiar": "{sudo}dnf autoremove",
    },
    "yum": {
        "instalar": "{sudo}yum install {p}",
        "desinstalar": "{sudo}yum remove {p}",
        "buscar": "yum search {p}",
        "actualizar_listas": "{sudo}yum makecache",
        "actualizar_todo": "{sudo}yum update",
        "actualizar_paquete": "{sudo}yum update {p}",
        "listar": "yum list installed",
        "info": "yum info {p}",
        "limpiar": "{sudo}yum autoremove",
    },
    # En Arch no se recomienda actualizar solo la lista (-Sy): siempre -Syu.
    "pacman": {
        "instalar": "{sudo}pacman -S {p}",
        "desinstalar": "{sudo}pacman -R {p}",
        "buscar": "pacman -Ss {p}",
        "actualizar_listas": "{sudo}pacman -Syu",
        "actualizar_todo": "{sudo}pacman -Syu",
        "actualizar_paquete": "{sudo}pacman -S {p}",
        "listar": "pacman -Q",
        "info": "pacman -Si {p}",
        "limpiar": "{sudo}pacman -Rns $(pacman -Qdtq)",
    },
    "zypper": {
        "instalar": "{sudo}zypper install {p}",
        "desinstalar": "{sudo}zypper remove {p}",
        "buscar": "zypper search {p}",
        "actualizar_listas": "{sudo}zypper refresh",
        "actualizar_todo": "{sudo}zypper update",
        "actualizar_paquete": "{sudo}zypper update {p}",
        "listar": "zypper search --installed-only",
        "info": "zypper info {p}",
    },
    "apk": {
        "instalar": "{sudo}apk add {p}",
        "desinstalar": "{sudo}apk del {p}",
        "buscar": "apk search {p}",
        "actualizar_listas": "{sudo}apk update",
        "actualizar_todo": "{sudo}apk update && {sudo}apk upgrade",
        "actualizar_paquete": "{sudo}apk add --upgrade {p}",
        "listar": "apk list --installed",
        "info": "apk info {p}",
    },
    "xbps-install": {
        "instalar": "{sudo}xbps-install -S {p}",
        "desinstalar": "{sudo}xbps-remove {p}",
        "buscar": "xbps-query -Rs {p}",
        "actualizar_listas": "{sudo}xbps-install -S",
        "actualizar_todo": "{sudo}xbps-install -Su",
        "actualizar_paquete": "{sudo}xbps-install -Su {p}",
        "listar": "xbps-query -l",
        "info": "xbps-query -RS {p}",
        "limpiar": "{sudo}xbps-remove -o",
    },
    "emerge": {
        "instalar": "{sudo}emerge --ask {p}",
        "desinstalar": "{sudo}emerge --ask --depclean {p}",
        "buscar": "emerge --search {p}",
        "actualizar_listas": "{sudo}emerge --sync",
        "actualizar_todo": "{sudo}emerge --sync && {sudo}emerge --ask --update --deep --newuse @world",
        "actualizar_paquete": "{sudo}emerge --ask --update {p}",
        "listar": "cat /var/lib/portage/world",
        "limpiar": "{sudo}emerge --ask --depclean",
    },
    # Termux: nunca sudo. pkg update también actualiza la lista.
    "pkg": {
        "instalar": "pkg install {p}",
        "desinstalar": "pkg uninstall {p}",
        "buscar": "pkg search {p}",
        "actualizar_listas": "pkg update",
        "actualizar_todo": "pkg upgrade",
        "actualizar_paquete": "pkg install {p}",
        "listar": "pkg list-installed",
        "info": "pkg show {p}",
        "limpiar": "apt autoremove",
    },
    # Homebrew no se usa nunca con sudo.
    "brew": {
        "instalar": "brew install {p}",
        "desinstalar": "brew uninstall {p}",
        "buscar": "brew search {p}",
        "actualizar_listas": "brew update",
        "actualizar_todo": "brew update && brew upgrade",
        "actualizar_paquete": "brew upgrade {p}",
        "listar": "brew list",
        "info": "brew info {p}",
        "limpiar": "brew autoremove",
    },
}

SIN_SUDO = ("pkg", "brew")

# Nombres que la gente escribe y que en algunos gestores se llaman distinto.
ALIAS: Dict[str, Dict[str, str]] = {
    "python": {g: "python3" for g in ("apt", "dnf", "yum", "zypper", "apk", "xbps-install")},
    "pip": {
        "apt": "python3-pip", "dnf": "python3-pip", "yum": "python3-pip", "zypper": "python3-pip",
        "xbps-install": "python3-pip", "apk": "py3-pip", "pacman": "python-pip", "pkg": "python-pip",
    },
    "node": {g: "nodejs" for g in ("apt", "dnf", "yum", "pacman", "zypper", "apk", "xbps-install", "pkg")},
    "nodejs": {"brew": "node"},
}

# Carpetas donde se suele crear un entorno virtual, por orden de preferencia.
ENTORNOS_HABITUALES = (".venv", "venv", "env", ".env")

# Para "versión de X": programas que no usan "--version".
VERSIONES_ESPECIALES = {
    "python": "python3 --version",
    "python3": "python3 --version",
    "pip": PIP + " --version",
    "pip3": PIP + " --version",
    "java": "java -version",
    "go": "go version",
    "golang": "go version",
    "ssh": "ssh -V",
    "tmux": "tmux -V",
    "ffmpeg": "ffmpeg -version",
    "r": "R --version",
    "node": "node --version",
    "nodejs": "node --version",
    # Si alguien pregunta por el sistema, mejor algo útil que "linux --version".
    "linux": "uname -r",
    "kernel": "uname -r",
    "sistema": "cat /etc/os-release",
    "ubuntu": "cat /etc/os-release",
    "debian": "cat /etc/os-release",
    "fedora": "cat /etc/os-release",
    "mint": "cat /etc/os-release",
    "mac": "sw_vers",
    "macos": "sw_vers",
}


# Palabras que no son nombres de paquete ("instalar el programa" sin decir cuál).
NO_SON_PAQUETES = frozenset(
    "programa programas paquete paquetes aplicacion aplicaciones app apps libreria librerias biblioteca "
    "bibliotecas modulo modulos todo todos todas algo instalados instaladas".split()
)

# Paquetes descargados que entiende cada gestor.
ARCHIVOS_DE_PAQUETE = {"apt": ".deb", "pkg": ".deb", "dnf": ".rpm", "yum": ".rpm", "zypper": ".rpm"}


# ---------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------


def _gestor(ctx: Contexto) -> str:
    if ctx.gestor:
        return ctx.gestor
    if ctx.sistema == "mac":
        raise ErrorTraduccion(
            "No encuentro Homebrew, el gestor de programas de macOS. Instálalo desde https://brew.sh"
        )
    raise ErrorTraduccion("No encuentro ningún gestor de paquetes en este sistema (el programa que instala los demás).")


def _orden(accion: str, ctx: Contexto, paquetes: str = "") -> str:
    gestor = _gestor(ctx)
    tabla = GESTORES.get(gestor)
    if tabla is None:
        raise ErrorTraduccion("Todavía no sé usar el gestor de paquetes «%s»." % gestor)
    plantilla = tabla.get(accion)
    if plantilla is None:
        raise ErrorTraduccion(
            "No sé hacer eso con %s, el gestor de paquetes de tu sistema. Para leer su manual: ver el manual de %s"
            % (gestor, gestor)
        )
    sudo = "" if gestor in SIN_SUDO else ctx.sudo
    return plantilla.format(sudo=sudo, p=paquetes)


def _comprobar_nombres(valores: List[Any], verbo: str, ejemplo: str, mensaje: Optional[str] = None) -> None:
    """Error claro para "instalar el programa" o "instalar todo" (falta el nombre)."""
    for valor in valores:
        clave = normalizar(str(valor))
        if not getattr(valor, "citado", False) and clave in NO_SON_PAQUETES:
            if mensaje:
                raise ErrorTraduccion(mensaje)
            if clave.startswith(("librer", "bibliotec", "modulo")):
                ejemplo = "la librería requests"
            raise ErrorTraduccion("Dime el nombre de lo que quieres %s, por ejemplo: %s %s" % (verbo, verbo, ejemplo))


def _nombre_paquete(valor: Any, gestor: str) -> str:
    """Prepara un nombre de paquete: alias, minúsculas y paquetes locales."""
    texto = str(valor)
    if getattr(valor, "citado", False):
        return citar_bash(valor)
    if texto.endswith((".deb", ".rpm")):
        propio = ARCHIVOS_DE_PAQUETE.get(gestor)
        if propio and not texto.endswith(propio):
            raise ErrorTraduccion("Ese archivo no es para tu sistema: aquí solo se instalan archivos %s." % propio)
        # Un archivo descargado: apt/dnf lo instalan si se escribe como ruta.
        return citar_ruta(texto if "/" in texto else "./" + texto)
    alias = ALIAS.get(texto.lower(), {}).get(gestor)
    if alias:
        return alias
    if "/" not in texto:
        texto = texto.lower()  # los nombres de paquete van en minúsculas
    return citar_bash(texto)


def _paquetes(v: Dict[str, Any], ctx: Contexto) -> str:
    gestor = _gestor(ctx)
    return " ".join(_nombre_paquete(p, gestor) for p in v["paquetes"])


VERBOS = {
    "instalar": "instalar", "desinstalar": "desinstalar", "actualizar_paquete": "actualizar",
    "install": "instalar", "uninstall": "desinstalar", "install --upgrade": "actualizar",
}


def _accion(accion: str):
    """Función-plantilla para acciones del gestor (con o sin paquetes)."""

    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        if "paquetes" in v:
            _comprobar_nombres(v["paquetes"], VERBOS.get(accion, "instalar"), "el programa git")
        paquetes = _paquetes(v, ctx) if "paquetes" in v else ""
        if "nombre" in v:
            # Al buscar se usa la palabra tal cual: "buscar python" busca python.
            buscar = accion == "buscar"
            paquetes = citar_bash(v["nombre"]) if buscar else _nombre_paquete(v["nombre"], _gestor(ctx))
        return _orden(accion, ctx, paquetes)

    return generar


def _pip(orden: str):
    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        mensaje = None
        if orden == "show":
            mensaje = "Dime de qué librería quieres la información, por ejemplo: información de la librería requests"
        _comprobar_nombres(
            v.get("paquetes") or [v["paquete"]], VERBOS.get(orden, "instalar"), "la librería requests", mensaje
        )
        if "paquetes" in v:
            return "%s %s %s" % (PIP, orden, citar_lista(v["paquetes"]))
        return "%s %s %s" % (PIP, orden, citar_bash(v["paquete"]))

    return generar


def _listar_carpeta(ctx: Contexto) -> Optional[List[str]]:
    """Nombres de la carpeta actual, o None si no se puede mirar."""
    try:
        return os.listdir(ctx.cwd)
    except OSError:
        return None


def _instalar_dependencias(v: Dict[str, Any], ctx: Contexto) -> str:
    if "archivo" in v:
        if os.path.basename(str(v["archivo"])) == "package.json":
            return "npm install"
        return "%s install -r %s" % (PIP, citar_ruta(v["archivo"]))
    nombres = _listar_carpeta(ctx)
    if nombres is None or "requirements.txt" in nombres:
        return PIP + " install -r requirements.txt"
    if "package.json" in nombres:
        return "npm install"
    raise ErrorTraduccion(
        "No encuentro requirements.txt (Python) ni package.json (Node) en esta carpeta. "
        "Entra en la carpeta del proyecto o dime el archivo: instalar las dependencias de otro.txt"
    )


def _congelar(v: Dict[str, Any], ctx: Contexto) -> str:
    return "%s freeze > %s" % (PIP, citar_ruta(v.get("archivo", "requirements.txt")))


def _crear_entorno(v: Dict[str, Any], ctx: Contexto) -> str:
    return "python3 -m venv " + citar_ruta(v.get("nombre", ".venv"))


def _carpeta_entorno(v: Dict[str, Any], ctx: Contexto) -> str:
    if "nombre" in v:
        return str(v["nombre"])
    nombres = _listar_carpeta(ctx)
    if nombres is None:
        return ".venv"
    candidatos = list(ENTORNOS_HABITUALES) + sorted(n for n in nombres if n not in ENTORNOS_HABITUALES)
    for nombre in candidatos:
        if os.path.isfile(os.path.join(ctx.cwd, nombre, "bin", "activate")):
            return nombre
    raise ErrorTraduccion("No encuentro ningún entorno virtual en esta carpeta. Créalo con: crear un entorno virtual")


def _activar_entorno(v: Dict[str, Any], ctx: Contexto) -> str:
    # "source" funciona aquí porque el transpilador recuerda las variables
    # exportadas (PATH, VIRTUAL_ENV) para los comandos siguientes.
    return "source " + citar_bash(_carpeta_entorno(v, ctx) + "/bin/activate")


# "deactivate" es una función de bash que no sobrevive entre un comando y el
# siguiente, así que se hace lo mismo a mano: quitar la carpeta bin del
# entorno del principio del PATH y borrar VIRTUAL_ENV.
DESACTIVAR_ENTORNO = (
    'if [ -n "$VIRTUAL_ENV" ]; then export PATH="${PATH#$VIRTUAL_ENV/bin:}"; '
    "unset VIRTUAL_ENV VIRTUAL_ENV_PROMPT; "
    'else echo "No estás en ningún entorno virtual"; fi'
)


def _version(v: Dict[str, Any], ctx: Contexto) -> str:
    programa = v["programa"]
    texto = str(programa)
    clave = normalizar(texto)
    if clave in VERSIONES_ESPECIALES and not getattr(programa, "citado", False):
        return VERSIONES_ESPECIALES[clave]
    if "/" not in texto:
        texto = texto.lower()
    return citar_ruta(texto) + " --version"


# ---------------------------------------------------------------------------
# Reglas
# ---------------------------------------------------------------------------

REGLAS: List[Regla] = [
    # --- Programas del sistema -------------------------------------------------
    Regla(
        id="paquetes.instalar",
        patrones=[
            "<paquetes_instalar> [<paquetes_programa>] {paquetes...}",
            "<paquetes_instalar> [<paquetes_programa>] {paquetes...} "
            "(con|usando|desde) (apt|apt-get|gestor de paquetes)",
        ],
        comando=_accion("instalar"),
        descripcion="Instala programas con el gestor de paquetes del sistema; puede pedirte tu contraseña",
        ejemplos=[
            ("instalar git", "sudo apt install git"),
            ("instala curl, vim y htop", "sudo apt install curl vim htop"),
            ("instalar el programa VLC", "sudo apt install vlc"),
        ],
    ),
    Regla(
        id="paquetes.desinstalar",
        patrones=[
            "<paquetes_desinstalar> [<paquetes_programa>] {paquetes...}",
            "<paquetes_borrar> <paquetes_programa> {paquetes...}",
        ],
        comando=_accion("desinstalar"),
        descripcion="Desinstala programas del sistema (tus archivos personales no se tocan)",
        ejemplos=[
            ("desinstalar vlc", "sudo apt remove vlc"),
            ("borra el programa gimp", "sudo apt remove gimp"),
        ],
        peligroso=True,
        aviso="Vas a desinstalar {paquetes}",
    ),
    Regla(
        id="paquetes.buscar",
        patrones=[
            "<paquetes_buscar> (paquete|paquetes) {nombre}",
            "<paquetes_buscar> {nombre} (en repositorios|en apt|para instalar|en gestor de paquetes)",
            "<paquetes_buscar> (paquete|paquetes|programa|programas) {nombre} (en repositorios|en apt|para instalar)",
        ],
        comando=_accion("buscar"),
        descripcion="Busca programas para instalar en los repositorios",
        ejemplos=[
            ("buscar el paquete ffmpeg", "apt search ffmpeg"),
            ("busca python en los repositorios", "apt search python"),
        ],
    ),
    Regla(
        id="paquetes.actualizar_listas",
        patrones=[
            "<paquetes_actualizar> (lista|listas|indice|indices) de (paquetes|programas) [disponibles]",
            "<paquetes_actualizar> repositorios",
        ],
        comando=_accion("actualizar_listas"),
        descripcion="Descarga la lista de versiones disponibles (en casi todos los sistemas, sin instalar nada)",
        ejemplos=[
            ("actualizar la lista de paquetes", "sudo apt update"),
            ("actualiza los repositorios", "sudo apt update"),
        ],
    ),
    Regla(
        id="paquetes.actualizar_todo",
        patrones=[
            "<paquetes_actualizar> (sistema|equipo|ordenador|computador|computadora|pc|linux|ubuntu|debian|mac)",
            "<paquetes_actualizar> <todo> [sistema|<paquetes_programa>]",
            "<paquetes_actualizar> (paquetes|programas|aplicaciones)",
            "<paquetes_actualizar> [<todo>] (paquetes|programas|aplicaciones) (instalados|instaladas)",
        ],
        comando=_accion("actualizar_todo"),
        descripcion="Actualiza todos los programas: descarga la lista de versiones e instala las nuevas",
        ejemplos=[
            ("actualizar el sistema", "sudo apt update && sudo apt upgrade"),
            ("actualiza todos los programas", "sudo apt update && sudo apt upgrade"),
        ],
    ),
    Regla(
        id="paquetes.actualizar_paquete",
        patrones=["<paquetes_actualizar> (programa|programas|paquete|paquetes|aplicacion|app) {paquetes...}"],
        comando=_accion("actualizar_paquete"),
        descripcion="Actualiza solo los programas que digas, sin tocar los demás",
        ejemplos=[
            ("actualizar el programa firefox", "sudo apt install --only-upgrade firefox"),
            ("actualiza el paquete git", "sudo apt install --only-upgrade git"),
        ],
    ),
    Regla(
        id="paquetes.listar",
        patrones=[
            "<ver> (paquetes|programas|aplicaciones) instalados",
            "que (paquetes|programas|aplicaciones) tengo [instalados|instaladas]",
            "que (paquetes|programas|aplicaciones) hay instalados",
            "[<ver>] lista de (paquetes|programas|aplicaciones) instalados",
        ],
        comando=_accion("listar"),
        descripcion="Lista los programas instalados con el gestor de paquetes",
        ejemplos=[
            ("ver los programas instalados", "apt list --installed"),
            ("qué paquetes tengo instalados", "apt list --installed"),
        ],
    ),
    Regla(
        id="paquetes.info",
        patrones=[
            "[<ver>|<dime>] (informacion|info|detalles|datos|descripcion) (de|sobre|acerca de) "
            "(paquete|programa) {nombre}",
        ],
        comando=_accion("info"),
        descripcion="Muestra la información de un paquete: para qué sirve, su versión y cuánto ocupa",
        ejemplos=[
            ("información del paquete htop", "apt show htop"),
            ("ver los detalles del paquete git", "apt show git"),
        ],
    ),
    Regla(
        id="paquetes.limpiar",
        patrones=[
            "(limpiar|limpia|limpie|<paquetes_borrar>|<paquetes_desinstalar>) (paquetes|programas|dependencias) "
            "(que no se usan|que ya no se usan|innecesarios|huerfanos|sobrantes|que sobran|sin usar)",
        ],
        comando=_accion("limpiar"),
        descripcion="Desinstala los paquetes que se instalaron como dependencia y ya no hacen falta",
        ejemplos=[
            ("limpiar los paquetes que no se usan", "sudo apt autoremove"),
            ("borra los paquetes innecesarios", "sudo apt autoremove"),
        ],
        peligroso=True,
        aviso="Vas a desinstalar los paquetes que ya no usa ningún programa",
    ),
    Regla(
        id="paquetes.version",
        patrones=[
            "[<dime>|<ver>|<paquetes_comprobar>] (version|versiones) de {programa} "
            "[tengo|tengo instalada|instalada|hay instalada]",
            "que (version|versiones) de {programa} (tengo|hay|uso|esta instalada|tengo instalada)",
            "que (version|versiones) tengo de {programa}",
        ],
        comando=_version,
        descripcion="Dice qué versión tienes de un programa (funciona con casi todos)",
        ejemplos=[
            ("versión de git", "git --version"),
            ("qué versión de python tengo", "python3 --version"),
            ("dime la versión de node", "node --version"),
        ],
    ),
    # --- Librerías de Python (pip) ------------------------------------------------
    Regla(
        id="paquetes.pip_instalar",
        patrones=[
            "<paquetes_instalar> <paquetes_libreria> {paquetes...}",
            "<paquetes_instalar> {paquetes...} (con|usando|desde|por) (pip|pip3)",
            "<paquetes_instalar> con (pip|pip3) {paquetes...}",
            "<paquetes_instalar> {paquetes...} (para|de|en) python",
            "<paquetes_instalar> [<paquetes_libreria>] {paquetes...} en <paquetes_entorno>",
            "(pip|pip3) <paquetes_instalar> {paquetes...}",
        ],
        comando=_pip("install"),
        descripcion="Instala librerías de Python (mejor dentro de un entorno virtual)",
        ejemplos=[
            ("instalar la librería requests", "python3 -m pip install requests"),
            ("instala flask con pip", "python3 -m pip install flask"),
            ("instalar numpy y pandas para python", "python3 -m pip install numpy pandas"),
        ],
    ),
    Regla(
        id="paquetes.pip_desinstalar",
        patrones=[
            "(<paquetes_desinstalar>|<paquetes_borrar>) <paquetes_libreria> {paquetes...}",
            "<paquetes_desinstalar> {paquetes...} (con|usando|de) (pip|pip3)",
            "<paquetes_desinstalar> {paquetes...} de python",
        ],
        comando=_pip("uninstall"),
        descripcion="Desinstala librerías de Python",
        ejemplos=[
            ("desinstalar la librería requests", "python3 -m pip uninstall requests"),
            ("desinstala flask con pip", "python3 -m pip uninstall flask"),
        ],
        peligroso=True,
        aviso="Vas a desinstalar {paquetes} de Python",
    ),
    Regla(
        id="paquetes.pip_listar",
        patrones=[
            "<ver> <paquetes_libreria> [instaladas|instalados|que tengo]",
            "que <paquetes_libreria> (tengo|hay) [instaladas|instalados]",
            "<ver> (paquetes|librerias) (de|con) (pip|pip3)",
            "<ver> [lo] instalado con (pip|pip3)",
        ],
        comando=PIP + " list",
        descripcion="Lista las librerías de Python instaladas y sus versiones",
        ejemplos=[
            ("ver las librerías de python instaladas", "python3 -m pip list"),
            ("qué módulos tengo", "python3 -m pip list"),
        ],
    ),
    Regla(
        id="paquetes.pip_info",
        patrones=[
            "[<ver>|<dime>] (informacion|info|detalles|datos) (de|sobre|acerca de) <paquetes_libreria> {paquete}",
        ],
        comando=_pip("show"),
        descripcion="Muestra la versión, la web y las dependencias de una librería de Python",
        ejemplos=[
            ("información de la librería requests", "python3 -m pip show requests"),
            ("ver los detalles del módulo flask", "python3 -m pip show flask"),
        ],
    ),
    Regla(
        id="paquetes.pip_actualizar_pip",
        patrones=["<paquetes_actualizar> (pip|pip3)"],
        comando=PIP + " install --upgrade pip",
        descripcion="Actualiza el instalador de librerías de Python a su última versión",
        ejemplos=[
            ("actualizar pip", "python3 -m pip install --upgrade pip"),
            ("actualiza el pip", "python3 -m pip install --upgrade pip"),
        ],
    ),
    Regla(
        id="paquetes.pip_actualizar",
        patrones=[
            "<paquetes_actualizar> <paquetes_libreria> {paquetes...}",
            "<paquetes_actualizar> {paquetes...} (con|usando) (pip|pip3)",
        ],
        comando=_pip("install --upgrade"),
        descripcion="Actualiza librerías de Python a su última versión",
        ejemplos=[
            ("actualizar la librería requests", "python3 -m pip install --upgrade requests"),
            ("actualiza numpy con pip", "python3 -m pip install --upgrade numpy"),
        ],
    ),
    Regla(
        id="paquetes.pip_dependencias",
        patrones=[
            "<paquetes_instalar> <paquetes_dependencias> [de proyecto|<aqui>]",
            "<paquetes_instalar> [el] requirements.txt",
            "<paquetes_instalar> (<paquetes_dependencias>|librerias|paquetes) "
            "(de|desde|del archivo|que hay en) {archivo}",
        ],
        comando=_instalar_dependencias,
        descripcion="Instala todo lo que pide el proyecto, según su requirements.txt o su package.json",
        ejemplos=[
            ("instalar las dependencias", "python3 -m pip install -r requirements.txt"),
            ("instala los requisitos de dev.txt", "python3 -m pip install -r dev.txt"),
        ],
    ),
    Regla(
        id="paquetes.pip_congelar",
        patrones=[
            "<paquetes_guardar> (<paquetes_dependencias>|librerias|<paquetes_libreria>)",
            "<paquetes_guardar> (<paquetes_dependencias>|librerias|<paquetes_libreria>) en {archivo}",
        ],
        comando=_congelar,
        descripcion="Apunta las librerías instaladas y sus versiones en requirements.txt (lo sobrescribe)",
        ejemplos=[
            ("guardar las dependencias", "python3 -m pip freeze > requirements.txt"),
            ("exporta las librerías en deps.txt", "python3 -m pip freeze > deps.txt"),
        ],
        peligroso=True,
        aviso="Vas a sobrescribir el archivo de dependencias con las librerías instaladas ahora",
    ),
    # --- Entornos virtuales de Python -------------------------------------------
    Regla(
        id="paquetes.crear_entorno",
        patrones=[
            "<paquetes_crear> <paquetes_entorno> [nuevo] [<aqui>]",
            "<paquetes_crear> <paquetes_entorno> [nuevo] "
            "(llamado|que se llame|con nombre|de nombre|en) [<carpeta>] {nombre}",
        ],
        comando=_crear_entorno,
        descripcion="Crea un entorno virtual: una carpeta con su propio Python y sus propias librerías",
        ejemplos=[
            ("crear un entorno virtual", "python3 -m venv .venv"),
            ("crea un entorno virtual llamado env", "python3 -m venv env"),
        ],
    ),
    Regla(
        id="paquetes.crear_y_activar_entorno",
        patrones=["<paquetes_crear> y <paquetes_activar> <paquetes_entorno> [nuevo] [<aqui>]"],
        comando="python3 -m venv .venv && source .venv/bin/activate",
        descripcion="Crea un entorno virtual en .venv y lo activa en un solo paso",
        ejemplos=[
            ("crear y activar un entorno virtual", "python3 -m venv .venv && source .venv/bin/activate"),
            ("crea y usa un venv", "python3 -m venv .venv && source .venv/bin/activate"),
        ],
    ),
    Regla(
        id="paquetes.activar_entorno",
        patrones=[
            "(<paquetes_activar>|<ejecutar>) <paquetes_entorno> [<aqui>]",
            "(<paquetes_activar>|<ejecutar>) <paquetes_entorno> {nombre}",
            "(entrar|entra|entre|metete|meterse|meterme) en entorno virtual",
        ],
        comando=_activar_entorno,
        descripcion="Activa el entorno virtual: desde ahora usas su Python y sus librerías",
        ejemplos=[
            ("activar el entorno virtual", "source .venv/bin/activate"),
            ("activa el entorno virtual env", "source env/bin/activate"),
        ],
    ),
    Regla(
        id="paquetes.desactivar_entorno",
        patrones=[
            "(desactivar|desactiva|desactive|desactivo|cerrar|cierra|cierro) <paquetes_entorno>",
            "(salir|sal|salte|salirme|salgo) de <paquetes_entorno>",
        ],
        comando=DESACTIVAR_ENTORNO,
        descripcion="Sale del entorno virtual: vuelves a usar el Python del sistema",
        ejemplos=[
            ("desactivar el entorno virtual", DESACTIVAR_ENTORNO),
            ("salir del entorno virtual", DESACTIVAR_ENTORNO),
        ],
    ),
]
