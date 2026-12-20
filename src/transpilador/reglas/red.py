"""Reglas de la categoría «Red e internet».

Solo diagnóstico de la red propia y clientes de siempre: tu IP (local y
pública), ping, descargar con curl o wget, ver una página o sus cabeceras,
DNS (nslookup), interfaces, puertos que escuchan en ESTE equipo (ss, lsof),
conexiones activas, redes wifi cercanas, ssh, scp, traceroute y un servidor
web rápido para compartir una carpeta (python3 -m http.server).
"""

from __future__ import annotations

import os
import re
import shlex
from typing import Any, Dict, List
from urllib.parse import urlsplit

from ..citar import citar_ruta
from ..contexto import Contexto
from ..motor import Arg, ErrorTraduccion, Regla, definir_macros
from ..normalizar import normalizar

CATEGORIA = "red"
TITULO = "Red e internet"
DESCRIPCION = "Tu IP, comprobar la conexión, descargar archivos, ver páginas y conectar por SSH."

definir_macros(
    {
        # Aparatos de la red local: "la ip de mi ordenador", "qué ip tiene el móvil".
        "red_equipo": [
            "ordenador", "equipo", "pc", "computadora", "computador", "maquina",
            "portatil", "movil", "telefono", "mac",
        ],
        "red_lanzar": [
            "hacer", "haz", "hazme", "hazle", "haga", "lanzar", "lanza", "lance",
            "enviar", "envia", "envie", "mandar", "manda", "mande", "tirar", "tira",
        ],
        "red_conectar": [
            "conectar", "conecta", "conecte", "conectarme", "conectame", "conectate",
            "conectarse", "conectarnos", "entrar", "entra", "entre", "acceder",
            "accede", "acceda",
        ],
        "red_ssh": ["por ssh", "con ssh", "via ssh", "mediante ssh", "usando ssh"],
        "red_scp": [
            "por ssh", "con ssh", "via ssh", "mediante ssh", "usando ssh", "por scp",
            "con scp", "usando scp",
        ],
        "red_publica": [
            "publica", "externa", "de internet", "en internet", "real", "de fuera",
            "hacia fuera",
        ],
        "red_web": [
            "pagina", "pagina web", "web", "sitio", "sitio web", "url", "enlace", "link",
        ],
        "red_enviar": [
            "subir", "sube", "suba", "subeme", "enviar", "envia", "envie", "enviame",
            "mandar", "manda", "mande", "pasar", "pasa", "pase",
        ],
        "red_servidor_on": [
            "levantar", "levanta", "levante", "montar", "monta", "monte", "encender",
            "enciende", "encienda", "poner", "pon", "ponga",
        ],
    }
)


# ---------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------

_RE_ESQUEMA = re.compile(r"([A-Za-z][A-Za-z0-9+.\-]*)://")
_ESQUEMAS = frozenset({"http", "https", "ftp", "ftps"})
# usuario@equipo:ruta o equipo:ruta (la forma de scp)
_RE_REMOTO = re.compile(r"(?:[^@/\s:]+@)?[^@/\s:]+:")
_RE_NOMBRE_HOST = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9_.\-]*[A-Za-z0-9])?")
_RE_IPV6 = re.compile(r"[0-9A-Fa-f:]*:[0-9A-Fa-f:.]*(?:%\w+)?")
_RE_DOMINIO = re.compile(r"[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+(?::\d+)?(?:[/?#]\S*)?")
_RE_LOCAL = re.compile(r"(?:localhost|\d{1,3}(?:\.\d{1,3}){3})(?::\d+)?(?:[/?#]\S*)?")
_RE_DESTINO_SSH = re.compile(r"(?:[\w.\-]+@)?[\w.\-]+")
# Caracteres de una URL que bash no interpreta (sin ? * [ ] & # ! $ ...).
_URL_SEGURA = re.compile(r"[A-Za-z0-9\-._~:/@%+=,]+")

# Terminaciones que son extensiones de archivo, no dominios: "foto.jpg" no es una web.
_EXTENSIONES = frozenset(
    """jpg jpeg png gif webp svg bmp txt md pdf doc docx odt xls xlsx csv json xml
    yml yaml html htm py sh js ts c h cpp java rb go rs php zip tar gz tgz bz2 xz
    7z rar mp3 mp4 mkv avi mov wav ogg iso deb rpm exe apk log conf cfg ini""".split()
)


def _citar_url(url: str) -> str:
    """Las URL con ? & # * ... van entre comillas para que bash no las toque."""
    if _URL_SEGURA.fullmatch(url):
        return url
    return shlex.quote(url)


