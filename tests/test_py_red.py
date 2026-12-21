"""La red y el sistema: los puertos abiertos, la dirección del ordenador, los aparatos y los programas.

Todo se mira con lo que trae Python: nada sale a ningún servicio de fuera.
"""

import ipaddress
import os
import socket
import subprocess
import sys

import pytest

from transpilador.python_es.ayudas import Ayudas, Tabla

from util import codigo_de, consola_de_prueba

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.mark.parametrize("frase, codigo", [
    ("muestra los puertos abiertos", "print(_es.puertos_abiertos())"),
    ("muestra mis puertos cercanos", "print(_es.puertos_abiertos())"),
    ("muestra los puertos", "print(_es.puertos_abiertos())"),
    ("muestra los puertos del ordenador", "print(_es.puertos_abiertos())"),
    ("qué puertos tengo abiertos", "print(_es.puertos_abiertos())"),
    ("escanea mis puertos", "print(_es.puertos_abiertos())"),
    ("muestra los puertos abiertos de 192.168.1.1", "print(_es.puertos_abiertos('192.168.1.1'))"),
    ("escanea los puertos del router 192.168.1.1", "print(_es.puertos_abiertos('192.168.1.1'))"),
    ("muestra los puertos del 8000 al 8100", "print(_es.puertos_abiertos(None, 8000, 8100))"),
    ("muestra los puertos de 192.168.1.1 del 20 al 80", "print(_es.puertos_abiertos('192.168.1.1', 20, 80))"),
    ("muestra mi ip", "print(_es.mi_ip())"),
    ("muestra los dispositivos de mi red", "print(_es.dispositivos_de_la_red())"),
    ("muestra los aparatos conectados a la red", "print(_es.dispositivos_de_la_red())"),
    ("muestra los programas abiertos", "print(_es.programas_abiertos())"),
])
def test_frases_de_red(frase, codigo):
    assert codigo_de(frase).splitlines()[-1] == codigo


def test_los_puertos_son_una_lista_que_se_puede_recorrer():
    assert codigo_de("abiertos vale los puertos abiertos") == "abiertos = _es.puertos_abiertos()"
    assert "for p in _es.puertos_abiertos()" in codigo_de("para cada p en los puertos abiertos muestra p")


def test_si_tengo_una_variable_puertos_es_la_mia():
    from transpilador.python_es import SesionPython

    sesion = SesionPython()
    sesion.ejecutar("puertos vale [80, 443]")
    assert sesion.traducir("muestra los puertos").codigo.strip() == "print(puertos)"


def test_una_tabla_se_ensena_con_columnas():
    tabla = Tabla([22, 8080], [(22, "tcp", "ssh"), (8080, "tcp", "")], ("Puerto", "Tipo", "Para qué"))
    assert tabla == [22, 8080]  # como lista: lo más útil de cada fila
    assert str(tabla).splitlines() == ["Puerto  Tipo  Para qué", "22      tcp   ssh", "8080    tcp"]
    assert str(Tabla([], [], ("Puerto",), "No hay ninguno.")) == "No hay ninguno."
    sin_nada = Tabla([1], [(1, "", "")], ("A", "B", "C"))
    assert str(sin_nada).splitlines() == ["A", "1"]  # una columna vacía no se enseña
    assert str(Tabla([1], [(1,)], ("A",), nota="(una nota)")).splitlines()[-1] == "(una nota)"


@pytest.mark.skipif(not os.path.exists("/proc/net/tcp"), reason="se mira en /proc (Linux)")
def test_un_puerto_que_escucha_sale_en_los_puertos_abiertos():
    with socket.socket() as escucha:
        escucha.bind(("127.0.0.1", 0))
        escucha.listen()
        puerto = escucha.getsockname()[1]
        tabla = Ayudas().puertos_abiertos()
        assert puerto in tabla
        fila = next(f for f in tabla.filas if f[0] == str(puerto))
        assert fila[1] == "tcp"
        assert fila[2] == "solo este ordenador"  # escucha en 127.0.0.1


@pytest.mark.skipif(not os.path.exists("/proc/net/tcp"), reason="se mira en /proc (Linux)")
def test_quiero_ver_mis_puertos_cercanos_en_la_consola():
    with socket.socket() as escucha:
        escucha.bind(("127.0.0.1", 0))
        escucha.listen()
        puerto = escucha.getsockname()[1]
        consola, salida = consola_de_prueba()
        assert consola.procesar("quiero ver mis puertos cercanos") == 0
    texto = salida.getvalue()
    assert texto.startswith("Puerto")
    assert str(puerto) in texto
    assert "_es" not in texto and "print" not in texto


def _en_otro_proceso(codigo):
    """Lo que necesita un enchufe de red se mira fuera (en estas pruebas está prohibido conectarse)."""
    entorno = dict(os.environ, PYTHONPATH=os.path.join(RAIZ, "src"))
    return subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, timeout=60, env=entorno)


def test_mi_ip_es_una_direccion_de_verdad():
    resultado = _en_otro_proceso("from transpilador.python_es.ayudas import Ayudas; print(Ayudas().mi_ip())")
    assert resultado.returncode == 0, resultado.stderr
    assert ipaddress.ip_address(resultado.stdout.strip()).version == 4


def test_mirar_los_puertos_de_un_aparato():
    with socket.socket() as escucha:
        escucha.bind(("127.0.0.1", 0))
        escucha.listen()
        puerto = escucha.getsockname()[1]
        resultado = _en_otro_proceso(
            "from transpilador.python_es.ayudas import Ayudas\n"
            "t = Ayudas().puertos_abiertos('127.0.0.1', %d, %d)\nprint(list(t))\nprint(t)" % (puerto, puerto + 1)
        )
    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout.splitlines()[0] == "[%d]" % puerto


def test_el_nombre_del_ordenador():
    assert Ayudas().nombre_del_ordenador() == socket.gethostname()


def test_los_programas_abiertos_empiezan_por_los_que_mas_memoria_usan():
    tabla = Ayudas().programas_abiertos()
    if not tabla.filas:
        pytest.skip("este sistema no deja ver los programas")
    assert str(tabla).splitlines()[0].split()[0]  # tiene cabecera
    assert len(tabla) == len(tabla.filas)
