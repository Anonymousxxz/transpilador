"""Agendas, funciones con el nombre que uno les daría y órdenes propias.

- Un diccionario que guarda una cosa de cada quien: «el precio de fruta», «agenda de nombre».
- Una ficha sigue siendo una ficha: «la edad de persona».
- Las funciones se llaman como se dicen: «función mostrar el menú» y luego «muestra el menú».
- Sus funciones son órdenes: «saluda», «saluda a Ana y a Luis», «saluda y despídete».
- Cualquier orden, varias veces: «saluda 3 veces», «suma 1 a contador 5 veces».
"""

from __future__ import annotations

from typing import List

import pytest

from test_py_natural import igual, py, sale, ultima
from transpilador.python_es import SesionPython
from transpilador.python_es.errores import ErrorEspanol

# ---------------------------------------------------------------------------
# Un diccionario que guarda una cosa de cada quien
# ---------------------------------------------------------------------------

PRECIOS = 'precios vale {"manzana": 2, "pera": 3}\nfruta vale "pera"\n'


@pytest.mark.parametrize(
    "frase, esperado",
    [
        # Con el nombre en singular de lo que guarda el diccionario.
        ("muestra el precio de manzana", "print(precios['manzana'])"),
        ("muestra el precio de la pera", "print(precios['pera'])"),
        ("muestra el precio de fruta", "print(precios[fruta])"),
        ("el precio de fruta vale 5", "precios[fruta] = 5"),
        ("el precio de kiwi vale 9", "precios['kiwi'] = 9"),
        ("suma 1 al precio de fruta", "precios[fruta] += 1"),
        # Con el propio diccionario.
        ("muestra precios de fruta", "print(precios[fruta])"),
        ("muestra precios de manzana", "print(precios['manzana'])"),
        # Diciendo que es una clave.
        ("muestra lo que hay en precios para fruta", "print(precios[fruta])"),
        ("muestra lo que guarda precios para kiwi", "print(precios['kiwi'])"),
        ("muestra precios con la clave fruta", "print(precios[fruta])"),
        ("guarda 7 en precios para kiwi", "precios['kiwi'] = 7"),
        ("guarda 7 en precios con la clave fruta", "precios[fruta] = 7"),
        ("apunta en precios 7 para kiwi", "precios['kiwi'] = 7"),
    ],
)
def test_diccionario_como_agenda(frase: str, esperado: str) -> None:
    assert ultima(PRECIOS + frase) == esperado


def test_la_agenda_funciona() -> None:
    programa = """
precios vale {"manzana": 2, "pera": 3}
fruta vale "pera"
muestra el precio de fruta
el precio de fruta vale 5
el precio de kiwi vale 9
suma 1 al precio de manzana
muestra precios
muestra "La {fruta} cuesta {el precio de fruta}"
si el precio de fruta es mayor que 4: muestra "es cara"
"""
    assert sale(programa) == [
        "3",
        "{'manzana': 3, 'pera': 5, 'kiwi': 9}",
        "La pera cuesta 5",
        "es cara",
    ]


def test_la_agenda_se_recorre() -> None:
    programa = """
precios vale {"manzana": 2, "pera": 3}
para cada fruta en precios: muestra "{fruta}: {el precio de fruta}"
"""
    assert sale(programa) == ["manzana: 2", "pera: 3"]


def test_agenda_con_otro_nombre() -> None:
    programa = """
agenda es un diccionario vacío
nombre vale "Ana"
teléfono vale "600"
agenda de nombre vale teléfono
agenda de Luis vale "700"
guarda "800" en agenda para Eva
muestra agenda de nombre
muestra lo que hay en agenda para Luis
muestra agenda
"""
    assert sale(programa) == ["600", "700", "{'Ana': '600', 'Luis': '700', 'Eva': '800'}"]


