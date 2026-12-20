"""Programas repartidos en varios archivos: «usa el archivo utilidades.es».

Un programa en español puede usar lo que hay en otro (sus funciones, sus
clases y sus variables). Aquí se escriben archivos de verdad en una carpeta
de usar y tirar y se ejecutan.
"""

import os
import sys

import pytest

from transpilador.python_es import SesionPython, ejecutar_archivo, modulos_es

from util import consola_de_prueba, ejecutar

UTILIDADES = """función doble con n:
    devuelve n por 2

función partir con a y b:
    devuelve a entre b

IVA vale 21
"""

PERROS = """clase Perro con nombre:
    método ladrar:
        muestra guau
    método presentarse:
        muestra "soy {mi nombre}"
"""


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    """Una carpeta vacía en la que estamos; devuelve cómo escribir archivos en ella."""
    monkeypatch.chdir(tmp_path)

    def escribir(nombre, texto):
        ruta = tmp_path / nombre
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")
        return str(ruta)

    escribir.ruta = tmp_path
    yield escribir
    modulos_es.olvidar()


def codigo(frase):
    return SesionPython().traducir(frase).codigo.strip()


# ---------------------------------------------------------------------------
# Usar lo de otro archivo
# ---------------------------------------------------------------------------


def test_usar_las_funciones_de_otro_archivo(carpeta):
    carpeta("utilidades.es", UTILIDADES)
    assert ejecutar("usa el archivo utilidades.es\nmuestra doble de 21") == "42\n"


@pytest.mark.parametrize(
    "frase",
    [
        "usa el archivo utilidades.es",
        "usa utilidades.es",
        "usa utilidades",
        "importa utilidades",
        "carga utilidades.es",
        "incluye el archivo utilidades.es",
        "necesito el programa utilidades.es",
        "trae las funciones de utilidades",
        "usa todo lo de utilidades.es",
        "importa todo de utilidades",
        "de utilidades importa todo",
        'usa el archivo "utilidades.es"',
        "usa el archivo utilidades.es, por favor",
        "uso el archivo utilidades.es",
        "voy a usar el archivo utilidades.es",
        "primero cargo utilidades.es",
        "de utilidades importa doble",
        "importa doble de utilidades.es",
        "importa doble y partir de utilidades",
        "importa Doble de utilidades",
        "from utilidades import doble",
        "from utilidades import *",
    ],
)
def test_muchas_formas_de_decirlo(carpeta, frase):
    carpeta("utilidades.es", UTILIDADES)
    assert ejecutar(frase + "\nmuestra doble de 4") == "8\n"


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("usa el archivo utilidades.es", "from utilidades import *"),
        ("usa utilidades", "import utilidades\nfrom utilidades import *"),
        ("usa utilidades como u", "import utilidades as u"),
        ("usa el archivo utilidades.es como u", "import utilidades as u"),
        ("importa doble de utilidades", "from utilidades import doble"),
        ("usa matemáticas y utilidades", "import math, utilidades\nfrom utilidades import *"),
    ],
)
def test_a_que_se_traduce(carpeta, frase, esperado):
    carpeta("utilidades.es", UTILIDADES)
    assert codigo(frase) == esperado


def test_sin_archivo_es_un_modulo_normal(carpeta):
    assert codigo("importa utilidades") == "import utilidades"


def test_con_su_nombre_delante_tambien(carpeta):
    carpeta("utilidades.es", UTILIDADES)
    assert ejecutar("usa utilidades\nmuestra utilidades.doble(5)") == "10\n"
    assert ejecutar("usa utilidades como u\nmuestra u.doble(6)") == "12\n"
    assert ejecutar("import utilidades as u\nmuestra u.doble(7)") == "14\n"


def test_las_variables_tambien_vienen(carpeta):
    carpeta("utilidades.es", UTILIDADES)
    assert ejecutar("usa el archivo utilidades.es\nmuestra IVA más 1\nmuestra iva") == "22\n21\n"


def test_las_clases_se_entienden_como_si_estuvieran_aqui(carpeta):
    carpeta("perros.es", PERROS)
    programa = (
        "usa el archivo perros.es\n"
        'rex vale un Perro llamado "Rex"\n'
        "rex ladra\n"
        "haz que rex se presente\n"
        "muestra el nombre de rex\n"
    )
    assert ejecutar(programa) == "guau\nsoy Rex\nRex\n"


