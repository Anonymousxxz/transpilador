"""Preguntar y que se conteste: una pregunta nunca guarda nada, y tiene respuesta.

«¿17 es primo?» → «Sí.»; «¿es par 8?» (con el verbo delante) → «Sí.»;
«¿hola es palíndromo?» pregunta por la palabra «hola» (no crea una variable);
«¿cuál es el mayor de 3, 9 y 4?» → 9; «123 en letras» → ciento veintitrés;
«5 millas en kilómetros» → 8,04672.
"""

from __future__ import annotations

import datetime
import socket

import pytest

from test_py_natural import igual, py, sale
from transpilador.python_es import SesionPython, medidas, numeros_es


# ---------------------------------------------------------------------------
# Preguntar no guarda nada
# ---------------------------------------------------------------------------


def test_preguntar_si_algo_vale_no_lo_guarda() -> None:
    sesion = SesionPython()
    sesion.ejecutar("x vale 5")
    sesion.ejecutar("¿x vale 7?")
    assert sesion.ns["x"] == 5


def test_preguntar_por_una_palabra_no_crea_una_variable() -> None:
    sesion = SesionPython()
    sesion.ejecutar("¿hola es palíndromo?")
    assert "hola" not in sesion.ns


@pytest.mark.parametrize(
    "frase",
    ["cuál es el mayor de 3, 9 y 4", "¿cuál es el mayor de 3, 9 y 4?", "cuáles son los divisores de 12"],
)
def test_cual_es_pregunta_y_no_guarda(frase: str) -> None:
    sesion = SesionPython()
    sesion.ejecutar(frase)
    assert "cual" not in sesion.ns and "cuales" not in sesion.ns and "cuál" not in sesion.ns


def test_sin_signos_de_pregunta_se_sigue_guardando() -> None:
    igual("x es 5", "x = 5")
    igual("total vale 3 más 4", "total = 3 + 4")


def test_una_variable_puede_llamarse_quien() -> None:
    assert sale('quien vale "Ana"\nmuestra quien') == ["Ana"]


# ---------------------------------------------------------------------------
# Sí o no
# ---------------------------------------------------------------------------

SI_O_NO = [
    ("¿17 es primo?", "Sí."),
    ("¿18 es primo?", "No."),
    ("¿8 es par?", "Sí."),
    ("¿3 es mayor que 5?", "No."),
    ("¿2024 es bisiesto?", "Sí."),
    ("¿reconocer es palíndromo?", "Sí."),
    ("¿hola es palíndromo?", "No."),
    ("¿anita lava la tina es palíndromo?", "Sí."),
    ("¿perro empieza por p?", "Sí."),
    ("¿17 es primo o no?", "Sí."),
    # Con el verbo delante
    ("¿es 17 primo?", "Sí."),
    ("es 17 primo", "Sí."),
    ("¿es par 8?", "Sí."),
    ("¿es par 7?", "No."),
    ("¿es bisiesto 2023?", "No."),
    ("¿es palíndromo reconocer?", "Sí."),
    ("¿es 3 mayor que 5?", "No."),
    ("¿es 10 divisible entre 5?", "Sí."),
    ("¿es 10 múltiplo de 3?", "No."),
    ("¿son iguales 3 y 3?", "Sí."),
    ("¿empieza hola por h?", "Sí."),
    ("¿termina hola en z?", "No."),
]


@pytest.mark.parametrize("frase, respuesta", SI_O_NO)
def test_las_preguntas_de_si_o_no_se_contestan(frase: str, respuesta: str) -> None:
    assert sale(frase) == [respuesta]


def test_se_pregunta_por_lo_guardado() -> None:
    programa = """
    x vale 5
    lista vale [1, 2]
    ¿x vale 5?
    ¿x es 6?
    ¿es x mayor que 3?
    ¿es positivo x?
    ¿está vacía la lista?
    ¿está la lista vacía?
    ¿contiene la lista el 2?
    """
    assert sale(programa) == ["Sí.", "No.", "Sí.", "Sí.", "No.", "No.", "Sí."]


