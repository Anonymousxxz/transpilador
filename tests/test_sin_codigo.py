"""Lo que se enseña está en español: nunca el comando ni el código.

El transpilador no enseña a qué traduce lo que escribes (ni «➜ ls», ni
«rm -r», ni «-a = all»). Estas pruebas revisan todos los textos que puede ver
la persona: las descripciones de las órdenes, los avisos antes de hacer algo
peligroso, los mensajes de error y las pistas, y las frases de ejemplo de la
ayuda. Si una prueba falla, reescribe el texto en español llano: qué hace, no
cómo se escribe en la terminal.
"""

from __future__ import annotations

import ast
import os
import re
from typing import Iterator, List, Optional, Set, Tuple

import pytest

from transpilador.python_es.diccionario import cargar as cargar_diccionario
from transpilador.reglas import todas_las_reglas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGLAS_DIR = os.path.join(RAIZ, "src", "transpilador", "reglas")

#: Órdenes de la terminal: no pueden salir en lo que se enseña. «git» y
#: «python» se pueden nombrar (son el nombre de la herramienta y del lenguaje).
COMANDOS = set(
    """
    7z apt awk bash brew cal cat cd chgrp chmod chown clear cp curl cut date df diff dnf du echo
    env export file find free g++ gcc grep groups gunzip gzip head hostname id irb java javac kill
    less ln ls lscpu lsof man mkdir mv nano netstat nmcli node nohup nproc nslookup pacman passwd
    pgrep ping pip pip3 pkill ps pwd python3 realpath reboot rm rmdir rsync scp sed shutdown sleep sort
    source ss ssh stat sudo systemctl tail tar top touch tr traceroute uname uniq unrar unset unzip
    uptime venv wc wget which who whoami xdg-open zip stash commit push pull fetch merge rebase ip
    checkout switch restore revert reset blame clone
    """.split()
)

#: Palabras sueltas de español muy frecuentes: un texto con dos o más es una
#: frase que se enseña (y no un patrón, un comando o un nombre).
_PALABRAS_FRASE = set("el la los las de del que para en lo un una por con no se es y al tu te".split())

_PALABRA = re.compile(r"(?<![\w.\-/])[a-z0-9][\w+\-]*(?![\w])")
_SIMBOLOS = [
    (re.compile(r"(?:^|[\s(\[«\"'])--?[A-Za-z]"), "una opción de comando («-r», «--help»)"),
    (re.compile(r"(?:^|[\s(])[+\-]\d"), "un argumento con signo («-9», «+10»)"),
    (re.compile(r"[|`$<>]|&&|\*"), "un símbolo de la terminal («|», «>», «$», «*»...)"),
    (re.compile(r"(?<![.\w])\.\.(?![.\w])|(?<!\w)\./"), "una ruta de la terminal («..», «./»)"),
    (re.compile(r"\s=\s|\w=\w"), "una explicación tipo «x = y»"),
]
_RELLENOS = re.compile(r"%[-\d.]*[sdrif]|%%|\{\w*\}")


def problemas(texto: str) -> List[str]:
    """Qué hay de código en ``texto`` (lista vacía si está limpio)."""
    limpio = _RELLENOS.sub(" ", texto)
    encontrados = ["el comando «%s»" % p for p in _PALABRA.findall(limpio) if p in COMANDOS]
    encontrados += [nombre for patron, nombre in _SIMBOLOS if patron.search(limpio)]
    return encontrados


def test_el_detector_funciona():
    assert problemas("Borra una carpeta y todo lo que tiene dentro (rm -r, -r = recursivo)")
    assert problemas("Muestra los archivos (ls = list, listar)")
    assert problemas("Para ver lo que vale: echo $HOME")
    assert problemas("Sube a la carpeta de arriba (.. significa la de arriba)")
    assert problemas("Cierra a la fuerza (-9 = señal KILL)")
    assert not problemas("Borra una carpeta y todo lo que tiene dentro")
    assert not problemas("Vas a borrar {archivos} para siempre (no van a la papelera)")
    assert not problemas("Comprime en un archivo .zip o .tar.gz")
    assert not problemas("Guardar: Ctrl+O. Salir: Ctrl+X. Busca en el historial de git.")
    assert not problemas("Lo deja funcionando aunque cierres... y sigue")


