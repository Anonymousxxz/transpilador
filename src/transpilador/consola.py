"""La consola interactiva: escribes en español y se ejecuta como un programa.

Todo lo que se escribe es programar en español (por dentro se convierte a
Python, el único lenguaje al que se traduce). Orden en el que se mira cada línea:

1. Pedir un programa de Python («créame un programa que...»): se crea el
   archivo, sin ponerlo en marcha.
2. Conversación: saludos, «¿quién eres?», «¿qué es un bucle?»... Lo contesta
   :mod:`transpilador.conversacion`, sin guardar nada.
3. Órdenes de la propia consola: ``ayuda``, ``tutorial``, ``historial``,
   ``variables``, ``empieza de cero``, ``salir``.
4. Preguntas «cómo ...»: se contesta con las frases en español que lo hacen,
   sin hacer nada.
5. Todo lo demás es una orden del programa: se traduce y se ejecuta.

Cada línea se entiende sola, sin acordarse de las anteriores: no sigue el hilo
(«eso», «ordénala», «repite», «deshaz», «¿por qué?» no tienen de qué hablar) ni
se queda esperando una respuesta. Solo queda lo que se crea a propósito: los
archivos, la carpeta en la que se está y las variables, funciones y clases.
Cuando no entiende, lo dice y propone otra manera. Todo con reglas escritas
aquí: sin internet ni servicios de nadie.

Nunca se enseña el código en que se convierte una frase: la consola solo lo
hace. Antes de borrar algo, pregunta.
"""

from __future__ import annotations

import ast
import copy
import os
import re
import shutil
import sys
import textwrap
import time
import types
from typing import Any, Callable, Dict, Iterable, List, Optional, TextIO, Tuple

from . import __version__
from .buscador import Buscador, temas
from .colores import Colores, soporta_color
from .conversacion import Conversacion, Respuesta, es_pregunta, llano
from .normalizar import normalizar
from .python_es import ErrorEspanol, SesionPython, Traduccion, Traductor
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

#: Lo que solo tiene sentido hablando de lo anterior («repite», «deshaz», «¿por qué?», «pruébalo»...). Cada
#: línea empieza de cero, así que se contesta eso.
_DE_ANTES = frozenset(
    " ".join(frase.split())
    for frase in """repite|repitelo|repite eso|repite lo ultimo|repite lo mismo|repite la ultima orden|repite la orden|
    repetir|otra vez|de nuevo|hazlo otra vez|hazlo de nuevo|lo mismo|lo mismo otra vez|otra vez lo mismo|una vez mas|
    vuelve a hacerlo|vuelve a hacer eso|repitelo otra vez|hazlo una vez mas|
    deshaz|deshacer|deshazlo|deshaz eso|deshaz lo ultimo|deshaz el ultimo cambio|deshaz la ultima orden|
    deshaz el cambio|anula eso|anulalo|anula lo ultimo|anula la ultima orden|marcha atras|
    da marcha atras|undo|ctrl z|control z|quita lo ultimo que he hecho|no queria eso|eso no era|
    me he equivocado deshazlo|deshaz lo que he hecho|deshaz lo anterior|
    por que|y eso por que|por que no|por que ha fallado|por que falla|por que fallo|que ha pasado|que paso|
    que ha fallado|que fallo|por que no funciona|por que no va|que he hecho mal|que hice mal|que esta mal|
    cual es el error|cual es el problema|explicame el error|explica el error|no entiendo el error|
    que significa ese error|que significa el error|que quiere decir el error|que quiere decir eso|
    por que da error|por que sale error|y eso|que error|que significa eso|como lo arreglo|como se arregla|
    como lo soluciono|
    que llevamos|que llevamos hecho|que llevamos hasta ahora|que hemos hecho|que he hecho|que llevo|que llevo hecho|
    que hemos hecho hasta ahora|repasa lo que hemos hecho|repasa lo que llevamos|repasemos|
    ensename lo que llevamos|muestrame lo que llevamos|muestra lo que llevamos|dime lo que llevamos|
    que ordenes he dado|que ordenes llevamos|que te he pedido|que te he dicho|ver lo que llevamos|lo que llevamos|
    guarda esto|guarda esto como programa|guardalo como programa|
    pruebalo|pruebalo ahora|pruebalo ya|ejecutalo|ponlo en marcha|aprendelo|aprende eso|apuntatelo|
    que recuerdas|que te acuerdas|de que te acuerdas|como me llamo|sabes como me llamo|te acuerdas de mi|
    olvidalo todo|olvida todo|olvidate de todo""".replace("\n", "").split("|")
)