# Una palabra suelta que no es nada guardado se busca como texto en la lista:
# así se hacen las listas de palabras («compra vale [pan, leche]») y así se pregunta.
COMPRA = "compra vale [pan, leche, huevos]\nnumeros vale [1, 2, 3]\nfrase vale \"hola mundo\"\nvacia vale []\n"
EN_LA_LISTA = [
    ("¿está leche en compra?", "Sí."),
    ("¿está la leche en la compra?", "Sí."),
    ("¿la leche está en la compra?", "Sí."),
    ("¿están los huevos en la compra?", "Sí."),
    ("¿está el queso en la compra?", "No."),
    ("¿el queso no está en la compra?", "Sí."),
    ("¿compra tiene leche?", "Sí."),
    ("¿tiene la compra queso?", "No."),
    ("¿hay leche en la compra?", "Sí."),
    ("¿hay queso en la compra?", "No."),
    ("¿no hay queso en la compra?", "Sí."),
    ("¿queda leche en la compra?", "Sí."),
    ("¿hay alguna leche en compra?", "Sí."),
    ("¿hay algún 3 en numeros?", "Sí."),
    ("¿hay algún 5 en numeros?", "No."),
    ("¿tienen los numeros algún 3?", "Sí."),
    ("¿numeros tiene algún 7?", "No."),
    ("¿no hay ningún 7 en numeros?", "Sí."),
    ("¿hay algún par en numeros?", "Sí."),  # las reglas de siempre siguen siendo reglas
    ("¿tienen los numeros algún negativo?", "No."),
    ("¿hay 3 en numeros?", "Sí."),
    ("¿hay 3 elementos en numeros?", "Sí."),
    ("¿hay 2 elementos en numeros?", "No."),
    ("¿hay algo en numeros?", "Sí."),
    ("¿hay algo en vacia?", "No."),
    ("¿no hay nada en vacia?", "Sí."),
    ("¿hay alguna a en frase?", "Sí."),
    ("si hay leche en compra muestra hay", "hay"),
    ("si no hay queso en compra muestra falta", "falta"),
    ("si la leche está en la compra muestra sí", "sí"),
]


@pytest.mark.parametrize("frase, respuesta", EN_LA_LISTA)
def test_preguntar_si_algo_esta_en_una_lista(frase: str, respuesta: str) -> None:
    assert sale(COMPRA + frase) == [respuesta]


@pytest.mark.parametrize(
    "frase",
    [
        "¿hay algún número en numeros?",  # «número» es una clase de cosas, no una cosa que buscar
        "¿hay algún repetido en numeros?",
        "¿hay alguna mayúscula en frase?",
        "¿está pan en frase?",  # en un texto no se busca una palabra suelta que no se conoce
    ],
)
def test_lo_que_no_se_sabe_buscar_no_se_contesta_con_un_no(frase: str) -> None:
    salida = sale(COMPRA + frase)
    assert salida != ["No."] and salida != ["Sí."], salida


def test_una_palabra_parecida_a_algo_guardado_no_se_busca_como_texto() -> None:
    # «totl» será «total» mal escrito: mejor avisar que contestar «No.»
    salida = sale("total vale 2\nnumeros vale [1, 2, 3]\n¿totl está en numeros?")
    assert "«totl» no existe todavía" in salida[0]
    assert sale("total vale 2\nnumeros vale [1, 2, 3]\n¿total está en numeros?") == ["Sí."]


def test_sin_pregunta_una_comparacion_dice_verdadero_o_falso() -> None:
    assert sale("17 es primo") == ["verdadero"]
    assert sale("muestra 3 mayor que 5") == ["falso"]


def test_preguntar_por_algo_que_no_existe_lo_dice() -> None:
    salida = sale("¿edad vale 5?")
    assert len(salida) == 1 and "«edad» no existe todavía" in salida[0]
    salida = sale("¿edad es mayor que 18?")
    assert len(salida) == 1 and "«edad» no existe todavía" in salida[0]


