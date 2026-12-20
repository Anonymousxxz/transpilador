"""Tutorial interactivo: aprende a programar en español, paso a paso.

Se abre escribiendo ``tutorial`` en la consola. Son pasos cortos: en cada uno
se cuenta una idea (mostrar, guardar un dato, decidir, repetir...), se sugiere
una frase en español y se espera a que la escribas, tal cual o a tu manera.
Como en todo el transpilador, nunca se enseña el código en que se convierte
una frase: solo español.

Cada línea se corrige ANTES de hacerla: se traduce sin ejecutarla y se mira
(por dentro, sin enseñarlo) si hace lo que pide el paso. Si está bien, se
ejecuta y se comprueba el resultado (por ejemplo, que el dato se ha guardado).
Si no, se da una pista en español y se vuelve a probar.

Se trabaja con una memoria aparte y en una carpeta de prácticas temporal: al
terminar, al escribir ``salir`` o con Ctrl+C / Ctrl+D, todo vuelve a estar
como antes.
"""

from __future__ import annotations

import ast
import os
import shutil
import tempfile
import textwrap
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set

from .consola import PALABRAS_HISTORIAL, PALABRAS_SALIR, PALABRAS_TUTORIAL, PALABRAS_VARIABLES, quitar_parentesis
from .normalizar import normalizar
from .python_es import ErrorEspanol, Traduccion

__all__ = ["PASOS", "Paso", "Tutorial", "ejecutar_tutorial"]

#: Prefijo de la carpeta de prácticas, que se crea en la carpeta temporal del sistema.
PREFIJO_CARPETA = "transpilador-tutorial-"

#: El programa de ejemplo que hay en la carpeta de prácticas.
PROGRAMA = "saludo.es"
TEXTO_PROGRAMA = "muestra ¡Hola! Soy un programa guardado en un archivo\nrepite 3 veces muestra Programar en español es fácil\n"

PALABRAS_SALTAR = {
    "saltar", "salta", "saltalo", "saltar paso", "salta paso", "saltar este paso", "salta este paso",
    "siguiente", "siguiente paso", "pasar", "paso", "skip", "next",
}
PALABRAS_FIN = set(PALABRAS_SALIR) | {
    "salir del tutorial", "terminar tutorial", "terminar el tutorial", "dejar el tutorial",
    "cerrar tutorial", "cerrar el tutorial", "acabar", "parar",
}
PALABRAS_PISTA = {
    "pista", "ayuda", "ayudame", "help", "no se", "no lo se", "que escribo", "que hago",
    "que tengo que hacer", "que tengo que escribir", "solucion", "dame una pista", "una pista",
}

_NO_TOCA = "Eso no es lo que toca ahora."

# Respuestas especiales de una línea.
_OTRA, _SALTAR, _SALIR = "otra", "saltar", "salir"


# ---------------------------------------------------------------------------
# Mirar (por dentro) lo que hace una frase
# ---------------------------------------------------------------------------


def _arbol(traduccion: Traduccion) -> Optional[ast.AST]:
    try:
        return ast.parse(traduccion.codigo)
    except SyntaxError:
        return None


def _hay(traduccion: Traduccion, *clases: type) -> bool:
    arbol = _arbol(traduccion)
    return arbol is not None and any(isinstance(nodo, clases) for nodo in ast.walk(arbol))


def _muestra(traduccion: Traduccion) -> bool:
    """True si la frase enseña algo en la pantalla."""
    arbol = _arbol(traduccion)
    if arbol is None:
        return False
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Call):
            funcion = nodo.func
            nombre = getattr(funcion, "id", None) or getattr(funcion, "attr", None)
            if nombre in ("print", "ver", "imprimir"):
                return True
    return False


def _usa(traduccion: Traduccion, nombre: str) -> bool:
    """True si la frase usa lo que hay guardado con ese nombre."""
    arbol = _arbol(traduccion)
    if arbol is None:
        return False
    return any(isinstance(n, ast.Name) and n.id == nombre and isinstance(n.ctx, ast.Load) for n in ast.walk(arbol))


