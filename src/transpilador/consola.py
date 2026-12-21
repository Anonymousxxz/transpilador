"""La consola interactiva: escribes en español y se ejecuta como un programa.

Todo lo que se escribe es programar en español (por dentro se convierte a
Python, el único lenguaje al que se traduce). Orden en el que se mira cada línea:

1. Conversación: saludos, «¿quién eres?», «me llamo Ana», «recuerda que...»,
   «¿qué es un bucle?»... Lo contesta :mod:`transpilador.conversacion`.
2. Órdenes de la propia consola: ``ayuda``, ``tutorial``, ``historial``,
   ``variables``, ``repite``, ``deshaz``, ``salir``.
3. Preguntas «cómo ...»: se contesta con las frases en español que lo hacen,
   sin hacer nada.
4. Todo lo demás es una orden del programa: se traduce y se ejecuta. Las
   variables, funciones y clases se recuerdan de una línea a otra.

Se habla con ella como con alguien: contesta siempre algo, se acuerda de lo
último («eso», «repite», «deshaz», «¿por qué?») y, cuando no entiende, lo
dice y propone otra manera. Todo con reglas escritas aquí: sin internet ni
servicios de nadie.

Nunca se enseña el código en que se convierte una frase: la consola solo lo
hace. Antes de borrar algo, pregunta.
"""

from __future__ import annotations

import ast
import contextlib
import copy
import os
import re
import dataclasses
import random
import shutil
import sys
import textwrap
import time
import types
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, TextIO, Tuple, Union

from . import __version__
from .buscador import Buscador, temas
from .colores import Colores, soporta_color
from .conversacion import Conversacion, Memoria, Respuesta, archivo_de_memoria, es_pregunta, llano
from .normalizar import normalizar
from .python_es import ErrorEspanol, SesionPython, Traduccion, Traductor
from .python_es.ayudas import SIN_ENSENAR
from .python_es.programa import NO_MANDAN
from .python_es.diccionario import cargar as cargar_diccionario
from .python_es.peligros import peligros
from .python_es.sesion import ejecutar_archivo as ejecutar_programa

__all__ = ["Consola", "SalirConsola", "quitar_parentesis"]


class SalirConsola(Exception):
    """Se lanza para cerrar la consola."""


#: Antes había que escribir «python_» delante para programar. Ya no hace
#: falta (todo es programar), pero se sigue aceptando.
PREFIJOS_ANTIGUOS = ("python_", "py_")

PALABRAS_SALIR = {
    "salir", "sal", "exit", "exit()", "quit", "quit()", "logout", "adios", "chao", "chau", "hasta luego",
    "cerrar", "terminar", "cerrar transpilador", "cerrar el transpilador", "salir del transpilador",
    "hasta manana", "hasta pronto", "hasta otra", "hasta la vista", "hasta la proxima", "nos vemos", "me voy",
    "me tengo que ir", "tengo que irme", "bye", "adios transpilador", "hasta luego transpilador", "adios adios",
    "ya he terminado", "he terminado", "fin de la sesion", "eso es todo por hoy",
}
PALABRAS_TUTORIAL = {
    "tutorial", "empezar tutorial", "iniciar tutorial", "empezar el tutorial", "aprender", "curso", "lecciones",
    "quiero aprender", "ensename", "ensename a programar",
}
PALABRAS_HISTORIAL = {"historial", "history", "ver historial", "ver el historial", "muestra el historial"}
PALABRAS_VARIABLES = {
    "variables", "mis variables", "ver variables", "ver las variables", "muestra las variables",
    "que variables hay", "que variables tengo", "que hay guardado", "que he guardado", "que tengo guardado",
    "memoria",
}
_RE_AYUDA = re.compile(
    r"(?:ayuda|help|ayudame|socorro|que puedo (?:hacer|decir|escribir|pedir)|que sabes hacer|que entiendes)"
    r"(?:\s+(?:con|sobre|de|del|para))?(?:\s+(?P<tema>.+))?"
)
_RE_COMO = re.compile(
    r"como(?:\s+(?:se hace para|hago para|hacer para|puedo|podria|se puede|se|hago|haria|hacer))?\s+(?P<frase>.+)"
)

#: «cómo se escribe 123»: eso no se busca, se contesta (lo hace el programa).
_RE_COMO_SE_ESCRIBE = re.compile(
    r"como se (?:escribe|dice|lee|pronuncia)(?: el numero| el)? -?\d[\d.,]*(?: (?:en|con) (?:letras|palabras|letra))?"
)

#: «ayuda vale 5»: con una de estas detrás, la primera palabra es un nombre que se guarda.
_ASIGNAN = {"vale", "valen", "es", "son", "sera", "=", "guarda", "contiene", "tiene"}

#: Repetir lo último que se hizo.
_REPETIR = frozenset(
    """repite|repitelo|repite eso|repite lo ultimo|repite lo mismo|repite la ultima orden|repite la orden|repetir|
    otra vez|de nuevo|hazlo otra vez|hazlo de nuevo|lo mismo|lo mismo otra vez|otra vez lo mismo|una vez mas|
    vuelve a hacerlo|vuelve a hacer eso|repitelo otra vez|hazlo una vez mas|otra""".replace("\n", "").split("|")
)
#: Deshacer lo último que cambió algo.
_DESHACER = frozenset(
    """deshaz|deshacer|deshazlo|deshaz eso|deshaz lo ultimo|deshaz el ultimo cambio|deshaz la ultima orden|
    deshaz el cambio|anula eso|anulalo|anula lo ultimo|anula la ultima orden|marcha atras|
    da marcha atras|undo|ctrl z|control z|quita lo ultimo que he hecho|no queria eso|eso no era|
    me he equivocado deshazlo|deshaz lo que he hecho|deshaz lo anterior""".replace("\n", "").split("|")
)
#: Preguntar por lo que ha fallado.
_POR_QUE = frozenset(
    """por que|y eso por que|por que no|por que ha fallado|por que falla|por que fallo|que ha pasado|que paso|
    que ha fallado|que fallo|por que no funciona|por que no va|que he hecho mal|que hice mal|que esta mal|
    cual es el error|cual es el problema|que pasa|explicame el error|explica el error|no entiendo el error|
    que significa ese error|que significa el error|que quiere decir el error|que quiere decir eso|
    por que da error|por que sale error|y eso|que error|que significa eso|como lo arreglo|como se arregla|
    como lo soluciono""".replace("\n", "").split("|")
)
_REPETIR, _DESHACER, _POR_QUE = (frozenset(" ".join(f.split()) for f in grupo) for grupo in (_REPETIR, _DESHACER, _POR_QUE))

#: Maneras de nombrar lo último que salió, sin decir «eso».
_RE_LO_ANTERIOR = re.compile(
    r"\b(?:el resultado anterior|el ultimo resultado|el resultado de antes|lo anterior|lo de antes|ese resultado|"
    r"ese numero|ese valor|ese dato|ese texto|esa lista|esa cuenta|esa cifra|esa cantidad|esa respuesta)\b"
)
_RE_EL_RESULTADO = re.compile(r"\bel resultado\b(?! de\b)")
_RE_ESO = re.compile(r"\beso\b")
_RE_ESO_SUELTO = re.compile(r"(?<![\w«\"'])eso(?![\w»\"'])", re.IGNORECASE)

#: La tilde que le sale al verbo al pegarle el pronombre («ordénala»): sin él, no la lleva.
_SIN_TILDE = str.maketrans("áéíóú", "aeiou")
#: «muéstralo», «ordénala», «súmale 3»: una orden con el pronombre pegado.
_RE_PRONOMBRE = re.compile(r"(?P<verbo>[a-z]+?)(?P<me>me|nos)?(?P<pron>los|las|les|lo|la|le)")

#: Por qué suele pasar cada error, y qué hacer (se busca en el mensaje, sin tildes).
_CONSEJOS: Tuple[Tuple[str, str], ...] = (
    ("eso no lo se", "Porque eso no es programar, es saber cosas del mundo, y yo no tengo enciclopedia ni internet. "
     "Si me lo enseñas (recuerda que ...), te lo contestaré siempre que me lo preguntes."),
    ("no he entendido la pregunta", "No encontré esa pregunta en mi diccionario. Pregunta por algo que hayas guardado "
     "(¿cuánto vale total?, ¿lista está vacía?) o por una cuenta (¿cuánto es 3 por 4?)."),
    ("le falta decir que", "Esa palabra es una orden y necesita algo más: qué mostrar, qué borrar, a qué sumar... "
     "Escribe «ayuda» y la orden para ver cómo se usa."),
    ("no existe todavia", "Has usado un nombre que aún no has creado (o lo has escrito de otra manera). "
     "Créalo antes, por ejemplo: total vale 0. Con «variables» ves los que tienes."),
    ("dividir entre cero", "Ningún número se puede dividir entre cero. Comprueba antes el divisor: si divisor no es 0 ..."),
    ("no entiendo", "Esa frase no está en mi diccionario: no adivino, sigo reglas. Dilo empezando por la orden "
     "(muestra, guarda, suma...), en frases cortas, o pregúntame «cómo ...» y te digo cómo se dice."),
    ("juntar un texto", "Has mezclado un texto con un número. Convierte uno de los dos: texto de x, o número de x."),
    ("no es un numero", "Ahí hacía falta un número y había otra cosa (letras, por ejemplo)."),
    ("no tiene tantos", "Has pedido una posición que no existe: hay menos cosas de las que creías. Pregunta cuántas hay."),
    ("no tiene tantas", "Has pedido una posición que no existe: hay menos cosas de las que creías. Pregunta cuántas hay."),
    ("esta vacia", "La lista no tiene nada dentro: añade algo antes."),
    ("no existe el archivo", "Ese archivo o carpeta no está donde lo busco. Con «lista los archivos» ves los que hay aquí."),
    ("no tienes permiso", "El ordenador no te deja tocar eso: es de otro usuario o está protegido."),
    ("ya existe", "Ya hay algo con ese nombre: usa otro nombre o borra antes el que hay."),
    ("le falta", "A esa función hay que darle más datos de los que le has dado."),
    ("no recibe datos", "Esa función no espera ningún dato: úsala sin darle nada."),
    ("recibe", "A esa función le has dado más o menos datos de los que espera."),
    ("no es una funcion", "Has usado como si fuera una función algo que es un dato."),
    ("es nada", "Una función no ha devuelto nada: seguramente le falta un «devuelve»."),
    ("se llama a si misma", "Una función se llama a sí misma sin parar: le falta un caso en el que deje de hacerlo."),
    ("no encuentro el modulo", "Eso necesita una pieza que no está instalada en este ordenador."),
    ("no se puede", "Esa operación no vale para esa clase de dato (por ejemplo, restar dos textos)."),
)

#: Preguntar por lo que se lleva hecho: la conversación, vista como el programa que es.
_QUE_LLEVAMOS = frozenset(
    """que llevamos|que llevamos hecho|que llevamos hasta ahora|que hemos hecho|que he hecho|que llevo|que llevo hecho|
    que hemos hecho hasta ahora|repasa lo que hemos hecho|repasa lo que llevamos|repasemos|repasa|
    ensename lo que llevamos|muestrame lo que llevamos|muestra lo que llevamos|dime lo que llevamos|
    ensename el programa|muestrame el programa|muestra el programa|ver el programa|el programa|
    el programa hasta ahora|que programa llevamos|como va el programa|como queda el programa|
    resumen|haz un resumen|resume|resume lo que hemos hecho|que ordenes he dado|que ordenes llevamos|
    que te he pedido|que te he dicho|ver lo que llevamos|lo que llevamos""".replace("\n", "").split("|")
)
#: «guarda esto como programa agenda»: la conversación pasa a ser un archivo que se puede volver a ejecutar.
_GUARDAR = r"(?:guarda|guardame|guardar|guardalo|graba|grabame|grabar|exporta|exportar|pasa|convierte|convertir)"
_LA_CONVERSACION = (
    r"(?:(?:toda )?esta conversacion|(?:toda )?la conversacion|esta sesion|la sesion|(?:todo )?lo que hemos hecho|"
    r"(?:todo )?lo que llevamos|(?:todo )?lo que he hecho|lo hecho|el programa|este programa|estas ordenes|las ordenes)"
)
_ESTO = r"(?:(?:todo )?esto|todo|lo anterior|lo de antes)"
_UN_PROGRAMA = r"(?:(?:un|el|una|la) )?(?:programa|archivo|fichero)"
_LLAMADO = r"(?: (?:llamado|llamada|que se llame|que se llama|de nombre))?"
#: Con «la conversación», «el programa»... basta con decir dónde: «guarda la conversación en agenda».
_RE_GUARDAR_PROGRAMA = re.compile(
    _GUARDAR + " " + _LA_CONVERSACION + r" (?:como|en|a)(?: " + _UN_PROGRAMA + ")?" + _LLAMADO + r" (?P<nombre>[^\s].*)"
)
#: Con «esto» hay que decir que es un programa (o un archivo .es): «guarda esto en total» es guardar un dato.
_RE_GUARDAR_ESTO = re.compile(
    _GUARDAR + " " + _ESTO + r" (?:como|en|a) (?:" + _UN_PROGRAMA + _LLAMADO + r" (?P<nombre>[^\s].*)|(?P<archivo>\S+\.es))"
)
_RE_GUARDAR_SIN_NOMBRE = re.compile(
    _GUARDAR + " (?:" + _LA_CONVERSACION + "|" + _ESTO + r")(?: (?:como|en) " + _UN_PROGRAMA + ")?"
    "|" + _GUARDAR + " " + _LA_CONVERSACION
)
#: Empezar de cero: se borra lo guardado en la sesión (no lo que se le pidió recordar).
_EMPEZAR_DE_CERO = frozenset(
    """empieza de cero|empezar de cero|empecemos de cero|empezamos de cero|empieza de nuevo|empezar de nuevo|
    empecemos de nuevo|empieza desde el principio|empezar desde el principio|empieza otra vez desde el principio|
    reiniciate|reinicia la sesion|reiniciar la sesion|reinicia todo|reiniciar todo|borron y cuenta nueva|
    borra todo lo guardado|borra todo lo que hay guardado|borra todas las variables|borra todas mis variables|
    olvida todas las variables|olvida todo lo guardado|limpia la sesion|sesion nueva|nueva sesion|
    vacia la sesion|quiero empezar de cero|vamos a empezar de cero""".replace("\n", "").split("|")
)
_QUE_LLEVAMOS, _EMPEZAR_DE_CERO = (frozenset(" ".join(f.split()) for f in grupo) for grupo in (_QUE_LLEVAMOS, _EMPEZAR_DE_CERO))
#: Palabras de esas frases que, si la persona ha llamado así a algo suyo, ya no son de la consola.
_PALABRAS_DEL_PROGRAMA = frozenset("programa conversacion sesion ordenes resumen esto".split())

