"""Errores explicados en español.

Hay dos clases de problemas:

- Frases que no se entienden (:class:`ErrorEspanol`), con sugerencias.
- Errores al ejecutar (división entre cero, una variable que no existe...),
  que :func:`explicar_excepcion` traduce a una explicación sencilla.

Las explicaciones nunca enseñan código de Python: hablan de lo que escribió
la persona.
"""

from __future__ import annotations

import re
from typing import Iterable, List, Optional, Sequence

__all__ = ["ErrorEspanol", "explicar_excepcion", "nombre_tipo"]


class ErrorEspanol(Exception):
    """Una frase que no se ha entendido, o un error ya explicado en español.

    :param mensaje: la explicación.
    :param linea: número de línea (desde 1) en un programa; 0 si no aplica.
    :param texto: la línea tal y como se escribió.
    :param sugerencias: frases o palabras parecidas que sí se entienden.
    :param pista: un consejo para arreglarlo.
    """

    def __init__(
        self,
        mensaje: str,
        linea: int = 0,
        texto: str = "",
        sugerencias: Iterable[str] = (),
        pista: str = "",
    ) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.linea = linea
        self.texto = texto
        self.sugerencias: List[str] = list(sugerencias)
        self.pista = pista
        #: En una línea de varios pasos, el que no se ha entendido (desde 1) y cómo se escribió.
        self.paso = 0
        self.texto_paso = ""
        #: El mensaje ya dice justo lo que falta («No sé qué carpeta es «ahí»...»):
        #: la consola no propone otras frases ni pregunta.
        self.exacto = False

    def con_linea(self, linea: int, texto: str) -> "ErrorEspanol":
        if not self.linea:
            self.linea = linea
        if not self.texto:
            self.texto = texto
        return self

    def __str__(self) -> str:
        return self.mensaje

    def lineas(self) -> List[str]:
        """El error listo para enseñarlo, en una o varias líneas."""
        cabecera = self.mensaje
        if self.linea:
            cabecera = "Línea %d: %s" % (self.linea, self.mensaje)
        resultado = [cabecera]
        if self.linea and self.texto:
            resultado.append("  » " + self.texto.strip())
        if self.sugerencias:
            resultado.append("  ¿Querías decir " + " o ".join("«%s»" % s for s in self.sugerencias[:3]) + "?")
        if self.pista:
            resultado.append("  " + self.pista)
        return resultado


# ---------------------------------------------------------------------------
# Nombres de tipos en español
# ---------------------------------------------------------------------------

_TIPOS_ES = {
    "int": "un número entero",
    "float": "un número decimal",
    "complex": "un número complejo",
    "str": "un texto",
    "list": "una lista",
    "dict": "un diccionario",
    "set": "un conjunto",
    "frozenset": "un conjunto",
    "tuple": "una tupla",
    "bool": "un valor verdadero o falso",
    "NoneType": "«nada»",
    "function": "una función",
    "builtin_function_or_method": "una función",
    "method": "un método",
    "module": "un módulo",
    "range": "un rango",
    "type": "una clase",
    "bytes": "unos bytes",
    "TextIOWrapper": "un archivo abierto",
}


def nombre_tipo(nombre: str) -> str:
    """``"int"`` → ``"un número entero"``."""
    return _TIPOS_ES.get(nombre, "un objeto «%s»" % nombre)


def _tipo_de_valor(valor: object) -> str:
    return nombre_tipo(type(valor).__name__)


# ---------------------------------------------------------------------------
# Explicación de excepciones
# ---------------------------------------------------------------------------


def _nombre_legible(nombre: str) -> str:
    return nombre[:-1] if nombre.endswith("_") and not nombre.startswith("_") else nombre


