"""Configuración común de las pruebas."""

import os
import sys

# Permite ejecutar las pruebas sin instalar el paquete (también con pytest < 7).
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(RAIZ, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)