#: Lo que tocan estas cosas queda fuera de la memoria de la consola: no se puede deshacer.
_RE_FUERA = re.compile(r"\b(?:os|shutil|subprocess|urllib|webbrowser|turtle|pathlib)\.|\bopen\(|_es\.(?:archivos?_|descargar|borrar)")

#: Marca de «no hay»: None también es un valor.
_NADA: Any = object()

#: Lo que se contesta a una pregunta de sí o no de la consola.
_SI = frozenset(
    [
        "s", "si", "sip", "sep", "y", "yes", "vale", "ok", "okay", "claro", "venga", "dale", "adelante", "hazlo",
        "eso", "exacto", "correcto", "afirmativo", "si por favor", "claro que si", "por supuesto", "eso es",
        "asi es", "de acuerdo", "si eso", "eso mismo", "si hazlo", "si claro",
    ]
)
_NO = frozenset(["n", "no", "nop", "nope", "que va", "para nada", "no gracias", "mejor no", "negativo", "no no", "tampoco", "eso no"])

#: «ejecútalo», «pruébalo»: poner en marcha el programa que se acaba de crear.
_PROBAR = frozenset(
    [
        "ejecutalo", "pruebalo", "lanzalo", "abrelo", "arrancalo", "ponlo en marcha", "ejecutalo ahora", "pruebalo ahora",
        "a ver", "ejecutar", "probar", "probarlo", "ejecutarlo", "ejecuta", "prueba", "ejecuta el programa", "prueba el programa",
        "pon el programa en marcha", "abre el programa", "lanza el programa",
    ]
)
#: «apréndelo»: lo que no se entendió quiere decir lo último que salió bien.
_APRENDELO = frozenset(
    [
        "aprendelo", "aprende eso", "aprende esto", "aprendetelo", "aprendete eso", "eso es lo que queria decir",
        "eso queria decir", "a eso me referia", "me referia a eso", "recuerdalo asi", "acuerdate de eso", "apuntalo asi",
        "eso era", "era eso", "queria decir eso",
    ]
)
#: «el que quieras»: elegir un juego cualquiera.
_CUALQUIERA = frozenset(
    ["cualquiera", "el que quieras", "uno cualquiera", "sorprendeme", "elige tu", "da igual", "me da igual", "lo que quieras", "uno"]
)

#: Cuántos cambios se pueden deshacer.
_MAX_DESHACER = 30


def _dicho_en_espanol(valor: Any, nivel: int = 0) -> Optional[str]:
    """Un dato sencillo tal como se escribe en un programa en español (None si no se puede escribir)."""
    if valor is None:
        return "nada"
    if valor is True:
        return "verdadero"
    if valor is False:
        return "falso"
    if isinstance(valor, int):
        return str(valor) if valor >= 0 else "(%d)" % valor
    if isinstance(valor, float):
        if valor != valor or valor in (float("inf"), float("-inf")):
            return None
        return repr(valor) if valor >= 0 else "(%r)" % valor
    if isinstance(valor, str):
        if "\n" in valor or "\\" in valor or len(valor) > 200:
            return None
        if '"' not in valor:
            return '"%s"' % valor
        if "«" not in valor and "»" not in valor:
            return "«%s»" % valor
        return None
    if type(valor) is list and nivel < 2 and len(valor) <= 50:
        partes = [_dicho_en_espanol(x, nivel + 1) for x in valor]
        if all(parte is not None for parte in partes):
            return "[%s]" % ", ".join(parte for parte in partes if parte is not None)
    return None


def _nombra(codigo: str, nombre: str) -> bool:
    """True si el código usa ese nombre."""
    try:
        arbol = ast.parse(codigo)
    except SyntaxError:
        return False
    return any(isinstance(nodo, ast.Name) and nodo.id == nombre for nodo in ast.walk(arbol))


def _sin_la_tilde_del_pronombre(verbo: str) -> str:
    """El verbo como se escribe sin el pronombre pegado: «ordéna» → «ordena», «añáde» → «añade».

    La eñe se queda; la tilde también cuando es del propio verbo («muéstrame»,
    que es esdrújula, o «envía», que la lleva siempre).
    """
    m = re.search("[áéíóú]", verbo)
    if not m:
        return verbo
    silabas_despues = len(re.findall("[aeiouáéíóúü]+", verbo[m.end():]))
    if silabas_despues >= 2:
        return verbo
    vecinas = verbo[max(0, m.start() - 1):m.start()] + verbo[m.end():m.end() + 1]
    if m.group() in "íú" and any(letra in "aeo" for letra in vecinas):
        return verbo
    return verbo.translate(_SIN_TILDE)


def _cuantas_ordenes(n: int) -> str:
    return "una orden" if n == 1 else "%d órdenes" % n


def _motivo(error: OSError) -> str:
    """Por qué no se ha podido escribir un archivo, dicho en español."""
    if isinstance(error, PermissionError):
        return "no tienes permiso para escribir ahí"
    if isinstance(error, FileNotFoundError):
        return "no existe esa carpeta"
    if isinstance(error, IsADirectoryError):
        return "eso es una carpeta"
    return "el ordenador no me ha dejado"


def _primera_linea(texto: str) -> str:
    lineas = texto.strip().splitlines()
    if not lineas:
        return ""
    return lineas[0] + (" ..." if len(lineas) > 1 else "")


def _nombre_visible(nombre: str) -> str:
    """Un nombre como lo dijo la persona: «capital de francia», no con guiones bajos."""
    return nombre.replace("_", " ").strip() or nombre


def _iguales(a: Any, b: Any, nivel: int = 0) -> bool:
    """True si dos valores guardan lo mismo (aunque uno sea copia del otro)."""
    if a is b:
        return True
    if type(a) is not type(b):
        return False
    try:
        if bool(a == b):
            return True
    except Exception:  # noqa: BLE001 - un objeto raro que no se deja comparar
        return False
    if nivel > 6:
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(_iguales(x, y, nivel + 1) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_iguales(a[k], b[k], nivel + 1) for k in a)
    if type(a).__eq__ is object.__eq__ and hasattr(a, "__dict__") and hasattr(b, "__dict__"):
        return _iguales(vars(a), vars(b), nivel + 1)  # un objeto: se mira lo que guarda
    return False


def _usa_lo_guardado(codigo: str, nombre: str) -> bool:
    """True si el código trabaja con lo guardado bajo ese nombre (no con la palabra, como texto) y no lo machaca."""
    try:
        arbol = ast.parse(codigo)
    except SyntaxError:
        return False
    usado = False
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Name) and nodo.id == nombre:
            usado = True
        if nombre == "eso" and isinstance(nodo, ast.Delete):
            return False  # «bórralo» no habla de lo último que salió: eso no está guardado en ningún sitio
        if isinstance(nodo, ast.Assign) and any(isinstance(t, ast.Name) and t.id == nombre for t in nodo.targets):
            if not any(isinstance(n, ast.Name) and n.id == nombre for n in ast.walk(nodo.value)):
                return False  # «guarda 5 en total»: eso no es seguir con «total», es pisarlo
    return usado


def _es_dato(valor: Any) -> bool:
    """True si es un dato (un número, un texto, una lista...), no una función, una clase o un módulo."""
    return not (isinstance(valor, (type, types.ModuleType)) or callable(valor))


def _se_copia(valor: Any) -> bool:
    """False para lo que no cambia por dentro o no tiene sentido copiar (números, textos, funciones...)."""
    if valor is None or isinstance(valor, (int, float, complex, str, bytes, bool, range, frozenset)):
        return False
    return not (isinstance(valor, (type, types.ModuleType)) or callable(valor))

#: Órdenes de la terminal que alguien puede escribir por costumbre → la frase
#: en español que hace eso mismo (o nada si no hay una frase directa).
ORDENES_TERMINAL: Dict[str, str] = {
    "ls": "lista los archivos",
    "dir": "lista los archivos",
    "ll": "lista los archivos",
    "pwd": "muestra la carpeta actual",
    "cd": "entra en la carpeta fotos",
    "mkdir": "crea la carpeta fotos",
    "rmdir": "borra la carpeta fotos",
    "rm": "borra el archivo notas.txt",
    "cp": "copia notas.txt a copia.txt",
    "mv": "mueve notas.txt a la carpeta fotos",
    "cat": "muestra el contenido de notas.txt",
    "less": "muestra el contenido de notas.txt",
    "more": "muestra el contenido de notas.txt",
    "touch": "crea el archivo notas.txt",
    "echo": "muestra hola",
    "clear": "limpia la pantalla",
    "cls": "limpia la pantalla",
    "python": "ejecuta programa.es",
    "python3": "ejecuta programa.es",
    "bash": "",
    "sh": "",
    "sudo": "",
    "apt": "",
    "git": "",
    "nano": "",
    "vim": "",
    "vi": "",
    "grep": "",
    "chmod": "",
    "man": "",
    "ssh": "",
    "curl": "",
    "wget": "",
    "bash_": "",
}


def quitar_parentesis(texto: str) -> str:
    """«(muestra hola)»: quita los paréntesis que rodean toda la orden.

    Solo si el primero se cierra con el último: «(1 más 2) por (3 más 1)»
    se queda como está.
    """
    texto = texto.strip()
    if not (texto.startswith("(") and texto.endswith(")")):
        return texto
    nivel = 0
    comilla = ""
    for posicion, caracter in enumerate(texto):
        if comilla:
            if caracter == comilla:
                comilla = ""
            continue
        if caracter in "\"'«":
            comilla = "»" if caracter == "«" else caracter
        elif caracter == "(":
            nivel += 1
        elif caracter == ")":
            nivel -= 1
            if nivel == 0 and posicion != len(texto) - 1:
                return texto
    return texto[1:-1].strip() if nivel == 0 else texto


def _enumerar(cosas: List[str]) -> str:
    """«a», «a y b», «a, b y c»."""
    if len(cosas) <= 1:
        return "".join(cosas)
    return ", ".join(cosas[:-1]) + " y " + cosas[-1]