def test_pedir_algo_preguntando_sigue_siendo_una_orden() -> None:
    assert sale("¿puedes mostrar hola?") == ["hola"]
    assert sale("¿me dices cuánto es 2 más 2?") == ["4"]
    assert sale("¿sabes cuánto es 2 más 2?") == ["4"]


# ---------------------------------------------------------------------------
# Preguntas que piden un valor
# ---------------------------------------------------------------------------

VALORES = [
    ("¿cuánto es 2 más 3?", "5"),
    ("¿cuál es el mayor de 3, 9 y 4?", "9"),
    ("cuál es el mayor de 3, 9 y 4", "9"),
    ("¿cuál es el menor de 3, 9 y 4?", "3"),
    ("¿cuál es la raíz cuadrada de 144?", "12"),
    ("¿cuál es el factorial de 5?", "120"),
    ("¿cuál es el resto de dividir 17 entre 5?", "2"),
    ("¿cuáles son los divisores de 12?", "[1, 2, 3, 4, 6, 12]"),
    ("divisores de 17", "[1, 17]"),
    ("¿cuántas vocales tiene murciélago?", "5"),
    ("¿cuántas letras tiene murciélago?", "10"),
    ("dime cuál es el doble de 21", "42"),
    ("¿qué es mayor, 3 o 5?", "5"),
    ("¿cuál es mayor, 3 o 5?", "5"),
    ("¿cuál es mayor 3 o 5?", "5"),
    ("¿cuál es más grande, 10 o 9?", "10"),
    ("¿cuál es menor, 3 o 5?", "3"),
    ("¿cuál es más pequeño, 10 o 9?", "9"),
    ("x vale 7, y vale 4, ¿cuál es mayor, x o y?", "7"),
]


@pytest.mark.parametrize("frase, respuesta", VALORES)
def test_las_preguntas_que_piden_un_valor(frase: str, respuesta: str) -> None:
    assert sale(frase) == [respuesta]


# ---------------------------------------------------------------------------
# La hora y el día, con una frase
# ---------------------------------------------------------------------------


def test_que_hora_es_se_contesta_con_una_frase() -> None:
    (respuesta,) = sale("¿qué hora es?")
    assert respuesta.startswith(("Son las ", "Es la ")) and respuesta.endswith(".")
    assert sale("qué hora es")[0].startswith(("Son las ", "Es la "))


def test_la_hora_dentro_de_otra_orden_sigue_siendo_un_valor() -> None:
    igual("muestra la hora", "print(time.strftime('%H:%M:%S'))")
    igual("si la hora es menor que 12 muestra hola", "if datetime.datetime.now().hour < 12:\n    print('hola')")


def test_que_dia_es_hoy_se_contesta_con_una_frase() -> None:
    hoy = datetime.date.today()
    for frase in ("¿qué día es hoy?", "¿qué fecha es hoy?", "¿a qué día estamos?", "a cuántos estamos"):
        (respuesta,) = sale(frase)
        assert respuesta.startswith("Hoy es ") and str(hoy.year) in respuesta and " de " in respuesta
    assert sale("¿en qué año estamos?") == ["Estamos en %d." % hoy.year]
    assert sale("¿en qué mes estamos?")[0].startswith("Estamos en ")
    assert sale("¿qué día de la semana es hoy?")[0].startswith("Hoy es ")
    igual("muestra qué día es hoy", "print(datetime.date.today().strftime('%d/%m/%Y'))")


def test_cuanto_falta_para_un_dia_senalado() -> None:
    hoy = datetime.date.today()
    navidad = datetime.date(hoy.year, 12, 25)
    if navidad < hoy:
        navidad = datetime.date(hoy.year + 1, 12, 25)
    assert sale("¿cuántos días faltan para navidad?") == [str((navidad - hoy).days)]
    assert sale("cuánto falta para año nuevo")[0].isdigit()
    assert sale("muestra feliz navidad") == ["feliz navidad"]


