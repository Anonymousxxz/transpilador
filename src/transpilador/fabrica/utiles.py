"""Utilidades que copian dentro las herramientas que las usan.

Cada función funciona sola, con lo que trae Python, en Linux, Mac y Windows
(si algo no se puede saber en un sistema, devuelve None y la herramienta lo
dice). La fábrica copia en cada herramienta solo las que usan sus pasos, y las
que usan esas.
"""

import concurrent.futures
import ctypes
import datetime
import difflib
import html.parser
import ipaddress
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
import zlib

from .base import llano

def salida_de(orden, espera=20):
    """Lo que escribe una orden del sistema (texto vacío si no existe o falla)."""
    try:
        resultado = subprocess.run(orden, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=espera,
                                   universal_newlines=True, errors="replace")
        return resultado.stdout or ""
    except (OSError, subprocess.SubprocessError, ValueError):
        return ""


# ---------------------------------------------------------------- el ordenador
def cpu_uso(espera=0.5):
    """El uso del procesador en % (de 0 a 100), o None si no se puede saber."""
    if os.path.exists("/proc/stat"):
        def leer():
            with open("/proc/stat") as f:
                partes = [float(x) for x in f.readline().split()[1:]]
            return partes[3] + (partes[4] if len(partes) > 4 else 0), sum(partes)
        inactivo1, total1 = leer()
        time.sleep(espera)
        inactivo2, total2 = leer()
        return round(100.0 * (1 - (inactivo2 - inactivo1) / max(total2 - total1, 1e-9)), 1)
    if sys.platform == "darwin":
        encontrados = re.findall(r"([\d.]+)% idle", salida_de(["top", "-l", "2", "-n", "0", "-s", "1"]))
        if encontrados:
            return round(100 - float(encontrados[-1]), 1)
    if os.name == "nt":
        texto = salida_de(["powershell", "-NoProfile", "-Command",
                           "(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average"])
        try:
            return float(texto.strip().replace(",", "."))
        except ValueError:
            pass
    try:
        return round(min(100.0, 100.0 * os.getloadavg()[0] / (os.cpu_count() or 1)), 1)
    except (OSError, AttributeError):
        return None


def memoria_uso():
    """{"total", "usada", "libre", "porcentaje"} de la memoria RAM (en bytes), o None."""
    total = libre = None
    if os.path.exists("/proc/meminfo"):
        datos = {}
        with open("/proc/meminfo") as f:
            for linea in f:
                clave, _, valor = linea.partition(":")
                datos[clave] = int(valor.split()[0]) * 1024
        total = datos.get("MemTotal")
        libre = datos.get("MemAvailable", datos.get("MemFree"))
    elif sys.platform == "darwin":
        try:
            total = int(salida_de(["sysctl", "-n", "hw.memsize"]).strip())
            texto = salida_de(["vm_stat"])
            pagina = int(re.search(r"page size of (\d+)", texto).group(1))
            paginas = sum(int(re.search(r"%s:\s+(\d+)" % nombre, texto).group(1))
                          for nombre in ("Pages free", "Pages inactive", "Pages speculative"))
            libre = paginas * pagina
        except (ValueError, AttributeError):
            total = None
    elif os.name == "nt":
        class _Estado(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        estado = _Estado()
        estado.dwLength = ctypes.sizeof(_Estado)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado)):
            total, libre = estado.ullTotalPhys, estado.ullAvailPhys
    if not total or libre is None:
        return None
    return {"total": total, "usada": total - libre, "libre": libre, "porcentaje": round(100.0 * (total - libre) / total, 1)}


def disco_uso(carpeta):
    """{"total", "usado", "libre", "porcentaje"} del disco donde está la carpeta."""
    uso = shutil.disk_usage(carpeta)
    return {"total": uso.total, "usado": uso.used, "libre": uso.free,
            "porcentaje": round(100.0 * uso.used / uso.total, 1) if uso.total else 0.0}