#: Lo que nombra el resultado de una línea anterior: «guarda eso en total», «muestra el resultado anterior».
_RE_LO_DE_ANTES = re.compile(
    r"(?:^| )(?P<que>eso|esto|aquello|lo anterior|lo de antes|lo ultimo|el ultimo resultado|"
    r"el resultado(?: anterior| de antes)?)(?= |$)"
)

#: Una orden con un pronombre pegado: «muéstralo», «súmale», «dímelo».
_RE_PRONOMBRE_PEGADO = re.compile(r"(?P<verbo>[a-z]+?)(?:me|te|nos)?(?P<pron>los|las|les|lo|la|le)")

#: Empezar de cero: se borran las variables guardadas.
_EMPEZAR_DE_CERO = frozenset(
    """empieza de cero|empezar de cero|empecemos de cero|empezamos de cero|empieza de nuevo|empezar de nuevo|
    empecemos de nuevo|empieza desde el principio|empezar desde el principio|empieza otra vez desde el principio|
    reiniciate|reinicia la sesion|reiniciar la sesion|reinicia todo|reiniciar todo|borron y cuenta nueva|
    borra todo lo guardado|borra todo lo que hay guardado|borra todas las variables|borra todas mis variables|
    olvida todas las variables|olvida todo lo guardado|limpia la sesion|sesion nueva|nueva sesion|
    vacia la sesion|quiero empezar de cero|vamos a empezar de cero""".replace("\n", "").split("|")
)
_EMPEZAR_DE_CERO = frozenset(" ".join(f.split()) for f in _EMPEZAR_DE_CERO)


#: Lo que se contesta a una pregunta de sí o no de la consola.
_SI = frozenset(
    [
        "s", "si", "sip", "sep", "y", "yes", "vale", "ok", "okay", "claro", "venga", "dale", "adelante", "hazlo",
        "eso", "exacto", "correcto", "afirmativo", "si por favor", "claro que si", "por supuesto", "eso es",
        "asi es", "de acuerdo", "si eso", "eso mismo", "si hazlo", "si claro",
    ]
)


