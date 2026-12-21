"""Programas en español que se usan desde otros programas.

«usa utilidades» (o «usa el archivo utilidades.es») carga el programa
``utilidades.es`` que está en la misma carpeta, igual que Python carga un
módulo: se traduce, se ejecuta una vez y sus funciones, clases y variables
quedan a mano. Así un programa grande se reparte en varios archivos.

Los módulos de Python de verdad mandan: si hay uno que se llama igual, se
carga ese.
"""

from __future__ import annotations

import contextlib
import importlib
import importlib.machinery
import importlib.util
import keyword
import os
import sys
import traceback
from typing import Any, Dict, Iterator, List, NamedTuple, Optional, Tuple

from ..normalizar import normalizar

__all__ = [
    "EXTENSION",
    "Archivo",
    "Contenido",
    "activar",
    "contenido",
    "desactivar",
    "donde_fallo",
    "encontrar",
    "es_de_un_programa",
    "es_programa",
    "hay_modulo_de_python",
    "instalar",
    "lo_que_trae",
    "nombre_de_modulo",
    "olvidar",
    "programa",
    "refrescar",
    "tipos_de",
]

#: Como acaban los programas en español.
EXTENSION = ".es"

#: Con qué nombre se compila cada programa cargado (para dar con la línea si falla).
_PREFIJO = "<español: "


class Contenido(NamedTuple):
    """Lo que crea un programa en español, visto sin ejecutarlo."""

    #: nombre → tipo (función, clase, lista...) de lo que crea fuera de las funciones.
    nombres: Dict[str, Optional[str]]
    #: lo que se sabe de sus clases y métodos (la tabla de :class:`~.simbolos.Simbolos`).
    metodos: Dict[str, str]
    #: si el programa tiene una frase que no se entiende, la explicación.
    fallo: str = ""


_NADA = Contenido({}, {})

#: Programas en español ya cargados: nombre → (ruta, fecha del archivo, sesión que lo cargó).
_cargados: Dict[str, Tuple[str, Tuple[float, int], Any]] = {}

#: Sus traducciones: nombre con el que se compiló → (ruta, traducción).
_traducciones: Dict[str, Tuple[str, Any]] = {}

#: Las ayudas (``_es``) de las sesiones que están ejecutando algo ahora mismo;
#: la última es la que pide los módulos (y la que enseña lo que muestren).
_activas: List[Any] = []

#: Los programas (archivos) en marcha: el último es el de más adentro.
_programas: List[str] = []

#: Lo que define cada archivo, sin ejecutarlo: (ruta, fecha) → contenido.
_vistos: Dict[Tuple[str, Tuple[float, int]], Contenido] = {}
_mirando: List[str] = []


def _clave(nombre: str) -> str:
    return normalizar(nombre).replace(" ", "_").replace("-", "_")


class Archivo(str):
    """El nombre de módulo de un programa que se pidió por su archivo («utilidades.es»)."""


def nombre_de_modulo(archivo: str) -> Optional[str]:
    """«mis funciones.es» → ``mis_funciones``: el nombre con el que se usa un archivo.

    Con carpetas delante se ponen puntos: «herramientas/utilidades.es» →
    ``herramientas.utilidades``. None si no puede ser un nombre.
    """
    texto = archivo.strip().replace("\\", "/")
    if texto.lower().endswith(EXTENSION):
        texto = texto[: -len(EXTENSION)]
    while texto.startswith(("./", "../")):
        # Se buscan junto al programa y, si no, hacia fuera: no hace falta decir «../».
        texto = texto.split("/", 1)[1]
    partes = [parte.strip().replace(" ", "_").replace("-", "_") for parte in texto.split("/")]
    if not partes or not all(parte.isidentifier() and not keyword.iskeyword(parte) for parte in partes):
        return None
    return ".".join(partes)


@contextlib.contextmanager
def _dentro_de(ruta: str) -> Iterator[None]:
    """Mientras dura, lo que se use se busca primero junto a ``ruta``."""
    _programas.append(os.path.abspath(ruta))
    try:
        yield
    finally:
        _programas.pop()


@contextlib.contextmanager
def programa(ruta: str) -> Iterator[None]:
    """Un programa que se pone en marcha: lo que use se busca junto a él.

    Empieza sin nada cargado (lo que tuviera cargado quien lo lanza no se
    mezcla con lo suyo) y, al acabar, todo queda como estaba.
    """
    antes = dict(_cargados)
    apartados = {nombre: sys.modules.pop(nombre) for nombre in antes if nombre in sys.modules}
    _cargados.clear()
    try:
        with _dentro_de(ruta):
            yield
    finally:
        for nombre in _cargados:
            sys.modules.pop(nombre, None)
        _cargados.clear()
        _cargados.update(antes)
        sys.modules.update(apartados)


