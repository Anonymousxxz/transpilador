"""Funciones de Python en español telegráfico: largo, suma, máximo, redondear, convertir, ordenar...

Cada caso es una frase y el Python exacto que tiene que salir (se compara
como árbol de sintaxis). También hay frases parecidas que NO deben
entenderse con estas formas y algunos programas que se ejecutan de verdad.
"""

from __future__ import annotations

import ast
from typing import List, Tuple

import pytest

from test_python_es import CTX, correr, traducir


def _normal(codigo: str) -> str:
    try:
        return ast.dump(ast.parse(codigo))
    except SyntaxError:
        return codigo


def _igual(frase: str, esperado: str, ctx: dict = CTX) -> None:
    obtenido = traducir(frase, ctx)
    if obtenido.startswith("_es.ver(") and not esperado.startswith("_es.ver("):
        obtenido = obtenido[len("_es.ver("):-1]
    assert _normal(obtenido) == _normal(esperado), "%r → %r (se esperaba %r)" % (frase, obtenido, esperado)


# ---------------------------------------------------------------------------
# Lo que ya había: largo, suma, máximo, mínimo, media, redondear, convertir...
# ---------------------------------------------------------------------------

BASICAS = [
    ("muestra largo de lista", "print(len(lista))"),
    ("n vale cuántas letras tiene nombre", "n = len(nombre)"),
    ("muestra la longitud de texto", "print(len(texto))"),
    ("muestra cuántos elementos tiene lista", "print(len(lista))"),
    ("muestra la suma de numeros", "print(sum(numeros))"),
    ("muestra la suma de 1, 2 y 3", "print(1 + 2 + 3)"),
    ("muestra suma todos los de lista", "print(sum(lista))"),
    ("muestra el máximo de numeros", "print(max(numeros))"),
    ("muestra el mayor de a y b", "print(max(a, b))"),
    ("muestra el mínimo de numeros", "print(min(numeros))"),
    ("muestra el menor de 3, 1 y 2", "print(min(3, 1, 2))"),
    ("muestra la media de numeros", "print(sum(numeros) / len(numeros))"),
    ("muestra el valor absoluto de -5", "print(abs(-5))"),
    ("muestra x sin signo", "print(abs(x))"),
    ("muestra redondea 3,14159 a 2 decimales", "print(round(3.14159, 2))"),
    ("muestra 2,6 redondeado", "print(round(2.6))"),
    ("muestra 10 entre 3 redondeado", "print(round(10 / 3))"),
    ("muestra entero de 7,9", "print(int(7.9))"),
    ("muestra 7,9 como entero", "print(int(7.9))"),
    ("muestra 5 como decimal", "print(float(5))"),
    ("n vale respuesta como número", "n = _es.numero(respuesta)"),
    ("mensaje vale edad como texto", "mensaje = _es.texto(edad)"),
    ("muestra numeros ordenados", "print(sorted(numeros))"),
    ("muestra numeros de mayor a menor", "print(sorted(numeros, reverse=True))"),
    ("muestra nombre al revés", "print(nombre[::-1])"),
    ("muestra lista al revés", "print(lista[::-1])"),
    ("muestra el tipo de edad", "print(_es.tipo(edad))"),
    ("muestra nombre como lista", "print(list(nombre))"),
    ("muestra lista sin repetidos", "print(set(lista))"),
    ("muestra el mayor de nombre", "print(max(nombre))"),
]


