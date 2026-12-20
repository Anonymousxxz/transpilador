"""Símbolos: los nombres que ya existen (variables, funciones, clases...).

Sirven para saber si una palabra es una variable (``muestra edad`` →
``print(edad)``) o un texto (``muestra hola`` → ``print('hola')``). Se busca
sin distinguir mayúsculas ni tildes, así «Edad», «edad» y «édad» son lo mismo.
"""

from __future__ import annotations

import builtins
import keyword
import types
from typing import Any, Dict, FrozenSet, List, Optional, Tuple

from ..normalizar import normalizar
from .lexico import nombre_python

__all__ = ["Simbolos", "tipo_de_valor"]

# Nombres de Python que no se pueden usar como variables sin estropear las
# traducciones (las plantillas los usan). Si alguien los usa, se les añade "_".
_PROTEGIDOS = frozenset(
    """len sum max min abs round int float str list dict set tuple bool type range sorted reversed
    enumerate zip map filter any all input open isinstance print iter next chr ord divmod pow
    super object id""".split()
)


def tipo_de_valor(valor: Any) -> str:
    """Tipo de un valor real, con los nombres que usa :class:`~.nodos.Nodo`."""
    if isinstance(valor, bool):
        return "bool"
    if isinstance(valor, int):
        return "int"
    if isinstance(valor, float):
        return "float"
    if isinstance(valor, str):
        return "str"
    if isinstance(valor, list):
        return "list"
    if isinstance(valor, dict):
        return "dict"
    if isinstance(valor, (set, frozenset)):
        return "set"
    if isinstance(valor, tuple):
        return "tuple"
    if isinstance(valor, range):
        return "range"
    if valor is None:
        return "none"
    if isinstance(valor, types.ModuleType):
        return "modulo"
    if isinstance(valor, type):
        return "clase"
    if callable(valor):
        return "func"
    return "objeto"


def _es_constante(palabra: str) -> bool:
    """«IVA», «PI», «ANCHO_MAXIMO»: escrito todo en mayúsculas (y con dos letras por lo menos)."""
    return palabra.isupper() and sum(1 for letra in palabra if letra.isalpha()) >= 2


def _minuscula_y_mayuscula(palabra: str, real: str) -> bool:
    """«perro» y «Perro»: la palabra empieza en minúscula y el nombre real, en mayúscula."""
    return palabra[:1].islower() and real[:1].isupper()