def _carpetas() -> List[str]:
    """Dónde se buscan: junto al programa que lo pide, junto a los que lo han puesto en marcha y donde estamos."""
    carpetas = [os.path.dirname(ruta) for ruta in reversed(_programas)]
    try:
        carpetas.append(os.getcwd())
    except OSError:
        pass
    return [c for i, c in enumerate(carpetas) if c not in carpetas[:i]]


def _hijo(carpeta: str, nombre: str, es_carpeta: bool) -> Optional[str]:
    """El archivo ``.es`` (o la carpeta) de ``carpeta`` que se llama así, sin mirar tildes ni mayúsculas."""
    clave = _clave(nombre)
    try:
        entradas = sorted(os.listdir(carpeta))
    except OSError:
        return None
    for entrada in entradas:
        ruta = os.path.join(carpeta, entrada)
        if es_carpeta:
            if _clave(entrada) == clave and os.path.isdir(ruta):
                return ruta
        else:
            base, extension = os.path.splitext(entrada)
            if extension.lower() == EXTENSION and _clave(base) == clave and os.path.isfile(ruta):
                return ruta
    return None


def _bajar(carpeta: str, partes: List[str], es_carpeta: bool) -> Optional[str]:
    """«herramientas.utilidades» → ``herramientas/utilidades.es`` dentro de ``carpeta``."""
    actual: Optional[str] = carpeta
    for parte in partes[:-1]:
        actual = _hijo(actual, parte, True) if actual is not None else None
    return _hijo(actual, partes[-1], es_carpeta) if actual is not None else None


def encontrar(nombre: str) -> Optional[str]:
    """La ruta del programa en español que se usa con el nombre ``nombre`` (o None).

    Con puntos se baja por carpetas: «herramientas.utilidades» es el archivo
    ``utilidades.es`` de la carpeta ``herramientas``.
    """
    partes = nombre.split(".") if nombre else []
    if not partes or not all(partes):
        return None
    for carpeta in _carpetas():
        ruta = _bajar(carpeta, partes, False)
        if ruta is not None:
            return ruta
    return None


def _tiene_programas(carpeta: str, niveles: int = 3) -> bool:
    try:
        entradas = sorted(os.listdir(carpeta))
    except OSError:
        return False
    if any(e.lower().endswith(EXTENSION) and os.path.isfile(os.path.join(carpeta, e)) for e in entradas):
        return True
    return niveles > 1 and any(
        not e.startswith(".") and os.path.isdir(os.path.join(carpeta, e))
        and _tiene_programas(os.path.join(carpeta, e), niveles - 1)
        for e in entradas
    )


def _encontrar_carpeta(nombre: str) -> Optional[str]:
    """La carpeta con programas en español que se llama así (para «herramientas.utilidades»)."""
    partes = nombre.split(".") if nombre else []
    if not partes or not all(partes):
        return None
    for carpeta in _carpetas():
        ruta = _bajar(carpeta, partes, True)
        if ruta is not None and _tiene_programas(ruta):
            return ruta
    return None


def _fecha(ruta: str) -> Tuple[float, int]:
    """Con esto se nota si un archivo ha cambiado: cuándo se tocó y cuánto ocupa."""
    try:
        datos = os.stat(ruta)
    except OSError:
        return (-1.0, -1)
    return (datos.st_mtime, datos.st_size)


def hay_modulo_de_python(nombre: str) -> bool:
    """True si Python ya tiene un módulo con ese nombre (uno suyo, no un programa en español)."""
    raiz = nombre.split(".")[0]
    if raiz in _cargados:
        return False
    try:
        spec = importlib.util.find_spec(raiz)
    except (ImportError, ValueError, AttributeError):
        return False
    if spec is None or isinstance(spec.loader, _Cargador):
        return False
    # Una carpeta a secas (sin nada de Python dentro) no es un módulo de Python.
    return not (spec.origin in (None, "namespace") and spec.submodule_search_locations is not None)


def es_programa(nombre: str) -> Optional[str]:
    """La ruta del programa en español que se cargaría al importar ``nombre`` (None si no es uno)."""
    ruta = encontrar(nombre)
    if ruta is None or hay_modulo_de_python(nombre):
        return None
    return ruta


def es_de_un_programa(clase: type) -> bool:
    """True si la clase se creó en un programa en español cargado desde otro."""
    return getattr(clase, "__module__", "") in _cargados


# ---------------------------------------------------------------------------
# Cargar (al ejecutar)
# ---------------------------------------------------------------------------


