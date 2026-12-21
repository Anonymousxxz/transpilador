"""Los diccionarios de docs/ están al día con lo que de verdad se entiende.

Las reglas y las recetas de docs/DICCIONARIO.md se hacen aquí de verdad, cada
una en una carpeta vacía: tiene que salir justo lo que el diccionario dice y
quedar justo lo que dice.
"""

import importlib.util
import io
import os
import re
import signal

import pytest

from transpilador.consola import Consola
from transpilador.python_es import SesionPython

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _generador():
    ruta = os.path.join(RAIZ, "scripts", "generar_diccionarios.py")
    especificacion = importlib.util.spec_from_file_location("generar_diccionarios", ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


GENERADOR = _generador()


def test_el_diccionario_de_docs_esta_al_dia(capsys):
    assert GENERADOR.main(["--comprobar"]) == 0, capsys.readouterr().out


def test_los_diccionarios_de_docs():
    assert list(GENERADOR.ARCHIVOS) == ["DICCIONARIO.md", "DICCIONARIO_PYTHON.md", "HERRAMIENTAS.md"]
    # LENGUAJE.md no se genera: es la explicación del español telegráfico, escrita a mano
    assert sorted(os.listdir(os.path.join(RAIZ, "docs"))) == [
        "DICCIONARIO.md", "DICCIONARIO_PYTHON.md", "HERRAMIENTAS.md", "LENGUAJE.md"]


def test_lo_que_puedes_pedir_se_entiende():
    """Cada ejemplo de docs/HERRAMIENTAS.md da una herramienta (o un programa) de verdad."""
    from transpilador.fabrica import _SUSTITUIDAS, Propuesta, proponer
    from transpilador.fabrica.acciones import ACCIONES
    from transpilador.mente.catalogo import PLANTILLAS

    pedidos = [e for a in ACCIONES if a.reglas for e in a.ejemplos]
    pedidos += [ejemplo for _, ejemplo in GENERADOR.CUANDO] + list(GENERADOR.DESCRITOS)
    pedidos += [p.titulo[:1].lower() + p.titulo[1:] for p in PLANTILLAS if p.clave not in _SUSTITUIDAS]
    assert len(pedidos) > 80
    for pedido in pedidos:
        assert isinstance(proponer(pedido), Propuesta), pedido
    with open(os.path.join(RAIZ, "docs", "HERRAMIENTAS.md"), encoding="utf-8") as archivo:
        texto = archivo.read()
    assert "«organiza mis descargas por tipo»" in texto and "| «calculadora» |" in texto


def test_el_diccionario_de_uso_no_ensena_python():
    """El de uso es solo español: el Python está en el otro, para quien tenga curiosidad."""
    with open(os.path.join(RAIZ, "docs", "DICCIONARIO.md"), encoding="utf-8") as archivo:
        texto = archivo.read()
    for codigo in (r"\bprint\(", r"\bos\.[a-z]", r"\bimport [a-z]", r"\bdef \w+\(", r"\b_es\.", r"\brange\("):
        assert not re.search(codigo, texto), codigo


def _arbol(carpeta) -> list:
    """Todo lo que hay dentro de ``carpeta``: las carpetas, con «/» al final."""
    cosas = []
    for raiz, carpetas, archivos in os.walk(carpeta):
        relativa = os.path.relpath(raiz, carpeta)
        for nombre in carpetas:
            cosas.append(os.path.normpath(os.path.join(relativa, nombre)).replace(os.sep, "/") + "/")
        for nombre in archivos:
            cosas.append(os.path.normpath(os.path.join(relativa, nombre)).replace(os.sep, "/"))
    return sorted(cosas)


def _como_en_la_terminal(respuestas, salida):
    """Contesta lo que se pregunta y lo deja escrito detrás de la pregunta, como se ve en la terminal."""
    pendientes = list(respuestas)

    def entrada(pregunta: str = "") -> str:
        if not pendientes:
            raise EOFError
        respuesta = pendientes.pop(0)
        salida.write(pregunta + respuesta + "\n")
        return respuesta

    return entrada


@pytest.fixture
def sin_colgarse():
    """Si un bucle no para porque algo se ha roto, la prueba falla en vez de quedarse colgada."""
    if not hasattr(signal, "SIGALRM"):  # Windows
        yield
        return

    def cortar(*_):
        raise TimeoutError("el ejemplo no ha terminado en 20 segundos")

    anterior = signal.signal(signal.SIGALRM, cortar)
    signal.alarm(20)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, anterior)


EJEMPLOS = [ejemplo for regla in GENERADOR.REGLAS for ejemplo in regla.ejemplos]


def test_hay_reglas_y_recetas():
    assert len(GENERADOR.REGLAS) >= 8 and len(EJEMPLOS) >= 30
    assert len(GENERADOR.RECETAS) >= 5


@pytest.mark.parametrize("ejemplo", EJEMPLOS, ids=[e.frase for e in EJEMPLOS])
def test_las_reglas_hacen_lo_que_dice_el_diccionario(ejemplo, tmp_path, monkeypatch, sin_colgarse):
    monkeypatch.chdir(tmp_path)
    salida = io.StringIO()
    consola = Consola(entrada=_como_en_la_terminal(ejemplo.respuestas, salida), salida=salida, color=False)
    for orden in ejemplo.frase.splitlines():
        consola.procesar(orden)
    assert salida.getvalue() == (ejemplo.ensena + "\n" if ejemplo.ensena else "")
    assert _arbol(tmp_path) == sorted(ejemplo.quedan)


@pytest.mark.parametrize("receta", GENERADOR.RECETAS, ids=[r.titulo for r in GENERADOR.RECETAS])
def test_las_recetas_hacen_lo_que_dice_el_diccionario(receta, tmp_path, monkeypatch, sin_colgarse):
    monkeypatch.chdir(tmp_path)
    for nombre in receta.hay:
        (tmp_path / nombre).touch()
    salida = io.StringIO()
    sesion = SesionPython(
        escribir=lambda linea: salida.write(linea + "\n"),
        leer=_como_en_la_terminal(receta.respuestas, salida),
        salida=salida.write,
    )
    sesion.ejecutar(receta.programa)
    assert salida.getvalue() == receta.ensena + "\n"
    assert _arbol(tmp_path) == sorted(receta.quedan)
