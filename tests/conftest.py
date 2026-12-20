"""Configuración común de las pruebas."""

import os
import sys

# Permite ejecutar las pruebas sin instalar el paquete (también con pytest < 7).
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(RAIZ, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

# Las pruebas no tocan lo que la persona le haya enseñado al transpilador de
# verdad: aquí la memoria de la conversación no se guarda en ningún archivo
# (las pruebas que la guardan dicen ellas dónde).
os.environ["TRANSPILADOR_MEMORIA"] = ""