def test_borrar_de_la_agenda_por_lo_que_vale_la_variable() -> None:
    programa = """
agenda vale {"Ana": "600", "Luis": "700"}
quien vale "Luis"
borra quien de agenda
muestra agenda
si agenda tiene la clave quien: muestra "sigue"
quien vale "Ana"
si agenda tiene la clave quien: muestra "está Ana"
"""
    assert sale(programa) == ["{'Ana': '600'}", "está Ana"]


def test_una_clave_que_se_llama_como_una_variable_sigue_siendo_la_clave() -> None:
    # «nombre» es una variable, pero la ficha tiene de verdad un dato «nombre».
    programa = """
nombre vale "Eva"
ficha vale {"nombre": "Ana", "edad": 20}
quita nombre de ficha
muestra ficha
"""
    assert sale(programa) == ["{'edad': 20}"]


# ---------------------------------------------------------------------------
# Una ficha sigue siendo una ficha
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("muestra la edad de persona", "print(persona['edad'])"),
        ("la edad de persona vale 30", "persona['edad'] = 30"),
        ("suma 1 a la edad de persona", "persona['edad'] += 1"),
        ("quita la edad de persona", "persona.pop('edad', None)"),
    ],
)
def test_la_ficha_sigue_igual(frase: str, esperado: str) -> None:
    assert ultima('persona vale {"nombre": "Ana", "edad": 20}\n' + frase) == esperado


def test_dentro_de_una_funcion_se_decide_al_ejecutar() -> None:
    # «fruta» puede ser una ficha, un objeto o la clave de «precios»: se sabe al usarla.
    programa = """
precios vale {"manzana": 2, "pera": 3}
puntos es un diccionario vacío

función cuesta con fruta:
    devuelve el precio de fruta

función subir con fruta y cuánto:
    suma cuánto al precio de fruta

función anotar con jugador:
    los puntos de jugador valen 10

muestra cuesta con "pera"
subir con "pera" y 4
muestra cuesta con "pera"
anotar con "Eva"
muestra puntos
"""
    assert sale(programa) == ["3", "7", "{'Eva': 10}"]


def test_cambiar_un_dato_de_lo_que_llega_a_una_funcion() -> None:
    # Antes «la edad de persona vale…» dentro de una función creaba una variable suelta.
    programa = """
función cumplir con persona:
    suma 1 a la edad de persona

función rebautizar con persona y nuevo:
    el nombre de persona vale nuevo

clase Gato con nombre y edad
fin

ana vale {"nombre": "Ana", "edad": 20}
cumplir con ana
rebautizar con ana y "Anita"
muestra ana
tom es un Gato con "Tom" y 3
cumplir con tom
rebautizar con tom y "Tomás"
muestra "{el nombre de tom} tiene {la edad de tom}"
"""
    assert sale(programa) == ["{'nombre': 'Anita', 'edad': 21}", "Tomás tiene 4"]


def test_el_dato_de_lo_que_llega_no_crea_una_variable() -> None:
    codigo = py("función cumplir con persona:\n    la edad de persona vale 30")
    assert "edad_de_persona" not in codigo
    assert "_es.datos(persona)['edad'] = 30" in codigo


