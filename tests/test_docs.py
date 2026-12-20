"""El diccionario de docs/ está al día con lo que de verdad se entiende."""

import importlib.util
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _generador():
    ruta = os.path.join(RAIZ, "scripts", "generar_diccionarios.py")
    especificacion = importlib.util.spec_from_file_location("generar_diccionarios", ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def test_el_diccionario_de_docs_esta_al_dia(capsys):
    assert _generador().main(["--comprobar"]) == 0, capsys.readouterr().out


def test_solo_hay_un_diccionario():
    assert list(_generador().ARCHIVOS) == ["DICCIONARIO_PYTHON.md"]
    assert sorted(os.listdir(os.path.join(RAIZ, "docs"))) == ["DICCIONARIO_PYTHON.md"]
