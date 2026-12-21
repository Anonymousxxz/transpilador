"""Convierte lo que traduce el transpilador en un programa de Python que
funciona solo, sin el transpilador.

El código traducido usa ``_es`` (las ayudas de :mod:`..python_es.ayudas`):
enseñar «verdadero» en vez de ``True``, pedir un número y quedarse con un
número... Para que el archivo funcione solo, se copian dentro las ayudas que
usa, y solo esas: se miran con :mod:`ast` las que llama el programa, las que
llaman ellas, y así hasta que no falta ninguna. Si alguna usa otro módulo del
transpilador (escribir números con letras, convertir medidas...), ese módulo
va dentro también, en su propio espacio de nombres.
"""

from __future__ import annotations

import ast
import builtins
import functools
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

__all__ = ["NoSePuedeExportar", "programa_python"]

_PAQUETE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # .../transpilador

#: Módulos que son el propio transpilador: si una ayuda los necesita, el programa no puede ir solo.
_NO_SE_COPIAN = ("sesion", "programa", "parser", "diccionario", "modulos_es", "formas", "simbolos", "consola")

#: Lo que se le dice a la persona cuando una ayuda no puede ir sola.
_PARA_QUE = {
    "ejecutar_programa": "poner en marcha programas escritos en español (.es)",
    "tortuga_color": "dibujar con la tortuga",
}


class NoSePuedeExportar(Exception):
    """El programa usa algo que solo funciona dentro del transpilador."""


@dataclass
class _Modulo:
    """Lo que se sabe de un archivo de Python del transpilador."""

    nombre: str  # «python_es.numeros_es»
    ruta: str
    lineas: List[str]
    arbol: ast.Module
    definiciones: Dict[str, ast.stmt] = field(default_factory=dict)
    importaciones: List[ast.stmt] = field(default_factory=list)


@functools.lru_cache(maxsize=None)
def _modulo(nombre: str) -> _Modulo:
    ruta = os.path.join(_PAQUETE, *nombre.split(".")) + ".py"
    with open(ruta, encoding="utf-8") as archivo:
        fuente = archivo.read()
    arbol = ast.parse(fuente)
    modulo = _Modulo(nombre, ruta, fuente.splitlines(keepends=True), arbol)
    for nodo in arbol.body:
        if isinstance(nodo, (ast.Import, ast.ImportFrom)):
            if isinstance(nodo, ast.ImportFrom) and nodo.module == "__future__":
                continue
            modulo.importaciones.append(nodo)
        elif isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            modulo.definiciones[nodo.name] = nodo
        elif isinstance(nodo, (ast.Assign, ast.AnnAssign)):
            objetivos = nodo.targets if isinstance(nodo, ast.Assign) else [nodo.target]
            for objetivo in objetivos:
                if isinstance(objetivo, ast.Name):
                    modulo.definiciones[objetivo.id] = nodo
    return modulo


def _primera(nodo: ast.AST) -> int:
    """La primera línea de un nodo, contando sus decoradores."""
    inicio = nodo.lineno  # type: ignore[attr-defined]
    for decorador in getattr(nodo, "decorator_list", ()):
        inicio = min(inicio, decorador.lineno)
    return inicio


def _texto(modulo: _Modulo, nodo: ast.AST) -> str:
    """Las líneas de un nodo tal como están escritas (con sus decoradores)."""
    return "".join(modulo.lineas[_primera(nodo) - 1:nodo.end_lineno])  # type: ignore[attr-defined]


def _usados(nodo: ast.AST) -> Tuple[Set[str], Set[str]]:
    """(nombres, atributos) que aparecen dentro del nodo."""
    nombres: Set[str] = set()
    atributos: Set[str] = set()
    for sub in ast.walk(nodo):
        if isinstance(sub, ast.Name):
            nombres.add(sub.id)
        elif isinstance(sub, ast.Attribute):
            atributos.add(sub.attr)
    return nombres, atributos


def _modulo_relativo(desde: str, nivel: int, nombre: Optional[str]) -> str:
    """«from . import numeros_es» dentro de python_es.ayudas → «python_es.numeros_es»."""
    partes = desde.split(".")[:-1]
    if nivel > 1:
        partes = partes[: len(partes) - (nivel - 1)]
    if nombre:
        partes += nombre.split(".")
    return ".".join(partes)


def _relativas(modulo: _Modulo, nodo: ast.AST) -> List[Tuple[ast.ImportFrom, List[Tuple[str, str, str]]]]:
    """Las importaciones relativas dentro de un nodo: (importación, [(módulo, nombre importado, nombre local)])."""
    encontradas = []
    for sub in ast.walk(nodo):
        if isinstance(sub, ast.ImportFrom) and sub.level:
            piezas = []
            for alias in sub.names:
                local = alias.asname or alias.name
                if sub.module is None:
                    piezas.append((_modulo_relativo(modulo.nombre, sub.level, alias.name), "", local))
                else:
                    piezas.append((_modulo_relativo(modulo.nombre, sub.level, sub.module), alias.name, local))
            encontradas.append((sub, piezas))
    return encontradas