# ---------------------------------------------------------------------------
# Las funciones se llaman como se dicen
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("función mostrar agenda:", "def mostrar_agenda():\n    pass"),
        ("función borrar todo", "def borrar_todo():\n    pass"),
        ("función calcular media con notas:", "def calcular_media(notas):\n    pass"),
        ("función pintar tablero con filas y columnas:", "def pintar_tablero(filas, columnas):\n    pass"),
        ("crea una función llamada sumar todo con lista", "def sumar_todo(lista):\n    pass"),
        # Los artículos no forman parte del nombre.
        ("función mostrar el menú:", "def mostrar_menu():\n    pass"),
        ("función pedir un número:", "def pedir_numero():\n    pass"),
        ("función mostrar las notas con notas:", "def mostrar_notas(notas):\n    pass"),
        # A quién se le hace.
        ("función saludar a alguien:", "def saludar(alguien):\n    pass"),
        ("función avisar al jefe:", "def avisar(jefe):\n    pass"),
        # Lo de siempre sigue igual: lo que va detrás es lo que hace.
        ("función saludar muestra hola", "def saludar():\n    print('hola')"),
        ("función doble de n devuelve n por 2", "def doble(n):\n    return n * 2"),
        ("función sumar con a y b devuelve a más b", "def sumar(a, b):\n    return a + b"),
        ("función mostrar agenda que muestra hola", "def mostrar_agenda():\n    print('hola')"),
        ("función tirar el dado devuelve 4", "def tirar_dado():\n    return 4"),
    ],
)
def test_nombres_de_funcion(frase: str, esperado: str) -> None:
    igual(frase, esperado)


FUNCIONES = """
notas vale [5, 7, 9]

función mostrar notas:
    muestra "Notas: {notas}"

función calcular media con lista:
    devuelve la suma de lista entre la longitud de lista

función borrar todo:
    vacía notas

función saludar a alguien:
    muestra "hola {alguien}"

función sumar puntos con cantidad:
    añade cantidad a notas

función despedirse:
    muestra "adiós"

función pedir un número:
    devuelve 7

función mostrar el menú:
    muestra "1. Jugar"
"""


@pytest.mark.parametrize(
    "frase, esperado",
    [
        # Con su nombre, tal cual.
        ("mostrar notas", "_es.ver(mostrar_notas())"),
        ("borrar todo", "_es.ver(borrar_todo())"),
        ("calcular media con notas", "_es.ver(calcular_media(notas))"),
        ("saludar a Ana", "_es.ver(saludar('Ana'))"),
        ("despedirse", "_es.ver(despedirse())"),
        ("mostrar el menú", "_es.ver(mostrar_menu())"),
        ("mostrar menú", "_es.ver(mostrar_menu())"),
        # Con su verbo, como una orden.
        ("borra todo", "_es.ver(borrar_todo())"),
        ("calcula media con notas", "_es.ver(calcular_media(notas))"),
        ("calcula la media con notas", "_es.ver(calcular_media(notas))"),
        ("saluda a Ana", "_es.ver(saludar('Ana'))"),
        ("saluda Ana", "_es.ver(saludar('Ana'))"),
        ("saluda con Ana", "_es.ver(saludar('Ana'))"),
        ("suma puntos con 5", "_es.ver(sumar_puntos(5))"),
        ("despídete", "_es.ver(despedirse())"),
        ("pide un número", "_es.ver(pedir_numero())"),
        ("muestra el menú", "_es.ver(mostrar_menu())"),
        ("muestra menú", "_es.ver(mostrar_menu())"),
        # Dentro de una cuenta, por su nombre.
        ("muestra calcular media con notas", "print(calcular_media(notas))"),
        ("media vale calcular media con notas", "media = calcular_media(notas)"),
        ("n vale pedir un número", "n = pedir_numero()"),
        ("muestra pedir un número más 1", "print(pedir_numero() + 1)"),
        # Si hay unas notas, «muestra notas» enseña las notas.
        ("muestra notas", "print(notas)"),
        ("muestra las notas", "print(notas)"),
    ],
)
def test_sus_funciones_son_ordenes(frase: str, esperado: str) -> None:
    assert ultima(FUNCIONES + frase) == esperado


