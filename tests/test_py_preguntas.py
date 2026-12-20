"""Pedir datos a quien usa el programa, dicho de las maneras de siempre.

«pregunta "¿Cómo te llamas?"», «pide el nombre y la edad», «lee un número
del teclado», «guarda en nombre lo que escriba el usuario»...
"""

from __future__ import annotations

import pytest

from test_py_natural import igual, py, sale, ultima


# ---------------------------------------------------------------------------
# La pregunta, entre comillas
# ---------------------------------------------------------------------------

PREGUNTAS_ENTRE_COMILLAS = [
    ('pregunta "¿Cómo te llamas?"', "respuesta = _es.pedir('¿Cómo te llamas? ')"),
    ('pregunta al usuario "¿Cómo te llamas?"', "respuesta = _es.pedir('¿Cómo te llamas? ')"),
    ('pregúntale "¿Cómo te llamas?"', "respuesta = _es.pedir('¿Cómo te llamas? ')"),
    ('pide "Dime tu nombre"', "respuesta = _es.pedir('Dime tu nombre: ')"),
    ('nombre vale pregunta "¿Cómo te llamas?"', "nombre = _es.pedir('¿Cómo te llamas? ')"),
    ('nombre vale la respuesta a "¿Cómo te llamas?"', "nombre = _es.pedir('¿Cómo te llamas? ')"),
    ('nombre es lo que responda a "¿Cómo te llamas?"', "nombre = _es.pedir('¿Cómo te llamas? ')"),
    ('pregunta "¿Cómo te llamas?" y guárdalo en nombre', "nombre = _es.pedir('¿Cómo te llamas? ')"),
    ('pregunta "¿Cómo te llamas?" y lo guardas en nombre', "nombre = _es.pedir('¿Cómo te llamas? ')"),
    ('pide nombre preguntando "¿Cómo te llamas?"', "nombre = _es.pedir('¿Cómo te llamas? ')"),
    ('pide el nombre con "¿Cómo te llamas?"', "nombre = _es.pedir('¿Cómo te llamas? ')"),
    ('edad vale pregunta "¿Cuántos años tienes?" como número', "edad = _es.numero(_es.pedir('¿Cuántos años tienes? '))"),
]


@pytest.mark.parametrize("frase, esperado", PREGUNTAS_ENTRE_COMILLAS)
def test_la_pregunta_entre_comillas(frase: str, esperado: str) -> None:
    igual(frase, esperado)


def test_la_pregunta_entre_comillas_dentro_de_una_condicion() -> None:
    igual('si pregunta "¿Seguimos?" es "sí" muestra "vale"', "if _es.pedir('¿Seguimos? ') == 'sí':\n    print('vale')")
    igual(
        'mientras pregunta "¿Otra?" sea "sí" muestra "venga"',
        "while _es.pedir('¿Otra? ') == 'sí':\n    print('venga')",
    )


def test_la_pregunta_puede_llevar_variables_dentro() -> None:
    programa = """
nombre vale "Ana"
edad vale pregunta "¿Cuántos años tienes, {nombre}?"
muestra edad más 1
"""
    # Entre la pregunta y lo que se teclea siempre queda un hueco.
    assert sale(programa, ["41"]) == ["¿Cuántos años tienes, Ana? ", "42"]


def test_cada_pregunta_se_guarda_en_respuesta() -> None:
    programa = """
pregunta "¿Nombre?"
muestra respuesta
pregunta "¿Ciudad?"
muestra respuesta
"""
    assert sale(programa, ["Ana", "Lugo"]) == ["¿Nombre? ", "Ana", "¿Ciudad? ", "Lugo"]


def test_lo_de_siempre_sigue_igual() -> None:
    igual("pide edad", "edad = _es.pedir('Edad: ')")
    igual("pregunta cómo te llamas", "respuesta = _es.pedir('¿Cómo te llamas? ')")
    igual("pregunta por qué estás triste", "respuesta = _es.pedir('¿Por qué estás triste? ')")
    assert "leer_archivo('notas.txt')" in py('lee "notas.txt"')


def test_la_pausa_no_cambia_su_mensaje() -> None:
    assert sale("espera a que pulse Enter\nmuestra ya", [""]) == ["Pulsa Enter para seguir...", "ya"]