# ---------------------------------------------------------------------------
# Números con letras y en romano
# ---------------------------------------------------------------------------

EN_LETRAS = [
    (0, "cero"), (1, "uno"), (16, "dieciséis"), (21, "veintiuno"), (22, "veintidós"), (30, "treinta"),
    (31, "treinta y uno"), (99, "noventa y nueve"), (100, "cien"), (101, "ciento uno"),
    (116, "ciento dieciséis"), (500, "quinientos"), (999, "novecientos noventa y nueve"), (1000, "mil"),
    (1001, "mil uno"), (2024, "dos mil veinticuatro"), (21000, "veintiún mil"), (31001, "treinta y un mil uno"),
    (100000, "cien mil"), (101000, "ciento un mil"), (1000000, "un millón"), (2500000, "dos millones quinientos mil"),
    (21000000, "veintiún millones"), (1000000000, "mil millones"), (10 ** 12, "un billón"), (-5, "menos cinco"),
]


@pytest.mark.parametrize("numero, letras", EN_LETRAS)
def test_los_numeros_con_letras(numero: int, letras: str) -> None:
    assert numeros_es.en_letras(numero) == letras


def test_numeros_con_letras_dichos_en_espanol() -> None:
    assert sale("123 en letras") == ["ciento veintitrés"]
    assert sale("escribe 123 en letras") == ["ciento veintitrés"]
    assert sale("muestra 3,5 en letras") == ["tres coma cinco"]
    assert sale("muestra 3,05 con letras") == ["tres coma cero cinco"]
    assert sale("total vale 45\ntexto vale total en letras\nmuestra texto") == ["cuarenta y cinco"]


def test_en_letras_no_estorba_a_lo_que_ya_se_decia() -> None:
    assert sale('frase vale "hola"\ngrito vale frase en letras mayúsculas\nmuestra grito') == ["HOLA"]
    assert sale('texto vale "uno dos"\nmuestra texto en palabras') == ["['uno', 'dos']"]
    assert sale("muestra la fecha 25/12/2026 en letra") == ["25 de diciembre de 2026"]


def test_numeros_romanos() -> None:
    assert sale("2024 en números romanos") == ["MMXXIV"]
    assert sale("muestra 1994 en romano") == ["MCMXCIV"]
    assert sale("muestra el número romano MMXXIV en cifras") == ["2024"]
    assert [numeros_es.en_romano(n) for n in (1, 4, 9, 14, 40, 90, 400, 3999)] == [
        "I", "IV", "IX", "XIV", "XL", "XC", "CD", "MMMCMXCIX",
    ]
    assert all(numeros_es.de_romano(numeros_es.en_romano(n)) == n for n in range(1, 4000))
    with pytest.raises(ValueError):
        numeros_es.de_romano("IIII")
    salida = sale("muestra 5000 en romano")
    assert len(salida) == 1 and "del 1 al 3999" in salida[0]


# ---------------------------------------------------------------------------
# Cambiar de unidad
# ---------------------------------------------------------------------------