class Consola:
    """El bucle interactivo del transpilador.

    Todo es inyectable para poder probarlo: ``entrada`` (función como
    ``input``), ``salida`` (archivo de texto) y ``memoria`` (el archivo, o
    la :class:`~transpilador.conversacion.Memoria`, donde se apunta lo que
    la persona enseña; por defecto, un archivo en su carpeta personal).
    """

    def __init__(
        self,
        entrada: Optional[Callable[[str], str]] = None,
        salida: Optional[TextIO] = None,
        color: Optional[bool] = None,
        memoria: Union[None, str, Memoria] = None,
    ) -> None:
        self._entrada = entrada or input
        self._salida = salida or sys.stdout
        self.c = Colores(soporta_color(self._salida) if color is None else color)
        self.diccionario = cargar_diccionario()
        self.python = self.nueva_sesion()
        self.interactivo = False
        self.ultimo_codigo = 0
        #: Letras que han escrito los programas (para saber si han mostrado algo).
        self.escrito = 0
        self._buscador: Optional[Buscador] = None
        self._readline: Any = None
        self._opciones: List[str] = []
        self._palabras_inicio: Optional[List[str]] = None
        #: True cuando se está hablando con ella (el bucle interactivo): entonces
        #: contesta también a lo que no enseña nada («Guardado: x vale 2.»).
        self.conversa = False
        self._memoria = memoria
        self._charla: Optional[Conversacion] = None
        #: Mientras se ejecuta una orden, los errores se apartan aquí (para poder explicarlos después).
        self._apartados: Optional[List[str]] = None
        # Lo que se recuerda de la conversación:
        #: lo último que se enseñó o se guardó (se le puede llamar «eso»),
        self.eso: Any = _NADA
        self._eso_reciente = False
        self._eso_puesto = False
        #: la última variable de la que se habló (para «ordénala», «¿es primo?»),
        self.tema = ""
        #: la última orden que salió bien (para «repite»),
        self.ultima_orden = ""
        #: lo último que falló: lo que se dijo y lo que se contestó (para «¿por qué?»),
        self.ultimo_fallo: Optional[Tuple[str, List[str]]] = None
        #: lo que había guardado antes de cada cambio (para «deshaz»),
        # Cada orden que cambió algo: lo dicho, cómo estaba todo antes, si tocó cosas de fuera
        # y dónde empiezan y acaban sus líneas en el programa que llevamos.
        self._deshacer: List[List[Any]] = []
        self._copias: Dict[str, Tuple[Any, Any]] = {}
        self._pesadas: Dict[str, int] = {}
        #: y las órdenes que han salido bien, en orden y tal como se escribirían en un
        #: programa: la conversación es el programa que se lleva escrito.
        self.hechas: List[str] = []
        #: Cuántas de ellas dependían de algo que no se puede escribir (un «eso» que no era un dato sencillo).
        self._hechas_a_medias = 0
        #: Una pregunta de la consola que espera respuesta en la línea siguiente.
        self._pendiente: Optional[Callable[[str], Optional[int]]] = None
        #: Lo último que no se entendió y la orden que salió bien después (para «apréndelo»).
        self._sin_entender = ""
        self._orden_tras_fallo = ""

    def nueva_sesion(self) -> SesionPython:
        """Una sesión vacía (sin variables) que escribe y pregunta por esta consola."""
        return SesionPython(escribir=self.error, leer=self.leer, salida=self._escribir_crudo)

    @property
    def charla(self) -> Conversacion:
        """Quien contesta a lo que no es una orden (y guarda lo que se le enseña)."""
        if self._charla is None:
            memoria = self._memoria
            if not isinstance(memoria, Memoria):
                memoria = Memoria(memoria if memoria is not None else archivo_de_memoria())
            self._charla = Conversacion(memoria, __version__, confirmar=self._confirmar_olvido)
        return self._charla

    # ------------------------------------------------------------------
    # Entrada y salida
    # ------------------------------------------------------------------
    def escribir(self, texto: str = "") -> None:
        print(texto, file=self._salida, flush=True)

    def _escribir_crudo(self, texto: str) -> None:
        """Lo que enseña un programa (ya trae sus saltos de línea)."""
        self.escrito += len(texto)
        self._salida.write(texto)
        self._salida.flush()

    def leer(self, prompt: str = "") -> str:
        """Lee una línea (lanza EOFError con Ctrl+D)."""
        return self._entrada(prompt)

    def error(self, texto: str) -> None:
        if self._apartados is not None:
            self._apartados.append(texto)
            return
        self.escribir(self.c.pintar(texto, "rojo"))

    def nota(self, texto: str) -> None:
        self.escribir(self.c.gris(texto))

    def _decir(self, respuesta: Respuesta) -> int:
        """Enseña lo que contesta la conversación."""
        for linea in respuesta.lineas:
            self.escribir(linea)
        if respuesta.nota:
            self.nota(respuesta.nota)
        return respuesta.codigo

    def confirmar(self, cosas: List[str], orden: str) -> bool:
        """Pregunta antes de hacer algo que no se puede deshacer. Por defecto, NO.

        ``cosas`` dice en español lo que se va a hacer y ``orden`` es lo que
        escribió la persona (nunca el código).
        """
        self.escribir(self.c.pintar("⚠  Vas a %s." % _enumerar(cosas), "amarillo", "negrita"))
        self.escribir("   No va a la papelera: no se puede deshacer.")
        self.escribir("   Has pedido: %s" % self.c.cian(orden.strip().splitlines()[0] if orden.strip() else ""))
        try:
            respuesta = normalizar(self.leer("   ¿Continuar? [s/N] ").strip())
        except (EOFError, KeyboardInterrupt):
            self.escribir("")
            respuesta = ""
        aceptado = respuesta in ("s", "si", "y", "yes", "vale", "ok", "claro")
        if not aceptado:
            self.nota("   Cancelado. No se ha hecho nada.")
        return aceptado

    def _confirmar_olvido(self, que: str) -> bool:
        """«olvídalo todo»: se pregunta antes, porque lo olvidado no vuelve."""
        try:
            respuesta = llano(self.leer("¿Seguro que quieres %s? [s/N] " % que))
        except (EOFError, KeyboardInterrupt):
            self.escribir("")
            respuesta = ""
        return respuesta in ("s", "si", "y", "yes", "vale", "ok", "claro", "seguro")

    # ------------------------------------------------------------------
    # Prompt
    # ------------------------------------------------------------------
    def _ruta_corta(self) -> str:
        try:
            cwd = os.getcwd()
        except OSError:
            return "?"
        home = os.path.expanduser("~").rstrip(os.sep)
        if home and (cwd == home or cwd.startswith(home + os.sep)):
            return "~" + cwd[len(home):]
        return cwd

    def prompt(self) -> str:
        return self.c.prompt("(es) ", "magenta") + self.c.prompt(self._ruta_corta(), "negrita", "azul") + "> "

    def prompt_continuacion(self) -> str:
        return self.c.prompt("...  ", "amarillo")

    # ------------------------------------------------------------------
    # Procesar una línea
    # ------------------------------------------------------------------
    def procesar(self, linea: str) -> int:
        """Interpreta una línea y devuelve el código de salida (0 = bien)."""
        texto = linea.strip()
        if not texto:
            return 0
        codigo = self._procesar(texto)
        self.ultimo_codigo = codigo
        return codigo

    def _procesar(self, texto: str) -> int:
        minus = texto.lower()
        for prefijo in PREFIJOS_ANTIGUOS:
            if minus.startswith(prefijo):
                texto = quitar_parentesis(texto[len(prefijo):])
                if not texto:
                    self.nota("Ya no hace falta escribir «%s»: aquí todo es programar en español." % prefijo)
                    return 0
                break
        pendiente, self._pendiente = self._pendiente, None
        if pendiente is not None:
            contestado = pendiente(texto)
            if contestado is not None:
                return contestado
        interno = self._orden_de_consola(texto)
        if interno is not None:
            return interno
        recordado = self.charla.lo_recordado(texto, list(self._propias()))
        if recordado is not None:
            return self._decir(recordado)
        return self.hacer(texto)

    def _es_nombre_propio(self, palabra: str) -> bool:
        """True si la persona ha llamado así a una variable, función o clase."""
        return any(normalizar(nombre) == palabra for nombre in self.python.variables())

    def _orden_de_consola(self, texto: str) -> Optional[int]:
        """Lo que contesta la propia consola (conversación y órdenes suyas). None si no es nada de eso."""
        n = " ".join(normalizar(texto).split()).strip(" ¿?¡!.,")
        if not n:
            return None
        palabras = n.split()
        primera = palabras[0]
        if self._es_nombre_propio(primera):
            return None  # «ayuda vale 5» y luego «ayuda»: es su variable
        dicho = llano(texto)
        if dicho in _POR_QUE and (self.ultimo_fallo is not None or dicho.startswith(("por que", "que ha", "que he"))):
            return self.por_que()
        aprendida = self._ensenar_o_recordar(texto)
        if aprendida is not None:
            return aprendida  # «cuando diga X, haz Y», «apréndelo», o algo que ya se aprendió
        pedido = self._pedido_de_programa(texto)
        if pedido is not None:
            return self.crear_programa(pedido)  # «créame un programa que…», «hazme un juego»
        respuesta = self.charla.contestar(texto, list(self.python.variables()))
        if respuesta is not None:
            codigo = self._decir(respuesta)
            if dicho.startswith("mi nombre es "):
                self._hacer_callado(texto)  # además de recordarlo, es guardar algo en «nombre»
            return codigo
        if len(palabras) > 1 and palabras[1] in _ASIGNAN:
            return None  # «ayuda vale 5»: se guarda algo con ese nombre
        if n in PALABRAS_SALIR:
            raise SalirConsola()
        if n == "?":
            self.ayuda(None)
            return 0
        m = _RE_AYUDA.fullmatch(n)
        if m:
            self.ayuda(m.group("tema"))
            return 0
        if n in PALABRAS_TUTORIAL:
            from .tutorial import ejecutar_tutorial

            return ejecutar_tutorial(self)
        if n in PALABRAS_HISTORIAL:
            return self.historial()
        if n in PALABRAS_VARIABLES:
            return self.variables()
        del_programa = self._del_programa(texto, dicho)
        if del_programa is not None:
            return del_programa
        if dicho in _REPETIR:
            return self.repetir()
        if dicho in _DESHACER and "turtle" not in self.python.ns:
            return self.deshacer()
        if _RE_COMO_SE_ESCRIBE.fullmatch(n):
            return None  # «cómo se escribe 123»: lo contesta el programa
        m = _RE_COMO.fullmatch(n)
        if m:
            recordado = self.charla.lo_recordado(texto, list(self._propias()))
            if recordado is not None:
                return self._decir(recordado)  # «¿cómo se llama mi perro?»: eso me lo contó
            return self.como_se_dice(m.group("frase"))
        orden = texto.split()[0].lower()
        if orden in ORDENES_TERMINAL and orden not in self.diccionario.palabras:
            return self._orden_de_terminal(orden)
        return None

    def _orden_de_terminal(self, orden: str) -> int:
        """Alguien ha escrito una orden de la terminal: se le dice cómo es en español."""
        frase = ORDENES_TERMINAL.get(orden, "")
        self.error("«%s» es una orden de la terminal, y aquí se habla en español." % orden)
        if frase:
            self.escribir("Dilo así: " + self.c.cian(frase))
        else:
            self.nota("Escribe «ayuda» para ver lo que puedes decir.")
        return 1

    # ------------------------------------------------------------------
    # Traducir y ejecutar
    # ------------------------------------------------------------------
    def traducir(self, texto: str) -> Traduccion:
        """Traduce sin ejecutar (lanza :class:`ErrorEspanol` si no se entiende)."""
        return self.python.traducir(texto)

    def hacer(self, texto: str) -> int:
        """Entiende y ejecuta una orden en español (o un bloque de varias líneas)."""
        with self._con_eso(texto) as texto:
            return self._hacer(texto)

    def _hacer(self, texto: str) -> int:
        entendido = self._con_pronombre(texto)
        if entendido is _NADA:
            return 1  # «muéstralo», sin haber hablado de nada: ya se ha preguntado a qué se refiere
        if entendido is not None:
            return self._hacer_entendido(*entendido)
        try:
            traduccion = self.traducir(texto)
            if traduccion.pendiente:
                texto = self._leer_bloque(texto)
                traduccion = self.traducir(texto)
            else:
                texto, traduccion = self._esto_es_eso(texto, traduccion)
                if traduccion.desconocidas:
                    # «muestra mis archivos»: sin entenderla entera, se tomaría como un texto. Si dicha de otra
                    # manera se entiende entera («muestra los archivos»), es eso.
                    entendido = self._interpretar(texto)
                    if entendido is not None:
                        return self._hacer_entendido(*entendido)
        except ErrorEspanol as error:
            pedido = self._pedido_de_programa(texto, relajado=True)
            if pedido is not None:
                return self.crear_programa(pedido)  # «créame una calculadora»: no es una orden, es pedir un programa
            # Dicho de otra manera, ¿se entiende entero y sin dudas? («pon la fecha de hoy» → «muestra la fecha
            # de hoy»). Si no, se prueba con aquello de lo que se está hablando («súmale 3», «el doble»).
            interpretado = self._interpretar(texto)
            if interpretado is not None and interpretado[1].dudas == 0:
                return self._hacer_entendido(*interpretado)
            entendido = self._con_el_tema(texto) or interpretado
            if entendido is not None:
                return self._hacer_entendido(*entendido)
            return self.no_entendido(error, texto)
        if not traduccion.codigo.strip():
            return 0
        if self._orden_a_medias(texto, traduccion):
            return 1
        cosas = peligros(traduccion.codigo)
        if cosas and not self.confirmar(cosas, texto):
            return 1
        return self._correr(texto, traduccion)

    def _esto_es_eso(self, texto: str, traduccion: Traduccion) -> Tuple[str, Traduccion]:
        """«guarda esto en total»: si «esto» no es nada del programa, es lo último que salió (como «eso»)."""
        if not self._eso_puesto or "esto" not in [normalizar(palabra) for palabra in traduccion.desconocidas]:
            return texto, traduccion
        if any(comilla in texto for comilla in "\"'«»“”") or self._es_nombre_propio("esto"):
            return texto, traduccion
        con_eso = re.sub(r"\besto\b", "eso", texto, flags=re.IGNORECASE)
        try:
            otra = self.traducir(con_eso)
        except ErrorEspanol:
            return texto, traduccion
        if otra.pendiente or not _nombra(otra.codigo, "eso") or len(otra.desconocidas) >= len(traduccion.desconocidas):
            return texto, traduccion
        return con_eso, otra

    def _orden_a_medias(self, texto: str, traduccion: Traduccion) -> bool:
        """«borra», sin más: no es el nombre de nada guardado, es una orden a la que le falta decir qué."""
        palabras = texto.strip(" ¿?¡!.").split()
        if len(palabras) != 1:
            return False
        verbo = normalizar(palabras[0])
        if not self._es_una_orden(verbo):
            return False
        if not re.fullmatch(r"_es\.ver\(\w+\)", traduccion.codigo.strip()):
            return False  # sola ya hace algo («muestra», «para»...)
        self.ultimo_fallo = (texto, ["A «%s» le falta decir qué." % palabras[0]])
        return self._preguntar_lo_que_falta(texto)

    def _hacer_callado(self, texto: str) -> int:
        """Hace una orden sin contestar nada más (ni «Guardado...» ni errores)."""
        try:
            traduccion = self.traducir(texto)
        except ErrorEspanol:
            return 1
        if traduccion.pendiente or not traduccion.codigo.strip() or peligros(traduccion.codigo):
            return 1
        return self._correr(texto, traduccion, callado=True)

    def _leer_bloque(self, primera: str) -> str:
        """Lee lo de dentro de un bloque (si, repite, función...) hasta una línea vacía o «fin»."""
        lineas = [primera]
        while True:
            try:
                linea = self.leer(self.prompt_continuacion())
            except EOFError:
                break
            if not linea.strip():
                break
            lineas.append(linea.rstrip("\n"))
            if not self.python.bloque_abierto("\n".join(lineas)):
                break  # se ha cerrado con «fin»
        return "\n".join(lineas)

    def no_entendido(self, error: ErrorEspanol, texto: str = "") -> int:
        """No se ha entendido: se dice, y se propone otra manera (o se pregunta lo que falta).

        Devuelve 0 si al final sí se ha podido contestar (con algo que se le enseñó).
        """
        lineas = error.lineas()
        una_linea = bool(texto) and "\n" not in texto
        if una_linea and es_pregunta(texto):
            # «¿cuál es el total del mes?», con una variable «total»: no era del programa.
            recordado = self.charla.lo_recordado(texto)
            if recordado is not None:
                return self._decir(recordado)
            if self._es_del_mundo(texto):
                respuesta = self.charla.no_lo_se(texto)
                self.ultimo_fallo = (texto, list(respuesta.lineas))
                self._decir(respuesta)
            else:
                self.ultimo_fallo = (texto, ["No he entendido la pregunta."])
                self.error("No he entendido la pregunta.")
                self.nota(
                    "Sé contestar cuentas y preguntas sobre lo que has guardado: ¿cuánto es 12 por 12?, ¿x es par?, "
                    "¿cuántos elementos tiene lista? Y te digo cómo se dice algo: cómo ordeno una lista"
                )
            return 1
        if texto:
            self.ultimo_fallo = (texto, lineas)
            if una_linea:
                self._sin_entender, self._orden_tras_fallo = texto, ""
        if getattr(error, "exacto", False):
            pass  # «crea 1.txt ahí» sin carpeta de antes: el mensaje ya dice lo que falta
        elif una_linea and getattr(error, "texto_paso", ""):
            # «crea 1.txt, mustra hola»: se corrige el paso que falla y se propone la línea entera.
            if self._proponer_correccion(error, error.texto_paso, entera=texto):
                return 1
        elif una_linea and (self._proponer_correccion(error, texto) or self._preguntar_lo_que_falta(texto)):
            return 1
        for linea in lineas:
            self.error(linea)
        self.nota("Escribe «ayuda» para ver lo que sé hacer, o pregúntame: cómo ordeno una lista")
        if self.conversa and una_linea:
            self.nota("(Si me lo dices de otra manera y sale bien, di «apréndelo» y la próxima vez lo entenderé.)")
        return 1

    # ------------------------------------------------------------------
    # Entender lo que se dice con libertad, y aprender de la persona
    # ------------------------------------------------------------------
    def _interpretar(self, texto: str) -> Optional[Tuple[str, Traduccion]]:
        """«quiero ver mis puertos cercanos» → «muestra los puertos…», si dicho así se entiende entero."""
        from .mente.entender import interpretar

        return interpretar(texto, self.traducir, conocidos=self.python.ns.keys())

    def _ensenar_o_recordar(self, texto: str) -> Optional[int]:
        """«cuando diga X, haz Y» (se aprende), «apréndelo», o una frase que ya se aprendió. None si no es nada de eso."""
        from .mente.entender import ensenanza

        ensenado = ensenanza(texto)
        if ensenado is not None:
            return self._aprender(*ensenado)
        dicho = llano(texto)
        if dicho in _APRENDELO:
            if not self._sin_entender or not self._orden_tras_fallo:
                self.escribir("No sé qué tengo que aprender: dímelo así: " + self.c.cian("cuando diga buenos días, haz muestra la hora"))
                return 1
            codigo = self._aprender(self._sin_entender, self._orden_tras_fallo)
            self._sin_entender = self._orden_tras_fallo = ""
            return codigo
        orden = self.charla.memoria.aprendida(texto)
        if orden is None or llano(orden) == dicho:
            return None
        if self.conversa:
            self.nota("(Entiendo: %s)" % orden)
        return self.hacer(orden)

    def _aprender(self, dicho: str, orden: str) -> int:
        """Apunta en la memoria que ``dicho`` quiere decir ``orden`` (si ``orden`` se entiende)."""
        from .mente.entender import se_puede_hacer

        encontrada = self._la_mejor([orden])
        if encontrada is None or not se_puede_hacer(encontrada[1], self.python.ns.keys()):
            self.error("No entiendo «%s», así que no lo puedo aprender." % orden)
            self.nota("Dímelo con una orden que funcione, por ejemplo: cuando diga buenos días, haz muestra la hora")
            return 1
        memoria = self.charla.memoria
        dicho = memoria.aprender(dicho, orden)
        guardado = memoria.guardar()
        self.escribir("Aprendido: cuando digas «%s», haré «%s»." % (dicho, orden))
        if not guardado:
            self.nota("(No he podido guardarlo en el archivo de mi memoria: me acordaré mientras esté abierta.)")
        return 0

    def _proponer_correccion(self, error: ErrorEspanol, texto: str, entera: str = "") -> bool:
        """«mustra hola»: si con una palabra parecida se entiende, se pregunta si era eso.

        Con ``entera``, ``texto`` es uno de sus pasos: se corrige ese paso y se
        propone la línea entera con el paso corregido.
        """
        palabras = texto.split()
        if not error.sugerencias or not palabras:
            return False
        resto = " ".join(palabras[1:])
        candidatas = [("%s %s" % (sugerencia, resto)).strip() for sugerencia in error.sugerencias]
        if entera:
            if texto not in entera:
                return False
            candidatas = [entera.replace(texto, candidata, 1) for candidata in candidatas]
        encontrada = self._la_mejor(candidatas)
        if encontrada is None:
            return False
        frase = encontrada[0]
        if entera:
            self.error("No entiendo «%s» (en el paso %d)." % (palabras[0], error.paso))
        else:
            self.error("No entiendo «%s»." % palabras[0])
        self.escribir("¿Querías decir «%s»?" % self.c.cian(frase))
        if self.conversa:
            self.nota("(Contesta «sí» y lo hago.)")

        def contestar(respuesta: str) -> Optional[int]:
            dicho = llano(respuesta)
            if dicho in _SI:
                return self.hacer(frase)
            if dicho in _NO:
                self.escribir("Vale, no hago nada. Dímelo de otra manera.")
                return 0
            return None  # no ha contestado a la pregunta: es otra cosa

        self._pendiente = contestar
        return True

    def _ejemplos_de(self, verbo: str, frase: str = "", cuantos: int = 2) -> List[str]:
        """Frases de ejemplo del diccionario que empiezan por esa orden (primero, las que más se parecen)."""
        frases: List[str] = []
        entradas = (self.buscador.buscar(frase, cuantas=8) if len(frase.split()) > 1 else []) + self.buscador.por_palabra(verbo)
        for entrada in entradas:
            for ejemplo, _ in entrada.ejemplos:
                linea = ejemplo.splitlines()[-1].strip()
                if normalizar(linea).split()[:1] == [verbo] and len(linea.split()) > 1 and linea not in frases:
                    frases.append(linea)
                    break
            if len(frases) >= cuantos:
                break
        return frases

    def _preguntar_lo_que_falta(self, texto: str) -> bool:
        """«suma 3», «borra»: la orden se conoce pero está a medias. Se pregunta lo que falta."""
        palabras = texto.split()
        verbo = normalizar(palabras[0]).strip("¿¡") if palabras else ""
        if not self._es_una_orden(verbo) or len(palabras) > 6:
            return False
        frase = texto.strip().rstrip(" .!")
        self.error("Entiendo «%s», pero a la frase le falta algo." % palabras[0])
        ejemplos = self._ejemplos_de(verbo, frase)
        if ejemplos:
            self.escribir("Por ejemplo: " + "   ·   ".join(self.c.cian(ejemplo) for ejemplo in ejemplos))
        self.nota(
            "Dime lo que falta y sigo (o escribe la frase entera)."
            if self.conversa
            else "Escribe «ayuda %s» para ver todas las maneras de decirlo." % verbo
        )

        def completar(respuesta: str) -> Optional[int]:
            dicho = respuesta.strip().rstrip(" .!")
            if not dicho or len(dicho.split()) > 6 or es_pregunta(respuesta):
                return None
            if llano(dicho) in _NO or llano(dicho) in ("nada", "dejalo", "olvidalo", "da igual"):
                self.escribir("Vale, lo dejamos.")
                return 0
            sola = self._la_mejor([dicho], sin_dudas=True)
            if sola is not None and sola[1].clases != ["expresion"]:
                return None  # ha escrito otra orden entera, no lo que faltaba
            candidatas = ["%s %s" % (frase, dicho)] + ["%s %s %s" % (frase, nexo, dicho) for nexo in ("a", "en", "de", "con")]
            encontrada = self._la_mejor(candidatas, sin_dudas=True) or self._la_mejor(candidatas[:1])
            if encontrada is None:
                return None
            return self._hacer_entendido(*encontrada)

        self._pendiente = completar
        return True

    def _es_del_mundo(self, pregunta: str) -> bool:
        """True si la pregunta habla de cosas que no son del programa (una capital, quién descubrió algo...)."""
        propias = set()
        for nombre in self._propias():
            propias.update(normalizar(nombre).split("_"))
        palabras = llano(pregunta).split()
        if propias.intersection(palabras):
            return False  # habla de algo suyo: es una pregunta sobre su programa
        for palabra in palabras:
            if palabra in self.diccionario.palabras or palabra in self.diccionario.claves_sentencia:
                continue
            if not palabra.isalpha() or len(palabra) < 3:
                continue  # números, fechas, una letra suelta...
            if palabra in ("quien", "quienes", "cuando", "donde", "adonde", "que", "cual", "cuales"):
                continue
            return True
        return False

    # ------------------------------------------------------------------
    # Ejecutar, y acordarse de lo que ha pasado
    # ------------------------------------------------------------------
    def _propias(self) -> Dict[str, Any]:
        """Lo que la persona tiene guardado (sin «eso», que lo pone la consola, ni los módulos que trae una orden)."""
        variables = {
            nombre: valor for nombre, valor in self.python.variables().items() if not isinstance(valor, types.ModuleType)
        }
        if self._eso_puesto:
            variables.pop("eso", None)
        return variables

    def _foto(self) -> Dict[str, Any]:
        """Copia de lo guardado: para saber qué cambia una orden y para poder deshacerla."""
        foto: Dict[str, Any] = {}
        memo: Dict[int, Any] = {}
        for nombre, valor in self._propias().items():
            if not _se_copia(valor) or self._pesadas.get(nombre) == id(valor):
                foto[nombre] = valor
                continue
            anterior = self._copias.get(nombre)
            if anterior is not None and anterior[0] is valor and _iguales(anterior[1], valor):
                foto[nombre] = anterior[1]  # no ha cambiado: vale la copia que ya había
                continue
            inicio = time.perf_counter()
            try:
                copia = copy.deepcopy(valor, memo)
            except Exception:  # noqa: BLE001 - hay cosas que no se pueden copiar (un archivo abierto...)
                copia = valor
            if time.perf_counter() - inicio > 0.2:
                self._pesadas[nombre] = id(valor)  # demasiado grande para copiarlo en cada orden
            self._copias[nombre] = (valor, copia)
            foto[nombre] = copia
        return foto

    def _correr(self, texto: str, traduccion: Traduccion, callado: bool = False) -> int:
        """Ejecuta una orden ya traducida y apunta lo que ha pasado. Devuelve 0 si ha ido bien."""
        ayudas = self.python.ns.get("_es")
        antes = self._foto()
        escrito = self.escrito
        eso_antes: Any = _NADA
        if self._eso_puesto and "eso" in self.python.ns:
            eso_antes = self.python.ns["eso"]
            if _se_copia(eso_antes):
                try:
                    eso_antes = copy.deepcopy(eso_antes)
                except Exception:  # noqa: BLE001
                    eso_antes = _NADA
        if ayudas is not None:
            ayudas.ultimo_ensenado = SIN_ENSENAR
        self._apartados = []
        try:
            bien = self.python.correr(traduccion)
        finally:
            fallos, self._apartados = self._apartados, None
        despues = self._propias()
        nuevos = [n for n in despues if n not in antes]
        borrados = [n for n in antes if n not in despues]
        cambiados = [n for n in despues if n in antes and not _iguales(antes[n], despues[n])]
        fuera = bool(_RE_FUERA.search(traduccion.codigo))
        apunte: Optional[List[Any]] = None
        if nuevos or borrados or cambiados:
            apunte = [texto, antes, fuera, len(self.hechas), len(self.hechas)]
        elif fuera and self.escrito == escrito and bien:
            apunte = [texto, None, True, len(self.hechas), len(self.hechas)]
        if apunte is not None:
            self._deshacer.append(apunte)
        del self._deshacer[:-_MAX_DESHACER]
        if not bien:
            if traduccion.desconocidas and "no existe todavía" not in " ".join(fallos):
                # Lo que no se conoce se toma como texto: si ha fallado, puede que sea por eso.
                palabras = list(dict.fromkeys(traduccion.desconocidas))[:4]
                fallos.append(
                    "(No conozco %s: lo he tomado como un texto. Si es un nombre tuyo, créalo antes: %s vale ...)"
                    % (" ni ".join("«%s»" % palabra for palabra in palabras), palabras[0])
                )
            if not callado:
                for linea in fallos:
                    self.error(linea)
                self.ultimo_fallo = (texto, fallos)
            return 1
        self.ultimo_fallo = None
        self.ultima_orden = texto
        if self._sin_entender and not callado:
            self._orden_tras_fallo = texto  # puede que sea lo que se quería decir (para «apréndelo»)
        cambios = bool(nuevos or cambiados or borrados)
        ensenado_eso = False
        if eso_antes is not _NADA and not cambios and self.escrito == escrito and ayudas is not None and not callado:
            eso_ahora = self.python.ns.get("eso", _NADA)
            if eso_ahora is not _NADA and not _iguales(eso_antes, eso_ahora):
                ayudas.imprimir(eso_ahora)  # «súmale 2» a lo último que salió: se enseña cómo queda
                ensenado_eso = True
        self._apuntar_en_el_programa(texto, traduccion, eso_antes, ensenado_eso)
        if apunte is not None:
            apunte[4] = len(self.hechas)  # hasta aquí llegan las líneas de esta orden
        ensenado = ayudas.ultimo_ensenado if ayudas is not None else SIN_ENSENAR
        self._apuntar_tema(texto, ensenado, despues, nuevos + cambiados)
        if self.conversa and not callado and self.escrito == escrito:
            self.nota(self._hecho(antes, despues, nuevos, cambiados, borrados))
        return 0

    def _apuntar_tema(self, texto: str, ensenado: Any, despues: Dict[str, Any], tocadas: List[str]) -> None:
        """Se queda con de qué se ha hablado: lo último que salió («eso») y la variable de la que se trata."""
        datos = [n for n in tocadas if _es_dato(despues[n])]
        if ensenado is not SIN_ENSENAR:
            self.eso = ensenado
            self._eso_reciente = True
        if len(datos) == 1:
            self.tema = datos[0]
            if ensenado is SIN_ENSENAR:
                self.eso = despues[datos[0]]
                self._eso_reciente = False
            return
        dicho = " %s " % llano(texto)
        nombradas = [
            (dicho.rfind(" %s " % _nombre_visible(normalizar(nombre))), nombre)
            for nombre, valor in despues.items()
            if _es_dato(valor)
        ]
        nombradas = [par for par in nombradas if par[0] >= 0]
        if nombradas:
            self.tema = max(nombradas)[1]

    def _texto_de(self, valor: Any, largo: int = 70) -> str:
        """Un valor como se le enseña a una persona, en una línea y sin pasarse de largo."""
        if isinstance(valor, type):
            return "(una clase)"
        if isinstance(valor, types.ModuleType):
            return "(un módulo)"
        if callable(valor):
            return "(una función)"
        ayudas = self.python.ns.get("_es")
        try:
            texto = ayudas.texto(valor) if ayudas is not None else str(valor)
        except Exception:  # noqa: BLE001 - un objeto raro no debe romper la lista
            texto = "(un objeto)"
        texto = " ".join(texto.split())
        if len(texto) > largo:
            texto = texto[: largo - 3] + "..."
        return texto

    def _hecho(
        self, antes: Dict[str, Any], despues: Dict[str, Any], nuevos: List[str], cambiados: List[str], borrados: List[str]
    ) -> str:
        """Lo que se contesta cuando una orden ha ido bien y no ha enseñado nada."""
        frases: List[str] = []

        def con_valor(nombres: List[str]) -> str:
            if len(nombres) > 3:
                return "%s y %d más" % (", ".join(_nombre_visible(n) for n in nombres[:3]), len(nombres) - 3)
            return _enumerar(
                ["%s vale %s" % (_nombre_visible(n), self._texto_de(despues[n], 60) or "(un texto vacío)") for n in nombres]
            )

        funciones = [n for n in nuevos + cambiados if callable(despues[n]) and not isinstance(despues[n], type)]
        clases = [n for n in nuevos + cambiados if isinstance(despues[n], type)]
        datos_nuevos = [n for n in nuevos if _es_dato(despues[n])]
        datos_cambiados = [n for n in cambiados if _es_dato(despues[n])]
        if funciones:
            frases.append(
                "Aprendido: ya sé %s." % _enumerar([_nombre_visible(n) for n in funciones])
                if len(funciones) > 1
                else "Aprendido: ya sé hacer «%s»." % _nombre_visible(funciones[0])
            )
        if clases:
            frases.append("Aprendido: ya sé lo que es %s." % _enumerar(["«%s»" % _nombre_visible(n) for n in clases]))
        if datos_nuevos:
            frases.append("Guardado: %s." % con_valor(datos_nuevos))
        if datos_cambiados:
            frases.append("Ahora %s." % con_valor(datos_cambiados))
        if borrados:
            frases.append("Borrado: %s." % _enumerar([_nombre_visible(n) for n in borrados]))
        return " ".join(frases) if frases else "Hecho."

    # ------------------------------------------------------------------
    # «eso», «muéstralo», «¿es primo?»: lo que se dice sin nombrar de qué se habla
    # ------------------------------------------------------------------
    @contextlib.contextmanager
    def _con_eso(self, texto: str) -> Any:
        """Mientras se hace una orden, «eso» es lo último que salió (si la persona no tiene nada llamado así)."""
        if self.eso is _NADA or self._eso_puesto or "eso" in self.python.ns:
            yield texto
            return
        if '"' not in texto and "«" not in texto and "'" not in texto:
            texto = self._nombrar_eso(texto)
        puesto = self.eso
        self.python.ns["eso"] = puesto
        self._eso_puesto = True
        try:
            yield texto
        finally:
            self._eso_puesto = False
            valor = self.python.ns.pop("eso", puesto)
            if valor is not puesto:
                self.eso = valor  # «eso vale 5»: pues eso es 5
                self._eso_reciente = True

    def _nombrar_eso(self, texto: str) -> str:
        """«el resultado anterior», «ese número»... → «eso» (si no hay nada suyo que se llame «resultado»)."""
        patrones = [_RE_LO_ANTERIOR]
        if not self._es_nombre_propio("resultado"):
            patrones.append(_RE_EL_RESULTADO)
        for patron in patrones:
            sin_tildes = normalizar(texto)  # misma longitud: las posiciones valen para el original
            trozos: List[str] = []
            desde = 0
            for m in patron.finditer(sin_tildes):
                trozos.append(texto[desde : m.start()] + "eso")
                desde = m.end()
            texto = "".join(trozos) + texto[desde:]
        return texto

    def _temas(self, primero_el_nombre: bool) -> List[str]:
        """De qué se puede estar hablando: la última variable nombrada y «eso», lo más probable primero."""
        temas: List[str] = []
        if self.tema and self.tema in self.python.ns:
            temas.append(_nombre_visible(self.tema))
        if self.eso is not _NADA and self._eso_puesto:
            if self.tema and self.python.ns.get(self.tema) is self.eso:
                pass  # son lo mismo: basta con el nombre
            elif self._eso_reciente and not primero_el_nombre:
                temas.insert(0, "eso")
            else:
                temas.append("eso")
        return temas

    def _con_pronombre(self, texto: str) -> Any:
        """«muéstralo», «ordénala», «súmale 3»: la misma orden, nombrando aquello de lo que se habla.

        Devuelve ``(frase, traducción)`` si se entiende así, None si la frase
        no lleva pronombre y ``_NADA`` si lo lleva pero no se sabe de qué se habla.
        """
        if "\n" in texto:
            return None
        palabras = texto.split()
        primera = normalizar(palabras[0]).strip("¿¡")
        if primera in self.diccionario.palabras or self._es_nombre_propio(primera):
            return None  # una palabra que ya se entiende sola
        partes = self._verbo_y_pronombre(palabras[0])
        if partes is None:
            return None
        verbos, pronombre = partes
        return self._con_el_verbo(texto, verbos, pronombre) or self._sin_tema(pronombre)

    def _verbo_y_pronombre(self, palabra: str) -> Optional[Tuple[List[str], str]]:
        """«añádele» → (["añade"], "le"): la orden que hay en la palabra y el pronombre que lleva pegado."""
        dicho = palabra.strip("¿¡").lower()
        m = _RE_PRONOMBRE.fullmatch(normalizar(dicho))
        if not m:
            return None
        verbos = [v for v in (m.group("verbo") + (m.group("me") or ""), m.group("verbo")) if v in self.diccionario.claves_sentencia]
        if not verbos:
            return None
        return [_sin_la_tilde_del_pronombre(dicho[: len(v)]) for v in verbos], m.group("pron")

    def _con_el_verbo(self, texto: str, verbos: List[str], pronombre: str) -> Any:
        resto = " ".join(texto.split()[1:]).rstrip(" .!")
        # «ordénala» habla de algo con nombre (la lista); «súmale 2» o «guárdalo», de lo último que salió.
        for tema in self._temas(primero_el_nombre=pronombre in ("la", "las", "los", "les")):
            candidatas: List[str] = []
            for verbo in dict.fromkeys(verbos):
                if pronombre in ("le", "les"):
                    candidatas += ["%s %s a %s" % (verbo, resto, tema), "%s %s de %s" % (verbo, resto, tema)]
                    candidatas += ["%s %s en %s" % (verbo, resto, tema), "%s %s %s" % (verbo, tema, resto)]
                else:
                    candidatas += ["%s %s %s" % (verbo, tema, resto), "%s %s de %s" % (verbo, resto, tema)]
            encontrada = self._la_mejor([" ".join(c.split()) for c in candidatas], usa=tema)
            if encontrada is not None:
                return encontrada
        return None

    def _sin_tema(self, pronombre: str) -> Any:
        if self._temas(primero_el_nombre=True):
            return None  # se sabe de qué se habla, pero así no se entiende: que lo diga el error de siempre
        self.escribir("¿A qué te refieres con «%s»? Todavía no hemos hablado de nada." % pronombre)
        self.nota("Dímelo con su nombre, por ejemplo: muestra total")
        return _NADA

    def _la_mejor(
        self, candidatas: List[str], sin_dudas: bool = False, usa: str = ""
    ) -> Optional[Tuple[str, Traduccion]]:
        """De varias maneras de decir algo, la que mejor se entiende (None si ninguna se entiende).

        Con ``usa`` solo valen las que trabajan con lo guardado bajo ese
        nombre: «crea la carpeta lista» no es seguir hablando de «lista».
        """
        mejor: Optional[Tuple[str, Traduccion]] = None
        for frase in dict.fromkeys(candidatas):
            try:
                traduccion = self.traducir(frase)
            except ErrorEspanol:
                continue
            if traduccion.pendiente or not traduccion.codigo.strip() or (sin_dudas and traduccion.dudas):
                continue
            if usa and not _usa_lo_guardado(traduccion.codigo, usa.replace(" ", "_")):
                continue
            if mejor is None or traduccion.dudas < mejor[1].dudas:
                mejor = (frase, traduccion)
        return mejor

    def _con_el_tema(self, texto: str) -> Optional[Tuple[str, Traduccion]]:
        """Lo que no se entiende solo («¿es primo?», «por 2», «el doble») se prueba con aquello de lo que se habla."""
        if "\n" in texto:
            return None
        frase = texto.strip().lstrip("¿¡ ").rstrip("?!. ")
        pregunta = "?" in texto
        sin_y = re.sub(r"^(?:y|pero|entonces|pues)\s+", "", frase, flags=re.IGNORECASE)
        con_y = sin_y != frase
        if not sin_y:
            return None
        primera = normalizar(sin_y.split()[0])
        partes = self._verbo_y_pronombre(sin_y.split()[0])
        if partes is not None:  # «súmale 3»: la palabra existe, pero le falta decir a qué
            encontrada = self._con_el_verbo(sin_y, *partes)
            if encontrada is not None:
                return encontrada
        sin_su = re.sub(r"^(?:su|sus)\s+", "", sin_y, flags=re.IGNORECASE)
        orden = self._es_una_orden(primera) and not pregunta
        for tema in self._temas(primero_el_nombre=con_y or orden):
            if orden:  # «añade 5», «suma 3»: una orden a la que le falta decir a qué
                candidatas = ["%s %s %s" % (sin_y, nexo, tema) for nexo in ("a", "en", "de")]
                candidatas += ["%s %s" % (sin_y, tema), "%s %s" % (tema, sin_y)]
            else:  # «por 2», «el doble», «¿es primo?»: una cuenta o una pregunta sin decir de qué
                candidatas = ["%s %s" % (tema, sin_y), "%s %s" % (sin_y, tema), "%s de %s" % (sin_su, tema)]
            if pregunta:
                candidatas = ["¿%s?" % c for c in candidatas]
            encontrada = self._la_mejor(candidatas, sin_dudas=True, usa=tema)
            if encontrada is not None:
                return encontrada
        return None

    def _es_una_orden(self, palabra: str) -> bool:
        """True si con esa palabra se manda algo («suma», «borra»), no si solo enlaza («por», «la», «es»)."""
        return (
            palabra in self.diccionario.claves_sentencia
            and palabra not in NO_MANDAN
            and not self._es_nombre_propio(palabra)
        )

    def _hacer_entendido(self, frase: str, traduccion: Traduccion) -> int:
        """Hace lo que se ha entendido al completar la frase, y dice cómo se ha entendido."""
        if self.conversa:
            self.nota("(Entiendo: %s)" % frase)
        cosas = peligros(traduccion.codigo)
        if cosas and not self.confirmar(cosas, frase):
            return 1
        return self._correr(frase, traduccion)

    # ------------------------------------------------------------------
    # La conversación es un programa: verlo, guardarlo y empezar de cero
    # ------------------------------------------------------------------
    def _del_programa(self, texto: str, dicho: str) -> Optional[int]:
        """«¿qué llevamos?», «guarda esto como programa agenda», «empieza de cero». None si no es nada de eso."""
        limpio = " ".join(texto.split()).strip(" ¿?¡!")
        llano_limpio = normalizar(limpio)
        m = _RE_GUARDAR_PROGRAMA.fullmatch(llano_limpio) or _RE_GUARDAR_ESTO.fullmatch(llano_limpio)
        grupo = ""
        if m:
            grupo = "nombre" if m.groupdict().get("nombre") else "archivo"
        # Si la persona ha llamado «programa», «resumen»... a algo suyo, esas palabras hablan de lo suyo.
        antes_del_nombre = llano_limpio[: m.start(grupo)] if m else llano_limpio
        if _PALABRAS_DEL_PROGRAMA.intersection(self._palabras_propias()).intersection(llano(antes_del_nombre).split()):
            return None
        if m:
            return self.guardar_programa(limpio[m.start(grupo):m.end(grupo)])
        if _RE_GUARDAR_SIN_NOMBRE.fullmatch(llano_limpio):
            if not self.hechas:
                self.escribir("Todavía no hay nada que guardar: primero dime qué hago.")
            else:
                self.escribir("¿Con qué nombre lo guardo? Dímelo así: " + self.c.cian("guarda esto como programa agenda"))
            return 1
        if dicho in _QUE_LLEVAMOS:
            return self.lo_que_llevamos()
        if dicho in _EMPEZAR_DE_CERO and "turtle" not in self.python.ns:
            return self.empezar_de_cero()  # (con la tortuga en marcha, «empieza de nuevo» es cosa suya)
        return None

    def _palabras_propias(self) -> Set[str]:
        """Las palabras de los nombres que la persona ha puesto a sus cosas."""
        palabras: Set[str] = set()
        for nombre in self._propias():
            palabras.update(normalizar(nombre).split("_"))
        return palabras

    def _apuntar_en_el_programa(self, texto: str, traduccion: Traduccion, eso: Any, ensenado_eso: bool) -> None:
        """Apunta una orden que ha salido bien tal como se escribiría en un programa.

        En un programa no existe «eso» (lo último que salió en la conversación):
        se escribe lo que valía. Si no se puede escribir, la orden se apunta
        igual y se cuenta, para avisar al guardar.
        """
        if not (self._eso_puesto and eso is not _NADA and _nombra(traduccion.codigo, "eso")):
            self.hechas.append(texto)
            return
        valor = _dicho_en_espanol(eso)
        if valor is None:
            self._hechas_a_medias += 1
            self.hechas.append(texto)
            return
        if not ensenado_eso and not any(comilla in texto for comilla in "\"'«»“”"):
            directa = _RE_ESO_SUELTO.sub(lambda _m: valor, texto)
            if self._dice_lo_mismo(directa, traduccion):
                self.hechas.append(directa)  # «guarda eso en total» → «guarda 8 en total»
                return
        lineas = ["eso vale %s" % valor, texto]
        if ensenado_eso:
            lineas.append("muestra eso")
        self.hechas.append("\n".join(lineas))

    def _dice_lo_mismo(self, frase: str, traduccion: Traduccion) -> bool:
        """True si la frase, con el valor en vez de «eso», se entiende igual de bien que la original."""
        try:
            otra = self.traducir(frase)
        except ErrorEspanol:
            return False
        if otra.pendiente or otra.clases != traduccion.clases or len(otra.desconocidas) > len(traduccion.desconocidas):
            return False
        try:
            ast.parse(otra.codigo)
        except SyntaxError:
            return False
        return not _nombra(otra.codigo, "eso")

    def lo_que_llevamos(self) -> int:
        """«¿qué llevamos?»: las órdenes que han salido bien, que son el programa que se va escribiendo."""
        if not self.hechas:
            self.escribir("Todavía no hemos hecho nada. Dime qué hago, por ejemplo: " + self.c.cian("edad vale 20"))
            return 0
        total = len(self.hechas)
        self.escribir(self.c.negrita("Esto es lo que llevamos (%s):" % _cuantas_ordenes(total)))
        ancho = len(str(total))
        for numero, orden in enumerate(self.hechas, 1):
            lineas = orden.splitlines() or [""]
            self.escribir("  %s. %s" % (str(numero).rjust(ancho), self.c.cian(lineas[0])))
            for linea in lineas[1:]:
                self.escribir("  %s  %s" % (" " * ancho, self.c.cian(linea)))
        self.nota("(Es un programa. Para guardarlo y poder repetirlo: guarda esto como programa agenda)")
        return 0

    def guardar_programa(self, nombre: str) -> int:
        """«guarda esto como programa agenda»: escribe lo que se lleva hecho en un archivo que se puede ejecutar."""
        if not self.hechas:
            self.escribir("Todavía no hay nada que guardar: primero dime qué hago.")
            return 1
        nombre = nombre.strip().strip("\"'«»“”").strip().rstrip(".").strip()
        ruta = re.sub(r"\s+", "_", nombre)
        if not ruta or not re.fullmatch(r"[\w\-./]+", ruta) or ".." in ruta.split("/") or ruta.startswith(("/", "-")):
            self.error("«%s» no me sirve como nombre de programa." % nombre)
            self.nota("Usa letras, números y guiones, por ejemplo: guarda esto como programa agenda")
            return 1
        if ruta.lower().endswith(".py"):
            return self._guardar_en_python(ruta)
        if not ruta.lower().endswith(".es"):
            ruta += ".es"
        if os.path.isdir(ruta):
            self.error("«%s» es una carpeta: dime otro nombre para el programa." % ruta)
            return 1
        if os.path.exists(ruta):
            try:
                respuesta = llano(self.leer("Ya existe «%s». ¿Lo sustituyo? [s/N] " % ruta))
            except (EOFError, KeyboardInterrupt):
                self.escribir("")
                respuesta = ""
            if respuesta not in _SI:
                self.escribir("Vale, no lo toco. Dime otro nombre si quieres guardarlo.")
                return 1
        lineas = [
            "# Programa guardado desde una conversación con el Transpilador.",
            "# Para volver a hacerlo todo: ejecuta %s" % ruta,
            "",
        ]
        lineas.extend(self.hechas)
        try:
            with open(ruta, "w", encoding="utf-8") as archivo:
                archivo.write("\n".join(lineas) + "\n")
        except OSError as error:
            self.error("No he podido guardar «%s»: %s." % (ruta, _motivo(error)))
            return 1
        self.escribir("Guardado en %s: %s." % (self.c.cian(ruta), _cuantas_ordenes(len(self.hechas))))
        self.nota("Para volver a hacerlo todo, cuando quieras: ejecuta %s" % ruta)
        if self._hechas_a_medias:
            self.nota(
                "(Ojo: %s «eso», lo último que había salido, y no era un dato que se pueda escribir. "
                "Revisa esas líneas antes de ejecutarlo.)"
                % ("una orden usaba" if self._hechas_a_medias == 1 else "%d órdenes usaban" % self._hechas_a_medias)
            )
        return 0

    def _guardar_en_python(self, ruta: str) -> int:
        """«guarda esto como programa agenda.py»: lo que llevamos, en un programa de Python que funciona solo."""
        from .mente.crear import programa_de_lineas
        from .mente.exportar import NoSePuedeExportar

        lineas = "\n".join(self.hechas).splitlines()
        try:
            traduccion = Traductor().traducir("\n".join(lineas))
            programa = programa_de_lineas(lineas, "el programa de una conversación con el Transpilador", traduccion=traduccion)
        except ErrorEspanol:
            self.error("No he podido pasarlo a Python: alguna orden ya no se entiende sola, fuera de la conversación.")
            self.nota("Guárdalo en español, que sí se puede repetir: guarda esto como programa %s" % ruta[:-3])
            return 1
        except NoSePuedeExportar as error:
            self.error("No lo puedo pasar a Python: %s." % error)
            self.nota("Guárdalo en español, que sí se puede repetir: guarda esto como programa %s" % ruta[:-3])
            return 1
        if os.path.isdir(ruta):
            self.error("«%s» es una carpeta: dime otro nombre para el programa." % ruta)
            return 1
        if os.path.exists(ruta):
            try:
                respuesta = llano(self.leer("Ya existe «%s». ¿Lo sustituyo? [s/N] " % ruta))
            except (EOFError, KeyboardInterrupt):
                self.escribir("")
                respuesta = ""
            if respuesta not in _SI:
                self.escribir("Vale, no lo toco. Dime otro nombre si quieres guardarlo.")
                return 1
        try:
            with open(ruta, "w", encoding="utf-8", newline="\n") as archivo:
                archivo.write(programa.codigo(ruta))
            with contextlib.suppress(OSError):
                os.chmod(ruta, os.stat(ruta).st_mode | 0o111)
        except OSError as error:
            self.error("No he podido guardar «%s»: %s." % (ruta, _motivo(error)))
            return 1
        self.escribir(
            "He creado %s: lo que llevamos (%s), en Python. Funciona solo, sin el transpilador."
            % (self.c.cian(ruta), _cuantas_ordenes(len(self.hechas)))
        )
        self._decir_como_se_usa(ruta)
        return 0

    # ------------------------------------------------------------------
    # Crear programas: «créame un programa que…», «hazme una calculadora»
    # ------------------------------------------------------------------
    def _pedido_de_programa(self, texto: str, relajado: bool = False) -> Any:
        """El pedido de un programa que hay en la frase (None si no pide ningún programa)."""
        from .mente.crear import entender_pedido

        palabras = normalizar(texto).strip(" ¿?¡!").split()
        if not palabras or (len(palabras) > 1 and palabras[1] in _ASIGNAN) or self._es_nombre_propio(palabras[0]):
            return None  # «programa vale 5»: es guardar algo con ese nombre
        return entender_pedido(texto, relajado=relajado)

    def crear_programa(self, pedido: Any) -> int:
        """Crea el programa que se pide (o pregunta lo que falta para saber cuál)."""
        from .mente.crear import Pregunta, programa_para

        if pedido.bloque:
            return self._crear_programa_escrito(pedido)
        resultado = programa_para(pedido)
        if isinstance(resultado, Pregunta):
            return self._preguntar_por_el_programa(pedido, resultado)
        return self._escribir_programa(resultado, pedido)

    def _escribir_programa(self, programa: Any, pedido: Any) -> int:
        from .mente.crear import escribir_programa

        try:
            creado = escribir_programa(programa, pedido)
        except OSError as error:
            self.error("No he podido crear el programa: %s." % _motivo(error))
            return 1
        if creado.carpeta_nueva:
            self.escribir("He creado la carpeta %s." % self.c.cian(os.path.dirname(creado.ruta)))
        self.escribir("He creado %s, %s." % (self.c.cian(creado.ruta), programa.descripcion.rstrip(".")))
        if programa.detalle:
            self.nota("(%s)" % programa.detalle)
        if creado.ocupado:
            self.nota("(Ya había un %s, y no lo he tocado: el nuevo se llama %s.)" % (creado.ocupado, creado.ruta))
        self._decir_como_se_usa(creado.ruta, programa.uso)
        self.ultimo_fallo = None
        return 0

    def _decir_como_se_usa(self, ruta: str, uso: str = "") -> None:
        """«Para usarlo: ejecuta hola.py», y se queda esperando un «pruébalo»."""
        self.escribir("Para usarlo: %s   (o en la terminal: python3 %s)" % (self.c.cian("ejecuta " + ruta), ruta))
        if uso:
            self.nota(uso)
        if self.conversa:
            self.nota("(Di «pruébalo» y lo pongo en marcha ahora.)")

        def probar(respuesta: str) -> Optional[int]:
            if llano(respuesta) in _PROBAR:
                llevaba = len(self.hechas)
                codigo = self.hacer("ejecuta %s" % ruta)
                del self.hechas[llevaba:]  # probarlo no es parte de lo que se está programando
                return codigo
            return None

        self._pendiente = probar

    def _preguntar_por_el_programa(self, pedido: Any, pregunta: Any) -> int:
        """Falta saber qué juego, o qué tiene que hacer el programa: se pregunta y se sigue con la respuesta."""
        from .mente.catalogo import buscar_plantilla, cifras, juegos_que_se_saben
        from .mente.crear import Pregunta, programa_para

        if pregunta.tipo == "no_entendido":
            self.error(pregunta.texto)
            self.escribir("Dímelo con pasos sencillos, por ejemplo: " + "   ·   ".join(self.c.cian(e) for e in pregunta.ejemplos))
            self.ultimo_fallo = (pedido.texto, [pregunta.texto])
        elif pregunta.tipo == "juego":
            self.escribir(pregunta.texto + " Sé hacer estos: " + ", ".join(pregunta.ejemplos) + ".")
        else:
            self.escribir(pregunta.texto + " Por ejemplo: " + "   ·   ".join(self.c.cian(e) for e in pregunta.ejemplos))

        def contestar(respuesta: str) -> Optional[int]:
            dicho = llano(respuesta)
            if not dicho or "?" in respuesta or "¿" in respuesta:
                return None  # (no «es_pregunta»: «que cuente del 1 al 10» es la respuesta, no una pregunta)
            if dicho in _NO or dicho in ("nada", "dejalo", "olvidalo", "ninguno", "ninguna"):
                self.escribir("Vale, no creo nada.")
                return 0
            otro = self._pedido_de_programa(respuesta) or self._pedido_de_programa(respuesta, relajado=True)
            if otro is not None:  # ha vuelto a pedirlo entero
                otro.archivo = otro.archivo or pedido.archivo
                otro.carpeta = otro.carpeta or pedido.carpeta
                return self.crear_programa(otro)
            if pregunta.tipo == "juego":
                if dicho in _CUALQUIERA:
                    respuesta = random.choice(juegos_que_se_saben()).nombres[0]
                elif buscar_plantilla(llano(cifras(respuesta)), con_pistas=True) is None:
                    if len(dicho.split()) > 4:
                        return None  # es otra cosa: se hace como siempre
                    self.escribir("Ese juego no lo sé hacer todavía. Sé hacer estos: " + ", ".join(pregunta.ejemplos) + ".")
                    self._pendiente = contestar
                    return 1
                nuevo = dataclasses.replace(pedido, resto=llano(cifras(respuesta)), descripcion="")
            else:
                descripcion = re.sub(r"^\s*(?:que|para que|para)\s+", "", respuesta.strip(), flags=re.IGNORECASE)
                nuevo = dataclasses.replace(
                    pedido, descripcion=descripcion.strip(" ."), resto=llano(cifras("que " + descripcion)),
                    texto=pedido.texto + " que " + descripcion,
                )
            resultado = programa_para(nuevo)
            if isinstance(resultado, Pregunta):
                return self._preguntar_por_el_programa(nuevo, resultado)
            return self._escribir_programa(resultado, nuevo)

        self._pendiente = contestar
        return 1 if pregunta.tipo == "no_entendido" else 0

    def _crear_programa_escrito(self, pedido: Any) -> int:
        """«crea el programa saludo.py:» y debajo sus líneas en español: se escribe en Python."""
        from .mente.crear import programa_de_lineas
        from .mente.exportar import NoSePuedeExportar

        lineas: List[str] = []
        while True:
            try:
                linea = self.leer(self.prompt_continuacion())
            except EOFError:
                break
            if not linea.strip():
                break
            fin = llano(linea)
            if fin == "fin del programa" or (fin == "fin" and not self.python.bloque_abierto("\n".join(lineas))):
                break
            lineas.append(linea.rstrip("\n"))
        lineas = textwrap.dedent("\n".join(lineas)).splitlines()
        if not lineas:
            self.escribir("No me has dicho ninguna línea, así que no creo nada.")
            self.nota("Escribe las órdenes debajo, una por línea, y una línea vacía para acabar.")
            return 1
        try:
            traduccion = Traductor().traducir("\n".join(lineas))
        except ErrorEspanol as error:
            for linea in error.lineas():
                self.error(linea)
            self.nota("No he creado el programa. Corrige esa línea y vuelve a pedírmelo.")
            return 1
        try:
            programa = programa_de_lineas(lineas, "un programa escrito en español", traduccion=traduccion)
        except NoSePuedeExportar as error:
            self.error("No lo puedo pasar a Python: %s." % error)
            return 1
        if traduccion.desconocidas:
            palabras = list(dict.fromkeys(traduccion.desconocidas))[:4]
            self.nota("(No conozco %s: lo he tomado como texto.)" % " ni ".join("«%s»" % p for p in palabras))
        return self._escribir_programa(programa, pedido)

    def empezar_de_cero(self) -> int:
        """«empieza de cero»: se borra lo guardado en esta conversación (no lo que se pidió recordar)."""
        guardado = len(self._propias())
        if not guardado and not self.hechas:
            self.escribir("Ya estamos en cero: todavía no has guardado nada.")
            return 0
        que = "borrar lo que hay guardado (%s) y empezar de cero" % (
            "una cosa" if guardado == 1 else "%d cosas" % guardado
        )
        if not guardado:
            que = "empezar de cero"
        try:
            respuesta = llano(self.leer("¿Seguro que quieres %s? No se puede deshacer. [s/N] " % que))
        except (EOFError, KeyboardInterrupt):
            self.escribir("")
            respuesta = ""
        if respuesta not in _SI:
            self.escribir("Vale, lo dejo todo como está.")
            return 1
        self.python = self.nueva_sesion()
        self.eso = _NADA
        self._eso_reciente = False
        self.tema = ""
        self.ultima_orden = ""
        self.ultimo_fallo = None
        self._deshacer.clear()
        self._copias.clear()
        self._pesadas.clear()
        self.hechas.clear()
        self._hechas_a_medias = 0
        self._pendiente = None
        self.escribir("Hecho: empezamos de cero.")
        memoria = self.charla.memoria
        if memoria.nombre or memoria.hechos:
            self.nota("(Lo que me pediste recordar sigue apuntado: eso solo se borra con «olvídalo todo».)")
        return 0

    # ------------------------------------------------------------------
    # Repetir, deshacer y «¿por qué?»
    # ------------------------------------------------------------------
    def repetir(self) -> int:
        """«otra vez»: vuelve a hacer la última orden que salió bien."""
        if not self.ultima_orden:
            self.escribir("Todavía no hay nada que repetir. Dime qué hago, por ejemplo: " + self.c.cian("tira un dado"))
            return 1
        if self.conversa:
            self.nota("(Repito: %s)" % _primera_linea(self.ultima_orden))
        return self.hacer(self.ultima_orden)

    def deshacer(self) -> int:
        """«deshaz»: lo guardado vuelve a estar como antes de la última orden que lo cambió."""
        if not self._deshacer:
            self.escribir("No hay nada que deshacer: todavía no has cambiado nada.")
            return 1
        orden, foto, fuera, llevaba, hasta = self._deshacer[-1]
        if foto is None:
            self.escribir("Lo último fue «%s», y eso no lo puedo deshacer:" % _primera_linea(orden))
            self.escribir("lo que se hace con archivos, carpetas o internet queda hecho.")
            return 1
        self._deshacer.pop()
        ns = self.python.ns
        for nombre in list(self._propias()):
            if nombre not in foto:
                del ns[nombre]
        memo: Dict[int, Any] = {}
        for nombre, valor in foto.items():
            if _se_copia(valor):
                try:
                    valor = copy.deepcopy(valor, memo)  # la foto se queda intacta, por si hay que volver a ella
                except Exception:  # noqa: BLE001
                    pass
            ns[nombre] = valor
        self.python.traductor.ns = ns
        self._copias.clear()
        despues = len(self.hechas) - hasta
        del self.hechas[llevaba:]  # el programa también vuelve a donde estaba
        self.ultimo_fallo = None
        self.escribir("Deshecho: «%s». Lo que tenías guardado vuelve a estar como antes." % _primera_linea(orden))
        if despues > 0:
            # Lo que se preguntó después se contestó con ese cambio puesto: ya no vale.
            self.nota("(Del programa que llevamos quito también lo que dijiste después de esa orden.)")
        if fuera:
            self.nota("(Lo que esa orden hiciera con archivos, carpetas o internet no se puede deshacer.)")
        return 0

    def por_que(self) -> int:
        """«¿por qué?»: explica el último fallo y dice qué se puede hacer."""
        if self.ultimo_fallo is None:
            if self.ultima_orden:
                self.escribir("No ha fallado nada: lo último («%s») salió bien." % _primera_linea(self.ultima_orden))
            else:
                self.escribir("No ha fallado nada: todavía no hemos hecho nada. Dime qué quieres que haga.")
            return 0
        texto, lineas = self.ultimo_fallo
        self.escribir("Dijiste: " + self.c.cian(_primera_linea(texto)))
        for linea in lineas:
            self.error(linea)
        mensaje = llano(" ".join(lineas))
        for clave, consejo in _CONSEJOS:
            if clave in mensaje:
                self.escribir(consejo)
                break
        else:
            self.escribir("Eso es todo lo que sé del fallo. Prueba a decirlo de otra manera, o pregúntame «cómo ...».")
        return 0

    def ejecutar_programa(self, texto: str) -> int:
        """Ejecuta un programa entero (varias líneas) en la sesión de la consola."""
        return 0 if self.python.ejecutar(texto) else 1

    # ------------------------------------------------------------------
    # Órdenes de la consola
    # ------------------------------------------------------------------
    @property
    def buscador(self) -> Buscador:
        if self._buscador is None:
            self._buscador = Buscador(self.diccionario.entradas)
        return self._buscador

    def como_se_dice(self, frase: str) -> int:
        """«cómo ordeno una lista»: contesta con frases en español (no ejecuta nada)."""
        entradas = self.buscador.buscar(frase, cuantas=5)
        if not entradas:
            self.escribir("No sé cómo se dice eso. Prueba con otras palabras, o escribe «ayuda» para ver los temas.")
            return 1
        self.escribir(self.c.negrita("Se puede decir así:"))
        self._listar(entradas)
        self.nota("(No he hecho nada: son ejemplos. Cambia los nombres por los tuyos.)")
        return 0

    def historial(self) -> int:
        rl = self._readline
        if rl is None:
            self.nota("(El historial solo está disponible en la consola interactiva.)")
            return 0
        total = rl.get_current_history_length()
        for i in range(max(1, total - 49), total + 1):
            linea = rl.get_history_item(i)
            if linea:
                self.escribir("%5d  %s" % (i, linea))
        return 0

    def variables(self) -> int:
        """Lo que hay guardado: cada nombre con lo que vale."""
        datos = {_nombre_visible(nombre): valor for nombre, valor in self._propias().items()}
        if not datos:
            self.escribir("Todavía no has guardado nada. Prueba: " + self.c.cian("edad vale 20"))
            return 0
        ancho = min(max(len(nombre) for nombre in datos), 24)
        for nombre, valor in datos.items():
            self.escribir("  %s  %s" % (self.c.cian(nombre.ljust(ancho)), self._texto_de(valor)))
        return 0

    # ------------------------------------------------------------------
    # Ayuda
    # ------------------------------------------------------------------
    def temas(self) -> Dict[str, List]:
        return temas(self.diccionario.entradas)

    def ayuda(self, tema: Optional[str] = None) -> None:
        if not tema or not tema.strip():
            self._ayuda_general()
            return
        clave = " ".join(normalizar(tema).split()).strip(" ¿?¡!.,")
        if clave in ("python", "programar", "programacion", "temas", "todo"):
            self._ayuda_general()
            return
        por_tema = self.temas()
        elegidos = [t for t in por_tema if clave == normalizar(t)]
        if not elegidos:
            elegidos = [t for t in por_tema if clave in normalizar(t).replace(",", " ").split()]
        if elegidos:
            for titulo in elegidos:
                self.escribir(self.c.negrita(titulo))
                self._listar(por_tema[titulo])
            return
        encontradas = self.buscador.por_palabra(clave) or self.buscador.buscar(clave, cuantas=12)
        if encontradas:
            self.escribir(self.c.negrita("Frases relacionadas con «%s»" % tema.strip()))
            self._listar(encontradas[:40])
            if len(encontradas) > 40:
                self.nota("  (y %d más: busca con otra palabra para afinar)" % (len(encontradas) - 40))
        else:
            self.escribir("No encuentro nada sobre «%s». Escribe «ayuda» para ver los temas." % tema.strip())

    def _ayuda_general(self) -> None:
        c = self.c
        e = self.escribir
        e(c.negrita("¿Cómo funciona?"))
        e("  · Escribe en español lo que quieres que haga el ordenador:  " + c.cian("muestra hola"))
        e("  · Frases cortas, como en un telegrama. Varias seguidas, separadas por comas:")
        e("      " + c.cian("a vale 2, b vale 3, muestra a por b"))
        e("  · Lo que guardas se recuerda:  " + c.cian("edad vale 20") + "  y luego  " + c.cian("muestra edad más 1"))
        e("  · Los bloques (si, repite, para cada, función...) pueden ir en una línea:")
        e("      " + c.cian("para cada n de 1 a 5 muestra n al cuadrado"))
        e("    o en varias: escribe lo de dentro y acaba con una línea vacía o con «fin».")
        e("  · Los programas largos se guardan en un archivo .es:  " + c.cian("ejecuta juego.es"))
        e("  · Pide un programa de Python y lo creo en la carpeta (sin ponerlo en marcha):")
        e("      " + c.cian("créame un programa que pida el nombre y salude") + "   ·   " + c.cian("hazme un juego"))
        e("")
        e(c.negrita("Se puede ir hablando:"))
        self._tabla(
            [
                ("¿cuánto es 12 por 12?", "las preguntas se contestan"),
                ("guarda eso en total", "«eso» es lo último que salió"),
                ("ordénala · súmale 3 · el doble", "sigo con lo último que nombraste, y te digo cómo lo entiendo"),
                ("otra vez", "repito lo último"),
                ("deshaz", "lo guardado vuelve a estar como antes del último cambio"),
                ("¿por qué?", "te explico el último fallo y qué se puede hacer"),
                ("recuerda que el wifi es abc123", "me lo apunto, también para otro día"),
                ("cuando diga buenos días, haz muestra la hora", "aprendo tu frase (y «apréndelo», la que no entendí)"),
                ("quiero ver mis puertos cercanos", "dilo con tus palabras: si así lo entiendo entero, lo hago"),
                ("¿qué recuerdas?", "lo que me has pedido recordar (se borra con: olvida lo del wifi)"),
                ("¿qué llevamos?", "las órdenes que han salido bien: el programa que llevas escrito"),
                ("guarda esto como programa agenda", "lo guardo en agenda.es, para volver a ejecutarlo cuando quieras"),
                ("empieza de cero", "borro lo guardado en esta conversación (antes pregunto)"),
            ]
        )
        e("  Si no te entiendo, te lo digo y te propongo otra manera. Soy una inteligencia artificial")
        e("  propia, hecha solo con código: no uso modelos de nadie y funciono sin internet.")
        e("")
        e(c.negrita("Órdenes de la consola:"))
        self._tabla(
            [
                ("ayuda listas", "las frases de un tema, o las que tienen una palabra (ayuda ordenar)"),
                ("cómo ordeno una lista", "te digo cómo se dice, sin hacerlo"),
                ("variables", "lo que tienes guardado"),
                ("tutorial", "aprende a programar paso a paso"),
                ("historial", "lo que has escrito antes"),
                ("salir", "cerrar el transpilador"),
            ]
        )
        e("")
        e(c.negrita("Temas (escribe «ayuda» y una palabra del tema, por ejemplo: ayuda texto):"))
        for titulo, entradas in self.temas().items():
            e("  %s (%d)" % (c.cian(titulo), len(entradas)))

    def _tabla(self, filas: List[Tuple[str, str]]) -> None:
        """Lo que se puede decir, a la izquierda, y lo que pasa, a la derecha."""
        ancho = max(len(frase) for frase, _ in filas)
        for frase, texto in filas:
            self.escribir("  %s  %s" % (self.c.cian(frase.ljust(ancho)), texto))

    def _listar(self, entradas: Iterable) -> None:
        """Las frases de ejemplo de cada entrada, con lo que hacen (nunca el código)."""
        for entrada in entradas:
            frases = [f for f, _ in entrada.ejemplos if "\n" not in f][:2]
            if frases:
                self.escribir("  " + "  ·  ".join(self.c.cian(f) for f in frases))
            else:  # un ejemplo de varias líneas: cada una en la suya
                for linea in entrada.ejemplos[0][0].splitlines():
                    self.escribir("  " + self.c.cian(linea))
            self.nota("      " + entrada.descripcion)

    # ------------------------------------------------------------------
    # Autocompletado e historial (readline)
    # ------------------------------------------------------------------
    def _palabras_para_completar(self) -> List[str]:
        if self._palabras_inicio is None:
            palabras = {
                "ayuda", "tutorial", "historial", "variables", "salir", "cómo", "repite", "deshaz", "recuerda",
                "olvida", "otra", "resumen", "empieza", "guarda", "qué", "cuánto", "por",
            }
            palabras.update(p for p in self.diccionario.claves_sentencia if p.isalpha() and len(p) > 1)
            self._palabras_inicio = sorted(palabras)
        return self._palabras_inicio

    def _completar_rutas(self, texto: str) -> List[str]:
        expandido = os.path.expanduser(texto)
        carpeta, inicio = os.path.split(expandido)
        try:
            nombres = sorted(os.listdir(carpeta or "."))
        except OSError:
            return []
        resultado = []
        prefijo_visible = texto[: len(texto) - len(inicio)]
        for nombre in nombres:
            if not nombre.startswith(inicio) or (nombre.startswith(".") and not inicio.startswith(".")):
                continue
            completo = prefijo_visible + nombre
            if os.path.isdir(os.path.join(carpeta or ".", nombre)):
                completo += "/"
            resultado.append(completo)
        return resultado

    def completar(self, texto: str, estado: int) -> Optional[str]:
        if estado == 0:
            rl = self._readline
            linea = rl.get_line_buffer() if rl else ""
            inicio = rl.get_begidx() if rl else 0
            propias = sorted(n for n in self.python.variables() if n.startswith(texto))
            if linea[:inicio].strip() == "":
                opciones = [p for p in self._palabras_para_completar() if p.startswith(texto.lower())]
                opciones += [n for n in propias if n not in opciones]
                opciones += self._completar_rutas(texto) if texto.startswith((".", "/", "~")) else []
            else:
                opciones = (propias if texto else []) + self._completar_rutas(texto)
            self._opciones = opciones
        return self._opciones[estado] if estado < len(self._opciones) else None

    def _archivo_historial(self) -> str:
        return os.path.join(os.path.expanduser("~"), ".transpilador_historial")

    def configurar_readline(self) -> None:
        try:
            import readline  # noqa: WPS433 - no existe en Windows
        except ImportError:
            return
        self._readline = readline
        try:
            readline.read_history_file(self._archivo_historial())
        except (OSError, IOError):
            pass
        readline.set_history_length(2000)
        readline.set_completer_delims(" \t\n")
        readline.set_completer(self.completar)
        if "libedit" in (readline.__doc__ or ""):
            readline.parse_and_bind("bind ^I rl_complete")
        else:
            readline.parse_and_bind("tab: complete")

    def guardar_historial(self) -> None:
        if self._readline is None:
            return
        try:
            self._readline.write_history_file(self._archivo_historial())
        except (OSError, IOError):
            pass

    # ------------------------------------------------------------------
    # Bucle principal
    # ------------------------------------------------------------------
    def bienvenida(self) -> None:
        c = self.c
        ancho = shutil.get_terminal_size((80, 24)).columns
        if ancho >= 48:
            self.escribir(c.pintar("╔══════════════════════════════════════════╗", "verde"))
            self.escribir(c.pintar("║  T R A N S P I L A D O R   v%-12s ║" % __version__, "verde", "negrita"))
            self.escribir(c.pintar("║  Programa en español                     ║", "verde"))
            self.escribir(c.pintar("╚══════════════════════════════════════════╝", "verde"))
        else:
            self.escribir(c.pintar("TRANSPILADOR v%s" % __version__, "verde", "negrita"))
        self.escribir("Escribe lo que quieres que haga, por ejemplo: " + c.cian("muestra hola"))
        self.escribir("O pregúntame algo: " + c.cian("¿cuánto es 12 por 12?"))
        self.nota("'ayuda' para ver ejemplos · 'tutorial' para aprender · 'salir' para terminar")

    def bucle(self, banner: bool = True) -> int:
        """Lee y ejecuta líneas hasta 'salir' o Ctrl+D."""
        inyectada = self._entrada is not input
        self.interactivo = inyectada or sys.stdin.isatty()
        if not self.interactivo:
            return self._programa_por_la_entrada()
        self.conversa = True  # se está hablando con ella: contesta siempre algo
        if not inyectada:
            self.configurar_readline()
        if banner:
            self.bienvenida()
        try:
            while True:
                try:
                    linea = self.leer(self.prompt())
                except EOFError:
                    self.escribir("")
                    break
                except KeyboardInterrupt:
                    self.escribir("")
                    continue
                try:
                    self.procesar(linea)
                except SalirConsola:
                    break
                except KeyboardInterrupt:
                    self.escribir("")
        finally:
            self.guardar_historial()
        nombre = self._charla.memoria.nombre if self._charla is not None else ""
        self.escribir(self.c.verde("¡Hasta luego, %s!" % nombre if nombre else "¡Hasta luego!"))
        return self.ultimo_codigo

    def _programa_por_la_entrada(self) -> int:
        """``transpilador < programa.es``: lo que llega por la entrada es un programa."""
        texto = sys.stdin.read()
        lineas = [linea for linea in texto.splitlines() if linea.strip()]
        if len(lineas) == 1:
            return self.ejecutar_una(lineas[0])
        self.ultimo_codigo = self.ejecutar_programa(texto)
        return self.ultimo_codigo

    def ejecutar_una(self, linea: str) -> int:
        """Procesa una sola línea (modo ``transpilador -c "frase"``)."""
        try:
            return self.procesar(linea)
        except SalirConsola:
            return self.ultimo_codigo

    def ejecutar_archivo(self, ruta: str, argumentos: Optional[List[str]] = None) -> int:
        """Ejecuta un programa escrito en español que está en un archivo."""
        self.ultimo_codigo = ejecutar_programa(
            ruta, escribir=self.error, argumentos=argumentos, salida=self._escribir_crudo, leer=self.leer
        )
        return self.ultimo_codigo
