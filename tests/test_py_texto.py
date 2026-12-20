"""Python en español: el área de texto (mayúsculas, espacios, letras, buscar, formato...).

Cada caso es una frase como la escribiría una persona y el Python exacto que
tiene que salir (comparado como árbol, sin las importaciones). También hay
frases parecidas que NO son de texto (no se las pueden quedar estas formas) y
programas cortos que se ejecutan para ver lo que enseñan.
"""

from __future__ import annotations

import pytest

from test_python_es import CTX, _normal, correr, traducir
from transpilador.python_es.ayudas import Ayudas
from transpilador.python_es.diccionario import cargar
from transpilador.python_es.diccionario import texto as area_texto


def _igual(frase: str, esperado: str, ctx: dict = CTX) -> None:
    obtenido = traducir(frase, ctx)
    assert _normal(obtenido) == _normal(esperado), "%r\n  espera:  %s\n  obtiene: %s" % (frase, esperado, obtenido)


def _si(condicion: str, cuerpo: str = "print('sí')") -> str:
    return "if %s:\n    %s" % (condicion, cuerpo)


# ---------------------------------------------------------------------------
# Mayúsculas y minúsculas
# ---------------------------------------------------------------------------

MAYUSCULAS = [
    ("pon nombre con mayúscula inicial", "nombre = nombre.capitalize()"),
    ("pon mayúscula inicial a nombre", "nombre = nombre.capitalize()"),
    ("pon la primera letra de nombre en mayúscula", "nombre = nombre[:1].upper() + nombre[1:]"),
    ("pon texto como título", "texto = texto.title()"),
    ("convierte frase con cada palabra en mayúscula", "frase = frase.title()"),
    ("muestra nombre en mayúsculas", "print(nombre.upper())"),
    ("muestra nombre en mayúscula", "print(nombre.upper())"),
    ("muestra nombre todo en mayúsculas", "print(nombre.upper())"),
    ("muestra mayúsculas de nombre", "print(nombre.upper())"),
    ("muestra nombre pasado a mayúsculas", "print(nombre.upper())"),
    ("grito vale frase en mayúsculas", "grito = frase.upper()"),
    ("grito vale frase en letras mayúsculas", "grito = frase.upper()"),
    ("muestra nombre en minúsculas", "print(nombre.lower())"),
    ("muestra minúsculas de nombre", "print(nombre.lower())"),
    ("muestra 'HOLA' en minúsculas", "print('HOLA'.lower())"),
    ("muestra texto con mayúscula inicial", "print(texto.capitalize())"),
    ("muestra texto con la primera letra en mayúscula", "print(texto.capitalize())"),
    ("muestra texto como título", "print(texto.title())"),
    ("muestra texto con cada palabra en mayúscula", "print(texto.title())"),
    ("muestra nombre con las mayúsculas y minúsculas cambiadas", "print(nombre.swapcase())"),
    ("muestra nombre intercambiando mayúsculas y minúsculas", "print(nombre.swapcase())"),
    ("muestra (nombre más texto) en mayúsculas", "print((nombre + texto).upper())"),
    # El adjetivo se aplica a toda la cuenta de su izquierda.
    ("saludo vale 'hola ' más nombre en mayúsculas", "saludo = ('hola ' + nombre).upper()"),
    # En una variable: se cambia la variable.
    ("pasa nombre a mayúsculas", "nombre = nombre.upper()"),
    ("pon texto en mayúsculas", "texto = texto.upper()"),
    ("convierte frase a minúsculas", "frase = frase.lower()"),
    ("pon nombre en minúsculas", "nombre = nombre.lower()"),
    ("pasa a mayúsculas nombre", "nombre = nombre.upper()"),
    ("convierte nombre a mayúsculas", "nombre = nombre.upper()"),
    ("cambia nombre a mayúsculas", "nombre = nombre.upper()"),
    ("intercambia mayúsculas y minúsculas de texto", "texto = texto.swapcase()"),
]


