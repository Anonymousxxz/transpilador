"""Órdenes y bloques del Python en español: mostrar, guardar, decidir, repetir, funciones, errores.

Cada frase se traduce y se compara con el Python que tiene que salir (como
árbol, sin mirar espacios ni paréntesis de más). Hay también frases parecidas
que NO deben entenderse como estas órdenes, y programas pequeños que se
ejecutan de verdad para ver lo que enseñan.
"""

from __future__ import annotations

import pytest

from test_python_es import _normal, correr, traducir
from transpilador.python_es import ErrorEspanol, SesionPython, Traductor


def _igual(frase: str, esperado: str) -> None:
    obtenido = traducir(frase)
    assert _normal(obtenido) == _normal(esperado), "%r\n  sale:   %r\n  espera: %r" % (frase, obtenido, esperado)


# ---------------------------------------------------------------------------
# Mostrar, guardar y cambiar valores
# ---------------------------------------------------------------------------

ORDENES_SIMPLES = [
    ("muestra hola", "print('hola')"),
    ("muestra cargando sin salto de línea", "print('cargando', end='')"),
    ("muestra hola en la misma línea", "print('hola', end='')"),
    ("muestra 1, 2 y 3 separados por comas", "print(1, 2, 3, sep=', ')"),
    ("muestra lista separada por guiones", "print(*lista, sep='-')"),
    ("muestra frutas una por línea", "print(*frutas, sep='\\n')"),
    ("muestra numeros sin corchetes", "print(*numeros)"),
    ("escribe en pantalla hola", "print('hola')"),
    ("muestra x por pantalla", "print(x)"),
    ("muestra el valor de x", "print(x)"),
    ("muestra lo que vale x", "print(x)"),
    ("muestra la variable nombre", "print(nombre)"),
    ("muestra el valor de la variable x", "print(x)"),
    ("muestra hola 3 veces", "for vuelta in range(1, 4):\n    print('hola')"),
    ("di hola tres veces", "for vuelta in range(1, 4):\n    print('hola')"),
    ("muestra hola n veces", "for vuelta in range(1, n + 1):\n    print('hola')"),
    ("muestra nombre 2 veces seguidas", "for vuelta in range(1, 3):\n    print(nombre)"),
    ("deja una línea", "print()"),
    ("muestra una línea en blanco", "print()"),
    ("salta una línea", "print()"),
    ("deja una línea en blanco", "print()"),
    ("salta de línea", "print()"),
    ("cuánto es 7 por 6", "print(7 * 6)"),
    ("calcula 2 más 2", "print(2 + 2)"),
    ("edad vale 20", "edad = 20"),
    ("ciudad es Madrid", "ciudad = 'Madrid'"),
    ("x igual a 5", "x = 5"),
    ("nota media igual a 7", "nota_media = 7"),
    ("inicializa contador a 0", "contador = 0"),
    ("inicia total en 0", "total = 0"),
    ("reinicia puntos a 0", "puntos = 0"),
    ("guarda 5 en puntos", "puntos = 5"),
    ("guarda 3 en lista", "lista.append(3)"),
    ("pon x a 10", "x = 10"),
    ("asigna 3 a vidas", "vidas = 3"),
    ("sea z igual a 2", "z = 2"),
    ("haz que x valga 5", "x = 5"),
    ("haz que puntos pase a valer 0", "puntos = 0"),
    ("crea una variable puntos con 0", "puntos = 0"),
    ("crea la variable resultado", "resultado = None"),
    ("crea las variables ancho y alto con 0", "ancho = alto = 0"),
    ("intercambia a y b", "a, b = b, a"),
    ("intercambia x e y", "x, y = y, x"),
    ("borra la variable x", "del x"),
    ("borra las variables a y b", "del a, b"),
]