def _explicar_tipo(mensaje: str) -> str:
    m = re.search(r'can only concatenate str \(not "(\w+)"\) to str', mensaje)
    if m:
        return (
            "No se puede juntar un texto con %s. Conviértelo antes en texto (por ejemplo: texto de x)."
            % nombre_tipo(m.group(1))
        )
    m = re.search(r"unsupported operand type\(s\) for ([^:]+): '(\w+)' and '(\w+)'", mensaje)
    if m:
        operador = {
            "+": "sumar", "-": "restar", "*": "multiplicar", "/": "dividir", "//": "dividir",
            "%": "calcular el resto con", "** or pow()": "elevar",
        }.get(m.group(1).strip(), "operar con")
        return "No se puede %s %s y %s." % (operador, nombre_tipo(m.group(2)), nombre_tipo(m.group(3)))
    m = re.search(r"'([<>=!]+)' not supported between instances of '(\w+)' and '(\w+)'", mensaje)
    if m:
        return "No se puede comparar %s con %s." % (nombre_tipo(m.group(2)), nombre_tipo(m.group(3)))
    m = re.search(r"object of type '(\w+)' has no len\(\)", mensaje)
    if m:
        return "%s no tiene largo." % nombre_tipo(m.group(1)).capitalize()
    m = re.search(r"'(\w+)' object is not subscriptable", mensaje)
    if m:
        return "%s no tiene elementos ni posiciones." % nombre_tipo(m.group(1)).capitalize()
    m = re.search(r"'(\w+)' object is not iterable", mensaje)
    if m:
        consejo = " ¿Querías decir «de 1 a n»?" if m.group(1) in ("int", "float") else ""
        return "No se puede recorrer %s.%s" % (nombre_tipo(m.group(1)), consejo)
    m = re.search(r"'(\w+)' object does not support item assignment", mensaje)
    if m:
        if m.group(1) == "str":
            return "No se pueden cambiar las letras de un texto: crea un texto nuevo."
        return "No se pueden cambiar los elementos de %s." % nombre_tipo(m.group(1))
    m = re.search(r"'(\w+)' object is not callable", mensaje)
    if m:
        return "%s no es una función: no se puede llamar." % nombre_tipo(m.group(1)).capitalize()
    m = re.search(r"(\w+)\(\) missing (\d+) required positional arguments?: (.+)", mensaje)
    if m:
        faltan = re.findall(r"'(\w+)'", m.group(3))
        return "A «%s» le falta%s %s." % (
            _nombre_legible(m.group(1)),
            "n" if len(faltan) > 1 else "",
            " y ".join("«%s»" % _nombre_legible(f) for f in faltan) or "algún dato",
        )
    m = re.search(r"(\w+)\(\) takes (\d+) positional arguments? but (\d+) (?:were|was) given", mensaje)
    if m:
        return "«%s» recibe %s dato%s, pero le has dado %s." % (
            _nombre_legible(m.group(1)),
            m.group(2),
            "" if m.group(2) == "1" else "s",
            m.group(3),
        )
    m = re.search(r"(\w+)\(\) takes no arguments", mensaje)
    if m:
        return "«%s» no recibe datos." % _nombre_legible(m.group(1))
    if "NoneType" in mensaje:
        return "Ese valor es «nada» (no tiene nada guardado). ¿Falta un «devuelve» en una función?"
    if "must be str, not" in mensaje or "expected str" in mensaje:
        return "Aquí hace falta un texto."
    if "must be integer" in mensaje or "cannot be interpreted as an integer" in mensaje:
        return "Aquí hace falta un número entero."
    return "Los datos no son del tipo que hace falta."


def _explicar_valor(mensaje: str) -> str:
    m = re.search(r"invalid literal for int\(\) with base \d+: '(.*)'", mensaje)
    if m:
        return "«%s» no es un número entero." % m.group(1)
    m = re.search(r"could not convert string to float: '(.*)'", mensaje)
    if m:
        return "«%s» no es un número." % m.group(1)
    if "not in list" in mensaje:
        return "Ese elemento no está en la lista."
    if "substring not found" in mensaje:
        return "Ese texto no aparece."
    if "math domain error" in mensaje:
        return "Esa operación no se puede hacer (por ejemplo, la raíz de un número negativo)."
    if "too many values to unpack" in mensaje:
        return "Hay más valores que variables para guardarlos."
    if "not enough values to unpack" in mensaje:
        return "Faltan valores para todas las variables."
    if "empty range" in mensaje:
        return "El rango está vacío: el primer número es mayor que el último."
    if "empty sequence" in mensaje or "is empty" in mensaje or "arg is an empty" in mensaje:
        return "La lista está vacía."
    if "no es un número" in mensaje:
        return mensaje
    return "Valor incorrecto: %s" % mensaje if mensaje else "Valor incorrecto."


def _explicar_indice(mensaje: str) -> str:
    if "pop from empty" in mensaje:
        return "La lista está vacía: no hay nada que quitar."
    if "string index" in mensaje:
        return "El texto no tiene tantas letras."
    if "tuple index" in mensaje:
        return "La tupla no tiene tantos elementos."
    if "range object index" in mensaje:
        return "El rango no tiene tantos números."
    return "La lista no tiene tantos elementos."


def _explicar_atributo(mensaje: str) -> str:
    m = re.search(r"module '([\w.]+)' has no attribute '(\w+)'", mensaje)
    if m:
        return "El módulo «%s» no tiene «%s»." % (m.group(1), m.group(2))
    m = re.search(r"'(\w+)' object has no attribute '(\w+)'", mensaje)
    if m:
        if m.group(1) == "NoneType":
            return "Ese valor es «nada»: no tiene «%s». ¿Falta un «devuelve» en una función?" % m.group(2)
        return "%s no tiene «%s»." % (nombre_tipo(m.group(1)).capitalize(), m.group(2))
    m = re.search(r"type object '(\w+)' has no attribute '(\w+)'", mensaje)
    if m:
        return "La clase «%s» no tiene «%s»." % (m.group(1), m.group(2))
    return "Ese dato no existe en ese objeto."


