"""Python en español: listas, tuplas, diccionarios y conjuntos.

Cada caso es una frase como la escribiría una persona y el Python exacto que
tiene que salir (comparado como árbol, sin las importaciones). Las posiciones
se cuentan como las personas: el primero es el 1. También hay frases
parecidas que NO son de colecciones (no se las pueden quedar estas formas) y
programas cortos que se ejecutan para ver lo que enseñan.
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
# Posiciones (el primero es el 1)
# ---------------------------------------------------------------------------

POSICIONES = [
    ("muestra el elemento 2 de lista", "print(lista[1])"),
    ("muestra elemento 2 de lista", "print(lista[1])"),
    ("muestra el elemento número 3 de lista", "print(lista[2])"),
    ("muestra el valor 1 de numeros", "print(numeros[0])"),
    ("muestra lo que hay en la posición 2 de frutas", "print(frutas[1])"),
    ("muestra el elemento en la posición 2 de lista", "print(lista[1])"),
    ("muestra el elemento n de lista", "print(lista[n - 1])"),
    ("muestra el primero de lista", "print(lista[0])"),
    ("muestra el primer elemento de lista", "print(lista[0])"),
    ("muestra la primera de frutas", "print(frutas[0])"),
    ("muestra el segundo de lista", "print(lista[1])"),
    ("muestra el tercer elemento de lista", "print(lista[2])"),
    ("muestra el último de lista", "print(lista[-1])"),
    ("muestra el último elemento de numeros", "print(numeros[-1])"),
    ("muestra el penúltimo de lista", "print(lista[-2])"),
    ("muestra el quinto de numeros", "print(numeros[4])"),
    ("x vale el último de lista", "x = lista[-1]"),
    ("x vale el elemento 2 de frutas", "x = frutas[1]"),
    ("muestra la posición de 3 en lista", "print(_es.posicion(lista, 3))"),
    ("muestra el índice de pera en frutas", "print(_es.posicion(frutas, 'pera'))"),
    ("muestra dónde está pera en frutas", "print(_es.posicion(frutas, 'pera'))"),
    ("muestra en qué posición está 3 en lista", "print(_es.posicion(lista, 3))"),
    ("elemento 1 de lista vale 9", "lista[0] = 9"),
    ("el elemento 1 de lista vale 9", "lista[0] = 9"),
    # Listas dentro de listas
    ("muestra el elemento 2 del elemento 1 de [[1, 2], [3, 4]]", "print([[1, 2], [3, 4]][0][1])"),
]


@pytest.mark.parametrize("frase, esperado", POSICIONES)
def test_posiciones(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


CAMBIAR = [
    ("cambia el elemento 2 de lista por 7", "lista[1] = 7"),
    ("cambia el primero de frutas por kiwi", "frutas[0] = 'kiwi'"),
    ("cambia el último de lista por 0", "lista[-1] = 0"),
    ("pon el elemento 2 de lista a 7", "lista[1] = 7"),
    ("cambia el segundo de lista por 7", "lista[1] = 7"),
    ("sustituye el elemento 2 de lista por 7", "lista[1] = 7"),
    ("reemplaza el primero de frutas por kiwi", "frutas[0] = 'kiwi'"),
    ("el segundo de lista vale 7", "lista[1] = 7"),
    ("el último de lista vale 0", "lista[-1] = 0"),
    ("cambia 2 por 20 en lista", "lista[:] = [20 if _x == 2 else _x for _x in lista]"),
    ("cambia pera por kiwi en frutas", "frutas[:] = ['kiwi' if _x == 'pera' else _x for _x in frutas]"),
]


@pytest.mark.parametrize("frase, esperado", CAMBIAR)
def test_cambiar_un_elemento(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Trozos (contando desde 1, los dos extremos incluidos)
# ---------------------------------------------------------------------------

TROZOS = [
    ("muestra los 2 primeros de lista", "print(lista[:2])"),
    ("muestra los primeros 2 de lista", "print(lista[:2])"),
    ("muestra los 2 primeros elementos de lista", "print(lista[:2])"),
    ("muestra los 2 últimos de lista", "print(lista[-2:])"),
    ("muestra los últimos 2 elementos de numeros", "print(numeros[-2:])"),
    ("muestra del 2 al 3 de lista", "print(lista[1:3])"),
    ("muestra lista del 2 al 3", "print(lista[1:3])"),
    ("muestra lista desde el 2 hasta el 3", "print(lista[1:3])"),
    ("muestra lista desde el 2", "print(lista[1:])"),
    ("muestra lista a partir del 2", "print(lista[1:])"),
    ("muestra lista desde la posición 2", "print(lista[1:])"),
    ("muestra lista hasta el elemento 2", "print(lista[:2])"),
    ("muestra todos menos el primero de lista", "print(lista[1:])"),
    ("muestra todos menos el último de lista", "print(lista[:-1])"),
    ("muestra lista sin el primero", "print(lista[1:])"),
    ("muestra lista sin el último", "print(lista[:-1])"),
    ("muestra todos los de lista menos el primero", "print(lista[1:])"),
    ("muestra numeros de 2 en 2", "print(numeros[::2])"),
    ("muestra uno de cada 2 de lista", "print(lista[::2])"),
    ("x vale todos menos el primero de lista", "x = lista[1:]"),
    ("muestra los dos primeros de lista", "print(lista[:2])"),
    ("muestra los tres últimos de numeros", "print(numeros[-3:])"),
    ("muestra los elementos del 2 al 3 de lista", "print(lista[1:3])"),
    ("muestra los elementos de 2 a 3 de lista", "print(lista[1:3])"),
    ("muestra los elementos de lista del 2 al 3", "print(lista[1:3])"),
    ("muestra de la posición 2 a la 3 de lista", "print(lista[1:3])"),
    ("muestra lista desde la 2 hasta la 3", "print(lista[1:3])"),
    ("muestra el trozo de numeros del 2 al 3", "print(numeros[1:3])"),
    ("muestra lista hasta el 2", "print(lista[:2])"),
    ("muestra frutas hasta el 1", "print(frutas[:1])"),
    ("muestra lista quitando el primero", "print(lista[1:])"),
    ("muestra lista sin los 2 primeros", "print(lista[2:])"),
    ("muestra lista sin los 2 últimos", "print(lista[:-2])"),
    ("muestra todos menos los 2 últimos de lista", "print(lista[:-2])"),
    ("muestra todos menos los 2 primeros de lista", "print(lista[2:])"),
    ("muestra los elementos en posiciones pares de numeros", "print(numeros[1::2])"),
    ("muestra los elementos de las posiciones impares de lista", "print(lista[::2])"),
    ("muestra lista en las posiciones impares", "print(lista[::2])"),
]


@pytest.mark.parametrize("frase, esperado", TROZOS)
def test_trozos(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Añadir
# ---------------------------------------------------------------------------

ANADIR = [
    ("añade 4 a lista", "lista.append(4)"),
    ("añade a lista el 7", "lista.append(7)"),
    ("mete manzana en lista", "lista.append('manzana')"),
    ("agrega kiwi a frutas", "frutas.append('kiwi')"),
    ("añade 4 al final de lista", "lista.append(4)"),
    ("añade 4, 5 y 6 a lista", "lista.extend([4, 5, 6])"),
    ("añade todos los de numeros a lista", "lista.extend(numeros)"),
    ("añade a lista los de numeros", "lista.extend(numeros)"),
    ("añade a lista todos los elementos de numeros", "lista.extend(numeros)"),
    ("añade 5 a lista si no está", "if 5 not in lista: lista.append(5)"),
    ("añade 0 al principio de lista", "lista.insert(0, 0)"),
    ("inserta kiwi al inicio de frutas", "frutas.insert(0, 'kiwi')"),
    ("añade 7 en la posición 2 de lista", "lista.insert(1, 7)"),
    ("inserta 5 en el lugar 1 de numeros", "numeros.insert(0, 5)"),
    # En un conjunto se mete con «add» (colores es un conjunto).
    ("añade rojo a colores", "colores.add('rojo')"),
    ("añade azul a colores", "colores.add('azul')"),
    ("mete amarillo en colores", "colores.add('amarillo')"),
    # Varios a la vez (con textos sueltos, también)
    ("añade pera y uva a frutas", "frutas.extend(['pera', 'uva'])"),
    ("añade a frutas pera y uva", "frutas.extend(['pera', 'uva'])"),
    ("añade a lista 4, 5 y 6", "lista.extend([4, 5, 6])"),
    ("añade a y b a lista", "lista.extend([a, b])"),
    ("añade rojo y azul a colores", "colores.update(['rojo', 'azul'])"),
    # Con el tipo delante del nombre
    ("añade kiwi a la lista frutas", "frutas.append('kiwi')"),
    ("añade a la lista frutas kiwi", "frutas.append('kiwi')"),
]


@pytest.mark.parametrize("frase, esperado", ANADIR)
def test_anadir(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Quitar
# ---------------------------------------------------------------------------

QUITAR = [
    ("quita 2 de lista", "lista.remove(2)"),
    ("borra pera de frutas", "frutas.remove('pera')"),
    ("elimina 5 de numeros", "numeros.remove(5)"),
    # En un conjunto, «discard» (no falla si no está).
    ("quita rojo de colores", "colores.discard('rojo')"),
    ("quita el elemento 2 de lista", "lista.pop(1)"),
    ("borra la posición 1 de frutas", "frutas.pop(0)"),
    ("quita el primero de lista", "lista.pop(0)"),
    ("borra el último de lista", "lista.pop()"),
    ("quita el segundo de lista", "lista.pop(1)"),
    ("elimina el penúltimo de numeros", "numeros.pop(-2)"),
    ("quita los 2 primeros de lista", "del lista[:2]"),
    ("borra los 2 últimos de numeros", "del numeros[-2:]"),
    ("quita del 2 al 3 de lista", "del lista[1:3]"),
    ("quita los repetidos de lista", "lista[:] = list(dict.fromkeys(lista))"),
    ("quita todos los 2 de lista", "lista[:] = [_x for _x in lista if _x != 2]"),
    ("vacía lista", "lista.clear()"),
    ("borra todo lo de persona", "persona.clear()"),
    ("x vale saca el primero de lista", "x = lista.pop(0)"),
    ("muestra saca el último de lista", "print(lista.pop())"),
    ("x vale saca el elemento 2 de lista", "x = lista.pop(1)"),
    ("quita el elemento en la posición 2 de lista", "lista.pop(1)"),
    ("borra el elemento número 2 de lista", "lista.pop(1)"),
    ("elimina la posición 2 de lista", "lista.pop(1)"),
    ("quita de lista el elemento 2", "lista.pop(1)"),
    ("quita de lista el 2", "lista.remove(2)"),
    ("quita de frutas la pera", "frutas.remove('pera')"),
    ("quita pera de la lista frutas", "frutas.remove('pera')"),
    ("quita los duplicados de lista", "lista[:] = list(dict.fromkeys(lista))"),
    ("elimina los repetidos de lista", "lista[:] = list(dict.fromkeys(lista))"),
    # Varios a la vez: se quitan sin fallar si alguno no está
    ("quita pera y uva de frutas", "frutas[:] = [_x for _x in frutas if _x not in ['pera', 'uva']]"),
    ("quita 2 y 3 de lista", "lista[:] = [_x for _x in lista if _x not in [2, 3]]"),
    ("quita a y b de lista", "lista[:] = [_x for _x in lista if _x not in [a, b]]"),
    ("quita rojo y verde de colores", "colores.difference_update(['rojo', 'verde'])"),
    ("quita la edad y el nombre de persona", "for _k in ['edad', 'nombre']: persona.pop(_k, None)"),
]


@pytest.mark.parametrize("frase, esperado", QUITAR)
def test_quitar(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Contar y buscar
# ---------------------------------------------------------------------------

CONTAR = [
    ("muestra cuántos 2 hay en lista", "print(lista.count(2))"),
    ("muestra cuántas veces está 2 en lista", "print(lista.count(2))"),
    ("muestra cuenta las veces que sale 5 en numeros", "print(numeros.count(5))"),
    ("n vale cuántas veces aparece 3 en lista", "n = lista.count(3)"),
    ("muestra la posición de 3 en lista", "print(_es.posicion(lista, 3))"),
    ("muestra las posiciones de 2 en lista", "print([_i + 1 for _i, _x in enumerate(lista) if _x == 2])"),
    ("muestra el más repetido de lista", "print(max(lista, key=lista.count))"),
    ("muestra el que más se repite en numeros", "print(max(numeros, key=numeros.count))"),
    ("muestra el elemento más repetido de lista", "print(max(lista, key=lista.count))"),
    ("muestra cuántos elementos distintos tiene lista", "print(len(set(lista)))"),
    ("si lista tiene repetidos muestra sí", _si("len(lista) != len(set(lista))")),
    ("muestra cuántas veces se repite pera en frutas", "print(frutas.count('pera'))"),
    ("muestra cuántas veces aparece pera en frutas", "print(frutas.count('pera'))"),
    ("muestra cuántas veces está hola en palabras", "print(palabras.count('hola'))"),
    ("muestra cuántas veces sale 2 en lista", "print(lista.count(2))"),
    ("muestra el número de veces que aparece 2 en lista", "print(lista.count(2))"),
    ("muestra las veces que está 2 en lista", "print(lista.count(2))"),
    ("veces vale cuántos 2 hay en lista", "veces = lista.count(2)"),
    ("muestra cuántos 2 tiene lista", "print(lista.count(2))"),
    ("muestra el que más aparece en lista", "print(max(lista, key=lista.count))"),
    ("muestra el más frecuente de lista", "print(max(lista, key=lista.count))"),
    ("muestra el menos repetido de lista", "print(min(lista, key=lista.count))"),
    ("muestra los elementos distintos de lista", "print(list(dict.fromkeys(lista)))"),
]


@pytest.mark.parametrize("frase, esperado", CONTAR)
def test_contar_y_buscar(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Construir listas
# ---------------------------------------------------------------------------

CONSTRUIR = [
    ("muestra una lista de 5 ceros", "print([0] * 5)"),
    ("ceros vale una lista de 10 ceros", "ceros = [0] * 10"),
    ("muestra una lista de 3 unos", "print([1] * 3)"),
    ("casillas vale una lista de 9 huecos", "casillas = [None] * 9"),
    ("grupos vale una lista de 3 listas vacías", "grupos = [[] for _ in range(3)]"),
    ("muestra una lista con los números del 1 al 10", "print(list(range(1, 11)))"),
    ("muestra junta lista y numeros", "print(lista + numeros)"),
    ("ambas vale junta lista y numeros", "ambas = lista + numeros"),
    ("muestra lista seguida de numeros", "print(lista + numeros)"),
    ("muestra junta d y persona", "print({**d, **persona})"),
    ("muestra junta colores y {'azul'}", "print(colores | {'azul'})"),
    ("muestra lista sin duplicados", "print(list(dict.fromkeys(lista)))"),
    ("muestra convierte colores en lista", "print(list(colores))"),
    ("muestra convierte lista en tupla", "print(tuple(lista))"),
    ("punto vale numeros como tupla", "punto = tuple(numeros)"),
    ("vistos vale lista como conjunto", "vistos = set(lista)"),
    ("muestra una lista con 3 veces hola", "print(['hola'] * 3)"),
    ("muestra una lista de 4 veces hola", "print(['hola'] * 4)"),
    ("muestra una lista con 5 ceros", "print([0] * 5)"),
    ("muestra lista repetida 3 veces", "print(lista * 3)"),
    ("muestra una lista del 1 al 10", "print(list(range(1, 11)))"),
    ("muestra la lista de los números del 1 al 5", "print(list(range(1, 6)))"),
    ("muestra una lista con los números entre 1 y 5", "print(list(range(1, 6)))"),
    ("muestra une lista con numeros", "print(lista + numeros)"),
    ("muestra lista unida a numeros", "print(lista + numeros)"),
    ("muestra lista sin repeticiones", "print(list(dict.fromkeys(lista)))"),
    ("muestra lista sin elementos repetidos", "print(list(dict.fromkeys(lista)))"),
    ("muestra lista como tupla", "print(tuple(lista))"),
    ("copia vale una copia de lista", "copia = lista.copy()"),
    ("otra vale copia de lista", "otra = lista.copy()"),
    ("parejas vale los pares de persona\nagenda vale convierte parejas en diccionario",
     "parejas = list(persona.items())\nagenda = dict(parejas)"),
]


# «muestra una lista con 1, 2 y 3» es una sola lista (no tres cosas sueltas).
MOSTRAR_COLECCION = [
    ("muestra una lista con 1, 2 y 3", "print([1, 2, 3])"),
    ("muestra la lista con 1, 2 y 3", "print([1, 2, 3])"),
    ("muestra una lista con pan, leche y huevos", "print(['pan', 'leche', 'huevos'])"),
    ("muestra una tupla con 1, 2 y 3", "print((1, 2, 3))"),
    ("muestra la tupla de a y b", "print((a, b))"),
    ("muestra la pareja de 3 y 4", "print((3, 4))"),
    ("muestra un conjunto con 1, 2 y 3", "print({1, 2, 3})"),
    ("muestra un diccionario con nombre Ana y edad 3", "print({'nombre': 'Ana', 'edad': 3})"),
    # Una variable dicha con su tipo delante
    ("muestra la lista frutas", "print(frutas)"),
    ("muestra el diccionario persona", "print(persona)"),
    ("muestra el conjunto colores", "print(colores)"),
    ("muestra el primero de la lista frutas", "print(frutas[0])"),
    ("muestra el primer elemento de la lista frutas", "print(frutas[0])"),
]


@pytest.mark.parametrize("frase, esperado", MOSTRAR_COLECCION)
def test_mostrar_una_coleccion(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


CREAR = [
    ("crea una lista vacía llamada compra", "compra = []"),
    ("crea una lista llamada compra", "compra = []"),
    ("crea una lista llamada compra con pan, leche y huevos", "compra = ['pan', 'leche', 'huevos']"),
    ("crea la lista compra con pan y leche", "compra = ['pan', 'leche']"),
    ("haz una lista llamada notas con 7, 5 y 9", "notas = [7, 5, 9]"),
    ("crea un diccionario vacío llamado agenda", "agenda = {}"),
    ("crea un diccionario llamado ficha con nombre Ana y edad 20", "ficha = {'nombre': 'Ana', 'edad': 20}"),
    ("crea un conjunto vacío llamado vistos", "vistos = set()"),
    ("crea un conjunto llamado vistos con 1, 2 y 3", "vistos = {1, 2, 3}"),
    ("crea una tupla llamada punto con 3 y 4", "punto = (3, 4)"),
    ("compra es una lista vacía", "compra = []"),
]


@pytest.mark.parametrize("frase, esperado", CREAR)
def test_crear_con_nombre(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


INTERCAMBIAR = [
    ("intercambia el primero y el último de lista", "lista[0], lista[-1] = lista[-1], lista[0]"),
    ("intercambia los elementos 1 y 3 de lista", "lista[0], lista[2] = lista[2], lista[0]"),
    ("intercambia el elemento 1 y el elemento 3 de lista", "lista[0], lista[2] = lista[2], lista[0]"),
    ("intercambia el elemento 1 de lista y el elemento 3 de lista", "lista[0], lista[2] = lista[2], lista[0]"),
    ("intercambia el elemento n y el elemento x de lista", "lista[n - 1], lista[x - 1] = lista[x - 1], lista[n - 1]"),
    # Lo de siempre sigue igual
    ("intercambia a y b", "a, b = b, a"),
    ("muestra el primero y el último de lista", "print(lista[0], lista[-1])"),
]


@pytest.mark.parametrize("frase, esperado", INTERCAMBIAR)
def test_intercambiar(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


@pytest.mark.parametrize("frase, esperado", CONSTRUIR)
def test_construir(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


TABLAS = [
    ("muestra fila 2 columna 1 de [[1, 2], [3, 4]]", "print([[1, 2], [3, 4]][1][0])"),
    ("muestra la fila 1 de [[1, 2], [3, 4]]", "print([[1, 2], [3, 4]][0])"),
    ("muestra la columna 2 de [[1, 2], [3, 4]]", "print([_fila[1] for _fila in [[1, 2], [3, 4]]])"),
    ("tablero vale un tablero de 3 por 3", "tablero = [[0] * 3 for _ in range(3)]"),
    ("tabla vale una tabla de 2 filas y 3 columnas", "tabla = [[0] * 3 for _ in range(2)]"),
]


@pytest.mark.parametrize("frase, esperado", TABLAS)
def test_tablas(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


TUPLAS = [
    ("reparte numeros en a, b y c", "a, b, c = numeros"),
    ("punto vale la tupla de 3 y 4", "punto = (3, 4)"),
    ("punto vale la pareja de 3 y 4", "punto = (3, 4)"),
    ("punto vale tupla con 3 y 4", "punto = (3, 4)"),
    ("punto vale numeros como tupla", "punto = tuple(numeros)"),
]


@pytest.mark.parametrize("frase, esperado", TUPLAS)
def test_tuplas(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Diccionarios
# ---------------------------------------------------------------------------

DICCIONARIOS = [
    ("muestra el nombre de persona", "print(persona['nombre'])"),
    ("muestra nombre de persona", "print(persona['nombre'])"),
    ("edad de persona vale 30", "persona['edad'] = 30"),
    ("pon la edad de persona a 30", "persona['edad'] = 30"),
    ("muestra la edad de persona o 0 si no está", "print(persona.get('edad', 0))"),
    ("muestra las claves de persona", "print(list(persona.keys()))"),
    ("muestra los valores de persona", "print(list(persona.values()))"),
    ("muestra las parejas de persona", "print(list(persona.items()))"),
    ("muestra las claves y los valores de persona", "print(list(persona.items()))"),
    ("si persona tiene la clave edad muestra sí", _si("'edad' in persona")),
    ("si persona no tiene la clave ciudad muestra no", _si("'ciudad' not in persona", "print('no')")),
    ("añade a persona ciudad Madrid", "persona['ciudad'] = 'Madrid'"),
    ("añade la altura 170 a persona", "persona['altura'] = 170"),
    ("añade a datos ciudad Lugo y edad 30", "datos.update({'ciudad': 'Lugo', 'edad': 30})"),
    ("añade a persona la clave ciudad con el valor Madrid", "persona['ciudad'] = 'Madrid'"),
    ("quita la clave edad de persona", "persona.pop('edad', None)"),
    ("quita la edad de persona", "persona.pop('edad', None)"),
    ("borra el nombre de datos", "datos.pop('nombre', None)"),
    ("añade a d lo de persona", "d.update(persona)"),
    ("actualiza persona con datos", "persona.update(datos)"),
    ("muestra diccionario con las claves de palabras y los valores de lista", "print(dict(zip(palabras, lista)))"),
    ("cuenta vale diccionario con las claves de palabras a 0", "cuenta = dict.fromkeys(palabras, 0)"),
    ("muestra cuántas claves tiene persona", "print(len(persona))"),
    ("muestra la edad de persona o 0", "print(persona.get('edad', 0))"),
    ("muestra la ciudad de persona o desconocida", "print(persona.get('ciudad', 'desconocida'))"),
    ("muestra la ciudad de persona o desconocida si no está", "print(persona.get('ciudad', 'desconocida'))"),
    ("muestra lo que vale nombre en persona", "print(persona['nombre'])"),
    ("muestra el valor de nombre en persona", "print(persona['nombre'])"),
    ("si la clave edad está en persona muestra sí", _si("'edad' in persona")),
    ("si la clave ciudad no está en persona muestra no", _si("'ciudad' not in persona", "print('no')")),
    ("si persona contiene la clave edad muestra sí", _si("'edad' in persona")),
    ("si existe la clave edad en persona muestra sí", _si("'edad' in persona")),
    ("si edad es una clave de persona muestra sí", _si("'edad' in persona")),
    ("añade ciudad Madrid a persona", "persona['ciudad'] = 'Madrid'"),
    ("pon la ciudad de persona a Madrid", "persona['ciudad'] = 'Madrid'"),
    ("la ciudad de persona vale Madrid", "persona['ciudad'] = 'Madrid'"),
    ("cambia el nombre de persona a Luis", "persona['nombre'] = 'Luis'"),
    ("cambia la edad de persona por 21", "persona['edad'] = 21"),
    ("suma 1 a la edad de persona", "persona['edad'] += 1"),
    ("borra la clave edad de persona", "persona.pop('edad', None)"),
    ("elimina edad de persona", "persona.pop('edad', None)"),
    ("borra de persona la edad", "persona.pop('edad', None)"),
    ("añade persona a d", "d.update(persona)"),
    ("parejas vale las claves y valores de persona", "parejas = list(persona.items())"),
    ("muestra la clave con el valor 20 en persona", "print(next((_k for _k, _v in persona.items() if _v == 20), None))"),
    ("muestra la clave de persona que vale 20", "print(next((_k for _k, _v in persona.items() if _v == 20), None))"),
    # Junto con otras cosas
    ("muestra la suma de los valores de persona", "print(sum(list(persona.values())))"),
    ("muestra la primera letra del nombre de persona", "print(persona['nombre'][0])"),
    # Un diccionario dentro de otro
    ("muestra el nombre de persona de datos", "print(datos['persona']['nombre'])"),
]


@pytest.mark.parametrize("frase, esperado", DICCIONARIOS)
def test_diccionarios(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Conjuntos (colores es un conjunto)
# ---------------------------------------------------------------------------

CONJUNTOS = [
    ("muestra la unión de colores y {'azul'}", "print(colores | {'azul'})"),
    ("muestra los comunes a colores y {'rojo', 'azul'}", "print(colores & {'rojo', 'azul'})"),
    ("muestra la intersección de colores y {'rojo'}", "print(colores & {'rojo'})"),
    ("muestra la diferencia de colores y {'rojo'}", "print(colores - {'rojo'})"),
    ("muestra los de colores que no están en {'rojo'}", "print(colores - {'rojo'})"),
    ("si colores es subconjunto de {'rojo', 'verde', 'azul'} muestra sí", _si("colores <= {'rojo', 'verde', 'azul'}")),
    ("si colores contiene todos los de {'rojo'} muestra sí", _si("colores >= {'rojo'}")),
    ("muestra lo que tienen en común colores y {'rojo'}", "print(colores & {'rojo'})"),
    ("muestra los que están en colores pero no en {'rojo'}", "print(colores - {'rojo'})"),
    ("muestra los que están solo en uno de colores y {'rojo'}", "print(colores ^ {'rojo'})"),
    ("si colores está dentro de {'rojo', 'verde'} muestra sí", _si("colores <= {'rojo', 'verde'}")),
    ("si colores no tiene nada en común con {'azul'} muestra sí", _si("colores.isdisjoint({'azul'})")),
    ("si {'rojo'} es parte de colores muestra sí", _si("{'rojo'} <= colores")),
]


@pytest.mark.parametrize("frase, esperado", CONJUNTOS)
def test_conjuntos(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Frases parecidas que no son de colecciones (no se las quedan estas formas)
# ---------------------------------------------------------------------------

AJENAS = [
    ("muestra los números del 1 al 10", "print(range(1, 11))"),
    ("muestra del 10 al 1", "print(range(10, 0, -1))"),
    ("pon el precio de la casa a 100", "precio_de_la_casa = 100"),
    ("quita 5 a puntos", "puntos -= 5"),
    ("x vale 1 y 2", "x = [1, 2]"),
    ("muestra la suma de numeros", "print(sum(numeros))"),
    ("muestra el largo de lista", "print(len(lista))"),
    ("muestra el mayor de a y b", "print(max(a, b))"),
    ("muestra nombre sin la primera letra", "print(nombre[1:])"),
    ("muestra x menos el primero de lista", "print(x - lista[0])"),
    ("muestra la primera letra de nombre", "print(nombre[0])"),
    # «está dentro de» con un elemento (no un grupo) es el «está en» de siempre
    ("si 2 está dentro de lista muestra sí", _si("2 in lista")),
    # Las posiciones de una letra en un texto son cosa de los textos
    ("muestra en qué posición aparece 'o' en texto", "print(texto.find('o') + 1)"),
    ("muestra cuántos elementos tiene lista", "print(len(lista))"),
    ("muestra cuántas letras tiene nombre", "print(len(nombre))"),
    ("muestra la lista de frutas", "print(list(frutas))"),
    ("añade hola y adiós a frase", "frase += 'hola y adiós'"),
    ("quita 5 de puntos", "puntos -= 5"),
]


# Frases que no se pueden quedar las formas de contar o de trozos.
NO_SON_COLECCIONES = [
    ("muestra cuántos años tiene Ana", ".count("),
    ("muestra una lista de la compra", "lista["),
    ("muestra el grupo de los mayores", "{"),
    # «quita de texto las vocales» no es quitar la palabra «vocales»
    ("quita de texto las vocales", "replace('vocales'"),
]


@pytest.mark.parametrize("frase, trozo", NO_SON_COLECCIONES)
def test_frases_que_no_se_quedan(frase: str, trozo: str) -> None:
    try:
        obtenido = traducir(frase, CTX)
    except Exception:  # noqa: BLE001 - «no entiendo» también vale: no se la ha quedado nadie
        return
    assert trozo not in obtenido


@pytest.mark.parametrize("frase, esperado", AJENAS)
def test_frases_que_no_son_de_colecciones(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Programas que se ejecutan
# ---------------------------------------------------------------------------


def test_programa_de_lista() -> None:
    programa = """