def _motivo(error: OSError) -> str:
    """Por qué no se ha podido escribir un archivo, dicho en español."""
    if isinstance(error, PermissionError):
        return "no tienes permiso para escribir ahí"
    if isinstance(error, FileNotFoundError):
        return "no existe esa carpeta"
    if isinstance(error, IsADirectoryError):
        return "eso es una carpeta"
    return "el ordenador no me ha dejado"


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

    Cada línea se entiende sola, sin acordarse de las anteriores: tú le
    pides algo y lo hace. Solo queda lo que se crea a propósito: los
    archivos, la carpeta en la que se está y las variables.

    Todo es inyectable para poder probarlo: ``entrada`` (función como
    ``input``) y ``salida`` (archivo de texto).
    """

    def __init__(
        self,
        entrada: Optional[Callable[[str], str]] = None,
        salida: Optional[TextIO] = None,
        color: Optional[bool] = None,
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
        #: True en el bucle interactivo: entonces dice también lo que ha hecho una orden que no enseña nada
        #: («Guardado: x vale 2.») y cómo ha entendido lo que se dijo con otras palabras.
        self.conversa = False
        self._charla = Conversacion(__version__)
        #: Mientras se ejecuta una orden, los errores se apartan aquí (para poder explicarlos después).
        self._apartados: Optional[List[str]] = None
        # Cada línea se entiende sola: no se apunta nada de lo dicho para la siguiente (ni «eso», ni de qué se
        # hablaba, ni preguntas que esperan respuesta). Lo único que queda es lo que se crea a propósito: los
        # archivos, la carpeta en la que se está y las variables («total vale 5»).
        # Copias de las variables, para saber qué ha cambiado una orden sin copiarlo todo cada vez:
        self._copias: Dict[str, Tuple[Any, Any]] = {}
        self._pesadas: Dict[str, int] = {}

    def nueva_sesion(self) -> SesionPython:
        """Una sesión vacía (sin variables) que escribe y pregunta por esta consola."""
        return SesionPython(escribir=self.error, leer=self.leer, salida=self._escribir_crudo)

    @property
    def charla(self) -> Conversacion:
        """Quien contesta a lo que no es una orden («hola», «¿qué es un bucle?»). No guarda nada."""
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
        if any(cosa.startswith(("borrar", "vaciar")) for cosa in cosas):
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
        """Interpreta una línea y devuelve el código de salida (0 = bien).

        Cada línea es un mensaje nuevo: se entiende sola, sin nada de las anteriores.
        """
        texto = linea.strip()
        if not texto:
            return 0
        self.python.olvidar_lo_nombrado()  # «ahí», «en ella»: solo dentro de la misma línea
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
        interno = self._orden_de_consola(texto)
        if interno is not None:
            return interno
        return self.hacer(texto)

    def _es_nombre_propio(self, palabra: str) -> bool:
        """True si la persona ha llamado así a una variable, función o clase."""
        return any(normalizar(nombre) == palabra for nombre in self.python.variables())

    def _orden_de_consola(self, texto: str) -> Optional[int]:
        """Lo que contesta la propia consola (saludos, ayuda, pedir un programa...). None si no es nada de eso."""
        n = " ".join(normalizar(texto).split()).strip(" ¿?¡!.,")
        if not n:
            return None
        palabras = n.split()
        primera = palabras[0]
        if self._es_nombre_propio(primera):
            return None  # «ayuda vale 5» y luego «ayuda»: es su variable
        pedido = self._pedido_de_programa(texto)
        if pedido is not None:
            return self.crear_programa(pedido)  # «créame un programa que…», «hazme un juego»
        respuesta = self.charla.contestar(texto, list(self.python.variables()))
        if respuesta is not None:
            return self._decir(respuesta)
        if len(palabras) > 1 and palabras[1] in _ASIGNAN:
            return None  # «ayuda vale 5»: se guarda algo con ese nombre
        if llano(texto) in _DE_ANTES:
            return self._sin_lo_de_antes()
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
        if llano(texto) in _EMPEZAR_DE_CERO and "turtle" not in self.python.ns:
            return self.empezar_de_cero()  # (con la tortuga en marcha, «empieza de nuevo» es cosa suya)
        if _RE_COMO_SE_ESCRIBE.fullmatch(n):
            return None  # «cómo se escribe 123»: lo contesta el programa
        m = _RE_COMO.fullmatch(n)
        if m:
            return self.como_se_dice(m.group("frase"))
        orden = texto.split()[0].lower()
        if orden in ORDENES_TERMINAL and orden not in self.diccionario.palabras:
            return self._orden_de_terminal(orden)
        return None

    def _sin_lo_de_antes(self, que: str = "") -> int:
        """«repite», «deshaz», «¿por qué?», «muéstralo»...: hablan de lo anterior, y cada línea empieza de cero."""
        self.escribir("Cada frase empieza de cero: no me acuerdo de lo anterior%s." % (", así que no sé qué es «%s»" % que if que else ""))
        self.escribir("Dime entero lo que quieres que haga, por ejemplo: " + self.c.cian("crea la carpeta fotos"))
        return 1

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
        pronombre = self._pronombre_pegado(texto)
        if pronombre:
            return self._sin_lo_de_antes(pronombre)  # «muéstralo», «súmale 3»: ¿el qué?
        try:
            traduccion = self.traducir(texto)
            if traduccion.pendiente:
                texto = self._leer_bloque(texto)
                traduccion = self.traducir(texto)
                if "\n" not in texto.strip():
                    traduccion = self._sin_nada_dentro(traduccion)  # «cuenta de 1 a 5» y nada más
            elif self._nombra_lo_de_antes(texto, traduccion):
                return self._sin_lo_de_antes(self._nombra_lo_de_antes(texto, traduccion))  # «guarda eso en total»
            elif traduccion.desconocidas:
                # «muestra mis archivos»: sin entenderla entera, se tomaría como un texto. Si dicha de otra
                # manera se entiende entera («muestra los archivos»), es eso.
                entendido = self._interpretar(texto)
                if entendido is not None:
                    return self._hacer_entendido(*entendido)
        except ErrorEspanol as error:
            pedido = self._pedido_de_programa(texto, relajado=True)
            if pedido is not None:
                return self.crear_programa(pedido)  # «créame una calculadora»: no es una orden, es pedir un programa
            entendido = self._interpretar(texto, sin_traduccion=True)  # «pon la fecha de hoy» → «muestra la fecha…»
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

    @staticmethod
    def _sin_nada_dentro(traduccion: Traduccion) -> Traduccion:
        """Un bloque dicho solo, sin nada dentro, hace lo que se espera de él.

        «cuenta de 1 a 5» dice los números; «abre notas.txt» lo abre con su
        programa (sin escritorio, enseña lo que tiene).
        """
        try:
            arbol = ast.parse(traduccion.codigo)
        except SyntaxError:
            return traduccion
        if len(arbol.body) != 1 or not all(isinstance(n, ast.Pass) for n in getattr(arbol.body[0], "body", [None])):
            return traduccion
        bloque = arbol.body[0]
        codigo = ""
        if isinstance(bloque, ast.For) and isinstance(bloque.target, ast.Name) and not bloque.orelse:
            codigo = traduccion.codigo.replace("    pass\n", "    print(%s)\n" % bloque.target.id, 1)
        elif isinstance(bloque, ast.With) and len(bloque.items) == 1:
            abre = bloque.items[0].context_expr
            if isinstance(abre, ast.Call) and isinstance(abre.func, ast.Name) and abre.func.id == "open" and len(abre.args) == 1:
                ruta = ast.get_source_segment(traduccion.codigo, abre.args[0])
                if ruta:
                    codigo = "_es.abrir(%s)\n" % ruta
        if not codigo:
            return traduccion
        nueva = copy.copy(traduccion)
        nueva.codigo = codigo
        nueva.pendiente = False
        return nueva

    def _nombra_lo_de_antes(self, texto: str, traduccion: Optional[Traduccion] = None) -> str:
        """«guarda eso en total», «¿eso es par?»: lo que nombra algo de una línea anterior ("" si nada).

        Solo cuenta si no es algo suyo (una variable que se llama «resultado») y si el diccionario no lo ha
        entendido como parte de la frase («repite esto 2 veces: muestra hola»): se tomaría como un texto, o
        como un nombre que no existe.
        """
        if "\n" in texto:
            return ""
        m = _RE_LO_DE_ANTES.search(llano(texto))
        if m is None:
            return ""
        que = m.group("que")
        palabra = que.split()[-1]
        if palabra in {normalizar(nombre) for nombre in self.python.variables()}:
            return ""
        if traduccion is None:
            return que
        if palabra in {normalizar(w) for w in traduccion.desconocidas}:
            return que
        try:
            arbol = ast.parse(traduccion.codigo)
        except SyntaxError:
            return ""
        if any(isinstance(nodo, ast.Name) and normalizar(nodo.id) == palabra for nodo in ast.walk(arbol)):
            return que
        return ""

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
        return self._decir_lo_que_falta(texto)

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
        """No se ha entendido: se dice, y se propone otra manera de decirlo (o lo que le falta)."""
        lineas = error.lineas()
        una_linea = bool(texto) and "\n" not in texto
        if una_linea and es_pregunta(texto):
            if self._es_del_mundo(texto):
                self._decir(self.charla.no_lo_se(texto))
            else:
                self.error("No he entendido la pregunta.")
                self.nota(
                    "Sé contestar cuentas y preguntas sobre lo que has guardado: ¿cuánto es 12 por 12?, ¿x es par?, "
                    "¿cuántos elementos tiene lista? Y te digo cómo se dice algo: cómo ordeno una lista"
                )
            return 1
        pronombre = self._pronombre_pegado(texto, aunque_se_conozca=True) if una_linea else ""
        if pronombre:
            return self._sin_lo_de_antes(pronombre)  # «guárdalo en total»: ¿el qué?
        que = self._nombra_lo_de_antes(texto) if una_linea else ""
        if que:
            return self._sin_lo_de_antes(que)  # «ordena eso»: ¿el qué?
        if getattr(error, "exacto", False):
            pass  # «crea 1.txt ahí» sin decir antes qué carpeta: el mensaje ya dice lo que falta
        elif una_linea and getattr(error, "texto_paso", ""):
            # «crea 1.txt, mustra hola»: se corrige el paso que falla y se propone la línea entera.
            if self._proponer_correccion(error, error.texto_paso, entera=texto):
                return 1
        elif una_linea and (self._proponer_correccion(error, texto) or self._decir_lo_que_falta(texto)):
            return 1
        for linea in lineas:
            self.error(linea)
        self.nota("Escribe «ayuda» para ver lo que sé hacer, o pregúntame: cómo ordeno una lista")
        return 1

    # ------------------------------------------------------------------
    # Entender lo que se dice con libertad
    # ------------------------------------------------------------------
    def _interpretar(self, texto: str, sin_traduccion: bool = False) -> Optional[Tuple[str, Traduccion]]:
        """«quiero ver mis puertos cercanos» → «muestra los puertos…», si dicho así se entiende entero.

        :param sin_traduccion: la frase tal cual no se ha podido traducir (no es que tenga
            palabras sueltas que se tomarían como texto).
        """
        from .mente.entender import interpretar
        from .mente.faltas import corregir

        conocidos = list(self.python.ns.keys())
        entendido = interpretar(texto, self.traducir, conocidos=conocidos)
        if entendido is not None:
            return entendido
        corregido = corregir(texto, conocidos)  # «muestrame los archibos», «que ora es»: escrito como suena
        if corregido == texto:
            return None
        entendido = interpretar(corregido, self.traducir, conocidos=conocidos, tal_cual=True)
        if entendido is not None or not sin_traduccion:
            return entendido
        # «escrive hola» → «escribe hola»: como si se hubiera escrito bien («hola» es el texto que se escribe),
        # siempre que lo corregido se entienda (no se quede como texto).
        try:
            traduccion = self.traducir(corregido)
        except ErrorEspanol:
            return None
        cambiadas = {normalizar(p) for p in corregido.split()} - {normalizar(p) for p in texto.split()}
        sueltas = {normalizar(str(d)) for d in traduccion.desconocidas}
        if traduccion.pendiente or not traduccion.codigo.strip() or cambiadas & sueltas:
            return None
        return corregido, traduccion

    def _pronombre_pegado(self, texto: str, aunque_se_conozca: bool = False) -> str:
        """«muéstralo» → «lo»: el pronombre pegado a una orden, que hablaría de algo dicho antes ("" si no lleva).

        Si la palabra está en el diccionario («guárdalo», de «pide un número y guárdalo»), solo cuenta con
        ``aunque_se_conozca`` (cuando la frase no se ha entendido).
        """
        palabras = texto.split()
        if not palabras or "\n" in texto:
            return ""
        primera = normalizar(palabras[0].strip("¿¡"))
        if (primera in self.diccionario.palabras and not aunque_se_conozca) or self._es_nombre_propio(primera):
            return ""  # una palabra que ya se entiende sola, o un nombre suyo
        m = _RE_PRONOMBRE_PEGADO.fullmatch(primera)
        if m is None or m.group("verbo") not in self.diccionario.claves_sentencia:
            return ""
        if m.group("pron") in ("le", "les") and re.search(r"\s(?:a|al)\s", " %s " % " ".join(palabras[1:])):
            return ""  # «cámbiale el nombre a notas.txt», «dale la vuelta a hola»: el «le» es lo que viene detrás
        return m.group("pron")

    def _proponer_correccion(self, error: ErrorEspanol, texto: str, entera: str = "") -> bool:
        """«mustra hola»: si con una palabra parecida se entiende, se dice cómo sería (no se hace sin que se diga).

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
        if entera:
            self.error("No entiendo «%s» (en el paso %d)." % (palabras[0], error.paso))
        else:
            self.error("No entiendo «%s»." % palabras[0])
        self.escribir("¿Querías decir «%s»?" % self.c.cian(encontrada[0]))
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

    def _decir_lo_que_falta(self, texto: str) -> bool:
        """«suma 3», «borra»: la orden se conoce pero está a medias. Se dice, con ejemplos de la frase entera."""
        palabras = texto.split()
        verbo = normalizar(palabras[0]).strip("¿¡") if palabras else ""
        if not self._es_una_orden(verbo) or len(palabras) > 6:
            return False
        self.error("Entiendo «%s», pero a la frase le falta algo." % palabras[0])
        ejemplos = self._ejemplos_de(verbo, texto.strip().rstrip(" .!"))
        if ejemplos:
            self.escribir("Por ejemplo: " + "   ·   ".join(self.c.cian(ejemplo) for ejemplo in ejemplos))
        self.nota("Escribe «ayuda %s» para ver todas las maneras de decirlo." % verbo)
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
    # Ejecutar
    # ------------------------------------------------------------------
    def _propias(self) -> Dict[str, Any]:
        """Lo que la persona tiene guardado (sin los módulos que trae una orden)."""
        return {
            nombre: valor for nombre, valor in self.python.variables().items() if not isinstance(valor, types.ModuleType)
        }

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

    def _correr(self, texto: str, traduccion: Traduccion) -> int:
        """Ejecuta una orden ya traducida y dice lo que ha pasado. Devuelve 0 si ha ido bien."""
        antes = self._foto() if self.conversa else {}
        escrito = self.escrito
        self._apartados = []
        try:
            bien = self.python.correr(traduccion)
        finally:
            fallos, self._apartados = self._apartados, None
        if not bien:
            if traduccion.desconocidas and "no existe todavía" not in " ".join(fallos):
                # Lo que no se conoce se toma como texto: si ha fallado, puede que sea por eso.
                palabras = list(dict.fromkeys(traduccion.desconocidas))[:4]
                fallos.append(
                    "(No conozco %s: lo he tomado como un texto. Si es un nombre tuyo, créalo antes: %s vale ...)"
                    % (" ni ".join("«%s»" % palabra for palabra in palabras), palabras[0])
                )
            for linea in fallos:
                self.error(linea)
            return 1
        if self.conversa and self.escrito == escrito:
            despues = self._propias()
            nuevos = [n for n in despues if n not in antes]
            borrados = [n for n in antes if n not in despues]
            cambiados = [n for n in despues if n in antes and not _iguales(antes[n], despues[n])]
            self.nota(self._hecho(antes, despues, nuevos, cambiados, borrados))
        return 0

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
    # Probar varias maneras de decir algo
    # ------------------------------------------------------------------
    def _la_mejor(self, candidatas: List[str]) -> Optional[Tuple[str, Traduccion]]:
        """De varias maneras de decir algo, la que mejor se entiende (None si ninguna se entiende)."""
        mejor: Optional[Tuple[str, Traduccion]] = None
        for frase in dict.fromkeys(candidatas):
            try:
                traduccion = self.traducir(frase)
            except ErrorEspanol:
                continue
            if traduccion.pendiente or not traduccion.codigo.strip():
                continue
            if mejor is None or traduccion.dudas < mejor[1].dudas:
                mejor = (frase, traduccion)
        return mejor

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
        """Crea el programa que se pide (o dice lo que falta para saber cuál)."""
        from .mente.crear import Pregunta, programa_para

        if pedido.bloque:
            return self._crear_programa_escrito(pedido)
        resultado = programa_para(pedido)
        if isinstance(resultado, Pregunta):
            return self._falta_algo_del_programa(resultado)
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
        return 0

    def _decir_como_se_usa(self, ruta: str, uso: str = "") -> None:
        """«Para usarlo: ejecuta hola.py». No se pone en marcha: solo se crea."""
        self.escribir("Para usarlo: %s   (o en la terminal: python3 %s)" % (self.c.cian("ejecuta " + ruta), ruta))
        if uso:
            self.nota(uso)

    def _falta_algo_del_programa(self, falta: Any) -> int:
        """No se sabe qué juego, o qué tiene que hacer el programa: se dice cómo pedirlo entero (no se crea nada)."""
        if falta.tipo == "no_entendido":
            self.error(falta.texto)
            self.escribir("Dímelo con pasos sencillos, por ejemplo: " + "   ·   ".join(self.c.cian(e) for e in falta.ejemplos))
        elif falta.tipo == "juego":
            self.escribir("%s Sé hacer estos: %s." % (falta.texto, ", ".join(falta.ejemplos)))
            self.escribir("Pídemelo entero, por ejemplo: " + self.c.cian("hazme el juego del ahorcado"))
        else:
            self.escribir(falta.texto + " Pídemelo entero, por ejemplo: " + "   ·   ".join(self.c.cian(e) for e in falta.ejemplos))
        return 1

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
        """«empieza de cero»: se borran las variables que se han guardado (antes se pregunta)."""
        guardado = len(self._propias())
        if not guardado:
            self.escribir("Ya estamos en cero: no hay nada guardado.")
            return 0
        que = "borrar lo que hay guardado (%s)" % ("una cosa" if guardado == 1 else "%d cosas" % guardado)
        try:
            respuesta = llano(self.leer("¿Seguro que quieres %s? No se puede deshacer. [s/N] " % que))
        except (EOFError, KeyboardInterrupt):
            self.escribir("")
            respuesta = ""
        if respuesta not in _SI:
            self.escribir("Vale, lo dejo todo como está.")
            return 1
        self.python = self.nueva_sesion()
        self._copias.clear()
        self._pesadas.clear()
        self.escribir("Hecho: empezamos de cero.")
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
        e(c.negrita("Cada frase empieza de cero:"))
        e("  No me acuerdo de lo anterior: tú me pides algo entero y yo lo hago. Solo queda lo que creas")
        e("  a propósito: los archivos, la carpeta en la que estás y lo que guardas con nombre.")
        self._tabla(
            [
                ("¿cuánto es 12 por 12?", "las preguntas se contestan"),
                ("crea la carpeta prueba, crea 1.txt en prueba", "con comas, una cosa detrás de otra"),
                ("quiero ver mis puertos cercanos", "dilo con tus palabras: si así lo entiendo entero, lo hago"),
                ("créame un programa que cuente del 1 al 10", "creo el archivo .py en la carpeta (sin ponerlo en marcha)"),
                ("total vale 5", "lo guardado con nombre se queda para las frases siguientes"),
                ("empieza de cero", "borro lo guardado con nombre (antes pregunto)"),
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
                "ayuda", "tutorial", "historial", "variables", "salir", "cómo", "empieza", "guarda", "qué",
                "cuánto", "créame", "hazme", "quiero",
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
        self.escribir(self.c.verde("¡Hasta luego!"))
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