@pytest.mark.parametrize("frase, esperado", ORDENES_SIMPLES)
def test_ordenes_simples(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


VARIAS_A_LA_VEZ = [
    ("a y b valen 1 y 2", "a, b = 1, 2"),
    ("a, b valen 1, 2", "a, b = 1, 2"),
    ("ancho y alto valen 0", "ancho = alto = 0"),
    ("a y b valen 5", "a = b = 5"),
    # «x e y»: la «y» que va tras «e» o tras una coma es la letra.
    ("x e y valen 1 y 2", "x, y = 1, 2"),
    ("x, y valen 1 y 2", "x, y = 1, 2"),
    ("x e y valen 0", "x = y = 0"),
    # Una sola variable con varios valores es una lista.
    ("x vale 1 y 2", "x = [1, 2]"),
    ("colores vale rojo, verde y azul", "colores = ['rojo', 'verde', 'azul']"),
    # Un texto con «y» sigue siendo un texto.
    ("saludo vale hola y adiós", "saludo = 'hola y adiós'"),
]


@pytest.mark.parametrize("frase, esperado", VARIAS_A_LA_VEZ)
def test_guardar_varias_a_la_vez(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


LETRAS_QUE_TAMBIEN_UNEN = [
    # «y», «o», «e», «u» son palabras de unir, pero solas también son letras: nombres como «x».
    ("y vale 3", "y = 3"),
    ("y = 3", "y = 3"),
    ("y es 3", "y = 3"),
    ("o vale 3", "o = 3"),
    ("e es 2", "e = 2"),
    ("u vale 2", "u = 2"),
    ("guarda 3 en y", "y = 3"),
    # Dos órdenes de guardar en la misma frase son dos órdenes, no un nombre larguísimo.
    ("x vale 1, y vale 2", "x = 1\ny = 2"),
    ("x vale 1 y z vale 2", "x = 1\nz = 2"),
    ("x vale 1 y y vale 2", "x = 1\ny = 2"),
    ("x es 1, y es 2", "x = 1\ny = 2"),
    ("x vale 1, y vale 2 y z vale 3", "x = 1\ny = 2\nz = 3"),
    # La palabra de unir sigue uniendo.
    ("y luego muestra hola", "print('hola')"),
    ("y muestra hola", "print('hola')"),
    ("muestra hola y adiós", "print('hola y adiós')"),
    # Y «vale», de nombre, sigue pudiendo ser un vale.
    ("el vale de descuento vale 5", "vale_de_descuento = 5"),
]


@pytest.mark.parametrize("frase, esperado", LETRAS_QUE_TAMBIEN_UNEN)
def test_las_letras_que_tambien_unen_sirven_de_nombre(frase: str, esperado: str) -> None:
    # Sin nada guardado de antes: es la primera vez que se nombra la letra.
    assert SesionPython().traducir(frase).codigo.strip() == esperado


def test_la_letra_y_se_usa_como_cualquier_otro_nombre() -> None:
    programa = """
x vale 3
y vale 4
muestra x más y
muestra x por y
si x es 3 y y es 4 muestra bien
y vale y más 1
muestra y
muestra x e y
y vale x más 5
muestra y
"""
    assert correr(programa) == ["7", "12", "bien", "5", "3 5", "8"]


def test_preguntar_por_la_letra_y_sin_haberla_creado_lo_dice() -> None:
    assert "«y» no existe todavía" in " ".join(correr("¿y es par?"))
    assert "«y» no existe todavía" in " ".join(correr("si y es mayor que 3 muestra hola"))


CUENTAS_SOBRE_SI_MISMA = [
    ("suma 1 a contador", "contador += 1"),
    ("resta 1 a vidas", "vidas -= 1"),
    ("quita 5 a puntos", "puntos -= 5"),
    ("multiplica precio por 2", "precio *= 2"),
    ("divide total entre 2", "total /= 2"),
    ("divide x entre 2 sin decimales", "x //= 2"),
    ("divide x sin decimales entre 3", "x //= 3"),
    ("reduce precio a la mitad", "precio /= 2"),
    ("x pasa a ser el resto de x entre 3", "x %= 3"),
    ("quédate con el resto de dividir n entre 10", "n %= 10"),
    ("eleva x al cuadrado", "x **= 2"),
    ("eleva x al cubo", "x **= 3"),
    ("eleva x a 4", "x **= 4"),
    ("aumenta contador", "contador += 1"),
    ("sube nivel en 2", "nivel += 2"),
    ("disminuye vidas", "vidas -= 1"),
    ("baja x en 3", "x -= 3"),
    ("duplica puntos", "puntos *= 2"),
    ("triplica puntos", "puntos *= 3"),
    ("cambia el signo de x", "x = -x"),
    ("alterna terminado", "terminado = not terminado"),
    ("x más más", "x += 1"),
    ("contador menos menos", "contador -= 1"),
]


@pytest.mark.parametrize("frase, esperado", CUENTAS_SOBRE_SI_MISMA)
def test_cuentas_sobre_la_misma_variable(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


def test_el_resto_de_otra_variable_no_es_cambiarla_a_ella() -> None:
    # «x pasa a ser el resto de n entre 3» guarda en x, no cambia n.
    _igual("x pasa a ser el resto de n entre 3", "x = n % 3")


# ---------------------------------------------------------------------------
# Pedir datos y esperar
# ---------------------------------------------------------------------------

PEDIR_Y_ESPERAR = [
    ("pide edad", "edad = _es.pedir('Edad: ')"),
    ("pide un número", "numero = _es.pedir_numero('Número: ')"),
    # «entero», «decimal»... dicen cómo es el número, no cómo se llama.
    ("pide un número entero", "numero = _es.sentencias_pedir_entero('Número: ')"),
    ("pide un número entero n", "n = _es.sentencias_pedir_entero('N: ')"),
    ("pide un número entero y guárdalo en n", "n = _es.sentencias_pedir_entero('N: ')"),
    ("pide al usuario un número entero", "numero = _es.sentencias_pedir_entero('Número: ')"),
    ("pide un número decimal", "numero = _es.pedir_numero('Número: ')"),
    ("pide un número con decimales", "numero = _es.pedir_numero('Número: ')"),
    ("pide un número decimal y guárdalo en precio", "precio = _es.pedir_numero('Precio: ')"),
    ("pide entero", "entero = _es.pedir('Entero: ')"),
    ("pide teléfono como texto", "telefono = input('Teléfono: ')"),
    ("pide nombre diciendo cómo te llamas", "nombre = _es.pedir('¿Cómo te llamas? ')"),
    ("pide nombre diciendo escribe aquí", "nombre = _es.pedir('Escribe aquí: ')"),
    ("pregunta cómo te llamas y guárdalo en nombre", "nombre = _es.pedir('¿Cómo te llamas? ')"),
    # Una pregunta: lo que contesten se guarda en «respuesta».
    ("pregunta cómo te llamas", "respuesta = _es.pedir('¿Cómo te llamas? ')"),
    ("pregunta ¿cuántos años tienes?", "respuesta = _es.pedir('¿Cuántos años tienes? ')"),
    ("pregunta si quieres seguir", "respuesta = _es.pedir('¿Quieres seguir? ')"),
    ("pregunta cómo estás y muestra hola", "respuesta = _es.pedir('¿Cómo estás? ')\nprint('hola')"),
    ("nombre vale pregunta cómo te llamas", "nombre = _es.pedir('¿Cómo te llamas? ')"),
    ("color vale pregunta cuál es tu color favorito", "color = _es.pedir('¿Cuál es tu color favorito? ')"),
    ("x vale pregunta qué hora es", "x = _es.pedir('¿Qué hora es? ')"),
    ("si pregunta cómo estás es bien muestra genial", "if _es.pedir('¿Cómo estás? ') == 'bien':\n    print('genial')"),
    # Pedir dentro de otra orden.
    ("edad vale pide la edad", "edad = _es.pedir('Edad: ')"),
    ("nombre vale pregunta tu nombre", "nombre = _es.pedir('Nombre: ')"),
    ("n vale pide un número", "n = _es.pedir_numero('Número: ')"),
    ("n vale pide un número entero", "n = _es.sentencias_pedir_entero('Número: ')"),
    ("total vale pide un número más 1", "total = _es.pedir_numero('Número: ') + 1"),
    ("espera a que pulse enter", "input('Pulsa Enter para seguir...')"),
    ("espera a que pulse Enter", "input('Pulsa Enter para seguir...')"),
    ("espera a que el usuario pulse intro", "input('Pulsa Enter para seguir...')"),
    ("pulsa enter para continuar", "input('Pulsa Enter para seguir...')"),
    ("haz una pausa", "input('Pulsa Enter para seguir...')"),
    ("pausa hasta que pulse una tecla", "input('Pulsa Enter para seguir...')"),
    ("espera 2 segundos", "time.sleep(2)"),
    ("espera 2 minutos", "time.sleep(120)"),
    ("espera un momento", "time.sleep(1)"),
    ("espera medio segundo", "time.sleep(0.5)"),
]


@pytest.mark.parametrize("frase, esperado", PEDIR_Y_ESPERAR)
def test_pedir_y_esperar(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Decidir
# ---------------------------------------------------------------------------

DECIDIR = [
    ("si edad mayor que 18 muestra adulto", "if edad > 18:\n    print('adulto')"),
    ("si x es 5 entonces muestra hola", "if x == 5:\n    print('hola')"),
    ("cuando x es 5 muestra hola", "if x == 5:\n    print('hola')"),
    ("siempre que x sea positivo muestra x", "if x > 0:\n    print(x)"),
    ("suponiendo que x sea par muestra par", "if x % 2 == 0:\n    print('par')"),
    ("en caso de que x sea 0 muestra cero", "if x == 0:\n    print(0)"),
    ("solo si x es 1 muestra uno", "if x == 1:\n    print(1)"),
    ("si es el programa principal muestra hola", "if __name__ == '__main__':\n    print('hola')"),
    ("si x es 5 muestra hola o si x es 6 muestra seis", "if x == 5:\n    print('hola')\nelif x == 6:\n    print(6)"),
    # «y si» / «pero si» es otro «si» al lado del primero, no dentro de él.
    ("si x es 5 muestra hola y si x es 6 muestra seis", "if x == 5:\n    print('hola')\nif x == 6:\n    print(6)"),
    ("si x es 5 muestra hola pero si x es 6 muestra seis", "if x == 5:\n    print('hola')\nif x == 6:\n    print(6)"),
    ("si x es mayor que 5 muestra grande y si no muestra pequeño", "if x > 5:\n    print('grande')\nelse:\n    print('pequeño')"),
    # Dentro de un bucle, el «y si» sigue dentro del bucle.
    (
        "para cada n en lista si n es par muestra n y si n es 3 muestra tres",
        "for n in lista:\n    if n % 2 == 0:\n        print(n)\n    if n == 3:\n        print(3)",
    ),
]


@pytest.mark.parametrize("frase, esperado", DECIDIR)
def test_decidir(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Repetir: mientras, hasta que, veces, contar
# ---------------------------------------------------------------------------

REPETIR = [
    ("mientras x menor que 10 suma 1 a x", "while x < 10:\n    x += 1"),
    ("repite mientras x menor que 10 suma 1 a x", "while x < 10:\n    x += 1"),
    ("mientras x no sea 10 suma 1 a x", "while x != 10:\n    x += 1"),
    ("repite hasta que x sea 10 suma 1 a x", "while not x == 10:\n    x += 1"),
    ("hasta que x valga 10 suma 1 a x", "while not x == 10:\n    x += 1"),
    ("repite hasta que x mayor que 10 suma 1 a x", "while not x > 10:\n    x += 1"),
    ("mientras haya elementos en lista quita el último de lista", "while lista:\n    lista.pop()"),
    ("mientras queden elementos en lista quita el último de lista", "while lista:\n    lista.pop()"),
    ("mientras lista tenga elementos quita el último de lista", "while lista:\n    lista.pop()"),
    ("mientras lista no esté vacía quita el último de lista", "while lista:\n    lista.pop()"),
    ("mientras queden frutas quita el último de frutas", "while frutas:\n    frutas.pop()"),
    ("hasta que no quede nada en lista quita el último de lista", "while lista:\n    lista.pop()"),
    # Con un número, «mientras queden» es mientras sea más que cero.
    ("mientras queden vidas resta 1 a vidas", "while vidas > 0:\n    vidas -= 1"),
    ("mientras haya vidas resta 1 a vidas", "while vidas > 0:\n    vidas -= 1"),
    ("repite hasta que no queden vidas resta 1 a vidas", "while vidas > 0:\n    vidas -= 1"),
    ("hasta que lista esté vacía quita el último de lista", "while lista:\n    lista.pop()"),
    ("repite hasta vaciar lista quita el último de lista", "while lista:\n    lista.pop()"),
    ("repite siempre muestra hola", "while True:\n    print('hola')"),
    ("repite para siempre muestra hola", "while True:\n    print('hola')"),
    ("bucle infinito muestra hola", "while True:\n    print('hola')"),
    ("repite en bucle muestra hola", "while True:\n    print('hola')"),
    ("una y otra vez muestra hola", "while True:\n    print('hola')"),
    ("mientras x igual a 0 suma 1 a x", "while x == 0:\n    x += 1"),
    # «está» delante de algo que vale verdadero o falso.
    ("mientras no esté terminado muestra hola", "while not terminado:\n    print('hola')"),
    ("repite hasta que esté terminado muestra hola", "while not terminado:\n    print('hola')"),
    ("si está terminado muestra fin", "if terminado:\n    print('fin')"),
    ("repite 3 veces muestra hola", "for vuelta in range(1, 4):\n    print('hola')"),
    ("repite 3 veces con i muestra i", "for i in range(1, 4):\n    print(i)"),
    ("haz esto 2 veces muestra hola", "for vuelta in range(1, 3):\n    print('hola')"),
    ("repite n veces muestra hola", "for vuelta in range(1, n + 1):\n    print('hola')"),
    ("cuenta de 1 a 5 y muestra n", "for n in range(1, 6):\n    print(n)"),
    ("cuenta del 1 al 10 muestra n", "for n in range(1, 11):\n    print(n)"),
    ("cuenta hasta 3 con i muestra i", "for i in range(1, 4):\n    print(i)"),
    ("cuenta de 0 a 10 de 2 en 2 muestra n", "for n in range(0, 11, 2):\n    print(n)"),
    ("cuenta de 1 a 10 con paso 3 muestra n", "for n in range(1, 11, 3):\n    print(n)"),
    ("cuenta de 10 a 1 muestra n", "for n in range(10, 0, -1):\n    print(n)"),
    ("cuenta atrás desde 10 muestra n", "for n in range(10, 0, -1):\n    print(n)"),
    ("cuenta atrás desde 5 hasta 0 muestra n", "for n in range(5, -1, -1):\n    print(n)"),
    ("cuenta hacia atrás de 5 a 1 con i muestra i", "for i in range(5, 0, -1):\n    print(i)"),
    ("cuenta atrás desde 10 de 2 en 2 muestra n", "for n in range(10, 0, -2):\n    print(n)"),
    ("cuenta regresiva desde 3 muestra n", "for n in range(3, 0, -1):\n    print(n)"),
    ("repite desde 1 hasta 5 con i muestra i", "for i in range(1, 6):\n    print(i)"),
    ("repite de 1 a 3 muestra n", "for n in range(1, 4):\n    print(n)"),
    ("repite de 0 a 10 de 5 en 5 muestra n", "for n in range(0, 11, 5):\n    print(n)"),
]


@pytest.mark.parametrize("frase, esperado", REPETIR)
def test_repetir(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# Tras «hasta que» (y a menudo tras «mientras») se dice «sea», «llegue», «supere»...
CONDICIONES = [
    ("repite hasta que x sea mayor que 10", "while not x > 10:\n    pass"),
    ("repite hasta que x sea igual a 10", "while not x == 10:\n    pass"),
    ("repite hasta que x sea mayor o igual que 10", "while not x >= 10:\n    pass"),
    ("repite hasta que x no sea menor que 10", "while not x >= 10:\n    pass"),
    ("repite hasta que x supere 10", "while not x > 10:\n    pass"),
    ("hasta que x llegue a 10", "while not x >= 10:\n    pass"),
    ("hasta que contador alcance 5", "while not contador >= 5:\n    pass"),
    ("hasta que puntos sean mayores o iguales que 100", "while not puntos >= 100:\n    pass"),
    ("hasta que respuesta coincida con nombre", "while not respuesta == nombre:\n    pass"),
    ("hasta que la x sea mayor que 10", "while not x > 10:\n    pass"),
    ("repite hasta que vidas baje de 1", "while not vidas < 1:\n    pass"),
    ("mientras x sea menor que 10 suma 1 a x", "while x < 10:\n    x += 1"),
    ("mientras que x sea menor que 10 suma 1 a x", "while x < 10:\n    x += 1"),
    ("mientras x esté por debajo de 10 suma 1 a x", "while x < 10:\n    x += 1"),
    ("mientras puntos estén por encima de 5", "while puntos > 5:\n    pass"),
    ("mientras x no supere 10 suma 1 a x", "while x <= 10:\n    x += 1"),
    ("mientras respuesta sea distinta de fin", "while respuesta != 'fin':\n    pass"),
    ("mientras la respuesta no sea igual a fin", "while respuesta != 'fin':\n    pass"),
    ("si x sea mayor que 10 muestra x", "if x > 10:\n    print(x)"),
    ("si nota está por debajo de 5 muestra suspenso", "if nota < 5:\n    print('suspenso')"),
    ("si precio supera 100 muestra caro", "if precio > 100:\n    print('caro')"),
    ("si edad no pasa de 12 muestra niño", "if edad <= 12:\n    print('niño')"),
    ("si x es distinto de 10", "if x != 10:\n    pass"),
    ("si x no es mayor que 10", "if x <= 10:\n    pass"),
    ("si x no es menor que 10", "if x >= 10:\n    pass"),
    ("si los puntos son mayores que 10 muestra bien", "if puntos > 10:\n    print('bien')"),
    ("si a y b son iguales", "if a == b:\n    pass"),
    ("si a y b son lo mismo", "if a == b:\n    pass"),
    ("si a y b son diferentes", "if a != b:\n    pass"),
    ("si a y b no son iguales", "if a != b:\n    pass"),
    # Dos comparaciones unidas con «y»/«o» son una sola condición.
    ("si x es mayor que 0 y x es par", "if x > 0 and x % 2 == 0:\n    pass"),
    ("si x mayor que 0 y x es par", "if x > 0 and x % 2 == 0:\n    pass"),
    ("si x es par o x es mayor que 10 muestra x", "if x % 2 == 0 or x > 10:\n    print(x)"),
    ("mientras x sea mayor que 0 y x sea menor que 10", "while x > 0 and x < 10:\n    pass"),
    # Pero tras «y» puede venir lo que hay que hacer.
    ("si x es 5 y muestra hola", "if x == 5:\n    print('hola')"),
    ("si x es mayor que 0 y muestra x", "if x > 0:\n    print(x)"),
]


@pytest.mark.parametrize("frase, esperado", CONDICIONES)
def test_condiciones_con_sea(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


def test_sea_sin_igual_no_es_guardar() -> None:
    # «sea z igual a 2» guarda; «sea menor que 10» suelto no es nada.
    _igual("sea z igual a 2", "z = 2")
    for frase in ("sea menor que 10", "sea x el doble de y", "mientras haya tiempo"):
        with pytest.raises(ErrorEspanol):
            traducir(frase)


# ---------------------------------------------------------------------------
# Recorrer: para cada, recorre
# ---------------------------------------------------------------------------

RECORRER = [
    ("para cada n en lista muestra n", "for n in lista:\n    print(n)"),
    ("por cada n en lista muestra n", "for n in lista:\n    print(n)"),
    ("para cada letra en nombre muestra letra", "for letra in nombre:\n    print(letra)"),
    ("para cada n de 1 a 10 muestra n", "for n in range(1, 11):\n    print(n)"),
    ("para cada n del 1 al 10 muestra n", "for n in range(1, 11):\n    print(n)"),
    ("para cada n desde 1 hasta 10 muestra n", "for n in range(1, 11):\n    print(n)"),
    ("para cada n entre 1 y 10 muestra n", "for n in range(1, 11):\n    print(n)"),
    ("para cada n en el rango de 1 a 10 muestra n", "for n in range(1, 11):\n    print(n)"),
    ("para cada n de 10 a 1 muestra n", "for n in range(10, 0, -1):\n    print(n)"),
    ("para cada n de 0 a 20 de 5 en 5 muestra n", "for n in range(0, 21, 5):\n    print(n)"),
    ("para i desde 1 hasta 10 muestra i", "for i in range(1, 11):\n    print(i)"),
    ("para i = 0 hasta 10 con paso 5 muestra i", "for i in range(0, 11, 5):\n    print(i)"),
    ("para i de 1 hasta 10 con paso 2 muestra i", "for i in range(1, 11, 2):\n    print(i)"),
    ("para i entre 1 y 5 muestra i", "for i in range(1, 6):\n    print(i)"),
    ("para i entre 0 y 10 con paso 5 muestra i", "for i in range(0, 11, 5):\n    print(i)"),
    ("para i de 0 a 100 de 10 en 10 muestra i", "for i in range(0, 101, 10):\n    print(i)"),
    ("para i desde 10 hasta 0 de 2 en 2 muestra i", "for i in range(10, -1, -2):\n    print(i)"),
    ("para i entre 0 y 20 de 5 en 5 muestra i", "for i in range(0, 21, 5):\n    print(i)"),
    ("para cada fruta en frutas empezando por la última muestra fruta", "for fruta in reversed(frutas):\n    print(fruta)"),
    ("para cada n en lista desde el último muestra n", "for n in reversed(lista):\n    print(n)"),
    ("itera sobre lista muestra elemento", "for elemento in lista:\n    print(elemento)"),
    ("itera sobre frutas con f muestra f", "for f in frutas:\n    print(f)"),
    # Diccionarios: con dos variables, los pares; «valor», los valores.
    ("para cada clave y valor en persona muestra clave", "for clave, valor in persona.items():\n    print(clave)"),
    ("para cada nombre y edad en persona muestra nombre", "for nombre, edad in persona.items():\n    print(nombre)"),
    ("para cada valor en persona muestra valor", "for valor in persona.values():\n    print(valor)"),
    ("para cada clave en persona muestra clave", "for clave in persona:\n    print(clave)"),
    # Con la posición de cada elemento (la primera es la 1).
    ("para cada posición y fruta en frutas muestra posicion", "for posicion, fruta in enumerate(frutas, 1):\n    print(posicion)"),
    ("para cada índice y fruta en frutas muestra fruta", "for indice, fruta in enumerate(frutas, 1):\n    print(fruta)"),
    ("para cada fruta de frutas con su número muestra numero", "for numero, fruta in enumerate(frutas, 1):\n    print(numero)"),
    ("para cada fruta en frutas con su posición muestra fruta", "for posicion, fruta in enumerate(frutas, 1):\n    print(fruta)"),
    ("para cada fruta en frutas, con su número muestra numero", "for numero, fruta in enumerate(frutas, 1):\n    print(numero)"),
    ("para cada fruta y su posición en frutas muestra fruta", "for posicion, fruta in enumerate(frutas, 1):\n    print(fruta)"),
    ("para cada letra y su posición en nombre muestra letra", "for posicion, letra in enumerate(nombre, 1):\n    print(letra)"),
    ("para cada número y fruta en frutas muestra fruta", "for numero, fruta in enumerate(frutas, 1):\n    print(fruta)"),
    ("para cada palabra en palabras numerándolas muestra numero", "for numero, palabra in enumerate(palabras, 1):\n    print(numero)"),
    ("para cada fruta en frutas numeradas muestra fruta", "for numero, fruta in enumerate(frutas, 1):\n    print(fruta)"),
    # Dos listas a la vez.
    ("para cada fruta y precio en frutas y numeros muestra fruta", "for fruta, precio in zip(frutas, numeros):\n    print(fruta)"),
    ("para cada fruta y precio en frutas y numeros a la vez muestra fruta", "for fruta, precio in zip(frutas, numeros):\n    print(fruta)"),
    ("para cada fruta en frutas y precio en numeros muestra precio", "for fruta, precio in zip(frutas, numeros):\n    print(precio)"),
    ("para cada fruta de frutas y cada precio de numeros muestra fruta", "for fruta, precio in zip(frutas, numeros):\n    print(fruta)"),
    ("para cada fruta en frutas, y su precio en numeros, a la vez muestra fruta", "for fruta, precio in zip(frutas, numeros):\n    print(fruta)"),
    # Una variable y varios valores: los recorre uno a uno.
    ("para cada n en 1, 2 y 3 muestra n", "for n in [1, 2, 3]:\n    print(n)"),
    # Al revés.
    ("para cada n en lista al revés muestra n", "for n in reversed(lista):\n    print(n)"),
    ("para cada letra en nombre al revés muestra letra", "for letra in reversed(nombre):\n    print(letra)"),
    ("para cada n de 1 a 5 al revés muestra n", "for n in reversed(range(1, 6)):\n    print(n)"),
    ("para cada n en lista empezando por el final muestra n", "for n in reversed(lista):\n    print(n)"),
    ("para cada n en lista ordenada muestra n", "for n in sorted(lista):\n    print(n)"),
    ("recorre numeros muestra numero", "for numero in numeros:\n    print(numero)"),
    ("recorre lista y muestra cada uno", "for elemento in lista:\n    print(elemento)"),
    ("recorre frutas con su posición muestra fruta", "for posicion, fruta in enumerate(frutas, 1):\n    print(fruta)"),
    ("recorre frutas numerando muestra numero", "for numero, fruta in enumerate(frutas, 1):\n    print(numero)"),
    ("recorre frutas al revés muestra fruta", "for fruta in reversed(frutas):\n    print(fruta)"),
    ("recorre frutas y numeros a la vez muestra fruta", "for fruta, numero in zip(frutas, numeros):\n    print(fruta)"),
    ("recorre frutas con f muestra f", "for f in frutas:\n    print(f)"),
]


@pytest.mark.parametrize("frase, esperado", RECORRER)
def test_recorrer(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


SALIR_Y_SALTAR = [
    ("detén el bucle", "break"),
    ("interrumpe el bucle", "break"),
    ("para de repetir", "break"),
    ("salta a la siguiente vuelta", "continue"),
    ("pasa al siguiente", "continue"),
    ("sigue con el siguiente", "continue"),
    ("vuelve al principio del bucle", "continue"),
    ("sáltate este", "continue"),
    ("para cada n en lista pasa al siguiente si n es par", "for n in lista:\n    if n % 2 == 0:\n        continue"),
    ("para cada n en lista detén el bucle si n es 3", "for n in lista:\n    if n == 3:\n        break"),
    ("rompe el bucle", "break"),
    ("sal del bucle", "break"),
    ("para el bucle", "break"),
    ("rompe si x es 5", "if x == 5:\n    break"),
    ("para si x es 5", "if x == 5:\n    break"),
    ("salta a la siguiente", "continue"),
    ("salta a la siguiente si n es par", "if n % 2 == 0:\n    continue"),
    ("sigue si n es par", "if n % 2 == 0:\n    continue"),
    ("no hagas nada", "pass"),
    # El «si no» de un bucle: lo que se hace si el bucle acaba sin cortarse.
    (
        "para cada n en lista: si n es 5: rompe. si el bucle termina sin romperse: muestra no está",
        "for n in lista:\n    if n == 5:\n        break\nelse:\n    print('no está')",
    ),
    (
        "mientras x menor que 5: suma 1 a x. si el bucle termina sin romperse: muestra fin",
        "while x < 5:\n    x += 1\nelse:\n    print('fin')",
    ),
    ("para cada n en lista: muestra n. si nunca se rompe: muestra todos", "for n in lista:\n    print(n)\nelse:\n    print('todos')"),
]


@pytest.mark.parametrize("frase, esperado", SALIR_Y_SALTAR)
def test_salir_y_saltar(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Funciones
# ---------------------------------------------------------------------------

FUNCIONES = [
    ("función saludar", "def saludar():\n    pass"),
    ("función sumar con a y b", "def sumar(a, b):\n    pass"),
    ("función doble de x devuelve x por 2", "def doble(x):\n    return x * 2"),
    ("define la función saludar con nombre", "def saludar(nombre):\n    pass"),
    ("crea una función llamada saludar", "def saludar():\n    pass"),
    ("crea una función llamada saludar que recibe nombre", "def saludar(nombre):\n    pass"),
    ("define una función que se llama saludar", "def saludar():\n    pass"),
    ("haz una función saludar", "def saludar():\n    pass"),
    ("escribe una función llamada doble con x", "def doble(x):\n    pass"),
    ("función f sin parámetros", "def f():\n    pass"),
    ("función f que no recibe nada", "def f():\n    pass"),
    ("función sumar con a, b y c", "def sumar(a, b, c):\n    pass"),
    ("función sumar con a, b y c: devuelve a más b más c", "def sumar(a, b, c):\n    return a + b + c"),
    # Un dato que se puede no dar.
    ("función saludar con nombre y saludo opcional", "def saludar(nombre, saludo=None):\n    pass"),
    # Datos con un valor por defecto.
    ("función saludar con nombre que por defecto es Ana", "def saludar(nombre='Ana'):\n    pass"),
    ("función saludar con nombre por defecto Ana", "def saludar(nombre='Ana'):\n    pass"),
    ("función saludar con nombre = Ana", "def saludar(nombre='Ana'):\n    pass"),
    ("función saludar con nombre igual a Ana", "def saludar(nombre='Ana'):\n    pass"),
    ("función saludar con nombre que vale Ana", "def saludar(nombre='Ana'):\n    pass"),
    ("función saludar con saludo y nombre que por defecto es Ana", "def saludar(saludo, nombre='Ana'):\n    pass"),
    ("función f con a = 1 y b = 2", "def f(a=1, b=2):\n    pass"),
    ("función potencia con base y exponente que por defecto es 2", "def potencia(base, exponente=2):\n    pass"),
    # Cualquier cantidad de datos.
    ("función sumar con varios números", "def sumar(*numeros):\n    pass"),
    ("función media con muchos números", "def media(*numeros):\n    pass"),
    ("función sumar que recibe varios números", "def sumar(*numeros):\n    pass"),
    ("función sumar con todos los números", "def sumar(*numeros):\n    pass"),
    ("función sumar con cualquier cantidad de números", "def sumar(*numeros):\n    pass"),
    ("función media de un número cualquiera de notas", "def media(*notas):\n    pass"),
    ("función saludar a tantas personas como quieras", "def saludar(*personas):\n    pass"),
    # Tras «que», lo que hace la función (si empieza como una orden).
    ("función saludar que muestra hola", "def saludar():\n    print('hola')"),
    ("función doble de x que devuelve x por 2", "def doble(x):\n    return x * 2"),
    ("función f con a y b que devuelve a más b", "def f(a, b):\n    return a + b"),
    ("crea una función llamada saludar que muestra hola", "def saludar():\n    print('hola')"),
    ("función saludar que recibe nombre y edad", "def saludar(nombre, edad):\n    pass"),
    # Un dato que se llama «e» (la «e» no une nada aquí).
    ("función comprobar con e", "def comprobar(e):\n    pass"),
    ("función f con a y e", "def f(a, e):\n    pass"),
    ("función pares de n que para cada i de 1 a n produce i", "def pares(n):\n    for i in range(1, n + 1):\n        yield i"),
    ("función llamada media con cualquier cantidad de notas", "def media(*notas):\n    pass"),
    # Devolver.
    ("función extremos: devuelve a y b", "def extremos():\n    return a, b"),
    ("función signo de n: devuelve 1 si n mayor que 0", "def signo(n):\n    if n > 0:\n        return 1"),
    ("devuelve x más 1", "return x + 1"),
    ("devuelve a y b", "return a, b"),
    ("devuelve x y x por 2", "return x, x * 2"),
    ("devuelve x si x mayor que 0 si no devuelve 0", "return x if x > 0 else 0"),
    ("devuelve a si a mayor que b, si no, b", "return a if a > b else b"),
    (
        "función signo de n: devuelve 1 si n mayor que 0 si no devuelve menos 1",
        "def signo(n):\n    return 1 if n > 0 else -1",
    ),
    ("devuelve el mínimo de lista y el máximo de lista", "return min(lista), max(lista)"),
    ("devuelve verdadero", "return True"),
    ("devuelve nada", "return None"),
    ("sal de la función", "return"),
    ("devuelve", "return"),
    ("vuelve si x es 0", "if x == 0:\n    return"),
    # Ir dando valores.
    ("función pares: produce 2", "def pares():\n    yield 2"),
    ("función cuenta de n: entrega n", "def cuenta(n):\n    yield n"),
    ("función f: produce n al cuadrado", "def f():\n    yield n ** 2"),
    ("función f: va dando x", "def f():\n    yield x"),
    ("función f: cede x", "def f():\n    yield x"),
    ("función todos: produce todos los de lista", "def todos():\n    yield from lista"),
    ("función todos: produce uno a uno los elementos de lista", "def todos():\n    yield from lista"),
    ("global puntos", "global puntos"),
]


@pytest.mark.parametrize("frase, esperado", FUNCIONES)
def test_funciones(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


def test_devolver_una_condicion_no_son_dos_valores() -> None:
    # «y» entre dos comparaciones es un «y» lógico, no dos resultados.
    _igual("devuelve x mayor que 1 y menor que 9", "return x > 1 and x < 9")
    _igual("devuelve hola y adiós", "return 'hola y adiós'")


def test_genera_no_es_producir() -> None:
    # «genera» es provocar un error, no ir dando valores.
    _igual("genera un error de valor", "raise ValueError")


# ---------------------------------------------------------------------------
# Errores
# ---------------------------------------------------------------------------

ERRORES = [
    ("comprueba que x mayor que 0", "assert x > 0"),
    (
        "asegúrate de que x mayor que 0 si no di x tiene que ser positivo",
        "assert x > 0, f'{_es.texto(x)} tiene que ser positivo'",
    ),
    ("lanza un error de valor diciendo 'edad incorrecta'", "raise ValueError('edad incorrecta')"),
    ("lanza un error", "raise Exception"),
    ("lanza otro error", "raise Exception"),
    ("lanza un nuevo error diciendo algo raro", "raise Exception('algo raro')"),
    (
        "lanza un error de valor diciendo 'edad incorrecta' si edad menor que 0",
        "if edad < 0:\n    raise ValueError('edad incorrecta')",
    ),
    ("da error diciendo algo raro", "raise Exception('algo raro')"),
    (
        "intenta muestra 10 entre x si falla muestra no se puede",
        "try:\n    print(10 / x)\nexcept Exception:\n    print('no se puede')",
    ),
    (
        "intenta muestra 10 entre x si falla muestra el error",
        "try:\n    print(10 / x)\nexcept Exception:\n    print(_es.sentencias_error())",
    ),
    (
        "intenta muestra 1 entre 0 si falla muestra qué ha fallado",
        "try:\n    print(1 / 0)\nexcept Exception:\n    print(_es.sentencias_error())",
    ),
    (
        "intenta muestra 1 entre 0 si falla muestra el mensaje del error",
        "try:\n    print(1 / 0)\nexcept Exception:\n    print(_es.sentencias_error())",
    ),
    (
        "intenta muestra 1 entre 0 si falla muestra por qué ha fallado",
        "try:\n    print(1 / 0)\nexcept Exception:\n    print(_es.sentencias_error())",
    ),
    (
        "intenta muestra 10 entre x si hay un error de división muestra no",
        "try:\n    print(10 / x)\nexcept ZeroDivisionError:\n    print('no')",
    ),
    (
        "intenta muestra 10 entre x si falla por error de valor muestra no",
        "try:\n    print(10 / x)\nexcept ValueError:\n    print('no')",
    ),
    (
        "intenta muestra 10 entre x si hay un error de valor o de tipo muestra no",
        "try:\n    print(10 / x)\nexcept (ValueError, TypeError):\n    print('no')",
    ),
    (
        "intenta muestra 10 entre x si hay un error de valor o un error de tipo muestra no",
        "try:\n    print(10 / x)\nexcept (ValueError, TypeError):\n    print('no')",
    ),
    (
        "intenta muestra 10 entre x si falla por un error de valor muestra no si falla por otra cosa muestra otra",
        "try:\n    print(10 / x)\nexcept ValueError:\n    print('no')\nexcept Exception:\n    print('otra')",
    ),
    (
        "intenta muestra 10 entre x si hay un error de división muestra no si hay otro error muestra el error",
        "try:\n    print(10 / x)\nexcept ZeroDivisionError:\n    print('no')\nexcept Exception:\n    print(_es.sentencias_error())",
    ),
    (
        "intenta muestra 10 entre x si falla por error de valor muestra no con cualquier otro error muestra otro",
        "try:\n    print(10 / x)\nexcept ValueError:\n    print('no')\nexcept Exception:\n    print('otro')",
    ),
    (
        "intenta x vale 1 entre 0 si falla muestra no si no falla muestra x al final muestra fin",
        "try:\n    x = 1 / 0\nexcept Exception:\n    print('no')\nelse:\n    print(x)\nfinally:\n    print('fin')",
    ),
    ("intenta muestra 1 entre 0 si falla vuelve a lanzar el error", "try:\n    print(1 / 0)\nexcept Exception:\n    raise"),
    ("intenta muestra 1 entre 0 si falla relanza", "try:\n    print(1 / 0)\nexcept Exception:\n    raise"),
    ("intenta muestra 1 entre 0 si falla propaga el error", "try:\n    print(1 / 0)\nexcept Exception:\n    raise"),
    ("intenta muestra 1 entre 0 si falla deja pasar el error", "try:\n    print(1 / 0)\nexcept Exception:\n    raise"),
    ("intenta muestra 1 entre 0 si falla lanza el error", "try:\n    print(1 / 0)\nexcept Exception:\n    raise"),
    ("intenta muestra 1 entre 0 si falla lanza el error otra vez", "try:\n    print(1 / 0)\nexcept Exception:\n    raise"),
    ("intenta muestra 1 entre 0 si falla lanza el error de nuevo", "try:\n    print(1 / 0)\nexcept Exception:\n    raise"),
    ("intenta muestra 1 entre 0 si falla lánzalo de nuevo", "try:\n    print(1 / 0)\nexcept Exception:\n    raise"),
    ("intenta muestra 1 entre 0 si falla vuelve a lanzarlo", "try:\n    print(1 / 0)\nexcept Exception:\n    raise"),
    # «un error» es un error nuevo, no el mismo otra vez.
    ("intenta muestra 1 entre 0 si falla lanza un error de valor", "try:\n    print(1 / 0)\nexcept Exception:\n    raise ValueError"),
]


@pytest.mark.parametrize("frase, esperado", ERRORES)
def test_errores(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


def test_el_error_fuera_de_si_falla_es_un_texto() -> None:
    _igual("muestra el error", "print('el error')")
    # Sin artículo, «error» es una palabra más (ya lo era antes).
    _igual("intenta muestra 1 entre 0 si falla muestra error", "try:\n    print(1 / 0)\nexcept Exception:\n    print('error')")


def test_volver_a_lanzar_fuera_de_si_falla_no_se_entiende() -> None:
    for frase in ("vuelve a lanzar el error", "lanza el error de nuevo", "si hay otro error"):
        with pytest.raises(ErrorEspanol):
            traducir(frase)


# ---------------------------------------------------------------------------
# Frases parecidas que no son estas órdenes
# ---------------------------------------------------------------------------


def test_para_tambien_es_romper_y_para_terminar_es_al_final() -> None:
    _igual("para", "break")
    salida = correr("intenta\n  muestra 1\nsi falla\n  muestra mal\npara terminar\n  muestra fin")
    assert salida == ["1", "fin"]


def test_pausa_de_segundos_no_espera_a_enter() -> None:
    _igual("pausa 2 segundos", "time.sleep(2)")


def test_muestra_el_valor_de_no_tapa_otras_frases() -> None:
    _igual("muestra el valor de pi", "print(math.pi)")
    _igual("muestra el valor de nombre en persona", "print(persona['nombre'])")
    _igual("muestra 2 veces 3", "print(2 * 3)")
    # «el contenido de» un archivo es leerlo, no enseñar la ruta.
    assert traducir("muestra el contenido de ruta") != "print(ruta)"


def test_frases_raras_dan_error_y_no_codigo_raro() -> None:
    # Antes salían cosas como «for n in 'en'» o una variable «salta_si_n».
    for frase in (
        "para cada n en lista si n es par continúa muestra n",
        "para cada n en lista salta si n es par muestra n",
        "función es par de n: devuelve n es par",
        # «que» no es el nombre de una función, ni «hola nombre» una cuenta.
        "función que muestra hola",
        "calcula hola nombre",
    ):
        with pytest.raises(ErrorEspanol):
            traducir(frase)
    _igual("salta si n vale 3", "if n == 3:\n    continue")
    # «que por defecto es Ana» sigue hablando del dato, no de lo que hace la función.
    _igual("función saludar con nombre que por defecto es Ana", "def saludar(nombre='Ana'):\n    pass")
    # «sea» no es una variable nueva: «hasta que x sea igual a 10» es una pregunta.
    _igual("repite hasta que x sea igual a 10", "while not x == 10:\n    pass")
    _igual("para cada letra en hola muestra letra", "for letra in 'hola':\n    print(letra)")


def test_dos_variables_cualesquiera_no_cuentan_posiciones() -> None:
    # Solo «posición», «índice»... o «número y fruta en frutas» cuentan las vueltas.
    _igual("para cada i y n en lista muestra n", "for i, n in lista:\n    print(n)")
    _igual("para cada a y b en lista muestra a", "for a, b in lista:\n    print(a)")
    _igual("para cada n en lista y muestra n", "for n in lista:\n    print(n)")


def test_muestra_una_funcion_con_varios_datos() -> None:
    # Si lo primero es una función, todos los valores son para ella.
    codigo = Traductor({}).traducir(
        "función sumar con varios números\n    devuelve la suma de numeros\n"
        "muestra sumar con 1, 2 y 3\nmuestra 1, 2 y 3\n"
    ).codigo
    assert codigo.splitlines()[2:] == ["print(sumar(1, 2, 3))", "print(1, 2, 3)"]


def test_muestra_funciones_segun_cuantos_datos_reciben() -> None:
    # Una función que recibe un dato no se come lo que va detrás de la «y».
    codigo = Traductor({}).traducir(
        "función signo de n\n    devuelve n\n"
        "función tres con a, b y c\n    devuelve a\n"
        "función grita con nombre\n    devuelve nombre\n"
        "muestra signo de 5 y signo de menos 3\nmuestra signo de 4 y 5\n"
        "muestra tres con 1, 2 y 6\nmuestra grita con Ana\n"
    ).codigo
    assert codigo.splitlines()[6:] == [
        "print(signo(5), signo(-3))",
        "print(signo(4), 5)",
        "print(tres(1, 2, 6))",
        "print(grita('Ana'))",
    ]


# ---------------------------------------------------------------------------
# Programas que se ejecutan
# ---------------------------------------------------------------------------


def test_programa_bucles_con_posicion_parejas_y_al_reves() -> None:
    programa = """
frutas vale pera, uva y kiwi
precios vale 2, 3 y 4
para cada posición y fruta en frutas
    muestra posicion fruta
para cada fruta y precio en frutas y precios
    muestra fruta cuesta precio
para cada fruta en frutas al revés
    muestra fruta
"""
    assert correr(programa) == [
        "1 pera", "2 uva", "3 kiwi",
        "pera cuesta 2", "uva cuesta 3", "kiwi cuesta 4",
        "kiwi", "uva", "pera",
    ]


def test_programa_diccionario_y_cuenta_atras() -> None:
    programa = """
persona vale diccionario con nombre Ana y edad 20
para cada clave y valor en persona
    muestra clave: valor
cuenta atrás desde 3
    muestra n
muestra ¡ya!
"""
    assert correr(programa) == ["nombre: Ana", "edad: 20", "3", "2", "1", "¡ya!"]


def test_programa_hasta_que_y_mientras_queden() -> None:
    programa = """
x vale 0
repite hasta que x sea 3
    suma 1 a x
muestra x
pila vale 1, 2 y 3
mientras queden elementos en pila
    muestra el último de pila
    quita el último de pila
"""
    assert correr(programa) == ["3", "3", "2", "1"]


def test_programa_hasta_que_sea_mayor_y_mientras_queden_vidas() -> None:
    programa = """
x vale 1
repite hasta que x sea mayor que 20
    x vale x por 2
muestra x
vidas vale 3
mientras queden vidas
    muestra vidas
    resta 1 a vidas
muestra fin
"""
    assert correr(programa) == ["32", "3", "2", "1", "fin"]


def test_programa_dos_formas_de_fallar() -> None:
    programa = """
para cada dato en 10, 0 y hola
    intenta
        muestra 100 entre dato
    si hay un error de división
        muestra no se puede dividir entre cero
    si hay otro error
        muestra el error
"""
    salida = correr(programa)
    assert salida[:2] == ["10", "no se puede dividir entre cero"]
    assert len(salida) == 3 and "texto" in salida[2]


def test_programa_pide_dentro_de_otra_orden_y_repite_lo_que_muestra() -> None:
    programa = """
edad vale pide la edad
si edad es mayor o igual que 18 muestra adulto si no muestra menor
n vale pide un número
muestra hola n veces
"""
    assert correr(programa, ["20", "2"]) == ["Edad: ", "adulto", "Número: ", "hola", "hola"]


def test_programa_pide_un_numero_entero_hasta_que_lo_sea() -> None:
    programa = """
n vale pide un número entero
para cada i de 1 a n
    muestra i
pide un número entero
muestra numero más 1
"""
    assert correr(programa, ["2,5", "hola", "3", "4.0"]) == [
        "Número: ",
        "Eso no es un número entero. Escribe un número sin decimales, por favor.",
        "Número: ",
        "Eso no es un número. Escribe un número, por favor.",
        "Número: ",
        "1",
        "2",
        "3",
        "Número: ",
        "5",
    ]


def test_programa_otra_condicion_dicha_de_muchas_formas() -> None:
    # «si no, si...» es otra condición (como «o si»), y luego aún puede venir un «si no».
    programa = """
para cada nota en 9, 7, 5 y 2
    si nota es mayor o igual que 9
        muestra sobresaliente
    si no, si nota es mayor o igual que 7
        muestra notable
    sino si nota es mayor o igual que 5
        muestra aprobado
    en otro caso
        muestra suspenso
"""
    assert correr(programa) == ["sobresaliente", "notable", "aprobado", "suspenso"]
    _igual(
        "si x es 1 muestra poco de lo contrario, si x es 3 muestra justo si no muestra mucho",
        "if x == 1:\n    print('poco')\nelif x == 3:\n    print('justo')\nelse:\n    print('mucho')",
    )


def test_programa_hace_preguntas() -> None:
    programa = """
pregunta cómo te llamas
muestra hola respuesta
si pregunta si quieres seguir es sí
    muestra seguimos
edad vale pregunta cuántos años tienes
muestra edad más 1
"""
    assert correr(programa, ["Ana", "sí", "20"]) == [
        "¿Cómo te llamas? ",
        "hola Ana",
        "¿Quieres seguir? ",
        "seguimos",
        "¿Cuántos años tienes? ",
        "21",
    ]


def test_programa_coordenadas_x_e_y() -> None:
    programa = """
x e y valen 1 y 2
intercambia x e y
muestra x e y
"""
    assert correr(programa) == ["2 1"]


def test_programa_si_no_del_bucle() -> None:
    programa = """
para cada n en 1, 3 y 5
    si n es par
        muestra encontrado
        rompe
si el bucle termina sin romperse
    muestra no hay pares
"""
    assert correr(programa) == ["no hay pares"]


def test_programa_funciones_con_valores_por_defecto_y_varios_datos() -> None:
    programa = """
función saludar con nombre que por defecto es mundo
    muestra hola nombre
saludar
saludar con Ana
función sumar con varios números
    devuelve la suma de numeros
muestra sumar con 1, 2 y 3
función extremos de lista
    devuelve el mínimo de lista y el máximo de lista
nums vale 4, 9 y 2
menor y mayor valen extremos de nums
muestra menor y mayor
"""
    assert correr(programa) == ["hola mundo", "hola Ana", "6", "2 9"]


def test_programa_muestra_funciones_con_uno_o_varios_datos() -> None:
    programa = """
función signo de n
    si n es mayor que 0
        devuelve 1
    devuelve menos 1
función doble de x
    devuelve x por 2
función total con cualquier cantidad de números
    devuelve la suma de numeros
función tres con a, b y c
    devuelve a más b más c
función grita con nombre
    devuelve nombre en mayúsculas
muestra signo de 5 y signo de menos 3
muestra doble de 4 y doble de 5
muestra doble de 4 y 5
muestra total con 1 y 2
muestra tres con 1, 2 y 6
muestra grita con Ana
"""
    assert correr(programa) == ["1 -1", "8 10", "8 5", "3", "9", "ANA"]


def test_programa_funcion_que_va_dando_valores() -> None:
    programa = """
función pares de n
    para cada i de 1 a n
        si i es par
            produce i
para cada p en pares de 6
    muestra p
"""
    assert correr(programa) == ["2", "4", "6"]


def test_programa_muestra_el_error_en_espanol() -> None:
    programa = """
intenta
    muestra 10 entre 0
si falla
    muestra el error
muestra sigo
"""
    assert correr(programa) == ["No se puede dividir entre cero.", "sigo"]


def test_programa_vuelve_a_lanzar_el_error() -> None:
    programa = """
función dividir con a y b
    intenta
        devuelve a entre b
    si falla
        muestra no se puede
        vuelve a lanzar el error
intenta
    dividir con 1 y 0
si falla
    muestra el error
"""
    assert correr(programa) == ["no se puede", "No se puede dividir entre cero."]


def test_programa_espera_a_que_pulse_enter() -> None:
    programa = """
muestra pulsa
espera a que pulse Enter
muestra seguimos
"""
    assert correr(programa, [""]) == ["pulsa", "Pulsa Enter para seguir...", "seguimos"]


def test_sesion_ejecuta_varias_a_la_vez() -> None:
    salida = []
    sesion = SesionPython(escribir=salida.append)
    assert sesion.ejecutar("a y b valen 1 y 2")
    assert sesion.ejecutar("intercambia a y b")
    assert sesion.ejecutar("muestra a y b")
    assert salida == ["2 1"]


def test_traductor_bloque_pendiente() -> None:
    assert Traductor({}).traducir("cuenta atrás desde 10").pendiente
    assert Traductor({}).traducir("para cada fruta y precio en frutas y precios").pendiente
