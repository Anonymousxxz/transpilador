"""La consola: todo lo que se escribe es programar en español."""

import os
import re

import pytest

from transpilador.consola import ORDENES_TERMINAL, Consola, SalirConsola, quitar_parentesis

from util import consola_de_prueba


def test_una_frase_se_ejecuta_y_solo_se_ve_el_resultado():
    consola, salida = consola_de_prueba()
    assert consola.procesar("muestra hola") == 0
    assert salida.getvalue() == "hola\n"  # el resultado, nunca el código


def test_las_variables_se_recuerdan_de_una_linea_a_otra():
    consola, salida = consola_de_prueba()
    assert consola.procesar("x vale 5") == 0
    assert consola.procesar("muestra x más 1") == 0
    assert salida.getvalue() == "6\n"


def test_una_cuenta_suelta_ensena_el_resultado():
    consola, salida = consola_de_prueba()
    assert consola.procesar("2 más 3 por 4") == 0
    assert salida.getvalue() == "14\n"


def test_varias_ordenes_en_una_linea():
    consola, salida = consola_de_prueba()
    assert consola.procesar("a vale 2, b vale 3, muestra a por b") == 0
    assert salida.getvalue() == "6\n"


def test_python_directo_tambien_vale():
    consola, salida = consola_de_prueba()
    consola.procesar("print(40 + 2)")
    assert salida.getvalue() == "42\n"


def test_el_prefijo_antiguo_se_sigue_aceptando():
    consola, salida = consola_de_prueba()
    assert consola.procesar("python_x vale 5") == 0
    assert consola.procesar("python_(muestra x más 1)") == 0
    assert consola.procesar("python_(muestra (1 más 2) por 3)") == 0  # estos paréntesis sí cuentan
    assert salida.getvalue() == "6\n9\n"
    assert consola.procesar("python_") == 0
    assert "Ya no hace falta" in salida.getvalue()


def test_un_bloque_pide_las_lineas_de_dentro():
    consola, salida = consola_de_prueba(["    muestra i", ""])
    assert consola.procesar("para cada i en rango 1 a 3:") == 0
    assert salida.getvalue().split() == ["1", "2", "3"]


def test_un_bloque_se_cierra_con_fin():
    consola, salida = consola_de_prueba(["muestra hola", "fin", "muestra no"])
    assert consola.procesar("repite 2 veces:") == 0
    assert salida.getvalue() == "hola\nhola\n"


def test_los_errores_se_explican_en_espanol():
    consola, salida = consola_de_prueba()
    assert consola.procesar("muestra 1 entre 0") == 1
    assert "dividir entre cero" in salida.getvalue()
    assert "ZeroDivisionError" not in salida.getvalue()
    assert "Traceback" not in salida.getvalue()


def test_no_entendido_da_una_pista():
    consola, salida = consola_de_prueba()
    assert consola.procesar("xyzzy plugh") == 1
    texto = salida.getvalue()
    assert "No entiendo" in texto
    assert "ayuda" in texto


@pytest.mark.parametrize("frase", ["modo experto", "modo aprendiz", "traduce muestra hola", "explica muestra hola"])
def test_no_hay_ordenes_para_ver_el_codigo(frase):
    consola, salida = consola_de_prueba()
    consola.procesar(frase)
    assert "print" not in salida.getvalue()
    assert "➜" not in salida.getvalue()


def test_salir():
    consola, _ = consola_de_prueba()
    for palabra in ("salir", "exit", "adiós", "Salir."):
        with pytest.raises(SalirConsola):
            consola.procesar(palabra)


def test_saludar_no_es_un_error():
    consola, salida = consola_de_prueba()
    assert consola.procesar("hola") == 0
    assert "muestra hola" in salida.getvalue()


def test_una_variable_propia_gana_a_las_ordenes_de_la_consola():
    consola, salida = consola_de_prueba()
    consola.procesar("ayuda vale 7")
    assert consola.procesar("ayuda") == 0
    assert salida.getvalue() == "7\n"


# ---------------------------------------------------------------------------
# Preguntas y ayuda
# ---------------------------------------------------------------------------


def test_pregunta_como_no_ejecuta():
    consola, salida = consola_de_prueba()
    assert consola.procesar("cómo ordeno una lista") == 0
    texto = salida.getvalue()
    assert "ordena numeros" in texto  # frases en español para decirlo...
    assert "sort" not in texto  # ...y ni rastro del código
    assert "No he hecho nada" in texto


@pytest.mark.parametrize(
    "pregunta, respuesta",
    [
        ("cómo borro un archivo", "borra el archivo viejo.txt"),
        ("¿Cómo hago un bucle?", "repite 3 veces"),
        ("cómo pido un número", "pide un número"),
        ("cómo se crea una función", "función saludar"),
        ("cómo paso un texto a mayúsculas", "en mayúsculas"),
        ("cómo puedo elegir algo al azar", "al azar"),
    ],
)
def test_pregunta_como_contesta_con_frases(pregunta, respuesta):
    consola, salida = consola_de_prueba()
    assert consola.procesar(pregunta) == 0
    assert respuesta in salida.getvalue()
    assert not re.search(r"\b(print|def|import|len|range)\b|\(\)", salida.getvalue())


