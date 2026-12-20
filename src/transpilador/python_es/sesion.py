"""Sesión de Python en español: traduce, ejecuta y recuerda las variables."""

from __future__ import annotations

import sys
import traceback
from typing import Any, Callable, Dict, List, Optional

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
    """

    def __init__(
        self,
        ctx: Any = None,
        escribir: Callable[[str], None] = print,
        leer: Optional[Callable[[str], str]] = None,
        salida: Optional[Callable[[str], Any]] = None,
    ) -> None:
        self.ctx = ctx
        self.escribir = escribir
        self._pendiente = ""
        if salida is None:
            salida = self._salida_por_lineas
        self.ns: Dict[str, Any] = crear_espacio(salida=salida, leer=leer)
        self.traductor = Traductor(self.ns)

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
                compilado = compile(traduccion.codigo, NOMBRE_ARCHIVO, "exec")
        except SyntaxError as error:
            self._explicar(error, traduccion, error.lineno or 0)
            return False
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
            self._explicar(error, traduccion, _linea_del_error(error))
            return False
        finally:
            self.traductor.ns = self.ns
        self._vaciar()
        return True

    def _explicar(self, error: BaseException, traduccion: Traduccion, linea_python: int) -> None:
        mensaje = explicar_excepcion(error)
        linea = traduccion.linea_espanol(linea_python)
        varias = len([x for x in traduccion.lineas if x.strip()]) > 1
        if linea and varias:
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


def _linea_del_error(error: BaseException) -> int:
    """La línea del código traducido donde saltó el error (la más interna)."""
    linea = 0
    for marco in traceback.extract_tb(error.__traceback__):
        if marco.filename == NOMBRE_ARCHIVO:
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
        return 0 if sesion.ejecutar(texto) else 1
    finally:
        sys.argv = anteriores