@pytest.mark.parametrize(
    "importar",
    ["de perros importa Perro", "importa Perro de perros.es", "from perros import Perro", "usa perros"],
)
def test_las_clases_tambien_si_se_trae_solo_una(carpeta, importar):
    carpeta("perros.es", PERROS)
    assert ejecutar(importar + "\nrex vale nuevo Perro con Rex\nrex ladra") == "guau\n"


def test_lo_que_muestra_el_otro_sale_por_el_mismo_sitio(carpeta):
    carpeta("saludos.es", "muestra hola desde saludos\nfunción saludar: muestra buenas\n")
    assert ejecutar("muestra antes\nusa saludos\nsaludar\nmuestra después") == (
        "antes\nhola desde saludos\nbuenas\ndespués\n"
    )


def test_lo_que_pide_el_otro_se_lee_del_mismo_sitio(carpeta):
    carpeta("preguntas.es", "pide nombre\nfunción saludar: muestra 'hola ' más nombre\n")
    assert ejecutar("usa preguntas\nsaludar", respuestas=["Ana"]) == "hola Ana\n"


def test_se_carga_una_sola_vez(carpeta):
    carpeta("saludos.es", "muestra cargando\nfunción saludar: muestra buenas\n")
    assert ejecutar("usa saludos\nusa el archivo saludos.es\nimporta saludar de saludos\nsaludar") == (
        "cargando\nbuenas\n"
    )


def test_el_otro_no_es_el_programa_principal(carpeta):
    carpeta(
        "utilidades.es",
        UTILIDADES + "\nsi es el programa principal:\n    muestra probando utilidades\n",
    )
    assert ejecutar("usa utilidades\nmuestra doble de 2") == "4\n"
    assert ejecutar(UTILIDADES + "\nsi es el programa principal:\n    muestra probando utilidades\n") == (
        "probando utilidades\n"
    )


def test_tildes_mayusculas_y_espacios_en_el_nombre_del_archivo(carpeta):
    carpeta("Cálculos.es", "función triple con n: devuelve n por 3\n")
    carpeta("mis funciones.es", "función cuadruple con n: devuelve n por 4\n")
    carpeta("otras-cosas.es", "función mitad con n: devuelve n entre 2\n")
    assert ejecutar("usa calculos\nmuestra triple de 2") == "6\n"
    assert ejecutar("usa el archivo cálculos.es\nmuestra triple de 3") == "9\n"
    assert ejecutar("usa el archivo mis funciones.es\nmuestra cuadruple de 2") == "8\n"
    assert ejecutar("usa el archivo otras-cosas.es\nmuestra mitad de 8") == "4\n"


def test_dos_archivos_a_la_vez(carpeta):
    carpeta("utilidades.es", UTILIDADES)
    carpeta("perros.es", PERROS)
    programa = "usa utilidades y perros\nrex vale nuevo Perro con Rex\nrex ladra\nmuestra doble de 3"
    assert ejecutar(programa) == "guau\n6\n"
    programa = "usa el archivo utilidades.es y el archivo perros.es\nmuestra doble de 3"
    assert ejecutar(programa) == "6\n"


# ---------------------------------------------------------------------------
# Unos archivos usan a otros
# ---------------------------------------------------------------------------


def test_un_archivo_que_usa_a_otro(carpeta):
    carpeta("utilidades.es", UTILIDADES)
    carpeta("cuentas.es", "usa el archivo utilidades.es\nfunción cuadruple con n: devuelve doble de (doble de n)\n")
    assert ejecutar("usa el archivo cuentas.es\nmuestra cuadruple de 3\nmuestra doble de 1") == "12\n2\n"


def test_dos_archivos_que_se_usan_el_uno_al_otro(carpeta):
    carpeta("ping.es", "usa pong\nfunción ping: muestra 'ping'\n")
    carpeta("pong.es", "usa ping\nfunción pong: muestra 'pong'\n")
    assert ejecutar("usa ping\nping\npong") == "ping\npong\n"


def test_archivos_en_una_carpeta_de_dentro(carpeta):
    carpeta("herramientas/formas.es", "función linea con n: muestra '-' por n\n")
    assert ejecutar("usa el archivo herramientas/formas.es\nlinea de 3") == "---\n"
    assert ejecutar("usa herramientas.formas\nlinea de 4") == "----\n"
    assert ejecutar("de herramientas.formas importa linea\nlinea de 2") == "--\n"
    assert codigo("usa el archivo herramientas/formas.es") == "from herramientas.formas import *"


