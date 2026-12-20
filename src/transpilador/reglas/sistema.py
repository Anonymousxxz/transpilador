"""Reglas de la categoría «Sistema y procesos».

Programas en marcha (ps, pgrep, top, kill), disco y memoria (df, free), quién
eres (whoami, id, groups), fecha (date, cal), información del equipo (uname,
hostname, lscpu), variables de entorno (env, echo "$X", export), limpiar la
pantalla, apagar y reiniciar, servicios (systemctl) y ayuda de comandos (man).
"""

from __future__ import annotations

import os
import re
import shlex
from typing import Any, Callable, Dict, List, Optional

from ..citar import citar_bash
from ..contexto import Contexto
from ..motor import ErrorTraduccion, Regla, definir_macros
from ..normalizar import normalizar

CATEGORIA = "sistema"
TITULO = "Sistema y procesos"
DESCRIPCION = "Programas en marcha, memoria, disco, usuario, fecha, variables y apagado."

definir_macros(
    {
        # El aparato en sí: "apaga el ordenador", "cuánto lleva encendido el equipo".
        "sistema_equipo": [
            "ordenador", "equipo", "sistema", "pc", "computadora", "computador",
            "maquina", "portatil", "servidor", "mac", "movil", "telefono", "tablet",
            "tableta",
        ],
        # Cerrar un programa o un proceso.
        "sistema_cerrar": [
            "matar", "mata", "mate", "matalo", "mato", "cerrar", "cierra", "cierre",
            "cierrame", "cierralo", "cierro", "terminar", "termina", "termine",
            "finalizar", "finaliza", "finalice", "detener", "deten", "detenga",
            "parar", "para", "pare", "acabar con", "acaba con", "acabe con",
        ],
        "sistema_forzar": [
            "a la fuerza", "por la fuerza", "forzosamente", "forzando", "de golpe",
            "sin piedad", "a lo bruto",
        ],
        "sistema_encendido": [
            "encendido", "encendida", "prendido", "prendida", "funcionando",
            "en marcha", "activo", "activa", "sin apagar", "sin reiniciar", "arrancado",
        ],
        "sistema_esperar": [
            "esperar", "espera", "espere", "esperate", "aguardar", "aguarda",
            "aguarde", "pausa", "pausar", "haz una pausa de", "dormir", "duerme",
        ],
        # Formas de nombrar el sistema operativo: "qué versión de Ubuntu tengo".
        "sistema_so": [
            "sistema operativo", "sistema", "distribucion", "distro", "linux",
            "ubuntu", "debian", "fedora", "mint", "linux mint", "arch linux",
            "manjaro", "kali", "kali linux", "raspbian", "macos", "mac", "osx",
            "android",
        ],
        "sistema_servicio_on": [
            "arrancar", "arranca", "arranque", "iniciar", "inicia", "inicie",
            "activar", "activa", "active", "levantar", "levanta", "levante",
            "encender", "enciende", "encienda", "lanzar", "lanza", "ejecutar",
            "ejecuta", "poner en marcha", "pon en marcha", "ponga en marcha",
        ],
        "sistema_al_inicio": [
            "al inicio", "al arrancar", "al arranque", "al encender", "al iniciar",
            "siempre", "para siempre", "automaticamente",
            "cada vez que arranque", "cada vez que se encienda",
        ],
    }
)


# ---------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------

# Caracteres que no necesitan comillas en un nombre de programa o de servicio.
# A diferencia de citar_bash, aquí no se dejan pasar los comodines (* ? [ ]):
# "fire*" no debe convertirse en los archivos de la carpeta actual.
_EXACTO = re.compile(r"[\w\-.+@%=:,/]+")
_RE_NOMBRE_VARIABLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_RE_SERVICIO = re.compile(r"[\w@.:\-]+")

# Variables conocidas: si se escriben en minúsculas ("ver la variable path"),
# casi seguro que se refieren a la de siempre, en mayúsculas.
_VARIABLES_CONOCIDAS = frozenset(
    """home path user shell pwd oldpwd lang language term editor visual logname
    hostname pager tmpdir virtual_env pythonpath ps1 display mail tz lc_all
    java_home xdg_config_home xdg_data_home""".split()
)
# Variables que, si se borran, rompen la sesión.
_VARIABLES_VITALES = frozenset({"PATH", "HOME", "USER", "SHELL", "TERM"})

_SALIR = "Para salir del transpilador escribe «salir»."
_QUE_PROGRAMA = "¿Qué programa? Dime su nombre, por ejemplo: cerrar firefox"
_NO_SON_PROGRAMAS = {
    "sesion": _SALIR,
    "terminal": _SALIR,
    "consola": _SALIR,
    "transpilador": _SALIR,
    "programa": _QUE_PROGRAMA,
    "aplicacion": _QUE_PROGRAMA,
    "app": _QUE_PROGRAMA,
    "proceso": "¿Qué proceso? Dime su nombre o su número (PID), por ejemplo: matar el proceso 1234",
    "todo": "No voy a cerrar todo de golpe: dime qué programa, por ejemplo: cerrar firefox",
    "todos": "No voy a cerrar todo de golpe: dime qué programa, por ejemplo: cerrar firefox",
    "todas": "No voy a cerrar todo de golpe: dime qué programa, por ejemplo: cerrar firefox",
    "ventana": "Desde la terminal se cierran programas enteros: dime cuál, por ejemplo: cerrar firefox",
    "pestana": "Desde la terminal se cierran programas enteros: dime cuál, por ejemplo: cerrar firefox",
    "servidor": "Si el servidor está en marcha en esta terminal, páralo con Ctrl+C. "
    "Si es un servicio del sistema, dime cuál, por ejemplo: parar el servicio nginx",
}

# Un script no se llama "servidor.py" en la lista de procesos sino "python3": hay que
# buscar su nombre en la orden completa (-f). Los documentos no son programas.
_EXT_SCRIPTS = frozenset("py sh js rb pl php jar".split())
_EXT_DOCUMENTOS = frozenset("txt md pdf doc docx odt xls xlsx ods csv jpg jpeg png gif mp3 mp4 mkv avi html".split())

Generador = Callable[[Dict[str, Any], Contexto], str]


def _exacto(valor: Any) -> str:
    """Cita un nombre sin dejar que bash lo expanda (ni comodines ni variables)."""
    texto = str(valor)
    if _EXACTO.fullmatch(texto):
        return texto
    return shlex.quote(texto)


