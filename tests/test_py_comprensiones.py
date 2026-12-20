"""Python en español: listas con una regla (comprensiones, alguno, todos, cuántos...).

Cada caso es una frase como la escribiría una persona y el Python exacto que
tiene que salir (comparado como árbol, sin las importaciones). También hay
frases parecidas que NO son de esta área (no se las pueden quedar estas formas)
y programas cortos que se ejecutan para ver lo que enseñan.
"""

from __future__ import annotations

import pytest

from test_python_es import CTX, _normal, correr, traducir


def _igual(frase: str, esperado: str, ctx: dict = CTX) -> None:
    obtenido = traducir(frase, ctx)
    assert _normal(obtenido) == _normal(esperado), "%r\n  espera:  %s\n  obtiene: %s" % (frase, esperado, obtenido)


def _si(condicion: str, cuerpo: str = "print('sí')") -> str:
    return "if %s:\n    %s" % (condicion, cuerpo)


# ---------------------------------------------------------------------------
# Sacar los que cumplen una regla
# ---------------------------------------------------------------------------

FILTROS = [
    # Con el nombre de las cosas: «los elementos de lista…»
    ("muestra los elementos de lista mayores que 1", "print([elemento for elemento in lista if elemento > 1])"),
    ("muestra los elementos de lista que son mayores que 1", "print([elemento for elemento in lista if elemento > 1])"),
    ("muestra los elementos de lista que sean mayores que 1", "print([elemento for elemento in lista if elemento > 1])"),
    ("muestra los elementos de lista mayores o iguales que 2", "print([elemento for elemento in lista if elemento >= 2])"),
    ("muestra los elementos de lista distintos de 2", "print([elemento for elemento in lista if elemento != 2])"),
    ("muestra los elementos de lista iguales a 2", "print([elemento for elemento in lista if elemento == 2])"),
    ("muestra los elementos de lista que no son 2", "print([elemento for elemento in lista if elemento != 2])"),
    ("muestra los elementos de lista que están entre 1 y 2", "print([elemento for elemento in lista if 1 <= elemento <= 2])"),
    ("muestra los números de lista que están en numeros", "print([numero for numero in lista if numero in numeros])"),
    ("muestra los elementos de lista que no están en numeros", "print([elemento for elemento in lista if elemento not in numeros])"),
    ("muestra los elementos de lista divisibles entre 3", "print([elemento for elemento in lista if elemento % 3 == 0])"),
    ("muestra los números de numeros que sean múltiplos de 3", "print([numero for numero in numeros if numero % 3 == 0])"),
    ("muestra los números de numeros que no son múltiplos de 2", "print([numero for numero in numeros if numero % 2 != 0])"),
    # «mayores de 4», «menores de 5» (con un número detrás)
    ("muestra los números de numeros menores de 5", "print([numero for numero in numeros if numero < 5])"),
    ("muestra los números de numeros que son mayores de 4", "print([numero for numero in numeros if numero > 4])"),
    ("muestra los mayores de 4 de numeros", "print([numero for numero in numeros if numero > 4])"),
    (
        "grandes vale los números de numeros mayores que 4 y menores que 6",
        "grandes = [numero for numero in numeros if numero > 4 and numero < 6]",
    ),
    (
        "muestra los elementos de lista mayores que 1 o menores que 0",
        "print([elemento for elemento in lista if elemento > 1 or elemento < 0])",
    ),
    (
        "muestra los elementos de lista que sean pares y mayores que 1",
        "print([elemento for elemento in lista if elemento % 2 == 0 and elemento > 1])",
    ),
    # Textos
    ("muestra las palabras de palabras que empiezan por h", "print([palabra for palabra in palabras if palabra.startswith('h')])"),
    ("muestra las palabras de palabras que terminan en s", "print([palabra for palabra in palabras if palabra.endswith('s')])"),
    ("muestra las palabras de palabras que contienen la letra a", "print([palabra for palabra in palabras if 'a' in palabra])"),
    ("muestra las palabras de palabras con la letra o", "print([palabra for palabra in palabras if 'o' in palabra])"),
    ("muestra las frutas de frutas con más de 3 letras", "print([fruta for fruta in frutas if len(fruta) > 3])"),
    ("muestra las palabras de palabras de 4 letras", "print([palabra for palabra in palabras if len(palabra) == 4])"),
    ("muestra las palabras de palabras con al menos 4 letras", "print([palabra for palabra in palabras if len(palabra) >= 4])"),
    ("muestra las letras de nombre que son vocales", "print([letra for letra in nombre if letra.lower() in 'aeiouáéíóúü'])"),
    # Algo de cada uno: «cuyo largo…», «con un largo…», «sin…»
    ("muestra las palabras de palabras cuyo largo es mayor que 3", "print([palabra for palabra in palabras if len(palabra) > 3])"),
    ("muestra las palabras de palabras con un largo mayor que 3", "print([palabra for palabra in palabras if len(palabra) > 3])"),
    ("muestra las frutas de frutas cuya primera letra es p", "print([fruta for fruta in frutas if fruta[0] == 'p'])"),
    ("muestra las palabras de palabras cuya inicial es h", "print([palabra for palabra in palabras if palabra[0] == 'h'])"),
    ("muestra las palabras de palabras sin la letra a", "print([palabra for palabra in palabras if 'a' not in palabra])"),
    # Sin nombre: «los de lista…»
    ("muestra los de lista mayores que 1", "print([elemento for elemento in lista if elemento > 1])"),
    ("muestra los de numeros que no son pares", "print([numero for numero in numeros if numero % 2 != 0])"),
    # Con la regla delante: «los pares de lista»
    ("muestra los pares de lista", "print([elemento for elemento in lista if elemento % 2 == 0])"),
    ("muestra los impares de numeros", "print([numero for numero in numeros if numero % 2 != 0])"),
    ("muestra los números pares de numeros", "print([numero for numero in numeros if numero % 2 == 0])"),
    ("muestra los mayores que 1 de lista", "print([elemento for elemento in lista if elemento > 1])"),
    ("muestra los positivos de lista", "print([elemento for elemento in lista if elemento > 0])"),
    ("muestra los negativos de lista", "print([elemento for elemento in lista if elemento < 0])"),
    ("muestra los múltiplos de 3 de lista", "print([elemento for elemento in lista if elemento % 3 == 0])"),
    ("muestra las vocales de nombre", "print([letra for letra in nombre if letra.lower() in 'aeiouáéíóúü'])"),
    ("muestra los pares de lista mayores que 1", "print([elemento for elemento in lista if elemento % 2 == 0 and elemento > 1])"),
    # Con números seguidos
    ("muestra los pares del 1 al 10", "print([numero for numero in range(1, 11) if numero % 2 == 0])"),
    ("muestra los impares entre 1 y 9", "print([numero for numero in range(1, 10) if numero % 2 != 0])"),
    ("muestra los números pares del 1 al 10", "print([numero for numero in range(1, 11) if numero % 2 == 0])"),
    ("muestra los números impares de 1 a 9", "print([numero for numero in range(1, 10) if numero % 2 != 0])"),
    ("muestra los números del 1 al 10 que son pares", "print([numero for numero in range(1, 11) if numero % 2 == 0])"),
    # La regla justo detrás de la lista
    ("muestra numeros mayores que 4", "print([numero for numero in numeros if numero > 4])"),
    ("muestra frutas con más de 3 letras", "print([fruta for fruta in frutas if len(fruta) > 3])"),
    ("muestra las frutas con más de 3 letras", "print([fruta for fruta in frutas if len(fruta) > 3])"),
    ("muestra la suma de numeros pares", "print(sum([numero for numero in numeros if numero % 2 == 0]))"),
]


