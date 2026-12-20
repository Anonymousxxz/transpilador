"""Ayudas que usa el código traducido mientras se ejecuta (se llaman ``_es``).

El código que sale de las frases en español llama a estas funciones cuando
Python, tal cual, no hace lo que espera una persona: mostrar «verdadero» en
vez de ``True`` o «3,5» en vez de ``3.5``, contar de 1 a 10 incluyendo el 10,
pedir un dato y quedarse con un número si se escribe un número...
"""

from __future__ import annotations

import builtins
import math
import re
import sys
import types
from typing import Any, Callable, Dict, Iterable, List, Optional

__all__ = ["Ayudas", "crear_espacio"]

_RE_ENTERO = re.compile(r"^[-+]?\d+$")
_RE_DECIMAL = re.compile(r"^[-+]?(?:\d+[.,]\d*|[.,]\d+)$")


class ErrorEs(Exception):
    """Un error con el mensaje ya en español."""


def _numero_de_texto(texto: str) -> Any:
    """``"5"`` → 5, ``"3,5"`` → 3.5; si no es un número, el texto tal cual."""
    limpio = texto.strip()
    if _RE_ENTERO.match(limpio):
        return int(limpio)
    if _RE_DECIMAL.match(limpio):
        return float(limpio.replace(",", "."))
    return texto


def _decimal(valor: float) -> str:
    if math.isinf(valor):
        return "infinito" if valor > 0 else "menos infinito"
    if math.isnan(valor):
        return "no es un número"
    if valor == int(valor) and abs(valor) < 1e16:
        return str(int(valor))
    texto = repr(valor)
    # Como una calculadora: 10 / 3 → 3,33333333333 y 0,1 + 0,2 → 0,3.
    corto = "%.12g" % valor
    if ("e" in corto) == ("e" in texto):
        texto = corto
    return texto.replace(".", ",")


def _tiene_decimales(valores: Iterable[Any]) -> bool:
    for v in valores:
        if isinstance(v, float) and not (v == int(v) if math.isfinite(v) else False):
            return True
    return False


