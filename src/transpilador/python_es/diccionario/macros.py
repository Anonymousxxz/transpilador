"""Sinónimos compartidos por las formas del diccionario (``<mostrar>``...).

Cada macro es un grupo de palabras o expresiones que significan lo mismo.
Las formas los usan así: ``"<mostrar> {valores:lista}"``.
"""

from __future__ import annotations

from ..formas import definir_macros_py

MACROS = {
    "mostrar": [
        "muestra", "muestrame", "mostrar", "imprime", "imprimir", "escribe", "escribir", "di", "dime",
        "decir", "enseña", "enseñame", "enseñar", "saca por pantalla", "pon en pantalla", "pinta",
        "visualiza", "printea", "muestre", "imprima", "escriba",
    ],
    "pedir": [
        "pide", "pedir", "pidele", "pregunta", "preguntar", "preguntale", "lee", "leer", "solicita",
        "solicitar", "pide al usuario", "pregunta al usuario", "pide que escriba", "pide que introduzca",
        "pide por teclado", "pide por pantalla", "pide por consola", "lee del teclado", "lee por teclado",
        "lee de teclado", "lee desde el teclado", "lee por consola", "pide al usuario por teclado",
    ],
    "devolver": [
        "devuelve", "devolver", "retorna", "retornar", "regresa", "regresar", "responde", "da como resultado",
        "el resultado es", "resultado", "return",
    ],
    "funcion": [
        "funcion", "define", "definir", "define la funcion", "definir la funcion", "crea la funcion",
        "crea una funcion", "nueva funcion", "procedimiento", "accion", "rutina", "subprograma",
        "metodo", "def",
    ],
    "importar": [
        "importa", "importar", "usa", "usar", "carga", "cargar", "trae", "traer", "incluye", "incluir",
        "necesito", "import",
    ],
    "sube": [
        "aumenta", "aumentan", "sube", "suben", "crece", "crecen", "se incrementa", "se incrementan",
        "incrementa", "incrementan", "se aumenta", "se aumentan",
    ],
    "baja": [
        "baja", "bajan", "disminuye", "disminuyen", "decrece", "decrecen", "desciende", "descienden",
        "se reduce", "se reducen", "se decrementa", "se decrementan", "mengua", "menguan",
    ],
    "el_modulo": [
        "el modulo", "la libreria", "la biblioteca", "el archivo", "el programa", "el fichero",
        "modulo", "libreria", "biblioteca", "archivo", "programa", "fichero",
    ],
    "romper": [
        "rompe", "romper", "rompe el bucle", "para", "parar", "para el bucle", "sal del bucle", "salir del bucle",
        "termina el bucle", "detente", "detener", "corta", "corta el bucle", "deja de repetir", "basta", "break",
    ],
    "continuar": [
        "sigue", "seguir", "continua", "continuar", "salta", "saltar", "salta a la siguiente",
        "pasa a la siguiente", "siguiente vuelta", "pasa a la siguiente vuelta", "salta esta vuelta", "continue",
    ],
    "sino": [
        "si no", "sino", "en otro caso", "de lo contrario", "en caso contrario", "si no es asi", "y si no",
        "o si no", "si no se cumple", "en cualquier otro caso", "en los demas casos", "si tampoco", "else",
    ],
    "anadir": [
        "añade", "añadir", "agrega", "agregar", "mete", "meter", "incluye", "incluir", "añademe", "agregale",
        "añadele", "apunta", "apuntar", "pon",
    ],
    "quitar": [
        "quita", "quitar", "elimina", "eliminar", "borra", "borrar", "saca", "sacar", "suprime", "suprimir",
        "quitale", "borrale",
    ],
    "esperar": ["espera", "esperar", "pausa", "pausar", "duerme", "dormir", "aguarda", "aguardar", "para durante"],
    "intentar": ["intenta", "intentar", "prueba", "probar", "trata de", "tratar de", "a ver si", "try"],
    "lanzar": ["lanza", "lanzar", "provoca", "provocar", "genera", "generar", "levanta", "levantar", "raise"],
    "igual": ["igual a", "igual que", "==", "es igual a", "es igual que", "es lo mismo que", "coincide con"],
    "distinto": [
        "distinto de", "distinta de", "distinto a", "distinta a", "diferente de", "diferente a", "!=", "<>",
        "no es igual a", "no es igual que", "no coincide con",
    ],
    "mayor": [
        "mayor que", "mayor a", ">", "es mayor que", "mas grande que", "es mas grande que", "supera a",
        "superior a", "es superior a", "pasa de",
    ],
    "menor": [
        "menor que", "menor a", "<", "es menor que", "mas pequeño que", "es mas pequeño que", "inferior a",
        "es inferior a", "no llega a",
    ],
    "mayor_igual": [
        "mayor o igual que", "mayor o igual a", ">=", "es mayor o igual que", "es mayor o igual a", "al menos",
        "como minimo", "no menor que",
    ],
    "menor_igual": [
        "menor o igual que", "menor o igual a", "<=", "es menor o igual que", "es menor o igual a",
        "como mucho", "como maximo", "no mayor que",
    ],
}

definir_macros_py(MACROS)
