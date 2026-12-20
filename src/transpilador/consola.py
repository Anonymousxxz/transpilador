"""La consola interactiva: lee lo que escribes en español y lo hace.

Orden en el que se interpreta cada línea:

1. ``python_...``: Python en español telegráfico (``python_muestra hola``).
   ``python_`` a secas entra en el modo Python.
2. Órdenes del propio transpilador: ``ayuda``, ``tutorial``, ``historial``,
   ``salir``.
3. Preguntas «cómo ...»: se contesta con la frase en español que lo hace.
4. Frases en español (las reglas de :mod:`transpilador.reglas`).
5. Comandos de bash de toda la vida (``ls -la``, ``nano notas.txt``...).
6. Si nada encaja: «no te he entendido», con frases parecidas.

Nunca se enseña el comando ni el código en que se convierte una frase:
la consola solo lo hace.
"""

from __future__ import annotations

import difflib
import os
import re
import shlex
import shutil
import sys
from typing import Callable, Iterable, List, Optional, TextIO, Tuple

from . import __version__, motor
from .colores import Colores, soporta_color
from .contexto import Contexto
from .ejecutor import Ejecutor, riesgo_catastrofico
from .historia import Paso, partir
from .motor import Coincidencia, ErrorTraduccion, Regla
from .normalizar import normalizar, preparar
from .python_es import SesionPython, ejecutar_archivo as ejecutar_programa_es
from .python_es.diccionario import cargar as cargar_diccionario_python
from .reglas import categorias, todas_las_reglas

__all__ = ["Consola", "SalirConsola", "parece_bash"]


class SalirConsola(Exception):
    """Se lanza para cerrar la consola."""


PREFIJOS_PYTHON = ("python_", "py_")
#: Bash sin traducir (por si una frase en español tapa un comando de verdad).
PREFIJOS_BASH = ("bash_",)

PALABRAS_SALIR = {
    "salir", "exit", "quit", "logout", "adios", "chao", "chau", "hasta luego",
    "terminar", "cerrar transpilador", "salir del transpilador",
}
PALABRAS_TUTORIAL = {"tutorial", "empezar tutorial", "iniciar tutorial", "aprender", "curso", "lecciones"}
PALABRAS_HISTORIAL = {"historial", "history", "ver historial", "ver el historial", "muestra el historial"}

_RE_AYUDA = re.compile(
    r"(?:ayuda|help|ayudame|\?|que puedo (?:hacer|decir|escribir)|que sabes hacer|comandos)(?:\s+(?P<tema>.+))?"
)
_RE_COMO = re.compile(
    r"(?:como (?:se hace para|hago para|puedo|podria|se puede|se|hago|haria)|como)\s+(?P<frase>.+)"
)

#: En las preguntas se habla de cosas en general («cómo me muevo a otra
#: carpeta»); para encontrar la regla se cambian por nombres de ejemplo.
_GENERICOS = [
    (re.compile(r"\b(?:un|el|mi) (?:zip|comprimido|archivo comprimido)\b", re.I), "fotos.zip"),
    (re.compile(r"\b(?:un|el|mi) script\b", re.I), "script.sh"),
    (re.compile(r"\b(?:un|una|el|la|mi|algun|alguna|algún|otro|otra|cualquier) (?:archivo|fichero|documento)\b", re.I), "notas.txt"),
    (re.compile(r"\b(?:una|la|mi|alguna|otra|cualquier) carpeta\b", re.I), "la carpeta fotos"),
    (re.compile(r"\b(?:un|el|algun|algún|otro|cualquier) (?:programa|paquete)\b", re.I), "el programa git"),
]