# Sin heredar de importlib.abc: Python solo necesita estos métodos, y en Python 3.12
# importlib.abc carga pathlib, que carga urllib (una pieza de red) nada más arrancar.
class _Cargador:
    def __init__(self, ruta: str) -> None:
        self.ruta = ruta

    def create_module(self, spec: Any) -> None:
        return None

    def exec_module(self, module: Any) -> None:
        from .ayudas import ErrorEs
        from .errores import ErrorEspanol
        from .sesion import SesionPython

        archivo = os.path.basename(self.ruta)
        try:
            with open(self.ruta, encoding="utf-8-sig") as abierto:
                texto = abierto.read()
        except (OSError, UnicodeDecodeError):
            raise ErrorEs("No puedo leer «%s»." % archivo) from None
        fecha = _fecha(self.ruta)
        activa = _activas[-1] if _activas else None
        errores: List[str] = []
        compilado = "%s%s>" % (_PREFIJO, self.ruta)
        sesion = SesionPython(
            escribir=errores.append,
            leer=activa._leer if activa is not None else None,
            salida=activa.escribir if activa is not None else sys.stdout.write,
            ns=module.__dict__,
            archivo=compilado,
        )
        module.__file__ = self.ruta
        with _dentro_de(self.ruta):
            try:
                traduccion = sesion.traducir(texto)
            except ErrorEspanol as error:
                raise ErrorEs(_fallo_al_traducir(archivo, error)) from None
            _traducciones[compilado] = (self.ruta, traduccion)
            if not sesion.correr(traduccion):
                raise ErrorEs("No he podido cargar «%s». %s" % (archivo, _en_una_linea(errores)))
        # Lo que se lleva quien lo usa: lo que el programa ha creado.
        module.__all__ = [n for n in module.__dict__ if not n.startswith("_") and n not in ("print", "input")]
        _cargados[module.__name__] = (self.ruta, fecha, _activas[0] if _activas else None)


def _en_una_linea(lineas: List[str]) -> str:
    """Un error de varias líneas, seguido: «Error en la línea 3: ... («lo que ponía»)»."""
    partes: List[str] = []
    for linea in lineas:
        linea = linea.strip()
        if linea.startswith("»"):
            partes.append("(«%s»)" % linea[1:].strip())
        elif linea:
            partes.append(linea)
    return " ".join(partes)


def _fallo_al_traducir(archivo: str, error: Any) -> str:
    """«utilidades.es» tiene una frase que no se entiende: se dice cuál."""
    if error.linea:
        texto = " («%s»)" % error.texto.strip() if error.texto.strip() else ""
        fallo = "«%s» tiene un fallo en la línea %d%s: %s" % (archivo, error.linea, texto, error.mensaje)
    else:
        fallo = "«%s» tiene un fallo: %s" % (archivo, error.mensaje)
    if error.sugerencias:
        fallo += " ¿Querías decir %s?" % " o ".join("«%s»" % sugerencia for sugerencia in error.sugerencias[:3])
    return fallo


class _Buscador:
    """Va el último: solo se mira si Python no tiene un módulo con ese nombre."""

    def find_spec(self, fullname: str, path: Any = None, target: Any = None) -> Any:
        if not _activas:
            return None  # solo mientras se ejecuta un programa en español
        ruta = encontrar(fullname)
        if ruta is not None:
            return importlib.util.spec_from_loader(fullname, _Cargador(ruta), origin=ruta)
        carpeta = _encontrar_carpeta(fullname)
        if carpeta is not None:
            # Una carpeta con programas dentro: «usa herramientas.utilidades».
            spec = importlib.machinery.ModuleSpec(fullname, None, is_package=True)
            spec.submodule_search_locations = [carpeta]
            return spec
        return None


def instalar() -> None:
    """Enseña a Python a cargar programas en español (una sola vez)."""
    if not any(isinstance(buscador, _Buscador) for buscador in sys.meta_path):
        sys.meta_path.append(_Buscador())


def activar(ayudas: Any) -> None:
    _activas.append(ayudas)


def desactivar() -> None:
    if _activas:
        _activas.pop()


def _olvidar(nombre: str) -> None:
    cargado = _cargados.pop(nombre, None)
    sys.modules.pop(nombre, None)
    if cargado is not None:
        _traducciones.pop("%s%s>" % (_PREFIJO, cargado[0]), None)


def refrescar(sesion: Any = None) -> None:
    """Olvida los programas que hay que volver a cargar la próxima vez que se usen.

    Son aquellos cuyo archivo ha cambiado (o ya no es el que toca desde esta
    carpeta) y los que cargó otra sesión (cada una tiene los suyos). Solo se
    hace entre una orden y la siguiente: a mitad de un programa no se cambia nada.
    """
    if _activas:
        return
    for nombre, (ruta, fecha, de_quien) in list(_cargados.items()):
        if de_quien is not sesion or encontrar(nombre) != ruta or _fecha(ruta) != fecha:
            _olvidar(nombre)