def _variable_de(modulo: str) -> str:
    return "_modulo_" + modulo.split(".")[-1]


def _sin_relativas(modulo: _Modulo, nodo: ast.AST, texto: str, primera: int) -> str:
    """El texto del nodo con sus importaciones relativas cambiadas por los módulos copiados."""
    lineas = texto.splitlines(keepends=True)
    for importacion, piezas in sorted(_relativas(modulo, nodo), key=lambda par: -par[0].lineno):
        sangria = re.match(r"\s*", modulo.lineas[importacion.lineno - 1]).group(0)  # type: ignore[union-attr]
        nuevas = []
        for nombre_modulo, importado, local in piezas:
            variable = _variable_de(nombre_modulo)
            nuevas.append("%s%s = %s%s\n" % (sangria, local, variable, ("." + importado) if importado else ""))
        desde = importacion.lineno - primera
        hasta = importacion.end_lineno - primera + 1  # type: ignore[attr-defined]
        lineas[desde:hasta] = nuevas
    return "".join(lineas)


class _Recogida:
    """Lo que hay que copiar: ayudas, definiciones de ayudas.py y otros módulos enteros."""

    def __init__(self) -> None:
        self.ayudas = _modulo("python_es.ayudas")
        #: Las tareas del día a día (``class Ayudas(Tareas)``): sus métodos van dentro de la clase copiada.
        self.tareas = _modulo("python_es.tareas")
        self.clase = self.ayudas.definiciones["Ayudas"]
        assert isinstance(self.clase, ast.ClassDef)
        self.metodos: Dict[str, ast.stmt] = {}
        #: De qué archivo es cada método (los de Ayudas tapan a los de Tareas, como al heredar).
        self.origen: Dict[str, _Modulo] = {}
        for modulo, clase in ((self.tareas, self.tareas.definiciones.get("Tareas")), (self.ayudas, self.clase)):
            if not isinstance(clase, ast.ClassDef):
                continue
            for nodo in clase.body:
                if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.metodos[nodo.name] = nodo
                    self.origen[nodo.name] = modulo
                elif isinstance(nodo, ast.Assign):
                    for objetivo in nodo.targets:
                        if isinstance(objetivo, ast.Name):
                            self.metodos[objetivo.id] = nodo
                            self.origen[objetivo.id] = modulo
        self.metodos_usados: Set[str] = set()
        self.definiciones_usadas: Set[str] = set()
        #: Lo de fuera de la clase en tareas.py que usan sus métodos.
        self.definiciones_tareas: Set[str] = set()
        self.modulos: List[str] = []

    def metodo(self, nombre: str) -> None:
        if nombre in self.metodos_usados:
            return
        if nombre not in self.metodos:
            raise NoSePuedeExportar("usa «%s», que no es una de las ayudas" % nombre)
        self.metodos_usados.add(nombre)
        self._seguir(self.origen[nombre], self.metodos[nombre], nombre)

    @property
    def usa_tareas(self) -> bool:
        return any(self.origen[nombre] is self.tareas for nombre in self.metodos_usados)

    def definicion(self, nombre: str) -> None:
        if nombre in self.definiciones_usadas or nombre == "Ayudas":
            return
        self.definiciones_usadas.add(nombre)
        self._seguir(self.ayudas, self.ayudas.definiciones[nombre], nombre)

    def definicion_de_tareas(self, nombre: str) -> None:
        if nombre in self.definiciones_tareas or nombre == "Tareas":
            return
        self.definiciones_tareas.add(nombre)
        self._seguir(self.tareas, self.tareas.definiciones[nombre], nombre)

    def _seguir(self, modulo: _Modulo, nodo: ast.AST, quien: str) -> None:
        nombres, atributos = _usados(nodo)
        for nombre in sorted(nombres):
            if modulo is self.tareas:
                if nombre in self.tareas.definiciones:
                    self.definicion_de_tareas(nombre)
            elif nombre in self.ayudas.definiciones:
                self.definicion(nombre)
        for nombre in sorted(atributos):
            if nombre in self.metodos and not nombre.startswith("__"):
                self.metodo(nombre)
        for _, piezas in _relativas(modulo, nodo):
            for nombre_modulo, _, _ in piezas:
                self.modulo_entero(nombre_modulo, quien)

    def modulo_entero(self, nombre: str, quien: str) -> None:
        if nombre in self.modulos:
            return
        if any(nombre.split(".")[-1] == prohibido or (".%s." % prohibido) in ".%s." % nombre for prohibido in _NO_SE_COPIAN):
            raise NoSePuedeExportar("necesita el transpilador para %s" % _PARA_QUE.get(quien, "«%s»" % quien))
        modulo = _modulo(nombre)
        for _, piezas in _relativas(modulo, modulo.arbol):
            for otro, _, _ in piezas:
                self.modulo_entero(otro, quien)
        self.modulos.append(nombre)