compra vale pan, leche y huevos
añade fruta a compra
quita leche de compra
muestra compra
muestra el primero de compra
muestra el último de compra
muestra cuántos elementos tiene compra
"""
    assert correr(programa) == ["['pan', 'huevos', 'fruta']", "pan", "fruta", "3"]


def test_programa_de_posiciones_y_trozos() -> None:
    programa = """
numeros vale 10, 20, 30, 40, 50
muestra el elemento 2 de numeros
muestra los 2 primeros de numeros
muestra los 2 últimos de numeros
muestra del 2 al 4 de numeros
cambia el elemento 1 de numeros por 5
muestra numeros
quita el elemento 2 de numeros
muestra numeros
"""
    assert correr(programa) == ["20", "[10, 20]", "[40, 50]", "[20, 30, 40]", "[5, 20, 30, 40, 50]", "[5, 30, 40, 50]"]


def test_programa_de_conjunto() -> None:
    programa = """
vistos vale conjunto con 1 y 2
añade 3 a vistos
añade 2 a vistos
quita 1 de vistos
quita 7 de vistos
muestra vistos
"""
    assert correr(programa) == ["{2, 3}"]


def test_programa_de_diccionario() -> None:
    programa = """
coche vale diccionario con color rojo, marca Seat y año 2020
muestra el color de coche
pon el color de coche a azul
el año de coche vale 2021
añade a coche ruedas 4
quita la marca de coche
muestra coche
muestra las claves de coche
si coche tiene la clave ruedas muestra tiene ruedas
muestra la marca de coche o ninguna
"""
    assert correr(programa) == [
        "rojo",
        "{'color': 'azul', 'año': 2021, 'ruedas': 4}",
        "['color', 'año', 'ruedas']",
        "tiene ruedas",
        "nada",
    ]


def test_programa_de_varios_a_la_vez() -> None:
    programa = """