def _segun_sistema(linux: str, mac: Optional[str] = None, termux: Optional[str] = None) -> Generador:
    """Comando fijo que cambia según el sistema (Linux, macOS o Termux)."""

    def generar(_valores: Dict[str, Any], ctx: Contexto) -> str:
        if ctx.sistema == "mac" and mac is not None:
            return mac
        if ctx.sistema == "termux" and termux is not None:
            return termux
        return linux

    return generar


def _nombre_programa(valor: Any, que: str = "programa") -> str:
    texto = str(valor).strip()
    if not texto:
        raise ErrorTraduccion("Falta el nombre del %s." % que)
    if texto.startswith("-"):
        raise ErrorTraduccion("«%s» no parece el nombre de un %s." % (texto, que))
    return _exacto(texto)


def _comprobar_programa(valor: Any) -> None:
    """Errores claros para frases como "cerrar la terminal" o "cerrar el programa"."""
    mensaje = _NO_SON_PROGRAMAS.get(normalizar(str(valor)).strip())
    if mensaje:
        raise ErrorTraduccion(mensaje)


def _extension(valor: Any) -> str:
    texto = str(valor).strip(".")
    return texto.rsplit(".", 1)[-1].lower() if "." in texto else ""


def _opcion_cerrar(valor: Any) -> str:
    """"-f " para cerrar un script por su nombre; los documentos no se cierran desde aquí."""
    extension = _extension(valor)
    if extension in _EXT_DOCUMENTOS:
        raise ErrorTraduccion(
            "«%s» es un archivo, no un programa: cierra el programa que lo tiene abierto, "
            "por ejemplo: cerrar gedit" % valor
        )
    return "-f " if extension in _EXT_SCRIPTS else ""


# -- procesos ----------------------------------------------------------------


def _buscar_proceso(v: Dict[str, Any], ctx: Contexto) -> str:
    nombre = _nombre_programa(v["nombre"])
    # "¿está abierto servidor.py?": se busca en la orden completa (-f), "python3 servidor.py".
    f = "f" if _extension(v["nombre"]) in (_EXT_SCRIPTS | _EXT_DOCUMENTOS) else ""
    if ctx.sistema == "mac":
        return "pgrep -l%s %s" % (f, nombre)  # en macOS, -a significa otra cosa
    return "pgrep -a%s %s" % (f, nombre)


def _cerrar_por_nombre(v: Dict[str, Any], ctx: Contexto) -> str:
    nombre = v["nombre"]
    _comprobar_programa(nombre)
    if str(nombre).isdigit():  # "cerrar 1234": es un PID
        return "kill %s" % nombre
    return "pkill %s%s" % (_opcion_cerrar(nombre), _nombre_programa(nombre))


def _forzar_cierre(v: Dict[str, Any], ctx: Contexto) -> str:
    objetivo = v["objetivo"]
    if str(objetivo).isdigit():
        return "kill -9 %s" % objetivo
    _comprobar_programa(objetivo)
    return "pkill -9 %s%s" % (_opcion_cerrar(objetivo), _nombre_programa(objetivo))


# -- apagar y reiniciar ------------------------------------------------------


def _sin_termux(ctx: Contexto, que: str) -> None:
    if ctx.sistema == "termux":
        raise ErrorTraduccion(
            "Desde Termux no se puede %s el móvil: Android no da permiso. Usa el botón de encendido." % que
        )


def _cuando(v: Dict[str, Any]) -> str:
    """"now" o "+N" (dentro de N minutos), como lo entiende shutdown."""
    if "horas" in v:
        return "+%d" % (v["horas"] * 60)
    if "minutos" in v:
        return "+%d" % v["minutos"]
    return "now"


def _apagar(v: Dict[str, Any], ctx: Contexto) -> str:
    _sin_termux(ctx, "apagar")
    return "%sshutdown -h %s" % (ctx.sudo, _cuando(v))


def _reiniciar(v: Dict[str, Any], ctx: Contexto) -> str:
    _sin_termux(ctx, "reiniciar")
    cuando = _cuando(v)
    if cuando == "now":
        return "%sreboot" % ctx.sudo
    return "%sshutdown -r %s" % (ctx.sudo, cuando)


def _cancelar_apagado(v: Dict[str, Any], ctx: Contexto) -> str:
    _sin_termux(ctx, "apagar")
    if ctx.sistema == "mac":
        return "%skillall shutdown" % ctx.sudo  # el shutdown de macOS no tiene -c
    return "%sshutdown -c" % ctx.sudo


def _esperar(v: Dict[str, Any], ctx: Contexto) -> str:
    segundos = v.get("segundos", 0) + v.get("minutos", 0) * 60 + v.get("horas", 0) * 3600
    return "sleep %d" % segundos


# -- variables de entorno ----------------------------------------------------


def _nombre_variable(valor: Any) -> str:
    texto = str(valor).strip()
    if texto.startswith("${") and texto.endswith("}"):
        texto = texto[2:-1]
    elif texto.startswith("$"):
        texto = texto[1:]
    if not _RE_NOMBRE_VARIABLE.fullmatch(texto):
        raise ErrorTraduccion(
            "«%s» no es un nombre de variable válido: usa solo letras (sin tildes ni eñes), números "
            "y guiones bajos, sin empezar por un número (por ejemplo: MI_VARIABLE)." % valor
        )
    if texto.islower() and texto in _VARIABLES_CONOCIDAS:
        texto = texto.upper()
    return texto


def _ver_variable(v: Dict[str, Any], ctx: Contexto) -> str:
    if "posible" in v:  # "cuánto vale HOME": sin la palabra "variable", solo si lo parece
        texto = str(v["posible"])
        if not (texto.startswith("$") or texto.isupper() or texto in _VARIABLES_CONOCIDAS):
            raise ErrorTraduccion(
                "No sé qué es «%s». Para ver una variable de entorno, dime su nombre, "
                "por ejemplo: ver la variable HOME" % texto
            )
        return 'echo "$%s"' % _nombre_variable(texto)
    return 'echo "$%s"' % _nombre_variable(v["nombre"])


def _exportar(v: Dict[str, Any], ctx: Contexto) -> str:
    if "asignacion" in v:  # "crear la variable X=5"
        asignacion = str(v["asignacion"])
        if "=" not in asignacion:
            raise ErrorTraduccion(
                "Dime también el valor, por ejemplo: crear la variable %s con valor hola" % asignacion
            )
        nombre, valor = asignacion.split("=", 1)
        return "export %s=%s" % (_nombre_variable(nombre), citar_bash(valor) if valor else "")
    return "export %s=%s" % (_nombre_variable(v["nombre"]), citar_bash(v["valor"]))