def test_desde_una_carpeta_de_dentro_se_ve_lo_de_al_lado_y_lo_de_fuera(carpeta):
    carpeta("utilidades.es", UTILIDADES)
    carpeta("herramientas/formas.es", "función linea con n: muestra '-' por n\n")
    carpeta(
        "herramientas/dibujos.es",
        "usa el archivo formas.es\nusa el archivo ../utilidades.es\n"
        "función subrayado con n:\n    linea de (doble de n)\n",
    )
    assert ejecutar("usa el archivo herramientas/dibujos.es\nsubrayado de 2") == "----\n"


def test_una_carpeta_sin_programas_no_es_un_modulo(carpeta):
    (carpeta.ruta / "fotos").mkdir()
    assert "No encuentro el módulo «fotos»" in ejecutar("importa fotos")


# ---------------------------------------------------------------------------
# Cuando algo va mal
# ---------------------------------------------------------------------------


def test_si_el_archivo_no_esta_se_dice(carpeta):
    salida = ejecutar("usa el archivo nada.es")
    assert salida == "Error: No encuentro el módulo «nada»: ni está instalado ni hay un programa «nada.es» aquí.\n"
    salida = ejecutar("importa doble de utilidades")
    assert "No encuentro el módulo «utilidades»" in salida


def test_si_no_tiene_lo_que_se_pide_se_dice(carpeta):
    carpeta("utilidades.es", UTILIDADES)
    assert ejecutar("importa triple de utilidades") == "Error: En «utilidades» no hay nada que se llame «triple».\n"


def test_si_el_otro_tiene_una_frase_que_no_se_entiende_se_dice_cual(carpeta):
    carpeta("roto.es", "muestra hola\nesto no hay quien lo entienda jeje\n")
    salida = ejecutar("muestra antes\nusa el archivo roto.es\nmuestra después")
    assert "«roto.es» tiene un fallo en la línea 2 («esto no hay quien lo entienda jeje»)" in salida
    assert "antes" not in salida  # se ve al leer el programa, antes de empezar


def test_si_el_otro_falla_al_cargarlo_se_dice_donde(carpeta):
    carpeta("roto.es", "muestra cargando\nmuestra 1 entre 0\n")
    salida = ejecutar("muestra antes\nusa el archivo roto.es\nmuestra después")
    assert salida.startswith("antes\ncargando\nError en la línea 2: No he podido cargar «roto.es». ")
    assert "Error en la línea 2: No se puede dividir entre cero. («muestra 1 entre 0»)" in salida
    assert "después" not in salida


def test_si_falla_una_funcion_del_otro_se_dice_en_que_archivo_y_linea(carpeta):
    carpeta("utilidades.es", UTILIDADES)
    salida = ejecutar("usa utilidades\nmuestra hola\nmuestra partir de 1 y 0")
    assert salida == (
        "hola\n"
        "Error en la línea 5 de «utilidades.es»: No se puede dividir entre cero.\n"
        "  » devuelve a entre b\n"
        "  (se llegó ahí desde la línea 3: «muestra partir de 1 y 0»)\n"
    )


def test_un_archivo_que_se_llama_como_un_modulo_de_python(carpeta):
    carpeta("random.es", "función doble con n: devuelve n por 2\n")
    salida = ejecutar("usa el archivo random.es")
    assert "«random.es» se llama igual que el módulo «random» de Python" in salida
    assert "mi_random.es" in salida
    # A secas sigue siendo el de Python.
    assert codigo("usa random") == "import random"


def test_dentro_de_una_funcion_no_se_puede(carpeta):
    carpeta("utilidades.es", UTILIDADES)
    salida = ejecutar("función f:\n    usa el archivo utilidades.es\n")
    assert "fuera de las funciones" in salida


def test_los_errores_no_ensenan_codigo(carpeta):
    carpeta("utilidades.es", UTILIDADES)
    carpeta("roto.es", "muestra 1 entre 0\n")
    for programa in (
        "usa el archivo nada.es",
        "usa el archivo roto.es",
        "importa triple de utilidades",
        "usa utilidades\nmuestra partir de 1 y 0",
    ):
        salida = ejecutar(programa)
        for trozo in ("import ", "Traceback", "print(", "def ", "<español"):
            assert trozo not in salida, salida