class Simbolos:
    """Nombres conocidos: los del espacio de variables y los que se van creando.

    :param ns: el diccionario de variables de la sesión (puede ser None).
    """

    def __init__(self, ns: Optional[Dict[str, Any]] = None) -> None:
        self.ns = ns if ns is not None else {}
        self._locales: Dict[str, Tuple[str, Optional[str]]] = {}
        self._clases: Dict[str, str] = {}
        self._indice: Optional[Dict[str, str]] = None
        #: Dónde estamos: ``"modulo"``, ``"funcion"``, ``"clase"`` (cuerpo de
        #: una clase) o ``"metodo"`` (función dentro de una clase).
        self.ambito = "modulo"
        #: Nombre de la clase que se está definiendo (si la hay).
        self.clase: Optional[str] = None
        #: Nombres de métodos de las clases definidas (para «perro ladra»).
        self.metodos: Dict[str, str] = {}
        #: Variables del módulo (fuera de funciones), para saber cuándo
        #: hace falta ``global``.
        self.del_modulo: Dict[str, str] = {}
        #: Variables de los bucles en los que estamos (la última, la de dentro).
        self.bucles: List[str] = []

    def copia(self) -> "Simbolos":
        nueva = Simbolos(self.ns)
        nueva._locales = dict(self._locales)
        nueva._clases = dict(self._clases)
        nueva._indice = self._indice
        nueva.ambito = self.ambito
        nueva.clase = self.clase
        nueva.metodos = self.metodos  # compartido: los métodos se ven desde todas partes
        nueva.del_modulo = self.del_modulo
        nueva.bucles = list(self.bucles)
        return nueva

    def entrar(self, ambito: str, clase: Optional[str] = None) -> "Simbolos":
        """Copia para el interior de una función o clase."""
        nueva = self.copia()
        if ambito == "funcion" and self.ambito == "clase":
            ambito = "metodo"
        nueva.ambito = ambito
        if clase is not None:
            nueva.clase = clase
        return nueva

    def olvidar_indice(self) -> None:
        """Hay que llamarlo si cambian las variables de ``ns``."""
        self._indice = None

    def _indice_ns(self) -> Dict[str, str]:
        if self._indice is None:
            indice: Dict[str, str] = {}
            for real in self.ns:
                if real.startswith("_"):
                    continue
                indice.setdefault(normalizar(real), real)
            self._indice = indice
        return self._indice

    # ------------------------------------------------------------------
    def definir(self, real: str, tipo: Optional[str] = None) -> None:
        """Apunta que existe el nombre ``real`` (de Python) con ese tipo."""
        base = real
        if real.endswith("_") and (keyword.iskeyword(real[:-1]) or hasattr(builtins, real[:-1])):
            base = real[:-1]
        clave = normalizar(base)
        if tipo == "clase":
            self._clases[clave] = real
            return
        self._locales[clave] = (real, tipo)
        if self.ambito == "modulo" and tipo not in ("func", "modulo"):
            self.del_modulo[clave] = real

    def definidos(self) -> Dict[str, Optional[str]]:
        """Los nombres creados aquí (no los que ya estaban en el espacio): nombre real → tipo."""
        resultado: Dict[str, Optional[str]] = {
            real: tipo for real, tipo in self._locales.values() if not real.startswith("_")
        }
        for real in self._clases.values():
            if not real.startswith("_"):
                resultado[real] = "clase"
        return resultado

    def olvidar(self, real: str) -> None:
        """Quita un nombre que solo valía dentro de un bloque (la variable de un «según»)."""
        self._locales.pop(normalizar(real), None)

    def propios(self) -> FrozenSet[str]:
        """Nombres reales de las funciones y clases creadas por el usuario."""
        nombres = {real for real, tipo in self._locales.values() if tipo in ("func", "clase")}
        nombres.update(self._clases.values())
        for real, valor in self.ns.items():
            if real.startswith("_"):
                continue
            if isinstance(valor, type) or (callable(valor) and getattr(valor, "__module__", "") == "__main__"):
                nombres.add(real)
        return frozenset(nombres)

    def buscar(self, palabra: str) -> Optional[Tuple[str, Optional[str]]]:
        """``(nombre_real, tipo)`` de una palabra si es un nombre conocido.

        Si un objeto y su clase se escriben igual salvo la mayúscula («perro»
        y «Perro»), manda cómo se escribió: en minúscula, el objeto. Una
        palabra en minúscula no es una clase que empieza por mayúscula
        («muestra hola perro» no enseña la clase Perro).
        """
        clave = normalizar(palabra)
        if clave in self._locales:
            clase = self._clases.get(clave)
            if clase is not None and clase == palabra and self._locales[clave][0] != palabra:
                return clase, "clase"
            return self._locales[clave]
        real = self._indice_ns().get(clave)
        if real is not None:
            real = self._mejor_del_ns(palabra, clave, real)
            if isinstance(self.ns[real], type) and _minuscula_y_mayuscula(palabra, real):
                return None
            return real, tipo_de_valor(self.ns[real])
        if clave in self._clases and not _minuscula_y_mayuscula(palabra, self._clases[clave]):
            return self._clases[clave], "clase"
        return None

    def _mejor_del_ns(self, palabra: str, clave: str, real: str) -> str:
        """De los nombres del espacio que se escriben igual, el que encaja con ``palabra``."""
        if real == palabra or isinstance(self.ns[real], type) != palabra[:1].islower():
            return real
        for otro in self.ns:
            if otro != real and not otro.startswith("_") and normalizar(otro) == clave:
                if otro == palabra or isinstance(self.ns[otro], type) != palabra[:1].islower():
                    return otro
        return real

    def buscar_clase(self, palabra: str) -> Optional[str]:
        clave = normalizar(palabra)
        if clave in self._clases:
            return self._clases[clave]
        real = self._indice_ns().get(clave)
        if real is not None and not isinstance(self.ns[real], type):
            # «perro» (un objeto) y «Perro» (su clase) se escriben casi igual.
            real = next(
                (o for o in self.ns if not o.startswith("_") and normalizar(o) == clave and isinstance(self.ns[o], type)),
                None,
            )
        if real is not None and isinstance(self.ns[real], type):
            return real
        encontrado = self._locales.get(clave)
        if encontrado and encontrado[1] == "clase":
            return encontrado[0]
        return None

    def tipo(self, real: str) -> Optional[str]:
        encontrado = self.buscar(real)
        return encontrado[1] if encontrado else None

    def nombre_nuevo(self, palabra: str) -> str:
        """Nombre de Python para una variable nueva (o la que ya existe)."""
        encontrado = self.buscar(palabra)
        if encontrado is not None and encontrado[1] not in ("clase", "modulo"):
            return encontrado[0]
        nombre = nombre_python(palabra)
        if _es_constante(palabra):
            return nombre.upper()  # «IVA vale 21»: lo que se escribe todo en mayúsculas se queda así
        if nombre in _PROTEGIDOS or (hasattr(builtins, nombre) and not nombre.startswith("_") and nombre.islower()):
            nombre += "_"
        return nombre

    def nombre_clase(self, palabra: str) -> str:
        """Nombre de Python para una clase: con la primera letra en mayúscula."""
        existente = self.buscar_clase(palabra)
        if existente:
            return existente
        nombre = nombre_python(palabra).rstrip("_")
        return nombre[:1].upper() + nombre[1:]

    def nombres_variables(self) -> Dict[str, str]:
        """clave → nombre real de todas las variables conocidas (para sugerencias)."""
        resultado = dict(self._indice_ns())
        for clave, (real, _) in self._locales.items():
            resultado[clave] = real
        return resultado
