"""Ayudas para escribir pruebas de reglas de forma corta.

Ejemplo::

    from util import comando, regla_de

    def test_listar():
        assert comando("ver archivos") == "ls"
        assert regla_de("ver archivos") == "navegacion.listar"
"""

from __future__ import annotations

import io
from typing import Callable, List, Optional, Tuple

from transpilador import motor
from transpilador.consola import Consola
from transpilador.contexto import Contexto
from transpilador.reglas import todas_las_reglas


def ctx(**cambios) -> Contexto:
    """Contexto de pruebas: Linux con apt, usuario normal, /home/usuario."""
    return Contexto.para_pruebas(**cambios)


def traducir(frase: str, contexto: Optional[Contexto] = None) -> Optional[motor.Coincidencia]:
    return motor.traducir(frase, todas_las_reglas(), contexto or ctx())


def comando(frase: str, contexto: Optional[Contexto] = None) -> str:
    """Comando bash al que se traduce ``frase`` (falla si no se entiende)."""
    coincidencia = traducir(frase, contexto)
    assert coincidencia is not None, "No se ha entendido la frase: %r" % frase
    return coincidencia.comando


def regla_de(frase: str, contexto: Optional[Contexto] = None) -> Optional[str]:
    """id de la regla que se usa para ``frase`` (None si ninguna)."""
    encontrado = motor.buscar(frase, todas_las_reglas())
    return encontrado[0].id if encontrado else None


def es_peligrosa(frase: str, contexto: Optional[Contexto] = None) -> bool:
    coincidencia = traducir(frase, contexto)
    assert coincidencia is not None, "No se ha entendido la frase: %r" % frase
    return coincidencia.peligroso


class EjecutorFalso:
    """Ejecutor que apunta los comandos en vez de ejecutarlos."""

    def __init__(self) -> None:
        self.comandos: List[Tuple[str, bool]] = []
        self.codigo = 0

    def ejecutar(self, comando: str, desde_espanol: bool = False) -> int:
        self.comandos.append((comando, desde_espanol))
        return self.codigo

    def cerrar(self) -> None:
        pass


def consola_de_prueba(respuestas: Optional[List[str]] = None, contexto: Optional[Contexto] = None):
    """Crea una consola con un ejecutor falso y entrada/salida en memoria.

    Devuelve ``(consola, ejecutor, salida)``. ``respuestas`` son las líneas
    que leerá la consola cuando pregunte algo (confirmaciones, etc.).
    """
    pendientes = list(respuestas or [])

    def entrada(_prompt: str = "") -> str:
        if not pendientes:
            raise EOFError
        return pendientes.pop(0)

    salida = io.StringIO()
    ejecutor = EjecutorFalso()
    consola = Consola(ctx=contexto or ctx(), entrada=entrada, salida=salida, color=False, ejecutor=ejecutor)
    return consola, ejecutor, salida
