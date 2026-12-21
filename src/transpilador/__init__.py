"""Transpilador: fábrica de herramientas en español.

Le pides una herramienta con tus palabras («organiza mis descargas por tipo»,
«avísame si la batería baja del 20%») y te la crea en la carpeta
«herramientas»: un archivo .py que funciona solo, con menú, ajustes y modo
automático (:mod:`.fabrica`). Entiende los pedidos con reglas propias, sin
modelos ni servicios de nadie, y escribe los programas que describes en
español telegráfico, que por dentro se convierte en Python.
"""

__version__ = "0.3.0"

__all__ = ["__version__"]
