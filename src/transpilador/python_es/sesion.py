"""Sesión de Python en español: traduce, ejecuta y recuerda las variables."""

from __future__ import annotations

import sys
import traceback
from typing import Any, Callable, Dict, List, Optional

from . import modulos_es
from .ayudas import crear_espacio
from .errores import ErrorEspanol, explicar_excepcion
from .programa import Traduccion, Traductor, sin_avisos

__all__ = ["SesionPython", "NOMBRE_ARCHIVO"]

#: Nombre con el que se compila el código traducido (para encontrar la
#: línea en español cuando algo falla).
NOMBRE_ARCHIVO = "<español>"


class SesionPython:
    """Una sesión: cada orden se traduce a Python y se ejecuta en el mismo espacio.

    :param ctx: contexto de la consola (no se usa, se acepta por compatibilidad).
    :param escribir: función que enseña una línea (sin el salto final).
    :param leer: función que pide una línea (para «pide edad»).
    :param salida: función que escribe texto tal cual (para lo que muestra
        el programa). Por defecto usa ``escribir``.
    :param ns: espacio de variables donde ejecutar (por defecto, uno nuevo).
        Se usa para cargar un programa desde otro.
    :param archivo: nombre con el que se compila el código (cada programa
        cargado desde otro lleva el suyo, para saber dónde salta un error).
    """

    def __init__(
        self,
        ctx: Any = None,
        escribir: Callable[[str], None] = print,
        leer: Optional[Callable[[str], str]] = None,
        salida: Optional[Callable[[str], Any]] = None,
        ns: Optional[Dict[str, Any]] = None,
        archivo: str = NOMBRE_ARCHIVO,
    ) -> None:
        self.ctx = ctx
        self.escribir = escribir
        self.archivo = archivo
        self._pendiente = ""
        if salida is None:
            salida = self._salida_por_lineas
        self.ns: Dict[str, Any] = crear_espacio(salida=salida, leer=leer)
        if ns is not None:
            # Conserva su nombre: así «si es el programa principal» no se cumple en un programa cargado desde otro.
            propios = {k: v for k, v in ns.items() if k.startswith("__") and k != "__builtins__"}
            ns.update(self.ns)
            ns.update(propios)
            self.ns = ns
        self.traductor = Traductor(self.ns)
        modulos_es.instalar()

    def _salida_por_lineas(self, texto: str) -> None:
        texto = self._pendiente + texto
        partes = texto.split("\n")
        self._pendiente = partes.pop()
        for parte in partes:
            self.escribir(parte)

    def _vaciar(self) -> None:
        if self._pendiente:
            pendiente, self._pendiente = self._pendiente, ""
            self.escribir(pendiente)

    # ------------------------------------------------------------------
    def traducir(self, texto: str) -> Traduccion:
        """Traduce sin ejecutar (lanza :class:`ErrorEspanol` si no se entiende)."""
        return self.traductor.traducir(texto)

    def olvidar_lo_nombrado(self) -> None:
        """Olvida la última carpeta y el último archivo nombrados: el «ahí», «en ella»... de la orden siguiente."""
        self.traductor.rutas = {}

    def necesita_mas(self, texto: str) -> bool:
        """True si ``texto`` abre un bloque y faltan las líneas de dentro."""
        try:
            traduccion = self.traductor.traducir(texto)
        except ErrorEspanol:
            return False
        return traduccion.pendiente

    def bloque_abierto(self, texto: str) -> bool:
        """True si al final de ``texto`` queda algún bloque sin cerrar."""
        try:
            traduccion = self.traductor.traducir(texto)
        except ErrorEspanol:
            return False
        return traduccion.abiertos > 0

    def ejecutar(self, texto: str) -> bool:
        """Traduce y ejecuta. Si algo falla, lo explica en español y devuelve False."""
        try:
            traduccion = self.traductor.traducir(texto)
        except ErrorEspanol as error:
            for linea in error.lineas():
                self.escribir(linea)
            return False
        return self.correr(traduccion)

    def correr(self, traduccion: Traduccion) -> bool:
        """Ejecuta una traducción ya hecha."""
        if traduccion.codigo.rstrip().rsplit("\n", 1)[-1].lstrip().startswith("@"):
            self.escribir("Error: después de un decorador tiene que venir la función (o la clase) a la que se le pone.")
            return False
        try:
            with sin_avisos():
                compilado = compile(traduccion.codigo, self.archivo, "exec")
        except SyntaxError as error:
            self._explicar(error, traduccion, error.lineno or 0, empezado=False)
            return False
        # Lo que se ha nombrado en esta orden es el «ella», «ahí»... de la siguiente.
        self.traductor.rutas = dict(traduccion.rutas)
        modulos_es.refrescar(self.ns["_es"])
        modulos_es.activar(self.ns["_es"])
        try:
            exec(compilado, self.ns)
        except KeyboardInterrupt:
            self._vaciar()
            self.escribir("(Interrumpido)")
            return False
        except SystemExit:
            self._vaciar()
            return True
        except BaseException as error:  # noqa: B902 - se explica cualquier error
            self._vaciar()
            self._explicar(error, traduccion, _linea_del_error(error, self.archivo))
            return False
        finally:
            modulos_es.desactivar()
            self.traductor.ns = self.ns
        self._vaciar()
        return True

    def _explicar(self, error: BaseException, traduccion: Traduccion, linea_python: int, empezado: bool = True) -> None:
        """Dice en español qué ha fallado y dónde. Sin ``empezado``, no se llegó a hacer nada."""
        mensaje = explicar_excepcion(error)
        linea = traduccion.linea_espanol(linea_python)
        fuera = modulos_es.donde_fallo(error, self.archivo)
        if fuera is not None:
            # Ha saltado dentro de un programa cargado desde este: se dice en cuál y dónde.
            archivo, linea_fuera, texto = fuera
            self.escribir("Error en la línea %d de «%s»: %s" % (linea_fuera, archivo, mensaje))
            if texto:
                self.escribir("  » " + texto)
            if linea and len([x for x in traduccion.lineas if x.strip()]) > 1:
                self.escribir("  (se llegó ahí desde la línea %d: «%s»)" % (linea, traduccion.lineas[linea - 1].strip()))
            return
        varias = len([x for x in traduccion.lineas if x.strip()]) > 1
        paso = traduccion.paso_espanol(linea_python) if linea_python else None
        if paso is not None:
            # «crea la carpeta x, entra en y, crea 1.txt»: se dice qué paso ha fallado
            # y que los de antes ya están hechos (y los de después, no).
            numero, total, texto = paso
            donde = "en la línea %d, paso %d de %d" % (linea, numero, total) if varias and linea else "en el paso %d de %d" % (numero, total)
            self.escribir("Error %s: %s" % (donde, mensaje))
            self.escribir("  » " + texto)
            hechos = _pasos_hechos(numero, total) if empezado else "No se ha hecho ningún paso."
            if hechos:
                self.escribir("  (%s)" % hechos)
        elif linea and varias:
            self.escribir("Error en la línea %d: %s" % (linea, mensaje))
            texto = traduccion.lineas[linea - 1].strip() if linea - 1 < len(traduccion.lineas) else ""
            if texto:
                self.escribir("  » " + texto)
        else:
            self.escribir("Error: " + mensaje)

    def variables(self) -> Dict[str, Any]:
        """Variables creadas por el usuario (sin las internas)."""
        return {
            k: v
            for k, v in self.ns.items()
            if not k.startswith("_") and k not in ("print", "input")
        }