@pytest.mark.parametrize("frase, esperado", MAYUSCULAS)
def test_mayusculas(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Espacios y letras que sobran
# ---------------------------------------------------------------------------

ESPACIOS = [
    ("muestra texto sin espacios a los lados", "print(texto.strip())"),
    ("muestra texto sin espacios al principio ni al final", "print(texto.strip())"),
    ("muestra texto limpio", "print(texto.strip())"),
    ("nombre limpio vale nombre recortado", "nombre_limpio = nombre.strip()"),
    ("muestra texto sin espacios al principio", "print(texto.lstrip())"),
    ("muestra texto sin espacios del principio", "print(texto.lstrip())"),
    ("muestra texto sin espacios a la izquierda", "print(texto.lstrip())"),
    ("muestra texto sin espacios al final", "print(texto.rstrip())"),
    ("muestra texto sin espacios a la derecha", "print(texto.rstrip())"),
    ("muestra texto sin espacios del final", "print(texto.rstrip())"),
    ("quita los espacios sobrantes de texto", "texto = texto.strip()"),
    ("limpia nombre", "nombre = nombre.strip()"),
    ("quita los espacios de los lados de nombre", "nombre = nombre.strip()"),
    ("quita los espacios del principio de texto", "texto = texto.lstrip()"),
    ("quita los espacios del final de frase", "frase = frase.rstrip()"),
    ("borra los espacios del principio de texto", "texto = texto.lstrip()"),
    ("quita los espacios de la izquierda de texto", "texto = texto.lstrip()"),
    ("quita los espacios de la derecha de texto", "texto = texto.rstrip()"),
]

QUITAR = [
    ("muestra texto sin espacios", "print(texto.replace(' ', ''))"),
    ("muestra texto sin ningún espacio", "print(texto.replace(' ', ''))"),
    ("muestra texto sin la letra o", "print(texto.replace('o', ''))"),
    ("muestra texto sin la a", "print(texto.replace('a', ''))"),
    ("muestra frase sin comas", "print(frase.replace(',', ''))"),
    ("muestra texto sin '!'", "print(texto.replace('!', ''))"),
    ("muestra texto sin vocales", "print(''.join(letra for letra in texto if letra.lower() not in 'aeiouáéíóúü'))"),
    ("muestra texto sin números", "print(''.join(letra for letra in texto if not letra.isdigit()))"),
    ("muestra frase sin tildes", "print(_es.texto_sin_tildes(frase))"),
    ("muestra frase sin acentos", "print(_es.texto_sin_tildes(frase))"),
    (
        "muestra frase sin signos de puntuación",
        "print(''.join(letra for letra in frase if letra.isalnum() or letra.isspace()))",
    ),
    ("quita las comas de texto", "texto = texto.replace(',', '')"),
    ("quita la letra a de frase", "frase = frase.replace('a', '')"),
    ("quita los espacios de texto", "texto = texto.replace(' ', '')"),
    ("quita las tildes de texto", "texto = _es.texto_sin_tildes(texto)"),
    ("quita las vocales de texto", "texto = ''.join(letra for letra in texto if letra.lower() not in 'aeiouáéíóúü')"),
    ("borra los puntos de frase", "frase = frase.replace('.', '')"),
    ("muestra frase sin puntos", "print(frase.replace('.', ''))"),
    ("muestra respuesta sin ceros", "print(respuesta.replace('0', ''))"),
    # Primero de dónde y luego qué.
    ("quita de texto las vocales", "texto = ''.join(letra for letra in texto if letra.lower() not in 'aeiouáéíóúü')"),
    ("quita de frase las comas", "frase = frase.replace(',', '')"),
    ("borra de frase la letra a", "frase = frase.replace('a', '')"),
    ("borra de nombre los espacios", "nombre = nombre.replace(' ', '')"),
    ("quita de texto los signos de puntuación", "texto = ''.join(letra for letra in texto if letra.isalnum() or letra.isspace())"),
]

LADOS_Y_TROZOS = [
    # Un signo (no espacios) solo a los lados, al principio o al final.
    ("muestra frase sin el punto del final", "print(frase.rstrip('.'))"),
    ("muestra frase sin los puntos al final", "print(frase.rstrip('.'))"),
    ("muestra frase sin guiones a los lados", "print(frase.strip('-'))"),
    ("muestra respuesta sin los ceros de delante", "print(respuesta.lstrip('0'))"),
    ("muestra respuesta sin ceros al principio", "print(respuesta.lstrip('0'))"),
    ("quita el punto del final de frase", "frase = frase.rstrip('.')"),
    ("quita el punto final de frase", "frase = frase.rstrip('.')"),
    ("quita los puntos del final de frase", "frase = frase.rstrip('.')"),
    ("quita los ceros del principio de respuesta", "respuesta = respuesta.lstrip('0')"),
    ("quita las comillas de los lados de texto", "texto = texto.strip('\"')"),
    ("quita los '!' del final de frase", "frase = frase.rstrip('!')"),
    # Espacios de más (a los lados y repetidos en medio).
    ("muestra texto sin espacios de más", "print(' '.join(texto.split()))"),
    ("muestra texto sin espacios repetidos", "print(' '.join(texto.split()))"),
    ("muestra texto con un solo espacio", "print(' '.join(texto.split()))"),
    ("quita los espacios de más de texto", "texto = ' '.join(texto.split())"),
    ("quita los espacios dobles de frase", "frase = ' '.join(frase.split())"),
    ("arregla los espacios de texto", "texto = ' '.join(texto.split())"),
    # Quitar letras del principio o del final de una variable.
    ("quita la primera letra de nombre", "nombre = nombre[1:]"),
    ("borra el primer carácter de texto", "texto = texto[1:]"),
    ("quita las 2 primeras letras de texto", "texto = texto[2:]"),
    ("quita los 3 primeros caracteres de texto", "texto = texto[3:]"),
    ("quita la última letra de nombre", "nombre = nombre[:-1]"),
    ("borra el último carácter de frase", "frase = frase[:-1]"),
    ("borra las 3 últimas letras de frase", "frase = frase[:-3]"),
    ("quita n últimas letras de texto", "texto = texto[:-n]"),
    # Poner delante.
    ("añade '¡' al principio de frase", "frase = '¡' + frase"),
    ("pon 'Hola, ' delante de nombre", "nombre = 'Hola, ' + nombre"),
    ("añade nombre al principio de texto", "texto = nombre + texto"),
]


@pytest.mark.parametrize("frase, esperado", ESPACIOS + QUITAR + LADOS_Y_TROZOS)
def test_espacios_y_quitar(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Cambiar trozos, partir y unir
# ---------------------------------------------------------------------------

CAMBIAR = [
    ("muestra texto cambiando 'o' por 'a'", "print(texto.replace('o', 'a'))"),
    ("muestra texto cambiando los espacios por guiones", "print(texto.replace(' ', '-'))"),
    ("muestra texto reemplazando 'hola' por 'adiós'", "print(texto.replace('hola', 'adiós'))"),
    ("muestra texto cambiando la o por la a", "print(texto.replace('o', 'a'))"),
    ("muestra texto cambiando las comas por nada", "print(texto.replace(',', ''))"),
    ("muestra reemplaza 'o' por 'a' en texto", "print(texto.replace('o', 'a'))"),
    ("cambia 'o' por 'a' en texto", "texto = texto.replace('o', 'a')"),
    ("cambia la letra a por la e en frase", "frase = frase.replace('a', 'e')"),
    ("cambia la a por la e en frase", "frase = frase.replace('a', 'e')"),
    ("reemplaza mundo por amigo en texto", "texto = texto.replace('mundo', 'amigo')"),
    ("sustituye los espacios por guiones en texto", "texto = texto.replace(' ', '-')"),
    # Las palabras sueltas son el texto que se cambia.
    ("muestra texto cambiando mundo por amigo", "print(texto.replace('mundo', 'amigo'))"),
    # Hay una variable «puntos» (un número), pero aquí son signos.
    ("cambia las comas por puntos en frase", "frase = frase.replace(',', '.')"),
]

PARTIR_Y_UNIR = [
    ("muestra lista de palabras de texto", "print(texto.split())"),
    ("muestra texto como lista de palabras", "print(texto.split())"),
    ("muestra texto como lista de líneas", "print(texto.splitlines())"),
    ("muestra la lista de líneas de texto", "print(texto.splitlines())"),
    ("muestra las palabras de texto", "print(texto.split())"),
    ("muestra texto en palabras", "print(texto.split())"),
    ("muestra texto palabra por palabra", "print(texto.split())"),
    ("muestra texto partido por ','", "print(texto.split(','))"),
    ("palabras vale texto separado por espacios", "palabras = texto.split()"),
    ("muestra texto partido por comas", "print(texto.split(','))"),
    ("muestra texto separado por guiones", "print(texto.split('-'))"),
    ("muestra parte texto por comas", "print(texto.split(','))"),
    ("muestra las líneas de texto", "print(texto.splitlines())"),
    ("muestra texto separado por líneas", "print(texto.splitlines())"),
    ("muestra las letras de nombre", "print(list(nombre))"),
    ("muestra nombre letra a letra", "print(list(nombre))"),
    ("muestra une palabras con ', '", "print(_es.unir(palabras, ', '))"),
    ("muestra une palabras con comas", "print(_es.unir(palabras, ', '))"),
    ("muestra une las letras de nombre sin espacios", "print(_es.unir(list(nombre), ''))"),
    ("saludo vale une frase y nombre", "saludo = _es.unir([frase, nombre], ' ')"),
    ("muestra palabras unidas con guiones", "print(_es.unir(palabras, '-'))"),
    ("muestra junta palabras", "print(_es.unir(palabras, ' '))"),
    ("muestra palabras unidas sin espacios", "print(_es.unir(palabras, ''))"),
    ("muestra une frutas con comas", "print(_es.unir(frutas, ', '))"),
]


@pytest.mark.parametrize("frase, esperado", CAMBIAR + PARTIR_Y_UNIR)
def test_cambiar_partir_unir(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Empieza, termina, sin mirar mayúsculas y comprobaciones
# ---------------------------------------------------------------------------

CONDICIONES = [
    ("si nombre empieza por 'A' muestra sí", _si("nombre.startswith('A')")),
    ("si nombre empieza por A muestra sí", _si("nombre.startswith('A')")),
    ("si nombre comienza con la letra a muestra sí", _si("nombre.startswith('a')")),
    ("si nombre no empieza por 'A' muestra sí", _si("not nombre.startswith('A')")),
    ("si archivo termina en '.txt' muestra sí", _si("archivo.endswith('.txt')")),
    ("si frase no termina en un punto muestra sí", _si("not frase.endswith('.')")),
    ("si frase acaba en punto muestra sí", _si("frase.endswith('.')")),
    ("si texto termina con la letra o muestra sí", _si("texto.endswith('o')")),
    ("si texto empieza por hola muestra sí", _si("texto.startswith('hola')")),
    ("si texto termina en mundo muestra sí", _si("texto.endswith('mundo')")),
    ("si nombre empieza por mayúscula muestra sí", _si("nombre[:1].isupper()")),
    ("si nombre no empieza con mayúscula muestra sí", _si("not nombre[:1].isupper()")),
    ("si frase empieza por minúscula muestra sí", _si("frase[:1].islower()")),
    # Sin mirar mayúsculas
    ("si nombre es ana sin mirar mayúsculas muestra sí", _si("nombre.lower() == 'ana'")),
    ("si respuesta es igual a frase ignorando las mayúsculas muestra sí", _si("respuesta.lower() == frase.lower()")),
    ("si respuesta no es si sin mirar mayúsculas muestra sí", _si("respuesta.lower() != 'si'")),
    ("si frase contiene hola sin mirar mayúsculas muestra sí", _si("'hola' in frase.lower()")),
    ("si nombre empieza por a sin mirar mayúsculas muestra sí", _si("nombre.lower().startswith('a')")),
    ("si archivo termina en '.TXT' sin mirar mayúsculas muestra sí", _si("archivo.lower().endswith('.txt')")),
    ("si respuesta es SI sin importar mayúsculas muestra sí", _si("respuesta.lower() == 'si'")),
    ("si nombre es Ana sin distinguir mayúsculas y minúsculas muestra sí", _si("nombre.lower() == 'ana'")),
    # Cómo es un texto
    ("si respuesta son cifras muestra sí", _si("respuesta.isdigit()")),
    ("si respuesta es todo números muestra sí", _si("respuesta.isdigit()")),
    ("si respuesta tiene solo cifras muestra sí", _si("respuesta.isdigit()")),
    ("si respuesta no son cifras muestra sí", _si("not respuesta.isdigit()")),
    ("si respuesta no es todo números muestra sí", _si("not respuesta.isdigit()")),
    ("si letra es una cifra muestra sí", _si("letra.isdigit()")),
    ("si nombre es todo letras muestra sí", _si("nombre.isalpha()")),
    ("si nombre tiene solo letras muestra sí", _si("nombre.isalpha()")),
    ("si nombre solo tiene letras muestra sí", _si("nombre.isalpha()")),
    ("si nombre no es todo letras muestra sí", _si("not nombre.isalpha()")),
    ("si letra es una letra muestra sí", _si("letra.isalpha()")),
    ("si clave es todo letras y números muestra sí", _si("clave.isalnum()")),
    ("si clave es alfanumérica muestra sí", _si("clave.isalnum()")),
    ("si clave no tiene solo letras y números muestra sí", _si("not clave.isalnum()")),
    ("si texto está en mayúsculas muestra sí", _si("texto.isupper()")),
    ("si texto está todo en mayúsculas muestra sí", _si("texto.isupper()")),
    ("si letra es mayúscula muestra sí", _si("letra.isupper()")),
    ("si texto no está en mayúsculas muestra sí", _si("not texto.isupper()")),
    ("si texto está en minúsculas muestra sí", _si("texto.islower()")),
    ("si letra es minúscula muestra sí", _si("letra.islower()")),
    ("si frase no está en minúsculas muestra sí", _si("not frase.islower()")),
    ("si texto es todo espacios muestra sí", _si("texto.isspace()")),
    ("si texto son solo espacios muestra sí", _si("texto.isspace()")),
    ("si respuesta está en blanco muestra sí", _si("respuesta.strip() == ''")),
    ("si respuesta no está en blanco muestra sí", _si("respuesta.strip() != ''")),
    ("si letra es una vocal muestra sí", _si("letra.lower() in 'aeiouáéíóúü'")),
    ("si letra es vocal muestra sí", _si("letra.lower() in 'aeiouáéíóúü'")),
    ("si letra no es vocal muestra sí", _si("letra.lower() not in 'aeiouáéíóúü'")),
    ("si letra es consonante muestra sí", _si("letra.isalpha() and letra.lower() not in 'aeiouáéíóúü'")),
    ("si palabra es palíndromo muestra sí", _si("_es.texto_es_palindromo(palabra)")),
    ("si palabra no es capicúa muestra sí", _si("not _es.texto_es_palindromo(palabra)")),
    # «está vacío» es de operadores, y sirve también para los textos.
    ("si texto está vacío muestra sí", _si("len(texto) == 0")),
    ("x vale nombre está en mayúsculas", "x = nombre.isupper()"),
    ("muestra respuesta son cifras", "print(respuesta.isdigit())"),
    (
        "mientras respuesta no son cifras pide respuesta",
        "while not respuesta.isdigit():\n    respuesta = _es.pedir('Respuesta: ')",
    ),
]


@pytest.mark.parametrize("frase, esperado", CONDICIONES)
def test_condiciones(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Qué tiene un texto, lo largo que es y el orden alfabético
# ---------------------------------------------------------------------------

TENER = [
    ("si respuesta tiene números", _si("any(letra.isdigit() for letra in respuesta)")),
    ("si respuesta tiene algún número", _si("any(letra.isdigit() for letra in respuesta)")),
    ("si respuesta tiene un número", _si("any(letra.isdigit() for letra in respuesta)")),
    ("si respuesta contiene cifras", _si("any(letra.isdigit() for letra in respuesta)")),
    ("si nombre no tiene ningún número", _si("not any(letra.isdigit() for letra in nombre)")),
    ("si nombre no tiene números", _si("not any(letra.isdigit() for letra in nombre)")),
    ("si respuesta tiene alguna mayúscula", _si("any(letra.isupper() for letra in respuesta)")),
    ("si respuesta tiene mayúsculas", _si("any(letra.isupper() for letra in respuesta)")),
    ("si respuesta tiene letras en mayúsculas", _si("any(letra.isupper() for letra in respuesta)")),
    ("si texto no tiene mayúsculas", _si("not any(letra.isupper() for letra in texto)")),
    ("si respuesta tiene minúsculas", _si("any(letra.islower() for letra in respuesta)")),
    ("si respuesta tiene letras", _si("any(letra.isalpha() for letra in respuesta)")),
    ("si respuesta tiene alguna letra", _si("any(letra.isalpha() for letra in respuesta)")),
    ("si respuesta no tiene letras", _si("not any(letra.isalpha() for letra in respuesta)")),
    ("si respuesta no tiene ninguna letra", _si("not any(letra.isalpha() for letra in respuesta)")),
    ("si frase tiene vocales", _si("any(letra.lower() in 'aeiouáéíóúü' for letra in frase)")),
    ("si texto tiene espacios", _si("' ' in texto")),
    ("si nombre no tiene espacios", _si("' ' not in nombre")),
    ("si respuesta tiene algún símbolo", _si("any(not letra.isalnum() and not letra.isspace() for letra in respuesta)")),
    ("si respuesta tiene caracteres especiales", _si("any(not letra.isalnum() and not letra.isspace() for letra in respuesta)")),
    ("si nombre no tiene signos", _si("not any(not letra.isalnum() and not letra.isspace() for letra in nombre)")),
    # Una letra, una cifra, un signo o una palabra concretos.
    ("si nombre tiene la letra a", _si("'a' in nombre")),
    ("si nombre tiene la letra y", _si("'y' in nombre")),
    ("si texto contiene la palabra mundo", _si("'mundo' in texto")),
    ("si respuesta tiene el número 7", _si("'7' in respuesta")),
    ("si texto tiene el símbolo '@'", _si("'@' in texto")),
    ("si nombre no tiene la letra e", _si("'e' not in nombre")),
    ("si nombre no tiene la letra y", _si("'y' not in nombre")),
    (
        "si texto tiene números y nombre tiene letras",
        _si("any(letra.isdigit() for letra in texto) and any(letra.isalpha() for letra in nombre)"),
    ),
]

LARGO = [
    ("si texto tiene más de 5 letras", _si("len(texto) > 5")),
    ("si frase tiene más de 3 palabras", _si("len(frase.split()) > 3")),
    ("si texto tiene más de 2 líneas", _si("len(texto.splitlines()) > 2")),
    ("si nombre tiene menos de 3 letras", _si("len(nombre) < 3")),
    ("si respuesta tiene al menos 8 caracteres", _si("len(respuesta) >= 8")),
    ("si nombre tiene como máximo 10 letras", _si("len(nombre) <= 10")),
    ("si texto tiene 10 letras", _si("len(texto) == 10")),
    ("si respuesta no tiene 4 letras", _si("len(respuesta) != 4")),
    ("si nombre no tiene más de 5 letras", _si("len(nombre) <= 5")),
    ("si nombre tiene más de n letras", _si("len(nombre) > n")),
    ("si nombre es más largo que frase", _si("len(nombre) > len(frase)")),
    ("si nombre es más corto que 5", _si("len(nombre) < 5")),
    ("si texto tiene más palabras que frase", _si("len(texto.split()) > len(frase.split())")),
    ("si nombre tiene menos letras que texto", _si("len(nombre) < len(texto)")),
    ("si nombre es igual de largo que frase", _si("len(nombre) == len(frase)")),
    ("si nombre tiene tantas letras como frase", _si("len(nombre) == len(frase)")),
    ("si lista es más larga que numeros", _si("len(lista) > len(numeros)")),
]

ORDEN = [
    ("si nombre es anagrama de frase", _si("_es.texto_es_anagrama(nombre, frase)")),
    ("si 'Roma' es anagrama de 'amor'", _si("_es.texto_es_anagrama('Roma', 'amor')")),
    ("si nombre y frase son anagramas", _si("_es.texto_es_anagrama(nombre, frase)")),
    ("si nombre no es anagrama de texto", _si("not _es.texto_es_anagrama(nombre, texto)")),
    ("si nombre tiene solo letras y espacios", _si("all(letra.isalpha() or letra.isspace() for letra in nombre)")),
    ("si nombre es todo letras y espacios", _si("all(letra.isalpha() or letra.isspace() for letra in nombre)")),
    ("si nombre no tiene solo letras y espacios", _si("not all(letra.isalpha() or letra.isspace() for letra in nombre)")),
    ("si nombre va antes que frase", _si("nombre.lower() < frase.lower()")),
    ("si nombre va antes que frase alfabéticamente", _si("nombre.lower() < frase.lower()")),
    ("si nombre viene antes que texto en el abecedario", _si("nombre.lower() < texto.lower()")),
    ("si nombre va después de 'Beto'", _si("nombre.lower() > 'beto'")),
    ("si nombre no va antes que frase", _si("nombre.lower() > frase.lower()")),
    ("si x va antes que n", _si("x < n")),
]


@pytest.mark.parametrize("frase, esperado", TENER + LARGO + ORDEN)
def test_tener_largo_orden(frase: str, esperado: str) -> None:
    _igual(frase + " muestra sí", esperado)


# ---------------------------------------------------------------------------
# Recorrer palabras y líneas; signos alrededor y en fila
# ---------------------------------------------------------------------------

RECORRER_Y_SIGNOS = [
    ("muestra texto sin la primera palabra", "print(' '.join(texto.split()[1:]))"),
    ("muestra texto sin la última palabra", "print(' '.join(texto.split()[:-1]))"),
    ("muestra texto con un guion entre cada letra", "print('-'.join(texto))"),
    ("muestra texto con comas entre las palabras", "print(', '.join(texto.split()))"),
    ("muestra texto con guiones en vez de espacios", "print(texto.replace(' ', '-'))"),
    ("muestra frase con la letra e en lugar de la a", "print(frase.replace('a', 'e'))"),
    ("muestra texto sin la palabra mundo", "print(texto.replace('mundo', ''))"),
    ("muestra frase sin el trozo 'ho'", "print(frase.replace('ho', ''))"),
    ("quita la palabra mundo de texto", "texto = texto.replace('mundo', '')"),
    ("quita el trozo hola de frase", "frase = frase.replace('hola', '')"),
    ("muestra la primera mitad de texto", "print(texto[:len(texto) // 2])"),
    ("muestra la segunda mitad de texto", "print(texto[len(texto) // 2:])"),
    ("muestra la mitad izquierda de texto", "print(texto[:len(texto) // 2])"),
    ("muestra la primera mitad de lista", "print(lista[:len(lista) // 2])"),
    ("muestra las letras pares de texto", "print(texto[1::2])"),
    ("muestra las letras impares de texto", "print(texto[::2])"),
    ("muestra las letras de nombre de dos en dos", "print(nombre[::2])"),
    ("muestra la posición de la letra m en texto", "print(_es.posicion(texto, 'm'))"),
    ("muestra texto con la primera letra de cada palabra en mayúscula", "print(texto.title())"),
    ("para cada palabra de texto muestra palabra", "for palabra in texto.split():\n    print(palabra)"),
    ("para cada palabra en frase muestra palabra", "for palabra in frase.split():\n    print(palabra)"),
    ("para cada línea de texto muestra linea", "for linea in texto.splitlines():\n    print(linea)"),
    ("muestra la letra del medio de texto", "print(texto[len(texto) // 2])"),
    ("muestra la letra central de nombre", "print(nombre[len(nombre) // 2])"),
    ("muestra una línea de 20 guiones", "print('-' * 20)"),
    ("muestra una fila de 5 '*'", "print('*' * 5)"),
    ("muestra una línea de 10 iguales", "print('=' * 10)"),
    ("muestra una raya de n guiones", "print('-' * n)"),
    ("muestra 10 asteriscos seguidos", "print('*' * 10)"),
    ("muestra 3 puntos seguidos", "print('.' * 3)"),
    ("muestra nombre entre comillas", "print('\"' + nombre + '\"')"),
    ("muestra nombre entre comillas simples", "print(\"'\" + nombre + \"'\")"),
    ("muestra hola entre paréntesis", "print('(hola)')"),
    ("muestra frase entre signos de exclamación", "print('¡' + frase + '!')"),
    ("muestra edad entre corchetes", "print('[' + _es.texto(edad) + ']')"),
    ("muestra 5 entre paréntesis", "print('(5)')"),
]


@pytest.mark.parametrize("frase, esperado", RECORRER_Y_SIGNOS)
def test_recorrer_y_signos(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Buscar, contar, letras por posición y trozos (la primera letra es la 1)
# ---------------------------------------------------------------------------

BUSCAR_Y_CONTAR = [
    ("muestra dónde aparece 'mundo' en texto", "print(texto.find('mundo') + 1)"),
    ("muestra busca la letra o en texto", "print(texto.find('o') + 1)"),
    ("muestra busca 'z' en texto", "print(texto.find('z') + 1)"),
    ("n vale busca 'a' en nombre", "n = nombre.find('a') + 1"),
    ("muestra en qué posición aparece 'o' en texto", "print(texto.find('o') + 1)"),
    ("muestra la última posición de 'o' en texto", "print(texto.rfind('o') + 1)"),
    ("muestra dónde aparece 'o' por última vez en texto", "print(texto.rfind('o') + 1)"),
    ("muestra cuántas veces aparece 'a' en texto", "print(texto.count('a'))"),
    ("muestra cuántas veces sale la letra o en texto", "print(texto.count('o'))"),
    ("n vale cuenta las comas de frase", "n = frase.count(',')"),
    ("muestra cuenta las 'a' de texto", "print(texto.count('a'))"),
    ("muestra cuántas veces está la o en texto", "print(texto.count('o'))"),
    ("muestra cuántas vocales tiene texto", "print(sum(1 for letra in texto.lower() if letra in 'aeiouáéíóúü'))"),
    ("n vale cuántas mayúsculas tiene frase", "n = sum(1 for letra in frase if letra.isupper())"),
    (
        "muestra cuántas consonantes tiene nombre",
        "print(sum(1 for letra in nombre.lower() if letra.isalpha() and letra not in 'aeiouáéíóúü'))",
    ),
    ("muestra cuenta las vocales de texto", "print(sum(1 for letra in texto.lower() if letra in 'aeiouáéíóúü'))"),
    ("muestra el número de vocales de texto", "print(sum(1 for letra in texto.lower() if letra in 'aeiouáéíóúü'))"),
    ("muestra cuántos espacios tiene texto", "print(texto.count(' '))"),
    ("muestra cuántas cifras tiene respuesta", "print(sum(1 for letra in respuesta if letra.isdigit()))"),
    ("muestra cuántas palabras tiene texto", "print(len(texto.split()))"),
    ("muestra el número de palabras de frase", "print(len(frase.split()))"),
    ("muestra cuenta las palabras de texto", "print(len(texto.split()))"),
    ("muestra cuántas líneas tiene texto", "print(len(texto.splitlines()))"),
    ("muestra cuántas letras tiene nombre", "print(len(nombre))"),
    # Palabras sueltas: son el texto que se busca o se cuenta.
    ("muestra dónde aparece mundo en texto", "print(texto.find('mundo') + 1)"),
    ("muestra busca mundo en texto", "print(texto.find('mundo') + 1)"),
    ("muestra cuántas veces aparece hola en texto", "print(texto.count('hola'))"),
]

POSICIONES = [
    ("muestra la primera letra de nombre", "print(nombre[0])"),
    ("muestra la última letra de nombre", "print(nombre[-1])"),
    ("muestra la letra 3 de texto", "print(texto[2])"),
    ("muestra la segunda letra de texto", "print(texto[1])"),
    ("muestra la letra número 2 de nombre", "print(nombre[1])"),
    ("muestra la letra n de texto", "print(texto[n - 1])"),
    ("muestra la letra en la posición 3 de texto", "print(texto[2])"),
    ("muestra la penúltima letra de nombre", "print(nombre[-2])"),
    ("muestra la inicial de nombre", "print(nombre[0])"),
    ("muestra el primer carácter de nombre", "print(nombre[0])"),
    ("muestra el último carácter de texto", "print(texto[-1])"),
    ("muestra la última palabra de texto", "print(texto.split()[-1])"),
    ("muestra la palabra 2 de texto", "print(texto.split()[1])"),
    ("muestra la primera palabra de texto", "print(texto.split()[0])"),
    ("muestra la primera línea de texto", "print(texto.splitlines()[0])"),
    ("muestra la línea 2 de texto", "print(texto.splitlines()[1])"),
    # Trozos: las dos letras incluidas.
    ("muestra las letras de la 2 a la 4 de texto", "print(texto[1:4])"),
    ("muestra los caracteres del 1 al 3 de nombre", "print(nombre[:3])"),
    ("muestra las letras 2 a 4 de texto", "print(texto[1:4])"),
    ("muestra de la letra 2 a la 4 de texto", "print(texto[1:4])"),
    ("muestra texto desde la letra 2 hasta la 4", "print(texto[1:4])"),
    ("muestra texto de la letra 2 a la 5", "print(texto[1:5])"),
    ("muestra texto desde la letra 3", "print(texto[2:])"),
    ("muestra texto a partir de la letra 3", "print(texto[2:])"),
    ("muestra las letras de texto desde la 3", "print(texto[2:])"),
    ("muestra texto hasta la letra 5", "print(texto[:5])"),
    ("muestra el trozo de texto de la letra 2 a la 4", "print(texto[1:4])"),
    ("muestra las letras de la a a la b de texto", "print(texto[a - 1:b])"),
    ("muestra las primeras 3 letras de nombre", "print(nombre[:3])"),
    ("muestra las 2 primeras letras de texto", "print(texto[:2])"),
    ("muestra las últimas 2 letras de nombre", "print(nombre[-2:])"),
    ("muestra las 3 últimas letras de texto", "print(texto[-3:])"),
    ("muestra nombre sin la primera letra", "print(nombre[1:])"),
    ("muestra texto sin las 2 primeras letras", "print(texto[2:])"),
    ("muestra nombre sin la última letra", "print(nombre[:-1])"),
    ("muestra texto sin las 3 últimas letras", "print(texto[:-3])"),
    ("muestra las iniciales de texto", "print(''.join(palabra[0].upper() for palabra in texto.split()))"),
]


@pytest.mark.parametrize("frase, esperado", BUSCAR_Y_CONTAR + POSICIONES)
def test_buscar_contar_posiciones(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Repetir, rellenar, alinear y números con formato
# ---------------------------------------------------------------------------

FORMATO = [
    ("muestra '-' repetido 10 veces", "print('-' * 10)"),
    ("linea vale '=' repetido 20 veces", "linea = '=' * 20"),
    ("muestra hola repetido 3 veces", "print('hola' * 3)"),
    ("muestra 7 repetido 3 veces", "print('7' * 3)"),
    ("muestra nombre repetido n veces", "print(nombre * n)"),
    ("muestra n con ceros delante hasta 3 cifras", "print(_es.texto(n).zfill(3))"),
    ("muestra x con 2 cifras", "print(_es.texto(x).zfill(2))"),
    ("muestra n con ceros a la izquierda hasta 5 cifras", "print(_es.texto(n).zfill(5))"),
    ("muestra n rellenado con ceros hasta 4 cifras", "print(_es.texto(n).zfill(4))"),
    ("muestra respuesta con ceros delante hasta 3 cifras", "print(respuesta.zfill(3))"),
    ("muestra nombre centrado en 20 espacios", "print(nombre.center(20))"),
    ("muestra texto centrado en 30 con asteriscos", "print(texto.center(30, '*'))"),
    ("muestra nombre centrado en 20", "print(nombre.center(20))"),
    ("muestra nombre alineado a la izquierda en 10", "print(nombre.ljust(10))"),
    ("muestra precio alineado a la derecha en 8", "print(_es.texto(precio).rjust(8))"),
    ("muestra nombre alineado a la derecha en 10 espacios", "print(nombre.rjust(10))"),
    ("muestra nombre alineado a la izquierda en 10 con puntos", "print(nombre.ljust(10, '.'))"),
    ("muestra precio con 2 decimales", "print(f'{precio:.2f}'.replace('.', ','))"),
    ("muestra precio con 0 decimales", "print(f'{precio:.0f}')"),
    ("muestra nota con 1 decimal", "print(f'{nota:.1f}'.replace('.', ','))"),
    ("muestra nota con n decimales", "print(f'{nota:.{n}f}'.replace('.', ','))"),
    ("muestra 10 entre 3 con 2 decimales", "print(f'{(10 / 3):.2f}'.replace('.', ','))"),
    ("muestra precio en euros", "print(f'{precio:.2f} €'.replace('.', ','))"),
    ("muestra 0,25 como porcentaje", "print(f'{0.25:.0%}')"),
    ("muestra x como porcentaje", "print(f'{x:.0%}')"),
    ("muestra 0,256 como porcentaje con 1 decimal", "print(f'{0.256:.1%}'.replace('.', ','))"),
    ("muestra nota entre 10 como porcentaje", "print(f'{(nota / 10):.0%}')"),
    ("muestra 1234567 con separador de miles", "print(f'{1234567:_}'.replace('.', ',').replace('_', '.'))"),
    (
        "muestra 1234567,891 con separador de miles y 2 decimales",
        "print(f'{1234567.891:_.2f}'.replace('.', ',').replace('_', '.'))",
    ),
    # Redondear (para hacer cuentas) es de funciones: no se confunde.
    ("muestra 3,14159 redondeado a 2 decimales", "print(round(3.14159, 2))"),
    # Letras y códigos
    ("muestra el código de la letra a", "print(ord('a'))"),
    ("muestra el código de 'A'", "print(ord('A'))"),
    ("muestra el número de la letra a", "print(ord('a'))"),
    ("muestra la letra con código 65", "print(chr(65))"),
    ("muestra la letra del código 97", "print(chr(97))"),
    ("muestra la letra con el número 97", "print(chr(97))"),
    ("muestra la letra con código n", "print(chr(n))"),
    ("para cada letra en el abecedario muestra letra", "for letra in 'abcdefghijklmnñopqrstuvwxyz':\n    print(letra)"),
    ("muestra el abecedario", "print('abcdefghijklmnñopqrstuvwxyz')"),
    ("muestra el abecedario en mayúsculas", "print('abcdefghijklmnñopqrstuvwxyz'.upper())"),
    ("mensaje vale 'hola' más salto de línea más 'adiós'", "mensaje = 'hola' + '\\n' + 'adiós'"),
    ("muestra nombre más tabulador más texto", "print(nombre + '\\t' + texto)"),
]


@pytest.mark.parametrize("frase, esperado", FORMATO)
def test_formato(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Frases parecidas que NO son de texto
# ---------------------------------------------------------------------------

NO_SON_DE_TEXTO = [
    ("quita 2 de lista", "lista.remove(2)"),
    ("quita 5 a puntos", "puntos -= 5"),
    ("mete manzana en lista", "lista.append('manzana')"),
    ("muestra lista sin repetidos", "print(set(lista))"),
    ("muestra el valor absoluto de -5", "print(abs(-5))"),
    ("muestra los números del 1 al 10", "print(range(1, 11))"),
    ("muestra los primeros 2 de lista", "print(lista[:2])"),
    ("muestra los últimos 2 de numeros", "print(numeros[-2:])"),
    ("si nombre es Ana muestra sí", _si("nombre == 'Ana'")),
    ("muestra hola mundo", "print('hola mundo')"),
    ("muestra el nombre de persona", "print(persona['nombre'])"),
    ("pon la edad de persona a 30", "persona['edad'] = 30"),
    ("muestra cuántos 2 hay en lista", "print(lista.count(2))"),
    ("muestra la posición de 3 en lista", "print(_es.posicion(lista, 3))"),
    ("muestra 10 entre 3 redondeado", "print(round(10 / 3))"),
    ("muestra numeros ordenados", "print(sorted(numeros))"),
    ("muestra nombre al revés", "print(nombre[::-1])"),
    ("muestra edad como texto", "print(_es.texto(edad))"),
    ("si frutas contiene pera muestra sí", _si("'pera' in frutas")),
    ("si 'a' está en nombre muestra sí", _si("'a' in nombre")),
    ("muestra el elemento 2 de lista", "print(lista[1])"),
    ("muestra el primero de lista", "print(lista[0])"),
    ("muestra el último de lista", "print(lista[-1])"),
    ("muestra principio y fin", "print('principio y fin')"),
    # «sin» con palabras que no son letras ni signos: es un texto.
    ("muestra sin comentarios", "print('sin comentarios')"),
    ("muestra hola sin más", "print('hola sin más')"),
    ("muestra café sin azúcar", "print('café sin azúcar')"),
    ("muestra el código postal", "print('el código postal')"),
    ("muestra letras", "print(letras)"),
    ("muestra las letras de letras", "print(list(letras))"),
    ("si lista está vacía muestra sí", _si("len(lista) == 0")),
    ("muestra numeros sin el primero", "print(numeros[1:])"),
    ("muestra lista sin el último", "print(lista[:-1])"),
    # Quitar o poner al principio de una lista es cosa de las listas.
    ("añade 0 al principio de lista", "lista.insert(0, 0)"),
    ("quita el último de lista", "lista.pop()"),
    ("muestra una lista de 5 ceros", "print([0] * 5)"),
    ("muestra cero", "print(0)"),
    # «tiene» y «contiene» con listas: que algo esté en la lista.
    ("si lista tiene 5 muestra sí", _si("5 in lista")),
    ("si lista contiene 5 muestra sí", _si("5 in lista")),
    ("si frutas tiene pera muestra sí", _si("'pera' in frutas")),
    ("para cada palabra en palabras muestra palabra", "for palabra in palabras:\n    print(palabra)"),
    ("para cada letra de texto muestra letra", "for letra in texto:\n    print(letra)"),
    ("muestra 10 entre 2", "print(10 / 2)"),
    ("si nombre y frase son iguales muestra sí", _si("nombre == frase")),
    ("si a y b muestra sí", _si("a and b")),
    ("muestra lista sin el primero", "print(lista[1:])"),
    ("quita de lista el 2", "lista.remove(2)"),
    ("borra de lista el elemento 2", "lista.pop(1)"),
    ("si x está entre 1 y 5 muestra sí", _si("1 <= x <= 5")),
]


def test_recorrer_un_archivo_no_parte_su_nombre() -> None:
    # «ruta» es el nombre de un archivo: sus palabras las lee «archivos».
    for frase in ("para cada palabra de ruta", "para cada línea de notas.txt", "para cada línea de archivo"):
        obtenido = traducir(frase, CTX)
        assert "ruta.split()" not in obtenido and "'notas.txt'.splitlines()" not in obtenido, obtenido
        assert "archivo.splitlines()" not in obtenido, obtenido


@pytest.mark.parametrize("frase, esperado", NO_SON_DE_TEXTO)
def test_frases_que_no_son_de_texto(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Programas que se ejecutan
# ---------------------------------------------------------------------------


def test_programa_mayusculas_y_espacios() -> None:
    programa = """
nombre vale '  ana lópez  '
pasa nombre a mayúsculas
muestra nombre sin espacios a los lados
limpia nombre
muestra nombre como título
muestra nombre en minúsculas con mayúscula inicial
"""
    assert correr(programa) == ["ANA LÓPEZ", "Ana López", "Ana lópez"]


def test_programa_letras_y_trozos() -> None:
    programa = """
palabra vale 'programa'
muestra la primera letra de palabra
muestra la última letra de palabra
muestra las letras de la 2 a la 4 de palabra
muestra palabra desde la letra 5
muestra palabra hasta la letra 3
muestra las 2 últimas letras de palabra
"""
    assert correr(programa) == ["p", "a", "rog", "rama", "pro", "ma"]


def test_programa_buscar_contar() -> None:
    programa = """
texto vale 'la casa de la playa'
muestra cuántas veces aparece 'la' en texto
muestra busca 'casa' en texto
muestra busca 'zzz' en texto
muestra cuántas palabras tiene texto
muestra cuántas vocales tiene texto
muestra la última posición de 'a' en texto
"""
    assert correr(programa) == ["3", "4", "0", "5", "7", "19"]


def test_programa_formato_de_numeros() -> None:
    programa = """
precio vale 2,5
muestra precio con 2 decimales
muestra precio en euros
muestra 0,256 como porcentaje con 1 decimal
muestra 1234567 con separador de miles
muestra 7 con ceros delante hasta 3 cifras
"""
    assert correr(programa) == ["2,50", "2,50 €", "25,6%", "1.234.567", "007"]


def test_programa_comprobaciones() -> None:
    programa = """
respuestas vale ['12', 'doce', 'Doce', '   ']
para cada respuesta en respuestas
    si respuesta son cifras
        muestra número
    si no
        si respuesta está en blanco
            muestra vacío
        si no
            si respuesta empieza por mayúscula
                muestra mayúscula
            si no
                muestra palabra
"""
    assert correr(programa) == ["número", "palabra", "mayúscula", "vacío"]


def test_programa_contrasena() -> None:
    programa = """
clave vale 'Hola123'
si clave tiene números muestra cifras
si clave tiene mayúsculas muestra mayúsculas
si clave no tiene espacios muestra sin espacios
si clave tiene más de 5 letras muestra larga
si clave tiene la letra H muestra hache
si clave tiene algún símbolo muestra símbolo
si clave va antes que 'adiós' muestra antes
si clave es más corta que 'abcdefgh' muestra corta
"""
    assert correr(programa) == ["cifras", "mayúsculas", "sin espacios", "larga", "hache", "corta"]


def test_programa_palabras_y_signos() -> None:
    programa = """
texto vale 'uno dos  tres'
para cada palabra de texto
    muestra palabra entre corchetes
muestra una línea de 5 guiones
muestra la letra del medio de 'abcde'
quita los espacios de más de texto
muestra texto entre comillas
frase vale 'hola.'
quita el punto del final de frase
pon la primera letra de frase en mayúscula
añade '¡' al principio de frase
muestra frase
"""
    assert correr(programa) == ["[uno]", "[dos]", "[tres]", "-----", "c", '"uno dos tres"', "¡Hola"]


def test_programa_trozos() -> None:
    programa = """
texto vale 'abcdef'
muestra la primera mitad de texto
muestra la segunda mitad de texto
muestra las letras pares de texto
muestra las letras impares de texto
muestra texto con un guion entre cada letra
muestra la posición de la letra c en texto
frase vale 'hola mundo feliz'
muestra frase sin la palabra mundo
muestra frase con comas entre las palabras
muestra frase con guiones en vez de espacios
"""
    assert correr(programa) == ["abc", "def", "bdf", "ace", "a-b-c-d-e-f", "3", "hola  feliz", "hola, mundo, feliz", "hola-mundo-feliz"]


def test_programa_cambiar_y_unir() -> None:
    programa = """
frase vale 'uno, dos, tres'
cambia las comas por nada en frase
muestra frase
partes vale frase partido por espacios
muestra une partes con guiones
muestra frase sin vocales
quita las tildes de frase
"""
    assert correr(programa) == ["uno dos tres", "uno-dos-tres", "n ds trs"]


def test_programa_codigos_de_letras() -> None:
    programa = """
muestra el código de la letra a
muestra la letra con código 66
muestra la letra con código 97 en mayúsculas
"""
    assert correr(programa) == ["97", "B", "A"]


# ---------------------------------------------------------------------------
# Ayudas del área (las que llama el código traducido)
# ---------------------------------------------------------------------------


def test_ayuda_sin_tildes() -> None:
    es = Ayudas()
    assert es.texto_sin_tildes("canción pingüino Ñandú") == "cancion pinguino Ñandu"
    assert es.texto_sin_tildes(3.5) == "3,5"


def test_ayuda_anagrama() -> None:
    es = Ayudas()
    assert es.texto_es_anagrama("Roma", "amor")
    assert es.texto_es_anagrama("Ana Rosa", "Rosa ana")
    assert es.texto_es_anagrama("canción", "Cacion n")
    assert not es.texto_es_anagrama("hola", "adiós")
    assert not es.texto_es_anagrama("aab", "abb")


def test_programa_anagramas_y_nombres() -> None:
    programa = """
si 'Roma' es anagrama de 'amor' muestra sí
si 'hola' y 'adiós' son anagramas muestra no debería
nombre vale 'Ana María'
si nombre tiene solo letras y espacios muestra correcto
si 'R2D2' no tiene solo letras y espacios muestra raro
muestra 'uno dos tres' sin la primera palabra
"""
    assert correr(programa) == ["sí", "correcto", "raro", "dos tres"]


def test_ayuda_palindromo() -> None:
    es = Ayudas()
    assert es.texto_es_palindromo("Dábale arroz a la zorra el abad")
    assert es.texto_es_palindromo(12321)
    assert not es.texto_es_palindromo("hola")


# ---------------------------------------------------------------------------
# El área en el diccionario
# ---------------------------------------------------------------------------


def test_todas_las_entradas_de_texto_tienen_ejemplos_y_descripcion() -> None:
    for entrada in area_texto.ENTRADAS:
        assert entrada.ejemplos, entrada.python
        assert entrada.descripcion, entrada.python
        assert len(entrada.formas) >= 1, entrada.python


def test_las_entradas_de_texto_estan_en_el_diccionario() -> None:
    ids = {id(e) for e in cargar().entradas}
    assert all(id(e) in ids for e in area_texto.ENTRADAS)
    assert len(area_texto.ENTRADAS) >= 150


def test_las_macros_de_texto_llevan_su_prefijo() -> None:
    from transpilador.python_es.formas import MACROS_PY

    propias = [nombre for nombre in MACROS_PY if nombre.startswith("texto_")]
    assert len(propias) >= 10