# ---------------------------------------------------------------------------
# Textos escritos en el código de las reglas
# ---------------------------------------------------------------------------


def _es_docstring(nodo: ast.AST, padres: dict) -> bool:
    padre = padres.get(nodo)
    if not isinstance(padre, ast.Expr):
        return False
    abuelo = padres.get(padre)
    cuerpo = getattr(abuelo, "body", None)
    return isinstance(cuerpo, list) and bool(cuerpo) and cuerpo[0] is padre


def _excluido(nodo: ast.AST, padres: dict) -> bool:
    """Patrones, ejemplos, macros y expresiones regulares no se enseñan como texto."""
    hijo, padre = nodo, padres.get(nodo)
    while padre is not None:
        if isinstance(padre, ast.keyword) and padre.arg in ("patrones", "ejemplos", "comando", "id", "categoria"):
            return True
        if isinstance(padre, ast.Call):
            funcion = padre.func
            nombre = getattr(funcion, "attr", None) or getattr(funcion, "id", None)
            if nombre in ("definir_macros", "compile", "match", "search", "sub", "fullmatch", "split", "findall", "finditer"):
                return True
        hijo, padre = padre, padres.get(padre)
    return False


def _asignacion(nodo: ast.AST, padres: dict) -> Optional[str]:
    """Nombre de la constante del módulo en cuyo valor está ``nodo`` (o None)."""
    padre = padres.get(nodo)
    while padre is not None:
        if isinstance(padre, (ast.Assign, ast.AnnAssign)):
            objetivos = padre.targets if isinstance(padre, ast.Assign) else [padre.target]
            if len(objetivos) == 1 and isinstance(objetivos[0], ast.Name) and isinstance(padres.get(padre), ast.Module):
                return objetivos[0].id
            return None
        padre = padres.get(padre)
    return None


def _constantes_ocultas(arbol: ast.Module, padres: dict) -> Set[str]:
    """Constantes del módulo que solo se usan en patrones, comandos o ejemplos.

    Por ejemplo ``_EN = "(en|dentro de)"``, que se pega a los patrones, o una
    plantilla de comando larga guardada aparte. Nadie las ve como texto. Una
    constante que se usa al menos una vez en un mensaje sí se revisa.
    """
    usos: dict = {}
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Name) and isinstance(nodo.ctx, ast.Load):
            usos.setdefault(nodo.id, []).append(nodo)
    asignadas = {
        objetivo.id
        for nodo in arbol.body
        if isinstance(nodo, (ast.Assign, ast.AnnAssign))
        for objetivo in (nodo.targets if isinstance(nodo, ast.Assign) else [nodo.target])
        if isinstance(objetivo, ast.Name)
    }
    ocultas: Set[str] = set()
    cambia = True
    while cambia:  # una constante que solo se usa para construir otra oculta, también lo está
        cambia = False
        for nombre in asignadas - ocultas:
            lista = usos.get(nombre, [])
            if lista and all(_excluido(u, padres) or _asignacion(u, padres) in ocultas for u in lista):
                ocultas.add(nombre)
                cambia = True
    return ocultas


def _textos_de_reglas() -> Iterator[Tuple[str, int, str]]:
    for nombre in sorted(os.listdir(REGLAS_DIR)):
        if not nombre.endswith(".py"):
            continue
        ruta = os.path.join(REGLAS_DIR, nombre)
        with open(ruta, encoding="utf-8") as archivo:
            arbol = ast.parse(archivo.read(), ruta)
        padres = {hijo: padre for padre in ast.walk(arbol) for hijo in ast.iter_child_nodes(padre)}
        ocultas = _constantes_ocultas(arbol, padres)
        for nodo in ast.walk(arbol):
            if not (isinstance(nodo, ast.Constant) and isinstance(nodo.value, str)):
                continue
            if _es_docstring(nodo, padres) or _excluido(nodo, padres) or _asignacion(nodo, padres) in ocultas:
                continue
            texto = nodo.value
            if re.search(r"\(\?|\\[bswd]|\[\^", texto):
                continue  # una expresión regular
            palabras = re.findall(r"[a-záéíóúñü]+", texto.lower())
            if sum(p in _PALABRAS_FRASE for p in palabras) < 2:
                continue  # no es una frase que se enseñe
            yield nombre, nodo.lineno, texto