def bateria():
    """{"porcentaje", "cargando"} de la batería, o None si no tiene (o no se puede saber)."""
    if sys.platform.startswith("linux"):
        base = "/sys/class/power_supply"
        try:
            nombres = sorted(n for n in os.listdir(base) if n.upper().startswith("BAT"))
        except OSError:
            nombres = []
        for nombre in nombres:
            try:
                with open(os.path.join(base, nombre, "capacity")) as f:
                    porcentaje = float(f.read().strip())
                with open(os.path.join(base, nombre, "status")) as f:
                    estado = f.read().strip().lower()
                return {"porcentaje": porcentaje, "cargando": estado in ("charging", "full")}
            except (OSError, ValueError):
                continue
        return None
    if sys.platform == "darwin":
        texto = salida_de(["pmset", "-g", "batt"])
        m = re.search(r"(\d+)%;\s*([\w ]+)", texto)
        if m:
            return {"porcentaje": float(m.group(1)), "cargando": "discharging" not in m.group(2)}
        return None
    if os.name == "nt":
        class _Energia(ctypes.Structure):
            _fields_ = [("ACLineStatus", ctypes.c_byte), ("BatteryFlag", ctypes.c_byte), ("BatteryLifePercent", ctypes.c_byte),
                        ("SystemStatusFlag", ctypes.c_byte), ("BatteryLifeTime", ctypes.c_ulong),
                        ("BatteryFullLifeTime", ctypes.c_ulong)]
        energia = _Energia()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(energia)):
            porcentaje = energia.BatteryLifePercent & 0xFF
            if porcentaje != 255 and (energia.BatteryFlag & 0xFF) != 128:
                return {"porcentaje": float(porcentaje), "cargando": energia.ACLineStatus == 1}
    return None


def temperatura():
    """La temperatura más alta de los sensores (en °C), o None si no se puede saber."""
    lecturas = []
    for patron in ("/sys/class/thermal/thermal_zone%d/temp", "/sys/class/hwmon/hwmon%d/temp1_input"):
        for numero in range(16):
            try:
                with open(patron % numero) as f:
                    valor = float(f.read().strip()) / 1000.0
                if 0 < valor < 150:
                    lecturas.append(valor)
            except (OSError, ValueError):
                continue
    return round(max(lecturas), 1) if lecturas else None


def procesos():
    """Los programas que están funcionando: [{"pid", "nombre", "memoria", "cpu"}] (memoria en bytes)."""
    lista = []
    if os.name == "nt":
        for linea in salida_de(["tasklist", "/fo", "csv", "/nh"]).splitlines():
            partes = [p.strip('"') for p in re.findall(r'"[^"]*"', linea)]
            if len(partes) >= 5:
                memoria = re.sub(r"\D", "", partes[4])
                lista.append({"pid": int(partes[1]) if partes[1].isdigit() else 0, "nombre": partes[0],
                              "memoria": int(memoria or 0) * 1024, "cpu": None})
        return lista
    for linea in salida_de(["ps", "-eo", "pid=,pcpu=,rss=,comm="]).splitlines():
        partes = linea.split(None, 3)
        if len(partes) == 4 and partes[0].isdigit():
            try:
                lista.append({"pid": int(partes[0]), "nombre": os.path.basename(partes[3].strip()),
                              "memoria": int(partes[2]) * 1024, "cpu": float(partes[1].replace(",", "."))})
            except ValueError:
                continue
    return lista


def proceso_abierto(nombre):
    """Los procesos que se llaman así (sin mirar mayúsculas ni el «.exe»)."""
    buscado = llano(nombre).replace(".exe", "").strip()
    return [p for p in procesos() if buscado and buscado in llano(p["nombre"]).replace(".exe", "")]