def _anadir_path(v: Dict[str, Any], ctx: Contexto) -> str:
    ruta = str(v["ruta"]).strip()
    home = ctx.home.rstrip("/") or "/"
    for prefijo in ("~", "$HOME", "${HOME}"):
        if ruta == prefijo or ruta.startswith(prefijo + "/"):
            ruta = home + ruta[len(prefijo):]
            break
    # En el PATH las carpetas tienen que ir con su ruta completa.
    ruta = os.path.normpath(os.path.join(ctx.cwd, ruta))
    if ruta == home:
        ruta = "$HOME"
    elif home != "/" and ruta.startswith(home + "/"):
        ruta = "$HOME" + ruta[len(home):]
    resto = ruta[len("$HOME"):] if ruta.startswith("$HOME") else ruta
    if any(c in resto for c in '"`\\$:\n'):
        raise ErrorTraduccion(
            "No puedo añadir «%s» al PATH: tiene caracteres que ahí no valen "
            "(como dos puntos, comillas o el signo del dólar)." % v["ruta"]
        )
    return 'export PATH="$PATH:%s"' % ruta


def _borrar_variable(v: Dict[str, Any], ctx: Contexto) -> str:
    return "unset %s" % _nombre_variable(v["nombre"])


def _variable_vital(v: Dict[str, Any], ctx: Contexto) -> bool:
    try:
        return _nombre_variable(v["nombre"]) in _VARIABLES_VITALES
    except ErrorTraduccion:
        return False


# -- ayuda de comandos -------------------------------------------------------


def _donde_esta(v: Dict[str, Any], ctx: Contexto) -> str:
    return "which %s" % _nombre_programa(v["programa"], "programa")


def _manual(v: Dict[str, Any], ctx: Contexto) -> str:
    return "man %s" % _nombre_programa(v["comando"], "comando")


def _ayuda_rapida(v: Dict[str, Any], ctx: Contexto) -> str:
    partes = list(v["comando"])
    if not partes:
        raise ErrorTraduccion("¿De qué comando? Por ejemplo: ver las opciones de git")
    primero = _nombre_programa(partes[0], "comando")
    resto = [_exacto(p) for p in partes[1:]]
    return " ".join([primero] + resto + ["--help"])


# -- servicios ---------------------------------------------------------------


def _solo_systemd(ctx: Contexto) -> None:
    if ctx.sistema == "mac":
        raise ErrorTraduccion(
            "En macOS no sé manejar los servicios del sistema: allí funcionan de otra manera que en Linux."
        )
    if ctx.sistema == "termux":
        raise ErrorTraduccion(
            "En Termux no sé manejar los servicios del sistema: Android los gestiona de otra manera que Linux."
        )


def _nombre_servicio(valor: Any) -> str:
    texto = str(valor).strip()
    if not _RE_SERVICIO.fullmatch(texto) or texto.startswith("-"):
        raise ErrorTraduccion("«%s» no parece el nombre de un servicio (por ejemplo: nginx, cups o bluetooth)." % valor)
    return texto


def _systemctl(accion: str, con_sudo: bool) -> Generador:
    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        _solo_systemd(ctx)
        sudo = ctx.sudo if con_sudo else ""
        if "servicio" not in v:
            return "%ssystemctl %s" % (sudo, accion)
        return "%ssystemctl %s %s" % (sudo, accion, _nombre_servicio(v["servicio"]))

    return generar


# ---------------------------------------------------------------------------
# Reglas
# ---------------------------------------------------------------------------

_CON_PID = "[con] [pid|numero|n] {pid:num}"