def quitar_parentesis(texto: str) -> str:
    """«python_(muestra hola)»: quita los paréntesis que rodean toda la orden.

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


def _con_ejemplos(frase: str) -> str:
    """«me muevo a otra carpeta» → «me muevo a la carpeta fotos»."""
    for patron, ejemplo in _GENERICOS:
        frase = patron.sub(ejemplo, frase)
    return frase

BUILTINS_BASH = frozenset(
    """alias bg bind break builtin caller cd command compgen complete continue declare
    dirs disown echo enable eval exec exit export false fc fg getopts hash help history
    jobs kill let local logout mapfile popd printf pushd pwd read readarray readonly
    return set shift shopt source suspend test times trap true type typeset ulimit
    umask unalias unset wait . [ [[ if for while until case function select time { ( !""".split()
)

# Comandos frecuentes, para sugerir cuando hay una errata ("lss" → "ls").
COMANDOS_COMUNES = """ls cd pwd mkdir rmdir rm cp mv touch cat less more head tail nano vim vi
grep find echo printf chmod chown sudo apt pip pip3 python python3 git ssh scp curl wget ping
tar zip unzip ps top htop kill pkill df du free uname whoami date clear history man which
diff sort uniq wc sed awk ln file stat tree node npm bash sh exit""".split()


def parece_bash(texto: str) -> bool:
    """True si ``texto`` parece un comando de bash (y no una frase en español)."""
    texto = texto.strip()
    if not texto:
        return False
    if texto[0] in "({[!$`.~/\"'":
        return True
    try:
        partes = shlex.split(texto)
    except ValueError:
        partes = texto.split()
    if not partes:
        return False
    primero = partes[0]
    if primero in BUILTINS_BASH:
        return True
    if "/" in primero:
        return True
    if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", primero):
        return True
    return shutil.which(primero) is not None


class Consola:
    """El bucle interactivo del transpilador.

    Todo es inyectable para poder probarlo: ``entrada`` (función como
    ``input``), ``salida`` (archivo de texto) y ``ejecutor``.
    """

    def __init__(
        self,
        ctx: Optional[Contexto] = None,
        entrada: Optional[Callable[[str], str]] = None,
        salida: Optional[TextIO] = None,
        color: Optional[bool] = None,
        ejecutor: Optional[Ejecutor] = None,
    ) -> None:
        self.ctx = ctx or Contexto.detectar()
        self._entrada = entrada or input
        self._salida = salida or sys.stdout
        self.c = Colores(soporta_color(self._salida) if color is None else color)
        self.ejecutor = ejecutor or Ejecutor(self.ctx, escribir=self.escribir)
        self.python = SesionPython(self.ctx, escribir=self.error, leer=self.leer, salida=self._escribir_crudo)
        self.reglas: List[Regla] = todas_las_reglas()
        self.modo = "bash"
        self.interactivo = False
        self.ultimo_codigo = 0
        self._readline = None
        self._opciones: List[str] = []
        self._palabras_inicio: Optional[List[str]] = None

    # ------------------------------------------------------------------
    # Entrada y salida
    # ------------------------------------------------------------------
    def escribir(self, texto: str = "") -> None:
        print(texto, file=self._salida, flush=True)

    def _escribir_crudo(self, texto: str) -> None:
        """Lo que enseña un programa de Python (ya trae sus saltos de línea)."""
        self._salida.write(texto)
        self._salida.flush()

    def leer(self, prompt: str = "") -> str:
        """Lee una línea (lanza EOFError con Ctrl+D)."""
        return self._entrada(prompt)

    def error(self, texto: str) -> None:
        self.escribir(self.c.pintar(texto, "rojo"))

    def nota(self, texto: str) -> None:
        self.escribir(self.c.gris(texto))

    def confirmar(self, aviso: str, orden: str, fuerte: bool = False) -> bool:
        """Pregunta antes de hacer algo peligroso. Por defecto, NO.

        ``orden`` es lo que escribió la persona (nunca el comando traducido).
        """
        color = "rojo" if fuerte else "amarillo"
        self.escribir(self.c.pintar("⚠  %s" % aviso, color, "negrita"))
        self.escribir("   Has pedido: %s" % self.c.pintar(orden, "cian"))
        pregunta = "   Escribe 'si' para continuar: " if fuerte else "   ¿Continuar? [s/N] "
        try:
            respuesta = normalizar(self.leer(pregunta).strip())
        except (EOFError, KeyboardInterrupt):
            self.escribir("")
            respuesta = ""
        aceptado = respuesta == "si" if fuerte else respuesta in ("s", "si", "y", "yes")
        if not aceptado:
            self.nota("   Cancelado. No se ha hecho nada.")
        return aceptado

    # ------------------------------------------------------------------
    # Prompt
    # ------------------------------------------------------------------
    def _ruta_corta(self) -> str:
        cwd, home = self.ctx.cwd, self.ctx.home
        if home and home != "/" and (cwd == home or cwd.startswith(home.rstrip("/") + "/")):
            return "~" + cwd[len(home.rstrip("/")):]
        return cwd

    def prompt(self) -> str:
        c = self.c
        if self.modo == "python":
            return c.prompt("(python) ", "amarillo") + ">>> "
        simbolo = "#" if self.ctx.es_root else "$"
        entorno_virtual = os.environ.get("VIRTUAL_ENV")
        venv = "(%s) " % os.path.basename(entorno_virtual) if entorno_virtual else ""
        return (
            venv
            + c.prompt("(es) ", "magenta")
            + c.prompt("%s@%s" % (self.ctx.usuario, self.ctx.equipo), "negrita", "verde")
            + ":"
            + c.prompt(self._ruta_corta(), "negrita", "azul")
            + simbolo
            + " "
        )

    def prompt_continuacion(self) -> str:
        return self.c.prompt("(python) ", "amarillo") + "... "

    # ------------------------------------------------------------------
    # Procesar una línea
    # ------------------------------------------------------------------
    def procesar(self, linea: str) -> int:
        """Interpreta una línea y devuelve el código de salida (0 = bien)."""
        texto = linea.strip()
        if not texto:
            return 0
        if self.modo == "python":
            codigo = self._procesar_modo_python(texto)
        else:
            codigo = self._procesar_modo_bash(texto)
        self.ultimo_codigo = codigo
        return codigo

    def _procesar_modo_bash(self, texto: str) -> int:
        minus = texto.lower()
        for prefijo in PREFIJOS_PYTHON:
            if minus.startswith(prefijo):
                resto = quitar_parentesis(texto[len(prefijo):])
                if not resto:
                    return self.entrar_modo_python()
                return self.python_linea(resto)
        for prefijo in PREFIJOS_BASH:
            if minus.startswith(prefijo):
                resto = texto[len(prefijo):].strip()
                if not resto:
                    self.nota("Ya estás en la terminal normal.")
                    return 0
                return self.bash_crudo(resto)
        interno = self._comando_interno(texto)
        if interno is not None:
            return interno
        return self._espanol_o_bash(texto)

    def _comando_interno(self, texto: str) -> Optional[int]:
        """Comandos propios del transpilador. None si no es ninguno."""
        preparado = preparar(texto)
        n = " ".join(preparado.normalizado.split())
        original = preparado.original
        if not preparado and texto.strip():
            # Solo cortesía: "hola", "gracias"...
            self.escribir("¡Hola! Dime qué quieres hacer, o escribe 'ayuda' para ver ejemplos.")
            return 0
        if n in PALABRAS_SALIR:
            raise SalirConsola()
        m = _RE_AYUDA.fullmatch(n)
        if m:
            self.ayuda(original[m.start("tema"):] if m.group("tema") else None)
            return 0
        if n in PALABRAS_TUTORIAL:
            from .tutorial import ejecutar_tutorial

            return ejecutar_tutorial(self)
        if n in PALABRAS_HISTORIAL:
            return self.historial()
        return None

    def traducir(self, texto: str) -> Optional[Coincidencia]:
        """Traduce una frase con las reglas de bash (puede lanzar ErrorTraduccion)."""
        return motor.traducir(texto, self.reglas, self.ctx)

    def _espanol_o_bash(self, texto: str) -> int:
        # «crea la carpeta web, entra en ella y crea index.html»: varios pasos.
        pasos = partir(texto, self.reglas)
        if pasos is not None:
            return self.contar_historia(pasos)
        try:
            coincidencia = self.traducir(texto)
        except ErrorTraduccion as error:
            self.error(str(error))
            return 1
        if coincidencia is not None:
            return self.ejecutar_traduccion(coincidencia, texto)

        # «cómo borro una carpeta» → la frase en español que lo hace
        preparado = preparar(texto)
        m = _RE_COMO.fullmatch(" ".join(preparado.normalizado.split()))
        if m and not parece_bash(texto):
            return self.como_se_dice(preparado.original[m.start("frase"):])

        if parece_bash(texto):
            return self.bash_crudo(texto)
        self.no_entendido(texto)
        return 127

    def contar_historia(self, pasos: List[Paso]) -> int:
        """Hace los pasos de una historia, uno detrás de otro.

        Cada paso se traduce justo antes de hacerlo (el anterior puede haber
        cambiado de carpeta). Si uno falla, o la persona dice que no a una
        pregunta, se para ahí y dice qué se ha quedado sin hacer.
        """
        for numero, paso in enumerate(pasos, 1):
            try:
                coincidencia = self.traducir(paso.frase)
            except ErrorTraduccion as error:
                self.error(str(error))
                self._parada(pasos, numero)
                return 1
            if coincidencia is None:
                self.no_entendido(paso.original)
                self._parada(pasos, numero)
                return 127
            codigo = self.ejecutar_traduccion(coincidencia, paso.frase)
            if codigo != 0:
                self._parada(pasos, numero)
                return codigo
        return 0

    def _parada(self, pasos: List[Paso], numero: int) -> None:
        aviso = "Me he parado en el paso %d de %d («%s»)." % (numero, len(pasos), pasos[numero - 1].original)
        pendientes = pasos[numero:]
        if pendientes:
            aviso += " No he hecho: %s." % ", ".join("«%s»" % p.original for p in pendientes)
        self.nota(aviso)

    def ejecutar_traduccion(self, coincidencia: Coincidencia, texto: str = "") -> int:
        """Hace lo que dice la frase (preguntando antes si es peligroso)."""
        orden = texto.strip() or coincidencia.texto
        catastrofe = riesgo_catastrofico(coincidencia.comando)
        if catastrofe:
            if not self.confirmar("¡CUIDADO! Esto puede %s." % catastrofe, orden, fuerte=True):
                return 1
        elif coincidencia.peligroso:
            aviso = coincidencia.aviso or "Esto puede borrar o sobrescribir cosas."
            if not self.confirmar(aviso, orden):
                return 1
        return self.ejecutor.ejecutar(coincidencia.comando, desde_espanol=True)

    def bash_crudo(self, comando: str) -> int:
        """Ejecuta bash tal cual (con la red de seguridad para lo catastrófico)."""
        primero = comando.split()[0] if comando.split() else ""
        if primero == "history":
            return self.historial()
        if primero in ("exit", "logout") and len(comando.split()) <= 2:
            raise SalirConsola()
        catastrofe = riesgo_catastrofico(comando)
        if catastrofe and not self.confirmar("¡CUIDADO! Esto puede %s." % catastrofe, comando, fuerte=True):
            return 1
        return self.ejecutor.ejecutar(comando, desde_espanol=False)

    # ------------------------------------------------------------------
    # Python
    # ------------------------------------------------------------------
    def entrar_modo_python(self) -> int:
        self.modo = "python"
        self.escribir(self.c.amarillo("Modo Python. Escribe en español: muestra hola · x vale 5 · repite 3 veces"))
        self.nota("Los bloques (si, repite, función...) acaban con una línea vacía o con «fin». 'salir' para volver.")
        return 0

    def _procesar_modo_python(self, texto: str) -> int:
        n = " ".join(normalizar(texto).split())
        if n in ("salir", "exit", "exit()", "quit", "quit()", "bash_", "bash", "volver", "salir de python"):
            self.modo = "bash"
            self.nota("Has vuelto a la terminal normal.")
            return 0
        if n in ("ayuda", "help", "ayuda python"):
            self.ayuda("python")
            return 0
        if texto.lower().startswith(PREFIJOS_BASH):
            resto = texto[len("bash_"):].strip()
            return self.bash_crudo(resto) if resto else 0
        if texto.lower().startswith(PREFIJOS_PYTHON):
            texto = quitar_parentesis(texto.split("_", 1)[1])
            if not texto:
                return 0
        return self.python_linea(texto)

    def python_linea(self, texto: str) -> int:
        """Entiende y ejecuta una línea de Python en español (o un bloque)."""
        if self.python.necesita_mas(texto):
            texto = self._leer_bloque(texto)
        return 0 if self.python.ejecutar(texto) else 1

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

    # ------------------------------------------------------------------
    # Comandos del transpilador
    # ------------------------------------------------------------------
    def como_se_dice(self, frase: str) -> int:
        """«cómo borro una carpeta»: contesta con frases en español (no ejecuta nada)."""
        frase = frase.strip()
        regla: Optional[Regla] = None
        try:
            coincidencia = self.traducir(frase)
        except ErrorTraduccion:
            coincidencia = None
        if coincidencia is not None and coincidencia.regla.en_ayuda:
            regla = coincidencia.regla
        else:
            coincidencia = None
            # «cómo crear una carpeta»: la regla encaja aunque falte el nombre
            # (por eso no se puede hacer); se contesta con sus frases igual.
            for intento in dict.fromkeys([_con_ejemplos(frase), frase]):
                encontrado = motor.buscar(intento, self.reglas)
                if encontrado is not None and encontrado[0].en_ayuda:
                    regla = encontrado[0]
                    break
        if regla is None:
            # «cómo ls»: la frase en español que hace lo mismo que ese comando.
            palabras = frase.lower().split()
            if palabras and palabras[0] in COMANDOS_COMUNES:
                encontrado_comando = self._ejemplo_para_comando(palabras[0])
                regla = encontrado_comando[0] if encontrado_comando else None
                coincidencia = None
        if regla is None:
            # Nada encaja: mejor proponer frases parecidas («¿Quisiste decir...?»)
            # que contestar con seguridad algo que no tiene que ver.
            self.no_entendido(frase)
            return 127
        self.escribir(regla.descripcion + ". Dilo así:")
        for ejemplo, _ in regla.ejemplos[:3]:
            self.escribir("   " + self.c.cian(ejemplo))
        if coincidencia is not None:
            self.nota("(No he hecho nada. Escríbelo sin «cómo» para hacerlo.)")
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

    def no_entendido(self, texto: str) -> None:
        self.error("No te he entendido: «%s»" % texto.strip())
        sugerencias = motor.sugerir(texto, self.reglas)
        primero = texto.split()[0] if texto.split() else ""
        errata = difflib.get_close_matches(primero, COMANDOS_COMUNES, n=3, cutoff=0.75) if primero else []
        errata.sort(key=COMANDOS_COMUNES.index)  # entre los parecidos, el más usado («lss» → ls)
        if errata and errata[0] != primero:
            # «lss» → la frase en español que hace lo mismo («ver archivos»), nunca el comando
            frase = self._frase_para_comando(errata[0])
            if frase:
                sugerencias = [frase] + [s for s in sugerencias if s != frase]
        if sugerencias:
            self.escribir("¿Quisiste decir...?")
            for s in sugerencias[:4]:
                self.escribir("   " + self.c.cian(s))
        self.nota("Escribe «ayuda» para ver lo que sé hacer, o «ayuda» y una palabra para buscar (por ejemplo: ayuda borrar).")

    # ------------------------------------------------------------------
    # Ayuda
    # ------------------------------------------------------------------
    @property
    def reglas_ayuda(self) -> List[Regla]:
        """Las reglas que salen en la ayuda (todas menos las de bash tal cual)."""
        return [r for r in self.reglas if r.en_ayuda]

    def _frase_para_comando(self, comando: str) -> Optional[str]:
        """La primera frase de ejemplo cuyo comando empieza por ``comando``."""
        encontrado = self._ejemplo_para_comando(comando)
        return encontrado[1] if encontrado else None

    def _ejemplo_para_comando(self, comando: str) -> Optional[Tuple[Regla, str]]:
        """La regla (y su frase de ejemplo) que hace lo mismo que ``comando``."""
        for regla in self.reglas_ayuda:
            for frase, esperado in regla.ejemplos:
                if esperado and (esperado == comando or esperado.startswith(comando + " ")):
                    return regla, frase
        return None

    def ayuda(self, tema: Optional[str] = None) -> None:
        if not tema:
            self._ayuda_general()
            return
        clave = normalizar(tema.strip())
        palabras = clave.split()
        if palabras and palabras[0] in ("python", "python_", "py"):
            self._ayuda_python(" ".join(palabras[1:]))
            return
        for categoria, titulo, descripcion in categorias():
            if clave in (categoria, normalizar(titulo)) or clave in normalizar(titulo).split():
                reglas = [r for r in self.reglas_ayuda if r.categoria == categoria]
                self._listar_reglas("%s — %s" % (titulo, descripcion), reglas)
                return
        # Buscar la palabra en descripciones y ejemplos
        encontradas = [
            r
            for r in self.reglas_ayuda
            if clave in normalizar(r.descripcion) or any(clave in normalizar(f) for f, _ in r.ejemplos)
        ]
        if encontradas:
            self._listar_reglas("Frases relacionadas con «%s»" % tema.strip(), encontradas)
        else:
            self.escribir("No encuentro nada sobre «%s». Escribe 'ayuda' para ver los temas." % tema.strip())

    def _ayuda_general(self) -> None:
        c = self.c
        e = self.escribir
        e(c.negrita("¿Cómo funciona?"))
        e("  · Escribe en español lo que quieres hacer:   " + c.cian("ver archivos"))
        e("  · Cuenta varias cosas seguidas, como una historia:")
        e("      " + c.cian("crea la carpeta web, entra en ella y crea index.html"))
        e("    (si un nombre parece una orden, ponlo entre comillas: " + c.cian("crea la carpeta 'busca'") + ")")
        e("  · Para programar, empieza la línea con python_:  " + c.cian("python_muestra hola"))
        e("  · python_ a secas entra en el modo Python ('salir' para volver)")
        e("")
        e(c.negrita("Órdenes del transpilador:"))
        filas = [
            ("ayuda borrar", "busca frases con una palabra (o un tema: ayuda archivos)"),
            ("ayuda python", "cómo se programa en español"),
            ("cómo borro una carpeta", "te digo cómo se dice, sin hacerlo"),
            ("tutorial", "aprende lo básico paso a paso"),
            ("historial", "lo que has escrito antes"),
            ("salir", "cerrar el transpilador"),
        ]
        for orden, texto in filas:
            e("  %s %s" % (c.cian(orden.ljust(24)), texto))
        e("")
        e(c.negrita("Temas (escribe «ayuda» y el tema, por ejemplo: ayuda archivos):"))
        for categoria, titulo, _ in categorias():
            n = sum(1 for r in self.reglas_ayuda if r.categoria == categoria)
            e("  %s %s (%d)" % (c.cian(categoria.ljust(12)), titulo, n))
        e("  %s %s (%d)" % (c.cian("python".ljust(12)), "Programar en español", len(cargar_diccionario_python().entradas)))

    def _listar_reglas(self, titulo: str, reglas: Iterable[Regla]) -> None:
        """Las frases de ejemplo de cada regla, con lo que hacen (nunca el comando)."""
        self.escribir(self.c.negrita(titulo))
        for regla in reglas:
            frases = [f for f, _ in regla.ejemplos[:2]] or [regla.patrones[0]]
            self.escribir("  " + "  ·  ".join(self.c.cian(f) for f in frases))
            self.nota("      " + regla.descripcion)

    def _ayuda_python(self, tema: str = "") -> None:
        """Las frases para programar en español, por temas (sin código de Python)."""
        diccionario = cargar_diccionario_python()
        temas: List[str] = []
        for entrada in diccionario.entradas:
            if entrada.categoria not in temas:
                temas.append(entrada.categoria)
        elegidos = [t for t in temas if tema and (tema in normalizar(t) or normalizar(t).startswith(tema))]
        entradas = [e for e in diccionario.entradas if e.ejemplos and e.descripcion]
        if tema and not elegidos:
            entradas = [
                e for e in entradas
                if tema in normalizar(e.descripcion) or any(tema in normalizar(f) for f, _ in e.ejemplos)
            ]
            if not entradas:
                self.escribir("No encuentro nada sobre «%s». Escribe 'ayuda python' para ver los temas." % tema)
                return
            self._listar_python("Programar: frases con «%s»" % tema, entradas)
            return
        if not tema:
            c = self.c
            self.escribir(c.negrita("Programar en español"))
            self.escribir("  Empieza la línea con python_, o escribe python_ para entrar en el modo Python.")
            self.escribir("  Ejemplos:  " + c.cian("python_muestra hola") + "  ·  " + c.cian("python_x vale 5"))
            self.escribir("  Programas en un archivo .es:  " + c.cian("ejecuta juego.es"))
            self.escribir("")
            self.escribir(c.negrita("Temas (escribe «ayuda python» y el tema):"))
            for t in temas:
                n = sum(1 for e in entradas if e.categoria == t)
                self.escribir("  %s (%d)" % (c.cian(t), n))
            return
        for t in elegidos:
            self._listar_python(t, [e for e in entradas if e.categoria == t])

    def _listar_python(self, titulo: str, entradas: Iterable) -> None:
        self.escribir(self.c.negrita(titulo))
        for entrada in entradas:
            frases = [f for f, _ in entrada.ejemplos[:2]]
            self.escribir("  " + "  ·  ".join(self.c.cian(f) for f in frases))
            self.nota("      " + entrada.descripcion)

    # ------------------------------------------------------------------
    # Autocompletado e historial (readline)
    # ------------------------------------------------------------------
    def _palabras_para_completar(self) -> List[str]:
        if self._palabras_inicio is None:
            palabras = set(PALABRAS_SALIR) | {"ayuda", "tutorial", "historial", "python_", "cómo"}
            for frase in motor.frases_ejemplo(self.reglas):
                partes = frase.split()
                if partes:
                    palabras.add(partes[0].lower())
            self._palabras_inicio = sorted(p for p in palabras if " " not in p)
        return self._palabras_inicio

    def _completar_rutas(self, texto: str) -> List[str]:
        expandido = os.path.expanduser(texto)
        carpeta, inicio = os.path.split(expandido)
        base = carpeta if os.path.isabs(carpeta) else os.path.join(self.ctx.cwd, carpeta)
        try:
            nombres = sorted(os.listdir(base or "."))
        except OSError:
            return []
        resultado = []
        prefijo_visible = texto[: len(texto) - len(inicio)]
        for nombre in nombres:
            if not nombre.startswith(inicio) or (nombre.startswith(".") and not inicio.startswith(".")):
                continue
            completo = prefijo_visible + nombre
            if os.path.isdir(os.path.join(base, nombre)):
                completo += "/"
            resultado.append(completo)
        return resultado

    def completar(self, texto: str, estado: int) -> Optional[str]:
        if estado == 0:
            rl = self._readline
            linea = rl.get_line_buffer() if rl else ""
            inicio = rl.get_begidx() if rl else 0
            if linea[:inicio].strip() == "":
                opciones = [p for p in self._palabras_para_completar() if p.startswith(texto.lower())]
                opciones += self._completar_rutas(texto) if texto.startswith((".", "/", "~")) else []
            else:
                opciones = self._completar_rutas(texto)
            self._opciones = opciones
        return self._opciones[estado] if estado < len(self._opciones) else None

    def _archivo_historial(self) -> str:
        return os.path.join(self.ctx.home, ".transpilador_historial")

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
            self.escribir(c.pintar("║  Habla con tu terminal en español        ║", "verde"))
            self.escribir(c.pintar("╚══════════════════════════════════════════╝", "verde"))
        else:
            self.escribir(c.pintar("TRANSPILADOR v%s" % __version__, "verde", "negrita"))
        self.escribir("Escribe lo que quieres hacer, por ejemplo: " + c.cian("ver archivos"))
        self.nota("'ayuda' para ver ejemplos · 'tutorial' para aprender · 'salir' para terminar")

    def bucle(self, banner: bool = True) -> int:
        """Lee y ejecuta líneas hasta 'salir' o Ctrl+D."""
        self.interactivo = sys.stdin.isatty() if self._entrada is input else True
        if self.interactivo:
            self.configurar_readline()
            if banner:
                self.bienvenida()
        try:
            while True:
                try:
                    linea = self.leer(self.prompt() if self.interactivo else "")
                except EOFError:
                    if self.interactivo:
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
            self.ejecutor.cerrar()
        if self.interactivo:
            self.escribir(self.c.verde("¡Hasta luego!"))
        return self.ultimo_codigo

    def ejecutar_una(self, linea: str) -> int:
        """Procesa una sola línea (modo ``transpilador -c "frase"``)."""
        try:
            return self.procesar(linea)
        except SalirConsola:
            return self.ultimo_codigo
        finally:
            self.ejecutor.cerrar()

    def ejecutar_archivo(self, ruta: str) -> int:
        """Ejecuta un archivo con una frase (o comando) por línea. # para comentarios.

        Un archivo ``.es`` es un programa en español (Python telegráfico).
        """
        if ruta.lower().endswith(".es"):
            try:
                return ejecutar_programa_es(ruta, escribir=self.error)
            finally:
                self.ejecutor.cerrar()
        try:
            with open(ruta, encoding="utf-8") as archivo:
                lineas = archivo.read().splitlines()
        except OSError as error:
            self.error("No puedo leer '%s': %s" % (ruta, error.strerror or error))
            return 1
        try:
            for linea in lineas:
                if not linea.strip() or linea.lstrip().startswith("#"):
                    continue
                try:
                    self.procesar(linea)
                except SalirConsola:
                    break
        finally:
            self.ejecutor.cerrar()
        return self.ultimo_codigo