numeros vale una lista del 1 al 6
muestra numeros
quita 2 y 3 de numeros
muestra numeros
añade 7 y 8 a numeros
muestra la lista numeros
muestra los elementos del 2 al 3 de numeros
muestra numeros sin los 2 primeros
muestra cuántos 5 tiene numeros
muestra una lista con 1, 2 y 3
"""
    assert correr(programa) == [
        "[1, 2, 3, 4, 5, 6]",
        "[1, 4, 5, 6]",
        "[1, 4, 5, 6, 7, 8]",
        "[4, 5]",
        "[5, 6, 7, 8]",
        "1",
        "[1, 2, 3]",
    ]


def test_programa_creando_con_nombre() -> None:
    programa = """
crea una lista llamada compra con pan y leche
añade huevos a compra
crea un conjunto vacío llamado vistos
añade 3 a vistos
añade 3 a vistos
crea un diccionario vacío llamado agenda
añade a agenda Ana 600
intercambia el primero y el último de compra
muestra compra
muestra vistos
muestra agenda
muestra el primero y el último de compra
"""
    assert correr(programa) == ["['huevos', 'leche', 'pan']", "{3}", "{'Ana': 600}", "huevos pan"]


def test_programa_de_conjuntos_y_tuplas() -> None:
    programa = """