@pytest.mark.parametrize("frase, esperado", BASICAS)
def test_basicas(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Contar, sumar, multiplicar, media, máximo y mínimo
# ---------------------------------------------------------------------------

CONTAR_SUMAR = [
    ("muestra cuántos elementos hay en numeros", "print(len(numeros))"),
    ("cuenta los elementos de lista", "len(lista)"),
    ("muestra cuántos datos tiene lista", "print(len(lista))"),
    ("muestra el número de elementos de lista", "print(len(lista))"),
    ("muestra cuánto mide texto", "print(len(texto))"),
    ("muestra cuántas cifras tiene 2024", "print(len(str(abs(2024))))"),
    ("muestra cuántas cifras tiene n", "print(len(str(abs(n))))"),
    ("muestra la suma de todos los números de lista", "print(sum(lista))"),
    ("muestra suma todas las de lista", "print(sum(lista))"),
    ("muestra numeros sumados", "print(sum(numeros))"),
    ("muestra el total de numeros", "print(sum(numeros))"),
    ("muestra cuánto suman numeros", "print(sum(numeros))"),
    ("muestra cuánto suman 3 y 4", "print(3 + 4)"),
    ("muestra lo que suman numeros", "print(sum(numeros))"),
    ("muestra la suma de los elementos de lista", "print(sum(lista))"),
    ("muestra la suma de los números de lista", "print(sum(lista))"),
    ("muestra la suma de los números", "print(sum(numeros))"),
    ("muestra la suma de d", "print(sum(d.values()))"),
    ("muestra la suma de los números de persona", "print(sum(persona.values()))"),
    ("muestra la media de d", "print(sum(d.values()) / len(d))"),
    ("muestra multiplica todos los de d", "print(math.prod(d.values()))"),
    ("muestra la suma de 1 a 100", "print(sum(range(1, 101)))"),
    ("muestra la suma del 1 al 10", "print(sum(range(1, 11)))"),
    ("muestra la suma de numeros empezando en 100", "print(sum(numeros, 100))"),
    ("muestra multiplica todos los de numeros", "print(math.prod(numeros))"),
    ("muestra numeros multiplicados entre sí", "print(math.prod(numeros))"),
    ("muestra la media de 4, 5 y 9", "print((4 + 5 + 9) / 3)"),
    ("muestra el promedio de numeros", "print(sum(numeros) / len(numeros))"),
    ("muestra el número más alto de numeros", "print(max(numeros))"),
    ("muestra el valor máximo de numeros", "print(max(numeros))"),
    ("muestra el más grande de numeros", "print(max(numeros))"),
    ("muestra el más pequeño de 7, 3 y 5", "print(min(7, 3, 5))"),
    ("muestra el número más bajo de lista", "print(min(lista))"),
    ("muestra la primera en orden alfabético de palabras", "print(min(palabras))"),
    ("muestra el primero alfabéticamente de frutas", "print(min(frutas))"),
    ("muestra la última en orden alfabético de palabras", "print(max(palabras))"),
    ("muestra el máximo de numeros o 0 si está vacía", "print(max(numeros, default=0))"),
    ("muestra el máximo de numeros, o 0 si no hay nada", "print(max(numeros, default=0))"),
    ("muestra el mínimo de lista con 0 por defecto", "print(min(lista, default=0))"),
]


@pytest.mark.parametrize("frase, esperado", CONTAR_SUMAR)
def test_contar_sumar(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# El más largo, el más corto, por valor absoluto...
# ---------------------------------------------------------------------------

EXTREMOS = [
    ("muestra la palabra más larga de palabras", "print(max(palabras, key=len))"),
    ("muestra la palabra más corta de palabras", "print(min(palabras, key=len))"),
    ("muestra la más corta de palabras", "print(min(palabras, key=len))"),
    ("muestra la más larga de frutas", "print(max(frutas, key=len))"),
    ("muestra el nombre más largo de palabras", "print(max(palabras, key=len))"),
    ("muestra la palabra con más letras de palabras", "print(max(palabras, key=len))"),
    ("muestra la palabra de mayor longitud de palabras", "print(max(palabras, key=len))"),
    ("muestra la palabra de menor longitud de palabras", "print(min(palabras, key=len))"),
    ("muestra el mayor de numeros por valor absoluto", "print(max(numeros, key=abs))"),
    ("muestra el mayor de numeros por su valor absoluto", "print(max(numeros, key=abs))"),
    ("muestra el número más cercano a cero de numeros", "print(min(numeros, key=abs))"),
    ("muestra el número más lejano de cero de numeros", "print(max(numeros, key=abs))"),
    (
        "alumnos vale lista vacía\nmejor vale el mayor de alumnos por nota",
        "alumnos = []\nmejor = max(alumnos, key=lambda alumno: _es.dato(alumno, 'nota'))",
    ),
    (
        "alumnos vale lista vacía\npeor vale el menor de alumnos por su nota",
        "alumnos = []\npeor = min(alumnos, key=lambda alumno: _es.dato(alumno, 'nota'))",
    ),
]


@pytest.mark.parametrize("frase, esperado", EXTREMOS)
def test_extremos(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Valor absoluto, redondear a la decena, cociente y resto
# ---------------------------------------------------------------------------

NUMEROS = [
    ("muestra -7 en positivo", "print(abs(-7))"),
    ("muestra la distancia a cero de -3", "print(abs(-3))"),
    ("muestra redondea 1234 a la decena", "print(round(1234, -1))"),
    ("muestra redondea 1234 a las decenas", "print(round(1234, -1))"),
    ("muestra 1234 redondeado a la centena", "print(round(1234, -2))"),
    ("muestra redondea 1234 al millar", "print(round(1234, -3))"),
    ("muestra redondea 2,567 a la décima", "print(round(2.567, 1))"),
    ("muestra redondea 3,14159 a la centésima", "print(round(3.14159, 2))"),
    ("muestra el cociente y el resto de 17 entre 5", "print(divmod(17, 5))"),
    ("muestra cociente y resto de 17 entre 5", "print(divmod(17, 5))"),
    ("muestra la división entera y el resto de 20 entre 6", "print(divmod(20, 6))"),
    ("muestra la división con resto de 20 entre 6", "print(divmod(20, 6))"),
    ("muestra cociente con resto al dividir 17 entre 5", "print(divmod(17, 5))"),
    ("x vale el cociente y el resto de a entre b", "x = divmod(a, b)"),
    ("c, r valen 17 entre 5 con resto", "c, r = divmod(17, 5)"),
    ("muestra divide 17 entre 5 con resto", "print(divmod(17, 5))"),
]


@pytest.mark.parametrize("frase, esperado", NUMEROS)
def test_numeros(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Binario, octal y hexadecimal (ida y vuelta) y verdadero o falso
# ---------------------------------------------------------------------------

BASES = [
    ("muestra 5 en binario", "print(format(5, 'b'))"),
    ("muestra n en binario con 8 cifras", "print(format(n, '08b'))"),
    ("muestra 5 en binario con 4 bits", "print(format(5, '04b'))"),
    ("muestra el binario de 10", "print(format(10, 'b'))"),
    ("muestra 10 pasado a binario", "print(format(10, 'b'))"),
    ("muestra 8 en octal", "print(format(8, 'o'))"),
    ("muestra 255 en hexadecimal", "print(format(255, 'x'))"),
    ("muestra el hexadecimal de 255", "print(format(255, 'x'))"),
    ("muestra convierte 10 a hexadecimal", "print(format(10, 'x'))"),
    ("muestra el número del binario 101", "print(int('101', 2))"),
    ("muestra el decimal del binario 101", "print(int('101', 2))"),
    ("muestra 1111 de binario a decimal", "print(int('1111', 2))"),
    ("muestra el número binario 101 en decimal", "print(int('101', 2))"),
    ("muestra convierte el binario 101 a decimal", "print(int('101', 2))"),
    ("n vale el número del binario respuesta", "n = int(respuesta, 2)"),
    ("muestra el número del octal 17", "print(int('17', 8))"),
    ("muestra el número del hexadecimal ff", "print(int('ff', 16))"),
    ("muestra ff de hexadecimal a número", "print(int('ff', 16))"),
    ("muestra el número hexadecimal ff en decimal", "print(int('ff', 16))"),
    ("muestra x como verdadero o falso", "print(bool(x))"),
    ("muestra x como booleano", "print(bool(x))"),
    ("muestra lista vacía como verdadero o falso", "print(bool([]))"),
    ("muestra el valor de verdad de texto", "print(bool(texto))"),
    ("muestra convierte 7,9 a entero", "print(int(7.9))"),
    ("muestra 7,9 pasado a entero", "print(int(7.9))"),
    ("muestra convierte 5 a decimal", "print(float(5))"),
]


@pytest.mark.parametrize("frase, esperado", BASES)
def test_bases(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Ordenar: por largo, por valor absoluto, sin mirar mayúsculas, por un dato
# ---------------------------------------------------------------------------

ORDENAR = [
    ("muestra frutas en orden alfabético", "print(sorted(frutas))"),
    ("muestra frutas ordenadas alfabéticamente", "print(sorted(frutas))"),
    ("muestra numeros en orden descendente", "print(sorted(numeros, reverse=True))"),
    ("muestra numeros de más a menos", "print(sorted(numeros, reverse=True))"),
    ("muestra numeros ordenados en orden inverso", "print(sorted(numeros, reverse=True))"),
    ("muestra lista ordenada al revés", "print(sorted(lista, reverse=True))"),
    ("muestra lista en orden inverso", "print(lista[::-1])"),
    ("muestra palabras ordenadas por largo", "print(sorted(palabras, key=len))"),
    ("muestra palabras ordenadas por longitud", "print(sorted(palabras, key=len))"),
    ("muestra palabras ordenadas por su largo", "print(sorted(palabras, key=len))"),
    ("muestra palabras ordenadas por número de letras", "print(sorted(palabras, key=len))"),
    ("muestra palabras ordenadas de menor a mayor por largo", "print(sorted(palabras, key=len))"),
    ("muestra numeros ordenados por valor absoluto", "print(sorted(numeros, key=abs))"),
    ("muestra frutas de la más corta a la más larga", "print(sorted(frutas, key=len))"),
    ("muestra palabras del más corto al más largo", "print(sorted(palabras, key=len))"),
    ("muestra palabras ordenadas por largo de mayor a menor", "print(sorted(palabras, key=len, reverse=True))"),
    ("muestra palabras ordenadas de mayor a menor por largo", "print(sorted(palabras, key=len, reverse=True))"),
    ("muestra frutas de la más larga a la más corta", "print(sorted(frutas, key=len, reverse=True))"),
    ("muestra palabras ordenadas sin mirar mayúsculas", "print(sorted(palabras, key=str.lower))"),
    ("ordena palabras por largo", "palabras.sort(key=len)"),
    ("ordena por largo palabras", "palabras.sort(key=len)"),
    ("ordena palabras según su largo", "palabras.sort(key=len)"),
    ("ordena numeros por valor absoluto", "numeros.sort(key=abs)"),
    ("ordena palabras por largo de mayor a menor", "palabras.sort(key=len, reverse=True)"),
    ("ordena palabras de la más larga a la más corta", "palabras.sort(key=len, reverse=True)"),
    ("ordena palabras sin mirar mayúsculas", "palabras.sort(key=str.lower)"),
    (
        "alumnos vale lista vacía\nordena alumnos por nota",
        "alumnos = []\nalumnos.sort(key=lambda alumno: _es.dato(alumno, 'nota'))",
    ),
    (
        "alumnos vale lista vacía\nordena alumnos por nota de mayor a menor",
        "alumnos = []\nalumnos.sort(key=lambda alumno: _es.dato(alumno, 'nota'), reverse=True)",
    ),
    (
        "alumnos vale lista vacía\nmuestra alumnos ordenados por nota",
        "alumnos = []\nprint(sorted(alumnos, key=lambda alumno: _es.dato(alumno, 'nota')))",
    ),
]


@pytest.mark.parametrize("frase, esperado", ORDENAR)
def test_ordenar(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Numerar, emparejar, funciones sin nombre y aplicar una función a cada uno
# ---------------------------------------------------------------------------

FUNCIONES = [
    ("x vale lista numerada", "x = list(enumerate(lista, 1))"),
    ("muestra numera frutas", "print(list(enumerate(frutas, 1)))"),
    ("muestra frutas con su posición", "print(list(enumerate(frutas, 1)))"),
    ("muestra frutas numeradas desde 0", "print(list(enumerate(frutas)))"),
    ("muestra frutas numeradas empezando en 5", "print(list(enumerate(frutas, 5)))"),
    ("muestra empareja lista y numeros", "print(list(zip(lista, numeros)))"),
    ("muestra empareja frutas, lista y numeros", "print(list(zip(frutas, lista, numeros)))"),
    ("parejas vale frutas emparejadas con numeros", "parejas = list(zip(frutas, numeros))"),
    ("muestra lista y numeros emparejados", "print(list(zip(lista, numeros)))"),
    ("doble vale una función que recibe x y devuelve x por 2", "doble = lambda x: x * 2"),
    ("doble vale función de x: x por 2", "doble = lambda x: x * 2"),
    ("doble vale función de x que devuelve x más 1", "doble = lambda x: x + 1"),
    ("operacion vale función de a y b que devuelve a por b", "operacion = lambda a, b: a * b"),
    (
        "area vale una función que recibe base y altura y devuelve base por altura entre 2",
        "area = lambda base, altura: base * altura / 2",
    ),
    ("cuadrado vale función de lado: lado por lado", "cuadrado = lambda lado: lado * lado"),
    ("cinco vale una función que no recibe nada y devuelve 5", "cinco = lambda: 5"),
    ("saludo vale función de alguien que devuelve hola alguien", "saludo = lambda alguien: f'hola {_es.texto(alguien)}'"),
    ("es_par vale función de n: n es par", "es_par = lambda n: n % 2 == 0"),
    ("muestra aplica doble a cada elemento de lista", "print([doble(elemento) for elemento in lista])"),
    ("dobles vale aplica doble a numeros", "dobles = [doble(numero) for numero in numeros]"),
    ("muestra aplica doble a todos los números de numeros", "print([doble(numero) for numero in numeros])"),
    ("muestra numeros pasados por doble", "print([doble(numero) for numero in numeros])"),
    ("muestra aplica largo a cada palabra de palabras", "print([len(palabra) for palabra in palabras])"),
    ("muestra de qué tipo es precio", "print(_es.tipo(precio))"),
    ("muestra nombre invertido", "print(nombre[::-1])"),
    ("muestra lista dada la vuelta", "print(lista[::-1])"),
]


@pytest.mark.parametrize("frase, esperado", FUNCIONES)
def test_funciones(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Frases parecidas que no son de estas funciones
# ---------------------------------------------------------------------------

# Se quedan como texto o las entiende otra parte del diccionario.
NO_CAPTURADAS = [
    ("muestra el máximo de 5", "print('el máximo de 5')"),
    ("muestra la suma de 5", "print('la suma de 5')"),
    ("muestra lista y numeros", "print(lista, numeros)"),
    ("muestra nombre y edad", "print(nombre, edad)"),
    ("muestra hola y adiós", "print('hola y adiós')"),
    ("muestra 5 más largo de lista", "print(5 + len(lista))"),
    ("muestra el cociente de 17 entre 5", "print(17 // 5)"),
    ("muestra el resto de 17 entre 5", "print(17 % 5)"),
    ("muestra 17 entre 5", "print(17 / 5)"),
    ("ordena numeros", "numeros.sort()"),
    ("ordena palabras por orden", "palabras.sort()"),
    ("muestra palabras ordenadas", "print(sorted(palabras))"),
    ("muestra cuántos 2 hay en lista", "print(lista.count(2))"),
    ("muestra el primero de lista", "print(lista[0])"),
    ("muestra la suma de los valores de d", "print(sum(list(d.values())))"),
    ("muestra el último de lista", "print(lista[-1])"),
    ("muestra numeros en orden", "print(f'{_es.texto(numeros)} en orden')"),
    ("muestra la palabra más larga", "print('la palabra más larga')"),
    ("muestra el binario", "print('el binario')"),
    ("muestra la función", "print('la función')"),
    ("muestra 5 como verdadero", "print('5 como verdadero')"),
    ("muestra numeros emparejados", "print(f'{_es.texto(numeros)} emparejados')"),
    ("muestra empareja lista", "print(f'empareja {_es.texto(lista)}')"),
    ("muestra numeros ordenados de verdad", "print(f'{_es.texto(numeros)} ordenados de verdad')"),
    ("muestra el mayor de numeros de siempre", "print(f'el mayor de {_es.texto(numeros)} de siempre')"),
]


@pytest.mark.parametrize("frase, esperado", NO_CAPTURADAS)
def test_no_capturadas(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# Frases de otras partes: basta con que estas funciones no se las queden.
DE_OTROS: List[Tuple[str, str]] = [
    ("muestra cuántas cifras tiene texto", "len(str(abs("),  # contar dígitos de un texto
    ("muestra la media aritmética de numeros", "sum(numeros) / len(numeros)"),  # statistics
    ("recorre lista numerada", "list(enumerate("),  # el bucle numerado
    ("muestra el producto de numeros", "*"),  # math.prod de los módulos
]


@pytest.mark.parametrize("frase, prohibido", DE_OTROS)
def test_de_otros(frase: str, prohibido: str) -> None:
    obtenido = traducir(frase)
    assert prohibido not in obtenido, "%r → %r" % (frase, obtenido)


def test_funcion_sin_nombre_acaba_donde_debe() -> None:
    # El cuerpo de la función no se come lo que va detrás («a numeros»).
    _igual("muestra aplica función de x: x por 2 a numeros", "print([(lambda x: x * 2)(numero) for numero in numeros])")


@pytest.mark.parametrize(
    "frase",
    [frase for frase, _ in CONTAR_SUMAR + EXTREMOS + NUMEROS + BASES + ORDENAR + FUNCIONES],
)
def test_python_38(frase: str) -> None:
    """Lo que sale se puede leer con la sintaxis de Python 3.8."""
    ast.parse(traducir(frase), feature_version=(3, 8))


# ---------------------------------------------------------------------------
# Programas que se ejecutan
# ---------------------------------------------------------------------------


def test_programa_basico() -> None:
    programa = """
numeros vale 4, 8 y 6
muestra la suma de numeros
muestra el máximo de numeros
muestra la media de numeros
muestra numeros ordenados
"""
    assert correr(programa) == ["18", "8", "6", "[4, 6, 8]"]


def test_programa_cociente_y_resto() -> None:
    programa = """
c, r valen 17 entre 5 con resto
muestra c
muestra r
muestra el cociente y el resto de 17 entre 5
"""
    assert correr(programa) == ["3", "2", "(3, 2)"]


def test_programa_bases() -> None:
    programa = """
muestra 5 en binario
muestra 5 en binario con 8 cifras
muestra 255 en hexadecimal
muestra 8 en octal
muestra el número del hexadecimal ff
muestra 1111 de binario a decimal
respuesta vale '101'
muestra el número del binario respuesta
"""
    assert correr(programa) == ["101", "00000101", "ff", "10", "255", "15", "5"]


def test_programa_funcion_sin_nombre() -> None:
    programa = """
doble vale función de x: x por 2
muestra doble de 21
numeros vale 1, 2 y 3
muestra aplica doble a numeros
muestra numeros pasados por doble
area vale una función que recibe base y altura y devuelve base por altura entre 2
muestra area de 6 y 4
cinco vale una función que no recibe nada y devuelve 5
muestra cinco()
"""
    assert correr(programa) == ["42", "[2, 4, 6]", "[2, 4, 6]", "12", "5"]


def test_programa_numerar_y_emparejar() -> None:
    programa = """
frutas vale pera, uva y kiwi
muestra frutas numeradas
numeros vale 1, 2 y 3
muestra empareja frutas y numeros
"""
    assert correr(programa) == [
        "[(1, 'pera'), (2, 'uva'), (3, 'kiwi')]",
        "[('pera', 1), ('uva', 2), ('kiwi', 3)]",
    ]


def test_programa_redondear_y_vacios() -> None:
    programa = """
muestra redondea 1234 a la decena
muestra 1234 redondeado a la centena
muestra redondea 3,14159 a la centésima
vacia vale lista vacía
muestra el máximo de vacia o 0 si está vacía
muestra la suma de 1 a 100
muestra la media de 4, 5 y 9
muestra lista vacía como verdadero o falso
muestra 3 como verdadero o falso
"""
    assert correr(programa) == ["1230", "1200", "3,14", "0", "5050", "6", "falso", "verdadero"]


def test_programa_producto_y_suma_desde() -> None:
    programa = """
numeros vale 2, 3 y 4
muestra multiplica todos los de numeros
muestra numeros multiplicados entre sí
muestra la suma de numeros empezando en 100
"""
    assert correr(programa) == ["24", "24", "109"]


def test_programa_diccionario() -> None:
    # De un diccionario se suman los valores, no las claves.
    programa = """
precios vale {'pan': 1, 'leche': 2, 'huevos': 3}
muestra la suma de precios
muestra la media de precios
muestra multiplica todos los de precios
"""
    assert correr(programa) == ["6", "2", "6"]


def test_programa_por_largo() -> None:
    programa = """
palabras vale casa, elefante y sol
muestra la palabra más larga de palabras
muestra la palabra más corta de palabras
muestra palabras ordenadas por largo
muestra aplica largo a cada palabra de palabras
ordena palabras por largo de mayor a menor
muestra palabras
"""
    assert correr(programa) == [
        "elefante",
        "sol",
        "['sol', 'casa', 'elefante']",
        "[4, 8, 3]",
        "['elefante', 'casa', 'sol']",
    ]


def test_programa_valor_absoluto_y_cifras() -> None:
    programa = """
numeros vale -8, 3 y 5
muestra el mayor de numeros por valor absoluto
muestra el número más cercano a cero de numeros
muestra -7 en positivo
muestra cuántas cifras tiene -2024
"""
    assert correr(programa) == ["-8", "3", "7", "4"]


def test_programa_sin_mirar_mayusculas() -> None:
    programa = """
palabras vale Pera, manzana y Uva
muestra palabras ordenadas sin mirar mayúsculas
muestra palabras ordenadas
"""
    assert correr(programa) == ["['manzana', 'Pera', 'Uva']", "['Pera', 'Uva', 'manzana']"]


def test_programa_ordenar_por_un_dato() -> None:
    programa = """
ana vale {'nombre': 'Ana', 'nota': 8}
luis vale {'nombre': 'Luis', 'nota': 6}
eva vale {'nombre': 'Eva', 'nota': 9}
alumnos vale ana, luis y eva
ordena alumnos por su nota
muestra el mayor de alumnos por nota
muestra el menor de alumnos por nota
muestra alumnos ordenados por nota de mayor a menor
"""
    salida = correr(programa)
    assert salida[0] == "{'nombre': 'Eva', 'nota': 9}"
    assert salida[1] == "{'nombre': 'Luis', 'nota': 6}"
    assert salida[2].index("Eva") < salida[2].index("Ana") < salida[2].index("Luis")