def _guarda(traduccion: Traduccion, nombre: str) -> bool:
    arbol = _arbol(traduccion)
    if arbol is None:
        return False
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Name) and nodo.id == nombre and isinstance(nodo.ctx, ast.Store):
            return True
        if isinstance(nodo, (ast.FunctionDef, ast.ClassDef)) and nodo.name == nombre:
            return True
    return False


Revisor = Callable[[Traduccion], Optional[str]]


def que_muestre(traduccion: Traduccion) -> Optional[str]:
    return None if _muestra(traduccion) else "Eso no muestra nada en la pantalla. En este paso toca mostrar algo."


def que_calcule(traduccion: Traduccion) -> Optional[str]:
    if not _muestra(traduccion):
        return "Pide que te lo muestre: empieza por «muestra»."
    return None if _hay(traduccion, ast.BinOp) else "Ahí no hay ninguna cuenta. Prueba con «más», «menos», «por» o «entre»."


def que_guarde(nombre: str, pista: str) -> Revisor:
    def revisar(traduccion: Traduccion) -> Optional[str]:
        return None if _guarda(traduccion, nombre) else pista

    return revisar


def que_use(nombre: str, pista: str, *clases: type) -> Revisor:
    def revisar(traduccion: Traduccion) -> Optional[str]:
        if not _usa(traduccion, nombre):
            return pista
        if clases and not _hay(traduccion, *clases):
            return _NO_TOCA
        return None

    return revisar


def que_decida(traduccion: Traduccion) -> Optional[str]:
    return None if _hay(traduccion, ast.If, ast.IfExp) else "Ahí no se decide nada. Empieza la frase por «si»."


def que_repita(traduccion: Traduccion) -> Optional[str]:
    return None if _hay(traduccion, ast.For, ast.While) else "Ahí no se repite nada. Empieza la frase por «repite»."


def que_recorra(traduccion: Traduccion) -> Optional[str]:
    return None if _hay(traduccion, ast.For) else "Ahí no se cuenta nada. Empieza la frase por «para cada»."


def que_ejecute(traduccion: Traduccion) -> Optional[str]:
    if "ejecutar_programa" in traduccion.codigo and PROGRAMA in traduccion.codigo:
        return None
    return "En este paso toca poner en marcha el programa %s." % PROGRAMA


# ---------------------------------------------------------------------------
# Los pasos
# ---------------------------------------------------------------------------


@dataclass
class Paso:
    """Un paso del tutorial. Todo lo que se enseña está en español.

    :param frases: formas de decirlo en español, por orden de preferencia. Se
        sugiere la primera que se entienda (si ninguna, la primera).
    :param revisar: mira la frase ya traducida, antes de hacerla: devuelve
        None si hace lo que pide el paso o, si no, un consejo en español.
    :param comprobar: ¿ha salido bien? (después de hacerlo).
    :param ha_de_mostrar: el paso tiene que enseñar algo en la pantalla.
    """

    titulo: str
    explicacion: List[str]
    frases: List[str]
    exito: str
    resumen: str
    revisar: Revisor
    comprobar: Optional[Callable[["Tutorial"], bool]] = None
    ha_de_mostrar: bool = False
    pista_fallo: str = ""
    otras: Dict[str, str] = field(default_factory=dict)


def _es_numero(nombre: str) -> Callable[["Tutorial"], bool]:
    def comprobar(tutorial: "Tutorial") -> bool:
        valor = tutorial.guardado(nombre)
        return isinstance(valor, (int, float)) and not isinstance(valor, bool)

    return comprobar


def _es_lista(nombre: str) -> Callable[["Tutorial"], bool]:
    def comprobar(tutorial: "Tutorial") -> bool:
        valor = tutorial.guardado(nombre)
        return isinstance(valor, list) and len(valor) > 0

    return comprobar


def _es_funcion(nombre: str) -> Callable[["Tutorial"], bool]:
    def comprobar(tutorial: "Tutorial") -> bool:
        return callable(tutorial.guardado(nombre))

    return comprobar