# ---------------------------------------------------------------------------
# Programas enteros y la consola
# ---------------------------------------------------------------------------


def test_un_programa_encuentra_lo_que_tiene_al_lado_aunque_estemos_en_otra_carpeta(carpeta, capsys):
    carpeta("proyecto/utilidades.es", UTILIDADES)
    principal = carpeta("proyecto/principal.es", "usa el archivo utilidades.es\nmuestra doble de 8\n")
    assert ejecutar_archivo(principal) == 0
    assert capsys.readouterr().out == "16\n"
    assert "utilidades" not in sys.modules  # al acabar no queda nada cargado
    assert not modulos_es._cargados


def test_cada_programa_usa_los_archivos_que_tiene_al_lado(carpeta, capsys):
    carpeta("utilidades.es", "función quien: muestra 'el de fuera'\n")
    carpeta("juego/utilidades.es", "función quien: muestra 'el del juego'\n")
    carpeta("juego/juego.es", "usa utilidades\nquien\n")
    principal = carpeta("principal.es", "usa utilidades\nquien\nejecuta juego/juego.es\nquien\n")
    assert ejecutar_archivo(principal) == 0
    assert capsys.readouterr().out == "el de fuera\nel del juego\nel de fuera\n"


def test_si_se_cambia_el_archivo_se_vuelve_a_cargar(carpeta):
    ruta = carpeta("utilidades.es", "función doble con n: devuelve n por 2\n")
    trozos = []
    sesion = SesionPython(escribir=lambda linea: trozos.append(linea + "\n"), salida=trozos.append)
    assert sesion.ejecutar("usa utilidades\nmuestra doble de 4")
    carpeta("utilidades.es", "función doble con n: devuelve n por 20\nfunción triple con n: devuelve n por 3\n")
    os.utime(ruta, (1, 1))  # que se note el cambio aunque el reloj no haya avanzado
    assert sesion.ejecutar("usa utilidades\nmuestra doble de 4\nmuestra triple de 2")
    assert "".join(trozos) == "8\n80\n6\n"


def test_en_la_consola(carpeta):
    carpeta("utilidades.es", UTILIDADES)
    consola, salida = consola_de_prueba()
    assert consola.procesar("usa el archivo utilidades.es") == 0
    assert consola.procesar("muestra doble de 4") == 0
    assert consola.procesar("muestra IVA") == 0
    assert salida.getvalue() == "8\n21\n"


def test_en_la_consola_al_cambiar_de_carpeta_se_usa_el_de_la_nueva(carpeta):
    carpeta("uno/utilidades.es", "función quien: muestra 'uno'\n")
    carpeta("dos/utilidades.es", "función quien: muestra 'dos'\n")
    trozos = []
    sesion = SesionPython(escribir=lambda linea: trozos.append(linea + "\n"), salida=trozos.append)
    os.chdir("uno")
    assert sesion.ejecutar("usa utilidades\nquien")
    os.chdir("../dos")
    assert sesion.ejecutar("usa utilidades\nquien")
    assert "".join(trozos) == "uno\ndos\n"


# ---------------------------------------------------------------------------
# De paso: lo que viene de los módulos de Python también se entiende
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "programa, esperado",
    [
        ("de matemáticas importa sqrt\nmuestra sqrt de 16", "4\n"),
        ("from math import sqrt\nmuestra sqrt de 25", "5\n"),
        ("usa todo lo de matemáticas\nmuestra floor de 2.7", "2\n"),
        ("de matemáticas importa todo\nmuestra factorial de 5", "120\n"),
        ("importa todas las funciones de matemáticas\nmuestra factorial de 4", "24\n"),
    ],
)
def test_lo_que_se_trae_de_un_modulo_de_python_se_puede_usar_en_espanol(programa, esperado):
    assert ejecutar(programa) == esperado


def test_lo_que_se_escribe_todo_en_mayusculas_se_queda_asi():
    """«IVA vale 21»: luego «muestra IVA» enseña 21 (antes salía la palabra «IVA»)."""
    assert ejecutar("IVA vale 21\nmuestra IVA\nmuestra iva más 1") == "21\n22\n"
    assert ejecutar("ANCHO MAXIMO vale 80\nmuestra ANCHO MAXIMO\nmuestra ancho máximo") == "80\n80\n"
    assert codigo("IVA vale 21") == "IVA = 21"
    assert codigo("Total vale 5") == "total = 5"  # una mayúscula al empezar la frase no cuenta