def test_pregunta_como_sin_respuesta():
    consola, salida = consola_de_prueba()
    assert consola.procesar("cómo xyzzy plugh") == 1
    assert "No sé cómo se dice eso" in salida.getvalue()


def test_ayuda_general_y_por_tema():
    consola, salida = consola_de_prueba()
    consola.procesar("ayuda")
    general = salida.getvalue()
    assert "muestra hola" in general
    for tema in consola.temas():
        assert tema in general
    consola.procesar("ayuda texto")
    assert "en mayúsculas" in salida.getvalue()
    consola.procesar("ayuda tortuga")
    assert "avanza 100" in salida.getvalue()


def test_ayuda_busca_una_palabra():
    consola, salida = consola_de_prueba()
    consola.procesar("ayuda ordenar")
    assert "ordena numeros" in salida.getvalue()
    consola.procesar("ayuda xyzzy")
    assert "No encuentro nada sobre «xyzzy»" in salida.getvalue()


def test_la_ayuda_nunca_ensena_codigo():
    consola, salida = consola_de_prueba()
    consola.procesar("ayuda")
    for tema in consola.temas():
        consola.procesar("ayuda " + tema)
    texto = salida.getvalue()
    assert len(texto.splitlines()) > 500
    encontrado = re.search(r"\b(print|def|lambda|import|elif|range|len|self)\b\s*\(|==|!=|\+=|_es\.", texto)
    assert not encontrado, encontrado.group(0)


def test_variables():
    consola, salida = consola_de_prueba()
    consola.procesar("variables")
    assert "Todavía no has guardado nada" in salida.getvalue()
    consola.procesar("edad vale 20")
    consola.procesar("frutas vale lista con manzana, pera y uva")
    consola.procesar("función doble con n devuelve n por 2")
    consola.procesar("importa matemáticas")
    consola.procesar("variables")
    texto = salida.getvalue()
    assert re.search(r"edad\s+20", texto)
    assert re.search(r"frutas\s+\[", texto)
    assert re.search(r"doble\s+\(una función\)", texto)
    assert "math" not in texto  # los módulos no son cosas suyas


def test_historial_sin_terminal():
    consola, salida = consola_de_prueba()
    assert consola.procesar("historial") == 0
    assert "consola interactiva" in salida.getvalue()


# ---------------------------------------------------------------------------
# Órdenes de la terminal: aquí se habla en español
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("orden", ["ls", "ls -la", "cd ..", "pwd", "rm -rf notas.txt", "git status", "sudo apt install x"])
def test_una_orden_de_la_terminal_no_se_ejecuta(orden, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "notas.txt").write_text("hola")
    consola, salida = consola_de_prueba()
    assert consola.procesar(orden) == 1
    assert "orden de la terminal" in salida.getvalue()
    assert (tmp_path / "notas.txt").exists()
    assert os.getcwd() == str(tmp_path)


@pytest.mark.parametrize("orden, frase", sorted((o, f) for o, f in ORDENES_TERMINAL.items() if f))
def test_las_frases_que_se_proponen_se_entienden(orden, frase):
    consola, _ = consola_de_prueba()
    traduccion = consola.traducir(frase)
    assert traduccion.codigo.strip(), orden
    # No se queda en «mostrar esas palabras»: hace lo que dice.
    if not frase.startswith("muestra hola"):
        for linea in traduccion.codigo.splitlines():
            assert not re.fullmatch(r"print\('[^']*'\)", linea.strip()), traduccion.codigo
    assert "turtle" not in traduccion.codigo


# ---------------------------------------------------------------------------
# Antes de borrar, pregunta
# ---------------------------------------------------------------------------


def test_borrar_pide_confirmacion_y_cancela_por_defecto(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "notas.txt").write_text("hola")
    consola, salida = consola_de_prueba([""])
    assert consola.procesar("borra el archivo notas.txt") == 1
    assert (tmp_path / "notas.txt").exists()
    texto = salida.getvalue()
    assert "Vas a borrar el archivo «notas.txt»" in texto
    assert "Cancelado" in texto
    assert "os.remove" not in texto


def test_borrar_confirmado(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "notas.txt").write_text("hola")
    consola, _ = consola_de_prueba(["s"])
    assert consola.procesar("borra el archivo notas.txt") == 0
    assert not (tmp_path / "notas.txt").exists()


def test_vaciar_un_archivo_tambien_pregunta(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "notas.txt").write_text("hola")
    consola, salida = consola_de_prueba(["no"])
    assert consola.procesar("vacía el archivo notas.txt") == 1
    assert (tmp_path / "notas.txt").read_text() == "hola"
    assert "vaciar el archivo «notas.txt»" in salida.getvalue()