def _nombres_libres(codigo: str) -> Tuple[Set[str], Set[str]]:
    """(métodos de ``_es`` que usa el código, nombres que usa sin definirlos)."""
    arbol = ast.parse(codigo)
    metodos: Set[str] = set()
    definidos: Set[str] = set()
    usados: Set[str] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Attribute) and isinstance(nodo.value, ast.Name) and nodo.value.id == "_es":
            metodos.add(nodo.attr)
        elif isinstance(nodo, ast.Name):
            (definidos if isinstance(nodo.ctx, ast.Store) else usados).add(nodo.id)
        elif isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            definidos.add(nodo.name)
        elif isinstance(nodo, ast.arg):
            definidos.add(nodo.arg)
        elif isinstance(nodo, (ast.Import, ast.ImportFrom)):
            for alias in nodo.names:
                definidos.add((alias.asname or alias.name).split(".")[0])
    propios = {"print", "input"} & (usados - definidos)  # los que en el programa son los de las ayudas
    return metodos, (usados - definidos - set(dir(builtins))) | propios


def _fuente_como_texto(modulo: _Modulo) -> str:
    """El código de un módulo como un texto de Python (una línea entre comillas por cada línea)."""
    fuente = "".join(modulo.lineas)
    trozos = []
    for linea in fuente.splitlines(keepends=True):
        trozos.append("    %r\n" % linea)
    return "(\n%s)" % "".join(trozos)


def _modulo_copiado(nombre: str, otros: List[str]) -> str:
    """Un módulo del transpilador metido en el programa, con sus importaciones relativas resueltas."""
    modulo = _modulo(nombre)
    texto = _sin_relativas(modulo, modulo.arbol, "".join(modulo.lineas), 1)
    copia = _Modulo(nombre, modulo.ruta, texto.splitlines(keepends=True), modulo.arbol)
    variable = _variable_de(nombre)
    interno = "_transpilador_" + nombre.split(".")[-1]
    lineas = [
        "%s = sys.modules[%r] = types.ModuleType(%r)\n" % (variable, interno, interno),
    ]
    for otro in otros:
        lineas.append("%s.__dict__[%r] = %s\n" % (variable, _variable_de(otro), _variable_de(otro)))
    lineas.append("exec(compile(%s, %r, \"exec\"), %s.__dict__)\n" % (_fuente_como_texto(copia), nombre.split(".")[-1] + ".py", variable))
    return "".join(lineas)


def _en_cabecera(texto: str) -> str:
    """El texto, listo para ir en la explicación del principio (que va entre tres comillas dobles)."""
    texto = texto.replace("\\", "\\\\")
    while '"""' in texto:
        texto = texto.replace('"""', '""\\"')
    if texto.endswith('"'):
        texto = texto[:-1] + '\\"'
    return texto