class Ayudas:
    """El objeto ``_es`` que ve el código traducido.

    :param salida: función que escribe texto tal cual, sin añadir saltos de
        línea (por defecto, en la salida estándar).
    :param leer: función para pedir texto (por defecto, ``input``).
    """

    ErrorEs = ErrorEs

    def __init__(
        self,
        salida: Optional[Callable[[str], Any]] = None,
        leer: Optional[Callable[[str], str]] = None,
    ) -> None:
        self._salida = salida
        self._leer = leer

    # ------------------------------------------------------------------
    # Mostrar
    # ------------------------------------------------------------------
    def texto(self, valor: Any, dentro: bool = False) -> str:
        """Cómo se enseña un valor a una persona."""
        if valor is True:
            return "verdadero"
        if valor is False:
            return "falso"
        if valor is None:
            return "nada"
        if isinstance(valor, float):
            return _decimal(valor)
        if isinstance(valor, str):
            return repr(valor) if dentro else valor
        if isinstance(valor, range):
            valor = list(valor)
        if isinstance(valor, (list, tuple, set, frozenset)):
            elementos = list(valor)
            if isinstance(valor, (set, frozenset)):
                try:
                    elementos = sorted(elementos)
                except TypeError:
                    pass
            separador = "; " if _tiene_decimales(elementos) else ", "
            interior = separador.join(self.texto(x, True) for x in elementos)
            if isinstance(valor, tuple):
                return "(%s%s)" % (interior, "," if len(elementos) == 1 else "")
            if isinstance(valor, (set, frozenset)):
                return "{%s}" % interior if elementos else "conjunto vacío"
            return "[%s]" % interior
        if isinstance(valor, dict):
            separador = "; " if _tiene_decimales(valor.values()) else ", "
            return "{%s}" % separador.join(
                "%s: %s" % (self.texto(k, True), self.texto(v, True)) for k, v in valor.items()
            )
        if isinstance(valor, types.ModuleType):
            return "módulo %s" % valor.__name__
        if isinstance(valor, type):
            return "clase %s" % valor.__name__
        if isinstance(valor, (types.FunctionType, types.BuiltinFunctionType, types.MethodType)):
            return "función %s" % getattr(valor, "__name__", "?")
        clase = type(valor)
        if clase.__repr__ is object.__repr__ and clase.__str__ is object.__str__:
            datos = getattr(valor, "__dict__", None)
            if datos:
                return "%s(%s)" % (
                    clase.__name__,
                    ", ".join("%s=%s" % (k, self.texto(v, True)) for k, v in datos.items() if not k.startswith("_")),
                )
            return "%s()" % clase.__name__
        return str(valor) if not dentro else repr(valor)

    def imprimir(self, *valores: Any, sep: str = " ", end: str = "\n", file: Any = None, flush: bool = False) -> None:
        """``print`` en español: «verdadero», «3,5»..."""
        texto = sep.join(self.texto(v) for v in valores) + end
        if file is not None and file is not sys.stdout:
            file.write(texto)
            if flush:
                file.flush()
            return
        self.escribir(texto)

    def escribir(self, texto: str) -> None:
        """Escribe texto tal cual (sin añadir un salto de línea)."""
        if self._salida is not None:
            self._salida(texto)
            return
        sys.stdout.write(texto)
        sys.stdout.flush()

    def ver(self, valor: Any) -> Any:
        """Enseña el valor de una frase que solo calcula algo («5 más 3»)."""
        if valor is not None:
            self.imprimir(valor)
        return None

    # ------------------------------------------------------------------
    # Pedir datos
    # ------------------------------------------------------------------
    def _input(self, mensaje: str) -> str:
        if self._leer is not None:
            return self._leer(mensaje)
        return builtins.input(mensaje)

    def pedir(self, mensaje: str = "") -> Any:
        """Pide un dato. Si la respuesta es un número, devuelve el número."""
        return _numero_de_texto(self._input(mensaje))

    def pedir_texto(self, mensaje: str = "") -> str:
        return self._input(mensaje)

    def pedir_numero(self, mensaje: str = "") -> Any:
        """Pide un número y vuelve a preguntar hasta que lo sea."""
        while True:
            respuesta = _numero_de_texto(self._input(mensaje))
            if isinstance(respuesta, (int, float)):
                return respuesta
            self.imprimir("Eso no es un número. Escribe un número, por favor.")

    def numero(self, valor: Any) -> Any:
        """Convierte en número (``"3,5"`` → 3.5, ``"7"`` → 7)."""
        if isinstance(valor, bool):
            return int(valor)
        if isinstance(valor, (int, float)):
            return valor
        if isinstance(valor, str):
            resultado = _numero_de_texto(valor)
            if isinstance(resultado, (int, float)):
                return resultado
            raise ErrorEs("«%s» no es un número." % valor)
        return float(valor)

    # ------------------------------------------------------------------
    # Rangos y posiciones (contando desde 1)
    # ------------------------------------------------------------------
    def rango(self, inicio: Any, fin: Any, paso: Any = None) -> range:
        """De ``inicio`` a ``fin``, los dos incluidos; hacia atrás si hace falta."""
        inicio = self._entero(inicio)
        fin = self._entero(fin)
        if paso is None:
            paso = 1 if fin >= inicio else -1
        else:
            paso = self._entero(paso)
            if paso == 0:
                raise ErrorEs("No se puede contar de 0 en 0.")
            paso = abs(paso) if fin >= inicio else -abs(paso)
        return range(inicio, fin + (1 if paso > 0 else -1), paso)

    def _entero(self, valor: Any) -> int:
        if isinstance(valor, bool):
            return int(valor)
        if isinstance(valor, int):
            return valor
        if isinstance(valor, float) and valor == int(valor):
            return int(valor)
        if isinstance(valor, str):
            numero = _numero_de_texto(valor)
            if isinstance(numero, int):
                return numero
        raise ErrorEs("Para contar hacen falta números enteros, y «%s» no lo es." % self.texto(valor))

    def posicion(self, coleccion: Any, elemento: Any) -> int:
        """Posición (desde 1) de un elemento."""
        try:
            return coleccion.index(elemento) + 1
        except ValueError:
            raise ErrorEs("%s no está en %s." % (self.texto(elemento, True), self.texto(coleccion, True))) from None

    def elemento(self, coleccion: Any, posicion: Any) -> Any:
        """El elemento en la posición ``posicion`` (la primera es la 1)."""
        n = self._entero(posicion)
        if n == 0:
            raise ErrorEs("Las posiciones empiezan en 1 (la primera es la 1).")
        indice = n - 1 if n > 0 else n
        try:
            return coleccion[indice]
        except IndexError:
            raise ErrorEs("No hay posición %d: solo hay %d elementos." % (n, len(coleccion))) from None

    def poner_elemento(self, coleccion: Any, posicion: Any, valor: Any) -> None:
        n = self._entero(posicion)
        if n == 0:
            raise ErrorEs("Las posiciones empiezan en 1 (la primera es la 1).")
        indice = n - 1 if n > 0 else n
        try:
            coleccion[indice] = valor
        except IndexError:
            raise ErrorEs("No hay posición %d: solo hay %d elementos." % (n, len(coleccion))) from None

    def trozo(self, coleccion: Any, desde: Any = None, hasta: Any = None) -> Any:
        """Del elemento ``desde`` al ``hasta`` (desde 1, los dos incluidos)."""
        a = None if desde is None else max(self._entero(desde) - 1, 0)
        b = None if hasta is None else self._entero(hasta)
        return coleccion[a:b]

    # ------------------------------------------------------------------
    # Datos de diccionarios y objetos
    # ------------------------------------------------------------------
    def dato(self, objeto: Any, clave: Any) -> Any:
        """«nombre de persona»: ``persona['nombre']`` o ``persona.nombre``."""
        if isinstance(objeto, dict):
            if clave in objeto:
                return objeto[clave]
            if isinstance(clave, str):
                for k in objeto:
                    if isinstance(k, str) and k.lower() == clave.lower():
                        return objeto[k]
            raise ErrorEs("No hay ningún dato «%s» en %s." % (clave, self.texto(objeto, True)))
        if isinstance(clave, str) and hasattr(objeto, clave):
            return getattr(objeto, clave)
        raise ErrorEs("%s no tiene ningún dato «%s»." % (self.texto(objeto, True), clave))

    def poner_dato(self, objeto: Any, clave: Any, valor: Any) -> None:
        if isinstance(objeto, dict):
            objeto[clave] = valor
        else:
            setattr(objeto, clave, valor)

    # ------------------------------------------------------------------
    # Otros
    # ------------------------------------------------------------------
    def largo(self, valor: Any) -> int:
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            return len(str(valor).replace("-", "").replace(".", ""))
        return len(valor)

    def leer_archivo(self, ruta: Any) -> str:
        with open(str(ruta), encoding="utf-8") as archivo:
            return archivo.read()

    def lineas_archivo(self, ruta: Any) -> List[str]:
        with open(str(ruta), encoding="utf-8") as archivo:
            return archivo.read().splitlines()

    def escribir_archivo(self, ruta: Any, contenido: Any, anadir: bool = False) -> None:
        if isinstance(contenido, (list, tuple)):
            texto = "\n".join(self.texto(x) for x in contenido) + "\n"
        else:
            texto = self.texto(contenido)
            if anadir and not texto.endswith("\n"):
                texto += "\n"
        with open(str(ruta), "a" if anadir else "w", encoding="utf-8") as archivo:
            archivo.write(texto)

    def tipo(self, valor: Any) -> str:
        """El tipo de un valor, en español: «número entero», «texto»..."""
        if isinstance(valor, bool):
            return "verdadero o falso"
        nombres = {
            int: "número entero", float: "número decimal", str: "texto", list: "lista", dict: "diccionario",
            set: "conjunto", tuple: "tupla", range: "rango", type(None): "nada",
        }
        for clase, nombre in nombres.items():
            if isinstance(valor, clase):
                return nombre
        if isinstance(valor, types.ModuleType):
            return "módulo"
        if isinstance(valor, type):
            return "clase"
        if callable(valor):
            return "función"
        return type(valor).__name__

    def unir(self, elementos: Iterable[Any], separador: str = " ") -> str:
        """Une los elementos en un texto: «une lista con comas»."""
        return separador.join(self.texto(x) for x in elementos)

    def invertir(self, valor: Any) -> Any:
        if isinstance(valor, str):
            return valor[::-1]
        if isinstance(valor, tuple):
            return valor[::-1]
        return list(reversed(list(valor)))

    def al_azar(self, inicio: Any, fin: Any) -> Any:
        import random

        if isinstance(inicio, float) or isinstance(fin, float):
            return random.uniform(inicio, fin)
        a, b = self._entero(inicio), self._entero(fin)
        return random.randint(min(a, b), max(a, b))

    # Cada área del diccionario pone sus ayudas debajo de su marca.
    # --- área: texto ---
    def texto_sin_tildes(self, valor: Any) -> str:
        """El texto sin tildes ni diéresis: «canción» → «cancion» (la ñ se queda)."""
        import unicodedata

        texto = valor if isinstance(valor, str) else self.texto(valor)
        partes = []
        for letra in texto:
            if letra in "ñÑ":
                partes.append(letra)
                continue
            descompuesta = unicodedata.normalize("NFD", letra)
            partes.append("".join(c for c in descompuesta if not unicodedata.combining(c)))
        return unicodedata.normalize("NFC", "".join(partes))

    def texto_es_palindromo(self, valor: Any) -> bool:
        """Si se lee igual del derecho y del revés, sin mirar mayúsculas, espacios, signos ni tildes."""
        letras = [c for c in self.texto_sin_tildes(valor).lower() if c.isalnum()]
        return letras == letras[::-1]

    # --- área: colecciones ---
    # --- área: funciones y comprensiones ---
    # --- área: sentencias ---
    # --- área: archivos y sistema ---
    # --- área: modulos ---
    # --- área: clases ---
    # --- área: tortuga ---


def crear_espacio(
    salida: Optional[Callable[[str], Any]] = None,
    leer: Optional[Callable[[str], str]] = None,
) -> Dict[str, Any]:
    """Espacio de variables nuevo para ejecutar código traducido."""
    ayudas = Ayudas(salida, leer)
    return {
        "__name__": "__main__",
        "__builtins__": builtins,
        "_es": ayudas,
        "print": ayudas.imprimir,
        "input": ayudas.pedir_texto,
    }
