"""Nombres en español de módulos, errores y tipos de Python.

Se usan en los huecos ``{m:modulo}`` («importa matemáticas»), ``{e:error}``
(«si falla por división entre cero») y en las comprobaciones de tipo
(«si x es un número»). Las claves se comparan sin tildes ni mayúsculas.
"""

from __future__ import annotations

from typing import Dict, Optional, Sequence, Tuple

from ...normalizar import normalizar

__all__ = ["ERRORES", "MODULOS", "TIPOS", "indexar"]

#: Módulo en español → módulo de Python.
MODULOS: Dict[str, str] = {
    "matematicas": "math",
    "matematica": "math",
    "mates": "math",
    "calculos": "math",
    "calculo": "math",
    "funciones matematicas": "math",
    "operaciones matematicas": "math",
    "trigonometria": "math",
    "aleatorio": "random",
    "aleatorios": "random",
    "azar": "random",
    "suerte": "random",
    "numeros aleatorios": "random",
    "numeros al azar": "random",
    "sorteos": "random",
    "tiempo": "time",
    "reloj": "time",
    "fecha": "datetime",
    "fechas": "datetime",
    "fecha y hora": "datetime",
    "fechas y horas": "datetime",
    "dias": "datetime",
    "calendario": "calendar",
    "calendarios": "calendar",
    "sistema": "os",
    "sistema operativo": "os",
    "rutas": "pathlib",
    "rutas de archivos": "pathlib",
    "json": "json",
    "csv": "csv",
    "tablas csv": "csv",
    "expresiones regulares": "re",
    "regex": "re",
    "patrones": "re",
    "estadistica": "statistics",
    "estadisticas": "statistics",
    "colecciones": "collections",
    "contadores": "collections",
    "recuentos": "collections",
    "iteradores": "itertools",
    "herramientas de iteracion": "itertools",
    "cadenas": "string",
    "caracteres": "string",
    "interprete": "sys",
    "programa": "sys",
    "utilidades de archivos": "shutil",
    "copiar archivos": "shutil",
    "tortuga": "turtle",
    "dibujo": "turtle",
    "dibujos": "turtle",
    "fracciones": "fractions",
    "decimales": "decimal",
    "copias": "copy",
    "funciones": "functools",
    "operadores": "operator",
    "hilos": "threading",
    "procesos": "subprocess",
    "base de datos": "sqlite3",
    "bases de datos": "sqlite3",
    "comprimir": "zipfile",
    "zip": "zipfile",
    "secretos": "secrets",
    "identificadores": "uuid",
    "resumenes": "hashlib",
    "huellas": "hashlib",
    "navegador": "webbrowser",
    "texto envuelto": "textwrap",
    "plantillas de texto": "string",
    "red": "socket",
    "registro": "logging",
    "argumentos": "argparse",
    "pruebas": "unittest",
    "contraseñas": "getpass",
    "contrasenas": "getpass",
}

#: Error en español → excepción de Python.
ERRORES: Dict[str, str] = {
    "error": "Exception",
    "errores": "Exception",
    "un error": "Exception",
    "cualquier error": "Exception",
    "algun error": "Exception",
    "excepcion": "Exception",
    "fallo": "Exception",
    "problema": "Exception",
    "error de valor": "ValueError",
    "valor incorrecto": "ValueError",
    "valor invalido": "ValueError",
    "valor no valido": "ValueError",
    "error de conversion": "ValueError",
    "no es un numero": "ValueError",
    "numero incorrecto": "ValueError",
    "error de tipo": "TypeError",
    "tipo incorrecto": "TypeError",
    "division entre cero": "ZeroDivisionError",
    "division por cero": "ZeroDivisionError",
    "dividir entre cero": "ZeroDivisionError",
    "dividir por cero": "ZeroDivisionError",
    "error de division": "ZeroDivisionError",
    "error de indice": "IndexError",
    "indice incorrecto": "IndexError",
    "posicion incorrecta": "IndexError",
    "fuera de rango": "IndexError",
    "fuera de la lista": "IndexError",
    "error de clave": "KeyError",
    "clave incorrecta": "KeyError",
    "clave inexistente": "KeyError",
    "clave que no existe": "KeyError",
    "error de nombre": "NameError",
    "nombre desconocido": "NameError",
    "variable que no existe": "NameError",
    "variable inexistente": "NameError",
    "error de atributo": "AttributeError",
    "archivo no encontrado": "FileNotFoundError",
    "archivo inexistente": "FileNotFoundError",
    "archivo que no existe": "FileNotFoundError",
    "no existe el archivo": "FileNotFoundError",
    "error de archivo": "OSError",
    "error del sistema": "OSError",
    "error de sistema": "OSError",
    "sin permiso": "PermissionError",
    "permiso denegado": "PermissionError",
    "error de permisos": "PermissionError",
    "error de importacion": "ImportError",
    "modulo no encontrado": "ModuleNotFoundError",
    "modulo que no existe": "ModuleNotFoundError",
    "interrupcion": "KeyboardInterrupt",
    "control c": "KeyboardInterrupt",
    "fin de archivo": "EOFError",
    "fin de la entrada": "EOFError",
    "error de comprobacion": "AssertionError",
    "comprobacion fallida": "AssertionError",
    "error de asercion": "AssertionError",
    "error de recursion": "RecursionError",
    "recursion infinita": "RecursionError",
    "desbordamiento": "OverflowError",
    "tiempo agotado": "TimeoutError",
    "no implementado": "NotImplementedError",
    "error de ejecucion": "RuntimeError",
    "fin de iteracion": "StopIteration",
}

#: Tipo en español → tipo (o tupla de tipos) de Python, para ``isinstance``.
TIPOS: Dict[str, str] = {
    "numero": "(int, float)",
    "numeros": "(int, float)",
    "entero": "int",
    "enteros": "int",
    "numero entero": "int",
    "decimal": "float",
    "numero decimal": "float",
    "real": "float",
    "texto": "str",
    "textos": "str",
    "cadena": "str",
    "palabra": "str",
    "lista": "list",
    "listas": "list",
    "diccionario": "dict",
    "diccionarios": "dict",
    "conjunto": "set",
    "conjuntos": "set",
    "tupla": "tuple",
    "tuplas": "tuple",
    "booleano": "bool",
    "valor logico": "bool",
    "verdadero o falso": "bool",
    "funcion": "type(lambda: None)",
}


#: Lo que se puede decir delante de un nombre: «importa las matemáticas», «el
#: módulo de fechas», «si falla por la división entre cero». En los tipos no:
#: «si x es la lista» compara con la variable «lista».
_DELANTE_MODULO = ("el", "la", "los", "las", "de", "del", "de la", "de los", "de las")
_DELANTE_ERROR = ("el", "la", "los", "las")


def indexar(tabla: Dict[str, str], delante: Optional[Sequence[str]] = None) -> Dict[Tuple[str, ...], str]:
    """Convierte las claves en tuplas de palabras normalizadas (también con un artículo delante)."""
    if delante is None:
        delante = _DELANTE_MODULO if tabla is MODULOS else _DELANTE_ERROR if tabla is ERRORES else ()
    resultado: Dict[Tuple[str, ...], str] = {}
    for clave, valor in tabla.items():
        palabras = tuple(normalizar(clave).split())
        resultado[palabras] = valor
    for clave, valor in tabla.items():
        palabras = tuple(normalizar(clave).split())
        for antes in delante:
            resultado.setdefault(tuple(antes.split()) + palabras, valor)
    return resultado