REGLAS: List[Regla] = [
    # ------------------------------------------------------------------
    # Procesos (programas en marcha)
    # ------------------------------------------------------------------
    Regla(
        id="sistema.procesos",
        patrones=[
            "<ver> [<todo>] (procesos|programas abiertos|programas en marcha|programas en ejecucion"
            "|programas que se estan ejecutando|aplicaciones abiertas|aplicaciones en marcha) "
            "[activos|abiertos|en marcha|en ejecucion|del sistema|que hay]",
            "que (procesos|programas|aplicaciones) (hay|estan|tengo) (abiertos|abiertas|en marcha|activos"
            "|funcionando|ejecutandose|corriendo|en ejecucion)",
            "que (se esta ejecutando|hay en marcha|esta en marcha)",
            "<ver> que (se esta ejecutando|hay en marcha|esta en marcha|hay abierto|esta abierto)",
            "(procesos|lista de procesos)",
        ],
        comando="ps aux",
        descripcion="Lista todos los procesos en marcha, de cualquier usuario, con su PID y su consumo",
        ejemplos=[
            ("ver procesos", "ps aux"),
            ("qué programas están abiertos", "ps aux"),
            ("muestra todos los procesos", "ps aux"),
        ],
    ),
    Regla(
        id="sistema.mis_procesos",
        patrones=[
            "<ver> [<todo>] mis procesos",
            "<ver> procesos (mios|de mi usuario|que son mios)",
            "mis procesos",
        ],
        comando="ps ux",
        descripcion="Lista solo tus procesos con su consumo, también los abiertos fuera de la terminal",
        ejemplos=[
            ("ver mis procesos", "ps ux"),
            ("muestra los procesos de mi usuario", "ps ux"),
        ],
        # "mis" es relleno y no puntúa: sin esto, "ver mis procesos" empataría con sistema.procesos.
        prioridad=1,
    ),
    Regla(
        id="sistema.buscar_proceso",
        patrones=[
            "<buscar> proceso [de|llamado|que se llama] {nombre}",
            "<buscar> {nombre} en [los] procesos",
            "<ver> proceso [de] {nombre}",
            "(esta|sigue) {nombre} (abierto|abierta|en marcha|funcionando|ejecutandose|corriendo|activo|activa)",
            "(esta|sigue) (abierto|abierta|en marcha|funcionando|ejecutandose|corriendo|activo|activa) {nombre}",
            "[<dime>|<ver>] pid de {nombre}",
            "que pid tiene {nombre}",
        ],
        comando=_buscar_proceso,
        descripcion="Busca procesos por su nombre (o el de su script) y muestra su PID y con qué se abrieron",
        ejemplos=[
            ("buscar el proceso firefox", "pgrep -a firefox"),
            ("¿está firefox abierto?", "pgrep -a firefox"),
            ("dime el pid de python3", "pgrep -a python3"),
            ("¿sigue en marcha servidor.py?", "pgrep -af servidor.py"),
        ],
    ),
    Regla(
        id="sistema.monitor",
        patrones=[
            "[<abrir>|<ver>] (administrador|gestor|monitor) de (tareas|procesos|recursos|sistema)",
            "[<abrir>|<ver>] monitor",
            "<ver> procesos en (tiempo real|directo|vivo)",
            "<ver> (uso|consumo) de (cpu|procesador|recursos)",
            "que [programa|proceso|aplicacion] (esta consumiendo|consume|gasta|esta gastando|usa|esta usando)"
            " [tanta|tanto|mas] (cpu|procesador|recursos)",
            "por que (va|esta|anda) (lento|lenta) [<sistema_equipo>]",
        ],
        comando=_segun_sistema("top", mac="top -o cpu"),
        descripcion="Monitor en tiempo real de procesos, CPU y memoria (pulsa q para salir)",
        ejemplos=[
            ("ver los procesos en tiempo real", "top"),
            ("abre el administrador de tareas", "top"),
            ("qué está consumiendo tanta CPU", "top"),
        ],
    ),
    Regla(
        id="sistema.consumo_memoria",
        patrones=[
            "que [programa|proceso|aplicacion|programas|procesos] (esta consumiendo|consume|consumen|gasta"
            "|gastan|esta gastando|usa|usan|esta usando|ocupa|ocupan|se come|se comen) [tanta|mas] (memoria|ram)",
            "<ver> (procesos|programas) (ordenados|por) [por] (memoria|ram|uso de memoria|consumo de memoria)",
            "<ver> (procesos|programas) que mas (memoria|ram) (consumen|gastan|usan|ocupan)",
        ],
        comando=_segun_sistema("top -o %MEM", mac="top -o mem"),
        descripcion="Monitor en tiempo real ordenado por memoria, de mayor a menor (pulsa q para salir)",
        ejemplos=[
            ("qué está consumiendo tanta memoria", "top -o %MEM"),
            ("ver los procesos ordenados por memoria", "top -o %MEM"),
        ],
    ),
    Regla(
        # Va antes que sistema.cerrar_programa: "matar 1234" encaja en las dos.
        id="sistema.cerrar_proceso",
        patrones=[
            "<sistema_cerrar> [a] [proceso] " + _CON_PID,
            "<borrar> proceso " + _CON_PID,
        ],
        comando="kill {pid}",
        descripcion="Pide a un proceso que se cierre, usando su PID (si está colgado, puede no hacer caso)",
        ejemplos=[
            ("matar el proceso 1234", "kill 1234"),
            ("cierra el proceso con pid 4321", "kill 4321"),
            ("termina el proceso 999", "kill 999"),
        ],
        peligroso=True,
        aviso="Vas a cerrar el proceso {pid} (si tenía algo sin guardar, se pierde)",
    ),
    Regla(
        id="sistema.cerrar_programa",
        patrones=[
            "<sistema_cerrar> [a] [proceso|programa|aplicacion|app] {nombre}",
            "<sistema_cerrar> [<todo>] [los] procesos (de|llamados|que se llaman) {nombre}",
            "<borrar> proceso {nombre}",
        ],
        comando=_cerrar_por_nombre,
        descripcion="Cierra todos los procesos con ese nombre (si es un script, los que lo están ejecutando)",
        ejemplos=[
            ("cerrar firefox", "pkill firefox"),
            ("mata el programa gedit", "pkill gedit"),
            ("matar todos los procesos de python3", "pkill python3"),
            ("para servidor.py", "pkill -f servidor.py"),
        ],
        peligroso=True,
        aviso="Vas a cerrar todos los procesos llamados {nombre} (lo que no esté guardado se pierde)",
    ),
    Regla(
        id="sistema.forzar_cierre",
        patrones=[
            "<sistema_cerrar> [a] [proceso|programa|aplicacion|app] [con] [pid|numero|n] {objetivo} <sistema_forzar>",
            "<sistema_cerrar> <sistema_forzar> [a] [proceso|programa|aplicacion|app] [con] [pid|numero|n] {objetivo}",
            "forzar (cierre|cerrar|cerrado|salida) de [proceso|programa|aplicacion|app] [con] [pid|numero|n] {objetivo}",
            "forzar [a] {objetivo} a cerrarse",
        ],
        comando=_forzar_cierre,
        descripcion="Cierra a la fuerza un proceso colgado, por su nombre o su PID (no puede negarse)",
        ejemplos=[
            ("matar el proceso 1234 a la fuerza", "kill -9 1234"),
            ("forzar el cierre de firefox", "pkill -9 firefox"),
            ("cierra a la fuerza el programa gedit", "pkill -9 gedit"),
        ],
        peligroso=True,
        aviso="Vas a cerrar {objetivo} a la fuerza: no podrá guardar nada antes",
    ),
    # ------------------------------------------------------------------
    # Disco y memoria
    # ------------------------------------------------------------------
    Regla(
        id="sistema.disco",
        patrones=[
            "[<ver>|<dime>|<comprobar>] espacio [libre|ocupado|usado|disponible|que queda] (en|de) "
            "(disco|discos|disco duro|<sistema_equipo>)",
            "[<ver>|<dime>|<comprobar>] (espacio en disco|espacio libre|espacio disponible|uso de disco"
            "|estado de disco)",
            "cuanto espacio [libre] (queda|me queda|hay|tengo|libre|disponible) [libre] [en|de] "
            "[disco|disco duro|<sistema_equipo>]",
            "cuanto (disco|espacio) (me queda|queda|tengo|hay) [libre]",
            "cuanto ocupa [el] disco [duro]",
            "<ver> (discos|disco|disco duro)",
            "(esta|tengo) [el] disco lleno",
        ],
        comando="df -h",
        descripcion="Muestra el espacio usado y libre de cada disco, en megas y gigas (fácil de leer)",
        ejemplos=[
            ("cuánto espacio libre me queda", "df -h"),
            ("ver el espacio en disco", "df -h"),
            ("¿tengo el disco lleno?", "df -h"),
        ],
    ),
    Regla(
        id="sistema.memoria",
        patrones=[
            "[<ver>|<dime>|<comprobar>] (memoria|ram|memoria ram) [libre|disponible|usada|ocupada|total"
            "|que queda|que tengo]",
            "(cuanta|que) (memoria|ram|memoria ram) [libre] (tengo|hay|queda|me queda|libre|disponible"
            "|estoy usando|uso|tiene <sistema_equipo>) [libre|disponible]",
            "[<ver>|<dime>|<comprobar>] (uso|consumo) de (memoria|ram|memoria ram)",
        ],
        comando=_segun_sistema("free -h", mac="top -l 1 | grep PhysMem"),
        descripcion="Muestra la memoria RAM total, usada y libre, en megas y gigas (fácil de leer)",
        ejemplos=[
            ("ver la memoria", "free -h"),
            ("cuánta RAM tengo libre", "free -h"),
            ("uso de la memoria", "free -h"),
        ],
    ),
    # ------------------------------------------------------------------
    # El equipo: encendido, usuario, fecha, información
    # ------------------------------------------------------------------
    Regla(
        id="sistema.tiempo_encendido",
        patrones=[
            "cuanto [tiempo|rato] (lleva|llevas|ha estado|esta|tiene) [<sistema_equipo>] <sistema_encendido> "
            "[<sistema_equipo>]",
            "hace cuanto [que] (se encendio|arranco|se arranco|se inicio|se reinicio) [<sistema_equipo>]",
            "hace cuanto [que] (esta|lleva) [<sistema_equipo>] <sistema_encendido> [<sistema_equipo>]",
            "uptime de <sistema_equipo>",
            "desde cuando (esta|lleva) [<sistema_equipo>] <sistema_encendido> [<sistema_equipo>]",
            "[<ver>|<dime>] tiempo (encendido|de actividad|que lleva encendido|sin apagar|sin reiniciar) "
            "[de <sistema_equipo>]",
            "cuando (se encendio|arranco|se arranco|se inicio|se reinicio) [<sistema_equipo>]",
        ],
        comando="uptime",
        descripcion="Dice cuánto tiempo lleva encendido el equipo y su carga media",
        ejemplos=[
            ("cuánto tiempo lleva encendido el ordenador", "uptime"),
            ("desde cuándo está encendido", "uptime"),
        ],
    ),
    Regla(
        id="sistema.quien_soy",
        patrones=[
            "[<dime>] quien soy [yo]",
            "(que|cual|con que) usuario (soy|tengo|uso|estoy usando|es el mio|estoy|he entrado|entre)",
            "[<ver>|<dime>] (usuario|nombre de usuario) [actual]",
        ],
        comando="whoami",
        descripcion="Dice con qué usuario estás trabajando",
        ejemplos=[
            ("quién soy", "whoami"),
            ("con qué usuario estoy", "whoami"),
            ("dime mi nombre de usuario", "whoami"),
        ],
    ),
    Regla(
        id="sistema.id_usuario",
        patrones=[
            "(<ver>|<dime>) (id|uid|identificador|numero) de usuario",
            "(<ver>|<dime>) (id|uid|identificador)",
            "mi (id|uid) [de usuario]",
            "que (id|uid) tengo",
            "[<ver>|<dime>] (informacion|info|datos) de usuario",
            "<ver> usuario y grupos",
        ],
        comando="id",
        descripcion="Muestra tu número de usuario (uid), tu grupo principal (gid) y tus grupos",
        ejemplos=[
            ("ver mi id de usuario", "id"),
            ("qué uid tengo", "id"),
        ],
    ),
    Regla(
        id="sistema.grupos",
        patrones=[
            "(a|en|de) que grupos (pertenezco|estoy|soy|formo parte)",
            "que grupos tengo",
            "(<ver>|<dime>) grupos [de usuario]",
            "mis grupos",
        ],
        comando="groups",
        descripcion="Lista los grupos a los que perteneces (dan permisos extra, como hacer de administrador)",
        ejemplos=[
            ("a qué grupos pertenezco", "groups"),
            ("ver mis grupos", "groups"),
        ],
    ),
    Regla(
        id="sistema.conectados",
        patrones=[
            "quien [mas] (esta|hay) (conectado|conectada|dentro|en el sistema|en el equipo|en el ordenador"
            "|en el servidor|en la maquina)",
            "quienes (estan|hay) (conectados|dentro|en el sistema|en el servidor)",
            "(que|cuantos) usuarios (estan|hay) (conectados|dentro|en el sistema|en el servidor|activos)",
            "<ver> usuarios (conectados|activos|dentro|en el sistema)",
        ],
        comando="who",
        descripcion="Muestra qué usuarios tienen una sesión abierta en el equipo",
        ejemplos=[
            ("quién está conectado", "who"),
            ("ver los usuarios conectados", "who"),
        ],
    ),
    Regla(
        id="sistema.fecha",
        patrones=[
            "[<dime>] que (hora|dia|fecha) (es|tienes) [hoy|ahora]",
            "[<dime>] que dia estamos [hoy]",
            "[<dime>] (a que|en que) (dia|fecha|mes|ano) estamos [hoy]",
            "[<dime>] a cuantos estamos [hoy]",
            "[<ver>|<dime>] (hora|fecha|fecha y hora|hora y fecha|fecha de hoy) [actual|de hoy]",
        ],
        comando="date",
        descripcion="Muestra la fecha y la hora actuales",
        ejemplos=[
            ("qué hora es", "date"),
            ("qué día es hoy", "date"),
            ("dime la fecha", "date"),
        ],
    ),
    Regla(
        id="sistema.calendario",
        patrones=[
            "[<ver>] calendario [de mes|actual]",
            "[<ver>] calendario de [ano] {anio:num}",
            "calendario {anio:num}",
        ],
        comando="cal {anio}",
        descripcion="Muestra el calendario del mes actual, o el de todo un año si dices cuál (como 2030)",
        ejemplos=[
            ("ver el calendario", "cal"),
            ("calendario de 2030", "cal 2030"),
        ],
    ),
    Regla(
        id="sistema.calendario_anio",
        patrones=[
            "[<ver>] calendario de [todo] ano [entero|completo|actual]",
            "[<ver>] calendario (anual|completo|entero)",
        ],
        comando="cal -y",
        descripcion="Muestra el calendario de todo el año actual",
        ejemplos=[
            ("ver el calendario de este año", "cal -y"),
            ("calendario del año entero", "cal -y"),
        ],
    ),
    Regla(
        id="sistema.info",
        patrones=[
            "[<ver>|<dime>] (informacion|info|datos) de (sistema|kernel|nucleo|equipo|ordenador)",
            "[<ver>|<dime>] version de (kernel|nucleo)",
            "que (kernel|nucleo|version de kernel) (tengo|uso|hay|tiene <sistema_equipo>)",
        ],
        comando="uname -a",
        descripcion="Muestra el sistema, el kernel y su versión, el nombre del equipo y la arquitectura",
        ejemplos=[
            ("información del sistema", "uname -a"),
            ("qué kernel tengo", "uname -a"),
            ("ver la versión del kernel", "uname -a"),
        ],
    ),
    Regla(
        id="sistema.version_so",
        patrones=[
            "que <sistema_so> (tengo|uso|es|hay|estoy usando|tiene <sistema_equipo>|lleva <sistema_equipo>)",
            "que version de <sistema_so> (tengo|uso|es|hay|estoy usando|tiene <sistema_equipo>)",
            "[<ver>|<dime>] (version|nombre) de <sistema_so>",
            "[<ver>|<dime>] (sistema operativo|distribucion|distro)",
        ],
        comando=_segun_sistema("cat /etc/os-release", mac="sw_vers", termux="termux-info"),
        descripcion="Muestra el nombre y la versión de tu sistema operativo (la distribución)",
        ejemplos=[
            ("qué versión de Linux tengo", "cat /etc/os-release"),
            ("qué sistema operativo tengo", "cat /etc/os-release"),
            ("ver la distribución", "cat /etc/os-release"),
        ],
    ),
    Regla(
        id="sistema.nombre_equipo",
        patrones=[
            "[<ver>|<dime>] nombre de (<sistema_equipo>|host|hostname)",
            "que nombre tiene [el] (<sistema_equipo>|host)",
            "(<ver>|<dime>) hostname",
        ],
        comando="hostname",
        descripcion="Muestra el nombre del equipo, el que lo identifica en la red",
        ejemplos=[
            ("dime el nombre del equipo", "hostname"),
            ("qué nombre tiene mi ordenador", "hostname"),
        ],
    ),
    Regla(
        id="sistema.cpu",
        patrones=[
            "[<ver>|<dime>] (informacion|info|datos|modelo) de (cpu|procesador)",
            "(<ver>|<dime>) (cpu|procesador)",
            "que (cpu|procesador) (tengo|tiene <sistema_equipo>|hay|uso|lleva <sistema_equipo>|es)",
            "(cpu|procesador)",
        ],
        comando=_segun_sistema("lscpu", mac="sysctl -n machdep.cpu.brand_string"),
        descripcion="Muestra el modelo de procesador, sus núcleos y su arquitectura",
        ejemplos=[
            ("qué procesador tengo", "lscpu"),
            ("información de la CPU", "lscpu"),
        ],
    ),
    Regla(
        id="sistema.nucleos",
        patrones=[
            "cuantos (nucleos|cores|hilos|procesadores|cpus|cpu) (tengo|hay|tiene <sistema_equipo>"
            "|tiene procesador|tiene cpu)",
            "[<ver>|<dime>] numero de (nucleos|cores|hilos|procesadores|cpus)",
            "(<ver>|<dime>) (nucleos|cores|hilos)",
        ],
        comando=_segun_sistema("nproc", mac="sysctl -n hw.ncpu"),
        descripcion="Dice cuántos núcleos de procesador puedes usar",
        ejemplos=[
            ("cuántos núcleos tengo", "nproc"),
            ("dime el número de núcleos", "nproc"),
        ],
    ),
    Regla(
        id="sistema.arquitectura",
        patrones=[
            "[<ver>|<dime>] arquitectura [de] [<sistema_equipo>|procesador|cpu]",
            "que arquitectura (tengo|tiene <sistema_equipo>|es|uso|tiene procesador)",
        ],
        comando="uname -m",
        descripcion="Muestra la arquitectura del procesador: x86_64 (PC normal), aarch64 o arm64 (ARM)",
        ejemplos=[
            ("qué arquitectura tengo", "uname -m"),
            ("ver la arquitectura del procesador", "uname -m"),
        ],
    ),
    # ------------------------------------------------------------------
    # Variables de entorno
    # ------------------------------------------------------------------
    Regla(
        id="sistema.variables",
        patrones=[
            "<ver> [<todo>] variables [de entorno|del entorno|del sistema|de sistema|de terminal|de sesion|que hay]",
            "que variables (hay|tengo) [definidas|de entorno]",
            "(variables de entorno|variables del sistema)",
            "<ver> entorno",
        ],
        comando="env",
        descripcion="Lista todas las variables de entorno con su valor, una por línea",
        ejemplos=[
            ("ver las variables de entorno", "env"),
            ("muestra todas las variables", "env"),
        ],
    ),
    Regla(
        id="sistema.ver_variable",
        patrones=[
            "[<ver>|<dime>] [valor de] variable [de entorno] {nombre}",
            "[<ver>|<dime>] valor de {nombre}",
            "(cuanto|que) vale [la] variable {nombre}",
            "cuanto vale {posible}",
            "que (contiene|tiene|hay en|guarda) [la] variable {nombre}",
        ],
        comando=_ver_variable,
        descripcion="Muestra el valor de una variable de entorno",
        ejemplos=[
            ("ver la variable HOME", 'echo "$HOME"'),
            ("cuánto vale la variable EDITOR", 'echo "$EDITOR"'),
            ("dime el valor de USER", 'echo "$USER"'),
        ],
    ),
    Regla(
        id="sistema.path",
        patrones=[
            "(<ver>|<dime>) (path|contenido de path|valor de path)",
            "(donde|en que carpetas) (busca|buscan|mira) [la] [terminal|bash|sistema] (programas|comandos"
            "|ejecutables) [la terminal|bash|el sistema]",
            "path",
        ],
        comando='echo "$PATH"',
        descripcion="Muestra las carpetas donde la terminal busca los programas (separadas por dos puntos)",
        ejemplos=[
            ("ver el PATH", 'echo "$PATH"'),
            ("dónde busca los programas la terminal", 'echo "$PATH"'),
        ],
    ),
    Regla(
        id="sistema.crear_variable",
        patrones=[
            "<crear> variable [de entorno] {nombre} (con valor|con|igual a|=|que valga|que sea) {valor*}",
            "(definir|define|defina|establecer|establece|establezca|asignar|asigna|asigne|exportar|exporta"
            "|exporte|fijar|fija) variable [de entorno] {nombre} (con valor|con|igual a|=|a|como|en"
            "|que valga|que sea) {valor*}",
            "(poner|pon|ponga|cambiar|cambia|cambie) [el valor de] variable [de entorno] {nombre} (a|en"
            "|con valor|como|igual a|=) {valor*}",
            "<escribir> {valor*} en [la] variable {nombre}",
            "variable {nombre} (valga|sea|vale|igual a|=) {valor*}",
            "(<crear>|definir|define|defina|exportar|exporta|exporte) variable [de entorno] {asignacion}",
        ],
        comando=_exportar,
        descripcion="Crea una variable de entorno para esta sesión (la verán los programas que abras)",
        ejemplos=[
            ("crear la variable EDITOR con valor nano", "export EDITOR=nano"),
            ('define la variable SALUDO como "hola mundo"', "export SALUDO='hola mundo'"),
            ("guarda 5 en la variable INTENTOS", "export INTENTOS=5"),
            ("crea la variable MODO=pruebas", "export MODO=pruebas"),
        ],
    ),
    Regla(
        id="sistema.anadir_path",
        patrones=[
            "<anadir> [<carpeta>] {ruta} (a|en) [variable] path",
            "<anadir> (a|en) [variable] path [<carpeta>] {ruta}",
            "<escribir> [<carpeta>] {ruta} en [el] path",
        ],
        comando=_anadir_path,
        descripcion="Añade una carpeta al PATH en esta sesión: sus programas se podrán usar por nombre",
        ejemplos=[
            ("añadir la carpeta bin al PATH", 'export PATH="$PATH:$HOME/bin"'),
            ("agrega la carpeta scripts al path", 'export PATH="$PATH:$HOME/scripts"'),
            ("añade /opt/programa/bin al path", 'export PATH="$PATH:/opt/programa/bin"'),
        ],
    ),
    Regla(
        id="sistema.borrar_variable",
        patrones=[
            "<borrar> variable [de entorno] {nombre}",
        ],
        comando=_borrar_variable,
        descripcion="Borra una variable de entorno de esta sesión",
        ejemplos=[
            ("borrar la variable SALUDO", "unset SALUDO"),
            ("elimina la variable de entorno PROXY", "unset PROXY"),
        ],
        peligroso=_variable_vital,
        aviso="Vas a borrar la variable {nombre}: muchos programas dejarán de funcionar en esta sesión",
    ),
    # ------------------------------------------------------------------
    # Pantalla, apagar, esperar
    # ------------------------------------------------------------------
    Regla(
        id="sistema.limpiar",
        patrones=[
            "(limpiar|limpia|limpie|limpiame|limpio|despejar|despeja|despeje) (pantalla|terminal|consola)",
            "<borrar> [<todo>] [lo de] (pantalla|terminal|consola)",
            "(limpiar|limpia|limpie|limpiame)",
        ],
        comando="clear",
        descripcion="Limpia la pantalla de la terminal (atajo de teclado: Ctrl+L)",
        ejemplos=[
            ("limpiar pantalla", "clear"),
            ("limpia la terminal", "clear"),
            ("borra la pantalla", "clear"),
        ],
    ),
    Regla(
        id="sistema.apagar",
        patrones=[
            "(apagar|apaga|apague|apagame|apagalo|apagala|apago) [<sistema_equipo>] [ahora|ya|ahora mismo|ya mismo]",
            "(apagar|apaga|apague|apago) [<sistema_equipo>] (en|dentro de) {minutos:num} (minutos|minuto|min)",
            "(apagar|apaga|apague|apago) [<sistema_equipo>] (en|dentro de) {horas:num} (horas|hora)",
            "(programar|programa|programe) [el] apagado [de <sistema_equipo>] (en|dentro de|para dentro de) "
            "{minutos:num} (minutos|minuto|min)",
        ],
        comando=_apagar,
        descripcion="Apaga el equipo ahora mismo o dentro del tiempo que digas (por ejemplo, en 10 minutos)",
        ejemplos=[
            ("apagar el ordenador", "sudo shutdown -h now"),
            ("apaga el equipo en 10 minutos", "sudo shutdown -h +10"),
            ("apagar dentro de una hora", "sudo shutdown -h +60"),
        ],
        peligroso=True,
        aviso="Vas a apagar el equipo: guarda antes todo lo que tengas abierto",
    ),
    Regla(
        id="sistema.cancelar_apagado",
        patrones=[
            "(cancelar|cancela|cancele|anular|anula|anule) [el] (apagado|reinicio) [programado] [de <sistema_equipo>]",
            "no (apagues|apague|reinicies|reinicie) [<sistema_equipo>]",
        ],
        comando=_cancelar_apagado,
        descripcion="Cancela un apagado o reinicio programado",
        ejemplos=[
            ("cancelar el apagado", "sudo shutdown -c"),
            ("no apagues el ordenador", "sudo shutdown -c"),
        ],
    ),
    Regla(
        id="sistema.reiniciar",
        patrones=[
            "(reiniciar|reinicia|reinicie|reiniciame|reinicialo|reiniciala|reinicio|resetear|resetea|resetee) [<sistema_equipo>] "
            "[ahora|ya|ahora mismo|ya mismo]",
            "(reiniciar|reinicia|reinicie|reinicio) [<sistema_equipo>] (en|dentro de) {minutos:num} (minutos|minuto|min)",
        ],
        comando=_reiniciar,
        descripcion="Reinicia el equipo ahora mismo o dentro de los minutos que digas (por ejemplo, en 5)",
        ejemplos=[
            ("reiniciar el ordenador", "sudo reboot"),
            ("reinicia el equipo en 5 minutos", "sudo shutdown -r +5"),
        ],
        peligroso=True,
        aviso="Vas a reiniciar el equipo: guarda antes todo lo que tengas abierto",
    ),
    Regla(
        id="sistema.esperar",
        patrones=[
            "<sistema_esperar> [durante|de] {segundos:num} (segundos|segundo|seg|s)",
            "<sistema_esperar> [durante|de] {minutos:num} (minutos|minuto|min)",
            "<sistema_esperar> [durante|de] {horas:num} (horas|hora)",
            "<sistema_esperar> {segundos:num}",
        ],
        comando=_esperar,
        descripcion="Espera sin hacer nada durante el tiempo que digas (útil entre una orden y otra)",
        ejemplos=[
            ("esperar 5 segundos", "sleep 5"),
            ("espera dos minutos", "sleep 120"),
        ],
    ),
    # ------------------------------------------------------------------
    # Programas y ayuda de comandos
    # ------------------------------------------------------------------
    Regla(
        id="sistema.donde_esta",
        patrones=[
            "donde (esta|se encuentra|vive) [el] (programa|comando|ejecutable) {programa}",
            "donde (esta|se) instalado [el] [programa|comando|ejecutable] {programa}",
            "en que carpeta (esta|se encuentra) [el] (programa|comando|ejecutable) {programa}",
            "(ruta|carpeta) de (programa|comando|ejecutable) {programa}",
            "que ruta tiene [el] (programa|comando|ejecutable) {programa}",
        ],
        comando=_donde_esta,
        descripcion="Dice en qué carpeta está instalado un programa",
        ejemplos=[
            ("dónde está instalado python3", "which python3"),
            ("dónde está el comando ls", "which ls"),
        ],
    ),
    Regla(
        id="sistema.manual",
        patrones=[
            "[<ver>|<abrir>|<leer>] manual de [comando|programa] {comando}",
            "[<ver>|<abrir>|<leer>] (documentacion|pagina de manual|pagina del manual) de [comando|programa] {comando}",
        ],
        comando=_manual,
        descripcion="Abre el manual de un comando (flechas para moverte, / para buscar, q para salir)",
        ejemplos=[
            ("ver el manual de ls", "man ls"),
            ("abre el manual del comando grep", "man grep"),
        ],
    ),
    Regla(
        id="sistema.ayuda_rapida",
        patrones=[
            "[<ver>|<dime>] opciones de [comando|programa] {comando...}",
            "que opciones tiene [el] [comando|programa] {comando...}",
            "<ver> ayuda de [comando|programa] {comando...}",
            "(chuleta|resumen) de [comando|programa] {comando...}",
        ],
        comando=_ayuda_rapida,
        descripcion="Muestra la ayuda rápida de un comando y sus opciones",
        ejemplos=[
            ("ver las opciones de ls", "ls --help"),
            ("ver la ayuda de grep", "grep --help"),
            ("qué opciones tiene git commit", "git commit --help"),
        ],
    ),
    # ------------------------------------------------------------------
    # Servicios (systemd, solo Linux)
    # ------------------------------------------------------------------
    Regla(
        id="sistema.servicios",
        patrones=[
            "<ver> [<todo>] servicios [activos|del sistema|en marcha|que hay|instalados|que estan activos]",
            "que servicios (hay|tengo|estan activos|estan en marcha|estan funcionando)",
            "(lista|listado) de servicios [activos|del sistema|en marcha|instalados]",
            "servicios [activos|del sistema|en marcha|instalados]",
        ],
        comando=_systemctl("list-units --type=service", con_sudo=False),
        descripcion="Lista los servicios del sistema y si están activos",
        ejemplos=[
            ("ver los servicios", "systemctl list-units --type=service"),
            ("qué servicios están activos", "systemctl list-units --type=service"),
        ],
    ),
    Regla(
        id="sistema.servicio_estado",
        patrones=[
            "[<ver>|<dime>|<comprobar>] estado de [el] servicio {servicio}",
            "(<ver>|<comprobar>) [el] servicio {servicio}",
            "(esta|sigue) [el] servicio {servicio} (activo|funcionando|en marcha|encendido|corriendo|arrancado)",
            "(esta|sigue) (activo|funcionando|en marcha|encendido|corriendo|arrancado) [el] servicio {servicio}",
        ],
        comando=_systemctl("status", con_sudo=False),
        descripcion="Muestra si un servicio está activo y sus últimos mensajes",
        ejemplos=[
            ("ver el estado del servicio ssh", "systemctl status ssh"),
            ("¿está activo el servicio nginx?", "systemctl status nginx"),
        ],
    ),
    Regla(
        id="sistema.servicio_iniciar",
        patrones=[
            "<sistema_servicio_on> [el] servicio {servicio}",
        ],
        comando=_systemctl("start", con_sudo=True),
        descripcion="Arranca un servicio del sistema (puede pedirte tu contraseña)",
        ejemplos=[
            ("iniciar el servicio ssh", "sudo systemctl start ssh"),
            ("arranca el servicio nginx", "sudo systemctl start nginx"),
        ],
    ),
    Regla(
        id="sistema.servicio_parar",
        patrones=[
            "(<sistema_cerrar>|apagar|apaga|apague|desactivar|desactiva|desactive) [el] servicio {servicio}",
        ],
        comando=_systemctl("stop", con_sudo=True),
        descripcion="Detiene un servicio del sistema (puede pedirte tu contraseña)",
        ejemplos=[
            ("parar el servicio nginx", "sudo systemctl stop nginx"),
            ("detén el servicio apache2", "sudo systemctl stop apache2"),
        ],
        peligroso=True,
        aviso="Vas a detener el servicio {servicio}: dejará de funcionar hasta que lo vuelvas a iniciar",
    ),
    Regla(
        id="sistema.servicio_reiniciar",
        patrones=[
            "(reiniciar|reinicia|reinicie|reinicio|resetear|resetea) [el] servicio {servicio}",
        ],
        comando=_systemctl("restart", con_sudo=True),
        descripcion="Reinicia un servicio, por ejemplo después de cambiar su configuración",
        ejemplos=[
            ("reiniciar el servicio nginx", "sudo systemctl restart nginx"),
            ("reinicia el servicio ssh", "sudo systemctl restart ssh"),
        ],
        peligroso=True,
        aviso="Vas a reiniciar el servicio {servicio}: dejará de responder unos segundos",
    ),
    Regla(
        id="sistema.servicio_habilitar",
        patrones=[
            "(habilitar|habilita|habilite) [el] servicio {servicio} [<sistema_al_inicio>] [<sistema_equipo>]",
            "<sistema_servicio_on> [el] servicio {servicio} <sistema_al_inicio> [<sistema_equipo>]",
        ],
        comando=_systemctl("enable", con_sudo=True),
        descripcion="Hace que un servicio arranque solo cada vez que se enciende el equipo",
        ejemplos=[
            ("habilitar el servicio ssh", "sudo systemctl enable ssh"),
            ("activa el servicio nginx al arrancar", "sudo systemctl enable nginx"),
        ],
    ),
    Regla(
        id="sistema.servicio_deshabilitar",
        patrones=[
            "(deshabilitar|deshabilita|deshabilite) [el] servicio {servicio} [<sistema_al_inicio>]",
            "(desactivar|desactiva|desactive|quitar|quita|quite) [el] servicio {servicio} "
            "(de inicio|de arranque|<sistema_al_inicio>)",
        ],
        comando=_systemctl("disable", con_sudo=True),
        descripcion="Evita que un servicio arranque solo al encender el equipo",
        ejemplos=[
            ("deshabilitar el servicio bluetooth", "sudo systemctl disable bluetooth"),
            ("quita el servicio cups del arranque", "sudo systemctl disable cups"),
        ],
        peligroso=True,
        aviso="El servicio {servicio} ya no arrancará al encender el equipo (si es el de acceso remoto "
        "de un servidor, podrías quedarte fuera)",
    ),
    # ------------------------------------------------------------------
    # Contraseña
    # ------------------------------------------------------------------
    Regla(
        id="sistema.contrasena",
        patrones=[
            "(cambiar|cambia|cambie|cambiame|cambio|poner|pon|ponme|establecer|establece) "
            "(contrasena|clave|password|contrasena de usuario) [nueva]",
            "(nueva contrasena|cambio de contrasena|contrasena nueva)",
        ],
        comando="passwd",
        descripcion="Cambia tu contraseña: pide la actual y la nueva (no se ve nada al escribirlas)",
        ejemplos=[
            ("cambiar mi contraseña", "passwd"),
            ("cambia la clave", "passwd"),
        ],
    ),
]