def test_sus_funciones_funcionan() -> None:
    programa = (
        FUNCIONES
        + """
mostrar notas
muestra calcula media con notas
suma puntos con 3
muestra notas
saluda a Ana
despídete
borra todo
mostrar notas
"""
    )
    assert sale(programa) == ["Notas: [5, 7, 9]", "calcula media con [5, 7, 9]", "[5, 7, 9, 3]", "hola Ana", "adiós", "Notas: []"]


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("saluda a Ana y a Luis", ["hola Ana", "hola Luis"]),
        ("saluda a Ana, a Luis y a Eva", ["hola Ana", "hola Luis", "hola Eva"]),
        # Solo pide un dato: a cada uno, lo suyo.
        ("saluda a Ana y Luis", ["hola Ana", "hola Luis"]),
        ("saluda a Ana, Luis y Eva", ["hola Ana", "hola Luis", "hola Eva"]),
        ('saluda a "Ana y Luis"', ["hola Ana y Luis"]),
        # Lo que sigue es otra orden.
        ("saluda a Ana y despídete", ["hola Ana", "adiós"]),
        ("saluda a Ana y muestra hola", ["hola Ana", "hola"]),
        ("despídete y saluda a Eva", ["adiós", "hola Eva"]),
        ("muestra hola y despídete", ["hola", "adiós"]),
        ("muestra hola, despídete", ["hola", "adiós"]),
        ("muestra hola. despídete", ["hola", "adiós"]),
        ("despídete. despídete", ["adiós", "adiós"]),
        ("despídete, despídete", ["adiós", "adiós"]),
        ("despídete y luego saluda a Eva", ["adiós", "hola Eva"]),
        ("si notas está vacía: despídete", []),
        ("si 2 es mayor que 1 despídete", ["adiós"]),
        ("repite 2 veces: despídete", ["adiós", "adiós"]),
        # Dos palabras que no son órdenes suyas siguen siendo un texto.
        ("muestra pan y vino", ["pan y vino"]),
    ],
)
def test_varias_ordenes_seguidas(frase: str, esperado: List[str]) -> None:
    assert sale(FUNCIONES + frase) == esperado


def test_una_funcion_que_admite_varios_datos_los_recibe_juntos() -> None:
    programa = """
función presentar a uno y otro:
    muestra "{uno}, te presento a {otro}"

presenta a Ana y Luis
"""
    assert sale(programa) == ["Ana, te presento a Luis"]


def test_sus_funciones_en_la_consola() -> None:
    salida: List[str] = []
    sesion = SesionPython(escribir=salida.append)
    sesion.ejecutar('función saludar a alguien:\n    muestra "hola {alguien}"')
    sesion.ejecutar('función despedirse:\n    muestra "adiós"')
    sesion.ejecutar('función mostrar el menú:\n    muestra "1. Jugar"')
    sesion.ejecutar("saluda a Ana")
    sesion.ejecutar("despídete")
    sesion.ejecutar("muestra el menú")
    sesion.ejecutar("saluda a Eva y a Luis")
    sesion.ejecutar("saluda a Eva y despídete")
    assert salida == ["hola Ana", "adiós", "1. Jugar", "hola Eva", "hola Luis", "hola Eva", "adiós"]


def test_una_palabra_suelta_que_no_existe_sigue_sin_existir() -> None:
    salida = sale("función saludar:\n    muestra hola\nfoo")
    assert "«foo» no existe todavía" in salida[0]


def test_un_verbo_que_ya_es_una_variable_es_la_variable() -> None:
    assert sale('función saludar:\n    muestra "hola"\nsaluda vale 3\nmuestra saluda') == ["3"]


def test_las_lineas_en_python_siguen_valiendo() -> None:
    programa = """
import math
x = math.floor(2.5)
print("Hola. Adiós", x)
"""
    assert sale(programa) == ["Hola. Adiós 2"]


# ---------------------------------------------------------------------------
# Cualquier orden, varias veces
# ---------------------------------------------------------------------------