def _url(valor: Any) -> str:
    """Comprueba que ``valor`` es una dirección web y le pone https:// si falta."""
    texto = str(valor).strip()
    m = _RE_ESQUEMA.match(texto)
    if m:
        if m.group(1).lower() not in _ESQUEMAS:
            raise ErrorTraduccion("Solo sé descargar direcciones http://, https:// o ftp://, no «%s»." % texto)
        return texto
    if _RE_REMOTO.match(texto) and "@" in texto.split(":", 1)[0]:
        raise ErrorTraduccion(
            "«%s» es un archivo de otro equipo. Para traerlo aquí, escribe: descargar %s por SSH" % (texto, texto)
        )
    if _RE_LOCAL.fullmatch(texto):
        return "http://" + texto
    if _RE_DOMINIO.fullmatch(texto) and not texto.startswith("-"):
        dominio = re.split(r"[:/?#]", texto, maxsplit=1)[0]
        extension = dominio.rsplit(".", 1)[-1].lower()
        if extension not in _EXTENSIONES and not extension.isdigit():
            return "https://" + texto
    raise ErrorTraduccion(
        "«%s» no parece una dirección web. Necesito la dirección completa, por ejemplo: "
        "https://ejemplo.com/foto.jpg" % texto
    )


def _host(valor: Any, que: str = "equipo") -> str:
    """El nombre o la IP de un equipo, aunque venga dentro de una URL."""
    texto = str(valor).strip()
    if _RE_ESQUEMA.match(texto):
        texto = urlsplit(texto).hostname or ""
    else:
        texto = texto.split("/", 1)[0]
        if "@" in texto:
            texto = texto.rsplit("@", 1)[1]
        if texto.count(":") == 1:  # google.com:443 (no una IPv6)
            texto = texto.split(":", 1)[0]
    texto = texto.strip("[]")
    if texto and not texto.startswith("-"):
        if _RE_NOMBRE_HOST.fullmatch(texto) or _RE_IPV6.fullmatch(texto):
            return texto
    raise ErrorTraduccion(
        "«%s» no parece el nombre ni la IP de un %s (por ejemplo: google.com o 192.168.1.1)." % (valor, que)
    )


def _puerto(numero: int) -> int:
    if not 1 <= numero <= 65535:
        raise ErrorTraduccion("Los puertos van del 1 al 65535 (%d no vale)." % numero)
    return numero


def _sin_termux(ctx: Contexto, que: str) -> None:
    if ctx.sistema == "termux":
        raise ErrorTraduccion(
            "Android no deja ver %s desde Termux sin permisos de administrador (es una protección del sistema)." % que
        )


# -- generadores ---------------------------------------------------------------


def _ip_local(v: Dict[str, Any], ctx: Contexto) -> str:
    if ctx.sistema == "mac":
        return "ipconfig getifaddr en0"
    if ctx.sistema == "termux":
        return "ifconfig"
    return "hostname -I"


def _interfaces(v: Dict[str, Any], ctx: Contexto) -> str:
    if ctx.sistema in ("mac", "termux"):
        return "ifconfig"
    return "ip addr"


def _puerta_enlace(v: Dict[str, Any], ctx: Contexto) -> str:
    if ctx.sistema == "mac":
        return "route -n get default"
    return "ip route"


def _ping(v: Dict[str, Any], ctx: Contexto) -> str:
    veces = v.get("n", 4)
    if veces < 1:
        raise ErrorTraduccion("Hay que probar al menos una vez.")
    clave = normalizar(str(v["host"]))
    if clave == "internet":
        host = "google.com"  # "haz ping a internet"
    elif clave in ("router", "ruter", "enrutador", "modem", "gateway"):
        raise ErrorTraduccion(
            "Necesito la IP del router. Escribe «ver la puerta de enlace» (es la IP que sale junto a "
            "«default via» o «gateway») y luego, por ejemplo: comprueba si responde 192.168.1.1"
        )
    else:
        host = _host(v["host"])
    return "ping -c %d %s" % (veces, host)


def _url_descarga(valor: Any) -> str:
    """Como _url, pero "descargar vlc" explica cómo se instala un programa."""
    texto = str(valor).strip()
    if re.fullmatch(r"[A-Za-z][\w\-+]*", texto) and normalizar(texto) != "localhost":
        raise ErrorTraduccion(
            "«%s» no es una dirección web. Si es un programa, para instalarlo escribe: instalar %s. "
            "Para descargar un archivo necesito su dirección, por ejemplo: "
            "descargar https://ejemplo.com/foto.jpg" % (texto, texto)
        )
    return _url(texto)


