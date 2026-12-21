"""La consola de la fábrica: pides una herramienta, te dice lo que hará, te deja probarla y la guarda.

Cada línea es un pedido nuevo, desde cero (no se acuerda de los anteriores).
Antes de guardarla pregunta si quieres ver una prueba: si dices que sí, la
pone en marcha; cuando termina (o la paras con Ctrl+C) pregunta si te la
quedas. Si no, se borra; si sí, se guarda en la carpeta de herramientas.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
from typing import Callable, List, Optional, TextIO

from ..colores import Colores, soporta_color
from . import Borrador, EJEMPLOS, Pregunta, Propuesta, carpeta_de_herramientas, guardar, proponer

__all__ = ["Fabrica"]

_SI = {"s", "si", "sí", "vale", "ok", "claro", "y", "yes", "venga", "dale", "por supuesto", "bueno", "va", "sip"}
_NO = {"n", "no", "nop", "nada", "no gracias", "mejor no", "paso"}
_SALIR = {"salir", "sal", "adios", "adiós", "exit", "quit", "fin", "terminar", "acabar", "hasta luego", "chao", "q"}
_AYUDA = {"ayuda", "help", "?", "que sabes hacer", "qué sabes hacer", "que puedes hacer", "qué puedes hacer"}
_LISTA = {"lista", "listar", "mis herramientas", "herramientas", "lista de herramientas", "que herramientas tengo",
          "qué herramientas tengo", "ver herramientas"}
_CATEGORIAS = (("archivos", "Archivos"), ("datos", "Datos y textos"), ("sistema", "El ordenador"), ("red", "Internet y la red"),
               ("tiempo", "Tiempo"), ("avisos", "Enseñar, guardar y avisar"))
#: Lo que tarda como mucho la prueba cuando no hay una terminal delante.
ESPERA_DE_LA_PRUEBA = 60


def _llano(texto: str) -> str:
    from .base import llano

    return " ".join(llano(texto).replace("¿", " ").replace("?", " ? ").split()).strip()


class Fabrica:
    """La consola de la fábrica de herramientas.

    Todo se puede cambiar para probarla: ``entrada`` (como ``input``), ``salida`` (un archivo de texto) y
    ``terminal`` (si hay una persona delante con una terminal: entonces la prueba es de verdad).
    """

    def __init__(self, carpeta: str = "", entrada: Optional[Callable[[str], str]] = None,
                 salida: Optional[TextIO] = None, color: Optional[bool] = None,
                 terminal: Optional[bool] = None) -> None:
        self.carpeta = carpeta_de_herramientas(carpeta)
        self._entrada = entrada or input
        self._salida = salida or sys.stdout
        self.c = Colores(soporta_color(self._salida) if color is None else color)
        en_terminal = _es_terminal(sys.stdin) and _es_terminal(sys.stdout)
        #: Se puede preguntar (hay alguien contestando): en una terminal, o con la entrada cambiada (pruebas).
        self.preguntas = entrada is not None or _es_terminal(sys.stdin)
        #: Hay una terminal delante: la prueba pone en marcha la herramienta de verdad, con su menú.
        self.terminal = (entrada is None and en_terminal) if terminal is None else terminal

    # ------------------------------------------------------------------ entrada y salida
    def escribir(self, texto: str = "") -> None:
        self._salida.write(texto + "\n")
        try:
            self._salida.flush()
        except (OSError, ValueError):
            pass

    def leer(self, mensaje: str) -> str:
        return self._entrada(mensaje)

    def preguntar_si(self, pregunta: str, defecto: bool) -> bool:
        """Una pregunta de sí o no (Intro = ``defecto``; si no hay quien conteste, también)."""
        while True:
            try:
                respuesta = _llano(self.leer(self.c.prompt(pregunta, "negrita") + " "))
            except EOFError:
                self.escribir("")
                return defecto
            if not respuesta:
                return defecto
            if respuesta in _SI or respuesta.startswith(("si ", "vale ", "claro ")):
                return True
            if respuesta in _NO or respuesta.startswith("no "):
                return False
            self.escribir("Contesta «s» (sí) o «n» (no).")

    def prompt(self) -> str:
        return self.c.prompt("herramienta> ", "cian", "negrita")

    # ------------------------------------------------------------------ las órdenes
    def bienvenida(self) -> None:
        self.escribir(self.c.pintar("Fábrica de herramientas", "negrita", "cian")
                      + " — pídeme una herramienta y te la creo en %s" % self._bonita(self.carpeta))
        self.escribir("Por ejemplo:")
        for ejemplo in EJEMPLOS[:4]:
            self.escribir("  • " + ejemplo)
        self.escribir("Escribe «ayuda» para ver todo lo que sé hacer, «lista» para ver tus herramientas y «salir» para terminar.")

    def ayuda(self) -> None:
        from .acciones import ACCIONES

        self.escribir("Pídeme una herramienta con tus palabras y te la creo (sin internet ni servicios de nadie).")
        self.escribir("Antes de guardarla te digo lo que hará y te pregunto si quieres ver una prueba. Por ejemplo:")
        for ejemplo in EJEMPLOS:
            self.escribir("  • " + ejemplo)
        self.escribir("")
        self.escribir("Sé hacer herramientas con estas cosas, y juntarlas en el orden que digas (con comas, «y», «luego»...):")
        for clave, nombre in _CATEGORIAS:
            titulos = [a.titulo[:1].lower() + a.titulo[1:] for a in ACCIONES if a.categoria == clave and a.reglas]
            if titulos:
                self.escribir("  %s: %s." % (self.c.pintar(nombre, "negrita"), "; ".join(titulos)))
        self.escribir("")
        self.escribir("Y cuándo lo hace: «cada 5 minutos», «a las 22:00», «de lunes a viernes», «cuando llegue un archivo a"
                      " descargas», «dentro de una hora», «hasta que...». Con «sin preguntar» no pide permiso.")
        self.escribir("También programas completos: calculadora, generador de contraseñas, reloj, pomodoro, servidor web,"
                      " lista de tareas, agenda, juegos (ahorcado, tres en raya, adivina el número...), o lo que describas"
                      " («un programa que pida dos números y muestre la suma»).")
        self.escribir("Órdenes: «lista» (tus herramientas), «ayuda» y «salir».")

    def lista(self) -> None:
        archivos = sorted(f for f in os.listdir(self.carpeta) if f.endswith(".py")) if os.path.isdir(self.carpeta) else []
        if not archivos:
            self.escribir("Todavía no tienes herramientas en %s." % self._bonita(self.carpeta))
            return
        self.escribir("Tus herramientas (en %s):" % self._bonita(self.carpeta))
        for archivo in archivos:
            descripcion = _descripcion_de(os.path.join(self.carpeta, archivo))
            self.escribir("  • %s%s" % (self.c.pintar(archivo, "negrita"), (" — " + descripcion) if descripcion else ""))

    def procesar(self, linea: str) -> int:
        """Una línea de la consola: una orden («ayuda», «lista»...) o un pedido de herramienta."""
        orden = _llano(linea)
        if not orden:
            return 0
        sin_signos = " ".join(orden.replace("?", " ").replace("!", " ").replace("¡", " ").split())
        if orden == "?" or sin_signos in _AYUDA:
            self.ayuda()
            return 0
        if sin_signos in _LISTA:
            self.lista()
            return 0
        return self.crear(linea)

    def crear(self, texto: str, preguntar: Optional[bool] = None) -> int:
        """Crea la herramienta que se pide: la explica, ofrece la prueba y la guarda (o la borra)."""
        preguntar = self.preguntas if preguntar is None else preguntar
        resultado = proponer(texto)
        if isinstance(resultado, Pregunta):
            self.no_entendido(resultado)
            return 1
        self.explicar(resultado)
        if not preguntar:
            self.guardada(guardar(resultado, self.carpeta))
            return 0
        borrador = Borrador(resultado, self.carpeta)
        try:
            if self.preguntar_si("¿Quieres ver una prueba antes de guardarla? (s/n)", False):
                self.probar(borrador)
                if not self.preguntar_si("¿Te quedas con la herramienta? (S/n)", True):
                    borrador.tirarla()
                    self.escribir("Vale, no la guardo: la he borrado.")
                    return 0
            self.guardada(borrador.quedarsela())
        except BaseException:
            borrador.tirarla()
            raise
        return 0

    # ------------------------------------------------------------------ explicar, probar y guardar
    def explicar(self, p: Propuesta) -> None:
        self.escribir(self.c.verde("✔ ") + self.c.pintar(p.titulo, "negrita") + self.c.gris("  (%s)" % p.archivo))
        if p.cuando:
            self.escribir("  Cuándo: %s" % p.cuando)
        if p.origen == "plan":
            self.escribir("  Lo que hace:")
            for i, paso in enumerate(p.explicacion, 1):
                self.escribir("    %d. %s." % (i, paso.rstrip(".")))
        else:
            for linea in p.explicacion:
                self.escribir("  " + linea[:1].upper() + linea[1:].rstrip(".") + ".")
        if p.preguntara:
            self.escribir("  La primera vez te preguntará: %s" % " ".join(p.preguntara))
        if p.cambia:
            self.escribir("  Hace cambios: antes de lo que no se puede deshacer, pregunta (y con --simulacro dice lo que haría).")

    def no_entendido(self, pregunta: Pregunta) -> None:
        self.escribir(self.c.amarillo(pregunta.texto))
        if pregunta.ejemplos:
            self.escribir("Prueba a pedirlo así:" if pregunta.tipo != "juego" else "Sé hacer estos juegos:")
            for ejemplo in pregunta.ejemplos:
                self.escribir("  • " + ejemplo)

    def probar(self, borrador: Borrador) -> int:
        """Pone en marcha la herramienta (aún sin guardar) y espera a que termine o se pare."""
        p = borrador.propuesta
        if self.terminal:
            self.escribir("Pongo en marcha la herramienta. Cuando termine (o la pares con Ctrl+C), te pregunto si te la quedas.")
            self.escribir(self.c.gris("─" * 60))
            codigo = _ejecutar_en_la_terminal([sys.executable, borrador.ruta])
            self.escribir(self.c.gris("─" * 60))
            return codigo
        if p.interactiva:
            self.escribir("Esta herramienta te pregunta cosas mientras la usas: la prueba de verdad solo se puede ver en una terminal.")
            return 0
        argumentos = ["--una-vez"] + (["--simulacro"] if p.cambia else [])
        self.escribir("La pruebo una vez%s:" % (" en simulacro (sin tocar nada)" if p.cambia else ""))
        try:
            hecho = subprocess.run([sys.executable, borrador.ruta] + argumentos, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=ESPERA_DE_LA_PRUEBA,
                                   cwd=os.getcwd())
            salida, codigo, cortada = hecho.stdout, hecho.returncode, False
        except subprocess.TimeoutExpired as parada:
            salida, codigo, cortada = parada.stdout or b"", 0, True
        texto = salida.decode("utf-8", "replace") if isinstance(salida, bytes) else str(salida)
        # Lo que crea al probarse va con ella (junto a la herramienta): sin la carpeta temporal en medio
        texto = texto.replace(borrador.temporal + os.sep, "").replace(borrador.temporal, ".")
        for linea in texto.splitlines()[-60:]:
            self.escribir("  │ " + linea.replace("\a", ""))
        if cortada:
            self.escribir("  (La he parado al minuto: seguía funcionando.)")
        return codigo

    def guardada(self, ruta: str) -> None:
        bonita = self._bonita(ruta)
        self.escribir(self.c.verde("Guardada en %s" % bonita))
        self.escribir("Para usarla: python3 %s" % (bonita if " " not in bonita else '"%s"' % bonita))

    def _bonita(self, ruta: str) -> str:
        """La ruta como se escribiría desde aquí («herramientas/x.py»), o entera si está en otro sitio."""
        try:
            relativa = os.path.relpath(ruta)
        except ValueError:  # en Windows, en otra unidad
            return ruta
        return ruta if relativa.startswith("..") else relativa

    # ------------------------------------------------------------------ el bucle
    def bucle(self, banner: bool = True) -> int:
        """Lee pedidos hasta «salir» (o Ctrl+D); cada uno se entiende solo, desde cero."""
        if self.terminal:
            try:
                import readline  # noqa: F401 - para poder corregir lo escrito y repetir pedidos con las flechas
            except ImportError:
                pass
        if banner and self.preguntas:
            self.bienvenida()
        codigo = 0
        while True:
            try:
                linea = self.leer(self.prompt() if self.preguntas else "")
            except EOFError:
                if self.preguntas:
                    self.escribir("")
                break
            except KeyboardInterrupt:
                self.escribir("")
                continue
            if _llano(linea) in _SALIR:
                break
            try:
                codigo = self.procesar(linea) or codigo
            except KeyboardInterrupt:
                self.escribir("")
        if self.preguntas:
            self.escribir(self.c.verde("¡Hasta luego!"))
        return codigo if not self.preguntas else 0


def _es_terminal(flujo) -> bool:
    try:
        return bool(flujo is not None and flujo.isatty())
    except (AttributeError, ValueError):
        return False


def _ejecutar_en_la_terminal(orden: List[str]) -> int:
    """Ejecuta la herramienta con esta terminal (ve el teclado y la pantalla) y espera a que acabe.

    Ctrl+C le llega también a ella, que se para sola; aquí solo se espera. Si no para a la tercera, se la cierra.
    """
    proceso = subprocess.Popen(orden)
    veces = 0
    while True:
        try:
            return proceso.wait()
        except KeyboardInterrupt:
            veces += 1
            if veces >= 3:
                proceso.terminate()
                try:
                    return proceso.wait(5)
                except subprocess.TimeoutExpired:
                    proceso.kill()
                    return proceso.wait()


def _descripcion_de(ruta: str) -> str:
    """Lo que hace una herramienta guardada (su DESCRIPCION, o la primera frase de su explicación)."""
    try:
        with open(ruta, encoding="utf-8") as f:
            texto = f.read(20000)
    except OSError:
        return ""
    m = re.search(r"^DESCRIPCION = (.+)$", texto, re.M)
    if m:
        try:
            return str(ast.literal_eval(m.group(1)))
        except (ValueError, SyntaxError):
            pass
    m = re.search(r'"""(.*?)"""', texto, re.S)
    if m:
        lineas = [l.strip() for l in m.group(1).strip().splitlines() if l.strip()]
        return lineas[0] if lineas else ""
    return ""