def _pasos_hechos(numero: int, total: int) -> str:
    """Qué se ha hecho ya cuando falla el paso ``numero`` de ``total``."""
    if numero <= 1:
        return "No se ha hecho ningún paso."
    if numero == 2:
        antes = "El paso 1 ya está hecho"
    elif numero == 3:
        antes = "Los pasos 1 y 2 ya están hechos"
    else:
        antes = "Los pasos del 1 al %d ya están hechos" % (numero - 1)
    if numero < total:
        return antes + "; los de después, no."
    return antes + "."


def _linea_del_error(error: BaseException, archivo: str = NOMBRE_ARCHIVO) -> int:
    """La línea del código traducido donde saltó el error (la más interna)."""
    linea = 0
    for marco in traceback.extract_tb(error.__traceback__):
        if marco.filename == archivo:
            linea = marco.lineno or 0
    return linea


def _a_la_pantalla(trozo: str) -> None:
    sys.stdout.write(trozo)
    sys.stdout.flush()


def ejecutar_archivo(
    ruta: str,
    escribir: Callable[[str], None] = print,
    argumentos: Optional[List[str]] = None,
    salida: Optional[Callable[[str], Any]] = None,
    leer: Optional[Callable[[str], str]] = None,
) -> int:
    """Ejecuta un programa en español (``.es``). Devuelve el código de salida.

    :param escribir: función que enseña los errores (una línea cada vez).
    :param argumentos: lo que se escribió detrás del nombre del programa
        (el programa lo ve con «los argumentos del programa»).
    :param salida: función que escribe lo que muestra el programa (por
        defecto, la pantalla).
    :param leer: función para pedir datos (por defecto, el teclado).
    """
    try:
        with open(ruta, encoding="utf-8-sig") as archivo:
            texto = archivo.read()
    except (OSError, UnicodeDecodeError) as error:
        escribir("No puedo abrir «%s»: %s" % (ruta, explicar_excepcion(error)))
        return 2
    sesion = SesionPython(escribir=escribir, salida=salida or _a_la_pantalla, leer=leer)
    anteriores = sys.argv
    sys.argv = [ruta] + list(argumentos or [])
    try:
        with modulos_es.programa(ruta):
            return 0 if sesion.ejecutar(texto) else 1
    finally:
        sys.argv = anteriores