def _descargar(v: Dict[str, Any], ctx: Contexto) -> str:
    url = _url_descarga(v["url"])
    partes = urlsplit(url)
    if partes.path.endswith(".git"):
        raise ErrorTraduccion(
            "Eso es un repositorio de git: para descargarlo entero, escribe: descargar el repositorio %s" % url
        )
    if "nombre" in v:
        return "curl -L -o %s %s" % (citar_ruta(v["nombre"]), _citar_url(url))
    nombre = os.path.basename(partes.path)
    if not nombre:  # https://ejemplo.com/ no tiene nombre de archivo
        return "curl -L -o index.html %s" % _citar_url(url)
    if partes.query or partes.fragment:  # que el archivo no se llame "foto.jpg?size=2"
        return "curl -L -o %s %s" % (citar_ruta(Arg(nombre)), _citar_url(url))
    return "curl -LO %s" % _citar_url(url)


def _descargar_wget(v: Dict[str, Any], ctx: Contexto) -> str:
    return "wget %s" % _citar_url(_url_descarga(v["url"]))


def _ver_pagina(v: Dict[str, Any], ctx: Contexto) -> str:
    return "curl -L %s" % _citar_url(_url(v["url"]))


def _cabeceras(v: Dict[str, Any], ctx: Contexto) -> str:
    texto = str(v["url"]).strip()
    if re.fullmatch(r"[A-Za-z][\w\-]*", texto) and normalizar(texto) != "localhost":
        # "¿funciona python?": seguramente es un programa, no una web.
        raise ErrorTraduccion(
            "«%s» no parece una dirección web (por ejemplo: ejemplo.com). Si es un programa, "
            "prueba: dónde está el programa %s" % (texto, texto)
        )
    return "curl -I %s" % _citar_url(_url(texto))


def _dns(v: Dict[str, Any], ctx: Contexto) -> str:
    return "nslookup %s" % _host(v["dominio"], "dominio")


def _traceroute(v: Dict[str, Any], ctx: Contexto) -> str:
    return "traceroute %s" % _host(v["host"])


def _puertos(v: Dict[str, Any], ctx: Contexto) -> str:
    _sin_termux(ctx, "los puertos abiertos")
    if ctx.sistema == "mac":
        return "lsof -iTCP -sTCP:LISTEN -n -P"
    return "ss -tuln"


def _puerto_en_uso(v: Dict[str, Any], ctx: Contexto) -> str:
    _sin_termux(ctx, "qué programa usa un puerto")
    return "%slsof -i :%d" % (ctx.sudo, _puerto(v["puerto"]))


def _conexiones(v: Dict[str, Any], ctx: Contexto) -> str:
    _sin_termux(ctx, "las conexiones de otras apps")
    if ctx.sistema == "mac":
        return "lsof -i -n -P"
    return "ss -tun"


def _wifi(v: Dict[str, Any], ctx: Contexto) -> str:
    if ctx.sistema == "termux":
        raise ErrorTraduccion("En Termux no puedo ver las redes wifi: Android solo lo permite con la app Termux:API.")
    if ctx.sistema == "mac":
        return "system_profiler SPAirPortDataType"
    return "nmcli device wifi list"


def _ssh(v: Dict[str, Any], ctx: Contexto) -> str:
    destino = str(v.get("destino", "")).strip()
    if normalizar(destino) in ("", "servidor", "equipo", "ordenador", "maquina", "pc"):
        raise ErrorTraduccion(
            "¿A qué equipo? Escribe usuario@equipo, por ejemplo: conectar por SSH a pi@192.168.1.50"
        )
    if destino.startswith("-") or not _RE_DESTINO_SSH.fullmatch(destino):
        raise ErrorTraduccion(
            "«%s» no parece un equipo al que conectarse. Se escribe usuario@equipo, "
            "por ejemplo: pi@192.168.1.50" % destino
        )
    if "puerto" in v:
        return "ssh -p %d %s" % (_puerto(v["puerto"]), destino)
    return "ssh %s" % destino


