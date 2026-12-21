"""El README dice la verdad: sus pedidos dan esas herramientas y su sesión de ejemplo es justo lo que sale."""

import io
import os
import re

from transpilador.cli import crear_parser
from transpilador.fabrica import EJEMPLOS, Propuesta, proponer
from transpilador.fabrica.consola import Fabrica

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _leer(*ruta: str) -> str:
    with open(os.path.join(RAIZ, *ruta), encoding="utf-8") as archivo:
        return archivo.read()


def _readme() -> str:
    return _leer("README.md")


def _filas(marca: str):
    """Las celdas entre comillas invertidas de cada fila de la tabla ``marca``."""
    bloque = _readme().split("<!-- %s" % marca)[1].split("<!-- /%s -->" % marca)[0]
    return [re.findall(r"`([^`]*)`", linea) for linea in bloque.splitlines() if linea.startswith("| `")]


def test_cada_pedido_da_su_herramienta():
    filas = _filas("herramientas")
    assert len(filas) >= 15
    for pedido, archivo in filas:
        propuesta = proponer(pedido)
        assert isinstance(propuesta, Propuesta), pedido
        assert propuesta.archivo == archivo, pedido


def test_la_sesion_del_principio_es_lo_que_sale(tmp_path, monkeypatch):
    """Lo que se pide y se contesta en la sesión de arriba da exactamente lo que se ve."""
    monkeypatch.chdir(tmp_path)
    sesion = _readme().split("```text\n")[1].split("```")[0].splitlines()
    assert sesion[0].startswith("herramienta> ")
    respuestas = [linea.rsplit(") ", 1)[1] for linea in sesion if linea.startswith("¿")]
    salida = io.StringIO()

    def contestar(pregunta: str) -> str:
        respuesta = respuestas.pop(0)
        salida.write(pregunta + respuesta + "\n")
        return respuesta

    fabrica = Fabrica(carpeta="herramientas", entrada=contestar, salida=salida, color=False, terminal=False)
    salida.write(sesion[0] + "\n")
    assert fabrica.crear(sesion[0][len("herramienta> "):]) == 0
    assert salida.getvalue().splitlines() == sesion
    assert os.listdir(str(tmp_path / "herramientas")) == ["organizar_descargas.py"]


def test_las_opciones_que_nombra_existen():
    """Las de la fábrica (``--carpeta``...) y las de las herramientas (``--auto``, ``--simulacro``...)."""
    de_la_fabrica = crear_parser().format_help()
    de_las_herramientas = _leer("src", "transpilador", "fabrica", "base.py")
    del_instalador = _leer("instalar.sh")
    opciones = set(re.findall(r"(?<![\w-])--[a-z][a-z-]*", _readme()))
    assert {"--sin-prueba", "--carpeta", "--auto", "--una-vez", "--simulacro", "--si", "--ayuda"} <= opciones
    for opcion in opciones:
        assert opcion in de_la_fabrica or '"%s"' % opcion in de_las_herramientas or opcion in del_instalador, opcion


def test_los_enlaces_llevan_a_algo():
    for enlace in re.findall(r"\]\(([^)#]+)\)", _readme()):
        if "://" not in enlace:
            assert os.path.exists(os.path.join(RAIZ, enlace)), enlace


def test_los_ejemplos_de_la_ayuda_se_entienden():
    for ejemplo in EJEMPLOS:
        assert isinstance(proponer(ejemplo), Propuesta), ejemplo


def test_no_habla_de_bash():
    texto = _readme().lower()
    assert "python_" not in texto and "bash_" not in texto and "diccionario_terminal" not in texto
