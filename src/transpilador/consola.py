"""La consola interactiva: escribes en español y se ejecuta como un programa.

Todo lo que se escribe es programar en español (por dentro se convierte a
Python, el único lenguaje al que se traduce). Orden en el que se mira cada línea:

1. Órdenes de la propia consola: ``ayuda``, ``tutorial``, ``historial``,
   ``variables``, ``salir``.
2. Preguntas «cómo ...»: se contesta con las frases en español que lo hacen,
   sin hacer nada.
3. Todo lo demás es una orden del programa: se traduce y se ejecuta. Las
   variables, funciones y clases se recuerdan de una línea a otra.

Nunca se enseña el código en que se convierte una frase: la consola solo lo
hace. Antes de borrar algo, pregunta.
"""

from __future__ import annotations

import os
import re
import shutil
import sys
import types
from typing import Any, Callable, Dict, Iterable, List, Optional, TextIO

from . import __version__
from .buscador import Buscador, temas
from .colores import Colores, soporta_color
from .normalizar import normalizar
from .python_es import ErrorEspanol, SesionPython, Traduccion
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
SALUDOS = {
    "hola", "buenas", "buenos dias", "buenas tardes", "buenas noches", "hey", "oye", "que tal",
    "gracias", "muchas gracias", "vale", "ok", "okay", "de acuerdo", "genial", "perfecto",
}

_RE_AYUDA = re.compile(
    r"(?:ayuda|help|ayudame|socorro|que puedo (?:hacer|decir|escribir|pedir)|que sabes hacer|que entiendes)"
    r"(?:\s+(?:con|sobre|de|del|para))?(?:\s+(?P<tema>.+))?"
)
_RE_COMO = re.compile(
    r"como(?:\s+(?:se hace para|hago para|hacer para|puedo|podria|se puede|se|hago|haria|hacer))?\s+(?P<frase>.+)"
)

#: «ayuda vale 5»: con una de estas detrás, la primera palabra es un nombre que se guarda.
_ASIGNAN = {"vale", "valen", "es", "son", "sera", "=", "guarda", "contiene", "tiene"}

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

    def nueva_sesion(self) -> SesionPython:
        """Una sesión vacía (sin variables) que escribe y pregunta por esta consola."""
        return SesionPython(escribir=self.error, leer=self.leer, salida=self._escribir_crudo)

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
        self.escribir(self.c.pintar(texto, "rojo"))

    def nota(self, texto: str) -> None:
        self.escribir(self.c.gris(texto))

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
        interno = self._orden_de_consola(texto)
        if interno is not None:
            return interno
        return self.hacer(texto)

    def _es_nombre_propio(self, palabra: str) -> bool:
        """True si la persona ha llamado así a una variable, función o clase."""
        return any(normalizar(nombre) == palabra for nombre in self.python.variables())

    def _orden_de_consola(self, texto: str) -> Optional[int]:
        """Órdenes de la propia consola. None si no es ninguna."""
        n = " ".join(normalizar(texto).split()).strip(" ¿?¡!.,")
        if not n:
            return None
        palabras = n.split()
        primera = palabras[0]
        if self._es_nombre_propio(primera) or (len(palabras) > 1 and palabras[1] in _ASIGNAN):
            return None  # «ayuda vale 5» y luego «ayuda»: es su variable
        if n in PALABRAS_SALIR:
            raise SalirConsola()
        if n in SALUDOS:
            self.escribir("¡Hola! Dime qué quieres que haga, por ejemplo: " + self.c.cian("muestra hola"))
            self.nota("Escribe «ayuda» para ver más ejemplos o «tutorial» para aprender paso a paso.")
            return 0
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
        m = _RE_COMO.fullmatch(n)
        if m:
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
        try:
            traduccion = self.traducir(texto)
            if traduccion.pendiente:
                texto = self._leer_bloque(texto)
                traduccion = self.traducir(texto)
        except ErrorEspanol as error:
            self.no_entendido(error)
            return 1
        if not traduccion.codigo.strip():
            return 0
        cosas = peligros(traduccion.codigo)
        if cosas and not self.confirmar(cosas, texto):
            return 1
        return 0 if self.python.correr(traduccion) else 1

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

    def no_entendido(self, error: ErrorEspanol) -> None:
        for linea in error.lineas():
            self.error(linea)
        self.nota("Escribe «ayuda» para ver lo que sé hacer, o pregúntame: cómo ordeno una lista")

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
        datos = {
            nombre: valor
            for nombre, valor in self.python.variables().items()
            if not isinstance(valor, types.ModuleType)
        }
        if not datos:
            self.escribir("Todavía no has guardado nada. Prueba: " + self.c.cian("edad vale 20"))
            return 0
        ayudas = self.python.ns.get("_es")
        ancho = min(max(len(nombre) for nombre in datos), 24)
        for nombre, valor in datos.items():
            if isinstance(valor, type):
                texto = "(una clase)"
            elif callable(valor):
                texto = "(una función)"
            else:
                try:
                    texto = ayudas.texto(valor) if ayudas is not None else str(valor)
                except Exception:  # noqa: BLE001 - un objeto raro no debe romper la lista
                    texto = "(un objeto)"
                texto = " ".join(texto.split())
                if len(texto) > 70:
                    texto = texto[:67] + "..."
            self.escribir("  %s  %s" % (self.c.cian(nombre.ljust(ancho)), texto))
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
        e("")
        e(c.negrita("Órdenes de la consola:"))
        filas = [
            ("ayuda listas", "las frases de un tema, o las que tienen una palabra (ayuda ordenar)"),
            ("cómo ordeno una lista", "te digo cómo se dice, sin hacerlo"),
            ("variables", "lo que tienes guardado"),
            ("tutorial", "aprende a programar paso a paso"),
            ("historial", "lo que has escrito antes"),
            ("salir", "cerrar el transpilador"),
        ]
        for orden, texto in filas:
            e("  %s %s" % (c.cian(orden.ljust(24)), texto))
        e("")
        e(c.negrita("Temas (escribe «ayuda» y una palabra del tema, por ejemplo: ayuda texto):"))
        for titulo, entradas in self.temas().items():
            e("  %s (%d)" % (c.cian(titulo), len(entradas)))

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
            palabras = {"ayuda", "tutorial", "historial", "variables", "salir", "cómo"}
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
        self.nota("'ayuda' para ver ejemplos · 'tutorial' para aprender · 'salir' para terminar")

    def bucle(self, banner: bool = True) -> int:
        """Lee y ejecuta líneas hasta 'salir' o Ctrl+D."""
        inyectada = self._entrada is not input
        self.interactivo = inyectada or sys.stdin.isatty()
        if not self.interactivo:
            return self._programa_por_la_entrada()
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