def _scp(v: Dict[str, Any], ctx: Contexto) -> str:
    recursivo = "carpeta" in v
    valor_origen = v["carpeta"] if recursivo else v["origen"]
    valor_destino = v.get("destino", Arg("."))
    origen = str(valor_origen).strip()
    destino = str(valor_destino).strip()
    if not (_RE_REMOTO.match(origen) or _RE_REMOTO.match(destino)):
        # "a pi@192.168.1.50" sin ":" sería una copia local: se copia a su carpeta personal.
        if "@" in destino:
            destino += ":"
        elif "@" in origen:
            origen += ":"
        else:
            raise ErrorTraduccion(
                "Para copiar a otro equipo, dime cuál así: usuario@equipo:/carpeta "
                "(por ejemplo: copiar notas.txt a pi@192.168.1.50:/tmp por SSH)."
            )
    partes = ["scp"]
    if recursivo:
        partes.append("-r")
    partes.append(citar_ruta(Arg(origen, citado=getattr(valor_origen, "citado", False))))
    partes.append(citar_ruta(Arg(destino, citado=getattr(valor_destino, "citado", False))))
    return " ".join(partes)


def _carpeta_servida(v: Dict[str, Any], ctx: Contexto) -> str:
    carpeta = str(v.get("carpeta", "."))
    if carpeta == "~" or carpeta.startswith("~/"):
        carpeta = ctx.home + carpeta[1:]
    return os.path.normpath(os.path.join(ctx.cwd, carpeta))


def _servidor_web(v: Dict[str, Any], ctx: Contexto) -> str:
    partes = ["python3 -m http.server", str(_puerto(v.get("puerto", 8000)))]
    if "carpeta" in v:
        partes.append("--directory %s" % citar_ruta(v["carpeta"]))
    return " ".join(partes)


def _comparte_demasiado(v: Dict[str, Any], ctx: Contexto) -> bool:
    """Compartir tu carpeta personal entera (o todo el disco) merece una pregunta."""
    return _carpeta_servida(v, ctx) in (os.path.normpath(ctx.home), "/")


# ---------------------------------------------------------------------------
# Reglas
# ---------------------------------------------------------------------------

_PUERTO = "(por|en) [el] puerto {puerto:num}"
_DESTINO = "[servidor|equipo|ordenador|maquina] {destino}"
_URL_DE = "[<archivo>|pagina|web|pagina web|imagen|foto|video] [de|desde] {url}"
_DESCARGAR = "(<descargar>|bajate|descargate|bajese|descarguese|descargo|me descargo|me bajo)"

