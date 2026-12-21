"""El transpilador es solo código: no depende de internet, de APIs ni de nada que alguien pueda quitar.

Solo necesita Python y lo que Python trae de serie. Estas pruebas lo
comprueban para que siga siendo verdad.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import re
import subprocess
import sys
import sysconfig
import textwrap
from typing import Dict, Iterator, List, Set, Tuple

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAQUETE = os.path.join(RAIZ, "src", "transpilador")

#: Los módulos de Python con los que un programa se conecta a otros ordenadores.
DE_RED = frozenset(
    """socket ssl http urllib ftplib smtplib poplib imaplib nntplib telnetlib xmlrpc webbrowser asyncio
    socketserver selectors smtpd wsgiref""".split()
)


def _archivos() -> Iterator[str]:
    for carpeta, _, nombres in os.walk(PAQUETE):
        for nombre in sorted(nombres):
            if nombre.endswith(".py"):
                yield os.path.join(carpeta, nombre)


def _importaciones(ruta: str) -> List[Tuple[str, bool]]:
    """``[(módulo, arriba)]``: lo que importa un archivo y si lo hace nada más cargarse (fuera de una función)."""
    with open(ruta, encoding="utf-8") as archivo:
        arbol = ast.parse(archivo.read())
    encontradas: List[Tuple[str, bool]] = []

    def recorrer(nodo: ast.AST, arriba: bool) -> None:
        for hijo in ast.iter_child_nodes(nodo):
            if isinstance(hijo, ast.Import):
                encontradas.extend((alias.name.split(".")[0], arriba) for alias in hijo.names)
            elif isinstance(hijo, ast.ImportFrom):
                if hijo.level == 0 and hijo.module:
                    encontradas.append((hijo.module.split(".")[0], arriba))
            recorrer(hijo, arriba and not isinstance(hijo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)))

    recorrer(arbol, True)
    return encontradas


def _viene_con_python(modulo: str) -> bool:
    nombres = getattr(sys, "stdlib_module_names", None)
    if nombres is not None:
        return modulo in nombres
    if modulo in sys.builtin_module_names:  # Python 3.8 y 3.9
        return True
    hallado = importlib.util.find_spec(modulo)
    if hallado is None or not hallado.origin:
        return False
    if hallado.origin in ("built-in", "frozen"):
        return True
    origen = os.path.realpath(hallado.origin)
    de_python = os.path.realpath(sysconfig.get_paths()["stdlib"])
    return origen.startswith(de_python) and "site-packages" not in origen and "dist-packages" not in origen


def test_el_paquete_solo_usa_lo_que_trae_python():
    de_fuera: Dict[str, Set[str]] = {}
    for ruta in _archivos():
        for modulo, _ in _importaciones(ruta):
            if modulo != "transpilador" and not _viene_con_python(modulo):
                de_fuera.setdefault(modulo, set()).add(os.path.relpath(ruta, RAIZ))
    assert not de_fuera, "hay piezas que no vienen con Python: %r" % de_fuera


def test_no_declara_dependencias():
    with open(os.path.join(RAIZ, "pyproject.toml"), encoding="utf-8") as archivo:
        proyecto = archivo.read()
    assert re.search(r"^dependencies = \[\]$", proyecto, flags=re.MULTILINE)
    assert 'requires-python = ">=3.8"' in proyecto


def test_la_red_solo_se_toca_cuando_la_persona_lo_pide():
    """Lo que sirve para conectarse no se carga al arrancar: solo dentro de las órdenes que lo piden."""
    arriba: List[Tuple[str, str]] = []
    dentro: Set[str] = set()
    for ruta in _archivos():
        for modulo, nada_mas_cargar in _importaciones(ruta):
            if modulo not in DE_RED:
                continue
            if nada_mas_cargar:
                arriba.append((os.path.relpath(ruta, PAQUETE), modulo))
            else:
                dentro.add(os.path.relpath(ruta, PAQUETE))
    assert not arriba, "se cargan piezas de red al arrancar: %r" % arriba
    # «descarga...», «lee la página...», «haz ping a...», «abre youtube»...: solo las órdenes que salen a la red.
    # Y las ayudas que la fábrica copia en las herramientas que se piden para eso (mirar una web, los puertos...).
    assert dentro <= {os.path.join("python_es", "ayudas.py"), os.path.join("python_es", "tareas.py"),
                      os.path.join("fabrica", "utiles.py")}


CONVERSACION = """
    import io, os, sys

    %(antes)s
    from transpilador.consola import Consola

    salida = io.StringIO()
    consola = Consola(entrada=lambda _pregunta="": "", salida=salida, color=False)
    consola.conversa = True
    for frase in [
        "hola", "me llamo Ana", "¿quién eres?", "x vale 17", "¿x es primo?", "el doble de x", "guarda eso en total",
        "recuerda que la capital de Francia es París", "¿quién descubrió América?", "tira un dado", "¿qué día es hoy?",
        "muestra la raíz de 16", "lista vale [3, 1, 2]", "ordena lista", "deshaz", "muestra 1 entre 0", "¿por qué?",
        "mustra hola", "sí", "¿qué llevamos?", "cuéntame un chiste", "ayuda", "cómo ordeno una lista", "variables",
        "función doble con n devuelve n por 2", "muestra doble de 21",
    ]:
        consola.procesar(frase)
    texto = salida.getvalue()
    for esperado in ["Encantado, Ana", "Sí.", "34", "Eso no lo sé", "42", "Cada frase empieza de cero"]:
        assert esperado in texto, esperado
    cargados = sorted(m for m in sys.modules if m.split(".")[0].lstrip("_") in %(red)r and sys.modules[m] is not None)
    print("RED:" + ",".join(cargados))
"""


def _conversar(antes: str = "") -> str:
    codigo = textwrap.dedent(CONVERSACION) % {"antes": antes, "red": sorted(DE_RED)}
    entorno = dict(os.environ, PYTHONPATH=os.path.join(RAIZ, "src"), PYTHONIOENCODING="utf-8")
    hecho = subprocess.run(
        [sys.executable, "-c", codigo], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, env=entorno
    )
    assert hecho.returncode == 0, hecho.stderr
    return hecho.stdout


def test_conversar_no_carga_ni_una_pieza_de_red():
    """Arrancar, charlar, programar y pedir ayuda: sin cargar nada con lo que conectarse."""
    assert _conversar().strip().splitlines()[-1] == "RED:"


def test_funciona_aunque_le_quiten_la_red():
    """Con las piezas de red de Python quitadas del todo, sigue haciendo lo mismo."""
    quitar = "for _m in %r:\n    sys.modules[_m] = None" % (sorted(DE_RED) + ["_socket", "_ssl", "urllib.request", "http.client"],)
    assert _conversar(quitar).strip().splitlines()[-1] == "RED:"
