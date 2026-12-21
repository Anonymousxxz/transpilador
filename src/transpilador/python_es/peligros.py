"""Qué cosas que no se pueden deshacer haría un programa (antes de hacerlas).

La consola pregunta antes de ejecutar una orden que borra o vacía algo. Para
saberlo se mira el código ya traducido, así que da igual con qué palabras se
haya dicho en español (o si se ha escrito directamente en Python). Lo que se
devuelve es una explicación en español: nunca el código.
"""

from __future__ import annotations

import ast
from typing import List, Optional

__all__ = ["peligros"]

#: módulo.función → lo que hace (con el sitio del nombre).
_FUNCIONES = {
    ("os", "remove"): "borrar el archivo%s",
    ("os", "unlink"): "borrar el archivo%s",
    ("os", "rmdir"): "borrar la carpeta%s",
    ("os", "removedirs"): "borrar la carpeta%s",
    ("shutil", "rmtree"): "borrar la carpeta%s con todo lo que tiene dentro",
    ("os", "truncate"): "vaciar el archivo%s",
}
#: Métodos de una ruta (``pathlib``) que borran.
_METODOS = {
    "unlink": "borrar el archivo%s",
    "rmdir": "borrar la carpeta%s",
    "rmtree": "borrar la carpeta%s con todo lo que tiene dentro",
}
#: Funciones del objeto ``_es`` que borran.
_AYUDAS = {
    "borrar_carpeta_entera": "borrar la carpeta%s con todo lo que tiene dentro",
    "borrar_varios": "borrar todos los archivos%s",
    "vaciar_carpeta": "vaciar la carpeta%s (borrar todo lo que tiene dentro)",
    "cerrar_programa": "cerrar el programa%s",
    "apagar": "apagar el ordenador%s",
    "reiniciar": "reiniciar el ordenador%s",
}


def _nombre(nodo: Optional[ast.AST]) -> str:
    """« «notas.txt»» si el argumento es un texto fijo; si no, nada."""
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) and nodo.value:
        return " «%s»" % nodo.value
    if isinstance(nodo, ast.Call) and nodo.args:
        # pathlib.Path('notas.txt'), os.path.expanduser('~/notas.txt')...
        return _nombre(nodo.args[0])
    return ""


def _modo_escritura(llamada: ast.Call) -> bool:
    """True si es ``open(ruta, 'w')`` (abrir para escribir desde cero)."""
    if not (isinstance(llamada.func, ast.Name) and llamada.func.id == "open"):
        return False
    modo: Optional[ast.AST] = llamada.args[1] if len(llamada.args) > 1 else None
    for clave in llamada.keywords:
        if clave.arg == "mode":
            modo = clave.value
    return isinstance(modo, ast.Constant) and isinstance(modo.value, str) and "w" in modo.value


class _Buscador(ast.NodeVisitor):
    def __init__(self) -> None:
        self.encontrados: List[str] = []

    def _anotar(self, plantilla: str, argumento: Optional[ast.AST]) -> None:
        texto = plantilla % _nombre(argumento)
        if texto not in self.encontrados:
            self.encontrados.append(texto)

    # Definir una función o una clase no hace nada todavía.
    def visit_FunctionDef(self, nodo: ast.AST) -> None:
        return

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_ClassDef = visit_FunctionDef
    visit_Lambda = visit_FunctionDef

    def visit_Call(self, nodo: ast.Call) -> None:
        funcion = nodo.func
        primero = nodo.args[0] if nodo.args else None
        if isinstance(funcion, ast.Attribute):
            base = funcion.value
            if isinstance(base, ast.Name):
                plantilla = _FUNCIONES.get((base.id, funcion.attr))
                if plantilla is None and base.id == "_es":
                    plantilla = _AYUDAS.get(funcion.attr)
                if plantilla is not None:
                    self._anotar(plantilla, primero)
                elif funcion.attr in _METODOS and not nodo.args:
                    self._anotar(_METODOS[funcion.attr], None)
            elif funcion.attr in _METODOS:
                self._anotar(_METODOS[funcion.attr], base)
            elif (
                funcion.attr == "write_text"
                and isinstance(primero, ast.Constant)
                and primero.value == ""
                and isinstance(base, ast.Call)
            ):
                # pathlib.Path(ruta).write_text(''): dejar el archivo vacío
                self._anotar("vaciar el archivo%s", base)
            elif funcion.attr == "close" and isinstance(base, ast.Call) and _modo_escritura(base):
                # open(ruta, 'w').close(): dejar el archivo vacío
                self._anotar("vaciar el archivo%s", base.args[0] if base.args else None)
        self.generic_visit(nodo)


def peligros(codigo: str) -> List[str]:
    """Las cosas irreversibles que haría ``codigo``, dichas en español.

    Lista vacía si no borra ni vacía nada (o si el código no se puede leer).
    """
    try:
        arbol = ast.parse(codigo)
    except (SyntaxError, ValueError):
        return []
    buscador = _Buscador()
    buscador.visit(arbol)
    return buscador.encontrados