@pytest.mark.parametrize("frase, esperado", FILTROS)
def test_filtros(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Hacer algo con cada elemento
# ---------------------------------------------------------------------------

CAMBIOS = [
    ("muestra el doble de cada número de numeros", "print([numero * 2 for numero in numeros])"),
    ("muestra doble de cada número de numeros", "print([numero * 2 for numero in numeros])"),
    ("largos vale la longitud de cada palabra de palabras", "largos = [len(palabra) for palabra in palabras]"),
    ("muestra largo de cada palabra de palabras", "print([len(palabra) for palabra in palabras])"),
    ("muestra el cuadrado de cada elemento de lista", "print([elemento ** 2 for elemento in lista])"),
    ("muestra la mitad de cada número de numeros", "print([numero / 2 for numero in numeros])"),
    ("muestra la primera letra de cada palabra de palabras", "print([palabra[0] for palabra in palabras])"),
    ("muestra el largo de cada fruta de frutas", "print([len(fruta) for fruta in frutas])"),
    ("muestra el doble de cada número de numeros mayor que 4", "print([numero * 2 for numero in numeros if numero > 4])"),
    # La regla detrás: «cada elemento de lista por 2»
    ("muestra cada elemento de lista por 2", "print([elemento * 2 for elemento in lista])"),
    ("muestra cada uno de lista por 10", "print([elemento * 10 for elemento in lista])"),
    ("muestra cada elemento de lista multiplicado por 3", "print([elemento * 3 for elemento in lista])"),
    ("muestra cada número de numeros al cuadrado", "print([numero ** 2 for numero in numeros])"),
    ("muestra cada número de numeros más 1", "print([numero + 1 for numero in numeros])"),
    ("muestra cada palabra de palabras en mayúsculas", "print([palabra.upper() for palabra in palabras])"),
    ("muestra cada fruta de frutas en mayúsculas", "print([fruta.upper() for fruta in frutas])"),
    ("muestra los elementos de lista por 2", "print([elemento * 2 for elemento in lista])"),
    ("muestra las palabras de palabras en mayúsculas", "print([palabra.upper() for palabra in palabras])"),
    # En plural: «los cuadrados de lista»
    ("muestra los cuadrados de lista", "print([elemento ** 2 for elemento in lista])"),
    ("muestra los dobles de numeros", "print([numero * 2 for numero in numeros])"),
    ("muestra los triples de lista", "print([elemento * 3 for elemento in lista])"),
    ("muestra las mitades de numeros", "print([numero / 2 for numero in numeros])"),
    ("muestra las raíces cuadradas de numeros", "print([math.sqrt(numero) for numero in numeros])"),
    ("muestra los valores absolutos de lista", "print([abs(elemento) for elemento in lista])"),
    ("muestra las longitudes de palabras", "print([len(palabra) for palabra in palabras])"),
    ("muestra los largos de palabras", "print([len(palabra) for palabra in palabras])"),
    ("muestra las primeras letras de palabras", "print([palabra[0] for palabra in palabras])"),
    ("muestra cuadrados de lista", "print([elemento ** 2 for elemento in lista])"),
    ("muestra dobles de numeros", "print([numero * 2 for numero in numeros])"),
    # Con números seguidos
    ("muestra el cuadrado de cada número del 1 al 10", "print([numero ** 2 for numero in range(1, 11)])"),
    ("muestra el doble de cada número de 1 a 5", "print([numero * 2 for numero in range(1, 6)])"),
    ("muestra cada número del 1 al 5 al cuadrado", "print([numero ** 2 for numero in range(1, 6)])"),
    ("muestra cada número de 1 a 3 por 10", "print([numero * 10 for numero in range(1, 4)])"),
    ("muestra los cuadrados del 1 al 5", "print([numero ** 2 for numero in range(1, 6)])"),
    ("muestra la suma de los cuadrados de 1 a 3", "print(sum([numero ** 2 for numero in range(1, 4)]))"),
    ("muestra cada número de numeros entre 2", "print([numero / 2 for numero in numeros])"),
    # Las dos cosas
    ("muestra los cuadrados de los pares de lista", "print([elemento ** 2 for elemento in lista if elemento % 2 == 0])"),
    ("muestra la suma de los cuadrados de lista", "print(sum([elemento ** 2 for elemento in lista]))"),
    ("muestra el máximo de los cuadrados de numeros", "print(max([numero ** 2 for numero in numeros]))"),
    ("muestra el mínimo de los números de numeros mayores que 4", "print(min([numero for numero in numeros if numero > 4]))"),
    ("muestra la longitud de los pares de lista", "print(len([elemento for elemento in lista if elemento % 2 == 0]))"),
    ("muestra la suma del doble de cada número de numeros", "print(sum([numero * 2 for numero in numeros]))"),
]


@pytest.mark.parametrize("frase, esperado", CAMBIOS)
def test_cambiar_cada_elemento(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


def test_funcion_propia_con_cada_elemento() -> None:
    _igual(
        "define doble con x: devuelve x por 2\nmuestra doble de cada número de numeros",
        "def doble(x):\n    return x * 2\nprint([doble(numero) for numero in numeros])",
    )


DICCIONARIOS = [
    ("muestra cada palabra de palabras con su largo", "print({palabra: len(palabra) for palabra in palabras})"),
    ("muestra cada fruta de frutas con su longitud", "print({fruta: len(fruta) for fruta in frutas})"),
    ("muestra cada número de numeros y su cuadrado", "print({numero: numero ** 2 for numero in numeros})"),
    ("dobles vale los números de numeros con su doble", "dobles = {numero: numero * 2 for numero in numeros}"),
    ("muestra las palabras de palabras con su número de letras", "print({palabra: len(palabra) for palabra in palabras})"),
]


@pytest.mark.parametrize("frase, esperado", DICCIONARIOS)
def test_diccionarios(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Alguno, todos, ninguno
# ---------------------------------------------------------------------------

CUANTIFICADORES = [
    ("si algún número de numeros es mayor que 5 muestra sí", _si("any(numero > 5 for numero in numeros)")),
    ("si algún número de numeros es mayor de 5 muestra sí", _si("any(numero > 5 for numero in numeros)")),
    ("si todos los números de numeros son mayores de 0 muestra sí", _si("all(numero > 0 for numero in numeros)")),
    ("si alguna palabra de palabras empieza por h muestra sí", _si("any(palabra.startswith('h') for palabra in palabras)")),
    ("si alguno de lista es negativo muestra sí", _si("any(elemento < 0 for elemento in lista)")),
    ("si alguno de numeros es par muestra sí", _si("any(numero % 2 == 0 for numero in numeros)")),
    ("si todos los números de numeros son mayores que 3 muestra sí", _si("all(numero > 3 for numero in numeros)")),
    ("si todos los elementos de lista son menores que 10 muestra sí", _si("all(elemento < 10 for elemento in lista)")),
    ("si todas las palabras de palabras tienen más de 3 letras muestra sí", _si("all(len(palabra) > 3 for palabra in palabras)")),
    ("si todos los de lista son positivos muestra sí", _si("all(elemento > 0 for elemento in lista)")),
    ("si cada número de numeros es positivo muestra sí", _si("all(numero > 0 for numero in numeros)")),
    ("si ningún número de numeros es negativo muestra sí", _si("not any(numero < 0 for numero in numeros)")),
    ("si ninguna fruta de frutas empieza por z muestra sí", _si("not any(fruta.startswith('z') for fruta in frutas)")),
    ("si ninguno de lista es negativo muestra sí", _si("not any(elemento < 0 for elemento in lista)")),
    ("si alguno de los números de numeros es par muestra sí", _si("any(numero % 2 == 0 for numero in numeros)")),
    ("si ninguno de los elementos de lista es negativo muestra sí", _si("not any(elemento < 0 for elemento in lista)")),
    ("si hay algún negativo en lista muestra sí", _si("any(elemento < 0 for elemento in lista)")),
    ("si hay algún par en lista muestra sí", _si("any(elemento % 2 == 0 for elemento in lista)")),
    ("si hay algún número mayor que 5 en numeros muestra sí", _si("any(numero > 5 for numero in numeros)")),
    ("si hay alguna palabra que empieza por h en palabras muestra sí", _si("any(palabra.startswith('h') for palabra in palabras)")),
    ("si no hay ningún negativo en lista muestra sí", _si("not any(elemento < 0 for elemento in lista)")),
    ("x vale algún número de numeros es mayor que 5", "x = any(numero > 5 for numero in numeros)"),
    # Con números seguidos
    ("si algún número del 1 al 10 es mayor que 5 muestra sí", _si("any(numero > 5 for numero in range(1, 11))")),
    ("si todos los números del 1 al 5 son positivos muestra sí", _si("all(numero > 0 for numero in range(1, 6))")),
    ("si cada número del 1 al 5 es positivo muestra sí", _si("all(numero > 0 for numero in range(1, 6))")),
    ("si ningún número del 1 al 5 es negativo muestra sí", _si("not any(numero < 0 for numero in range(1, 6))")),
    (
        "mientras alguno de lista sea negativo: quita 1 de lista",
        "while any(elemento < 0 for elemento in lista):\n    lista.remove(1)",
    ),
    # La regla acaba donde empieza otra condición con su propio sujeto.
    ("si alguno de lista es mayor que x y x es par muestra sí", _si("any(elemento > x for elemento in lista) and x % 2 == 0")),
    (
        "si todos los de lista son positivos y ninguno de numeros es negativo muestra sí",
        _si("all(elemento > 0 for elemento in lista) and not any(numero < 0 for numero in numeros)"),
    ),
]


@pytest.mark.parametrize("frase, esperado", CUANTIFICADORES)
def test_alguno_todos_ninguno(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Contar los que cumplen una regla
# ---------------------------------------------------------------------------

CONTAR = [
    ("muestra cuántos de lista son mayores que 1", "print(sum(1 for elemento in lista if elemento > 1))"),
    ("muestra cuántos números de numeros son pares", "print(sum(1 for numero in numeros if numero % 2 == 0))"),
    ("muestra cuántos elementos de lista son mayores que 1", "print(sum(1 for elemento in lista if elemento > 1))"),
    ("muestra cuántas palabras de palabras empiezan por h", "print(sum(1 for palabra in palabras if palabra.startswith('h')))"),
    ("muestra cuántos pares hay en lista", "print(sum(1 for elemento in lista if elemento % 2 == 0))"),
    ("muestra cuántos pares tiene lista", "print(sum(1 for elemento in lista if elemento % 2 == 0))"),
    ("muestra cuántos números pares hay en numeros", "print(sum(1 for numero in numeros if numero % 2 == 0))"),
    ("muestra cuántos positivos hay en lista", "print(sum(1 for elemento in lista if elemento > 0))"),
    ("muestra el número de impares de numeros", "print(sum(1 for numero in numeros if numero % 2 != 0))"),
    ("muestra la cantidad de pares de lista", "print(sum(1 for elemento in lista if elemento % 2 == 0))"),
    ("cuenta los pares de lista", "_es.ver(sum(1 for elemento in lista if elemento % 2 == 0))"),
    ("muestra cuenta los pares de lista", "print(sum(1 for elemento in lista if elemento % 2 == 0))"),
    ("muestra cuenta cuántos pares hay en lista", "print(sum(1 for elemento in lista if elemento % 2 == 0))"),
    ("muestra cuenta los números de numeros mayores que 4", "print(sum(1 for numero in numeros if numero > 4))"),
    ("total vale cuántos de numeros son mayores que 4", "total = sum(1 for numero in numeros if numero > 4)"),
    ("muestra cuántos números del 1 al 100 son pares", "print(sum(1 for numero in range(1, 101) if numero % 2 == 0))"),
    ("muestra cuántas palabras de palabras tienen más de 3 letras", "print(sum(1 for palabra in palabras if len(palabra) > 3))"),
]


@pytest.mark.parametrize("frase, esperado", CONTAR)
def test_contar(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Cambiar la lista en su sitio
# ---------------------------------------------------------------------------

EN_SU_SITIO = [
    # Quitar los que cumplen la regla
    ("quita los negativos de lista", "lista[:] = [elemento for elemento in lista if not elemento < 0]"),
    ("quita todos los negativos de lista", "lista[:] = [elemento for elemento in lista if not elemento < 0]"),
    ("borra los pares de numeros", "numeros[:] = [numero for numero in numeros if numero % 2 != 0]"),
    ("elimina los mayores que 5 de lista", "lista[:] = [elemento for elemento in lista if not elemento > 5]"),
    ("borra de numeros los mayores que 5", "numeros[:] = [numero for numero in numeros if not numero > 5]"),
    ("saca de lista todos los pares", "lista[:] = [elemento for elemento in lista if elemento % 2 != 0]"),
    ("quita los números de numeros mayores que 5", "numeros[:] = [numero for numero in numeros if not numero > 5]"),
    (
        "elimina las palabras de palabras que empiezan por h",
        "palabras[:] = [palabra for palabra in palabras if not palabra.startswith('h')]",
    ),
    ("quita las palabras de palabras sin la letra a", "palabras[:] = [palabra for palabra in palabras if 'a' in palabra]"),
    # Dejar solo los que la cumplen
    ("deja en lista solo los pares", "lista[:] = [elemento for elemento in lista if elemento % 2 == 0]"),
    ("deja solo los pares de lista", "lista[:] = [elemento for elemento in lista if elemento % 2 == 0]"),
    ("quédate con los positivos de numeros", "numeros[:] = [numero for numero in numeros if numero > 0]"),
    ("quédate solo con los números de numeros mayores que 4", "numeros[:] = [numero for numero in numeros if numero > 4]"),
    (
        "filtra palabras dejando solo las que tienen más de 3 letras",
        "palabras[:] = [palabra for palabra in palabras if len(palabra) > 3]",
    ),
    # Cambiar cada uno
    ("multiplica cada elemento de lista por 2", "lista[:] = [elemento * 2 for elemento in lista]"),
    ("multiplica por 2 cada elemento de lista", "lista[:] = [elemento * 2 for elemento in lista]"),
    ("multiplica todos los números de numeros por 3", "numeros[:] = [numero * 3 for numero in numeros]"),
    ("multiplica cada elemento de lista por x más 1", "lista[:] = [elemento * (x + 1) for elemento in lista]"),
    ("divide cada número de numeros entre 2", "numeros[:] = [numero / 2 for numero in numeros]"),
    ("suma 1 a cada elemento de lista", "lista[:] = [elemento + 1 for elemento in lista]"),
    ("añade 10 a todos los números de numeros", "numeros[:] = [numero + 10 for numero in numeros]"),
    ("resta 1 a cada número de numeros", "numeros[:] = [numero - 1 for numero in numeros]"),
    ("quita 1 a cada elemento de lista", "lista[:] = [elemento - 1 for elemento in lista]"),
    ("redondea cada número de numeros", "numeros[:] = [round(numero) for numero in numeros]"),
    ("eleva cada número de numeros al cuadrado", "numeros[:] = [numero ** 2 for numero in numeros]"),
    ("eleva todos los números de numeros al cubo", "numeros[:] = [numero ** 3 for numero in numeros]"),
    ("eleva cada elemento de lista a 3", "lista[:] = [elemento ** 3 for elemento in lista]"),
    ("pon cada palabra de palabras en mayúsculas", "palabras[:] = [palabra.upper() for palabra in palabras]"),
    ("pasa cada palabra de palabras a mayúsculas", "palabras[:] = [palabra.upper() for palabra in palabras]"),
    ("convierte cada palabra de palabras en minúsculas", "palabras[:] = [palabra.lower() for palabra in palabras]"),
    ("cambia cada palabra de palabras por su largo", "palabras[:] = [len(palabra) for palabra in palabras]"),
    ("cambia cada número de numeros por su doble", "numeros[:] = [numero * 2 for numero in numeros]"),
]


@pytest.mark.parametrize("frase, esperado", EN_SU_SITIO)
def test_cambiar_la_lista_en_su_sitio(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Frases parecidas que siguen yendo a donde iban
# ---------------------------------------------------------------------------

AJENAS = [
    ("muestra lista", "print(lista)"),
    ("muestra los 2 primeros de lista", "print(lista[:2])"),
    ("muestra el elemento 2 de lista", "print(lista[1])"),
    ("para cada n de lista muestra n", "for n in lista:\n    print(n)"),
    ("muestra cuántos elementos tiene lista", "print(len(lista))"),
    ("muestra el primero de lista", "print(lista[0])"),
    ("muestra el máximo de numeros", "print(max(numeros))"),
    ("muestra la suma de numeros", "print(sum(numeros))"),
    ("muestra el doble de 21", "print(21 * 2)"),
    ("muestra el cuadrado de 4", "print(4 ** 2)"),
    ("muestra los números del 1 al 10", "print(range(1, 11))"),
    ("muestra alguno de lista", "print(random.choice(lista))"),
    ("muestra cuántos 2 hay en lista", "print(lista.count(2))"),
    ("si x es par muestra sí", _si("x % 2 == 0")),
    ("si x es mayor que 1 y menor que 5 muestra sí", _si("x > 1 and x < 5")),
    ("si nombre empieza por h muestra sí", _si("nombre.startswith('h')")),
    # Órdenes parecidas a las de cambiar la lista en su sitio
    ("quita 2 de lista", "lista.remove(2)"),
    ("quita los 2 de lista", "lista.remove(2)"),
    ("quita los 2 primeros de lista", "del lista[:2]"),
    ("quita los repetidos de lista", "lista[:] = list(dict.fromkeys(lista))"),
    ("quita todos los elementos de lista", "lista.clear()"),
    ("pon 3 en lista", "lista.append(3)"),
    ("multiplica x por 2", "x *= 2"),
    ("suma 1 a x", "x += 1"),
    ("eleva x al cuadrado", "x **= 2"),
    ("pasa nombre a mayúsculas", "nombre = nombre.upper()"),
    # Contar otras cosas
    ("muestra cuenta cuántos 2 hay en lista", "print(lista.count(2))"),
    ("muestra cuenta las vocales de nombre", "print(sum(1 for letra in nombre.lower() if letra in 'aeiouáéíóúü'))"),
    # «entre 1 y 2» sin «que están» son posiciones (otra área)
    ("muestra los elementos de lista entre 1 y 2", "print(lista[:2])"),
]


@pytest.mark.parametrize("frase, esperado", AJENAS)
def test_frases_de_otras_areas(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# Sin regla no hay lista nueva: «los números de lista» no es «los que son números».
SIN_REGLA = [
    "muestra los números de lista",
    "muestra los elementos de lista",
    "muestra los valores de lista",
    "muestra las letras de nombre",
    "muestra cuántos números hay en lista",
    "muestra las palabras de frase",
    "muestra los primos del 1 al 20",
    "muestra cada número del 1 al 10",
]


@pytest.mark.parametrize("frase", SIN_REGLA)
def test_sin_regla_no_hay_comprension(frase: str) -> None:
    obtenido = traducir(frase, CTX)
    assert " for numero in " not in obtenido and " for elemento in " not in obtenido, obtenido


# ---------------------------------------------------------------------------
# Programas que se ejecutan
# ---------------------------------------------------------------------------


def test_programa_filtra_y_cambia() -> None:
    programa = """
notas vale 3, 7, 9 y 4
muestra los elementos de notas mayores que 5
muestra el doble de cada nota de notas
muestra los cuadrados de los pares de notas
muestra cuántos de notas son menores que 5
"""
    assert correr(programa) == ["[7, 9]", "[6, 14, 18, 8]", "[16]", "2"]


def test_programa_alguno_y_todos() -> None:
    programa = """
temperaturas vale 12, 25 y 31
si alguna temperatura de temperaturas es mayor que 30 muestra calor
si todas las temperaturas de temperaturas son positivas muestra sin heladas
si ninguno de temperaturas es negativo muestra bien
si hay algún negativo en temperaturas muestra frío
"""
    assert correr(programa) == ["calor", "sin heladas", "bien"]


def test_programa_palabras() -> None:
    programa = """
palabras vale 'hola', 'adiós', 'hoy' y 'mar'
muestra las palabras de palabras que empiezan por h
muestra cada palabra de palabras con su largo
muestra las palabras de palabras con más de 3 letras
"""
    assert correr(programa) == ["['hola', 'hoy']", "{'hola': 4, 'adiós': 5, 'hoy': 3, 'mar': 3}", "['hola', 'adiós']"]


def test_programa_cambia_la_lista_en_su_sitio() -> None:
    programa = """
numeros vale 3, -1, 8 y -5
copia vale numeros
quita los negativos de numeros
muestra copia
multiplica cada número de numeros por 2
muestra numeros
palabras vale 'hola', 'sol' y 'mar'
pon cada palabra de palabras en mayúsculas
muestra palabras
deja en palabras solo las que tienen más de 3 letras
muestra palabras
"""
    assert correr(programa) == ["[3, 8]", "[6, 16]", "['HOLA', 'SOL', 'MAR']", "['HOLA']"]


def test_programa_con_numeros_seguidos() -> None:
    programa = """
muestra los pares del 1 al 10
muestra el cuadrado de cada número del 1 al 4
muestra cuántos números del 1 al 100 son pares
si todos los números del 1 al 5 son positivos muestra bien
"""
    assert correr(programa) == ["[2, 4, 6, 8, 10]", "[1, 4, 9, 16]", "50", "bien"]


def test_programa_no_tapa_una_variable_que_ya_existe() -> None:
    # «numero» ya existe: la variable de la regla tiene que llamarse de otra manera.
    programa = """
numero vale 3
numeros vale 1, 5 y 7
muestra los números de numeros mayores que numero
si algún número de numeros es mayor que numero muestra sí
"""
    assert correr(programa) == ["[5, 7]", "sí"]
    assert "numero2 for numero2 in numeros" in traducir(programa, {})