# ---------------------------------------------------------------------------
# Varios datos de una vez
# ---------------------------------------------------------------------------


def test_varios_datos_son_varias_preguntas() -> None:
    igual("pide nombre y edad", "nombre = _es.pedir('Nombre: ')\nedad = _es.pedir('Edad: ')")
    igual(
        "pide el nombre, la edad y la ciudad",
        "nombre = _es.pedir('Nombre: ')\nedad = _es.pedir('Edad: ')\nciudad = _es.pedir('Ciudad: ')",
    )
    igual("pregunta el teléfono y el correo", "telefono = _es.pedir('Teléfono: ')\ncorreo = _es.pedir('Correo: ')")


def test_varios_datos_se_piden_uno_a_uno() -> None:
    programa = """
pide nombre y edad
muestra "{nombre} tiene {edad} años"
"""
    assert sale(programa, ["Ana", "30"]) == ["Nombre: ", "Edad: ", "Ana tiene 30 años"]


def test_varios_datos_dentro_de_un_bloque() -> None:
    programa = """
repite 2 veces:
    pide nombre y edad
    muestra "{nombre}: {edad}"
"""
    assert sale(programa, ["Ana", "30", "Luis", "25"]) == [
        "Nombre: ", "Edad: ", "Ana: 30", "Nombre: ", "Edad: ", "Luis: 25",
    ]


# ---------------------------------------------------------------------------
# Números, con su pregunta
# ---------------------------------------------------------------------------

NUMEROS = [
    ('pide edad como número diciendo "¿Cuántos años tienes?"', "edad = _es.pedir_numero('¿Cuántos años tienes? ')"),
    ('pide un número edad diciendo "¿Cuántos años tienes?"', "edad = _es.pedir_numero('¿Cuántos años tienes? ')"),
    ('pide un número diciendo "¿Cuántos años tienes?"', "numero = _es.pedir_numero('¿Cuántos años tienes? ')"),
    ('pide un número con "¿Cuántos años tienes?"', "numero = _es.pedir_numero('¿Cuántos años tienes? ')"),
    ('pide un número decimal diciendo "Precio"', "numero = _es.pedir_numero('Precio: ')"),
    ('edad vale pide un número diciendo "¿Cuántos años tienes?"', "edad = _es.pedir_numero('¿Cuántos años tienes? ')"),
    ('pregunta "¿Cuántos años tienes?" y guárdalo en edad como número', "edad = _es.pedir_numero('¿Cuántos años tienes? ')"),
    ('pregunta "¿Cuántos años tienes?" y guárdalo como número en edad', "edad = _es.pedir_numero('¿Cuántos años tienes? ')"),
    ('pide un número entero n diciendo "Dime n"', "n = _es.sentencias_pedir_entero('Dime n: ')"),
    ('n vale pide un número entero con "¿Cuántos?"', "n = _es.sentencias_pedir_entero('¿Cuántos? ')"),
    ("pide un número entero n", "n = _es.sentencias_pedir_entero('N: ')"),
    ("pide un número n", "n = _es.pedir_numero('N: ')"),
    ("pide un número", "numero = _es.pedir_numero('Número: ')"),
    ("x vale un número que escriba el usuario", "x = _es.pedir_numero('Número: ')"),
    ("x es el número que diga el usuario", "x = _es.pedir_numero('Número: ')"),
    ("x vale un número tecleado por el usuario", "x = _es.pedir_numero('Número: ')"),
    ("x vale un número entero que escriba el usuario", "x = _es.sentencias_pedir_entero('Número: ')"),
]


@pytest.mark.parametrize("frase, esperado", NUMEROS)
def test_pedir_numeros(frase: str, esperado: str) -> None:
    igual(frase, esperado)


def test_un_numero_se_vuelve_a_pedir_hasta_que_lo_sea() -> None:
    programa = """
pregunta "¿Cuántos años tienes?" y guárdalo en edad como número
muestra edad más 1
"""
    assert sale(programa, ["muchos", "30"]) == [
        "¿Cuántos años tienes? ",
        "Eso no es un número. Escribe un número, por favor.",
        "¿Cuántos años tienes? ",
        "31",
    ]