def cerrar_proceso(proceso):
    """Cierra un proceso (de los que da :func:`procesos`). True si se ha podido."""
    try:
        if os.name == "nt":
            return subprocess.call(["taskkill", "/PID", str(proceso["pid"]), "/F"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
        os.kill(proceso["pid"], signal.SIGTERM)
        return True
    except (OSError, KeyError):
        return False


def tiempo_encendido():
    """Los segundos que lleva encendido el ordenador, o None."""
    try:
        if os.path.exists("/proc/uptime"):
            with open("/proc/uptime") as f:
                return float(f.read().split()[0])
        if sys.platform == "darwin":
            m = re.search(r"sec = (\d+)", salida_de(["sysctl", "-n", "kern.boottime"]))
            return time.time() - int(m.group(1)) if m else None
        if os.name == "nt":
            return ctypes.windll.kernel32.GetTickCount64() / 1000.0
    except (OSError, ValueError, AttributeError):
        pass
    return None


def duracion(segundos):
    """3725 → «1 h 2 min»."""
    segundos = int(segundos)
    dias, resto = divmod(segundos, 86400)
    horas, resto = divmod(resto, 3600)
    minutos = resto // 60
    partes = []
    if dias:
        partes.append("%d día%s" % (dias, "" if dias == 1 else "s"))
    if horas:
        partes.append("%d h" % horas)
    if minutos or not partes:
        partes.append("%d min" % minutos)
    return " ".join(partes)


def abrir_algo(que):
    """Abre una web, un archivo, una carpeta o un programa, como si se hiciera doble clic."""
    texto = str(que).strip()
    if re.match(r"^(?:https?://|www\.)", texto) or re.match(r"^[\w\-]+(?:\.[\w\-]+)+(?:/\S*)?$", texto) and not os.path.exists(texto):
        import webbrowser
        return webbrowser.open(texto if "://" in texto else "https://" + texto)
    destino = os.path.expanduser(texto)
    try:
        if os.path.exists(destino):
            if os.name == "nt":
                os.startfile(destino)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", destino])
            else:
                subprocess.Popen(["xdg-open", destino], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        if sys.platform == "darwin":
            subprocess.Popen(["open", "-a", texto])
            return True
        if os.name == "nt":
            subprocess.Popen(["cmd", "/c", "start", "", texto], shell=False)
            return True
        programa = shutil.which(texto) or shutil.which(texto.lower())
        if programa:
            subprocess.Popen([programa], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return True
    except OSError:
        pass
    return False


# ---------------------------------------------------------------- la red
def ip_local():
    """La IP de este ordenador en la red de casa (o 127.0.0.1)."""
    import socket

    conexion = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        conexion.connect(("10.255.255.255", 1))  # no se envía nada: solo sirve para saber por dónde se saldría
        return conexion.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        conexion.close()


def puerto_abierto(host, puerto, espera=0.6):
    """True si en ese ordenador hay algo escuchando en ese puerto."""
    import socket

    try:
        with socket.create_connection((host, int(puerto)), timeout=espera):
            return True
    except (OSError, ValueError):
        return False


def escanear_puertos(host, puertos, espera=0.5):
    """Los puertos abiertos de un ordenador (se miran muchos a la vez)."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=200) as hilos:
        abiertos = [p for p, ok in zip(puertos, hilos.map(lambda p: puerto_abierto(host, p, espera), puertos)) if ok]
    return sorted(abiertos)


#: Para qué suele usarse cada puerto.
SERVICIOS = {21: "FTP", 22: "SSH", 23: "Telnet", 25: "correo (SMTP)", 53: "DNS", 80: "web (HTTP)", 110: "correo (POP3)",
             139: "compartir archivos (NetBIOS)", 143: "correo (IMAP)", 443: "web segura (HTTPS)",
             445: "compartir archivos (SMB)", 993: "correo (IMAPS)", 995: "correo (POP3S)", 1433: "SQL Server",
             1883: "MQTT", 3306: "MySQL", 3389: "escritorio remoto", 5432: "PostgreSQL", 5900: "VNC", 6379: "Redis",
             8000: "web de pruebas", 8080: "web alternativa", 8443: "web segura alternativa", 9000: "web de pruebas",
             27017: "MongoDB"}


def ping(host, espera=2):
    """(responde, milisegundos) de un ordenador: con «ping» si lo hay y, si no, intentando conectar."""
    if os.name == "nt":
        orden = ["ping", "-n", "1", "-w", str(int(espera * 1000)), host]
    elif sys.platform == "darwin":
        orden = ["ping", "-c", "1", "-t", str(int(max(1, espera))), host]
    else:
        orden = ["ping", "-c", "1", "-W", str(int(max(1, espera))), host]
    if shutil.which(orden[0]):
        inicio = time.time()
        texto = salida_de(orden, espera + 3)
        m = re.search(r"(?:time|tiempo)[=<]\s*([\d.,]+)\s*ms", texto, re.IGNORECASE)
        if m:
            return True, float(m.group(1).replace(",", "."))
        if re.search(r"\b(?:1 received|1 packets received|Recibidos = 1|Received = 1|bytes from)\b", texto):
            return True, round((time.time() - inicio) * 1000, 1)
        if texto:
            return False, None
    for puerto in (443, 80, 22):
        inicio = time.time()
        if puerto_abierto(host, puerto, espera):
            return True, round((time.time() - inicio) * 1000, 1)
    return False, None


def puerta_de_enlace():
    """La IP del router (la puerta de enlace de este ordenador), o "" si no se sabe."""
    import socket

    try:
        with open("/proc/net/route") as f:
            for linea in f.readlines()[1:]:
                partes = linea.split()
                if len(partes) > 2 and partes[1] == "00000000" and partes[2] != "00000000":
                    return socket.inet_ntoa(bytes.fromhex(partes[2])[::-1])
    except (OSError, ValueError):
        pass
    if os.name == "nt":
        m = re.search(r"(?:Puerta de enlace predeterminada|Default Gateway)[ .]*:\s*(\d+\.\d+\.\d+\.\d+)",
                      salida_de(["ipconfig"]))
        return m.group(1) if m else ""
    if shutil.which("ip"):
        m = re.search(r"default via (\d+\.\d+\.\d+\.\d+)", salida_de(["ip", "route"]))
        if m:
            return m.group(1)
    if shutil.which("route"):
        m = re.search(r"gateway:\s*(\d+\.\d+\.\d+\.\d+)", salida_de(["route", "-n", "get", "default"]))
        if m:
            return m.group(1)
    if shutil.which("netstat"):
        m = re.search(r"^(?:default|0\.0\.0\.0)\s+(\d+\.\d+\.\d+\.\d+)", salida_de(["netstat", "-rn"]), re.M)
        if m:
            return m.group(1)
    return ""


def tabla_arp():
    """Los aparatos que este ordenador ha visto hace poco en la red: [(ip, mac)]."""
    vistos = []
    try:
        with open("/proc/net/arp") as f:
            for linea in f.readlines()[1:]:
                partes = linea.split()
                if len(partes) >= 4 and partes[3] != "00:00:00:00:00:00":
                    vistos.append((partes[0], partes[3]))
        return vistos
    except OSError:
        pass
    for linea in salida_de(["arp", "-a"]).splitlines():
        m = re.search(r"(\d+\.\d+\.\d+\.\d+)\D+?([0-9a-fA-F]{1,2}(?:[:-][0-9a-fA-F]{1,2}){5})", linea)
        if m:
            vistos.append((m.group(1), m.group(2).replace("-", ":").lower()))
    return vistos


def dispositivos_de_la_red(espera=0.4):
    """Los aparatos encendidos en la red de casa: [{"ip", "nombre", "mac"}]. Solo mira redes privadas (/24)."""
    propia = ip_local()
    if not ipaddress.ip_address(propia).is_private or propia.startswith("127."):
        raise RuntimeError("Este ordenador no está en una red privada: solo se mira la red de casa.")
    red = ipaddress.ip_network(propia + "/24", strict=False)

    def responde(ip):
        texto = str(ip)
        if texto == propia:
            return True
        return any(puerto_abierto(texto, p, espera) for p in (80, 443, 22, 445, 139, 8080, 62078, 554))

    with concurrent.futures.ThreadPoolExecutor(max_workers=128) as hilos:
        encendidos = {str(ip) for ip, ok in zip(red.hosts(), hilos.map(responde, red.hosts())) if ok}
    macs = dict(tabla_arp())
    encendidos |= {ip for ip in macs if ipaddress.ip_address(ip) in red}

    def nombre(ip):
        import socket

        try:
            return socket.gethostbyaddr(ip)[0]
        except (OSError, UnicodeError):
            return ""

    ordenados = sorted(encendidos, key=lambda ip: ipaddress.ip_address(ip))
    with concurrent.futures.ThreadPoolExecutor(max_workers=32) as hilos:
        nombres = list(hilos.map(nombre, ordenados))
    return [{"ip": ip, "nombre": n + (" (este ordenador)" if ip == propia else ""), "mac": macs.get(ip, "")}
            for ip, n in zip(ordenados, nombres)]


def leer_web(url, espera=20):
    """(código, texto, milisegundos) de una página web. El código es None si no se ha podido conectar."""
    import urllib.error
    import urllib.request

    if "://" not in url:
        url = "https://" + url
    peticion = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (herramienta en Python)"})
    inicio = time.time()
    try:
        with urllib.request.urlopen(peticion, timeout=espera) as respuesta:
            datos = respuesta.read()
            codificacion = respuesta.headers.get_content_charset() or "utf-8"
            return respuesta.status, datos.decode(codificacion, "replace"), round((time.time() - inicio) * 1000)
    except urllib.error.HTTPError as error:
        return error.code, "", round((time.time() - inicio) * 1000)
    except (urllib.error.URLError, OSError, ValueError):
        return None, "", round((time.time() - inicio) * 1000)


class _LectorHTML(html.parser.HTMLParser):
    def __init__(self, base=""):
        super().__init__(convert_charrefs=True)
        self.base = base
        self.textos, self.enlaces, self.titulares, self.titulo = [], [], [], ""
        self._saltar = 0
        self._enlace = None
        self._titular = None
        self._en_titulo = False

    def handle_starttag(self, etiqueta, atributos):
        if etiqueta in ("script", "style", "noscript", "template"):
            self._saltar += 1
        elif etiqueta == "a":
            import urllib.parse

            href = dict(atributos).get("href")
            self._enlace = [urllib.parse.urljoin(self.base, href), ""] if href else None
        elif etiqueta in ("h1", "h2", "h3"):
            self._titular = [etiqueta, ""]
        elif etiqueta == "title":
            self._en_titulo = True
        elif etiqueta in ("p", "br", "div", "li", "tr", "h1", "h2", "h3", "h4", "section", "article"):
            self.textos.append("\n")

    def handle_endtag(self, etiqueta):
        if etiqueta in ("script", "style", "noscript", "template"):
            self._saltar = max(0, self._saltar - 1)
        elif etiqueta == "a" and self._enlace:
            self.enlaces.append((" ".join(self._enlace[1].split()), self._enlace[0]))
            self._enlace = None
        elif etiqueta in ("h1", "h2", "h3") and self._titular:
            texto = " ".join(self._titular[1].split())
            if texto:
                self.titulares.append(texto)
            self._titular = None
        elif etiqueta == "title":
            self._en_titulo = False

    def handle_data(self, datos):
        if self._saltar:
            return
        if self._en_titulo:
            self.titulo += datos
            return
        self.textos.append(datos)
        if self._enlace is not None:
            self._enlace[1] += datos
        if self._titular is not None:
            self._titular[1] += datos


def leer_html(texto_html, base=""):
    """Lo que hay en una página: {"titulo", "texto", "enlaces": [(texto, url)], "titulares"}."""
    lector = _LectorHTML(base)
    try:
        lector.feed(texto_html)
    except Exception:  # una página mal escrita no puede parar la herramienta
        pass
    lineas = [" ".join(l.split()) for l in "".join(lector.textos).splitlines()]
    return {"titulo": " ".join(lector.titulo.split()), "texto": "\n".join(l for l in lineas if l),
            "enlaces": lector.enlaces, "titulares": lector.titulares}


def bajar_archivo(url, carpeta, nombre=""):
    """Descarga una URL en la carpeta y devuelve dónde ha quedado el archivo."""
    import urllib.parse
    import urllib.request

    if "://" not in url:
        url = "https://" + url
    if not nombre:
        nombre = os.path.basename(urllib.parse.urlparse(url).path) or "descarga"
        nombre = urllib.parse.unquote(nombre)
    os.makedirs(carpeta, exist_ok=True)
    destino = os.path.join(carpeta, re.sub(r'[<>:"/\\|?*]+', "_", nombre))
    peticion = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (herramienta en Python)"})
    with urllib.request.urlopen(peticion, timeout=60) as respuesta, open(destino + ".part", "wb") as f:
        shutil.copyfileobj(respuesta, f)
    os.replace(destino + ".part", destino)
    return destino


def resumen_de_cambios(antes, despues, maximo=12):
    """Las líneas que se han quitado (-) o puesto (+) entre dos textos."""
    cambios = [l for l in difflib.unified_diff(antes.splitlines(), despues.splitlines(), lineterm="", n=0)
               if l[:1] in "+-" and not l.startswith(("+++", "---"))]
    if len(cambios) > maximo:
        cambios = cambios[:maximo] + ["... y %d cambios más" % (len(cambios) - maximo)]
    return cambios


# ---------------------------------------------------------------- texto y datos
#: Lo que se sabe sacar de un texto.
PATRONES = {
    "emails": r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+",
    "urls": r"https?://[^\s<>\"')\]]+",
    "ips": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    "telefonos": r"(?<![\w+])(?:\+\d{1,3}[\s.-]?)?(?:\d[\s.-]?){8,11}\d(?!\w)",
    "fechas": r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b",
    "numeros": r"-?\b\d+(?:[.,]\d+)?\b",
    "precios": r"\d+(?:[.,]\d{1,2})?\s?(?:€|eur|euros|\$|usd)|[€$]\s?\d+(?:[.,]\d{1,2})?",
}


def numero_de(texto):
    """«1.234,5» o «1234.5» → 1234.5 (None si no es un número)."""
    t = str(texto).strip().replace("€", "").replace("$", "").replace("%", "").strip()
    if re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+(?:,\d+)?", t):
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def leer_tabla(archivo):
    """Las filas de un CSV (o TSV) como diccionarios, adivinando el separador."""
    import csv
    with open(archivo, encoding="utf-8-sig", errors="replace", newline="") as f:
        muestra = f.read(4096)
        f.seek(0)
        try:
            dialecto = csv.Sniffer().sniff(muestra, delimiters=",;\t|")
        except csv.Error:
            dialecto = csv.excel
        return list(csv.DictReader(f, dialect=dialecto))


def fecha_objetivo(texto):
    """«25/12», «2027-01-06», «navidad», «nochevieja», «año nuevo», «reyes» → la próxima fecha así."""
    hoy = datetime.date.today()
    t = llano(texto).strip()
    fijas = {"navidad": (12, 25), "nochebuena": (12, 24), "nochevieja": (12, 31), "ano nuevo": (1, 1),
             "reyes": (1, 6), "san valentin": (2, 14), "halloween": (10, 31)}
    if t in fijas:
        mes, dia = fijas[t]
        fecha = datetime.date(hoy.year, mes, dia)
        return fecha if fecha >= hoy else datetime.date(hoy.year + 1, mes, dia)
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if m:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?", t)
    if m:
        anio = int(m.group(3)) if m.group(3) else hoy.year
        anio += 2000 if anio < 100 else 0
        fecha = datetime.date(anio, int(m.group(2)), int(m.group(1)))
        if not m.group(3) and fecha < hoy:
            fecha = datetime.date(anio + 1, int(m.group(2)), int(m.group(1)))
        return fecha
    raise ValueError("No entiendo la fecha «%s»: escríbela así: 25/12/2027" % texto)


# ---------------------------------------------------------------- documentos y conversiones
#: Los documentos de los que se puede sacar el texto sin programas aparte (y los PDF, con pdftotext si está).
DOCUMENTOS_CON_TEXTO = (".pdf", ".docx", ".odt", ".ods", ".odp", ".pptx", ".xlsx", ".epub", ".rtf", ".html", ".htm")


def _texto_de_xml(xml, saltos):
    for etiqueta in saltos:
        xml = re.sub(r"</%s>" % etiqueta, "\n", xml)
    xml = re.sub(r"<(?:w:tab|text:tab)\s*/>", "\t", xml)
    xml = re.sub(r"<(?:w:br|text:line-break)\s*/>", "\n", xml)
    texto = re.sub(r"<[^>]+>", "", xml)
    return html.unescape(texto)


def _texto_de_pdf(datos):
    """El texto de un PDF sencillo (los que hacen Word, LibreOffice, las impresoras PDF...), sin programas aparte."""
    flujos = []
    for m in re.finditer(rb"stream\r?\n", datos):
        inicio = m.end()
        fin = datos.find(b"endstream", inicio)
        if fin < 0:
            break
        cabeza = datos[max(0, m.start() - 600):m.start()]
        diccionario = cabeza[cabeza.rfind(b"<<"):] if b"<<" in cabeza else b""
        crudo = datos[inicio:fin].rstrip(b"\r\n")
        if b"/FlateDecode" in diccionario or b"/Fl " in diccionario or b"/Fl]" in diccionario:
            try:
                crudo = zlib.decompressobj().decompress(crudo)
            except zlib.error:
                continue
        elif b"/Filter" in diccionario:
            continue  # imágenes (DCT, JPX...): no tienen texto
        flujos.append(crudo)
    # Las tablas de letras (ToUnicode) de las fuentes: código → letra
    letras = {}
    for flujo in flujos:
        if b"begincmap" not in flujo:
            continue
        for bloque in re.findall(rb"beginbfchar(.*?)endbfchar", flujo, re.S):
            for codigo, destino in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", bloque):
                letras[codigo.lower()] = _utf16(destino)
        for bloque in re.findall(rb"beginbfrange(.*?)endbfrange", flujo, re.S):
            for desde, hasta, destino in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(<[0-9A-Fa-f]+>|\[[^\]]*\])", bloque):
                ancho = len(desde)
                a, b = int(desde, 16), int(hasta, 16)
                if b - a > 5000:
                    continue
                if destino.startswith(b"["):
                    for i, d in enumerate(re.findall(rb"<([0-9A-Fa-f]+)>", destino)):
                        letras[("%0*x" % (ancho, a + i)).encode()] = _utf16(d)
                else:
                    base = int(destino[1:-1], 16)
                    for i in range(b - a + 1):
                        letras[("%0*x" % (ancho, a + i)).encode()] = chr(base + i) if base + i < 0x110000 else ""
    anchos = sorted({len(k) for k in letras}, reverse=True)
    partes = []
    for flujo in flujos:
        if b"BT" not in flujo or b"begincmap" in flujo:
            continue
        flujo = re.sub(rb"\bBI\b.*?\bEI\b", b"", flujo, flags=re.S)  # imágenes metidas en el texto
        numeros, en_lista, y, y_escrito, movido = [], False, 0.0, None, False
        for m in _TROZO_DE_PDF.finditer(flujo):
            t = m.group()
            c = t[:1]
            if c == b"(" or (c == b"<" and t[:2] != b"<<"):
                if c == b"(":
                    letra = _cadena_pdf(t[1:-1], letras, anchos)
                else:
                    letra = _hex_pdf(re.sub(rb"\s", b"", t[1:-1]).lower(), letras, anchos)
                if y_escrito is not None and abs(y - y_escrito) > 1:
                    partes.append("\n")
                elif movido and partes and not partes[-1].endswith((" ", "\n")):
                    partes.append(" ")
                partes.append(letra)
                y_escrito, movido = y, False
            elif t == b"[":
                en_lista = True
            elif t == b"]":
                en_lista = False
            elif c in b"-.0123456789":
                try:
                    valor = float(t)
                except ValueError:
                    continue
                if en_lista:
                    if valor < -180:
                        partes.append(" ")  # un hueco grande entre letras es un espacio
                else:
                    numeros.append(valor)
            else:
                if t == b"BT":
                    y = 0.0
                elif t in (b"Td", b"TD") and len(numeros) >= 2:
                    y += numeros[-1]
                    movido = True
                elif t == b"Tm" and len(numeros) >= 6:
                    y = numeros[-1]
                    movido = True
                elif t == b"T*":
                    y -= 1000.0
                elif t in (b"'", b'"') and partes:
                    partes.insert(len(partes) - 1, "\n")
                    y -= 1000.0
                    y_escrito = y
                numeros = []
        partes.append("\n")
    texto = "".join(partes)
    texto = re.sub(r"[ \t]+\n", "\n", texto)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


_TROZO_DE_PDF = re.compile(rb"\((?:\\.|[^\\)])*\)|<<|>>|<[0-9A-Fa-f\s]*>|\[|\]|[-+]?\d*\.?\d+|/[^\s/\[\]()<>]+|[A-Za-z'\"*]+")


def _utf16(hexa):
    try:
        return bytes.fromhex(hexa.decode()).decode("utf-16-be", "ignore")
    except ValueError:
        return ""


def _cadena_pdf(crudo, letras, anchos):
    salida = bytearray()
    i = 0
    escapes = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f", b"(": b"(", b")": b")", b"\\": b"\\"}
    while i < len(crudo):
        c = crudo[i:i + 1]
        if c == b"\\" and i + 1 < len(crudo):
            siguiente = crudo[i + 1:i + 2]
            if siguiente in escapes:
                salida += escapes[siguiente]
                i += 2
                continue
            m = re.match(rb"[0-7]{1,3}", crudo[i + 1:i + 4])
            if m:
                salida.append(int(m.group(), 8) & 255)
                i += 1 + len(m.group())
                continue
            i += 1
            continue
        salida += c
        i += 1
    crudo = bytes(salida)
    if letras and 2 in anchos and any(b < 32 for b in crudo):
        return _hex_pdf(crudo.hex().encode(), letras, anchos)
    return crudo.decode("cp1252", "replace")


def _hex_pdf(hexa, letras, anchos):
    if not letras:
        try:
            return bytes.fromhex(hexa.decode()).decode("latin-1")
        except ValueError:
            return ""
    texto = []
    i = 0
    while i < len(hexa):
        for ancho in anchos:
            trozo = hexa[i:i + ancho]
            if trozo in letras:
                texto.append(letras[trozo])
                i += ancho
                break
        else:
            i += 2
    return "".join(texto)


def texto_de_documento(archivo):
    """El texto de un PDF, Word (.docx), LibreOffice (.odt), PowerPoint (.pptx), Excel (.xlsx), epub o RTF."""
    extension = os.path.splitext(archivo)[1].lower()
    if extension == ".pdf":
        pdftotext = shutil.which("pdftotext")
        if pdftotext:
            texto = salida_de([pdftotext, "-layout", "-enc", "UTF-8", archivo, "-"], espera=120)
            if texto.strip():
                return texto
        with open(archivo, "rb") as f:
            return _texto_de_pdf(f.read())
    if extension in (".html", ".htm"):
        with open(archivo, encoding="utf-8", errors="replace") as f:
            return leer_html(f.read())["texto"]
    if extension == ".rtf":
        with open(archivo, encoding="latin-1") as f:
            rtf = f.read()
        rtf = re.sub(r"\\par[d]?\b", "\n", rtf)
        rtf = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: bytes([int(m.group(1), 16)]).decode("cp1252", "replace"), rtf)
        rtf = re.sub(r"\\[a-zA-Z]+-?\d* ?|[{}]", "", rtf)
        return rtf.strip()
    partes = []
    with zipfile.ZipFile(archivo) as z:
        nombres = z.namelist()
        if extension == ".docx":
            elegidos = [n for n in nombres if re.match(r"word/(?:document|header\d*|footer\d*|footnotes)\.xml$", n)]
            saltos = ("w:p",)
        elif extension in (".odt", ".ods", ".odp"):
            elegidos, saltos = ["content.xml"], ("text:p", "text:h", "table:table-row")
        elif extension == ".pptx":
            elegidos = sorted((n for n in nombres if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                              key=lambda n: int(re.findall(r"\d+", n)[-1]))
            saltos = ("a:p",)
        elif extension == ".xlsx":
            elegidos = [n for n in nombres if n == "xl/sharedStrings.xml" or re.match(r"xl/worksheets/sheet\d+\.xml$", n)]
            saltos = ("si", "row")
        elif extension == ".epub":
            elegidos = [n for n in nombres if n.lower().endswith((".xhtml", ".html", ".htm"))]
            saltos = ("p", "h1", "h2", "h3", "div", "li")
        else:
            raise ValueError("No sé sacar el texto de los archivos %s" % extension)
        for nombre in elegidos:
            xml = z.read(nombre).decode("utf-8", "replace")
            partes.append(_texto_de_xml(xml, saltos))
    return "\n".join(partes).strip()


FORMATOS_DE_IMAGEN = ("jpg", "jpeg", "png", "webp", "gif", "bmp", "tif", "tiff", "ico", "heic", "avif")
FORMATOS_DE_AUDIO = ("mp3", "wav", "ogg", "flac", "m4a", "aac", "opus", "wma")
FORMATOS_DE_VIDEO = ("mp4", "mkv", "avi", "mov", "webm", "wmv", "m4v", "mpg", "mpeg")
FORMATOS_DE_OFICINA = ("pdf", "docx", "doc", "odt", "rtf", "xlsx", "xls", "ods", "pptx", "ppt", "odp", "epub")


def programa_del_ordenador(*nombres):
    """La ruta del primer programa de ``nombres`` que está instalado (o "")."""
    for nombre in nombres:
        encontrado = shutil.which(nombre)
        if encontrado:
            return encontrado
    sitios = {"soffice": [r"C:\Program Files\LibreOffice\program\soffice.exe",
                          r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
                          "/Applications/LibreOffice.app/Contents/MacOS/soffice"],
              "magick": [r"C:\Program Files\ImageMagick\magick.exe"]}
    for nombre in nombres:
        for sitio in sitios.get(nombre, []):
            if os.path.isfile(sitio):
                return sitio
    return ""


def convertir_con_programa(origen, destino):
    """Convierte con un programa que haya en el ordenador (ImageMagick, ffmpeg, sips o LibreOffice).

    Devuelve "" si ha ido bien, o lo que ha pasado si no.
    """
    a = os.path.splitext(destino)[1].lower().lstrip(".")
    de = os.path.splitext(origen)[1].lower().lstrip(".")
    ordenes = []
    if a in FORMATOS_DE_IMAGEN:
        magick = programa_del_ordenador("magick")
        if magick:
            ordenes.append([magick, origen + ("[0]" if de in ("gif", "pdf") and a != "gif" else ""), destino])
        convert = programa_del_ordenador("convert") if os.name != "nt" else ""
        if convert:
            ordenes.append([convert, origen, destino])
        sips = programa_del_ordenador("sips")
        if sips and a in ("jpg", "jpeg", "png", "gif", "bmp", "tif", "tiff", "heic"):
            formato = {"jpg": "jpeg", "tif": "tiff"}.get(a, a)
            ordenes.append([sips, "-s", "format", formato, origen, "--out", destino])
    if a in FORMATOS_DE_IMAGEN + FORMATOS_DE_AUDIO + FORMATOS_DE_VIDEO:
        ffmpeg = programa_del_ordenador("ffmpeg")
        if ffmpeg:
            ordenes.append([ffmpeg, "-y", "-loglevel", "error", "-i", origen]
                           + (["-vn"] if a in FORMATOS_DE_AUDIO else []) + [destino])
    oficina = a in FORMATOS_DE_OFICINA or (a in ("txt", "html") and de in FORMATOS_DE_OFICINA)
    soffice = programa_del_ordenador("soffice", "libreoffice") if oficina else ""
    if not ordenes and not soffice:
        if oficina:
            return "para pasar a %s hace falta LibreOffice (es gratis: libreoffice.org)" % a.upper()
        if a in FORMATOS_DE_AUDIO + FORMATOS_DE_VIDEO:
            return "para pasar a %s hace falta ffmpeg (es gratis: ffmpeg.org)" % a.upper()
        if a in FORMATOS_DE_IMAGEN:
            return "para pasar a %s hace falta ImageMagick o ffmpeg (son gratis)" % a.upper()
        return "no sé pasar de %s a %s" % (de.upper() or "?", a.upper())
    for orden in ordenes:
        try:
            r = subprocess.run(orden, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=3600)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode == 0 and os.path.exists(destino):
            return ""
    if soffice:
        carpeta = tempfile.mkdtemp(prefix="convertir_")
        try:
            r = subprocess.run([soffice, "--headless", "--convert-to", a, "--outdir", carpeta, origen],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=3600)
            hecho = os.path.join(carpeta, os.path.splitext(os.path.basename(origen))[0] + "." + a)
            if r.returncode == 0 and os.path.exists(hecho):
                shutil.move(hecho, destino)
                return ""
        except (OSError, subprocess.SubprocessError):
            pass
        finally:
            shutil.rmtree(carpeta, ignore_errors=True)
    return "el programa no ha podido convertirlo"