PASOS: List[Paso] = [
    Paso(
        titulo="Mostrar algo",
        explicacion=[
            "Programar es decirle al ordenador, paso a paso, lo que tiene que hacer. Aquí se lo dices en "
            "español, con frases cortas, como en un telegrama.",
            "La primera orden que aprende todo el mundo es la que enseña un texto en la pantalla.",
        ],
        frases=["muestra hola", "escribe hola", "di hola"],
        exito="El ordenador ha escrito lo que le has pedido. «muestra» sirve para enseñar cualquier cosa.",
        resumen="enseña un texto en la pantalla",
        revisar=que_muestre,
        ha_de_mostrar=True,
    ),
    Paso(
        titulo="Hacer cuentas",
        explicacion=[
            "El ordenador es una calculadora muy rápida. Las cuentas se dicen con palabras: «más», "
            "«menos», «por», «entre». Y sabe que las multiplicaciones van antes que las sumas.",
        ],
        frases=["muestra 2 más 3 por 4", "cuánto es 2 más 3 por 4", "calcula 2 más 3 por 4"],
        exito="Ha multiplicado primero y ha sumado después, como en clase de matemáticas.",
        resumen="hace una cuenta y enseña el resultado",
        revisar=que_calcule,
        ha_de_mostrar=True,
    ),
    Paso(
        titulo="Guardar un dato",
        explicacion=[
            "Los programas recuerdan cosas. Para guardar un dato se le pone un nombre: eso es una "
            "variable. Vamos a guardar una edad con el nombre «edad».",
        ],
        frases=["edad vale 15", "guarda 15 en edad", "edad es 15"],
        exito="Guardado. No ha salido nada en la pantalla porque solo lo ha apuntado en su memoria.",
        resumen="guarda un dato con un nombre",
        revisar=que_guarde("edad", "En este paso el dato se tiene que llamar «edad»."),
        comprobar=_es_numero("edad"),
        pista_fallo="El dato «edad» tiene que ser un número.",
    ),
    Paso(
        titulo="Usar lo guardado",
        explicacion=[
            "Un dato guardado se usa escribiendo su nombre. Donde pongas «edad», el ordenador pone lo "
            "que vale. ¿Cuántos años tendrás el año que viene?",
        ],
        frases=["muestra edad más 1", "cuánto es edad más 1"],
        exito="Ha buscado lo que vale «edad» y le ha sumado 1. El dato guardado sigue valiendo lo mismo.",
        resumen="usa un dato guardado en una cuenta",
        revisar=que_use("edad", "Usa el dato que has guardado: escribe su nombre, «edad», en la frase."),
        ha_de_mostrar=True,
    ),
    Paso(
        titulo="Decidir",
        explicacion=[
            "Un programa puede hacer una cosa u otra según lo que pase. Se dice con «si» y, para el "
            "caso contrario, «si no».",
        ],
        frases=[
            "si edad es mayor que 17 muestra adulto si no muestra menor",
            "si edad mayor que 17 muestra adulto si no muestra menor",
        ],
        exito="Ha mirado cuánto vale «edad» y ha elegido qué mostrar. Así es como deciden los programas.",
        resumen="hace una cosa u otra según una condición",
        revisar=que_decida,
        ha_de_mostrar=True,
    ),
    Paso(
        titulo="Repetir",
        explicacion=[
            "Lo que mejor hace un ordenador es repetir sin cansarse. Con «repite» y un número de veces "
            "hace lo mismo todas las veces que haga falta.",
        ],
        frases=["repite 3 veces muestra hola", "repite 3 veces: muestra hola"],
        exito="Lo ha hecho tres veces. Igual podrían ser tres mil: a eso se le llama un bucle.",
        resumen="repite algo varias veces",
        revisar=que_repita,
        ha_de_mostrar=True,
    ),
    Paso(
        titulo="Contar",
        explicacion=[
            "Muchas veces hace falta saber por qué número se va. «para cada n de 1 a 5» repite cinco "
            "veces, y en cada vuelta «n» vale un número distinto: 1, 2, 3, 4 y 5.",
        ],
        frases=["para cada n de 1 a 5 muestra n al cuadrado", "para cada n de 1 a 5 muestra n por n"],
        exito="En cada vuelta ha calculado el cuadrado del número que tocaba.",
        resumen="repite algo con cada número de una serie",
        revisar=que_recorra,
        ha_de_mostrar=True,
    ),
    Paso(
        titulo="Listas",
        explicacion=[
            "Una lista guarda varias cosas juntas con un solo nombre. Vamos a guardar tres frutas en "
            "una lista que se llame «frutas».",
        ],
        frases=["frutas vale lista con manzana, pera y uva", "guarda lista con manzana, pera y uva en frutas"],
        exito="Ya hay una lista con tres frutas. Se le pueden añadir más, quitar, ordenar, contar...",
        resumen="guarda varias cosas en una lista",
        revisar=que_guarde("frutas", "En este paso la lista se tiene que llamar «frutas»."),
        comprobar=_es_lista("frutas"),
        pista_fallo="«frutas» tiene que ser una lista con cosas dentro.",
    ),
    Paso(
        titulo="Recorrer una lista",
        explicacion=[
            "Con «para cada» también se puede ir cosa por cosa de una lista: en cada vuelta, «fruta» es "
            "una de las frutas de la lista.",
        ],
        frases=["para cada fruta de frutas muestra fruta", "para cada fruta en frutas muestra fruta"],
        exito="Ha pasado por todas las frutas, una en cada vuelta.",
        resumen="hace algo con cada cosa de una lista",
        revisar=que_use("frutas", "Recorre la lista que has guardado: escribe su nombre, «frutas», en la frase.", ast.For),
        ha_de_mostrar=True,
    ),
    Paso(
        titulo="Funciones",
        explicacion=[
            "Una función es una receta con nombre: se explica una vez y se usa todas las veces que se "
            "quiera. Esta se llama «doble»: recibe un número, «n», y devuelve ese número por 2.",
        ],
        frases=["función doble con n devuelve n por 2", "función doble de n: devuelve n por 2"],
        exito="El ordenador ha aprendido la receta. Todavía no ha calculado nada: solo sabe cómo se hace.",
        resumen="enseña al ordenador una receta nueva",
        revisar=que_guarde("doble", "En este paso la función se tiene que llamar «doble»."),
        comprobar=_es_funcion("doble"),
    ),
    Paso(
        titulo="Usar una función",
        explicacion=[
            "Para usar la receta basta con decir su nombre y darle un número.",
        ],
        frases=["muestra doble de 21", "muestra el doble de 21"],
        exito="Ha seguido la receta con el número 21. Con funciones se construyen programas grandes a "
        "partir de piezas pequeñas.",
        resumen="usa la receta con un dato",
        revisar=que_use("doble", "Usa la función que has creado: escribe su nombre, «doble», en la frase."),
        ha_de_mostrar=True,
    ),
    Paso(
        titulo="Programas guardados",
        explicacion=[
            "Un programa largo se escribe en un archivo, con una orden en cada línea, y se guarda con un "
            "nombre que acabe en «.es». Se puede escribir con cualquier editor de texto.",
            "En esta carpeta de prácticas hay uno ya hecho, «%s». Ponlo en marcha." % PROGRAMA,
        ],
        frases=["ejecuta %s" % PROGRAMA, "lanza el programa %s" % PROGRAMA],
        exito="Ha leído el archivo y ha hecho sus órdenes una detrás de otra. Así se guardan y se "
        "comparten los programas.",
        resumen="pone en marcha un programa guardado en un archivo",
        revisar=que_ejecute,
        ha_de_mostrar=True,
        pista_fallo="El programa no ha funcionado. Inténtalo otra vez.",
    ),
]