UNIDADES = [
    ("5 millas en kilómetros", "8,04672"),
    ("¿cuánto son 5 millas en kilómetros?", "8,04672"),
    ("¿cuántos kilómetros son 5 millas?", "8,04672"),
    ("convierte 30 grados celsius a fahrenheit", "86"),
    ("30 grados a fahrenheit", "86"),
    ("muestra 212 fahrenheit en celsius", "100"),
    ("0 celsius a kelvin", "273,15"),
    ("pasa 2 horas a minutos", "120"),
    ("¿cuántos segundos tiene un día?", "86400"),
    ("¿cuántos metros hay en 3 km?", "3000"),
    ("1 pulgada en cm", "2,54"),
    ("2 kilos en gramos", "2000"),
    ("1 gb en megas", "1024"),
    ("2 años en días", "730"),
    ("3 litros en ml", "3000"),
    ("muestra 5 millas en kilómetros más 2", "10,04672"),
    # La medida con su pico: «y media», «y cuarto», «media hora», «tres cuartos de...»
    ("¿cuántos minutos son 2 horas y media?", "150"),
    ("¿cuántos minutos son 3 horas y cuarto?", "195"),
    ("¿cuántos minutos son una hora y media?", "90"),
    ("¿cuántos minutos tiene media hora?", "30"),
    ("¿cuántos minutos son un cuarto de hora?", "15"),
    ("¿cuántos minutos son tres cuartos de hora?", "45"),
    ("¿cuántos gramos son un kilo y medio?", "1500"),
    ("¿cuántos gramos son medio kilo?", "500"),
    ("muestra 2 horas y media en minutos", "150"),
    ("muestra media hora en minutos", "30"),
    ("muestra tres cuartos de kilo en gramos", "750"),
    # Dos medidas que se suman
    ("¿cuántos minutos son 1 hora y 30 minutos?", "90"),
    ("¿cuántos segundos son 2 minutos y 15 segundos?", "135"),
    ("¿cuántos gramos son 2 kilos y 300 gramos?", "2300"),
    ("muestra 1 hora y 30 minutos en segundos", "5400"),
]


@pytest.mark.parametrize("frase, respuesta", UNIDADES)
def test_cambiar_de_unidad(frase: str, respuesta: str) -> None:
    assert sale(frase) == [respuesta]


def test_cambiar_de_unidad_con_una_variable() -> None:
    assert sale("largo vale 10\nmuestra largo pulgadas en cm") == ["25,4"]
    assert py("muestra largo pulgadas en cm".replace("largo", "7")) == "print(_es.convertir(7, 'pulgada', 'centimetro'))"


def test_la_medida_con_pico_tambien_va_con_una_variable() -> None:
    assert sale("horas vale 3\n¿cuántos minutos son horas horas y media?") == ["210"]


def test_una_medida_y_otra_cosa_no_se_suman() -> None:
    # «y 3» no es una medida: sigue siendo enseñar dos cosas.
    assert sale("muestra 2 horas en minutos y 3") == ["120 3"]
    salida = sale("¿cuántos metros son 2 kilos y 3 metros?")
    assert len(salida) == 1 and "no miden lo mismo" in salida[0]


def test_unidades_que_no_miden_lo_mismo() -> None:
    salida = sale("3 kilos en metros")
    assert len(salida) == 1 and "no miden lo mismo" in salida[0]
    with pytest.raises(medidas.ErrorMedida):
        medidas.convertir(1, "kilogramo", "metro")


def test_los_angulos_siguen_como_estaban() -> None:
    igual("muestra 180 grados en radianes", "print(math.radians(180))")


def test_las_unidades_se_reconocen_por_sus_nombres() -> None:
    assert medidas.unidad_de("Kilómetros") == "kilometro"
    assert medidas.unidad_de("km") == "kilometro"
    assert medidas.unidad_de("grados  Celsius") == "celsius"
    assert medidas.unidad_de("metros por segundo") == "metro_por_segundo"
    assert medidas.unidad_de("zancadas") is None
    assert medidas.nombre_de("milla", 1) == "milla" and medidas.nombre_de("milla", 5) == "millas"


# ---------------------------------------------------------------------------
# Todo se calcula aquí: nada de esto sale a buscar nada fuera
# ---------------------------------------------------------------------------


def test_contestar_no_abre_ninguna_conexion(monkeypatch: pytest.MonkeyPatch) -> None:
    def prohibido(*args: object, **kwargs: object) -> None:
        raise AssertionError("se ha intentado abrir una conexión")

    monkeypatch.setattr(socket, "socket", prohibido)
    monkeypatch.setattr(socket, "create_connection", prohibido)
    programa = """
    ¿es 17 primo?
    ¿cuánto son 5 millas en kilómetros?
    123 en letras
    2024 en números romanos
    ¿qué día es hoy?
    ¿cuántos días faltan para navidad?
    """
    salida = sale(programa)
    assert salida[:4] == ["Sí.", "8,04672", "ciento veintitrés", "MMXXIV"] and len(salida) == 6