TEXTOS = list(_textos_de_reglas())


def test_se_revisan_muchos_textos():
    assert len(TEXTOS) > 300


@pytest.mark.parametrize("archivo, linea, texto", TEXTOS, ids=["%s:%d" % (a, l) for a, l, _ in TEXTOS])
def test_los_mensajes_no_ensenan_codigo(archivo, linea, texto):
    assert not problemas(texto), "%s:%d enseña código (%s): %r" % (archivo, linea, ", ".join(problemas(texto)), texto)


# ---------------------------------------------------------------------------
# Lo que enseña la ayuda: descripciones, avisos y frases de ejemplo
# ---------------------------------------------------------------------------

REGLAS = [r for r in todas_las_reglas() if r.en_ayuda]


@pytest.mark.parametrize("regla", REGLAS, ids=[r.id for r in REGLAS])
def test_las_descripciones_y_avisos_no_ensenan_codigo(regla):
    for texto in (regla.descripcion, regla.aviso if isinstance(regla.aviso, str) else ""):
        assert not problemas(texto), "%s: %r (%s)" % (regla.id, texto, ", ".join(problemas(texto)))


_SIMBOLOS_FRASE = re.compile(r"(?:^|\s)--?[A-Za-z]|[|`$<>]|&&|\*")


@pytest.mark.parametrize("regla", REGLAS, ids=[r.id for r in REGLAS])
def test_las_frases_de_ejemplo_son_espanol(regla):
    for frase, _ in regla.ejemplos:
        assert not _SIMBOLOS_FRASE.search(frase), "%s: la frase de ejemplo %r tiene código" % (regla.id, frase)


def test_la_orden_para_escribir_bash_tal_cual_no_sale_en_la_ayuda():
    ocultas = {r.id for r in todas_las_reglas() if not r.en_ayuda}
    assert "ejecutar.comando" in ocultas


# ---------------------------------------------------------------------------
# Python en español
# ---------------------------------------------------------------------------

_PYTHON = re.compile(
    r"\b(print|def|lambda|import|elif|True|False|None|range|len|input|append|self|__\w+__)\b|==|!=|\+=|->|`|_es\."
)
ENTRADAS = [e for e in cargar_diccionario().entradas if e.descripcion]


def _textos_python() -> Iterator[Tuple[str, str]]:
    for entrada in ENTRADAS:
        yield entrada.python, entrada.descripcion
        if getattr(entrada, "nota", ""):
            yield entrada.python, entrada.nota
        for frase, _ in entrada.ejemplos:
            yield entrada.python, frase


TEXTOS_PY = list(_textos_python())


@pytest.mark.parametrize("python, texto", TEXTOS_PY, ids=["%s: %s" % (p, t[:40]) for p, t in TEXTOS_PY])
def test_python_en_espanol_no_ensena_codigo(python, texto):
    encontrado = _PYTHON.search(texto)
    assert not encontrado, "%s: %r enseña código (%s)" % (python, texto, encontrado.group(0) if encontrado else "")


def test_palabras_de_comando_conocidas():
    """La lista de comandos prohibidos cubre los que usan los ejemplos."""
    usados: Set[str] = set()
    for regla in todas_las_reglas():
        for _, comando in regla.ejemplos:
            for trozo in re.split(r"&&|\|\||\||;", comando or ""):
                palabras = [p for p in trozo.split() if not re.match(r"^\w+=", p) and p not in ("sudo", "nohup", "(", "!")]
                if palabras and re.match(r"^[a-z][\w+\-]*$", palabras[0]):
                    usados.add(palabras[0])
    permitidos = {"git", "if", "then", "else", "fi", "for", "do", "done", "transpilador", "gimp", "python"}
    faltan = sorted(usados - COMANDOS - permitidos)
    assert not faltan, "Añade a COMANDOS: %s" % faltan
