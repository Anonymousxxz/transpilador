"""Ayudas para escribir pruebas de forma corta.

Ejemplo::

    from util import consola_de_prueba

    def test_mostrar():
        consola, salida = consola_de_prueba()
        assert consola.procesar("muestra hola") == 0
        assert salida.getvalue() == "hola\\n"
"""

from __future__ import annotations

import io
from typing import List, Optional, Tuple

from transpilador.consola import Consola
from transpilador.python_es import SesionPython


def consola_de_prueba(respuestas: Optional[List[str]] = None) -> Tuple[Consola, io.StringIO]:
    """Crea una consola con la entrada y la salida en memoria.

    Devuelve ``(consola, salida)``. ``respuestas`` son las líneas que leerá
    la consola cuando pida algo (órdenes, confirmaciones, datos...).
    """
    pendientes = list(respuestas or [])

    def entrada(_prompt: str = "") -> str:
        if not pendientes:
            raise EOFError
        return pendientes.pop(0)

    salida = io.StringIO()
    consola = Consola(entrada=entrada, salida=salida, color=False)
    return consola, salida


def codigo_de(frase: str) -> str:
    """El Python al que se traduce ``frase`` (falla si no se entiende)."""
    return SesionPython().traducir(frase).codigo.strip()


def ejecutar(texto: str, respuestas: Optional[List[str]] = None) -> str:
    """Ejecuta un programa en español y devuelve todo lo que enseña (también los errores)."""
    pendientes = list(respuestas or [])
    trozos: List[str] = []

    def leer(_prompt: str = "") -> str:
        if not pendientes:
            raise EOFError
        return pendientes.pop(0)

    sesion = SesionPython(escribir=lambda linea: trozos.append(linea + "\n"), leer=leer, salida=trozos.append)
    sesion.ejecutar(texto)
    return "".join(trozos)