# ---------------------------------------------------------------------------
# El tutorial
# ---------------------------------------------------------------------------


class Tutorial:
    """Lleva a la persona por :data:`PASOS`, con una memoria y una carpeta de prácticas."""

    def __init__(self, consola: Any, pasos: Optional[List[Paso]] = None, carpeta_base: Optional[str] = None) -> None:
        self.consola = consola
        self.c = consola.c
        self.pasos = list(PASOS if pasos is None else pasos)
        self.carpeta_base = carpeta_base
        self.carpeta: Optional[str] = None  # la carpeta de prácticas
        self.hechos: Set[int] = set()  # números de los pasos conseguidos
        self.saltados: Set[int] = set()
        self.frase: Optional[str] = None  # frase que se entiende en el paso actual
        self.otras_frases: List[str] = []  # otras formas de decirlo que también valen
        self.sugeridas: Dict[int, str] = {}  # número de paso → frase que se sugirió
        self.intentos = 0

    # -- lo guardado -------------------------------------------------------
    def guardado(self, nombre: str) -> Any:
        """Lo que hay guardado con ese nombre en la memoria del tutorial (o None)."""
        return self.consola.python.variables().get(nombre)

    # -- corregir una línea ------------------------------------------------
    def traducir(self, linea: str) -> Traduccion:
        """Traduce sin hacer nada (pide las líneas de dentro si se abre un bloque)."""
        consola = self.consola
        texto = linea.strip()
        minus = texto.lower()
        for prefijo in ("python_", "py_"):
            if minus.startswith(prefijo):
                texto = quitar_parentesis(texto[len(prefijo):])
        traduccion = consola.traducir(texto)
        if traduccion.pendiente:
            traduccion = consola.traducir(consola._leer_bloque(texto))  # noqa: SLF001
        return traduccion

    def revisar(self, traduccion: Traduccion, paso: Paso) -> Optional[str]:
        """Mira, sin hacer nada, si la frase hace lo que pide ``paso`` (None si sí)."""
        if not traduccion.codigo.strip():
            return _NO_TOCA
        return paso.revisar(traduccion)

    def _frases_validas(self, paso: Paso) -> List[str]:
        """Las frases del paso que se entienden bien ahora mismo, por orden."""
        validas = []
        for frase in paso.frases:
            try:
                traduccion = self.consola.traducir(frase)
                if not traduccion.pendiente and self.revisar(traduccion, paso) is None:
                    validas.append(frase)
            except Exception:  # noqa: BLE001 - una frase rota no debe parar el tutorial
                continue
        return validas

    def _sugerida(self, paso: Paso) -> str:
        return self.frase or paso.frases[0]

    def _frase_de(self, numero: int, paso: Paso) -> str:
        return self.sugeridas.get(numero) or paso.frases[0]

    # -- mostrar -----------------------------------------------------------
    def _parrafo(self, texto: str, sangria: str = "  ", inicio: str = "") -> List[str]:
        """Parte ``texto`` en líneas que caben en la terminal (las siguientes, más metidas)."""
        ancho = max(40, min(shutil.get_terminal_size((80, 24)).columns, 100))
        return textwrap.wrap(
            inicio + texto,
            ancho,
            initial_indent=sangria,
            subsequent_indent=sangria + ("  " if inicio else ""),
            break_long_words=False,
            break_on_hyphens=False,
        )

    def _presentar(self) -> None:
        e = self.consola.escribir
        e(self.c.pintar("═══ Tutorial: aprende a programar en español ═══", "negrita", "verde"))
        for linea in self._parrafo(
            "En cada paso te cuento una idea y te sugiero una frase en español: escríbela tal cual o "
            "dilo a tu manera. Aquí no puedes romper nada: lo que guardes durante el tutorial se "
            "olvida al terminar.",
            sangria="",
        ):
            e(linea)
        for linea in self._parrafo(
            "Si te atascas: 'pista' te dice qué escribir, 'saltar' pasa al siguiente paso y "
            "'salir' deja el tutorial.",
            sangria="",
        ):
            self.consola.nota(linea)

    def _mostrar(self, numero: int, paso: Paso) -> None:
        e = self.consola.escribir
        e("")
        e(self.c.pintar("Paso %d de %d · %s" % (numero, len(self.pasos), paso.titulo), "negrita", "amarillo"))
        for texto in paso.explicacion:
            for linea in self._parrafo(texto):
                e(linea)
        e("  Escribe:  " + self.c.cian(self._sugerida(paso)))

    def _prompt(self, numero: int) -> str:
        c = self.c
        return c.prompt("[%d/%d] " % (numero, len(self.pasos)), "amarillo") + c.prompt("(es)", "magenta") + "> "

    def _aconsejar(self, problema: str, paso: Paso) -> None:
        self.intentos += 1
        for parte in problema.splitlines():
            for linea in self._parrafo(parte):
                self.consola.escribir(self.c.amarillo(linea))
        extra = self.c.gris("   (o 'saltar' para pasar al siguiente paso)") if self.intentos >= 2 else ""
        self.consola.escribir("  Prueba con: " + self.c.cian(self._sugerida(paso)) + extra)

    def _pista(self, paso: Paso) -> None:
        self.consola.escribir("  Escribe:  " + self.c.cian(self._sugerida(paso)))
        if self.otras_frases:
            self.consola.nota("  Otras formas de decirlo: " + ", ".join("«%s»" % f for f in self.otras_frases[:2]))
        self.consola.nota("  También puedes escribir 'saltar' (pasar al siguiente paso) o 'salir' (dejar el tutorial).")

    def _felicitar(self, paso: Paso) -> None:
        marca = "✔ ¡Bien hecho!"
        lineas = self._parrafo(paso.exito, inicio=marca + " ")
        lineas[0] = lineas[0].replace(marca, self.c.verde(marca), 1)
        for linea in lineas:
            self.consola.escribir(linea)

    def _resumen(self) -> None:
        c, e = self.c, self.consola.escribir
        e("")
        e(c.pintar("¡Tutorial terminado! Estas son las frases que has practicado:", "negrita", "verde"))
        frases = [self._frase_de(numero, paso) for numero, paso in enumerate(self.pasos, 1)]
        ancho = min(max((len(f) for f in frases), default=0), 44)
        for numero, (paso, frase) in enumerate(zip(self.pasos, frases), 1):
            marca = c.verde("✔") if numero in self.hechos else c.gris("–")
            e("  %s %s  %s" % (marca, c.cian(frase.ljust(ancho)), paso.resumen))
        if self.saltados:
            self.consola.nota("  (Los que tienen – te los has saltado. Escribe 'tutorial' cuando quieras para repetirlos.)")
        e("")
        e("Ya sabes lo más importante de programar: mostrar, guardar, decidir, repetir y crear funciones.")
        e("Y hay mucho más:")
        for orden, texto in (
            ("ayuda", "todo lo que entiendo, por temas"),
            ("cómo ordeno una lista", "pregúntame cómo se dice cualquier cosa"),
            ("variables", "lo que tienes guardado"),
        ):
            e("  %s %s" % (c.cian(orden.ljust(24)), texto))

    def _despedida(self, interrumpido: bool = False) -> None:
        e = self.consola.escribir
        e("")
        e("Tutorial interrumpido." if interrumpido else "Has salido del tutorial. Sigues en la consola normal.")
        practicadas = [self._frase_de(n, self.pasos[n - 1]) for n in sorted(self.hechos)]
        if practicadas:
            e("Has practicado: %s." % ", ".join("«%s»" % f for f in practicadas))
        self.consola.nota("Escribe 'tutorial' cuando quieras para empezar de nuevo.")

    # -- un paso -------------------------------------------------------------
    def _asegurar_carpeta(self) -> None:
        """Deja a la persona en la carpeta de prácticas (por si se ha ido a otra)."""
        if self.carpeta is None:
            return
        try:
            if os.path.samefile(os.getcwd(), self.carpeta):
                return
        except OSError:
            pass
        os.chdir(self.carpeta)

    def _atender(self, linea: str, paso: Paso) -> Optional[str]:
        """Respuestas especiales: saltar, salir, pista, preguntas... None si no es ninguna."""
        texto = linea.strip()
        n = " ".join(normalizar(texto).split()).strip(" ¿?¡!.,")
        if texto in ("?", "¿?") or not n:
            if not texto:
                self.consola.nota("  Escribe: %s   ('pista' si te atascas)" % self._sugerida(paso))
            else:
                self._pista(paso)
            return _OTRA
        if n.split()[0] in self.consola.python.variables():
            return None  # una variable suya que se llama «paso», «pista»...
        if n in PALABRAS_FIN:
            return _SALIR
        if n in PALABRAS_SALTAR:
            return _SALTAR
        if n in PALABRAS_PISTA:
            self._pista(paso)
            return _OTRA
        if n in PALABRAS_TUTORIAL:
            self.consola.nota("  Ya estás en el tutorial. Escribe 'salir' para dejarlo.")
            return _OTRA
        if n in PALABRAS_HISTORIAL or n in PALABRAS_VARIABLES or n.startswith("como "):
            self.consola.procesar(texto)  # contesta sin hacer nada del paso
            return _OTRA
        return None

    def _intentar(self, linea: str, paso: Paso) -> bool:
        consola = self.consola
        try:
            traduccion = self.traducir(linea)
        except ErrorEspanol as error:
            self._aconsejar("\n".join(error.lineas()), paso)
            return False
        problema = self.revisar(traduccion, paso)
        if problema is not None:
            self._aconsejar(problema, paso)
            return False
        antes = consola.escrito
        bien = consola.python.correr(traduccion)
        if bien and paso.ha_de_mostrar and consola.escrito == antes:
            bien = False
        if bien and (paso.comprobar is None or paso.comprobar(self)):
            return True
        self._aconsejar(paso.pista_fallo or "No ha salido bien. Inténtalo otra vez.", paso)
        return False

    def _saltar(self, numero: int, paso: Paso) -> None:
        self.saltados.add(numero)
        hecho = False
        if paso.comprobar is not None:
            # Los pasos siguientes usan lo que se guarda en este: se hace sin enseñar nada.
            try:
                hecho = self.consola.python.correr(self.consola.traducir(self._sugerida(paso)))
            except ErrorEspanol:
                hecho = False
        self.consola.nota("  Paso saltado. Lo he hecho yo por ti." if hecho else "  Paso saltado.")

    def _hacer_paso(self, numero: int, paso: Paso) -> bool:
        """Hace un paso. Devuelve False si la persona quiere dejar el tutorial."""
        self._asegurar_carpeta()
        validas = self._frases_validas(paso)
        self.frase = validas[0] if validas else None
        self.otras_frases = validas[1:]
        self.sugeridas[numero] = self._sugerida(paso)
        self.intentos = 0
        self._mostrar(numero, paso)
        while True:
            self._asegurar_carpeta()
            linea = self.consola.leer(self._prompt(numero))
            accion = self._atender(linea, paso)
            if accion == _SALIR:
                return False
            if accion == _SALTAR:
                self._saltar(numero, paso)
                return True
            if accion == _OTRA:
                continue
            if self._intentar(linea, paso):
                self.hechos.add(numero)
                self._felicitar(paso)
                return True

    # -- preparar y recoger ------------------------------------------------
    def _preparar(self) -> bool:
        consola = self.consola
        self._sesion = consola.python
        try:
            self._cwd = os.getcwd()
        except OSError:
            self._cwd = ""
        try:
            carpeta = tempfile.mkdtemp(prefix=PREFIJO_CARPETA, dir=self.carpeta_base)
            self.carpeta = os.path.realpath(carpeta)
            with open(os.path.join(self.carpeta, PROGRAMA), "w", encoding="utf-8") as archivo:
                archivo.write(TEXTO_PROGRAMA)
            os.chdir(self.carpeta)
        except OSError as error:
            consola.error("No puedo crear la carpeta de prácticas: %s" % (error.strerror or error))
            return False
        consola.python = consola.nueva_sesion()  # una memoria solo para el tutorial
        return True

    def _limpiar(self) -> None:
        consola = self.consola
        consola.python = self._sesion
        for ruta in (self._cwd, os.path.expanduser("~"), os.sep):
            if ruta and os.path.isdir(ruta):
                try:
                    os.chdir(ruta)
                    break
                except OSError:
                    continue
        if self.carpeta is not None:
            shutil.rmtree(self.carpeta, ignore_errors=True)

    # -- todo junto ----------------------------------------------------------
    def ejecutar(self) -> int:
        """Hace el tutorial completo. Devuelve 0 (1 si no se pudo empezar)."""
        if not self._preparar():
            self._limpiar()
            return 1
        try:
            self._presentar()
            for numero, paso in enumerate(self.pasos, 1):
                if not self._hacer_paso(numero, paso):
                    self._despedida()
                    break
            else:
                self._resumen()
        except (EOFError, KeyboardInterrupt):
            self._despedida(interrumpido=True)
        finally:
            self._limpiar()
        return 0


def ejecutar_tutorial(consola: Any) -> int:
    """Guía a la persona por los primeros pasos. Devuelve 0 al terminar."""
    return Tutorial(consola).ejecutar()
