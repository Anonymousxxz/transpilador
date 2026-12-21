"""La parte común de las herramientas que crea la fábrica.

Todo lo que va desde la marca «BASE» (más abajo) hasta el final se copia tal
cual en cada herramienta: el menú, los ajustes que se guardan, el modo automático
(cada cierto tiempo, a una hora, vigilando una carpeta o hasta que pase algo),
los avisos, el registro de lo hecho, el simulacro y programarla para que se
ponga en marcha sola. Solo usa lo que trae Python (3.8 o más moderno) y
funciona en Linux, Mac y Windows.

Los pasos de cada herramienta son funciones ``paso(h, aj, entrada)``: ``h`` es
la :class:`Herramienta` (para decir, avisar, mover, preguntar...), ``aj`` los
ajustes y ``entrada`` lo que devolvió el paso anterior (o los archivos nuevos
que han llegado, si vigila una carpeta).
"""

# === BASE ===
# ---------------------------------------------------------------------------
# La parte común de las herramientas de la fábrica (no hace falta tocarla).
# ---------------------------------------------------------------------------
import argparse
import csv
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata

_SEGUNDOS = {
    "s": 1, "seg": 1, "segs": 1, "segundo": 1, "segundos": 1,
    "m": 60, "min": 60, "mins": 60, "minuto": 60, "minutos": 60,
    "h": 3600, "hora": 3600, "horas": 3600,
    "d": 86400, "dia": 86400, "dias": 86400,
    "semana": 604800, "semanas": 604800,
}