# ---------------------------------------------------------------------------
# Otras maneras de decirlo
# ---------------------------------------------------------------------------

OTRAS_MANERAS = [
    ("pregunta por el nombre", "nombre = _es.pedir('Nombre: ')"),
    ("pregunta por su edad", "edad = _es.pedir('Edad: ')"),
    ("lee la edad del teclado", "edad = _es.pedir('Edad: ')"),
    ("pide por teclado el nombre", "nombre = _es.pedir('Nombre: ')"),
    ("pide por teclado un número", "numero = _es.pedir_numero('Número: ')"),
    ("lee un número del teclado y guárdalo en n", "n = _es.pedir_numero('N: ')"),
    ("n vale lee un número", "n = _es.pedir_numero('Número: ')"),
    ("pide una frase y guárdala en frase", "frase = _es.pedir('Una frase: ')"),
    ("pide nombre diciendo escribe tu nombre", "nombre = _es.pedir('Escribe tu nombre: ')"),
    ('pide nombre diciendo "escribe tu nombre"', "nombre = _es.pedir('escribe tu nombre: ')"),
    ("dato vale lo que el usuario escriba", "dato = _es.pedir('')"),
    ("dato vale un texto que escriba el usuario", "dato = _es.pedir('')"),
]


@pytest.mark.parametrize("frase, esperado", OTRAS_MANERAS)
def test_otras_maneras_de_pedir(frase: str, esperado: str) -> None:
    igual(frase, esperado)


def test_tras_un_con_a_secas_la_pregunta_va_entre_comillas() -> None:
    salida = sale("pide nombre con apellidos")
    assert salida and "No entiendo" in salida[0]


# ---------------------------------------------------------------------------
# «guarda en total 5»: primero dónde y luego qué
# ---------------------------------------------------------------------------

GUARDAR_DICIENDO_ANTES_DONDE = [
    ("guarda en total 5", "total = 5"),
    ("apunta en puntos 5", "puntos = 5"),
    ("guarda en precio total 5", "precio_total = 5"),
    ("guarda en total la suma de 2 y 3", "total = 2 + 3"),
    ("guarda en nombre Ana", "nombre = 'Ana'"),
    ("guarda en nombre lo que escriba el usuario", "nombre = _es.pedir('')"),
    ('guarda en nombre la respuesta a "¿Cómo te llamas?"', "nombre = _es.pedir('¿Cómo te llamas? ')"),
]


@pytest.mark.parametrize("frase, esperado", GUARDAR_DICIENDO_ANTES_DONDE)
def test_guardar_diciendo_antes_donde(frase: str, esperado: str) -> None:
    igual(frase, esperado)


def test_guardar_diciendo_antes_donde_con_lo_que_ya_hay() -> None:
    preludio = "a vale 2\nb vale 3\nlista vale 1, 2\n"
    assert ultima(preludio + "guarda en resultado a más b") == "resultado = a + b"
    assert ultima(preludio + "guarda en lista 7") == "lista.append(7)"
    assert ultima(preludio + "guarda en mi total a por b") == "total = a * b"


def test_guardar_en_un_archivo_sigue_siendo_guardar_en_un_archivo() -> None:
    assert ultima("guarda en notas.txt hola") == "_es.escribir_archivo('notas.txt', 'hola')"
    assert ultima("guarda en el archivo notas.txt hola") == "_es.escribir_archivo('notas.txt', 'hola')"


def test_programa_que_pregunta_y_contesta() -> None:
    programa = """
pregunta "¿Cómo te llamas?" y guárdalo en nombre
pide la edad como número
si la edad es mayor que 17:
    muestra "Hola, {nombre}. Ya puedes votar."
si no:
    muestra "Hola, {nombre}. Te faltan {18 menos edad} años para votar."
"""
    assert sale(programa, ["Ana", "15"]) == ["¿Cómo te llamas? ", "Edad: ", "Hola, Ana. Te faltan 3 años para votar."]
    assert sale(programa, ["Luis", "40"]) == ["¿Cómo te llamas? ", "Edad: ", "Hola, Luis. Ya puedes votar."]