REPETIR = """
contador vale 0

función saludar:
    muestra "hola"

función avisar a alguien:
    muestra "eh, {alguien}"

clase Perro:
    método ladrar:
        muestra "guau"
    método saltar con altura:
        muestra "salta {altura}"

rex es un Perro
"""


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("saluda 3 veces", ["hola", "hola", "hola"]),
        ("saluda 1 vez", ["hola"]),
        ("avisa a Ana 2 veces", ["eh, Ana", "eh, Ana"]),
        ("avisa a Ana y a Luis 2 veces", ["eh, Ana", "eh, Luis", "eh, Ana", "eh, Luis"]),
        ("muestra hola y avisa a Ana", ["hola", "eh, Ana"]),
        ("rex ladra 2 veces", ["guau", "guau"]),
        ("rex salta 3 2 veces", ["salta 3", "salta 3"]),
        ("suma 1 a contador 5 veces\nmuestra contador", ["5"]),
        ("suma 2 a contador 3 veces y muestra contador", ["6"]),
        ("contador vale 1\nmultiplica contador por 2 3 veces\nmuestra contador", ["8"]),
        ("veces vale 2\nsaluda veces veces", ["hola", "hola"]),
        ("n vale 2\nsaluda n más 1 veces", ["hola", "hola", "hola"]),
        # Lo que ya se decía así sigue igual.
        ("muestra hola 2 veces", ["hola", "hola"]),
        ("repite 2 veces: saluda", ["hola", "hola"]),
        ("2 veces: saluda", ["hola", "hola"]),
        ("contador vale 2\ncontador veces: saluda", ["hola", "hola"]),
    ],
)
def test_una_orden_varias_veces(frase: str, esperado: List[str]) -> None:
    assert sale(REPETIR + frase) == esperado


def test_una_orden_varias_veces_es_un_bucle() -> None:
    assert ultima(REPETIR + "saluda 3 veces").strip() == "_es.ver(saludar())"
    assert "for vuelta in range(1, 4):" in py(REPETIR + "saluda 3 veces")
    assert "for vuelta in range(1, 6):\n    contador += 1" in py(REPETIR + "suma 1 a contador 5 veces")


def test_un_valor_suelto_no_se_repite() -> None:
    with pytest.raises(ErrorEspanol):
        py("2 más 2 3 veces")


# ---------------------------------------------------------------------------
# Nombres con un número detrás
# ---------------------------------------------------------------------------


def test_un_nombre_puede_llevar_un_numero_detras() -> None:
    programa = """
jugador 1 vale "Ana"
jugador 2 vale "Luis"
muestra jugador 1
muestra "Juegan {jugador 1} y {jugador 2}"
si jugador 2 es "Luis": muestra "sí"
"""
    assert sale(programa) == ["Ana", "Juegan Ana y Luis", "sí"]


# ---------------------------------------------------------------------------
# Un programa entero
# ---------------------------------------------------------------------------


def test_la_agenda_de_contactos() -> None:
    programa = """
# Agenda de contactos
teléfonos es un diccionario vacío

función añadir contacto con nombre y teléfono:
    el teléfono de nombre vale teléfono

función buscar con nombre:
    si nombre está en teléfonos:
        devuelve el teléfono de nombre
    devuelve "no lo tengo"

función mostrar agenda:
    si teléfonos está vacío:
        muestra "La agenda está vacía"
        devuelve nada
    para cada nombre y teléfono de teléfonos:
        muestra "{nombre}: {teléfono}"

mostrar agenda
añadir contacto con "Ana" y "600111222"
añadir contacto con "Luis" y "600333444"
mostrar agenda
muestra buscar con "Ana"
muestra buscar con "Pepe"
muestra cuántos hay en teléfonos
quien vale "Luis"
borra quien de teléfonos
muestra las claves de teléfonos
el teléfono de Eva vale "611"
muestra el teléfono de Eva
total vale cuántos hay en teléfonos
muestra "Tengo {total} contactos"
"""
    assert sale(programa) == [
        "La agenda está vacía",
        "Ana: 600111222",
        "Luis: 600333444",
        "600111222",
        "no lo tengo",
        "2",
        "['Ana']",
        "611",
        "Tengo 2 contactos",
    ]
