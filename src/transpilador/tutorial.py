"""Tutorial interactivo: tus primeros pasos en la terminal, en español.

Se abre escribiendo ``tutorial`` en la consola. Son pasos cortos que se hacen
dentro de una carpeta de prácticas temporal: en cada uno se cuenta una idea
(qué es una carpeta, dónde estás...), se sugiere una frase en español y se
espera a que la escribas. Como en todo el transpilador, nunca se enseña el
comando ni el código en que se convierte una frase: solo español.

Cada línea se corrige ANTES de hacerla:

1. Se traduce igual que en la consola, sin hacer nada todavía.
2. Se mira la primera palabra del comando que sale (un dato interno: no se
   enseña). Así da igual con qué palabras se diga, o si quien ya sabe
   comandos los escribe a mano (también valen, aunque el tutorial no lo dice).
3. Si el paso trabaja con un archivo o una carpeta concretos, tiene que
   usarlos, dentro de la carpeta de prácticas.

Si está bien, se hace con :meth:`Consola.procesar` (como en la consola normal,
con sus confirmaciones) y se comprueba que ha salido bien (por ejemplo, que la
carpeta existe). Si no, se da una pista en español y se vuelve a probar.

Al terminar, al escribir ``salir`` o con Ctrl+C / Ctrl+D, se vuelve a la
carpeta de antes y se borra la carpeta de prácticas.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import tempfile
import textwrap
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set, Tuple

from .consola import (
    PALABRAS_HISTORIAL,
    PALABRAS_SALIR,
    PALABRAS_TUTORIAL,
    PREFIJOS_BASH,
    PREFIJOS_PYTHON,
    parece_bash,
    quitar_parentesis,
)
from .motor import ErrorTraduccion
from .normalizar import normalizar, preparar
from .python_es import ErrorEspanol, Traductor

__all__ = ["PASOS", "Paso", "Tutorial", "ejecutar_tutorial", "partir_comando"]

#: Prefijo de la carpeta de prácticas, que se crea en la carpeta temporal del sistema.
PREFIJO_CARPETA = "transpilador-tutorial-"

PALABRAS_SALTAR = {
    "saltar", "salta", "saltalo", "saltar paso", "salta paso", "saltar este paso",
    "salta este paso", "siguiente", "siguiente paso", "pasar", "paso", "skip", "next",
}
PALABRAS_FIN = set(PALABRAS_SALIR) | {
    "salir del tutorial", "terminar tutorial", "terminar el tutorial", "dejar el tutorial",
    "cerrar tutorial", "cerrar el tutorial", "acabar", "fin", "parar",
}
PALABRAS_PISTA = {
    "no se", "no lo se", "que escribo", "que hago", "que tengo que hacer",
    "que tengo que escribir", "solucion", "dame una pista",
}
_PRIMERAS_PISTA = {"pista", "ayuda", "ayudame", "help"}

# «cómo borro una carpeta»: la consola contesta con frases en español, sin hacer nada.
_RE_PREGUNTA = re.compile(r"como(?:\s|$)")

_EDITOR = "Eso abriría un editor de texto; en este paso no hace falta."
#: Consejos para cuando la frase se convierte en algo que no toca, por la
#: primera palabra del comando (clave interna: el mensaje no la nombra).
CONSEJOS_GENERALES: Dict[str, str] = {
    "sudo": "No hace falta ser administrador: en la carpeta de prácticas todo es tuyo.",
    "nano": _EDITOR,
    "vi": _EDITOR,
    "vim": _EDITOR,
    "nvim": _EDITOR,
}

_NO_ENTENDIDO = "No he entendido esa frase."
_NO_TOCA = "Eso no es lo que toca ahora."

# Respuestas especiales de una línea.
_OTRA, _SALTAR, _SALIR = "otra", "saltar", "salir"


def partir_comando(comando: str) -> Tuple[List[str], List[str]]:
    """Separa un comando sencillo en palabras y destinos de redirección.

    ``echo hola > a.txt`` → ``(["echo", "hola"], ["a.txt"])``. Lanza
    ``ValueError`` (con el motivo en español, sin código) si hay varias
    órdenes seguidas, paréntesis sueltos o comillas sin cerrar.
    """
    una_sola = "En el tutorial, pide una sola cosa cada vez."
    if "\n" in comando or "`" in comando or "$(" in comando:
        raise ValueError(una_sola)
    lexer = shlex.shlex(comando, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError:
        raise ValueError("Te falta cerrar unas comillas.") from None
    palabras: List[str] = []
    destinos: List[str] = []
    redireccion = False
    for token in tokens:
        if token and all(c in "();<>|&" for c in token):
            if "(" in token or ")" in token:
                raise ValueError("Si el texto lleva paréntesis, ponlo entre comillas.")
            if any(c in ";|" for c in token) or token in ("&", "&&"):
                raise ValueError(una_sola)
            redireccion = True  # escribir en un archivo: lo siguiente es el archivo
            continue
        if redireccion:
            destinos.append(token)
            redireccion = False
        else:
            palabras.append(token)
    return palabras, destinos


@dataclass
class Paso:
    """Un paso del tutorial. Todo lo que se enseña está en español.

    :param frases: formas de decirlo en español, por orden de preferencia. Se
        sugiere la primera que entiendan las reglas (si ninguna, la primera).
    :param bash: el mismo paso hecho a mano. Es un dato interno (lo usan las
        pruebas): nunca se enseña.
    :param programas: primeras palabras de comando que valen en este paso
        (para corregir; tampoco se enseñan).
    :param python: el paso se hace con ``python_`` (programar en español).
    :param carpeta: dónde empieza el paso, relativa a la carpeta de prácticas.
    :param objetivo: archivo o carpeta (relativo a la de prácticas) con el que
        hay que trabajar; ``""`` es la propia carpeta de prácticas.
    :param solo_objetivo: no se puede tocar nada más (para borrar).
    :param comprobar: ¿ha salido bien? (después de hacerlo).
    :param hacer: lo que hace el tutorial si te saltas el paso, para que los
        siguientes funcionen.
    :param otras: consejos para cuando la frase hace otra cosa, por la primera
        palabra del comando en que se convierte. No nombran ningún comando.
    :param resumen: para qué sirve, en la tabla final (junto a la frase).
    """

    titulo: str
    explicacion: List[str]
    frases: Tuple[str, ...]
    bash: str
    exito: str
    resumen: str
    programas: Tuple[str, ...] = ()
    python: bool = False
    carpeta: str = ""
    objetivo: Optional[str] = None
    solo_objetivo: bool = False
    pista_objetivo: str = ""
    pista_fallo: str = ""
    comprobar: Optional[Callable[["Tutorial"], bool]] = None
    hacer: Optional[Callable[["Tutorial"], None]] = None
    otras: Dict[str, str] = field(default_factory=dict)


@dataclass
class _Revision:
    """Resultado de corregir una línea: ``problema`` es None si está bien."""

    problema: Optional[str] = None
    programa: str = ""


# ---------------------------------------------------------------------------
# Lo que comprueba (y hace, si te lo saltas) cada paso
# ---------------------------------------------------------------------------

#: El programa en español que se escribe en el tutorial.
PROGRAMA = "muestra hola"


def _existe_proyectos(t: "Tutorial") -> bool:
    return os.path.isdir(t.ruta("proyectos"))


def _crear_proyectos(t: "Tutorial") -> None:
    os.makedirs(t.ruta("proyectos"), exist_ok=True)


def _dentro_de_proyectos(t: "Tutorial") -> bool:
    return t.esta_en("proyectos")


def _entrar_en_proyectos(t: "Tutorial") -> None:
    _crear_proyectos(t)
    t.ir_a(t.ruta("proyectos"))


def _existe_hola(t: "Tutorial") -> bool:
    return os.path.isfile(t.ruta("proyectos", "hola.es"))


def _crear_hola(t: "Tutorial") -> None:
    _crear_proyectos(t)
    with open(t.ruta("proyectos", "hola.es"), "a", encoding="utf-8"):
        pass


def _hola_tiene_programa(t: "Tutorial") -> bool:
    """hola.es tiene un programa en español que muestra algo («muestra hola»)."""
    try:
        with open(t.ruta("proyectos", "hola.es"), encoding="utf-8", errors="replace") as archivo:
            texto = archivo.read()
    except OSError:
        return False
    if not texto.strip():
        return False
    try:  # como al ejecutarlo: un traductor nuevo, sin las variables de la consola
        codigo = Traductor().traducir(texto).codigo
    except Exception:  # noqa: BLE001 - ErrorEspanol si no se entiende; nada debe parar el tutorial
        return False
    return re.search(r"^\s*print\s*\(", codigo, re.MULTILINE) is not None


def _escribir_programa(t: "Tutorial") -> None:
    _crear_proyectos(t)
    with open(t.ruta("proyectos", "hola.es"), "w", encoding="utf-8") as archivo:
        archivo.write(PROGRAMA + "\n")


def _en_practicas(t: "Tutorial") -> bool:
    return t.esta_en("")


def _volver_a_practicas(t: "Tutorial") -> None:
    t.ir_a(t.ruta())


def _proyectos_borrada(t: "Tutorial") -> bool:
    return not os.path.lexists(t.ruta("proyectos"))


def _borrar_proyectos(t: "Tutorial") -> None:
    shutil.rmtree(t.ruta("proyectos"), ignore_errors=True)


PASOS: List[Paso] = [
    Paso(
        titulo="¿Dónde estoy?",
        explicacion=[
            "La terminal siempre está dentro de una carpeta, igual que una ventana del explorador "
            "de archivos: lo que pidas se hace ahí.",
            "Pregúntale en cuál estás.",
        ],
        frases=("dónde estoy", "en qué carpeta estoy"),
        bash="pwd",
        programas=("pwd",),
        exito="Esa es la ruta de la carpeta en la que estás: cada nombre es una carpeta que está "
        "dentro de la anterior. Ahora mismo estás en la carpeta de prácticas.",
        resumen="dice en qué carpeta estás",
        otras={
            "ls": "Eso enseña lo que hay en la carpeta, pero no dice dónde estás.",
            "cd": "Eso sirve para cambiar de carpeta; ahora solo queremos saber dónde estás.",
        },
        pista_fallo="No ha funcionado. Inténtalo otra vez.",
    ),
    Paso(
        titulo="Ver lo que hay",
        explicacion=[
            "Dentro de una carpeta puede haber archivos (textos, fotos, programas...) y otras carpetas.",
            "Mira qué hay aquí dentro.",
        ],
        frases=("ver archivos", "qué hay aquí"),
        bash="ls",
        programas=("ls", "dir"),
        exito="Hay una carpeta (fotos) y un archivo (notas.txt) que he puesto para practicar.",
        resumen="muestra lo que hay aquí",
        otras={
            "pwd": "Eso dice dónde estás; ahora queremos ver qué hay.",
            "cat": "Eso enseña lo que hay dentro de un archivo, no lo que hay en la carpeta.",
        },
        pista_fallo="No ha funcionado. Inténtalo otra vez.",
    ),
    Paso(
        titulo="Crear una carpeta",
        explicacion=[
            "Las carpetas sirven para tener las cosas ordenadas.",
            "Crea una llamada proyectos para guardar tus programas.",
        ],
        frases=(
            "crear carpeta proyectos",
            "crea la carpeta proyectos",
            "crear una carpeta llamada proyectos",
            "nueva carpeta proyectos",
        ),
        bash="mkdir proyectos",
        programas=("mkdir",),
        objetivo="proyectos",
        pista_objetivo="Casi: la carpeta se tiene que llamar proyectos.",
        comprobar=_existe_proyectos,
        hacer=_crear_proyectos,
        exito="Ya existe la carpeta proyectos. Si vuelves a mirar lo que hay, saldrá junto a fotos.",
        resumen="crea una carpeta",
        otras={
            "touch": "Eso crea un archivo, no una carpeta.",
            "cd": "Antes de entrar en una carpeta hay que crearla.",
        },
        pista_fallo="La carpeta proyectos no se ha creado. Inténtalo otra vez.",
    ),
    Paso(
        titulo="Entrar en una carpeta",
        explicacion=[
            "Para trabajar dentro de una carpeta, primero hay que entrar en ella.",
            "Entra en la que acabas de crear.",
        ],
        frases=("entrar en proyectos", "ve a la carpeta proyectos"),
        bash="cd proyectos",
        programas=("cd",),
        objetivo="proyectos",
        pista_objetivo="Casi: hay que entrar en la carpeta proyectos.",
        comprobar=_dentro_de_proyectos,
        hacer=_entrar_en_proyectos,
        exito="Fíjate en lo que sale justo antes de donde escribes: ahora acaba en proyectos. Ahí "
        "ves siempre en qué carpeta estás.",
        resumen="entra en una carpeta",
        otras={
            "mkdir": "La carpeta ya existe: ahora toca entrar en ella.",
            "ls": "Eso enseña lo que hay, pero no te mueve de carpeta.",
        },
        pista_fallo="No has entrado en proyectos. Comprueba que el nombre está bien escrito.",
    ),
    Paso(
        titulo="Crear un archivo",
        explicacion=[
            "Los programas se guardan en archivos. Los que se escriben en español terminan en .es.",
            "Crea uno vacío llamado hola.es.",
        ],
        frases=(
            "crear archivo hola.es",
            "crea el archivo hola.es",
            "crear un archivo llamado hola.es",
            "nuevo archivo hola.es",
        ),
        bash="touch hola.es",
        programas=("touch",),
        carpeta="proyectos",
        objetivo="proyectos/hola.es",
        pista_objetivo="Casi: el archivo se tiene que llamar hola.es (con el .es al final).",
        comprobar=_existe_hola,
        hacer=_crear_hola,
        exito="Ya tienes el archivo hola.es, vacío de momento. El final del nombre (.es) dice qué "
        "tipo de archivo es.",
        resumen="crea un archivo vacío",
        otras={
            "mkdir": "Eso crea una carpeta; aquí toca crear un archivo.",
            "cat": "Eso enseña lo que tiene un archivo, pero hola.es todavía no existe.",
        },
        pista_fallo="El archivo hola.es no se ha creado. Inténtalo otra vez.",
    ),
    Paso(
        titulo="Escribir un programa",
        explicacion=[
            "Un programa es una lista de órdenes, una por línea. La orden «muestra» enseña en la "
            "pantalla lo que va detrás.",
            "Guarda dentro de hola.es la línea «%s»: será tu primer programa." % PROGRAMA,
        ],
        frases=(
            'escribe "%s" en hola.es' % PROGRAMA,
            "escribe %s en hola.es" % PROGRAMA,
            'guarda "%s" en hola.es' % PROGRAMA,
            "escribe la línea %s en hola.es" % PROGRAMA,
        ),
        bash="echo '%s' > hola.es" % PROGRAMA,
        programas=("echo", "printf"),
        carpeta="proyectos",
        objetivo="proyectos/hola.es",
        pista_objetivo="Casi: hay que escribirlo dentro de hola.es.",
        comprobar=_hola_tiene_programa,
        hacer=_escribir_programa,
        exito="Tu archivo hola.es ya tiene su primera línea. Ojo: escribir en un archivo "
        "sustituye lo que tenía; para poner otra línea debajo, se dice «añade muestra adiós a "
        "hola.es».",
        resumen="escribe en un archivo",
        otras={
            "cat": "Eso enseña lo que tiene el archivo; primero hay que escribir en él.",
            "touch": "El archivo hola.es ya existe; ahora toca escribir dentro.",
        },
        pista_fallo="El archivo hola.es todavía no tiene el programa: dentro tiene que quedar "
        "la línea «%s». Si te pregunto antes de sustituir lo que tenía, responde s." % PROGRAMA,
    ),
    Paso(
        titulo="Ver lo que tiene un archivo",
        explicacion=[
            "Para leer un archivo de texto no hace falta abrirlo: la terminal te lo enseña aquí mismo.",
            "Comprueba que la línea se ha guardado: mira lo que hay dentro de hola.es.",
        ],
        frases=(
            "ver el contenido de hola.es",
            "muestra el contenido de hola.es",
            "leer hola.es",
            "ver hola.es",
        ),
        bash="cat hola.es",
        programas=("cat", "less", "more", "head", "tail"),
        carpeta="proyectos",
        objetivo="proyectos/hola.es",
        pista_objetivo="Casi: el archivo que hay que mirar es hola.es.",
        exito="Ahí está tu programa: una sola línea, tal y como la escribiste.",
        resumen="enseña lo que tiene un archivo",
        otras={
            "nano": "Eso abriría el archivo para cambiarlo; ahora solo queremos mirarlo.",
            "transpilador": "Primero mira lo que tiene; ejecutarlo es el siguiente paso.",
            "ls": "Eso enseña qué archivos hay, no lo que tienen dentro.",
            "echo": "Eso escribe un texto; ahora toca mirar lo que ya tiene hola.es.",
        },
        pista_fallo="No he podido enseñar hola.es. Inténtalo otra vez.",
    ),
    Paso(
        titulo="Ejecutar el programa",
        explicacion=[
            "¡Ya tienes un programa escrito en español! Ejecutarlo es pedir que haga lo que dice.",
            "Ejecútalo.",
        ],
        frases=("ejecuta hola.es", "ejecutar hola.es"),
        bash="transpilador hola.es",
        programas=("transpilador",),
        carpeta="proyectos",
        objetivo="proyectos/hola.es",
        pista_objetivo="Casi: el programa que hay que ejecutar es hola.es.",
        exito="Tu programa ha hecho lo que dice su línea: enseñar el texto en la pantalla. Así se "
        "ejecuta cualquier programa escrito en español.",
        resumen="ejecuta un programa en español",
        otras={
            "cat": "Eso solo enseña lo que tiene; ahora queremos que haga lo que dice.",
            "nano": "Eso abriría el archivo para cambiarlo; ahora queremos que haga lo que dice.",
        },
        pista_fallo="El programa no ha funcionado. Mira el mensaje de arriba: si hace falta, "
        "vuelve a escribir la línea en hola.es, o escribe saltar.",
    ),
    Paso(
        titulo="Programar sin archivos",
        explicacion=[
            "Para probar una orden suelta no hace falta un archivo: empieza la línea con python_ "
            "(todo junto) y escribe detrás, en español, lo que quieres que haga.",
            "Prueba a mostrar hola así.",
        ],
        frases=("python_" + PROGRAMA, "python_imprime hola", "python_escribe hola"),
        bash="python_" + PROGRAMA,
        python=True,
        carpeta="proyectos",
        exito="Se ha hecho al momento. Si escribes solo python_, entras en el modo Python y ya no "
        "hace falta ponerlo en cada línea; con 'salir' vuelves.",
        resumen="programa sin crear archivos",
        pista_fallo="No ha funcionado. Inténtalo otra vez.",
    ),
    Paso(
        titulo="Volver atrás",
        explicacion=[
            "Cada carpeta está dentro de otra, como cajas dentro de cajas: proyectos está dentro "
            "de la carpeta de prácticas.",
            "Sal de proyectos y vuelve a la carpeta de arriba.",
        ],
        frases=("volver atrás", "salir de la carpeta", "subir a la carpeta de arriba"),
        bash="cd ..",
        programas=("cd",),
        carpeta="proyectos",
        objetivo="",
        pista_objetivo="Casi: hay que volver a la carpeta de arriba, la que contiene a proyectos.",
        comprobar=_en_practicas,
        hacer=_volver_a_practicas,
        exito="Has vuelto a la carpeta de prácticas, la que contiene a proyectos.",
        resumen="sube a la carpeta de arriba",
        otras={"ls": "Eso enseña lo que hay, pero no te mueve de carpeta."},
        pista_fallo="Sigues sin estar en la carpeta de arriba. Inténtalo otra vez.",
    ),
    Paso(
        titulo="Borrar (con cuidado)",
        explicacion=[
            "En la terminal no hay papelera: lo que se borra desaparece para siempre.",
            "Por eso, antes de borrar te pregunto. Borra la carpeta proyectos y, cuando te "
            "pregunte, responde s.",
        ],
        frases=(
            "borrar la carpeta proyectos",
            "borra la carpeta proyectos",
            "eliminar la carpeta proyectos",
            "borrar proyectos",
        ),
        bash="rm -r proyectos",
        programas=("rm",),
        objetivo="proyectos",
        solo_objetivo=True,
        pista_objetivo="Para que no borres nada por error, aquí solo vale borrar la carpeta proyectos.",
        comprobar=_proyectos_borrada,
        hacer=_borrar_proyectos,
        exito="La carpeta proyectos ya no existe, ni nada de lo que tenía dentro. Antes de borrar "
        "algo de verdad, mira bien qué es.",
        resumen="borra una carpeta para siempre",
        otras={"rmdir": "Eso solo borra carpetas vacías, y proyectos tiene hola.es dentro."},
        pista_fallo="La carpeta proyectos sigue ahí. Si te pregunto, responde s para confirmar.",
    ),
]


# ---------------------------------------------------------------------------
# El tutorial
# ---------------------------------------------------------------------------


class Tutorial:
    """Lleva al usuario por :data:`PASOS` dentro de una carpeta de prácticas."""

    def __init__(self, consola, pasos: Optional[List[Paso]] = None, carpeta_base: Optional[str] = None) -> None:
        self.consola = consola
        self.c = consola.c
        self.pasos = list(PASOS if pasos is None else pasos)
        self.carpeta_base = carpeta_base
        self.carpeta: Optional[str] = None  # la carpeta de prácticas
        self.hechos: Set[int] = set()  # números de los pasos conseguidos
        self.saltados: Set[int] = set()
        self.frase: Optional[str] = None  # frase que entienden las reglas en el paso actual
        self.otras_frases: List[str] = []  # otras formas de decirlo que también valen
        self.sugeridas: Dict[int, str] = {}  # número de paso → frase que se sugirió
        self.intentos = 0

    # -- rutas -------------------------------------------------------------
    def ruta(self, *partes: str) -> str:
        """Ruta real de algo dentro de la carpeta de prácticas."""
        if self.carpeta is None:
            raise RuntimeError("La carpeta de prácticas todavía no existe")
        return os.path.realpath(os.path.join(self.carpeta, *partes))

    def esta_en(self, relativa: str) -> bool:
        """True si la carpeta actual es ``relativa`` (dentro de la de prácticas)."""
        try:  # samefile: también con enlaces y con discos que no distinguen mayúsculas
            return os.path.samefile(self.consola.ctx.cwd, self.ruta(relativa))
        except OSError:
            return False

    def ir_a(self, ruta: str) -> int:
        """Cambia de carpeta como lo haría la consola."""
        cambiar = getattr(self.consola.ejecutor, "cambiar_carpeta", None)
        if cambiar is not None:
            return cambiar(ruta)
        self.consola.ctx.cwd = ruta  # ejecutor de pruebas que no hace nada
        return 0

    def _resolver(self, argumento: str) -> Optional[str]:
        if argumento == "-":  # la carpeta anterior
            anterior = getattr(self.consola.ejecutor, "anterior", None)
            return os.path.realpath(anterior) if anterior else None
        ruta = os.path.expanduser(argumento)
        if "$" in ruta:
            ruta = os.path.expandvars(ruta)
        if not os.path.isabs(ruta):
            ruta = os.path.join(self.consola.ctx.cwd, ruta)
        return os.path.realpath(ruta)

    def _es_objetivo(self, argumento: str, objetivo: str) -> bool:
        ruta = self._resolver(argumento)
        if ruta is None:
            return False
        esperada = self.ruta(objetivo)
        # Sin distinguir mayúsculas ni tildes: si no existe así, ya avisará la consola.
        return ruta == esperada or normalizar(ruta) == normalizar(esperada)

    def _corta(self, ruta: str) -> str:
        home = (self.consola.ctx.home or "").rstrip("/")
        if home and (ruta == home or ruta.startswith(home + "/")):
            return "~" + ruta[len(home):]
        return ruta

    # -- corregir una línea ------------------------------------------------
    def revisar(self, linea: str, paso: Paso) -> _Revision:
        """Mira, sin hacer nada, si ``linea`` hace lo que pide ``paso``.

        Los mensajes que devuelve están en español y no nombran comandos.
        """
        texto = linea.strip()
        minus = texto.lower()
        prefijo_python = next((p for p in PREFIJOS_PYTHON if minus.startswith(p)), "")
        if paso.python:
            return self._revisar_python(texto, prefijo_python)
        if prefijo_python:
            return _Revision("python_ sirve para programar. En este paso no hace falta: dilo en español, sin python_.")

        prefijo_bash = next((p for p in PREFIJOS_BASH if minus.startswith(p)), "")
        if prefijo_bash:
            comando = texto[len(prefijo_bash):].strip()
        else:
            try:
                coincidencia = self.consola.traducir(texto)
            except ErrorTraduccion as error:
                return _Revision(str(error))
            if coincidencia is not None:
                comando = coincidencia.comando
            elif parece_bash(texto):
                comando = texto  # quien ya sabe comandos también puede usarlos
            else:
                return _Revision(_NO_ENTENDIDO)

        try:
            palabras, destinos = partir_comando(comando)
        except ValueError as error:
            return _Revision(str(error))
        if not palabras:
            return _Revision(_NO_ENTENDIDO)
        programa = os.path.basename(palabras[0])
        if programa not in paso.programas:
            consejo = paso.otras.get(programa) or CONSEJOS_GENERALES.get(programa) or _NO_TOCA
            return _Revision(consejo, programa)

        if paso.objetivo is not None:
            argumentos = [a for a in palabras[1:] if a == "-" or not a.startswith("-")]
            usados = [a for a in argumentos + destinos if self._es_objetivo(a, paso.objetivo)]
            if not usados or (paso.solo_objetivo and (destinos or len(usados) != len(argumentos))):
                return _Revision(paso.pista_objetivo or "Casi, pero no es ahí.", programa)
        return _Revision(None, programa)

    def _revisar_python(self, texto: str, prefijo: str) -> _Revision:
        """Los pasos de programar: una línea en español, después de python_, que muestre algo."""
        if not prefijo:
            return _Revision("Para programar al momento, empieza la línea con python_ (todo junto, sin espacio).")
        resto = quitar_parentesis(texto[len(prefijo):])
        if not resto:
            return _Revision("Escribe la frase en la misma línea, justo después de python_.")
        try:
            traduccion = self.consola.python.traducir(resto)
        except ErrorEspanol as error:
            return _Revision("\n".join(error.lineas()))
        if traduccion.pendiente or traduccion.abiertos:
            return _Revision("En este paso basta con una sola línea que muestre un texto.")
        if not re.match(r"\s*print\s*\(", traduccion.codigo):
            return _Revision("Eso no muestra nada en la pantalla. En este paso toca mostrar un texto.")
        return _Revision(None, "python_")

    def _frases_validas(self, paso: Paso) -> List[str]:
        """Las frases del paso que las reglas de ahora entienden bien, por orden."""
        validas = []
        for frase in paso.frases:
            try:
                if self.revisar(frase, paso).problema is None:
                    validas.append(frase)
            except Exception:  # noqa: BLE001 - una regla rota no debe parar el tutorial
                continue
        return validas

    def _sugerida(self, paso: Paso) -> str:
        """La frase que se sugiere: siempre en español, aunque las reglas no la entiendan."""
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
        e(self.c.pintar("═══ Tutorial: tus primeros pasos en la terminal ═══", "negrita", "verde"))
        for linea in self._parrafo(
            "Vamos a trabajar en una carpeta de prácticas que se borra al terminar, así que no "
            "puedes romper nada. En cada paso te cuento una idea y te sugiero una frase en "
            "español: escríbela tal cual o dilo a tu manera.",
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
        return self.c.prompt("[%d/%d] " % (numero, len(self.pasos)), "amarillo") + self.consola.prompt()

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
        ancho = max((len(f) for f in frases), default=0)
        for numero, (paso, frase) in enumerate(zip(self.pasos, frases), 1):
            marca = c.verde("✔") if numero in self.hechos else c.gris("–")
            e("  %s %s  %s" % (marca, c.cian(frase.ljust(ancho)), paso.resumen))
        if self.saltados:
            self.consola.nota("  (Los que tienen – te los has saltado. Escribe 'tutorial' cuando quieras para repetirlos.)")
        e("")
        e("Ya sabes moverte por la terminal en español. Y hay mucho más:")
        for orden, texto in (
            ("ayuda", "todo lo que entiendo, por temas"),
            ("cómo borro una carpeta", "te digo cómo se pide cualquier cosa"),
            ("ayuda python", "cómo programar en español con python_"),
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
    def _asegurar_carpeta(self, paso: Paso) -> None:
        """Deja al usuario en la carpeta donde empieza el paso."""
        if self.esta_en(paso.carpeta):
            return
        destino = self.ruta(paso.carpeta)
        os.makedirs(destino, exist_ok=True)
        self.consola.nota("  (Te llevo a %s para seguir con el tutorial.)" % self._corta(destino))
        self.ir_a(destino)

    def _atender(self, linea: str, paso: Paso) -> Optional[str]:
        """Respuestas especiales: saltar, salir, pista, preguntas... None si no es ninguna."""
        texto = linea.strip()
        if texto in ("?", "¿?"):
            self._pista(paso)
            return _OTRA
        n = " ".join(preparar(texto).normalizado.split())
        if not n:  # línea vacía o solo cortesía ("ok", "hola"...)
            self.consola.nota("  Escribe: %s   ('pista' si te atascas)" % self._sugerida(paso))
            return _OTRA
        if n in PALABRAS_FIN:
            return _SALIR
        if n in PALABRAS_SALTAR:
            return _SALTAR
        if n in PALABRAS_PISTA or n.split()[0] in _PRIMERAS_PISTA:
            self._pista(paso)
            return _OTRA
        if n in PALABRAS_TUTORIAL:
            self.consola.nota("  Ya estás en el tutorial. Escribe 'salir' para dejarlo.")
            return _OTRA
        if n in PALABRAS_HISTORIAL:
            self.consola.historial()
            return _OTRA
        if _RE_PREGUNTA.match(n) and self._es_pregunta(texto):
            self.consola.procesar(texto)  # contesta con frases en español, sin hacer nada
            return _OTRA
        return None

    def _es_pregunta(self, texto: str) -> bool:
        """True si la consola tomaría ``texto`` como pregunta y no como orden."""
        if parece_bash(texto):
            return False
        try:
            return self.consola.traducir(texto) is None
        except ErrorTraduccion:
            return False

    def _intentar(self, linea: str, paso: Paso) -> bool:
        revision = self.revisar(linea, paso)
        if revision.problema is not None:
            self._aconsejar(revision.problema, paso)
            return False
        if revision.programa in ("less", "more"):
            self.consola.nota("  (Es un visor: escribe q para salir de él.)")
        codigo = self.consola.procesar(linea)
        if codigo == 0 and (paso.comprobar is None or paso.comprobar(self)):
            return True
        self._aconsejar(paso.pista_fallo or "No ha salido bien. Inténtalo otra vez.", paso)
        return False

    def _saltar(self, numero: int, paso: Paso) -> None:
        self.saltados.add(numero)
        if paso.hacer is not None:
            paso.hacer(self)
            self.consola.nota("  Paso saltado. Lo he hecho yo por ti.")
        else:
            self.consola.nota("  Paso saltado.")

    def _hacer_paso(self, numero: int, paso: Paso) -> bool:
        """Hace un paso. Devuelve False si el usuario quiere dejar el tutorial."""
        self._asegurar_carpeta(paso)
        validas = self._frases_validas(paso)
        self.frase = validas[0] if validas else None
        self.otras_frases = validas[1:]
        self.sugeridas[numero] = self._sugerida(paso)
        self.intentos = 0
        self._mostrar(numero, paso)
        while True:
            self._asegurar_carpeta(paso)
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
    def _guardar_estado(self) -> None:
        consola = self.consola
        self._cwd = consola.ctx.cwd
        try:
            self._cwd_proceso = os.getcwd()
        except OSError:
            self._cwd_proceso = ""
        self._anterior = getattr(consola.ejecutor, "anterior", None)
        self._oldpwd = os.environ.get("OLDPWD")
        self._modo = consola.modo
        consola.modo = "bash"  # el tutorial empieza en la terminal normal, no en el modo Python

    def _crear_carpeta(self) -> bool:
        try:
            carpeta = tempfile.mkdtemp(prefix=PREFIJO_CARPETA, dir=self.carpeta_base)
        except OSError as error:
            self.consola.error("No puedo crear la carpeta de prácticas: %s" % (error.strerror or error))
            return False
        self.carpeta = os.path.realpath(carpeta)
        try:  # algo que ver al mirar lo que hay
            os.mkdir(self.ruta("fotos"))
            with open(self.ruta("notas.txt"), "w", encoding="utf-8") as archivo:
                archivo.write("Esto es un archivo de prueba del tutorial.\n")
        except OSError:
            pass
        if self.ir_a(self.carpeta) != 0:
            self.consola.error("No puedo entrar en la carpeta de prácticas.")
            return False
        return True

    def _limpiar(self) -> None:
        consola = self.consola
        try:
            if self.carpeta is not None:
                self._volver()
                shutil.rmtree(self.carpeta, ignore_errors=True)
                consola.nota("(Carpeta de prácticas borrada. Estás otra vez en %s)" % self._corta(consola.ctx.cwd))
        finally:
            consola.modo = self._modo

    def _volver(self) -> None:
        """Vuelve a la carpeta donde estaba el usuario antes del tutorial."""
        consola = self.consola
        if not (os.path.isdir(self._cwd) and self.ir_a(self._cwd) == 0):
            # Ya no existe: se deja como estaba (la consola avisará en la
            # siguiente orden), pero el proceso sale de la carpeta de prácticas.
            consola.ctx.cwd = self._cwd
            for ruta in (self._cwd_proceso, consola.ctx.home, os.sep):
                if ruta and os.path.isdir(ruta):
                    try:
                        os.chdir(ruta)
                        break
                    except OSError:
                        continue
        if hasattr(consola.ejecutor, "anterior"):
            consola.ejecutor.anterior = self._anterior
        if self._oldpwd is None:
            os.environ.pop("OLDPWD", None)
        else:
            os.environ["OLDPWD"] = self._oldpwd

    # -- todo junto ----------------------------------------------------------
    def ejecutar(self) -> int:
        """Hace el tutorial completo. Devuelve 0 (1 si no se pudo empezar)."""
        self._guardar_estado()
        try:
            if not self._crear_carpeta():
                return 1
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


def ejecutar_tutorial(consola) -> int:
    """Guía al usuario por los primeros pasos. Devuelve 0 al terminar."""
    return Tutorial(consola).ejecutar()
