"""Python en español telegráfico.

Se escribe como se contaría en voz alta, con frases cortas::

    pide edad
    si edad mayor que 17 entonces muestra adulto
    si no muestra niño

y se ejecuta como Python. El diccionario de palabras está en
:mod:`.diccionario`; el analizador, en :mod:`.parser`; los programas de
varias líneas, en :mod:`.programa`.
"""

from __future__ import annotations

from .errores import ErrorEspanol
from .programa import Traduccion, Traductor
from .sesion import SesionPython, ejecutar_archivo

__all__ = ["ErrorEspanol", "SesionPython", "Traduccion", "Traductor", "ejecutar_archivo"]