def test_borrar_dentro_de_un_bucle_pregunta_una_vez(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for nombre in ("a.txt", "b.txt"):
        (tmp_path / nombre).write_text("x")
    consola, salida = consola_de_prueba(["si"])
    assert consola.procesar("para cada archivo de los archivos borra el archivo archivo") == 0
    assert sorted(os.listdir(tmp_path)) == []
    assert salida.getvalue().count("¿Continuar?") == 0  # la pregunta va por la entrada, no por la salida
    assert salida.getvalue().count("Vas a borrar") == 1


def test_lo_que_no_borra_no_pregunta(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba()
    assert consola.procesar("crea la carpeta fotos, entra en la carpeta fotos y crea el archivo index.html") == 0
    assert os.path.isfile(tmp_path / "fotos" / "index.html")
    assert salida.getvalue() == ""


# ---------------------------------------------------------------------------
# Programas
# ---------------------------------------------------------------------------


def test_ejecutar_un_programa_desde_la_consola(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "saludo.es").write_text("nombre vale Ana\nmuestra Hola nombre\n", encoding="utf-8")
    consola, salida = consola_de_prueba()
    assert consola.procesar("ejecuta saludo.es") == 0
    assert salida.getvalue() == "Hola Ana\n"
    consola.procesar("variables")
    assert "Ana" not in salida.getvalue().replace("Hola Ana\n", "")  # el programa tiene su propia memoria


def test_ejecutar_un_programa_de_python(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "cuentas.py").write_text("print(6 * 7)\n", encoding="utf-8")
    consola, salida = consola_de_prueba()
    assert consola.procesar("ejecuta cuentas.py") == 0
    assert salida.getvalue() == "42\n"


def test_ejecutar_un_programa_que_no_existe(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba()
    assert consola.procesar("ejecuta nada.es") == 1
    assert "No encuentro el programa «nada.es»" in salida.getvalue()


def test_un_programa_que_falla_dice_la_linea(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "mal.es").write_text("muestra hola\nmuestra 1 entre 0\n", encoding="utf-8")
    consola, salida = consola_de_prueba()
    assert consola.procesar("ejecuta mal.es") == 1
    texto = salida.getvalue()
    assert texto.startswith("hola\n")
    assert "línea 2" in texto and "dividir entre cero" in texto


def test_ejecutar_archivo(tmp_path):
    programa = tmp_path / "programa.txt"
    programa.write_text("x vale 5\nmuestra x por 2\n", encoding="utf-8")
    consola, salida = consola_de_prueba()
    assert consola.ejecutar_archivo(str(programa)) == 0
    assert salida.getvalue() == "10\n"
    assert consola.ejecutar_archivo(str(tmp_path / "no_esta.es")) == 2
    assert "No puedo abrir" in salida.getvalue()


def test_los_argumentos_llegan_al_programa(tmp_path):
    programa = tmp_path / "saluda.es"
    programa.write_text("muestra el primer argumento\n", encoding="utf-8")
    consola, salida = consola_de_prueba()
    assert consola.ejecutar_archivo(str(programa), ["Ana"]) == 0
    assert salida.getvalue() == "Ana\n"


# ---------------------------------------------------------------------------
# El bucle
# ---------------------------------------------------------------------------


def test_bucle_hasta_salir():
    consola, salida = consola_de_prueba(["muestra hola", "x vale 2", "muestra x por 21", "salir", "muestra no"])
    assert consola.bucle(banner=False) == 0
    # Al hablar con ella contesta siempre algo: también a lo que solo guarda.
    assert salida.getvalue() == "hola\nGuardado: x vale 2.\n42\n¡Hasta luego!\n"


def test_bucle_con_cartel():
    consola, salida = consola_de_prueba([])
    consola.bucle()
    assert "Programa en español" in salida.getvalue()


def test_prompt(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "fotos").mkdir()
    monkeypatch.chdir(tmp_path)
    consola, _ = consola_de_prueba()
    assert consola.prompt() == "(es) ~> "
    consola.procesar("entra en la carpeta fotos")
    assert consola.prompt() == "(es) ~/fotos> "


def test_completar_ofrece_ordenes_y_variables():
    consola, _ = consola_de_prueba()
    consola.procesar("puntuacion vale 3")
    assert "muestra" in consola._palabras_para_completar()
    consola.completar("pun", 0)
    assert "puntuacion" in consola._opciones


@pytest.mark.parametrize(
    "texto, esperado",
    [("(muestra hola)", "muestra hola"), ("(1 más 2) por (3 más 1)", "(1 más 2) por (3 más 1)"), ("muestra (hola)", "muestra (hola)")],
)
def test_quitar_parentesis(texto, esperado):
    assert quitar_parentesis(texto) == esperado


def test_consola_por_defecto_usa_la_pantalla():
    assert Consola(color=False).prompt().startswith("(es) ")