def _explicar_sintaxis(error: SyntaxError) -> str:
    mensaje = error.msg or ""
    if "'return' outside function" in mensaje:
        return "«devuelve» solo se puede usar dentro de una función."
    if "'break' outside loop" in mensaje:
        return "«para» o «rompe» solo se pueden usar dentro de un bucle."
    if "'continue' not properly in loop" in mensaje or "'continue' outside loop" in mensaje:
        return "«sigue» solo se puede usar dentro de un bucle."
    if "'yield' outside function" in mensaje:
        return "«produce» solo se puede usar dentro de una función."
    if "expected an indented block" in mensaje:
        return "Falta lo que hay que hacer dentro del bloque."
    if "unindent does not match" in mensaje or "unexpected indent" in mensaje:
        return "Los espacios del principio de la línea no cuadran con las demás."
    if "EOF while scanning" in mensaje or "unterminated string" in mensaje:
        return "Faltan unas comillas de cierre."
    if "was never closed" in mensaje or "unexpected EOF" in mensaje:
        return "Falta cerrar un paréntesis o un corchete."
    return "No he podido entender esta línea."


def explicar_excepcion(error: BaseException) -> str:
    """Una explicación corta en español de ``error``."""
    nombre = type(error).__name__
    mensaje = str(error)
    if isinstance(error, ErrorEspanol):
        return error.mensaje
    if isinstance(error, KeyboardInterrupt):
        return "Interrumpido (Ctrl+C)."
    if isinstance(error, SyntaxError):
        return _explicar_sintaxis(error)
    if isinstance(error, RecursionError):
        return "Una función se llama a sí misma sin parar."
    if isinstance(error, UnboundLocalError):
        m = re.search(r"'(\w+)'", mensaje)
        quien = "«%s»" % _nombre_legible(m.group(1)) if m else "Una variable"
        return "%s se usa dentro de la función antes de darle un valor." % quien
    if isinstance(error, NameError):
        m = re.search(r"name '(\w+)' is not defined", mensaje)
        if m:
            return "«%s» no existe todavía. Créalo antes de usarlo." % _nombre_legible(m.group(1))
        return "Hay un nombre que no existe."
    if isinstance(error, ZeroDivisionError):
        return "No se puede dividir entre cero."
    if isinstance(error, ModuleNotFoundError):
        m = re.search(r"No module named '([\w.]+)'", mensaje)
        modulo = m.group(1) if m else "?"
        archivo = modulo.replace(".", "/")
        return "No encuentro el módulo «%s»: ni está instalado ni hay un programa «%s.es» aquí." % (modulo, archivo)
    if isinstance(error, ImportError):
        m = re.search(r"cannot import name '(\w+)' from (?:partially initialized module )?'([\w.]+)'", mensaje)
        if m:
            return "En «%s» no hay nada que se llame «%s»." % (m.group(2), m.group(1))
        return "No se ha podido cargar: %s" % mensaje
    if isinstance(error, FileNotFoundError):
        return "No existe el archivo o carpeta «%s»." % (error.filename or "?")
    if isinstance(error, IsADirectoryError):
        return "«%s» es una carpeta, no un archivo." % (error.filename or "?")
    if isinstance(error, NotADirectoryError):
        return "«%s» no es una carpeta." % (error.filename or "?")
    if isinstance(error, PermissionError):
        return "No tienes permiso para usar «%s»." % (error.filename or "?")
    if isinstance(error, FileExistsError):
        return "Ya existe «%s»." % (error.filename or "?")
    if isinstance(error, TypeError):
        return _explicar_tipo(mensaje)
    if isinstance(error, IndexError):
        return _explicar_indice(mensaje)
    if isinstance(error, KeyError):
        clave = error.args[0] if error.args else "?"
        return "No existe la clave «%s»." % clave
    if isinstance(error, AttributeError):
        return _explicar_atributo(mensaje)
    if isinstance(error, ValueError):
        return _explicar_valor(mensaje)
    if isinstance(error, AssertionError):
        return "La comprobación ha fallado%s" % (": %s" % mensaje if mensaje else ".")
    if isinstance(error, EOFError):
        return "No hay más datos que leer."
    if isinstance(error, OverflowError):
        return "El número es demasiado grande."
    if isinstance(error, MemoryError):
        return "No hay memoria suficiente."
    if isinstance(error, StopIteration):
        return "No quedan más elementos."
    if isinstance(error, OSError):
        return "Error del sistema: %s" % (error.strerror or mensaje)
    if nombre in ("Exception", "RuntimeError") or not mensaje:
        return mensaje or "Ha ocurrido un error."
    return mensaje


def sugerir(palabra: str, opciones: Sequence[str], n: int = 3) -> List[str]:
    """Palabras de ``opciones`` parecidas a ``palabra``."""
    import difflib

    return difflib.get_close_matches(palabra, list(opciones), n=n, cutoff=0.75)


def primera_linea(texto: Optional[str]) -> str:
    return (texto or "").strip().splitlines()[0] if (texto or "").strip() else ""
