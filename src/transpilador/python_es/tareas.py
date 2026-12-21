"""Las tareas del día a día con el ordenador, para el objeto ``_es``: buscar archivos,
lo que ocupa una carpeta, mover todas las fotos, abrir un programa o una página,
la batería, la wifi, hacer ping...

Todo sale de Python y de las propias herramientas del sistema (``ping``,
``nmcli``...): ningún servicio de fuera.
"""

from __future__ import annotations

import os
import re
import sys
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

__all__ = ["Tamano", "Tareas", "tamano_legible"]


def tamano_legible(octetos: float) -> str:
    """1536 → «1,5 KB»."""
    for unidad, valor in (("GB", 1024 ** 3), ("MB", 1024 ** 2), ("KB", 1024)):
        if octetos >= valor:
            return "%s %s" % (("%.1f" % (octetos / valor)).replace(".", ",").replace(",0", ""), unidad)
    return "%d bytes" % octetos


class Tamano(int):
    """Un tamaño en bytes que se enseña para leerlo («1,5 MB»), y que sigue siendo un número."""

    def __str__(self) -> str:
        return tamano_legible(int(self))


#: Tipos de archivo que se dicen con una palabra: «mueve las fotos a…».
TIPOS_DE_ARCHIVO: Dict[str, Tuple[str, ...]] = {
    "fotos": (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".heic", ".tif", ".tiff", ".svg", ".raw"),
    "videos": (".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".flv", ".m4v", ".mpg", ".mpeg", ".3gp"),
    "musica": (".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".wma", ".opus"),
    "documentos": (".pdf", ".doc", ".docx", ".odt", ".txt", ".rtf", ".md", ".xls", ".xlsx", ".ods", ".ppt",
                   ".pptx", ".odp", ".csv"),
    "comprimidos": (".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".tgz"),
    "programas": (".py", ".es", ".sh", ".exe", ".bat", ".js", ".html", ".css", ".java", ".c", ".cpp"),
}
#: Otras maneras de nombrar esos tipos.
_OTROS_NOMBRES = {
    "foto": "fotos", "imagen": "fotos", "imagenes": "fotos", "fotografias": "fotos", "fotografia": "fotos",
    "video": "videos", "pelicula": "videos", "peliculas": "videos",
    "cancion": "musica", "canciones": "musica", "audio": "musica", "audios": "musica", "musicas": "musica",
    "documento": "documentos", "pdf": "documentos", "pdfs": "documentos",
    "comprimido": "comprimidos", "zip": "comprimidos", "zips": "comprimidos",
    "programa": "programas", "script": "programas", "scripts": "programas",
}

#: Las carpetas de siempre de cada usuario: cómo se llaman en español y en inglés.
CARPETAS_DE_USUARIO: Dict[str, Tuple[str, Tuple[str, ...]]] = {
    "escritorio": ("DESKTOP", ("Escritorio", "Desktop")),
    "descargas": ("DOWNLOAD", ("Descargas", "Downloads")),
    "documentos": ("DOCUMENTS", ("Documentos", "Documents")),
    "imagenes": ("PICTURES", ("Imágenes", "Imagenes", "Pictures", "Fotos")),
    "fotos": ("PICTURES", ("Imágenes", "Imagenes", "Pictures", "Fotos")),
    "musica": ("MUSIC", ("Música", "Musica", "Music")),
    "videos": ("VIDEOS", ("Vídeos", "Videos", "Movies")),
    "plantillas": ("TEMPLATES", ("Plantillas", "Templates")),
    "publico": ("PUBLICSHARE", ("Público", "Publico", "Public")),
}
_OTRAS_CARPETAS = {"desktop": "escritorio", "downloads": "descargas", "documents": "documentos",
                   "pictures": "imagenes", "music": "musica", "movies": "videos"}

#: Los meses, para el calendario.
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre")

#: Páginas que se abren por su nombre: «abre youtube».
PAGINAS: Dict[str, str] = {
    "google": "https://www.google.com", "youtube": "https://www.youtube.com", "gmail": "https://mail.google.com",
    "correo": "https://mail.google.com", "wikipedia": "https://es.wikipedia.org", "twitter": "https://x.com",
    "x": "https://x.com", "facebook": "https://www.facebook.com", "instagram": "https://www.instagram.com",
    "whatsapp": "https://web.whatsapp.com", "amazon": "https://www.amazon.es", "netflix": "https://www.netflix.com",
    "github": "https://github.com", "spotify": "https://open.spotify.com", "maps": "https://maps.google.com",
    "mapas": "https://maps.google.com", "google maps": "https://maps.google.com", "linkedin": "https://www.linkedin.com",
    "reddit": "https://www.reddit.com", "twitch": "https://www.twitch.tv", "tiktok": "https://www.tiktok.com",
    "outlook": "https://outlook.live.com", "drive": "https://drive.google.com", "traductor": "https://translate.google.com",
}

#: Programas que se abren por lo que son: «abre la calculadora» (en Linux, en Mac y en Windows).
PROGRAMAS: Dict[str, Tuple[Tuple[str, ...], str, str]] = {
    "calculadora": (("gnome-calculator", "kcalc", "galculator", "mate-calc", "xcalc", "qalculate-gtk"), "Calculator", "calc"),
    "terminal": (("x-terminal-emulator", "gnome-terminal", "konsole", "xfce4-terminal", "xterm"), "Terminal", "cmd"),
    "editor": (("gedit", "gnome-text-editor", "kate", "mousepad", "xed", "pluma", "leafpad"), "TextEdit", "notepad"),
    "bloc de notas": (("gedit", "gnome-text-editor", "kate", "mousepad", "xed", "pluma", "leafpad"), "TextEdit", "notepad"),
    "explorador de archivos": (("nautilus", "dolphin", "thunar", "nemo", "caja", "pcmanfm"), "Finder", "explorer"),
    "archivos": (("nautilus", "dolphin", "thunar", "nemo", "caja", "pcmanfm"), "Finder", "explorer"),
    "configuracion": (("gnome-control-center", "systemsettings", "xfce4-settings-manager"), "System Settings", "ms-settings:"),
    "ajustes": (("gnome-control-center", "systemsettings", "xfce4-settings-manager"), "System Settings", "ms-settings:"),
    "monitor del sistema": (("gnome-system-monitor", "ksysguard", "plasma-systemmonitor", "xfce4-taskmanager"), "Activity Monitor", "taskmgr"),
    "administrador de tareas": (("gnome-system-monitor", "ksysguard", "plasma-systemmonitor", "xfce4-taskmanager"), "Activity Monitor", "taskmgr"),
    "paint": (("pinta", "kolourpaint", "mtpaint", "gimp"), "Preview", "mspaint"),
    "camara": (("cheese", "kamoso", "guvcview"), "Photo Booth", "microsoft.windows.camera:"),
}
#: Nombres con los que se conoce un programa y su orden en Linux («abre chrome»).
_ALIAS_DE_PROGRAMA = {
    "chrome": ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"),
    "google chrome": ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"),
    "chromium": ("chromium", "chromium-browser"), "firefox": ("firefox", "firefox-esr"),
    "code": ("code", "codium"), "visual studio code": ("code", "codium"), "vscode": ("code", "codium"),
    "libreoffice": ("libreoffice", "soffice"), "word": ("libreoffice --writer", "lowriter"),
    "excel": ("libreoffice --calc", "localc"), "vlc": ("vlc",), "gimp": ("gimp",), "spotify": ("spotify",),
    "telegram": ("telegram-desktop", "telegram"), "discord": ("discord",), "steam": ("steam",),
}

#: Los archivos de texto que se miran al buscar dentro («busca hola en todos los archivos»).
_MAXIMO_PARA_BUSCAR = 5 * 1024 * 1024
#: Carpetas que no se miran al buscar (son de programas, no de la persona).
_CARPETAS_DE_PROGRAMAS = frozenset([".git", "__pycache__", "node_modules", ".venv", "venv", ".cache", ".mypy_cache"])


def _llano(texto: str) -> str:
    """Sin tildes y en minúsculas («Música» → «musica»)."""
    import unicodedata

    descompuesto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


def _coma_decimal(numero: float) -> str:
    return ("%.1f" % numero).replace(".", ",").replace(",0", "")


def _juntar(nombres: List[str], cuantos: int = 5) -> str:
    """«a, b y c» (y «y 3 más» si son muchos)."""
    if len(nombres) > cuantos:
        return "%s y %d más" % (", ".join(nombres[:cuantos]), len(nombres) - cuantos)
    if len(nombres) <= 1:
        return "".join(nombres)
    return "%s y %s" % (", ".join(nombres[:-1]), nombres[-1])


def _orden_sistema(*partes: str, espera: float = 20) -> Optional[str]:
    """Lo que escribe una orden del sistema; None si no existe o no funciona."""
    import subprocess

    try:
        hecho = subprocess.run(list(partes), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               stdin=subprocess.DEVNULL, timeout=espera)
    except (OSError, subprocess.SubprocessError):
        return None
    return hecho.stdout.decode("utf-8", "replace")


def _es_de_texto(ruta: str) -> bool:
    """True si el archivo se puede leer como texto (no es una foto, un programa...)."""
    try:
        with open(ruta, "rb") as archivo:
            principio = archivo.read(4096)
    except OSError:
        return False
    if b"\0" in principio:
        return False
    try:
        principio.decode("utf-8")
    except UnicodeDecodeError as error:
        return error.start > len(principio) - 4  # cortado a mitad de una letra
    return True


def _lanzar(orden: List[str]) -> bool:
    """Pone en marcha un programa sin esperar a que acabe (y sin que salga lo que escribe)."""
    import subprocess

    opciones: Dict[str, Any] = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if sys.platform == "win32":
        opciones["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0)
    else:
        opciones["start_new_session"] = True
    try:
        subprocess.Popen(orden, **opciones)
    except OSError:
        return False
    return True


def _hay_pantalla() -> bool:
    """True si hay un escritorio donde abrir ventanas."""
    if sys.platform in ("win32", "darwin"):
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def _recorrer(carpeta: str) -> Iterator[Tuple[str, List[str], List[str]]]:
    """``os.walk`` sin las carpetas de programas («.git», «node_modules»...)."""
    for raiz, carpetas, archivos in os.walk(carpeta):
        carpetas[:] = sorted(c for c in carpetas if c not in _CARPETAS_DE_PROGRAMAS)
        yield raiz, carpetas, sorted(archivos)


def _relativa(ruta: str) -> str:
    relativa = os.path.relpath(ruta)
    return ruta if relativa.startswith("..") else relativa


def _segundos_en_letra(segundos: float) -> str:
    """90061 → «1 día, 1 hora y 1 minuto»."""
    segundos = int(segundos)
    partes = []
    for nombre, plural, valor in (("día", "días", 86400), ("hora", "horas", 3600), ("minuto", "minutos", 60)):
        cuantos, segundos = divmod(segundos, valor)
        if cuantos:
            partes.append("%d %s" % (cuantos, nombre if cuantos == 1 else plural))
    if not partes:
        return "%d segundo%s" % (segundos, "" if segundos == 1 else "s")
    return _juntar(partes)


class Tareas:
    """Las tareas del día a día (el objeto ``_es`` las tiene todas)."""

    # Lo dan las ayudas: escribir, texto, ErrorEs, Tabla...
    ErrorEs: Any
    Tabla: Any
    Nombres: Any
    _numero_de_texto: Any
    _lista_de_procesos: Any
    _memoria_total: Any

    def escribir(self, texto: str) -> None:  # pragma: no cover - la pone Ayudas
        raise NotImplementedError

    def texto(self, valor: Any, dentro: bool = False) -> str:  # pragma: no cover - la pone Ayudas
        raise NotImplementedError

    def _ruta(self, ruta: Any) -> str:
        if ruta is None:
            return "."
        return os.path.expanduser(os.fspath(ruta) if isinstance(ruta, os.PathLike) else self.texto(ruta).strip())

    def _que_es(self, que: Any) -> Tuple[str, Tuple[str, ...]]:
        """«.tmp», «jpg», «fotos», «todos» → (cómo se dice, extensiones). Sin extensiones: todos los archivos."""
        texto = self.texto(que).strip().lower()
        llano = _llano(texto)
        llano = _OTROS_NOMBRES.get(llano, llano)
        if llano in TIPOS_DE_ARCHIVO:
            return "las %s" % llano if llano in ("fotos",) else "los archivos de %s" % llano, TIPOS_DE_ARCHIVO[llano]
        if llano in ("", "*", "todo", "todos", "archivos", "ficheros", "todos los archivos"):
            return "todos los archivos", ()
        extensiones = tuple("." + e.lstrip("*.") for e in re.split(r"[\s,]+", llano) if e.lstrip("*."))
        if not extensiones or not all(re.fullmatch(r"\.[a-z0-9]{1,8}", e) for e in extensiones):
            raise self.ErrorEs("No sé qué archivos son «%s»: dime la extensión («.txt») o el tipo (fotos, vídeos, música...)." % texto)
        return "los archivos %s" % _juntar([e for e in extensiones]), extensiones

    def _de_tipo(self, que: Any, carpeta: Any = None) -> Tuple[str, List[str]]:
        """Los archivos (no carpetas) de ``carpeta`` que son de ese tipo, ordenados."""
        como, extensiones = self._que_es(que)
        donde = self._ruta(carpeta)
        if not os.path.isdir(donde):
            raise self.ErrorEs("No encuentro la carpeta «%s»." % donde)
        archivos = [os.path.join(donde, n) if donde != "." else n for n in sorted(os.listdir(donde))]
        archivos = [a for a in archivos if os.path.isfile(a)]
        if extensiones:
            archivos = [a for a in archivos if a.lower().endswith(extensiones)]
        return como, archivos

    # ------------------------------------------------------------------
    # Archivos
    # ------------------------------------------------------------------
    def duplicar(self, ruta: Any) -> str:
        """«haz una copia de notas.txt»: deja al lado «notas (copia).txt»."""
        import shutil

        origen = self._ruta(ruta)
        if not os.path.exists(origen):
            raise self.ErrorEs("No encuentro «%s»." % origen)
        base, ext = os.path.splitext(origen.rstrip("/\\")) if os.path.isfile(origen) else (origen.rstrip("/\\"), "")
        destino = "%s (copia)%s" % (base, ext)
        numero = 2
        while os.path.exists(destino):
            destino = "%s (copia %d)%s" % (base, numero, ext)
            numero += 1
        if os.path.isdir(origen):
            shutil.copytree(origen, destino)
        else:
            shutil.copy2(origen, destino)
        self.escribir("Copiado: %s\n" % destino)
        return destino

    def crear_varios(self, cuantos: Any, que: str = "archivo", extension: str = "") -> List[str]:
        """«crea 3 archivos de texto» → archivo1.txt, archivo2.txt y archivo3.txt (sin pisar los que ya hay)."""
        total = int(cuantos)
        if total < 1 or total > 1000:
            raise self.ErrorEs("Puedo crear de 1 a 1000 de una vez.")
        extension = ("." + extension.lstrip(".")) if extension else ""
        creados: List[str] = []
        numero = 1
        while len(creados) < total:
            nombre = "%s%d%s" % (que, numero, extension)
            numero += 1
            if os.path.exists(nombre):
                continue
            if que == "carpeta":
                os.makedirs(nombre)
            else:
                open(nombre, "a", encoding="utf-8").close()
            creados.append(nombre)
        self.escribir("Creado%s: %s\n" % ("s" if len(creados) > 1 else "", _juntar(creados, 8)))
        return creados

    def buscar_archivos(self, que: Any, carpeta: Any = None) -> List[str]:
        """«busca archivos .jpg», «busca el archivo c.jpg»: en esta carpeta y en todas las de dentro."""

        buscado = self.texto(que).strip()
        llano = _llano(buscado.lstrip("*"))
        llano = _OTROS_NOMBRES.get(llano, llano)
        if llano in TIPOS_DE_ARCHIVO:
            extensiones: Tuple[str, ...] = TIPOS_DE_ARCHIVO[llano]
        elif re.fullmatch(r"\.?[a-z0-9]{1,8}", llano) and "." not in llano.strip("."):
            extensiones = ("." + llano.lstrip("."),) if buscado.startswith((".", "*")) or not os.path.splitext(buscado)[1] else ()
        else:
            extensiones = ()
        encontrados = []
        for raiz, _, archivos in _recorrer(self._ruta(carpeta)):
            for nombre in archivos:
                if extensiones and nombre.lower().endswith(extensiones):
                    encontrados.append(os.path.join(raiz, nombre))
                elif not extensiones and (_llano(nombre) == _llano(buscado) or _llano(buscado) in _llano(nombre)):
                    encontrados.append(os.path.join(raiz, nombre))
        rutas = [_relativa(r) for r in encontrados]
        return self.Tabla(rutas, [(r,) for r in rutas], (), "No he encontrado ningún archivo «%s» aquí ni en las carpetas de dentro." % buscado)

    def buscar_en_archivos(self, texto: Any, carpeta: Any = None) -> None:
        """«busca hola en todos los archivos»: cada línea donde aparece, con el archivo y su número."""
        buscado = self.texto(texto)
        encontrado = False
        for ruta, numero, linea in self._lineas_con(buscado, carpeta):
            encontrado = True
            self.escribir("%s:%d: %s\n" % (_relativa(ruta), numero, linea.strip()))
        if not encontrado:
            self.escribir("«%s» no aparece en ningún archivo de aquí.\n" % buscado)

    def archivos_con(self, texto: Any, carpeta: Any = None) -> List[str]:
        """«en qué archivos sale hola»: los archivos donde aparece."""

        buscado = self.texto(texto)
        vistos: List[str] = []
        for ruta, _, _ in self._lineas_con(buscado, carpeta):
            if _relativa(ruta) not in vistos:
                vistos.append(_relativa(ruta))
        return self.Tabla(vistos, [(r,) for r in vistos], (), "«%s» no aparece en ningún archivo de aquí." % buscado)

    def _lineas_con(self, buscado: str, carpeta: Any) -> Iterator[Tuple[str, int, str]]:
        minus = buscado.lower()
        for raiz, _, archivos in _recorrer(self._ruta(carpeta)):
            for nombre in archivos:
                ruta = os.path.join(raiz, nombre)
                try:
                    if os.path.getsize(ruta) > _MAXIMO_PARA_BUSCAR:
                        continue
                    with open(ruta, "rb") as archivo:
                        datos = archivo.read()
                except OSError:
                    continue
                if b"\0" in datos[:4096]:
                    continue  # no es de texto (una foto, un programa...)
                for numero, linea in enumerate(datos.decode("utf-8", "replace").splitlines(), 1):
                    if minus in linea.lower():
                        yield ruta, numero, linea

    def tamano_de(self, ruta: Any) -> Tamano:
        """Lo que ocupa un archivo o una carpeta entera (con todo lo de dentro)."""
        donde = self._ruta(ruta)
        if os.path.isfile(donde):
            return Tamano(os.path.getsize(donde))
        if not os.path.isdir(donde):
            raise self.ErrorEs("No encuentro «%s»." % donde)
        total = 0
        for raiz, _, archivos in os.walk(donde):
            for nombre in archivos:
                try:
                    total += os.lstat(os.path.join(raiz, nombre)).st_size
                except OSError:
                    pass
        return Tamano(total)

    def contar(self, que: str = "todo", carpeta: Any = None) -> int:
        """Cuántos archivos (o carpetas, o cosas) hay en una carpeta, sin contar lo de dentro de las carpetas."""
        donde = self._ruta(carpeta)
        if not os.path.isdir(donde):
            raise self.ErrorEs("No encuentro la carpeta «%s»." % donde)
        nombres = os.listdir(donde)
        if que == "archivos":
            return sum(1 for n in nombres if os.path.isfile(os.path.join(donde, n)))
        if que == "carpetas":
            return sum(1 for n in nombres if os.path.isdir(os.path.join(donde, n)))
        return len(nombres)

    def mover_varios(self, que: Any, destino: Any, carpeta: Any = None) -> List[str]:
        """«mueve las fotos a la carpeta fotos», «mueve los .jpg a fotos»."""
        return self._varios("mover", que, destino, carpeta)

    def copiar_varios(self, que: Any, destino: Any, carpeta: Any = None) -> List[str]:
        """«copia todos los .txt a fotos»."""
        return self._varios("copiar", que, destino, carpeta)

    def _varios(self, accion: str, que: Any, destino: Any, carpeta: Any) -> List[str]:
        import shutil

        como, archivos = self._de_tipo(que, carpeta)
        hacia = self._ruta(destino)
        os.makedirs(hacia, exist_ok=True)
        hechos = []
        for archivo in archivos:
            if os.path.abspath(os.path.dirname(archivo) or ".") == os.path.abspath(hacia):
                continue  # ya está ahí
            final = os.path.join(hacia, os.path.basename(archivo))
            if os.path.exists(final):
                raise self.ErrorEs("En «%s» ya hay un «%s»: no lo piso. (He %s %d antes.)" % (
                    hacia, os.path.basename(archivo), "movido" if accion == "mover" else "copiado", len(hechos)))
            if accion == "mover":
                shutil.move(archivo, final)
            else:
                shutil.copy2(archivo, final)
            hechos.append(os.path.basename(archivo))
        if not hechos:
            self.escribir("No hay %s que %s aquí.\n" % (como, accion))
        else:
            verbo = "Movido" if accion == "mover" else "Copiado"
            self.escribir("%s%s a %s: %s\n" % (verbo, "s" if len(hechos) > 1 else "", hacia, _juntar(hechos)))
        return hechos

    def borrar_varios(self, que: Any, carpeta: Any = None) -> List[str]:
        """«borra todos los .tmp»: los archivos de ese tipo de una carpeta (las carpetas no)."""
        como, archivos = self._de_tipo(que, carpeta)
        if not archivos:
            self.escribir("No hay %s que borrar aquí.\n" % como)
            return []
        for archivo in archivos:
            os.remove(archivo)
        nombres = [os.path.basename(a) for a in archivos]
        self.escribir("Borrado%s: %s\n" % ("s" if len(nombres) > 1 else "", _juntar(nombres)))
        return nombres

    def vaciar_carpeta(self, ruta: Any) -> None:
        """«vacía la carpeta fotos»: borra lo que tiene dentro, pero la carpeta se queda."""
        import shutil

        donde = self._ruta(ruta)
        if not os.path.isdir(donde):
            raise self.ErrorEs("No encuentro la carpeta «%s»." % donde)
        completa = os.path.realpath(donde)
        personal = os.path.realpath(os.path.expanduser("~"))
        if completa == os.path.realpath(os.sep) or personal == completa or personal.startswith(completa.rstrip(os.sep) + os.sep):
            raise self.ErrorEs("Esa carpeta no la vacío: es donde está todo lo tuyo.")
        nombres = sorted(os.listdir(donde))
        for nombre in nombres:
            completo = os.path.join(donde, nombre)
            if os.path.isdir(completo) and not os.path.islink(completo):
                shutil.rmtree(completo)
            else:
                os.remove(completo)
        self.escribir("Vaciada: %s (%s)\n" % (donde, "estaba vacía" if not nombres else "he borrado %d" % len(nombres)))

    def archivo_mas_grande(self, carpeta: Any = None, pequeno: bool = False) -> str:
        """El archivo que más ocupa de una carpeta (o el que menos)."""
        donde = self._ruta(carpeta)
        if not os.path.isdir(donde):
            raise self.ErrorEs("No encuentro la carpeta «%s»." % donde)
        archivos = [n for n in os.listdir(donde) if os.path.isfile(os.path.join(donde, n))]
        if not archivos:
            raise self.ErrorEs("En «%s» no hay ningún archivo." % donde)
        elegido = (min if pequeno else max)(archivos, key=lambda n: (os.path.getsize(os.path.join(donde, n)), n))
        return "%s (%s)" % (elegido, tamano_legible(os.path.getsize(os.path.join(donde, elegido))))

    def archivos_por_fecha(self, carpeta: Any = None, antiguos: bool = False) -> List[str]:
        """Lo que hay en una carpeta, primero lo último que se ha cambiado (con su fecha)."""
        import datetime


        donde = self._ruta(carpeta)
        if not os.path.isdir(donde):
            raise self.ErrorEs("No encuentro la carpeta «%s»." % donde)
        nombres = sorted(os.listdir(donde), key=lambda n: os.path.getmtime(os.path.join(donde, n)), reverse=not antiguos)
        filas = [(n, datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(donde, n))).strftime("%d/%m/%Y %H:%M"))
                 for n in nombres]
        return self.Tabla(nombres, filas, ("Nombre", "Cambiado"), "(no hay nada)")

    def archivos_por_tamano(self, carpeta: Any = None, pequenos: bool = False) -> List[str]:
        """Los archivos de una carpeta, primero los que más ocupan (con lo que ocupa cada uno)."""
        donde = self._ruta(carpeta)
        if not os.path.isdir(donde):
            raise self.ErrorEs("No encuentro la carpeta «%s»." % donde)
        archivos = [n for n in os.listdir(donde) if os.path.isfile(os.path.join(donde, n))]
        archivos.sort(key=lambda n: os.path.getsize(os.path.join(donde, n)), reverse=not pequenos)
        filas = [(n, tamano_legible(os.path.getsize(os.path.join(donde, n)))) for n in archivos]
        return self.Tabla(archivos, filas, ("Nombre", "Ocupa"), "(no hay ningún archivo)")

    def arbol(self, carpeta: Any = None, hondo: int = 3) -> str:
        """Lo que hay en una carpeta y dentro de sus carpetas, con rayas (hasta ``hondo`` niveles)."""
        donde = self._ruta(carpeta)
        if not os.path.isdir(donde):
            raise self.ErrorEs("No encuentro la carpeta «%s»." % donde)
        lineas = [os.path.basename(os.path.abspath(donde)) + "/"]

        def bajar(ruta: str, sangria: str, nivel: int) -> None:
            try:
                nombres = sorted(n for n in os.listdir(ruta) if not n.startswith(".") and n not in _CARPETAS_DE_PROGRAMAS)
            except OSError:
                return
            for i, nombre in enumerate(nombres):
                ultimo = i == len(nombres) - 1
                completa = os.path.join(ruta, nombre)
                es_carpeta = os.path.isdir(completa)
                lineas.append(sangria + ("└── " if ultimo else "├── ") + nombre + ("/" if es_carpeta else ""))
                if es_carpeta:
                    if nivel < hondo:
                        bajar(completa, sangria + ("    " if ultimo else "│   "), nivel + 1)
                    elif os.listdir(completa):
                        lineas.append(sangria + ("    " if ultimo else "│   ") + "└── …")
                if len(lineas) > 500:
                    return

        bajar(donde, "", 1)
        if len(lineas) > 500:
            lineas = lineas[:500] + ["… (hay más)"]
        return "\n".join(lineas)

    def calendario(self, mes: Any = None, anio: Any = None) -> str:
        """El calendario de un mes (este, si no se dice), con los días de la semana en español."""
        import calendar
        import datetime

        hoy = datetime.date.today()
        mes = hoy.month if mes is None else int(mes)
        anio = hoy.year if anio is None else int(anio)
        while mes > 12:
            mes, anio = mes - 12, anio + 1
        while mes < 1:
            mes, anio = mes + 12, anio - 1
        lineas = [("%s de %d" % (_MESES[mes - 1], anio)).center(20).rstrip(), "lu ma mi ju vi sá do"]
        for semana in calendar.Calendar(calendar.MONDAY).monthdayscalendar(anio, mes):
            dias = []
            for dia in semana:
                dias.append("%2d" % dia if dia else "  ")
            lineas.append(" ".join(dias).rstrip())
        return "\n".join(lineas)

    def modificados_hoy(self, carpeta: Any = None) -> List[str]:
        """Los archivos de una carpeta que se han cambiado hoy."""
        import datetime


        donde = self._ruta(carpeta)
        hoy = datetime.date.today()
        return self.Nombres(n for n in sorted(os.listdir(donde))
                       if datetime.date.fromtimestamp(os.path.getmtime(os.path.join(donde, n))) == hoy)

    def fecha_de_archivo(self, ruta: Any) -> str:
        """«cuándo se cambió notas.txt»: el día y la hora de la última vez."""
        import datetime

        donde = self._ruta(ruta)
        if not os.path.exists(donde):
            raise self.ErrorEs("No encuentro «%s»." % donde)
        momento = datetime.datetime.fromtimestamp(os.path.getmtime(donde))
        return "%s, a las %s" % (self.fecha_en_letra(momento.date(), completa=True), momento.strftime("%H:%M"))

    def donde_esta(self, nombre: Any) -> str:
        """«dónde está notas.txt»: su ruta completa (lo busca aquí y en las carpetas de dentro)."""
        buscado = self.texto(nombre).strip()
        if os.path.exists(os.path.expanduser(buscado)):
            return os.path.abspath(os.path.expanduser(buscado))
        for raiz, carpetas, archivos in _recorrer("."):
            for encontrado in carpetas + archivos:
                if _llano(encontrado) == _llano(buscado):
                    return os.path.abspath(os.path.join(raiz, encontrado))
        raise self.ErrorEs("No encuentro «%s» aquí ni en las carpetas de dentro." % buscado)

    def cambiar_extension(self, ruta: Any, extension: Any) -> str:
        """«cambia la extensión de notas.txt a .md» → notas.md."""
        origen = self._ruta(ruta)
        if not os.path.exists(origen):
            raise self.ErrorEs("No encuentro «%s»." % origen)
        nueva = self.texto(extension).strip().lstrip(".")
        if not re.fullmatch(r"[A-Za-z0-9]{1,8}", nueva):
            raise self.ErrorEs("«%s» no parece una extensión." % nueva)
        destino = os.path.splitext(origen)[0] + "." + nueva
        if os.path.exists(destino):
            raise self.ErrorEs("Ya hay un «%s»: no lo piso." % destino)
        os.rename(origen, destino)
        self.escribir("Ahora se llama %s\n" % destino)
        return destino

    def _lineas_de(self, ruta: Any) -> Tuple[str, List[str]]:
        donde = self._ruta(ruta)
        if not os.path.isfile(donde):
            raise self.ErrorEs("No encuentro el archivo «%s»." % donde)
        with open(donde, encoding="utf-8", errors="replace") as archivo:
            return donde, archivo.read().splitlines()

    def _guardar_lineas(self, donde: str, lineas: List[str]) -> None:
        with open(donde, "w", encoding="utf-8") as archivo:
            archivo.write("".join(linea + "\n" for linea in lineas))

    def ordenar_lineas(self, ruta: Any, al_reves: bool = False) -> None:
        """«ordena las líneas de notas.txt» (en el propio archivo)."""
        donde, lineas = self._lineas_de(ruta)
        self._guardar_lineas(donde, sorted(lineas, key=lambda l: (_llano(l), l), reverse=al_reves))
        self.escribir("Ordenadas las %d líneas de %s\n" % (len(lineas), donde))

    def quitar_lineas_repetidas(self, ruta: Any) -> None:
        """«quita las líneas repetidas de notas.txt»: se queda la primera vez que sale cada una."""
        donde, lineas = self._lineas_de(ruta)
        unicas = list(dict.fromkeys(lineas))
        self._guardar_lineas(donde, unicas)
        quitadas = len(lineas) - len(unicas)
        if quitadas:
            self.escribir("Quitada%s %d línea%s repetida%s de %s\n" % (
                "s" if quitadas > 1 else "", quitadas, "s" if quitadas > 1 else "", "s" if quitadas > 1 else "", donde))
        else:
            self.escribir("En %s no hay líneas repetidas\n" % donde)

    def veces_en_archivo(self, ruta: Any, texto: Any) -> int:
        """«cuántas veces sale hola en notas.txt» (sin mirar mayúsculas)."""
        _, lineas = self._lineas_de(ruta)
        buscado = self.texto(texto).lower()
        if not buscado:
            return 0
        return sum(linea.lower().count(buscado) for linea in lineas)

    def columna_csv(self, ruta: Any, columna: Any) -> List[Any]:
        """Los valores de una columna de un CSV (por su nombre o su número), en números si lo son."""
        import csv


        donde = self._ruta(ruta)
        if not os.path.isfile(donde):
            raise self.ErrorEs("No encuentro el archivo «%s»." % donde)
        with open(donde, encoding="utf-8", errors="replace", newline="") as archivo:
            filas = list(csv.reader(archivo))
        if not filas:
            return []
        nombre = self.texto(columna).strip()
        cabecera = [_llano(c.strip()) for c in filas[0]]
        if _llano(nombre) in cabecera:
            indice, datos = cabecera.index(_llano(nombre)), filas[1:]
        elif nombre.isdigit() and 1 <= int(nombre) <= len(filas[0]):
            indice, datos = int(nombre) - 1, filas[1:]
        else:
            raise self.ErrorEs("«%s» no tiene ninguna columna «%s». Tiene: %s." % (donde, nombre, ", ".join(filas[0])))
        valores = []
        for fila in datos:
            if indice < len(fila):
                valores.append(self._numero_de_texto(fila[indice].strip()))
        return valores

    def suma_columna(self, ruta: Any, columna: Any) -> Any:
        """«suma la columna precio de datos.csv»."""
        valores = self.columna_csv(ruta, columna)
        numeros = [v for v in valores if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if len(numeros) < len(valores):
            raise self.ErrorEs("En la columna «%s» hay cosas que no son números." % self.texto(columna))
        total = sum(numeros)
        return round(total, 10) if isinstance(total, float) else total

    def csv_a_json(self, ruta: Any, destino: Any = None) -> str:
        """«convierte datos.csv a json»: una lista de fichas (una por fila) en datos.json."""
        import csv
        import json


        origen = self._ruta(ruta)
        if not os.path.isfile(origen):
            raise self.ErrorEs("No encuentro el archivo «%s»." % origen)
        with open(origen, encoding="utf-8", errors="replace", newline="") as archivo:
            fichas = [{k: self._numero_de_texto(v) if isinstance(v, str) else v for k, v in fila.items()}
                      for fila in csv.DictReader(archivo)]
        final = self._ruta(destino) if destino is not None else os.path.splitext(origen)[0] + ".json"
        with open(final, "w", encoding="utf-8") as archivo:
            json.dump(fichas, archivo, ensure_ascii=False, indent=2)
        self.escribir("Creado: %s (%d fichas)\n" % (final, len(fichas)))
        return final

    def carpeta_de_usuario(self, nombre: Any) -> Optional[str]:
        """«escritorio», «descargas»... → la carpeta de verdad (None si no se conoce o no existe)."""
        llano = _llano(self.texto(nombre).strip())
        llano = _OTRAS_CARPETAS.get(llano, llano)
        if llano in ("personal", "casa", "inicio", "home", "usuario"):
            return os.path.expanduser("~")
        if llano not in CARPETAS_DE_USUARIO:
            return None
        clave, nombres = CARPETAS_DE_USUARIO[llano]
        casa = os.path.expanduser("~")
        try:  # Linux: ~/.config/user-dirs.dirs dice cómo se llaman en el idioma del ordenador
            with open(os.path.join(casa, ".config", "user-dirs.dirs"), encoding="utf-8") as configuracion:
                for linea in configuracion:
                    m = re.match(r'XDG_%s_DIR="(.+)"' % clave, linea.strip())
                    if m:
                        ruta = m.group(1).replace("$HOME", casa)
                        if os.path.isdir(ruta):
                            return ruta
        except OSError:
            pass
        for posible in nombres:
            ruta = os.path.join(casa, posible)
            if os.path.isdir(ruta):
                return ruta
        return None

    def ir_a(self, carpeta: Any) -> None:
        """«ve a fotos», «ve al escritorio»: la carpeta de aquí con ese nombre o, si no hay, la del usuario."""
        donde = self._ruta(carpeta)
        if not os.path.isdir(donde):
            especial = self.carpeta_de_usuario(carpeta)
            if especial is None:
                raise self.ErrorEs("No encuentro la carpeta «%s»." % donde)
            donde = especial
        os.chdir(donde)

    def a_la_papelera(self, ruta: Any) -> None:
        """«tira notas.txt a la papelera»: se puede sacar de ahí si hace falta."""
        import datetime
        import shutil
        import urllib.parse

        origen = os.path.abspath(self._ruta(ruta))
        if not os.path.lexists(origen):
            raise self.ErrorEs("No encuentro «%s»." % self._ruta(ruta))
        if sys.platform == "win32":
            self._papelera_de_windows(origen)
        else:
            if sys.platform == "darwin":
                papelera = os.path.expanduser("~/.Trash")
                info = None
            else:
                base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
                papelera = os.path.join(base, "Trash", "files")
                info = os.path.join(base, "Trash", "info")
                os.makedirs(info, exist_ok=True)
            os.makedirs(papelera, exist_ok=True)
            nombre = os.path.basename(origen.rstrip("/"))
            final, numero = nombre, 2
            while os.path.lexists(os.path.join(papelera, final)) or (info and os.path.exists(os.path.join(info, final + ".trashinfo"))):
                raiz, ext = os.path.splitext(nombre)
                final, numero = "%s %d%s" % (raiz, numero, ext), numero + 1
            if info:
                with open(os.path.join(info, final + ".trashinfo"), "w", encoding="utf-8") as datos:
                    datos.write("[Trash Info]\nPath=%s\nDeletionDate=%s\n" % (
                        urllib.parse.quote(origen), datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")))
            shutil.move(origen, os.path.join(papelera, final))
        self.escribir("A la papelera: %s\n" % self._ruta(ruta))

    def _papelera_de_windows(self, ruta: str) -> None:  # pragma: no cover - solo en Windows
        import ctypes
        from ctypes import wintypes

        class _Operacion(ctypes.Structure):
            _fields_ = [("hwnd", wintypes.HWND), ("wFunc", ctypes.c_uint), ("pFrom", wintypes.LPCWSTR),
                        ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                        ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

        operacion = _Operacion(None, 3, ruta + "\0", None, 0x0040 | 0x0010 | 0x0004 | 0x0400, False, None, None)
        if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(operacion)):  # type: ignore[attr-defined]
            raise self.ErrorEs("No he podido mandar «%s» a la papelera." % ruta)

    # ------------------------------------------------------------------
    # Abrir archivos, carpetas, programas y páginas
    # ------------------------------------------------------------------
    def abrir(self, que: Any) -> None:
        """«abre la carpeta fotos», «abre notas.txt», «abre youtube», «abre google.com», «abre la calculadora»."""
        import webbrowser

        texto = self.texto(que).strip()
        llano = _llano(texto)
        ruta = os.path.expanduser(texto)
        if not os.path.exists(ruta):
            especial = self.carpeta_de_usuario(texto) if llano not in PAGINAS else None
            if especial:
                ruta = especial
        if os.path.exists(ruta):
            self._abrir_con_su_programa(os.path.abspath(ruta), texto)
            return
        direccion = PAGINAS.get(llano)
        if direccion is None and re.fullmatch(r"(https?://)?[\w\-]+(\.[\w\-]+)+(/\S*)?", texto) and not re.search(r"\.(txt|py|es|csv|json|md|jpg|png|pdf)$", llano):
            direccion = texto if "://" in texto else "https://" + texto
        if llano in ("navegador", "el navegador", "internet", "explorador", "navegador web"):
            direccion = "about:blank"
        if direccion is not None:
            if not _hay_pantalla() or not webbrowser.open(direccion):
                raise self.ErrorEs("No he podido abrir el navegador: en este ordenador no hay escritorio donde abrirlo.")
            self.escribir("Abriendo %s\n" % (direccion if direccion != "about:blank" else "el navegador"))
            return
        if self._abrir_programa(llano, texto):
            self.escribir("Abriendo %s\n" % texto)
            return
        raise self.ErrorEs("No encuentro «%s»: no es un archivo, ni una carpeta, ni un programa que conozca." % texto)

    def _abrir_con_su_programa(self, ruta: str, como_se_dijo: str) -> None:
        if not _hay_pantalla():
            # Sin escritorio (un servidor, una terminal remota): se enseña lo que tiene, si se puede leer.
            if os.path.isdir(ruta):
                nombres = sorted(n for n in os.listdir(ruta) if not n.startswith("."))
                self.escribir("(Aquí no hay escritorio para abrirla: esto es lo que tiene dentro)\n")
                self.escribir(("\n".join(nombres) if nombres else "(está vacía)") + "\n")
                return
            if _es_de_texto(ruta):
                with open(ruta, encoding="utf-8", errors="replace") as archivo:
                    contenido = archivo.read()
                self.escribir("(Aquí no hay escritorio para abrirlo: esto es lo que tiene)\n")
                self.escribir(contenido if contenido.endswith("\n") or not contenido else contenido + "\n")
                return
            raise self.ErrorEs("No puedo abrir «%s»: en este ordenador no hay escritorio donde abrirlo." % como_se_dijo)
        if sys.platform == "win32":  # pragma: no cover - solo en Windows
            os.startfile(ruta)  # type: ignore[attr-defined]
            bien = True
        elif sys.platform == "darwin":
            bien = _lanzar(["open", ruta])
        else:
            bien = _lanzar(["xdg-open", ruta])
        if not bien:
            raise self.ErrorEs("No sé con qué programa abrir «%s» en este ordenador." % como_se_dijo)
        self.escribir("Abriendo %s\n" % como_se_dijo)

    def _abrir_programa(self, llano: str, texto: str) -> bool:
        """Pone en marcha un programa por su nombre («firefox») o por lo que es («la calculadora»)."""
        import shutil

        if not _hay_pantalla():
            raise self.ErrorEs("No puedo abrir «%s»: en este ordenador no hay escritorio donde abrirlo." % texto)
        llano = re.sub(r"^(el|la|los|las|un|una|programa|aplicacion|app)\s+", "", llano)
        linux, mac, windows = PROGRAMAS.get(llano, ((), "", ""))
        if sys.platform == "darwin":
            return _lanzar(["open", "-a", mac or texto])
        if sys.platform == "win32":  # pragma: no cover - solo en Windows
            try:
                os.startfile(windows or texto)  # type: ignore[attr-defined]
                return True
            except OSError:
                return False
        candidatos = list(linux) + list(_ALIAS_DE_PROGRAMA.get(llano, ())) + [texto, llano.replace(" ", "-")]
        for candidato in candidatos:
            partes = candidato.split()
            if partes and shutil.which(partes[0]):
                return _lanzar([shutil.which(partes[0]) or partes[0]] + partes[1:])
        return False

    # ------------------------------------------------------------------
    # El ordenador
    # ------------------------------------------------------------------
    def bateria(self) -> str:
        """«cuánta batería tengo»: lo que queda, y si se está cargando."""
        carga, cargando = None, None
        base = "/sys/class/power_supply"
        if os.path.isdir(base):
            for nombre in sorted(os.listdir(base)):
                try:
                    with open(os.path.join(base, nombre, "type"), encoding="ascii") as tipo:
                        if tipo.read().strip() != "Battery":
                            continue
                    with open(os.path.join(base, nombre, "capacity"), encoding="ascii") as capacidad:
                        carga = int(capacidad.read().strip())
                    with open(os.path.join(base, nombre, "status"), encoding="ascii") as estado:
                        cargando = estado.read().strip() in ("Charging", "Full")
                    break
                except (OSError, ValueError):
                    continue
        elif sys.platform == "darwin":
            salida = _orden_sistema("pmset", "-g", "batt") or ""
            m = re.search(r"(\d+)%;\s*(\w+)", salida)
            if m:
                carga, cargando = int(m.group(1)), m.group(2) in ("charging", "charged")
        elif sys.platform == "win32":  # pragma: no cover - solo en Windows
            import ctypes

            class _Estado(ctypes.Structure):
                _fields_ = [("ACLineStatus", ctypes.c_byte), ("BatteryFlag", ctypes.c_byte),
                            ("BatteryLifePercent", ctypes.c_byte), ("SystemStatusFlag", ctypes.c_byte),
                            ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]

            estado = _Estado()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(estado)) and estado.BatteryLifePercent != -1:  # type: ignore[attr-defined]
                carga, cargando = estado.BatteryLifePercent & 0xFF, estado.ACLineStatus == 1
                if carga > 100:
                    carga = None
        if carga is None:
            raise self.ErrorEs("Este ordenador no tiene batería (o no sé leerla): estará enchufado.")
        return "%d %%%s" % (carga, " (cargando)" if cargando else "")

    def tiempo_encendido(self) -> str:
        """«cuánto tiempo lleva encendido el ordenador»."""
        import time

        segundos = None
        if os.path.exists("/proc/uptime"):
            with open("/proc/uptime", encoding="ascii") as datos:
                segundos = float(datos.read().split()[0])
        elif sys.platform == "darwin":
            m = re.search(r"sec = (\d+)", _orden_sistema("sysctl", "-n", "kern.boottime") or "")
            if m:
                segundos = time.time() - int(m.group(1))
        elif sys.platform == "win32":  # pragma: no cover - solo en Windows
            import ctypes

            segundos = ctypes.windll.kernel32.GetTickCount64() / 1000  # type: ignore[attr-defined]
        if segundos is None:
            raise self.ErrorEs("No sé cuánto tiempo lleva encendido este ordenador.")
        return _segundos_en_letra(segundos)

    def procesador(self) -> str:
        """«qué procesador tengo»: el modelo y cuántos núcleos tiene."""
        import platform

        modelo = ""
        if os.path.exists("/proc/cpuinfo"):
            with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as datos:
                for linea in datos:
                    if linea.lower().startswith(("model name", "hardware", "cpu model")):
                        modelo = linea.split(":", 1)[1].strip()
                        break
        elif sys.platform == "darwin":
            modelo = (_orden_sistema("sysctl", "-n", "machdep.cpu.brand_string") or "").strip()
        modelo = " ".join((modelo or platform.processor() or platform.machine() or "desconocido").split())
        nucleos = os.cpu_count()
        return "%s, %d núcleos" % (modelo, nucleos) if nucleos else modelo

    def uso_cpu(self) -> str:
        """«cuánta cpu se está usando»: el trabajo del procesador ahora mismo (lo mide medio segundo)."""
        import time

        if os.path.exists("/proc/stat"):
            def medir() -> Tuple[int, int]:
                with open("/proc/stat", encoding="ascii") as datos:
                    numeros = [int(x) for x in datos.readline().split()[1:]]
                libre = numeros[3] + (numeros[4] if len(numeros) > 4 else 0)
                return libre, sum(numeros)

            libre1, total1 = medir()
            time.sleep(0.5)
            libre2, total2 = medir()
            if total2 > total1:
                return "%s %%" % _coma_decimal(100.0 * (1 - (libre2 - libre1) / (total2 - total1)))
        salida = _orden_sistema("ps", "-A", "-o", "%cpu") if sys.platform != "win32" else None
        if salida:
            valores = [float(x.replace(",", ".")) for x in salida.split()[1:] if re.fullmatch(r"[\d.,]+", x)]
            return "%s %%" % _coma_decimal(min(100.0, sum(valores) / (os.cpu_count() or 1)))
        salida = _orden_sistema("wmic", "cpu", "get", "loadpercentage") or ""
        m = re.search(r"\d+", salida)
        if m:
            return "%s %%" % m.group(0)
        raise self.ErrorEs("No sé ver cuánto trabaja el procesador de este ordenador.")

    def cerrar_programa(self, cual: Any) -> None:
        """«cierra el programa firefox», «mata el proceso 1234»: le pide que se cierre."""
        import signal

        texto = self.texto(cual).strip()
        if texto.isdigit():
            objetivos = [(int(texto), texto)]
        else:
            buscado = _llano(texto)
            objetivos = [(pid, nombre) for pid, nombre, _ in self._lista_de_procesos()
                         if _llano(nombre) == buscado or _llano(nombre).startswith(buscado) or _llano(os.path.splitext(nombre)[0]) == buscado]
            objetivos = [(pid, nombre) for pid, nombre in objetivos if pid != os.getpid()]
        if not objetivos:
            raise self.ErrorEs("No hay ningún programa abierto que se llame «%s»." % texto)
        cerrados = 0
        for pid, _ in objetivos:
            try:
                if sys.platform == "win32":  # pragma: no cover - solo en Windows
                    _orden_sistema("taskkill", "/PID", str(pid))
                else:
                    os.kill(pid, signal.SIGTERM)
                cerrados += 1
            except ProcessLookupError:
                if texto.isdigit():
                    raise self.ErrorEs("No hay ningún programa con el número %s." % texto) from None
            except PermissionError:
                raise self.ErrorEs("No me deja cerrar «%s»: es de otro usuario (o del sistema)." % texto) from None
        nombre = objetivos[0][1] if not texto.isdigit() else "el programa %s" % texto
        self.escribir("Cerrado: %s%s\n" % (nombre, " (%d procesos)" % cerrados if cerrados > 1 else ""))

    def hablar(self, texto: Any) -> None:
        """«di hola en voz alta»: con la voz del propio ordenador (espeak, say, la voz de Windows)."""
        import shutil
        import subprocess

        dicho = self.texto(texto)
        if sys.platform == "darwin":  # pragma: no cover - solo en Mac
            ordenes = [["say", dicho]]
        elif sys.platform == "win32":  # pragma: no cover - solo en Windows
            frase = dicho.replace("'", "''")
            ordenes = [["powershell", "-NoProfile", "-Command",
                        "Add-Type -AssemblyName System.Speech; "
                        "(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('%s')" % frase]]
        else:
            ordenes = [["espeak-ng", "-v", "es", dicho], ["espeak", "-v", "es", dicho], ["spd-say", "-l", "es", "-w", dicho]]
        for orden in ordenes:
            if shutil.which(orden[0]) is None:
                continue
            try:
                subprocess.run(orden, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120, check=True)
            except (OSError, subprocess.SubprocessError):
                continue
            self.escribir("🔊 %s\n" % dicho)
            return
        raise self.ErrorEs("Este ordenador no tiene ningún programa para hablar (en Linux se puede instalar espeak-ng).")

    def pitido(self) -> None:
        """«haz un pitido»: el sonido de aviso de la terminal."""
        self.escribir("\a")

    def informacion_del_sistema(self) -> List[str]:
        """«información del sistema»: el ordenador en una tabla."""
        import getpass
        import platform
        import shutil


        filas: List[Tuple[str, str]] = []

        def anotar(nombre: str, calcular: Any) -> None:
            try:
                valor = calcular()
            except Exception:  # noqa: BLE001 - lo que no se sabe no sale
                return
            if valor:
                filas.append((nombre, str(valor)))

        nombres_de_sistema = {"Darwin": "macOS", "Windows": "Windows", "Linux": "Linux"}
        anotar("Sistema", lambda: "%s %s" % (nombres_de_sistema.get(platform.system(), platform.system()),
                                            platform.mac_ver()[0] if platform.system() == "Darwin" else platform.release()))
        anotar("Ordenador", platform.node)
        anotar("Usuario", getpass.getuser)
        anotar("Procesador", self.procesador)
        libre, total = self._memoria_total()
        anotar("Memoria", lambda: "%s libres de %s" % (tamano_legible(libre), tamano_legible(total)) if libre and total else "")
        disco = shutil.disk_usage(".")
        anotar("Disco", lambda: "%s libres de %s" % (tamano_legible(disco.free), tamano_legible(disco.total)))
        anotar("Encendido desde hace", self.tiempo_encendido)
        anotar("Batería", self.bateria)
        anotar("Python", platform.python_version)
        return self.Tabla([v for _, v in filas], filas)

    def apagar(self) -> None:
        """«apaga el ordenador» (la consola pregunta antes)."""
        self._energia("apagar")

    def reiniciar(self) -> None:
        """«reinicia el ordenador» (la consola pregunta antes)."""
        self._energia("reiniciar")

    def suspender(self) -> None:
        """«suspende el ordenador»: se queda dormido, sin apagarse."""
        self._energia("suspender")

    def _energia(self, que: str) -> None:
        if sys.platform == "win32":  # pragma: no cover - solo en Windows
            ordenes = {"apagar": [["shutdown", "/s", "/t", "0"]], "reiniciar": [["shutdown", "/r", "/t", "0"]],
                       "suspender": [["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"]]}[que]
        elif sys.platform == "darwin":
            ordenes = {"apagar": [["osascript", "-e", 'tell app "System Events" to shut down']],
                       "reiniciar": [["osascript", "-e", 'tell app "System Events" to restart']],
                       "suspender": [["pmset", "sleepnow"]]}[que]
        else:
            ordenes = {"apagar": [["systemctl", "poweroff"], ["shutdown", "-h", "now"]],
                       "reiniciar": [["systemctl", "reboot"], ["shutdown", "-r", "now"]],
                       "suspender": [["systemctl", "suspend"]]}[que]
        import subprocess

        for orden in ordenes:
            try:
                if subprocess.run(orden, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, timeout=30).returncode == 0:
                    return
            except (OSError, subprocess.SubprocessError):
                continue
        raise self.ErrorEs("No he podido %s el ordenador: no me deja (hacen falta permisos de administrador)." % que)

    # ------------------------------------------------------------------
    # La red
    # ------------------------------------------------------------------
    def ping(self, equipo: Any, veces: Any = 4) -> None:
        """«haz ping a 192.168.1.1»: si contesta y cuánto tarda (con el ping del sistema)."""
        import shutil
        import time

        nombre = self.texto(equipo).strip()
        if not re.fullmatch(r"[\w.\-:]+", nombre):
            raise self.ErrorEs("«%s» no parece el nombre de un aparato ni una dirección." % nombre)
        cuantas = max(1, min(int(veces), 20))
        if shutil.which("ping"):
            orden = ["ping", "-n" if sys.platform == "win32" else "-c", str(cuantas), nombre]
            salida = _orden_sistema(*orden, espera=cuantas * 3 + 10)
            if salida:
                tiempos = [float(t.replace(",", ".")) for t in re.findall(r"(?:time|tiempo)[=<]\s*([\d.,]+)\s*ms", salida, re.I)]
                if tiempos:
                    self.escribir("%s contesta: %d de %d veces, tarda %s ms de media.\n" % (
                        nombre, len(tiempos), cuantas, _coma_decimal(sum(tiempos) / len(tiempos))))
                    return
                if re.search(r"unknown host|desconocido|could not find|no se pudo encontrar|Name or service not known", salida, re.I):
                    raise self.ErrorEs("No encuentro ningún aparato que se llame «%s»." % nombre)
        # Sin el ping del sistema (o sin permiso para usarlo): se llama a su puerta de la web.
        inicio = time.perf_counter()
        if self.responde(nombre):
            self.escribir("%s contesta: tarda %s ms.\n" % (nombre, _coma_decimal((time.perf_counter() - inicio) * 1000)))
        else:
            self.escribir("%s no contesta.\n" % nombre)

    def responde(self, equipo: Any, puertos: Iterable[int] = (443, 80)) -> bool:
        """«¿está funcionando google.com?»: si el aparato o la página contesta."""
        import socket

        nombre = self.texto(equipo).strip()
        nombre = re.sub(r"^\w+://", "", nombre).split("/")[0]
        for puerto in puertos:
            try:
                with socket.create_connection((nombre, puerto), timeout=3):
                    return True
            except ConnectionRefusedError:
                return True  # contesta, aunque ese puerto lo tenga cerrado
            except OSError:
                continue
        return False

    def wifi(self) -> str:
        """«cuál es mi wifi»: el nombre de la red wifi a la que está conectado el ordenador."""
        nombre = ""
        if sys.platform.startswith("linux"):
            salida = _orden_sistema("nmcli", "-t", "-f", "active,ssid", "dev", "wifi") or ""
            for linea in salida.splitlines():
                if linea.startswith(("yes:", "sí:", "si:")):
                    nombre = linea.split(":", 1)[1]
                    break
            if not nombre:
                nombre = (_orden_sistema("iwgetid", "-r") or "").strip()
        elif sys.platform == "darwin":
            for interfaz in ("en0", "en1"):
                salida = _orden_sistema("networksetup", "-getairportnetwork", interfaz) or ""
                if ":" in salida and "not associated" not in salida.lower():
                    nombre = salida.split(":", 1)[1].strip()
                    break
        elif sys.platform == "win32":  # pragma: no cover - solo en Windows
            salida = _orden_sistema("netsh", "wlan", "show", "interfaces") or ""
            m = re.search(r"^\s*SSID\s*:\s*(.+)$", salida, re.M)
            if m:
                nombre = m.group(1).strip()
        if not nombre:
            raise self.ErrorEs("No estás conectado a ninguna wifi (o no sé verla en este ordenador).")
        return nombre

    def direccion_mac(self) -> str:
        """«mi dirección mac»: el número de fábrica de la tarjeta de red."""
        base = "/sys/class/net"
        if os.path.isdir(base):
            for interfaz in sorted(os.listdir(base), key=lambda n: (not n.startswith(("wl", "en", "eth")), n)):
                if interfaz == "lo":
                    continue
                try:
                    with open(os.path.join(base, interfaz, "address"), encoding="ascii") as datos:
                        mac = datos.read().strip()
                except OSError:
                    continue
                if mac and mac != "00:00:00:00:00:00":
                    return mac
        import uuid

        numero = uuid.getnode()
        return ":".join("%02x" % ((numero >> desplazamiento) & 0xFF) for desplazamiento in range(40, -1, -8))

    # ------------------------------------------------------------------
    # Texto y cuentas
    # ------------------------------------------------------------------
    def vocales(self, texto: Any) -> int:
        """Cuántas vocales tiene un texto (con tilde o sin ella)."""
        return sum(1 for c in _llano(self.texto(texto)) if c in "aeiou")

    def resumen(self, valor: Any, tipo: str = "sha256") -> str:
        """La huella (md5, sha256...) de un texto o, si es el nombre de un archivo que existe, de lo que tiene."""
        import hashlib

        texto = self.texto(valor)
        calculo = hashlib.new(tipo)
        if os.path.isfile(texto):
            with open(texto, "rb") as archivo:
                for trozo in iter(lambda: archivo.read(65536), b""):
                    calculo.update(trozo)
        else:
            calculo.update(texto.encode("utf-8"))
        return calculo.hexdigest()

    def a_base64(self, valor: Any) -> str:
        import base64

        return base64.b64encode(self.texto(valor).encode("utf-8")).decode("ascii")

    def de_base64(self, valor: Any) -> str:
        import base64
        import binascii

        texto = self.texto(valor).strip()
        try:
            return base64.b64decode(texto + "=" * (-len(texto) % 4), validate=True).decode("utf-8")
        except (binascii.Error, ValueError, UnicodeDecodeError):
            raise self.ErrorEs("«%s» no está en base64." % texto) from None

    def fibonacci(self, n: Any) -> int:
        """El número n de Fibonacci (0, 1, 1, 2, 3, 5...: el 10 es 55)."""
        numero = int(n)
        if numero < 0:
            raise self.ErrorEs("La sucesión de Fibonacci empieza en 0.")
        a, b = 0, 1
        for _ in range(numero):
            a, b = b, a + b
        return a

    def primeros_fibonacci(self, n: Any) -> List[int]:
        """Los n primeros números de Fibonacci: 0, 1, 1, 2, 3, 5, 8..."""
        cuantos = int(n)
        if cuantos < 0 or cuantos > 10000:
            raise self.ErrorEs("Dime cuántos, de 0 a 10000.")
        numeros, a, b = [], 0, 1
        for _ in range(cuantos):
            numeros.append(a)
            a, b = b, a + b
        return numeros

    def tabla_de_multiplicar(self, n: Any, hasta: Any = 10) -> None:
        """«la tabla del 7»: del 7 x 1 al 7 x 10."""
        numero = self.numero(n) if isinstance(n, str) else n
        for i in range(1, int(hasta) + 1):
            self.escribir("%s x %d = %s\n" % (self.texto(numero), i, self.texto(numero * i)))

    # ------------------------------------------------------------------
    # Avisos
    # ------------------------------------------------------------------
    def avisar(self, segundos: Any, mensaje: Any = None) -> None:
        """«avísame en 5 minutos»: espera y avisa (con un pitido). Se para con Ctrl+C."""
        import time

        espera = float(segundos)
        if espera < 0:
            raise self.ErrorEs("No puedo avisar en el pasado.")
        self.escribir("Te aviso dentro de %s...\n" % _segundos_en_letra(espera) if espera >= 1 else "Te aviso enseguida...\n")
        time.sleep(espera)
        texto = self.texto(mensaje).strip() if mensaje is not None else ""
        self.escribir("\a⏰ ¡Ya está!%s\n" % ((" " + texto) if texto else ""))

    def numero(self, valor: Any) -> Any:  # pragma: no cover - la pone Ayudas
        raise NotImplementedError

    def fecha_en_letra(self, fecha: Any, completa: bool = False) -> str:  # pragma: no cover - la pone Ayudas
        raise NotImplementedError