#: Los tipos de archivo, para ordenar y para buscar («las fotos», «los documentos»...).
TIPOS_DE_ARCHIVO = {
    "Imágenes": (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".heic", ".tif", ".tiff", ".ico", ".raw"),
    "Vídeos": (".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".flv", ".m4v", ".mpg", ".mpeg", ".3gp"),
    "Música": (".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".wma", ".opus", ".mid", ".midi"),
    "Documentos": (".pdf", ".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".xls", ".xlsx", ".ods", ".csv",
                   ".ppt", ".pptx", ".odp", ".epub", ".pages", ".numbers", ".key"),
    "Comprimidos": (".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".tgz", ".zst"),
    "Programas": (".exe", ".msi", ".deb", ".rpm", ".dmg", ".pkg", ".appimage", ".apk", ".sh", ".bat", ".run"),
    "Código": (".py", ".js", ".ts", ".html", ".htm", ".css", ".java", ".c", ".cpp", ".h", ".cs", ".go", ".rs",
               ".php", ".rb", ".json", ".xml", ".yml", ".yaml", ".sql", ".ipynb", ".es"),
}

#: Archivos a medio bajar o temporales: no se tocan hasta que estén terminados.
_A_MEDIAS = (".part", ".crdownload", ".download", ".tmp", ".partial", ".opdownload", ".!ut")

_CARPETAS_DE_USUARIO = {
    "descargas": ("XDG_DOWNLOAD_DIR", ("Descargas", "Downloads")),
    "documentos": ("XDG_DOCUMENTS_DIR", ("Documentos", "Documents")),
    "escritorio": ("XDG_DESKTOP_DIR", ("Escritorio", "Desktop")),
    "imagenes": ("XDG_PICTURES_DIR", ("Imágenes", "Imagenes", "Pictures", "Fotos")),
    "fotos": ("XDG_PICTURES_DIR", ("Imágenes", "Imagenes", "Pictures", "Fotos")),
    "musica": ("XDG_MUSIC_DIR", ("Música", "Musica", "Music")),
    "videos": ("XDG_VIDEOS_DIR", ("Vídeos", "Videos", "Movies")),
}


def llano(texto):
    """Sin tildes y en minúsculas: «Música» → «musica»."""
    descompuesto = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


def leer_intervalo(texto, defecto=60):
    """«30s», «5m», «5 minutos», «2h», «1d», «una hora» o «30» (segundos) → segundos."""
    t = llano(texto).strip().replace(",", ".")
    if not t:
        return defecto
    if isinstance(texto, (int, float)):
        return max(1, int(texto))
    t = re.sub(r"^(?:cada|un|una)\s+", "", t)
    if t in _SEGUNDOS:
        return _SEGUNDOS[t]
    if t in ("medio minuto",):
        return 30
    if t in ("media hora",):
        return 1800
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([a-z]*)", t)
    if not m or (m.group(2) and m.group(2) not in _SEGUNDOS):
        raise ValueError("No entiendo «%s»: escribe por ejemplo 30s, 5m, 2h o 1d." % texto)
    return max(1, int(round(float(m.group(1)) * _SEGUNDOS.get(m.group(2) or "s", 1))))


def cada(segundos):
    """60 → «cada minuto»; 300 → «cada 5 minutos»; 86400 → «cada día»."""
    texto = texto_intervalo(segundos)
    if texto.startswith("1 "):
        texto = texto[2:]
    return "cada " + texto


def texto_intervalo(segundos):
    """60 → «1 minuto»; 300 → «5 minutos»; 86400 → «1 día»."""
    s = int(segundos)
    for unidad, nombre, plural in ((604800, "semana", "semanas"), (86400, "día", "días"), (3600, "hora", "horas"),
                                   (60, "minuto", "minutos"), (1, "segundo", "segundos")):
        if s >= unidad and s % unidad == 0:
            n = s // unidad
            return "%d %s" % (n, nombre if n == 1 else plural)
    return "%d segundos" % s


def numero(valor):
    """3.5 → «3,5»; 4.0 → «4»: con coma, como se escribe en español."""
    return ("%g" % float(valor)).replace(".", ",")


def tamano_legible(octetos):
    """1536 → «1,5 KB»."""
    octetos = float(octetos)
    for unidad in ("bytes", "KB", "MB", "GB", "TB"):
        if abs(octetos) < 1024 or unidad == "TB":
            if unidad == "bytes":
                return "%d bytes" % octetos
            return ("%.1f %s" % (octetos, unidad)).replace(".", ",").replace(",0 ", " ")
        octetos /= 1024.0
    return "%d bytes" % octetos


def leer_tamano(texto):
    """«100MB», «1,5 GB», «500k» → bytes. Un número solo son megas."""
    if isinstance(texto, (int, float)):
        return int(texto)
    t = llano(texto).strip().replace(",", ".").replace(" ", "")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([kmgt]?)(?:i?b|bytes?|megas?|gigas?)?", t)
    if not m:
        raise ValueError("No entiendo «%s»: escribe por ejemplo 500KB, 100MB o 2GB." % texto)
    letra = m.group(2) or ("g" if "giga" in t else "m")
    return int(float(m.group(1)) * 1024 ** "bkmgt".index(letra))


def _carpetas_xdg():
    """Las carpetas de usuario de Linux (~/.config/user-dirs.dirs), que pueden estar en otro idioma."""
    encontradas = {}
    archivo = os.path.join(os.path.expanduser("~"), ".config", "user-dirs.dirs")
    try:
        with open(archivo, encoding="utf-8") as f:
            for linea in f:
                m = re.match(r'\s*(XDG_\w+_DIR)\s*=\s*"(.*)"', linea)
                if m:
                    encontradas[m.group(1)] = m.group(2).replace("$HOME", os.path.expanduser("~"))
    except OSError:
        pass
    return encontradas


def ruta(texto):
    """La ruta completa de una carpeta o un archivo: entiende «~», «descargas», «escritorio», «aquí»..."""
    t = os.path.expandvars(os.path.expanduser(str(texto or "").strip().strip("\"'«»")))
    clave = llano(t).strip().strip("/\\")
    if clave in ("", ".", "aqui", "esta carpeta", "la carpeta actual", "carpeta actual"):
        return os.getcwd()
    if clave in ("personal", "casa", "inicio", "mi carpeta personal", "home"):
        return os.path.expanduser("~")
    if clave in ("temporales", "temporal", "archivos temporales", "temp", "tmp"):
        return tempfile.gettempdir()
    clave = re.sub(r"^(?:mis|mi|la carpeta|carpeta)\s+", "", clave)
    if clave in _CARPETAS_DE_USUARIO and not os.path.exists(t):
        variable, nombres = _CARPETAS_DE_USUARIO[clave]
        xdg = _carpetas_xdg().get(variable)
        if xdg and os.path.isdir(xdg):
            return xdg
        casa = os.path.expanduser("~")
        for nombre in nombres:
            if os.path.isdir(os.path.join(casa, nombre)):
                return os.path.join(casa, nombre)
        return os.path.join(casa, nombres[0])
    if t and not os.path.isabs(t) and not os.path.exists(t) and not re.search(r"[/\\\\]", t):
        encontrada = _buscar_carpeta(t)
        if encontrada:
            return encontrada
    return os.path.abspath(t)


def _buscar_carpeta(nombre):
    """«ventas» (si no está aquí): la carpeta que se llame así en tu carpeta personal o en Documentos, Escritorio..."""
    buscado = llano(nombre).strip()
    casa = os.path.expanduser("~")
    sitios = [casa] + [os.path.join(casa, n) for _, (_, nombres) in sorted(_CARPETAS_DE_USUARIO.items()) for n in nombres]
    sitios += [v for v in _carpetas_xdg().values() if v]
    vistos = set()
    for sitio in sitios:
        if sitio in vistos or not os.path.isdir(sitio):
            continue
        vistos.add(sitio)
        try:
            for entrada in os.listdir(sitio):
                if llano(entrada).strip() == buscado and os.path.isdir(os.path.join(sitio, entrada)):
                    return os.path.join(sitio, entrada)
        except OSError:
            continue
    return ""


def tipo_de(archivo):
    """«Imágenes», «Documentos»... según la extensión («Otros» si no se conoce)."""
    extension = os.path.splitext(str(archivo))[1].lower()
    for tipo, extensiones in TIPOS_DE_ARCHIVO.items():
        if extension in extensiones:
            return tipo
    return "Otros"


def extensiones_de(texto):
    """«pdf, .txt jpg» → [".pdf", ".txt", ".jpg"]; «fotos» → las de las imágenes."""
    if isinstance(texto, (list, tuple)):
        partes = [str(p) for p in texto]
    else:
        partes = re.split(r"[\s,;]+", str(texto or ""))
    salida = []
    for parte in partes:
        p = llano(parte).strip().strip(".")
        if not p:
            continue
        for tipo, extensiones in TIPOS_DE_ARCHIVO.items():
            if p in (llano(tipo), llano(tipo).rstrip("s"), {"imagenes": "fotos", "videos": "peliculas",
                                                              "musica": "canciones"}.get(llano(tipo), "-")):
                salida.extend(extensiones)
                break
        else:
            salida.append("." + p)
    return sorted(set(salida))


def _imprimir(texto=""):
    try:
        print(texto, flush=True)
    except UnicodeEncodeError:  # consolas antiguas de Windows
        codificacion = getattr(sys.stdout, "encoding", None) or "ascii"
        print(str(texto).encode(codificacion, "replace").decode(codificacion), flush=True)


def _es_medida(elemento):
    """Una medida: lo que devuelve un paso que mira algo («la batería está al 80 %»)."""
    return isinstance(elemento, dict) and "texto" in elemento and "cumple" in elemento


class _FinDeVuelta(Exception):
    """Un paso dice que en esta vuelta no hay nada más que hacer (la condición no se cumple)."""


class Herramienta:
    """Lo común de todas las herramientas: ajustes, menú, modos automáticos, avisos y registro."""

    def __init__(self, nombre, descripcion, archivo, ajustes, pasos, modo="una_vez", intervalo=0, a_las="",
                 vigila="", peligrosa=False, pidio="", subcarpetas=False, filtro="", dias=(), fijos=None,
                 obligatorios=(), sin_preguntar=False):
        self.nombre = nombre
        self.descripcion = descripcion
        self.archivo = os.path.abspath(archivo)
        base = os.path.splitext(self.archivo)[0]
        self.ruta_ajustes = base + ".ajustes.json"
        self.ruta_estado = base + ".estado.json"
        self.ruta_registro = base + ".registro.txt"
        self.definicion = list(ajustes)
        self.pasos = list(pasos)
        self.modo = modo
        self.intervalo = int(intervalo or 0)
        self.a_las = a_las or ""
        self.vigila = vigila  # el ajuste con la carpeta que se vigila
        self.filtro = filtro  # el ajuste con las extensiones que se vigilan
        self.subcarpetas = subcarpetas
        self.dias = sorted(set(dias or ()))  # días de la semana (0 = lunes) en los que toca, si se ha dicho
        self.peligrosa = peligrosa
        self.pidio = pidio
        self.interactiva = sys.stdin is not None and sys.stdin.isatty()
        self.simulacro = False
        self.sin_preguntar = bool(sin_preguntar)  # se pidió «sin preguntar»: como --si
        self.si = self.sin_preguntar
        self.voz = False
        self.hechos = 0
        self.nuevos = None  # los archivos que acaban de llegar (cuando vigila una carpeta)
        self.obligatorios = list(obligatorios)
        self.aj = {clave: defecto for clave, _, _, defecto in self.definicion}
        self.aj.update(self._leer_json(self.ruta_ajustes, {}))
        self.aj.update(fijos or {})  # lo que se pidió y no es un ajuste: no se pregunta ni se cambia
        self.estado = self._leer_json(self.ruta_estado, {})

    # ------------------------------------------------------------------ guardar
    @staticmethod
    def _leer_json(ruta_json, defecto):
        try:
            with open(ruta_json, encoding="utf-8") as f:
                datos = json.load(f)
            return datos if isinstance(datos, type(defecto)) else defecto
        except (OSError, ValueError):
            return defecto

    @staticmethod
    def _escribir_json(ruta_json, datos):
        try:
            with open(ruta_json, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=2, default=str)
        except OSError:
            pass

    def guardar_estado(self):
        self._escribir_json(self.ruta_estado, self.estado)

    # ------------------------------------------------------------------ decir
    def decir(self, texto=""):
        _imprimir(texto)

    def contar(self, texto):
        """Dice algo que se ha hecho y lo apunta en el registro."""
        self.hechos += 1
        _imprimir("  " + texto)
        self.registrar(texto)

    def registrar(self, texto):
        try:
            with open(self.ruta_registro, "a", encoding="utf-8") as f:
                f.write("[%s] %s\n" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), texto))
        except OSError:
            pass

    def tabla(self, filas, cabecera=None, maximo=200):
        """Enseña filas (tuplas o diccionarios) en columnas."""
        filas = list(filas)
        if not filas:
            self.decir("  (nada)")
            return
        if isinstance(filas[0], dict):
            cabecera = cabecera or list(filas[0].keys())
            filas = [[fila.get(c, "") for c in cabecera] for fila in filas]
        texto = [[str(c) for c in fila] for fila in filas[:maximo]]
        if cabecera:
            texto.insert(0, [str(c) for c in cabecera])
        anchos = [max(len(fila[i]) if i < len(fila) else 0 for fila in texto) for i in range(max(len(f) for f in texto))]
        for numero, fila in enumerate(texto):
            self.decir("  " + "  ".join(c.ljust(anchos[i]) for i, c in enumerate(fila)).rstrip())
            if numero == 0 and cabecera:
                self.decir("  " + "  ".join("-" * a for a in anchos))
        if len(filas) > maximo:
            self.decir("  ... y %d más." % (len(filas) - maximo))

    def avisar(self, mensaje):
        """Avisa: en la pantalla, con un pitido, con una notificación del escritorio y, si se quiere, en voz alta."""
        _imprimir("\a>>> AVISO: %s" % mensaje)
        self.registrar("AVISO: %s" % mensaje)
        if self.simulacro:
            return
        try:
            if sys.platform == "darwin":
                subprocess.Popen(["osascript", "-e", 'display notification "%s" with title "%s"'
                                  % (mensaje.replace('"', "'"), self.nombre.replace('"', "'"))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif os.name == "nt":
                guion = ("Add-Type -AssemblyName System.Windows.Forms; $n = New-Object System.Windows.Forms.NotifyIcon;"
                         " $n.Icon = [System.Drawing.SystemIcons]::Information; $n.Visible = $true;"
                         " $n.ShowBalloonTip(8000, '%s', '%s', 'Info'); Start-Sleep 9; $n.Dispose()"
                         % (self.nombre.replace("'", ""), mensaje.replace("'", "")))
                subprocess.Popen(["powershell", "-NoProfile", "-Command", guion],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) and shutil.which("notify-send"):
                subprocess.Popen(["notify-send", self.nombre, mensaje], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
        if self.voz or self.aj.get("voz"):
            self.hablar(mensaje)

    def avisar_si(self, condicion, clave, mensaje, al_volver=""):
        """Avisa cuando ``condicion`` empieza a cumplirse (no en cada vuelta); ``al_volver`` cuando deja de cumplirse."""
        avisos = self.estado.setdefault("avisos", {})
        antes = avisos.get(clave, False)
        if condicion and not antes:
            self.avisar(mensaje)
        elif not condicion and antes and al_volver:
            self.avisar(al_volver)
        avisos[clave] = bool(condicion)
        self.guardar_estado()

    def hablar(self, texto):
        """Lo dice en voz alta, si el ordenador sabe hablar."""
        if sys.platform == "darwin":
            ordenes = [["say", texto]]
        elif os.name == "nt":
            ordenes = [["powershell", "-NoProfile", "-Command",
                        "Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer)"
                        ".Speak('%s')" % texto.replace("'", "")]]
        else:
            ordenes = [["espeak-ng", "-v", "es", texto], ["espeak", "-v", "es", texto], ["spd-say", "-l", "es", texto]]
        for orden in ordenes:
            if shutil.which(orden[0]):
                try:
                    subprocess.run(orden, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
                    return True
                except (OSError, subprocess.SubprocessError):
                    continue
        return False

    # ------------------------------------------------------------------ preguntar
    def preguntar(self, pregunta, defecto=""):
        if not self.interactiva:
            return defecto
        pista = " [%s]" % defecto if defecto not in ("", None) else ""
        try:
            respuesta = input("%s%s: " % (pregunta, pista)).strip()
        except EOFError:
            return defecto
        return respuesta if respuesta else defecto

    def confirmar(self, pregunta):
        """¿Seguir con algo que no se puede deshacer? En automático, solo con --si; en simulacro, sí (no se hace nada)."""
        if self.simulacro or self.si:
            return True
        if not self.interactiva:
            self.decir("  (No lo hago sin preguntar: para que lo haga solo, usa --si.)")
            return False
        try:
            return llano(input("%s [s/N]: " % pregunta).strip()) in ("s", "si", "y", "yes", "vale", "ok")
        except EOFError:
            return False

    # ------------------------------------------------------------------ archivos
    @staticmethod
    def ruta(texto):
        return ruta(texto)

    @staticmethod
    def _libre(destino):
        """El mismo nombre si no existe; si existe, «nombre (2).ext», «nombre (3).ext»..."""
        if not os.path.exists(destino):
            return destino
        base, extension = os.path.splitext(destino)
        i = 2
        while os.path.exists("%s (%d)%s" % (base, i, extension)):
            i += 1
        return "%s (%d)%s" % (base, i, extension)

    def crear_carpeta(self, carpeta):
        carpeta = ruta(carpeta)
        if not os.path.isdir(carpeta):
            if self.simulacro:
                self.contar("(simulacro) Crearía la carpeta %s" % carpeta)
            else:
                os.makedirs(carpeta, exist_ok=True)
        return carpeta

    def mover(self, origen, carpeta, nombre=None):
        """Mueve un archivo a una carpeta (sin pisar nada) y devuelve dónde ha quedado."""
        carpeta = self.crear_carpeta(carpeta)
        destino = self._libre(os.path.join(carpeta, nombre or os.path.basename(origen)))
        if os.path.abspath(origen) == os.path.abspath(destino):
            return origen
        if self.simulacro:
            self.contar("(simulacro) Movería %s a %s" % (os.path.basename(origen), carpeta))
            return destino
        shutil.move(origen, destino)
        self.contar("Movido: %s -> %s" % (os.path.basename(origen), destino))
        return destino

    def copiar(self, origen, carpeta, nombre=None):
        carpeta = self.crear_carpeta(carpeta)
        destino = self._libre(os.path.join(carpeta, nombre or os.path.basename(origen.rstrip("/\\"))))
        if self.simulacro:
            self.contar("(simulacro) Copiaría %s a %s" % (os.path.basename(origen), carpeta))
            return destino
        if os.path.isdir(origen):
            shutil.copytree(origen, destino)
        else:
            shutil.copy2(origen, destino)
        self.contar("Copiado: %s -> %s" % (os.path.basename(origen), destino))
        return destino

    def renombrar(self, origen, nuevo):
        destino = self._libre(os.path.join(os.path.dirname(origen), nuevo))
        if os.path.basename(origen) == nuevo:
            return origen
        if self.simulacro:
            self.contar("(simulacro) Renombraría %s a %s" % (os.path.basename(origen), os.path.basename(destino)))
            return destino
        os.rename(origen, destino)
        self.contar("Renombrado: %s -> %s" % (os.path.basename(origen), os.path.basename(destino)))
        return destino

    def a_la_papelera(self, archivo):
        """Lo manda a la papelera del sistema (o a la carpeta «papelera» de la herramienta); se puede recuperar."""
        archivo = os.path.abspath(archivo)
        if self.simulacro:
            self.contar("(simulacro) Mandaría a la papelera %s" % archivo)
            return None
        destino = None
        casa = os.path.expanduser("~")
        if sys.platform.startswith("linux"):
            papelera = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(casa, ".local", "share"), "Trash")
            try:
                os.makedirs(os.path.join(papelera, "files"), exist_ok=True)
                os.makedirs(os.path.join(papelera, "info"), exist_ok=True)
                destino = self._libre(os.path.join(papelera, "files", os.path.basename(archivo)))
                with open(os.path.join(papelera, "info", os.path.basename(destino) + ".trashinfo"), "w",
                          encoding="utf-8") as info:
                    info.write("[Trash Info]\nPath=%s\nDeletionDate=%s\n"
                               % (archivo, datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")))
            except OSError:
                destino = None
        elif sys.platform == "darwin" and os.path.isdir(os.path.join(casa, ".Trash")):
            destino = self._libre(os.path.join(casa, ".Trash", os.path.basename(archivo)))
        if destino is None:
            carpeta = os.path.join(os.path.dirname(self.archivo), "papelera")
            os.makedirs(carpeta, exist_ok=True)
            destino = self._libre(os.path.join(carpeta, os.path.basename(archivo)))
        shutil.move(archivo, destino)
        self.contar("A la papelera: %s" % archivo)
        return destino

    def borrar(self, archivo, definitivo=False):
        """Borra un archivo o una carpeta: a la papelera, salvo que se pida que sea para siempre."""
        if not definitivo:
            return self.a_la_papelera(archivo)
        if self.simulacro:
            self.contar("(simulacro) Borraría para siempre %s" % archivo)
            return None
        if os.path.isdir(archivo) and not os.path.islink(archivo):
            shutil.rmtree(archivo)
        else:
            os.remove(archivo)
        self.contar("Borrado para siempre: %s" % archivo)
        return None

    def leer(self, archivo):
        """El texto de un archivo (en UTF-8 o, si no, en Latin-1)."""
        for codificacion in ("utf-8", "latin-1"):
            try:
                with open(archivo, encoding=codificacion) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
        return ""

    def escribir(self, archivo, texto, anadir=False):
        archivo = ruta(archivo)
        if self.simulacro:
            self.contar("(simulacro) Escribiría en %s" % archivo)
            return archivo
        carpeta = os.path.dirname(archivo)
        if carpeta:
            os.makedirs(carpeta, exist_ok=True)
        with open(archivo, "a" if anadir else "w", encoding="utf-8", newline="") as f:
            f.write(texto)
        return archivo

    def guardar(self, datos, archivo, anadir=False):
        """Guarda datos en un archivo .csv, .json o de texto (según cómo acabe su nombre)."""
        archivo = ruta(archivo)
        if self.simulacro:
            self.contar("(simulacro) Guardaría el resultado en %s" % archivo)
            return archivo
        carpeta = os.path.dirname(archivo)
        if carpeta:
            os.makedirs(carpeta, exist_ok=True)
        extension = os.path.splitext(archivo)[1].lower()
        if isinstance(datos, (str, int, float, bool)) or datos is None:
            filas = [{"fecha": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "valor": datos}]
        elif isinstance(datos, dict):
            filas = [datos]
        else:
            filas = [f if isinstance(f, dict) else {"valor": f} if not isinstance(f, (list, tuple)) else
                     {"columna%d" % (i + 1): c for i, c in enumerate(f)} for f in datos]
        if extension == ".json":
            anteriores = self._leer_json(archivo, []) if anadir else []
            self._escribir_json(archivo, anteriores + filas)
        elif extension in (".csv", ".tsv"):
            nuevo = not (anadir and os.path.exists(archivo))
            columnas = list(dict.fromkeys(c for f in filas for c in f))
            with open(archivo, "a" if anadir else "w", encoding="utf-8", newline="") as f:
                escritor = csv.DictWriter(f, fieldnames=columnas, delimiter="\t" if extension == ".tsv" else ",")
                if nuevo:
                    escritor.writeheader()
                escritor.writerows(filas)
        else:
            with open(archivo, "a" if anadir else "w", encoding="utf-8") as f:
                for fila in filas:
                    f.write("  ".join("%s" % v for v in fila.values()) + "\n")
        self.contar("Guardado en %s" % archivo)
        return archivo

    def archivos(self, carpeta, subcarpetas=False, extensiones=None, ocultos=False):
        """Los archivos de una carpeta (y de sus subcarpetas, si se pide), sin los de la propia herramienta."""
        carpeta = ruta(carpeta)
        if not os.path.isdir(carpeta):
            raise FileNotFoundError("No existe la carpeta %s" % carpeta)
        extensiones = tuple(extensiones_de(extensiones)) if extensiones else ()
        propios = {self.archivo, self.ruta_ajustes, self.ruta_estado, self.ruta_registro}
        for actual, carpetas, nombres in os.walk(carpeta):
            if not ocultos:
                carpetas[:] = [c for c in carpetas if not c.startswith(".")]
            carpetas.sort()
            for nombre in sorted(nombres):
                completo = os.path.join(actual, nombre)
                if (not ocultos and nombre.startswith(".")) or completo in propios:
                    continue
                if extensiones and not nombre.lower().endswith(extensiones):
                    continue
                yield completo
            if not subcarpetas:
                break

    @staticmethod
    def huella(archivo, algoritmo="sha256"):
        """La huella (hash) de un archivo: dos archivos con la misma huella son iguales."""
        h = hashlib.new(algoritmo)
        with open(archivo, "rb") as f:
            for trozo in iter(lambda: f.read(1024 * 1024), b""):
                h.update(trozo)
        return h.hexdigest()

    # ------------------------------------------------------------------ dar vueltas
    def parar(self):
        """En esta vuelta no se hace nada más (por ejemplo, porque la condición no se cumple)."""
        raise _FinDeVuelta()

    def vuelta(self, entrada=None):
        """Hace los pasos uno detrás de otro: lo que devuelve cada uno es la entrada del siguiente."""
        self.nuevos = entrada if isinstance(entrada, list) else None
        salida = entrada
        try:
            for paso in self.pasos:
                nueva = paso(self, self.aj, salida)
                if _es_medida(nueva) and (_es_medida(salida) or (isinstance(salida, list) and salida
                                                                and all(_es_medida(e) for e in salida))):
                    salida = (salida if isinstance(salida, list) else [salida]) + [nueva]  # varias medidas juntas
                else:
                    salida = nueva
        except _FinDeVuelta:
            return None
        except KeyboardInterrupt:
            raise
        except Exception as error:  # en automático, un fallo no para la herramienta: se dice y se apunta
            self.decir("  Error: %s" % (error,))
            self.registrar("ERROR: %s" % (error,))
            return None
        finally:
            self.guardar_estado()
        return salida

    @staticmethod
    def _dormir(segundos):
        fin = time.time() + segundos
        while True:
            queda = fin - time.time()
            if queda <= 0:
                return
            time.sleep(min(queda, 0.5))

    @staticmethod
    def _proxima(a_las, cada_dias=1, dias=()):
        """La próxima vez que el reloj marque «HH:MM» (hoy o, si ya ha pasado, dentro de ``cada_dias`` días),
        en uno de los ``dias`` de la semana si se han dicho (0 = lunes)."""
        horas, minutos = (int(x) for x in a_las.split(":")[:2])
        ahora = datetime.datetime.now()
        objetivo = ahora.replace(hour=horas, minute=minutos, second=0, microsecond=0)
        if dias:
            while objetivo <= ahora or objetivo.weekday() not in dias:
                objetivo += datetime.timedelta(days=1)
            return objetivo
        if objetivo <= ahora:
            objetivo += datetime.timedelta(days=max(1, cada_dias))
        return objetivo

    def cada(self, intervalo, veces=None, a_las=""):
        """Lo hace una y otra vez: cada ``intervalo`` segundos, o cada día a la hora ``a_las``."""
        vueltas = 0
        if a_las:
            self.decir("Lo haré %s a las %s. Pulsa Ctrl+C para parar." % (self._cuando_toca(intervalo), a_las))
        else:
            self.decir("Lo haré %s. Pulsa Ctrl+C para parar." % cada(intervalo))
        while True:
            if a_las:
                cuando = self._proxima(a_las, max(1, int(intervalo // 86400) or 1) if vueltas else 1, self.dias)
                self.decir("Próxima vez: %s" % cuando.strftime("%d/%m/%Y %H:%M"))
                self._dormir((cuando - datetime.datetime.now()).total_seconds())
            self.decir("[%s]" % datetime.datetime.now().strftime("%H:%M:%S"))
            self.vuelta()
            vueltas += 1
            if veces and vueltas >= veces:
                return 0
            if not a_las:
                self._dormir(intervalo)

    _DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábados", "domingos")

    def _cuando_toca(self, intervalo):
        """«cada día», «los lunes y jueves», «de lunes a viernes», «cada 2 días»."""
        if self.dias:
            if self.dias == [0, 1, 2, 3, 4]:
                return "de lunes a viernes"
            if self.dias == [5, 6]:
                return "los fines de semana"
            nombres = [self._DIAS[d] for d in self.dias]
            return "los " + (", ".join(nombres[:-1]) + " y " + nombres[-1] if len(nombres) > 1 else nombres[0])
        return cada(max(intervalo, 86400))

    def hasta(self, intervalo, veces=None):
        """Lo repite hasta que un paso diga que ya está (devuelva algo verdadero)."""
        vueltas = 0
        self.decir("Lo repito %s hasta que se cumpla. Pulsa Ctrl+C para parar." % cada(intervalo))
        while True:
            resultado = self.vuelta()
            if isinstance(resultado, list) and resultado and all(_es_medida(e) for e in resultado):
                hecho = any(e.get("cumple") for e in resultado)
            elif _es_medida(resultado):
                hecho = bool(resultado.get("cumple"))
            else:
                hecho = bool(resultado)
            if hecho:
                self.decir("Ya está.")
                return 0
            vueltas += 1
            if veces and vueltas >= veces:
                return 1
            self._dormir(intervalo)

    def _foto(self, carpeta, extensiones):
        foto = {}
        for archivo in self.archivos(carpeta, self.subcarpetas, extensiones):
            if archivo.lower().endswith(_A_MEDIAS) or os.path.basename(archivo).startswith("~$"):
                continue
            try:
                datos = os.stat(archivo)
            except OSError:
                continue
            foto[archivo] = (datos.st_size, datos.st_mtime)
        return foto

    def vigilar(self, carpeta, intervalo=5, veces=None, extensiones=None, tambien_los_que_hay=False):
        """Mira la carpeta cada poco y, cuando llegan archivos nuevos (ya terminados), hace los pasos con ellos."""
        carpeta = ruta(carpeta)
        if not os.path.isdir(carpeta):
            self.decir("No existe la carpeta %s." % carpeta)
            return 1
        que = ("los archivos %s" % ", ".join(extensiones_de(extensiones))) if extensiones else "los archivos nuevos"
        self.decir("Vigilando %s en %s (miro cada %s). Pulsa Ctrl+C para parar."
                   % (que, carpeta, texto_intervalo(intervalo)))
        vistos = {} if tambien_los_que_hay else self._foto(carpeta, extensiones)
        esperando = {}
        vueltas = 0
        while True:
            actual = self._foto(carpeta, extensiones)
            listos = []
            for archivo, datos in actual.items():
                if vistos.get(archivo) == datos:
                    continue
                terminado = esperando.get(archivo) == datos or time.time() - datos[1] > 3
                if terminado:
                    listos.append(archivo)
                    esperando.pop(archivo, None)
                else:
                    esperando[archivo] = datos  # aún se está escribiendo: a la siguiente
            for archivo in list(vistos):
                if archivo not in actual:
                    del vistos[archivo]
            if listos:
                self.decir("[%s] %d archivo(s) nuevo(s)" % (datetime.datetime.now().strftime("%H:%M:%S"), len(listos)))
                self.vuelta(sorted(listos))
                vistos = self._foto(carpeta, extensiones)  # lo que han dejado los pasos ya no es nuevo
                for archivo in esperando:
                    vistos.pop(archivo, None)
            vueltas += 1
            if veces and vueltas >= veces:
                return 0
            self._dormir(intervalo)

    def arrancar(self, una_vez=False, veces=None, intervalo=None, a_las=None):
        """Hace lo que tiene que hacer, según su modo (una vez, cada cierto tiempo, vigilando o hasta que pase algo)."""
        intervalo = intervalo or self.intervalo or 60
        a_las = self.a_las if a_las is None else a_las
        try:
            if self.modo == "vigilar":
                carpeta = self.aj.get(self.vigila, ".")
                extensiones = self.aj.get(self.filtro) if self.filtro else None
                if una_vez:
                    self.decir("Mirando %s una vez." % ruta(carpeta))
                    self.vuelta(sorted(self._foto(carpeta, extensiones)))
                    return 0
                return self.vigilar(carpeta, intervalo, veces, extensiones)
            if self.modo == "esperar" and not una_vez:
                if a_las:
                    cuando = self._proxima(a_las, 1, self.dias)
                    espera = (cuando - datetime.datetime.now()).total_seconds()
                    self.decir("Lo haré el %s a las %s. Pulsa Ctrl+C para cancelar." % (cuando.strftime("%d/%m"), a_las))
                else:
                    espera = intervalo
                    self.decir("Lo haré dentro de %s (a las %s). Pulsa Ctrl+C para cancelar."
                               % (texto_intervalo(intervalo),
                                  (datetime.datetime.now() + datetime.timedelta(seconds=intervalo)).strftime("%H:%M")))
                self._dormir(espera)
                resultado = self.vuelta()
                return 0 if resultado is not False else 1
            if una_vez or self.modo == "una_vez":
                resultado = self.vuelta()
                return 0 if resultado is not False else 1
            if self.modo == "hasta":
                return self.hasta(intervalo, veces)
            return self.cada(intervalo, veces, a_las)
        except KeyboardInterrupt:
            self.decir("\nParado.")
            return 0
        finally:
            self.guardar_estado()

    # ------------------------------------------------------------------ ajustes
    def convertir(self, valor, tipo):
        """El valor de un ajuste escrito como texto, en su tipo («5m» → 300 si es un intervalo)."""
        if tipo in ("entero", "numero", "decimal", "puerto"):
            numero = float(str(valor).replace(",", ".").replace("%", "").strip())
            return int(numero) if tipo in ("entero", "puerto") else numero
        if tipo == "si_no":
            return llano(valor).strip() in ("s", "si", "y", "yes", "1", "true", "verdadero", "vale")
        if tipo == "intervalo":
            return leer_intervalo(valor)
        if tipo == "tamano":
            return leer_tamano(valor)
        if tipo == "extensiones":
            return extensiones_de(valor)
        if tipo == "lista":
            return [p.strip() for p in re.split(r"[,;]+", str(valor)) if p.strip()] if not isinstance(valor, list) else valor
        if tipo == "puertos":
            return leer_puertos(valor)
        if tipo == "hora":
            m = re.fullmatch(r"(\d{1,2})(?:[:.h](\d{2}))?", str(valor).strip())
            if not m or int(m.group(1)) > 23:
                raise ValueError("Escribe la hora así: 08:30")
            return "%02d:%s" % (int(m.group(1)), m.group(2) or "00")
        if tipo == "url":
            texto = str(valor).strip()
            return texto if "://" in texto or not texto else "https://" + texto
        return str(valor)

    @staticmethod
    def _bonito(valor, tipo):
        if tipo == "intervalo":
            return texto_intervalo(valor)
        if tipo == "tamano":
            return tamano_legible(valor)
        if tipo == "si_no":
            return "sí" if valor else "no"
        if isinstance(valor, (list, tuple)):
            return ", ".join(str(v) for v in valor) if valor else "(todos)"
        return str(valor)

    def cambiar_ajustes(self, solo_vacios=False):
        """Pregunta cada ajuste (con lo que vale ahora entre corchetes) y los guarda para la próxima vez."""
        if not self.definicion:
            self.decir("Esta herramienta no tiene ajustes.")
            return
        self.decir("Pulsa Intro para dejar lo que hay entre corchetes.")
        for clave, pregunta, tipo, _ in self.definicion:
            if solo_vacios and self.aj.get(clave) not in ("", None):
                continue
            while True:
                actual = self._bonito(self.aj.get(clave), tipo)
                respuesta = self.preguntar(pregunta, actual)
                try:
                    if respuesta == actual:
                        break
                    if tipo == "extensiones" and llano(respuesta) in ("todos", "(todos)", "todas"):
                        self.aj[clave] = []
                        break
                    self.aj[clave] = self.convertir(respuesta, tipo)
                    break
                except ValueError as error:
                    self.decir("  %s" % error)
            if tipo == "carpeta" and self.aj.get(clave) and not os.path.isdir(ruta(self.aj[clave])):
                self.decir("  (La carpeta %s no existe todavía: se creará cuando haga falta.)" % ruta(self.aj[clave]))
        self._escribir_json(self.ruta_ajustes, {clave: self.aj.get(clave) for clave, _, _, _ in self.definicion})
        self.decir("Ajustes guardados.")

    def faltan(self):
        """Los ajustes que hacen falta y están vacíos."""
        return [clave for clave in self.obligatorios if self.aj.get(clave) in ("", None, [])]

    @staticmethod
    def _etiqueta(pregunta, clave):
        """«¿Cuánto tiempo? (25m, 30s...)» → «cuánto tiempo» (para el resumen de los ajustes)."""
        texto = re.sub(r"\s*\([^)]*\)", "", str(pregunta)).replace("¿", "").replace("?", "").strip().rstrip(":").strip()
        return (texto[:1].lower() + texto[1:]) if texto else clave

    def resumen_de_ajustes(self):
        partes = ["%s: %s" % (self._etiqueta(pregunta, clave), self._bonito(self.aj.get(clave), tipo))
                  for clave, pregunta, tipo, _ in self.definicion]
        if self.modo == "cada" and self.a_las:
            partes.append("%s a las %s" % (self._cuando_toca(self.intervalo or 86400), self.a_las))
        elif self.modo in ("cada", "hasta"):
            partes.append(cada(self.intervalo or 60))
        elif self.modo == "vigilar":
            partes.append("mira " + cada(self.intervalo or 5))
        elif self.modo == "esperar" and self.a_las:
            partes.append("a las %s" % self.a_las)
        elif self.modo == "esperar":
            partes.append("dentro de %s" % texto_intervalo(self.intervalo or 60))
        return " · ".join(partes)

    # ------------------------------------------------------------------ programarla
    def _linea_cron(self):
        orden = '"%s" "%s" --auto' % (sys.executable, self.archivo)
        if self.modo == "vigilar" or (self.modo == "cada" and (self.intervalo or 60) < 60):
            return "@reboot %s >> \"%s\" 2>&1" % (orden, self.ruta_registro)
        orden += " --una-vez"
        segundos = self.intervalo or 86400
        if self.a_las:
            horas, minutos = self.a_las.split(":")
            dias = "*/%d" % (segundos // 86400) if segundos >= 2 * 86400 and segundos % 86400 == 0 else "*"
            semana = ",".join(str((d + 1) % 7) for d in self.dias) if self.dias else "*"
            cuando = "%d %d %s * %s" % (int(minutos), int(horas), dias if not self.dias else "*", semana)
        elif segundos < 3600:
            cuando = "*/%d * * * *" % max(1, segundos // 60)
        elif segundos < 86400:
            cuando = "0 */%d * * *" % max(1, segundos // 3600)
        else:
            cuando = "0 9 */%d * *" % max(1, segundos // 86400)
        return "%s %s >> \"%s\" 2>&1" % (cuando, orden, self.ruta_registro)

    def programar(self, quitar=False):
        """Que se ponga en marcha sola (con cron en Linux y Mac, con el Programador de tareas en Windows)."""
        marca = "# herramienta: %s" % self.archivo
        if os.name == "nt":
            nombre = "herramienta_" + re.sub(r"\W+", "_", os.path.splitext(os.path.basename(self.archivo))[0])
            if quitar:
                orden = ["schtasks", "/Delete", "/F", "/TN", nombre]
            else:
                segundos = self.intervalo or 86400
                tarea = '"%s" "%s" --auto --una-vez' % (sys.executable, self.archivo)
                if self.a_las and self.dias:
                    dias = ",".join(("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")[d] for d in self.dias)
                    orden = ["schtasks", "/Create", "/F", "/SC", "WEEKLY", "/D", dias, "/ST", self.a_las, "/TN", nombre, "/TR", tarea]
                elif self.a_las:
                    orden = ["schtasks", "/Create", "/F", "/SC", "DAILY", "/ST", self.a_las, "/TN", nombre, "/TR", tarea]
                elif segundos < 3600:
                    orden = ["schtasks", "/Create", "/F", "/SC", "MINUTE", "/MO", str(max(1, segundos // 60)), "/TN", nombre, "/TR", tarea]
                else:
                    orden = ["schtasks", "/Create", "/F", "/SC", "HOURLY", "/MO", str(max(1, segundos // 3600)), "/TN", nombre, "/TR", tarea]
            if not self.confirmar("Voy a %s la tarea «%s» en el Programador de tareas. ¿Sigo?" % ("quitar" if quitar else "crear", nombre)):
                return 1
            return subprocess.call(orden)
        if not shutil.which("crontab"):
            self.decir("Este ordenador no tiene «crontab». Para que vaya sola, déjala abierta con: %s --auto" % self.archivo)
            return 1
        anterior = subprocess.run(["crontab", "-l"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  universal_newlines=True).stdout
        lineas = [l for l in anterior.splitlines() if not l.endswith(marca)]
        if not quitar:
            linea = self._linea_cron()
            self.decir("Se añadirá esta línea a tu crontab:\n  %s" % linea)
            lineas.append("%s %s" % (linea, marca))
        if not self.confirmar("¿%s?" % ("La quito" if quitar else "La añado")):
            return 1
        resultado = subprocess.run(["crontab", "-"], input="\n".join(lineas) + "\n", universal_newlines=True)
        if resultado.returncode == 0:
            self.decir("Hecho: %s." % ("ya no se pondrá en marcha sola" if quitar else "se pondrá en marcha sola"))
        return resultado.returncode

    # ------------------------------------------------------------------ menú
    def ver_registro(self, lineas=30):
        try:
            with open(self.ruta_registro, encoding="utf-8") as f:
                todo = f.read().splitlines()
        except OSError:
            todo = []
        if not todo:
            self.decir("Todavía no ha hecho nada.")
            return
        for linea in todo[-lineas:]:
            self.decir(linea)

    def menu(self):
        if (not os.path.exists(self.ruta_ajustes) or self.faltan()) and self.definicion:
            self.decir("== %s ==\n%s\n" % (self.nombre, self.descripcion))
            self.decir("Primero, los ajustes (se guardan para la próxima vez).")
            self.cambiar_ajustes()
        while True:
            self.decir("\n== %s ==" % self.nombre)
            self.decir(self.descripcion)
            if self.definicion or self.modo != "una_vez":
                self.decir("(%s)" % self.resumen_de_ajustes())
            opciones = [("Hacerlo ahora", lambda: self.arrancar(una_vez=True))]
            if self.modo == "vigilar":
                opciones.insert(0, ("Empezar a vigilar", lambda: self.arrancar()))
            elif self.modo == "esperar":
                cuando = ("hasta las %s" % self.a_las) if self.a_las else texto_intervalo(self.intervalo or 60)
                opciones.insert(0, ("Esperar %s y hacerlo" % cuando, lambda: self.arrancar()))
            elif self.modo in ("cada", "hasta"):
                que = "Que lo haga solo " + cada(self.intervalo or 60)
                if self.modo == "hasta":
                    que = "Repetirlo hasta que se cumpla"
                elif self.a_las:
                    que = "Que lo haga solo %s a las %s" % (self._cuando_toca(self.intervalo or 86400), self.a_las)
                opciones.append((que, lambda: self.arrancar()))
            if self.peligrosa:
                opciones.append(("Probar sin tocar nada (simulacro)", self._simulacro))
            if self.definicion:
                opciones.append(("Cambiar los ajustes", self.cambiar_ajustes))
            if self.modo in ("cada", "vigilar"):
                opciones.append(("Que se ponga en marcha sola (programarla)", self.programar))
            opciones.append(("Ver lo que ha hecho", self.ver_registro))
            for numero, (texto, _) in enumerate(opciones, 1):
                self.decir("  %d) %s" % (numero, texto))
            self.decir("  0) Salir")
            eleccion = self.preguntar("Elige", "")
            if eleccion in ("0", "", "salir", "q"):
                return 0
            if not eleccion.isdigit() or not 1 <= int(eleccion) <= len(opciones):
                self.decir("Elige un número de la lista.")
                continue
            try:
                opciones[int(eleccion) - 1][1]()
            except KeyboardInterrupt:
                self.decir("\nParado.")

    def _simulacro(self):
        self.simulacro = True
        try:
            self.decir("(Simulacro: digo lo que haría, sin tocar nada.)")
            self.arrancar(una_vez=True)
        finally:
            self.simulacro = False

    # ------------------------------------------------------------------ línea de órdenes
    def main(self, argv=None):
        nombre = os.path.basename(self.archivo)
        parser = argparse.ArgumentParser(
            prog=nombre, add_help=False, formatter_class=argparse.RawDescriptionHelpFormatter,
            usage="python3 %s [opciones]" % nombre,
            description="%s: %s\n\nSin opciones enseña un menú. Con --auto lo hace solo." % (self.nombre, self.descripcion),
        )
        parser.add_argument("-h", "--ayuda", "--help", action="help", help="enseña esta ayuda")
        parser.add_argument("--auto", action="store_true", help="hacerlo solo, sin preguntar nada")
        parser.add_argument("--una-vez", action="store_true", help="hacerlo una vez y terminar")
        parser.add_argument("--cada", metavar="TIEMPO", help="repetirlo cada cierto tiempo (30s, 5m, 2h, 1d)")
        parser.add_argument("--a-las", metavar="HH:MM", help="hacerlo cada día a esa hora")
        parser.add_argument("--veces", type=int, metavar="N", help="parar después de N vueltas")
        parser.add_argument("--simulacro", action="store_true", help="decir lo que haría, sin tocar nada")
        parser.add_argument("--si", action="store_true", help="no preguntar antes de lo que no se puede deshacer")
        parser.add_argument("--voz", action="store_true", help="decir los avisos en voz alta")
        parser.add_argument("--ajustes", action="store_true", help="cambiar los ajustes y guardarlos")
        parser.add_argument("--registro", action="store_true", help="enseñar lo que ha hecho")
        parser.add_argument("--programar", action="store_true", help="que se ponga en marcha sola (cron o Programador de tareas)")
        parser.add_argument("--desprogramar", action="store_true", help="que deje de ponerse en marcha sola")
        for clave, pregunta, tipo, _ in self.definicion:
            parser.add_argument("--" + clave.replace("_", "-"), dest="ajuste_" + clave, metavar="VALOR",
                                help=str(pregunta).replace("%", "%%"))
        args = parser.parse_args(argv)
        self.simulacro, self.si, self.voz = args.simulacro, args.si or self.sin_preguntar, args.voz
        for clave, _, tipo, _ in self.definicion:
            valor = getattr(args, "ajuste_" + clave)
            if valor is not None:
                try:
                    self.aj[clave] = self.convertir(valor, tipo)
                except ValueError as error:
                    parser.exit(2, "%s: %s\n" % (nombre, error))
        if args.registro:
            self.ver_registro()
            return 0
        if args.ajustes:
            self.cambiar_ajustes()
            return 0
        if args.programar or args.desprogramar:
            return self.programar(quitar=args.desprogramar)
        intervalo = leer_intervalo(args.cada) if args.cada else None
        a_las = self.convertir(args.a_las, "hora") if args.a_las else None
        if intervalo or a_las:
            if self.modo in ("una_vez", "esperar"):
                self.modo = "cada"
            if a_las and not intervalo:
                intervalo = 86400
        if args.auto or args.una_vez or args.veces or intervalo or a_las or args.simulacro or not self.interactiva:
            faltan = self.faltan()
            if faltan:
                preguntas = {clave: pregunta for clave, pregunta, _, _ in self.definicion}
                for clave in faltan:
                    self.decir("Falta: %s  (ponlo con --%s VALOR, o con --ajustes)"
                               % (preguntas.get(clave, clave), clave.replace("_", "-")))
                return 2
            if self.simulacro:
                self.decir("(Simulacro: digo lo que haría, sin tocar nada.)")
            return self.arrancar(una_vez=args.una_vez or (self.simulacro and not args.veces),
                                 veces=args.veces, intervalo=intervalo, a_las=a_las)
        try:
            return self.menu()
        except KeyboardInterrupt:
            self.decir("\nHasta luego.")
            return 0


def leer_puertos(texto):
    """«22, 80, 443», «1-1024» o «todos» → la lista de puertos."""
    if isinstance(texto, (list, tuple)):
        return [int(p) for p in texto]
    t = llano(texto).strip()
    if t in ("todos", "todo"):
        return list(range(1, 65536))
    if t in ("", "comunes", "los comunes", "habituales"):
        return [21, 22, 23, 25, 53, 80, 110, 139, 143, 443, 445, 993, 995, 1433, 1883, 3306, 3389, 5432, 5900,
                6379, 8000, 8080, 8443, 9000, 27017]
    puertos = []
    for trozo in re.split(r"[\s,;]+", t):
        m = re.fullmatch(r"(\d+)\s*(?:-|a|al|hasta)\s*(\d+)", trozo) if trozo else None
        if m:
            puertos.extend(range(int(m.group(1)), int(m.group(2)) + 1))
        elif trozo.isdigit():
            puertos.append(int(trozo))
        elif trozo:
            raise ValueError("No entiendo los puertos «%s»: escribe por ejemplo 22, 80, 443 o 1-1024." % texto)
    return [p for p in puertos if 0 < p < 65536]