def programa_python(codigo: str, titulo: str = "", explicacion: str = "", en_espanol: str = "") -> str:
    """Un programa de Python que hace lo mismo que ``codigo`` (lo que sale de traducir) sin el transpilador.

    :param titulo: la primera línea de la explicación del programa.
    :param explicacion: lo que hace, para la cabecera.
    :param en_espanol: cómo se dijo en español (sale como comentario al final de la cabecera).
    :raises NoSePuedeExportar: si usa algo que solo funciona dentro del transpilador.
    """
    metodos, libres = _nombres_libres(codigo)
    recogida = _Recogida()
    usa_ayudas = bool(metodos) or bool({"print", "input"} & libres)
    for nombre in sorted(libres - {"print", "input", "_es"}):
        if nombre in recogida.ayudas.definiciones:
            recogida.definicion(nombre)
        elif not usa_ayudas or nombre not in ("__file__", "__name__"):
            pass  # una variable que el programa define de otra manera (o un error suyo, que Python dirá)
    if usa_ayudas:
        for nombre in sorted(metodos | {"__init__", "imprimir", "pedir_texto", "texto"}):
            recogida.metodo(nombre)

    cabecera = ['#!/usr/bin/env python3\n', '"""%s\n' % _en_cabecera(titulo or "Programa creado con el Transpilador")]
    if explicacion:
        cabecera.append("\n%s\n" % _en_cabecera(explicacion))
    cabecera.append("\nFunciona solo, con Python 3: no necesita el transpilador ni nada más.\n")
    if en_espanol:
        cabecera.append("\nEn español se dijo así:\n\n")
        cabecera.extend("    %s\n" % _en_cabecera(linea) for linea in en_espanol.splitlines())
    cabecera.append('"""\n\n')
    if not usa_ayudas:
        return "".join(cabecera) + codigo.rstrip() + "\n"

    ayudas = recogida.ayudas
    partes = list(cabecera)
    partes.append("# --- Ayudas para enseñar y pedir datos en español (no hace falta tocarlas) ---\n\n")
    importaciones = set()
    for modulo in (ayudas, recogida.tareas) if recogida.usa_tareas else (ayudas,):
        for nodo in modulo.importaciones:
            if isinstance(nodo, ast.ImportFrom) and nodo.level:
                continue
            importaciones.add(_texto(modulo, nodo).strip())
    if recogida.modulos:
        importaciones.update(("import sys", "import types"))
    partes.append("\n".join(sorted(importaciones, key=lambda t: (t.startswith("from"), t))) + "\n\n")
    # Lo de tareas.py que usan sus métodos (va antes: ayudas.py la hereda).
    for nodo in recogida.tareas.arbol.body:
        nombre = getattr(nodo, "name", None)
        if isinstance(nodo, (ast.Assign, ast.AnnAssign)):
            objetivos = nodo.targets if isinstance(nodo, ast.Assign) else [nodo.target]
            if any(isinstance(o, ast.Name) and o.id in recogida.definiciones_tareas for o in objetivos):
                partes.append(_texto(recogida.tareas, nodo) + "\n")
        elif nombre in recogida.definiciones_tareas:
            partes.append(_texto(recogida.tareas, nodo) + "\n\n")
    # Lo de ayudas.py que hace falta, en el orden en que está escrito (la clase, recortada, en su sitio).
    for nodo in ayudas.arbol.body:
        nombre = getattr(nodo, "name", None)
        if nombre == "Ayudas":
            partes.append(_clase_recortada(recogida) + "\n\n")
            continue
        if isinstance(nodo, (ast.Assign, ast.AnnAssign)):
            objetivos = nodo.targets if isinstance(nodo, ast.Assign) else [nodo.target]
            if any(isinstance(o, ast.Name) and o.id in recogida.definiciones_usadas for o in objetivos):
                partes.append(_texto(ayudas, nodo) + "\n")
            continue
        if nombre in recogida.definiciones_usadas:
            texto = _sin_relativas(ayudas, nodo, _texto(ayudas, nodo), _primera(nodo))
            partes.append(texto + "\n\n")
    copiados: List[str] = []
    for nombre in recogida.modulos:
        otros = [o for _, piezas in _relativas(_modulo(nombre), _modulo(nombre).arbol) for o, _, _ in piezas]
        partes.append(_modulo_copiado(nombre, sorted(set(otros))) + "\n")
        copiados.append(nombre)
    partes.append("_es = Ayudas()\nprint = _es.imprimir\ninput = _es.pedir_texto\n\n")
    partes.append("# --- El programa ---\n\n")
    partes.append(codigo.rstrip() + "\n")
    texto = "".join(partes)
    texto = re.sub(r"\n{4,}", "\n\n\n", texto)
    compile(texto, "<programa>", "exec")  # si algo no encaja, que se vea aquí y no al ejecutarlo
    return texto


def _clase_recortada(recogida: _Recogida) -> str:
    """La clase Ayudas solo con los métodos que se usan (y su explicación)."""
    ayudas = recogida.ayudas
    clase = recogida.clase
    assert isinstance(clase, ast.ClassDef)
    cabeza = re.sub(r"\(\s*Tareas\s*\)", "", ayudas.lineas[clase.lineno - 1])  # sus métodos van dentro
    trozos = [cabeza]
    cuerpo = clase.body
    if cuerpo and isinstance(cuerpo[0], ast.Expr) and isinstance(getattr(cuerpo[0], "value", None), ast.Constant):
        trozos.append(_texto(ayudas, cuerpo[0]) + "\n")
    base = recogida.tareas.definiciones.get("Tareas")
    for modulo, nodos in ((ayudas, cuerpo), (recogida.tareas, base.body if isinstance(base, ast.ClassDef) else [])):
        for nodo in nodos:
            nombre = getattr(nodo, "name", None)
            if isinstance(nodo, ast.Assign):
                nombres = [o.id for o in nodo.targets if isinstance(o, ast.Name)]
                if any(recogida.origen.get(n) is modulo and (n in recogida.metodos_usados or n in recogida.definiciones_usadas)
                       for n in nombres):
                    trozos.append(_texto(modulo, nodo) + "\n")
                continue
            if nombre in recogida.metodos_usados and recogida.origen.get(nombre) is modulo:
                trozos.append(_sin_relativas(modulo, nodo, _texto(modulo, nodo), _primera(nodo)) + "\n")
    return "".join(trozos).rstrip() + "\n"