a vale conjunto con 1, 2 y 3
b vale conjunto con 2, 3 y 4
muestra la unión de a y b
muestra los comunes de a y b
muestra la diferencia de a y b
si a es subconjunto de b muestra sí si no muestra no
punto vale la tupla de 3 y 4
reparte punto en x y z
muestra x
muestra z
"""
    assert correr(programa) == ["{1, 2, 3, 4}", "{2, 3}", "{1}", "no", "3", "4"]


def test_programa_de_diccionarios_dentro_de_otros() -> None:
    programa = """
direccion vale diccionario con calle Mayor y ciudad Lugo
persona vale diccionario con nombre Ana y direccion direccion
muestra la ciudad de la direccion de persona
pon la ciudad de la direccion de persona a Vigo
muestra direccion
otra vale diccionario con nombre Luis y casa diccionario con ciudad Ourense
muestra la ciudad de la casa de otra
"""
    assert correr(programa) == ["Lugo", "{'calle': 'Mayor', 'ciudad': 'Vigo'}", "Ourense"]


def test_programa_contando_con_un_diccionario() -> None:
    # La variable del bucle es la clave (no el texto «palabra»).
    programa = """
cuenta vale diccionario vacío
para cada palabra en hola, adiós y hola
  si cuenta tiene la clave palabra
    suma 1 a palabra de cuenta
  si no
    palabra de cuenta vale 1
  fin
fin
muestra cuenta
otra vale diccionario vacío
para cada letra en ala
  letra de otra vale letra de otra o 0 más 1
fin
muestra otra
persona vale diccionario con nombre Ana y edad 20
para cada clave en persona
  muestra clave de persona
fin
"""
    assert correr(programa) == ["{'hola': 2, 'adiós': 1}", "{'a': 2, 'l': 1}", "Ana", "20"]