REGLAS: List[Regla] = [
    # ------------------------------------------------------------------
    # Tu IP y la red local
    # ------------------------------------------------------------------
    Regla(
        id="red.ip_local",
        patrones=[
            "(<ver>|<dime>) (ip|direccion ip) [local|privada|interna|de red local|en red local|de casa]",
            "mi (ip|direccion ip) [local|privada|interna]",
            "(ip|direccion ip) (local|privada|interna|de casa|de red local)",
            "direccion ip",
            "que (ip|direccion ip) (tengo|uso|tiene <red_equipo>) [local|en red local|en casa]",
            "[<ver>|<dime>] (ip|direccion ip) de <red_equipo>",
        ],
        comando=_ip_local,
        descripcion="Muestra tu IP dentro de tu red local (todas las que tenga el equipo)",
        ejemplos=[
            ("cuál es mi IP", "hostname -I"),
            ("ver mi ip local", "hostname -I"),
            ("qué ip tiene mi ordenador", "hostname -I"),
        ],
    ),
    Regla(
        id="red.ip_publica",
        patrones=[
            "(<ver>|<dime>) (ip|direccion ip) <red_publica>",
            "mi (ip|direccion ip) <red_publica>",
            "(ip|direccion ip) <red_publica>",
            "que (ip|direccion ip) <red_publica> tengo",
            "que (ip|direccion ip) (tengo|uso) (en internet|de cara a internet|hacia fuera|para internet)",
            "con que (ip|direccion ip) (salgo|navego|me conecto) [a internet]",
        ],
        comando="curl https://icanhazip.com",
        descripcion="Muestra tu IP pública, la que ven las webs (se la pregunta a icanhazip.com)",
        ejemplos=[
            ("cuál es mi IP pública", "curl https://icanhazip.com"),
            ("con qué ip salgo a internet", "curl https://icanhazip.com"),
        ],
    ),
    Regla(
        id="red.internet",
        patrones=[
            "(tengo|hay) internet",
            "(tengo|hay) (conexion|red|wifi) [a internet|de internet]",
            "(funciona|va|me va|me funciona|esta funcionando|anda) [el] (internet|wifi|red|conexion)",
            "(esta|va|sigue) [el] (internet|wifi|red|conexion) (funcionando|bien)",
            "(internet|wifi|conexion) (va|funciona|anda) [bien]",
            "no (tengo|hay|me va|va|funciona|me funciona|anda) [el] (internet|wifi|conexion|red)",
            "se (ha caido|cayo|fue) [el] (internet|wifi|conexion|red)",
            "(test|prueba) de (conexion|internet|red|velocidad de conexion)",
            "(estoy|esta <red_equipo>) conectado a (internet|red|wifi)",
            "<comprobar> (conexion|conexion a internet|conexion de internet|conexion a red|conexion a wifi"
            "|internet|red|wifi)",
            "<comprobar> si (hay|tengo) (internet|conexion|red)",
            "<comprobar> si (funciona|va) [el] (internet|wifi|red|conexion)",
        ],
        comando="ping -c 4 google.com",
        descripcion="Comprueba si hay internet mirando si google.com contesta (lo prueba cuatro veces)",
        ejemplos=[
            ("¿tengo internet?", "ping -c 4 google.com"),
            ("comprobar la conexión a internet", "ping -c 4 google.com"),
            ("¿funciona el wifi?", "ping -c 4 google.com"),
        ],
    ),
    Regla(
        id="red.ping",
        patrones=[
            "<red_lanzar> [un] ping (a|hacia|contra) {host}",
            "<red_lanzar> ping {host}",
            "<red_lanzar> {n:num} (ping|pings) (a|hacia|contra) {host}",
            "<red_lanzar> ping {n:num} veces (a|hacia|contra) {host}",
            "<red_lanzar> ping (a|hacia|contra) {host} {n:num} veces",
            "ping (a|hacia|contra) {host}",
            "ping (a|hacia|contra) {host} {n:num} veces",
            "ping {host} {n:num} veces",
            "(pinguear|pinguea|pingear|pingea|pinguee|pingee) [a] {host}",
            "<comprobar> si (responde|contesta|esta encendido|esta activo|esta vivo|llego a|llega) {host}",
            "<comprobar> si {host} (responde|contesta|esta encendido|esta activo|esta vivo)",
            "<comprobar> conexion (con|a|hasta|hacia) {host}",
            "(responde|contesta) {host}",
        ],
        comando=_ping,
        descripcion="Comprueba si un equipo responde y cuánto tarda (lo prueba cuatro veces, o las que digas)",
        ejemplos=[
            ("haz ping a google.com", "ping -c 4 google.com"),
            ("haz 10 pings a 192.168.1.1", "ping -c 10 192.168.1.1"),
            ("¿responde 8.8.8.8?", "ping -c 4 8.8.8.8"),
        ],
    ),
    Regla(
        id="red.dns",
        patrones=[
            "que (ip|direccion ip) tiene {dominio}",
            "que (ip|direccion ip) tiene <red_web> {dominio}",
            "(ip|direccion ip) de [dominio|servidor|sitio|web|pagina] {dominio}",
            "(<buscar>|<ver>|<dime>|averiguar|averigua|averigue) (ip|direccion ip) de "
            "[dominio|servidor|sitio|web|pagina] {dominio}",
            "(resolver|resuelve|resuelva) [dominio|nombre] {dominio}",
            "(consultar|consulta|<red_lanzar>) [una] [consulta] dns (de|a|para|sobre) {dominio}",
            "(dns|consulta dns) [de|para] {dominio}",
            "a que (ip|direccion|servidor) apunta {dominio}",
        ],
        comando=_dns,
        descripcion="Pregunta al DNS qué IP tiene un dominio",
        ejemplos=[
            ("qué ip tiene google.com", "nslookup google.com"),
            ("busca la ip de ejemplo.com", "nslookup ejemplo.com"),
        ],
    ),
    Regla(
        id="red.interfaces",
        patrones=[
            "<ver> (interfaces|tarjetas|adaptadores|interfaces de red|tarjetas de red|adaptadores de red"
            "|dispositivos de red)",
            "<ver> (configuracion|config) de [la] red",
            "<ver> [todas] (direcciones ip|ips)",
            "(interfaces de red|configuracion de red)",
            "<ver> red",
        ],
        comando=_interfaces,
        descripcion="Muestra las interfaces de red (wifi, cable...) y sus direcciones IP",
        ejemplos=[
            ("ver las interfaces de red", "ip addr"),
            ("ver la configuración de red", "ip addr"),
        ],
    ),
    Regla(
        id="red.puerta_enlace",
        patrones=[
            "[<ver>|<dime>] (ip|direccion ip|direccion) de (router|ruter|enrutador|puerta de enlace|gateway"
            "|modem)",
            "[<ver>|<dime>] (puerta de enlace|gateway) [predeterminada|por defecto]",
            "<ver> (rutas|tabla de rutas) [de red]",
            "<ver> (router|ruter|enrutador)",
        ],
        comando=_puerta_enlace,
        descripcion="Muestra las rutas de red: la línea «default via» es tu router (puerta de enlace)",
        ejemplos=[
            ("cuál es la ip del router", "ip route"),
            ("ver la puerta de enlace", "ip route"),
        ],
    ),
    # ------------------------------------------------------------------
    # Puertos y conexiones de ESTE equipo
    # ------------------------------------------------------------------
    Regla(
        id="red.puertos",
        patrones=[
            "<ver> puertos [abiertos|en escucha|escuchando|que escuchan|que estan escuchando|activos|en uso"
            "|usados|ocupados|de equipo|locales]",
            "que puertos (hay|tengo|estan) [abiertos|en escucha|escuchando|en uso|ocupados|activos]",
            "puertos [abiertos|en escucha|escuchando|en uso|ocupados|activos]",
        ],
        comando=_puertos,
        descripcion="Lista los puertos abiertos de tu equipo que esperan conexiones (TCP y UDP, con su número)",
        ejemplos=[
            ("ver los puertos abiertos", "ss -tuln"),
            ("qué puertos están en escucha", "ss -tuln"),
        ],
    ),
    Regla(
        id="red.puerto_en_uso",
        patrones=[
            "(que|quien) [programa|proceso|aplicacion] (usa|esta usando|ocupa|tiene|tiene abierto|esta escuchando en"
            "|escucha en|esta en) [el] puerto {puerto:num}",
            "<ver> [quien usa|lo que usa|que hay en] [el] puerto {puerto:num}",
            "<comprobar> si [el] puerto {puerto:num} (esta libre|esta ocupado|esta en uso|esta abierto)",
            "<comprobar> [el] puerto {puerto:num}",
            "(esta|sigue) (libre|ocupado|en uso|abierto) [el] puerto {puerto:num}",
            "(esta|sigue) [el] puerto {puerto:num} (libre|ocupado|en uso|abierto)",
            "puerto {puerto:num} (esta|sigue) (libre|ocupado|en uso|abierto)",
        ],
        comando=_puerto_en_uso,
        descripcion="Muestra qué programa usa un puerto; puede pedirte tu contraseña para verlos todos",
        ejemplos=[
            ("qué programa usa el puerto 8080", "sudo lsof -i :8080"),
            ("¿está libre el puerto 3000?", "sudo lsof -i :3000"),
        ],
    ),
    Regla(
        id="red.conexiones",
        patrones=[
            "<ver> conexiones [de red] [activas|abiertas|establecidas|que hay|de equipo]",
            "que conexiones (hay|tengo) [abiertas|activas|establecidas]",
            "(conexiones|conexiones de red) [activas|abiertas|establecidas]",
            "(con|a) que (sitios|servidores|ips|equipos) (estoy conectado|me estoy conectando"
            "|esta conectado <red_equipo>)",
        ],
        comando=_conexiones,
        descripcion="Lista las conexiones de red activas (TCP y UDP, con números en vez de nombres)",
        ejemplos=[
            ("ver las conexiones activas", "ss -tun"),
            ("qué conexiones tengo abiertas", "ss -tun"),
        ],
    ),
    Regla(
        id="red.wifi",
        patrones=[
            "<ver> (redes wifi|redes inalambricas|wifis|redes|wifi) [disponibles|cercanas|cercanos|que hay"
            "|de alrededor|cerca|a mi alrededor]",
            "que (redes wifi|redes|wifis|redes inalambricas) (hay|tengo|se ven|veo) [disponibles|cerca|cercanas]",
            "<buscar> (redes wifi|redes|wifis|redes inalambricas) [disponibles|cercanas|cerca]",
            "(escanear|escanea|escanee|explorar|explora) (redes wifi|redes|wifis|redes inalambricas|wifi)",
            "(redes wifi|wifis|redes inalambricas) [disponibles|cercanas|cercanos|que hay|cerca]",
        ],
        comando=_wifi,
        descripcion="Lista las redes wifi cercanas con su señal",
        ejemplos=[
            ("ver las redes wifi", "nmcli device wifi list"),
            ("qué redes wifi hay disponibles", "nmcli device wifi list"),
        ],
    ),
    # ------------------------------------------------------------------
    # Internet: descargar y ver páginas
    # ------------------------------------------------------------------
    Regla(
        id="red.descargar",
        patrones=[
            _DESCARGAR + " " + _URL_DE,
            "(guardar|guarda|guarde|guardame) <red_web> {url}",
            _DESCARGAR + " " + _URL_DE + " (como|con nombre|con el nombre"
            "|y guardalo como|y guardarlo como|y lo guardas como|guardandolo como|en el archivo) {nombre}",
        ],
        comando=_descargar,
        descripcion="Descarga un archivo de internet y lo guarda con su nombre o con el que tú digas",
        ejemplos=[
            ("descargar https://ejemplo.com/foto.jpg", "curl -LO https://ejemplo.com/foto.jpg"),
            ("descarga https://ejemplo.com/a.zip como datos.zip", "curl -L -o datos.zip https://ejemplo.com/a.zip"),
            ("bájate ejemplo.com/manual.pdf", "curl -LO https://ejemplo.com/manual.pdf"),
        ],
    ),
    Regla(
        id="red.descargar_wget",
        patrones=[
            _DESCARGAR + " " + _URL_DE + " (con|usando) wget",
            _DESCARGAR + " (con|usando) wget " + _URL_DE,
        ],
        comando=_descargar_wget,
        descripcion="Descarga un archivo con su mismo nombre y te enseña cómo va la descarga",
        ejemplos=[
            ("descargar https://ejemplo.com/foto.jpg con wget", "wget https://ejemplo.com/foto.jpg"),
            ("descarga con wget ejemplo.com/a.zip", "wget https://ejemplo.com/a.zip"),
        ],
    ),
    Regla(
        id="red.ver_pagina",
        patrones=[
            "<ver> (codigo|html|codigo fuente|codigo html|contenido|texto) de <red_web> {url}",
            "<ver> <red_web> {url}",
            "<leer> <red_web> {url}",
        ],
        comando=_ver_pagina,
        descripcion="Muestra el código HTML de una página web",
        ejemplos=[
            ("ver la página ejemplo.com", "curl -L https://ejemplo.com"),
            ("ver el código de la página https://ejemplo.com/a.html", "curl -L https://ejemplo.com/a.html"),
        ],
    ),
    Regla(
        id="red.cabeceras",
        patrones=[
            "<ver> (cabeceras|headers|encabezados|cabeceras http) de [<red_web>] {url}",
            "<comprobar> si (funciona|responde|esta caida|esta arriba|va|carga) <red_web> {url}",
            "<comprobar> si <red_web> {url} (funciona|responde|esta caida|esta arriba|va|carga)",
            "<comprobar> <red_web> {url}",
            "(funciona|esta caida|va|carga|responde) <red_web> {url}",
            "(esta|sigue) <red_web> {url} (caida|funcionando|activa|arriba|online)",
            "(esta caido|esta caida|esta abajo|funciona) {url}",
            "<red_web> {url} (funciona|esta caida|esta caido|carga|va)",
            "<comprobar> si {url} (esta caido|esta caida|esta abajo|funciona|carga)",
            "<comprobar> si (esta caido|esta caida|esta abajo|funciona|carga) {url}",
            "[<ver>|<dime>] (estado|codigo de estado|codigo http|codigo de respuesta) de <red_web> {url}",
        ],
        comando=_cabeceras,
        descripcion="Muestra solo las cabeceras HTTP de una web y su código de estado (así ves si funciona)",
        ejemplos=[
            ("ver las cabeceras de ejemplo.com", "curl -I https://ejemplo.com"),
            ("¿funciona la web https://ejemplo.com?", "curl -I https://ejemplo.com"),
            ("comprobar si la página ejemplo.com está caída", "curl -I https://ejemplo.com"),
        ],
    ),
    # ------------------------------------------------------------------
    # Otros equipos: ssh, scp, traceroute
    # ------------------------------------------------------------------
    Regla(
        id="red.ssh",
        patrones=[
            "<red_conectar> <red_ssh> (a|en|con) " + _DESTINO,
            "<red_conectar> <red_ssh> (a|en|con) " + _DESTINO + " " + _PUERTO,
            "<red_conectar> (a|en|con) " + _DESTINO + " <red_ssh>",
            "<red_conectar> (a|en|con) " + _DESTINO + " <red_ssh> " + _PUERTO,
            "<red_conectar> (a|en|con) " + _DESTINO + " " + _PUERTO + " <red_ssh>",
            "<red_conectar> (a|con|en) servidor {destino}",
            "<red_conectar> (a|con|en) servidor {destino} " + _PUERTO,
            "<red_conectar> <red_ssh>",
            "ssh (a|con) {destino}",
            "<abrir> [una] (sesion|conexion|terminal) (ssh|remota) (a|en|con) " + _DESTINO,
        ],
        comando=_ssh,
        descripcion="Abre una terminal en otro equipo de forma segura (usuario@equipo y, si quieres, el puerto)",
        ejemplos=[
            ("conectarme por ssh a usuario@servidor", "ssh usuario@servidor"),
            ("conecta por ssh a pi@192.168.1.50 en el puerto 2222", "ssh -p 2222 pi@192.168.1.50"),
            ("conectar al servidor admin@ejemplo.com", "ssh admin@ejemplo.com"),
        ],
    ),
    Regla(
        id="red.scp",
        patrones=[
            "<copiar> [<archivo>] {origen} (a|en|hacia) [servidor|equipo] {destino} <red_scp>",
            "<copiar> <red_scp> [<archivo>] {origen} (a|en|hacia) [servidor|equipo] {destino}",
            "<copiar> <carpeta> {carpeta} (a|en|hacia) [servidor|equipo] {destino} <red_scp>",
            "<copiar> <red_scp> <carpeta> {carpeta} (a|en|hacia) [servidor|equipo] {destino}",
            "<red_enviar> [<archivo>] {origen} a (servidor|equipo) {destino} [<red_scp>]",
            "<red_enviar> <carpeta> {carpeta} a (servidor|equipo) {destino} [<red_scp>]",
            "<red_enviar> [<archivo>] {origen} a {destino} <red_scp>",
            "<red_enviar> <carpeta> {carpeta} a {destino} <red_scp>",
            "(<descargar>|traer|trae|traeme|traigo|bajate|descargo) [<archivo>] {origen} <red_scp>",
            "(<descargar>|traer|trae|traeme|traigo|bajate|descargo) [<archivo>] (de|desde) (servidor|equipo) "
            "{origen}",
        ],
        comando=_scp,
        descripcion="Copia archivos o carpetas entre tu equipo y otro, por SSH",
        ejemplos=[
            ("copiar notas.txt a usuario@servidor:/tmp por ssh", "scp notas.txt usuario@servidor:/tmp"),
            ("copia la carpeta fotos a pi@192.168.1.50 por ssh", "scp -r fotos pi@192.168.1.50:"),
            ("descargar pi@192.168.1.50:/tmp/log.txt por ssh", "scp pi@192.168.1.50:/tmp/log.txt ."),
        ],
    ),
    Regla(
        id="red.traceroute",
        patrones=[
            "<ver> (ruta|camino) (hasta|hacia|a|para llegar a) {host}",
            "(trazar|traza|trace) [la] ruta (a|hasta|hacia) {host}",
            "[<ver>|<dime>] por donde (pasan|van|pasa|va) [los] (paquetes|datos|conexion) (hasta|hacia|a) {host}",
            "(ruta|camino) (hasta|hacia) {host}",
            "traceroute (a|hasta|hacia) {host}",
        ],
        comando=_traceroute,
        descripcion="Muestra los saltos (routers) por los que pasa tu conexión hasta otro equipo",
        ejemplos=[
            ("ver la ruta hasta google.com", "traceroute google.com"),
            ("por dónde pasan los paquetes hasta 8.8.8.8", "traceroute 8.8.8.8"),
        ],
    ),
    # ------------------------------------------------------------------
    # Compartir una carpeta por web
    # ------------------------------------------------------------------
    Regla(
        id="red.servidor_web",
        patrones=[
            "(compartir|comparte|comparta) [<aqui>|<carpeta> actual|<carpeta>|<archivo>] (por|en|con) (web|red"
            "|red local|http|navegador)",
            "(compartir|comparte|comparta) <carpeta> {carpeta} (por|en|con) (web|red|red local|http|navegador)",
            "(<crear>|<ejecutar>|<abrir>|<red_servidor_on>) [un] servidor (web|http) [local] [<aqui>]",
            "(<crear>|<ejecutar>|<abrir>|<red_servidor_on>) [un] servidor (web|http) [local] [<aqui>] " + _PUERTO,
            "servidor (web|http) [local] [<aqui>]",
            "servidor (web|http) [local] " + _PUERTO,
        ],
        comando=_servidor_web,
        descripcion="Comparte esta carpeta por web en el puerto 8000 (la ve tu red; Ctrl+C para parar)",
        ejemplos=[
            ("compartir esta carpeta por la web", "python3 -m http.server 8000"),
            ("crea un servidor web en el puerto 9000", "python3 -m http.server 9000"),
            ("comparte la carpeta fotos en la red", "python3 -m http.server 8000 --directory fotos"),
        ],
        peligroso=_comparte_demasiado,
        aviso="Cualquiera en tu red podrá ver y descargar todo lo que hay en esa carpeta",
    ),
]