def olvidar() -> None:
    """Olvida todos los programas cargados (se volverán a cargar cuando se usen)."""
    for nombre in list(_cargados):
        _olvidar(nombre)


def donde_fallo(error: BaseException, propio: str = "") -> Optional[Tuple[str, int, str]]:
    """Si el error saltó dentro de otro programa (uno cargado): (archivo, línea en español, lo que pone)."""
    marcos = [m for m in traceback.extract_tb(error.__traceback__) if m.filename.startswith("<español")]
    if not marcos or marcos[-1].filename == propio or not marcos[-1].filename.startswith(_PREFIJO):
        return None
    cargado = _traducciones.get(marcos[-1].filename)
    if cargado is None:
        return None
    ruta, traduccion = cargado
    linea = traduccion.linea_espanol(marcos[-1].lineno or 0)
    if not linea:
        return None
    texto = traduccion.lineas[linea - 1].strip() if linea - 1 < len(traduccion.lineas) else ""
    return os.path.basename(ruta), linea, texto


# ---------------------------------------------------------------------------
# Saber qué hay dentro (al traducir)
# ---------------------------------------------------------------------------


def contenido(ruta: str) -> Contenido:
    """Lo que crea un programa en español (funciones, clases, variables), sin ejecutarlo."""
    clave = (ruta, _fecha(ruta))
    if clave in _vistos:
        return _vistos[clave]
    if ruta in _mirando:
        return _NADA  # dos archivos que se usan el uno al otro
    from .errores import ErrorEspanol
    from .programa import Traductor

    _mirando.append(ruta)
    try:
        with open(ruta, encoding="utf-8-sig") as abierto:
            texto = abierto.read()
        with _dentro_de(ruta):
            traduccion = Traductor({}).traducir(texto)
        visto = Contenido(dict(traduccion.nombres), dict(traduccion.metodos))
    except (OSError, UnicodeDecodeError):
        visto = _NADA  # ya se explicará cuando se cargue de verdad
    except ErrorEspanol as error:
        visto = Contenido({}, {}, _fallo_al_traducir(os.path.basename(ruta), error))
    finally:
        _mirando.pop()
    if len(_vistos) > 200:
        _vistos.clear()
    _vistos[clave] = visto
    return visto


def _es_de_la_biblioteca(modulo: str) -> bool:
    """True si es un módulo de los que trae Python (se puede mirar dentro sin que pase nada)."""
    raiz = modulo.split(".")[0]
    nombres = getattr(sys, "stdlib_module_names", None)
    if nombres is not None:
        return raiz in nombres
    if raiz in sys.builtin_module_names:
        return True
    try:
        spec = importlib.util.find_spec(raiz)
    except (ImportError, ValueError, AttributeError):
        return False
    origen = getattr(spec, "origin", None) or ""
    if origen in ("built-in", "frozen"):
        return True
    import sysconfig

    carpeta = sysconfig.get_paths().get("stdlib", "")
    return bool(carpeta) and origen.startswith(carpeta) and "site-packages" not in origen


#: Módulos de Python que hacen algo nada más cargarlos: no se mira dentro.
_NO_MIRAR = frozenset(["antigravity", "this", "idlelib", "turtledemo", "tkinter", "test", "__main__"])


def tipos_de(modulo: str) -> Dict[str, Optional[str]]:
    """Qué es cada cosa de un módulo de los de Python (función, número...), sin tocar los instalados aparte."""
    from .simbolos import tipo_de_valor

    if modulo.split(".")[0] in _NO_MIRAR or not _es_de_la_biblioteca(modulo):
        return {}
    try:
        cargado = importlib.import_module(modulo)
    except Exception:  # noqa: BLE001 - si no se puede mirar, no se sabe y ya está
        return {}
    publicos = getattr(cargado, "__all__", None)
    if publicos is None:
        publicos = [nombre for nombre in dir(cargado) if not nombre.startswith("_")]
    tipos: Dict[str, Optional[str]] = {}
    for nombre in publicos:
        if isinstance(nombre, str) and hasattr(cargado, nombre):
            tipos[nombre] = tipo_de_valor(getattr(cargado, nombre))
    return tipos


def lo_que_trae(modulo: str) -> Contenido:
    """Lo que se sabe, sin ejecutar nada, de lo que hay en un módulo: sea un programa en español o uno de Python."""
    ruta = es_programa(modulo)
    if ruta is not None:
        return contenido(ruta)
    return Contenido(tipos_de(modulo), {})
