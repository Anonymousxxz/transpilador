"""De una descripción libre a un programa en español telegráfico.

«un programa que pida dos números y muestre la suma» se convierte, trozo a
trozo, en líneas que el traductor entiende enteras::

    pide el primer número como número
    pide el segundo número como número
    suma vale primer número más segundo número
    muestra "La suma es" suma

No se inventa nada: cada trozo de la descripción tiene que convertirse en
líneas que se traducen sin una sola palabra desconocida. Si un trozo no se
entiende, se dice cuál y no se crea nada a medias.

Cómo se lee una descripción:

1. Se parte en trozos por las comas, «y luego», «después»... y por cada «y»
   que va delante de un verbo («pida el nombre *y salude*»).
2. El verbo de cada trozo se pasa a la forma de las órdenes: «muestre»,
   «mostrar» y «muéstrame» son «muestra»; «pida» es «pide».
3. Cada trozo se convierte con reglas que saben lo que se ha pedido antes
   (si hay dos números, «la suma» es la suma de esos dos).
4. Lo que ninguna regla conoce se prueba tal cual con el traductor.
"""

from __future__ import annotations

import ast
import builtins
import re
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Set, Tuple

from ..normalizar import normalizar, orden_de
from ..python_es import ErrorEspanol, Traductor
from ..python_es.programa import Traduccion
from .catalogo import cifras, llano

__all__ = ["Descripcion", "describir", "verbo_de"]


@dataclass
class Descripcion:
    """Lo que ha salido de una descripción."""

    #: El programa en español telegráfico (vacío si no se ha entendido nada).
    lineas: List[str] = field(default_factory=list)
    #: Los trozos de la descripción que no se han entendido (tal como se escribieron).
    no_entendido: List[str] = field(default_factory=list)
    #: Un nombre de archivo que encaja con lo que hace («saludo», «suma»...).
    nombre: str = ""
    traduccion: Optional[Traduccion] = None

    @property
    def entendida(self) -> bool:
        return bool(self.lineas) and not self.no_entendido and self.traduccion is not None


# ----------------------------------------------------------------------
# Los verbos
# ----------------------------------------------------------------------
#: Subjuntivos y formas con pronombre que no salen con las reglas.
_VERBOS_IRREGULARES = {
    "diga": "di", "dime": "di", "dile": "di", "dinos": "di", "decir": "di",
    "haga": "haz", "hazme": "haz", "hacer": "haz",
    "ponga": "pon", "poner": "pon", "salga": "sal", "tenga": "ten", "venga": "ven", "vaya": "ve",
    "oiga": "oye", "traiga": "trae", "caiga": "cae",
    "despidete": "despide", "despidase": "despide", "despedirse": "despide", "despedir": "despide",
    "saludar": "saluda", "dar": "da", "de": "", "sea": "", "este": "", "esta": "",
}

#: Los verbos que pueden empezar un trozo (en la forma de las órdenes, sin tildes).
_VERBOS = set(
    """muestra di ensena imprime escribe saca pon da devuelve calcula indica informa avisa responde contesta
    anuncia dime pide pregunta solicita lee recoge introduce toma coge captura saluda despide suma resta
    multiplica divide compara cuenta repite espera crea borra elimina guarda copia mueve renombra busca ordena
    entra ejecuta dibuja juega lanza tira elige comprueba convierte descarga comprime genera termina acaba
    para sal anade quita cambia abre cierra haz vuelve empieza comienza inicia lista enumera recorre limpia
    vacia mezcla invierte redondea apunta anota mira ve analiza escanea revisa detecta averigua realiza efectua
    obten resuelve pasa halla aplica""".split()
)

#: Palabras que nunca son el verbo de un trozo aunque lo parezcan («una» → «une»).
_NO_SON_VERBOS = set(
    """a al de del el la los las lo le les un una uno unos unas en con por para sin sobre entre desde hasta
    como cuando donde que cual cuales quien es son esta estan era hay si no y o u e mas menos mi mis tu tus su
    sus se me te nos cada todo toda todos todas otra otro otros otras mismo misma ese esa eso este esta esto
    nada algo numero numeros nombre nombres edad hora fecha tabla lista dato datos vez veces luego despues
    entonces ademas tambien solo siempre nunca bien mal""".split()
)

_PRONOMBRES_PEGADOS = ("melo", "mela", "melos", "melas", "selo", "sela", "selos", "selas", "telo", "tela",
                       "me", "te", "le", "les", "lo", "la", "los", "las", "nos", "se")


def _candidatos_de_verbo(palabra: str) -> List[str]:
    w = llano(palabra)
    if not w or not w.isalpha():
        return []
    formas = [w]
    for pronombre in _PRONOMBRES_PEGADOS:
        if w.endswith(pronombre) and len(w) - len(pronombre) >= 2:
            formas.append(w[: -len(pronombre)])
    candidatos: List[str] = []
    for forma in formas:
        if forma in _VERBOS_IRREGULARES:
            candidatos.append(_VERBOS_IRREGULARES[forma])
            continue
        candidatos.append(forma)
        if forma.endswith(("ar", "er", "ir")):
            candidatos.append(orden_de(forma))
        if forma.endswith("que"):
            candidatos.append(forma[:-3] + "ca")
        if forma.endswith("gue"):
            candidatos.append(forma[:-3] + "ga")
        if forma.endswith("ce"):
            candidatos.append(forma[:-2] + "za")
        if forma.endswith("zca"):
            candidatos.append(forma[:-3] + "ce")
        if forma.endswith("ja"):
            candidatos.append(forma[:-2] + "ge")
        if forma.endswith("e"):
            candidatos.append(forma[:-1] + "a")
        if forma.endswith("a"):
            candidatos.append(forma[:-1] + "e")
    return [c for c in candidatos if c]


def verbo_de(palabra: str) -> str:
    """La orden que es esa palabra («muestre», «mostrar», «muéstrame» → «muestra»); vacío si no es un verbo."""
    if llano(palabra) in _NO_SON_VERBOS:
        return ""
    for candidato in _candidatos_de_verbo(palabra):
        if candidato in _VERBOS:
            return candidato
    return ""


# ----------------------------------------------------------------------
# Partir la descripción en trozos
# ----------------------------------------------------------------------
_RE_COMILLAS = re.compile(r"\"[^\"]*\"|«[^»]*»|“[^”]*”|'[^']*'")
_MARCA = "zqz%dzqz"
_RE_MARCA = re.compile(r"zqz(\d+)zqz")

_NEXOS = r"(?:luego|despues|después|entonces|finalmente|al final|por ultimo|por último|a continuacion|a continuación)"
_RE_SEPARADOR = re.compile(
    r"\s*(?:;|,|\.\s|:\s)\s*(?:y\s+)?(?:%s\s*,?\s*)?" % _NEXOS
    + r"|\s+y\s+%s\s*,?\s+" % _NEXOS
    + r"|\s+(?:y\s+)?(?:luego|despues|después|finalmente|al final|por ultimo|por último)\s*,?\s+",
    re.IGNORECASE,
)
#: Lo que sobra al principio de un trozo: «que», «para», «el cual»...
_RE_INICIO_TROZO = re.compile(
    r"^(?:(?:y|e|que|para que|para|el cual|la cual|donde|en el que|en la que|con el que|con la que|tambien|también"
    r"|ademas|además|primero|lo primero|al principio|al empezar|nada mas empezar|y que|despues de eso|tras eso)\s+)+",
    re.IGNORECASE,
)
#: Quién hace lo que se dice: «que el usuario escriba su nombre» es «que pida su nombre».
_RE_USUARIO = re.compile(
    r"^(?:(?:el|la) (?:usuario|usuaria|persona|jugador|jugadora|cliente)|alguien|yo|tu|tú)\s+"
    r"(?:escriba|introduzca|meta|ponga|diga|teclee|elija|de|dé|indique|escribo|introduzco|meto|pongo|digo|"
    r"escribes|introduces|metes|pones|dices)\s+",
    re.IGNORECASE,
)


@dataclass
class _Trozo:
    original: str
    verbo: str = ""
    resto: str = ""
    #: «y *lo* guarde», «guárda*lo*»: habla de lo de antes (la última variable).
    pronombre: bool = False

    @property
    def n(self) -> str:
        return llano(cifras(self.resto))


def _proteger(texto: str) -> Tuple[str, List[str]]:
    guardados: List[str] = []

    def guardar(m: "re.Match[str]") -> str:
        guardados.append(m.group(0))
        return _MARCA % (len(guardados) - 1)

    return _RE_COMILLAS.sub(guardar, texto), guardados


def _restaurar(texto: str, guardados: List[str]) -> str:
    return _RE_MARCA.sub(lambda m: guardados[int(m.group(1))], texto)


_PRONOMBRES_SUELTOS = ("lo", "la", "le", "les", "los", "las")


def _partir_por_y(trozo: str) -> List[Tuple[str, bool]]:
    """«pida el nombre y salude» → «pida el nombre», «salude» (solo si después de la «y» viene un verbo).

    Cada parte lleva True si empezaba con un pronombre («y *lo* guarde»), que se quita.
    """
    palabras = trozo.split()
    partes: List[List[str]] = [[]]
    pronombres = [False]
    i = 0
    while i < len(palabras):
        palabra = palabras[i]
        if llano(palabra) in ("y", "e") and partes[-1] and i + 1 < len(palabras):
            j = i + 1
            while j < len(palabras) - 1 and llano(palabras[j]) in ("que", "se", "me", "luego") + _PRONOMBRES_SUELTOS:
                j += 1
            if verbo_de(palabras[j]) or llano(palabras[j]) == "si":
                partes.append([])
                pronombres.append(any(llano(p) in _PRONOMBRES_SUELTOS for p in palabras[i + 1:j]))
                i = j  # «y que la muestre»: el «la» habla de lo de antes
                continue
        partes[-1].append(palabra)
        i += 1
    return [(" ".join(p), pronombre) for p, pronombre in zip(partes, pronombres) if p]


def _lleva_pronombre(palabra: str, verbo: str) -> bool:
    """«guárdalo» (con «guarda»): el verbo lleva pegado un pronombre que habla de lo de antes."""
    w = llano(palabra)
    if w == verbo:
        return False
    return any(w.endswith(p) and len(w) > len(p) + 1 for p in _PRONOMBRES_SUELTOS + ("melo", "mela"))


#: Pronombres que van delante del verbo y no cambian lo que hay que hacer («que *me* diga la hora»).
_CLITICOS = ("me", "te", "nos", "le", "les", "se")


def _trozos(texto: str) -> List[_Trozo]:
    protegido, guardados = _proteger(" ".join(texto.split()))
    trozos: List[_Trozo] = []
    anterior = ""
    for parte in _RE_SEPARADOR.split(protegido):
        for frase, pronombre in _partir_por_y(parte.strip(" .")):
            frase = _RE_INICIO_TROZO.sub("", frase.strip(" ."))
            frase = _RE_USUARIO.sub("pide ", frase)
            palabras = frase.split()
            if len(palabras) > 1 and llano(palabras[0]) in _CLITICOS and verbo_de(palabras[1]):
                frase = " ".join(palabras[1:])  # «que me diga la hora», «que le pida el nombre»
            if not frase:
                continue
            primera, _, resto = frase.partition(" ")
            verbo = verbo_de(primera)
            if verbo:
                anterior = verbo
                pronombre = pronombre or _lleva_pronombre(primera, verbo)
            elif anterior in ("pide", "muestra") and not llano(primera).startswith("si"):
                verbo, resto = anterior, frase  # «pide el nombre, la edad y la ciudad»: sigue pidiendo
            else:
                resto = frase
            trozos.append(_Trozo(_restaurar(frase, guardados), verbo, _restaurar(resto, guardados), pronombre))
    return trozos


# ----------------------------------------------------------------------
# Lo que se sabe mientras se lee: las variables que se han pedido
# ----------------------------------------------------------------------
@dataclass
class _Variable:
    dicho: str  # como se nombra en el programa: «primer número», «edad»
    numero: bool
    #: True si es algo que se ha pedido (False si es un resultado: «suma», «doble»).
    pedida: bool = True

    @property
    def clave(self) -> str:
        return llano(self.dicho)


@dataclass
class _Contexto:
    variables: List[_Variable] = field(default_factory=list)
    nombre: str = ""

    def numeros(self) -> List[_Variable]:
        """Los números que se han pedido (no los resultados de las cuentas)."""
        return [v for v in self.variables if v.numero and v.pedida]

    def textos(self) -> List[_Variable]:
        return [v for v in self.variables if not v.numero]

    def buscar(self, n: str) -> Optional[_Variable]:
        """La variable que nombra el texto (la última pedida si nombra varias)."""
        for variable in reversed(self.variables):
            if re.search(r"(?<!\w)%s(?!\w)" % re.escape(variable.clave), n):
                return variable
        return None

    def sugerir(self, nombre: str) -> None:
        if not self.nombre:
            self.nombre = nombre

    def libre(self, nombre: str) -> str:
        """Un nombre de variable que todavía no se usa («suma», «suma_2»...)."""
        usados = {v.clave for v in self.variables}
        candidato, i = nombre, 2
        while candidato in usados:
            candidato, i = "%s %d" % (nombre, i), i + 1
        return candidato


# ----------------------------------------------------------------------
# Comprobar con el traductor
# ----------------------------------------------------------------------
def _entiende(lineas: List[str]) -> Optional[Traduccion]:
    """La traducción del programa si se entiende entero (ni una palabra desconocida), o None."""
    if not lineas:
        return None
    try:
        traduccion = Traductor().traducir("\n".join(lineas))
    except ErrorEspanol:
        return None
    except Exception:  # noqa: BLE001 - una frase rara no puede tirar la consola
        return None
    if traduccion.desconocidas or traduccion.pendiente or traduccion.abiertos or not traduccion.codigo.strip():
        return None
    try:
        arbol = ast.parse(traduccion.codigo)
    except SyntaxError:
        return None
    if _sin_definir(arbol):
        return None  # «vuele» a secas: se ha tomado como el nombre de algo que no existe
    return traduccion


def _sin_definir(arbol: ast.AST) -> Set[str]:
    """Los nombres que el programa usa sin haberlos creado (ni ser de Python)."""
    definidos = set(dir(builtins)) | {"_es", "__file__"}
    usados: Set[str] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Name):
            (usados if isinstance(nodo.ctx, ast.Load) else definidos).add(nodo.id)
        elif isinstance(nodo, (ast.Import, ast.ImportFrom)):
            definidos.update((alias.asname or alias.name).split(".")[0] for alias in nodo.names)
        elif isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            definidos.add(nodo.name)
        elif isinstance(nodo, ast.arg):
            definidos.add(nodo.arg)
        elif isinstance(nodo, ast.ExceptHandler) and nodo.name:
            definidos.add(nodo.name)
    return usados - definidos


def _con_mayuscula(texto: str) -> str:
    return texto[:1].upper() + texto[1:]


def _comillas(texto: str) -> str:
    return '"%s"' % texto.replace('"', "'")


def _bloque(cabecera: str, lineas: List[str], final: Optional[List[str]] = None) -> List[str]:
    return [cabecera] + ["    " + linea for linea in lineas + (final or [])] + ["fin"]


# ----------------------------------------------------------------------
# Las reglas
# ----------------------------------------------------------------------
_RE_SI_NO = re.compile(r"(?:y\s+)?(?:si no|sino|en caso contrario|de lo contrario|en otro caso)\b[\s,]*", re.IGNORECASE)
Regla = Callable[[_Trozo, _Contexto, List[str]], Optional[List[str]]]

_ORDINALES = ["primer", "segundo", "tercer", "cuarto", "quinto", "sexto", "septimo", "octavo", "noveno", "decimo"]
_ORDINALES_DICHOS = ["primer", "segundo", "tercer", "cuarto", "quinto", "sexto", "séptimo", "octavo", "noveno", "décimo"]
_ORDINALES_FEMENINOS = ["primera", "segunda", "tercera", "cuarta", "quinta", "sexta", "séptima", "octava", "novena", "décima"]

#: Lo que se pide como número aunque no se diga («pide la edad»).
_NUMERICOS = set(
    """edad anos ano precio cantidad nota altura peso temperatura grados radio lado base ancho largo alto metros
    kilometros kilos euros dolares numero valor importe sueldo salario horas minutos segundos dias meses puntos
    puntuacion total distancia velocidad tiempo nivel porcentaje dinero litros centimetros pulgadas millas
    celsius fahrenheit cantidad unidades""".split()
)
_PIDE_TEXTO = {"palabra": "una palabra", "frase": "una frase", "texto": "un texto"}

#: Verbos que solo enseñan algo: se dicen «muestra» en el programa.
_SOLO_ENSENAN = {"di", "dime", "ensena", "imprime", "indica", "informa", "responde", "contesta", "anuncia", "avisa"}
_SHOW = {"muestra", "di", "ensena", "imprime", "escribe", "saca", "pon", "da", "devuelve", "calcula", "indica",
         "informa", "avisa", "responde", "contesta", "anuncia", "dime", "mira", "averigua", "detecta", "ve"}


#: Lo que puede ir detrás de «pida dos números» sin cambiar nada («enteros», «por teclado»). Si va otra cosa, esa
#: parte no se ha entendido (y se dice), en vez de perderse.
_DE_RELLENO = (
    r"(?: (?:enteros|decimales|reales|positivos|cualesquiera|cualquiera|distintos|diferentes|por teclado|"
    r"por pantalla|al usuario|a la persona|al jugador|del usuario|de la persona|uno detras de otro|de uno en uno))*"
)


def _regla_pedir(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """«pida el nombre», «pida dos números», «pregunte la edad», «pida el nombre y la edad»."""
    if trozo.verbo not in ("pide", "pregunta", "solicita", "lee", "recoge", "introduce", "toma", "coge", "captura"):
        return None
    n = trozo.n
    m = re.fullmatch(r"(?:(?:al|a la) (?:usuario|persona|jugador) )?(\d+) (numeros|palabras|nombres|notas|precios)%s" % _DE_RELLENO, n)
    if m:
        cuantos = int(m.group(1))
        if not 1 <= cuantos <= len(_ORDINALES):
            return None
        cosa = {"numeros": "número", "palabras": "palabra", "nombres": "nombre", "notas": "nota", "precios": "precio"}[m.group(2)]
        numero = m.group(2) in ("numeros", "notas", "precios")
        femenina = m.group(2) in ("palabras", "notas")
        nuevas = []
        for i in range(cuantos):
            dicho = "%s %s" % ((_ORDINALES_FEMENINOS if femenina else _ORDINALES_DICHOS)[i], cosa)
            nuevas.append("pide %s %s%s" % ("la" if femenina else "el", dicho, " como número" if numero else ""))
            ctx.variables.append(_Variable(dicho, numero))
        return lineas + nuevas
    sin_quien = re.sub(r"^(?:al|a la) (?:usuario|usuaria|persona|jugador|jugadora) ", "", n)
    cosas = [c.strip() for c in re.split(r"\s*(?:,|\by\b|\be\b)\s*", sin_quien) if c.strip()]
    nuevas = []
    for cosa in cosas:
        m = re.fullmatch(r"(?:(el|la|los|las|un|una|su|tu|mi|sus|tus|mis|otro|otra) )?(.+?)(?: (?:como|en) (?:numero|un numero))?", cosa)
        if not m:
            return None
        nombre = m.group(2)
        palabras = nombre.split()
        if not palabras or len(palabras) > 3 or not all(p.isalpha() for p in palabras):
            return None
        if nombre in ("numero", "un numero"):
            dicho = "número" if not ctx.buscar("numero") else ctx.libre("otro número")
            nuevas.append("pide un número" if dicho == "número" else "pide el %s como número" % dicho)
            ctx.variables.append(_Variable(dicho, True))
            continue
        if nombre in _PIDE_TEXTO:
            nuevas.append("pide " + _PIDE_TEXTO[nombre])
            ctx.variables.append(_Variable(nombre, False))
            continue
        articulo = m.group(1) or "el"
        if articulo in ("su", "tu", "mi", "un", "otro"):
            articulo = "el"
        elif articulo in ("sus", "tus", "mis"):
            articulo = "los"
        elif articulo in ("una", "otra"):
            articulo = "la"
        numero = bool(_NUMERICOS.intersection(palabras)) or " como numero" in cosa
        dicho = _dicho_original(trozo.resto, nombre)
        nuevas.append("pide %s %s%s" % (articulo, dicho, " como número" if numero else ""))
        ctx.variables.append(_Variable(dicho, numero))
    if not nuevas:
        return None
    return lineas + nuevas


def _dicho_original(texto: str, llano_buscado: str) -> str:
    """Las palabras del texto original que corresponden a ``llano_buscado`` (con sus tildes: «año», «número»)."""
    palabras = texto.split()
    buscadas = llano_buscado.split()
    for i in range(len(palabras) - len(buscadas) + 1):
        trozo = palabras[i:i + len(buscadas)]
        if [llano(p) for p in trozo] == buscadas:
            return " ".join(p.strip(",.;:") for p in trozo).lower()
    return llano_buscado


def _quien(ctx: _Contexto) -> Optional[_Variable]:
    for variable in ctx.textos():
        if "nombre" in variable.clave:
            return variable
    return None


def _regla_saludar(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """«salude», «salude por su nombre», «diga hola», «dé la bienvenida», «se despida»."""
    n = trozo.n
    despedida = trozo.verbo == "despide" or bool(re.fullmatch(r"(?:adios|hasta luego|chao)(?: (?:a|al|por) .*)?", n))
    saludo = trozo.verbo == "saluda" or bool(
        re.fullmatch(r"(?:hola|un saludo|la bienvenida|buenos dias|(?:un|el) mensaje de bienvenida)(?: (?:a|al|por) .*)?", n)
    )
    if not (despedida or saludo) or (trozo.verbo not in _SHOW | {"saluda", "despide"}):
        return None
    if trozo.verbo in ("da", "muestra", "escribe", "imprime") and not re.match(r"(?:hola|un saludo|la bienvenida|buenos dias|(?:un|el) mensaje de bienvenida)\b", n):
        return None
    nuevas = list(lineas)
    quien = _quien(ctx)
    if quien is None and "nombre" in n:
        nuevas.append("pide el nombre")
        quien = _Variable("nombre", False)
        ctx.variables.append(quien)
    palabra = "¡Adiós" if despedida else ("¡Bienvenido" if "bienvenida" in n else "¡Hola")
    ctx.sugerir("despedida" if despedida else "saludo")
    if quien is not None:
        return nuevas + ['muestra "%s, " + %s + "!"' % (palabra, quien.dicho)]
    m = re.search(r"\ba (?!la |el |los |las |todos|todo |usuario|persona|jugador)(\w+)$", n)
    if m and m.group(1).isalpha():
        nombre = _dicho_original(trozo.resto, m.group(1))
        return nuevas + ['muestra "%s, %s!"' % (palabra, nombre[:1].upper() + nombre[1:])]
    return nuevas + ['muestra "%s!"' % palabra]


#: Las cuentas entre varios números: palabras → (cómo se dice, nombre del resultado, cómo se enseña).
_OPERACIONES = [
    (r"sumas?|suma total|total", "más", "suma", "La suma es"),
    (r"restas?|diferencia", "menos", "resta", "La resta es"),
    (r"productos?|multiplicacion(?:es)?|multiplica", "por", "producto", "El producto es"),
    (r"division(?:es)?|cocientes?|divide", "entre", "division", "La división es"),
    (r"media|promedio|media aritmetica", "media", "media", "La media es"),
    (r"mayor|maximo|el mas grande|mas grande", "maximo", "mayor", "El mayor es"),
    (r"menor|minimo|el mas pequeno|mas pequeno", "minimo", "menor", "El menor es"),
]
_VERBO_A_OPERACION = {"suma": "suma", "resta": "resta", "multiplica": "producto", "divide": "division"}


def _cuenta_entre(operacion: str, variables: List[_Variable]) -> str:
    nombres = [v.dicho for v in variables]
    if operacion == "media":
        return "(%s) entre %d" % (" más ".join(nombres), len(nombres))
    if operacion in ("maximo", "minimo"):
        return "el %s de %s y %s" % ("máximo" if operacion == "maximo" else "mínimo", ", ".join(nombres[:-1]), nombres[-1])
    return (" %s " % operacion).join(nombres)


def _numeros_para(n: str, ctx: _Contexto, lineas: List[str]) -> Tuple[List[_Variable], List[str]]:
    """Los números de los que habla una cuenta (si no se han pedido, se piden: «sume dos números»)."""
    m = re.search(r"\b(\d+) numeros\b", n)
    numeros = ctx.numeros()
    if m and (len(numeros) < 2 or not re.search(r"\b(?:los|esos|estos|ambos|los dos)\b", n)):
        cuantos = int(m.group(1))
        if 2 <= cuantos <= len(_ORDINALES) and len(numeros) < 2:
            nuevas = list(lineas)
            for i in range(cuantos):
                dicho = "%s número" % _ORDINALES_DICHOS[i]
                nuevas.append("pide el %s como número" % dicho)
                ctx.variables.append(_Variable(dicho, True))
            return ctx.numeros()[-cuantos:], nuevas
    nombrados = [v for v in numeros if re.search(r"(?<!\w)%s(?!\w)" % re.escape(v.clave), n)]
    if len(nombrados) >= 2:
        return nombrados, list(lineas)
    return numeros, list(lineas)


def _regla_operaciones(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """«muestre la suma», «calcule la suma y la resta», «sume dos números», «diga cuál es mayor»."""
    n = trozo.n
    pedidas: List[Tuple[str, str, str]] = []
    if trozo.verbo in _VERBO_A_OPERACION:
        op = _VERBO_A_OPERACION[trozo.verbo]
        pedidas = [(c, r, e) for patron, c, r, e in _OPERACIONES if r == op]
    elif trozo.verbo in _SHOW | {"compara", "haz", "realiza", "efectua", "resuelve", "obten"}:
        if re.search(r"\b(?:todas las operaciones|las cuatro operaciones|las operaciones)\b", n):
            pedidas = [(c, r, e) for _, c, r, e in _OPERACIONES[:4]]
        else:
            quitado = re.sub(r"\b(?:de|del|entre) (?:los|las|ambos|esos|estos|los dos)? ?(?:\d+ )?(?:numeros|valores)\b", "", n)
            for patron, c, r, e in _OPERACIONES:
                if re.search(r"(?:^|\b(?:la|el|las|los|cual es|cual es el|cual es la|quien es|y)\s+)(?:%s)\b" % patron, quitado):
                    pedidas.append((c, r, e))
        if trozo.verbo == "compara" and not pedidas:
            pedidas = [(c, r, e) for _, c, r, e in _OPERACIONES[5:6]]
    if not pedidas:
        return None
    numeros, nuevas = _numeros_para(n, ctx, lineas)
    if len(numeros) < 2:
        return None
    for como, resultado, ensenar in pedidas:
        nombre = ctx.libre(resultado)
        nuevas.append("%s vale %s" % (nombre, _cuenta_entre(como, numeros)))
        nuevas.append('muestra "%s" %s' % (ensenar, nombre))
        ctx.variables.append(_Variable(nombre, True, pedida=False))
    if ctx.nombre in [resultado for _, _, resultado, _ in _OPERACIONES]:
        ctx.nombre = "calculos"  # «la suma, la resta...»: varias cuentas
    ctx.sugerir(pedidas[0][1] if len(pedidas) == 1 else "calculos")
    return nuevas


#: Cuentas con un solo número: palabras → (cómo se calcula con X, nombre del resultado, cómo se enseña).
_DE_UN_NUMERO = [
    (r"doble", "%s por 2", "doble", "El doble es"),
    (r"triple", "%s por 3", "triple", "El triple es"),
    (r"cuadrado", "%s al cuadrado", "cuadrado", "El cuadrado es"),
    (r"cubo", "%s al cubo", "cubo", "El cubo es"),
    (r"mitad", "%s entre 2", "mitad", "La mitad es"),
    (r"raiz cuadrada|raiz", "la raíz cuadrada de %s", "raiz", "La raíz cuadrada es"),
    (r"factorial", "el factorial de %s", "factorial", "El factorial es"),
]


def _el_numero(n: str, ctx: _Contexto, lineas: List[str]) -> Tuple[Optional[_Variable], List[str]]:
    """El número del que se habla: el nombrado, el último pedido, o uno que se pide ahora."""
    nombrado = ctx.buscar(n)
    if nombrado is not None and nombrado.numero:
        return nombrado, list(lineas)
    numeros = ctx.numeros()
    if numeros:
        return numeros[-1], list(lineas)
    if re.search(r"\b(?:un numero|el numero|numero)\b", n):
        variable = _Variable("número", True)
        ctx.variables.append(variable)
        return variable, list(lineas) + ["pide un número"]
    return None, list(lineas)


def _regla_un_numero(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """«muestre el doble», «calcule la raíz cuadrada del número», «diga su factorial»."""
    if trozo.verbo not in _SHOW:
        return None
    n = trozo.n
    pedidas = [(c, r, e) for patron, c, r, e in _DE_UN_NUMERO if re.search(r"\b(?:%s)\b" % patron, n)]
    if not pedidas:
        return None
    variable, nuevas = _el_numero(n, ctx, lineas)
    if variable is None:
        return None
    for como, resultado, ensenar in pedidas:
        nombre = ctx.libre(resultado)
        nuevas.append("%s vale %s" % (nombre, como % variable.dicho))
        nuevas.append('muestra "%s" %s' % (ensenar, nombre))
        ctx.variables.append(_Variable(nombre, True, pedida=False))
    ctx.sugerir(pedidas[0][1])
    return nuevas


#: Preguntas de sí o no sobre un número: (palabras, condición con X, si sí, si no, nombre del programa).
_PREGUNTAS = [
    (r"\bpar\b|\bimpar\b", "%s es par", "Es par", "Es impar", "par_o_impar"),
    (r"\bprimo\b", "%s es primo", "Es primo", "No es primo", "primo"),
    (r"\bbisiesto\b", "%s es bisiesto", "Es bisiesto", "No es bisiesto", "bisiesto"),
    (r"\bmayor de edad\b|\bmenor de edad\b|\bmayor o menor de edad\b|\bpuede votar\b|\bpuede conducir\b",
     "%s mayor o igual que 18", "Eres mayor de edad", "Eres menor de edad", "mayor_de_edad"),
    (r"\baprob\w*\b|\bsuspen\w*\b", "%s mayor o igual que 5", "Aprobado", "Suspenso", "aprobado"),
]


def _regla_preguntas(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """«diga si es par o impar», «diga si es mayor de edad», «diga si es positivo o negativo»."""
    if trozo.verbo not in _SHOW | {"comprueba", "averigua", "detecta", "revisa", "analiza"}:
        return None
    n = trozo.n
    if re.search(r"\bpositivo\b|\bnegativo\b", n):
        variable, nuevas = _el_numero(n, ctx, lineas)
        if variable is None:
            return None
        x = variable.dicho
        ctx.sugerir("positivo_o_negativo")
        return nuevas + [
            'si %s mayor que 0 muestra "Es positivo" si no si %s menor que 0 muestra "Es negativo" si no muestra "Es cero"'
            % (x, x)
        ]
    if re.search(r"\biguales\b|\bdistintos\b|\bel mismo\b", n) and len(ctx.numeros()) >= 2:
        a, b = ctx.numeros()[-2:]
        ctx.sugerir("iguales")
        return list(lineas) + ['si %s es igual a %s muestra "Son iguales" si no muestra "Son distintos"' % (a.dicho, b.dicho)]
    if re.search(r"\bpalindrom\w*\b|\bcapicua\b", n):
        textos = ctx.textos()
        if not textos:
            return None
        x = textos[-1].dicho
        ctx.sugerir("palindromo")
        return list(lineas) + [
            'si %s es igual a %s al revés muestra "Es un palíndromo" si no muestra "No es un palíndromo"' % (x, x)
        ]
    for patron, condicion, si, no, nombre in _PREGUNTAS:
        if re.search(patron, n):
            if nombre == "mayor_de_edad":
                variable = next((v for v in ctx.numeros() if "edad" in v.clave), None)
                nuevas = list(lineas)
                if variable is None:
                    if ctx.numeros():
                        variable = ctx.numeros()[-1]
                    else:
                        variable = _Variable("edad", True)
                        ctx.variables.append(variable)
                        nuevas.append("pide la edad como número")
            else:
                variable, nuevas = _el_numero(n, ctx, lineas)
            if variable is None:
                return None
            ctx.sugerir(nombre)
            return nuevas + ['si %s muestra "%s" si no muestra "%s"' % (condicion % variable.dicho, si, no)]
    return None


def _regla_textos(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """«la muestre al revés», «diga cuántas letras tiene», «la escriba en mayúsculas»."""
    if trozo.verbo not in _SHOW | {"cuenta", "invierte", "convierte"}:
        return None
    textos = ctx.textos()
    if not textos:
        return None
    n = trozo.n
    variable = ctx.buscar(n)
    if variable is None or variable.numero:
        variable = textos[-1]
    x = variable.dicho
    if re.search(r"\b(?:al reves|del reves|invertid[oa]|dada la vuelta)\b", n) or trozo.verbo == "invierte":
        ctx.sugerir("al_reves")
        return list(lineas) + ["muestra %s al revés" % x]
    if re.search(r"\bmayusculas\b", n):
        ctx.sugerir("mayusculas")
        return list(lineas) + ["muestra %s en mayúsculas" % x]
    if re.search(r"\bminusculas\b", n):
        ctx.sugerir("minusculas")
        return list(lineas) + ["muestra %s en minúsculas" % x]
    if re.search(r"\b(?:letras|caracteres|longitud|largo)\b", n):
        nombre = ctx.libre("letras")
        ctx.variables.append(_Variable(nombre, True, pedida=False))
        ctx.sugerir("letras")
        return list(lineas) + ["%s vale cuántas letras tiene %s" % (nombre, x), 'muestra "Tiene" %s "letras"' % nombre]
    if re.search(r"\bpalabras\b", n):
        nombre = ctx.libre("palabras")
        ctx.variables.append(_Variable(nombre, True, pedida=False))
        ctx.sugerir("palabras")
        return list(lineas) + ["%s vale cuántas palabras tiene %s" % (nombre, x), 'muestra "Tiene" %s "palabras"' % nombre]
    return None


def _variable_de_bucle(ctx: _Contexto) -> str:
    usados = {v.clave for v in ctx.variables}
    return next(letra for letra in ("n", "i", "j", "k", "contador") if letra not in usados)


def _regla_contar(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """«cuente del 1 al 10», «cuente hasta 100», «haga una cuenta atrás desde 10», «muestre los números pares del 1 al 20»."""
    n = trozo.n
    if trozo.verbo not in _SHOW | {"cuenta", "enumera", "lista", "recorre"} and not (trozo.verbo == "haz" and "cuenta" in n):
        return None
    atras = bool(re.search(r"\b(?:atras|regresiva|hacia atras|al reves)\b", n))
    hasta_variable = re.search(
        r"\b(?:(?:del|de|desde el|desde)\s+(-?\d+)\s+)?(?:al|a|hasta el|hasta)\s+(?:ese|este|dicho|el|la)?\s*(\w+(?: \w+)?)$", n
    )
    variable = ctx.buscar(hasta_variable.group(2)) if hasta_variable else None
    m = re.search(r"\b(?:del|de|desde el|desde)\s+(-?\d+)\s+(?:al|a|hasta el|hasta)\s+(-?\d+)\b", n)
    if variable is not None and variable.numero and not m:
        # «hasta ese número»: con «hasta» (con «a», «1 a número» sería «1 convertido a número»)
        desde_dicho = hasta_variable.group(1) or "1"
        x = _variable_de_bucle(ctx)
        ctx.sugerir("contar")
        return list(lineas) + ["para cada %s de %s hasta %s muestra %s" % (x, desde_dicho, variable.dicho, x)]
    if m:
        desde, hasta = int(m.group(1)), int(m.group(2))
    else:
        m = re.search(r"\bhasta(?: el)?\s+(\d+)\b", n)
        m_desde = re.search(r"\bdesde(?: el)?\s+(\d+)\b", n)
        if m:
            desde, hasta = 1, int(m.group(1))
        elif m_desde and atras:
            desde, hasta = int(m_desde.group(1)), 0
        else:
            return None
    if trozo.verbo != "cuenta" and not re.search(r"\b(?:numeros|cuenta|pares|impares|multiplos|del|desde)\b", n):
        return None
    if atras and desde < hasta:
        desde, hasta = hasta, desde
    x = _variable_de_bucle(ctx)
    filtro = ""
    if re.search(r"\bpares\b", n):
        filtro = "si %s es par " % x
    elif re.search(r"\bimpares\b", n):
        filtro = "si %s es impar " % x
    if atras:
        ctx.sugerir("cuenta_atras")
        return list(lineas) + _bloque("para cada %s de %d a %d:" % (x, desde, hasta), ["muestra %s" % x, "espera 1 segundo"])
    ctx.sugerir("contar")
    return list(lineas) + ["para cada %s de %d a %d %smuestra %s" % (x, desde, hasta, filtro, x)]


def _regla_tabla(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """«muestre la tabla de multiplicar del 7», «la tabla del número»."""
    if trozo.verbo not in _SHOW | {"haz", "genera", "crea"}:
        return None
    n = trozo.n
    if not re.search(r"\btablas?\b", n):
        return None
    nuevas = list(lineas)
    m = re.search(r"\btablas? (?:de multiplicar )?(?:del|de) (\d+)\b", n)
    if m:
        x = m.group(1)
        ctx.sugerir("tabla_del_" + x)
    else:
        variable, nuevas = _el_numero(n, ctx, lineas)
        if variable is None:
            variable = _Variable("número", True)
            ctx.variables.append(variable)
            nuevas.append("pide un número")
        x = variable.dicho
        ctx.sugerir("tabla_de_multiplicar")
    i = "i" if not ctx.buscar("i") else "j"
    resultado = ctx.libre("resultado")
    return nuevas + _bloque(
        "para cada %s de 1 a 10:" % i, ["%s vale %s por %s" % (resultado, x, i), 'muestra %s "x" %s "=" %s' % (x, i, resultado)]
    )


_FIGURA = r"(?:de|del|de un|de una|de el|de la)\s+"
#: Fórmulas de siempre: (cómo se dice, lo que hay que pedir, el resultado, cómo se calcula, cómo se enseña,
#: si puede salir con decimales y se redondea a 2).
_FORMULAS: List[Tuple[str, Tuple[str, ...], str, str, str, bool]] = [
    (r"(?:area|superficie) %scirculo" % _FIGURA, ("el radio",), "area", "pi por radio al cuadrado",
     "El área del círculo es", True),
    (r"(?:perimetro|circunferencia|longitud) %scirculo|longitud de (?:la )?circunferencia" % _FIGURA, ("el radio",),
     "perimetro", "2 por pi por radio", "El perímetro del círculo es", True),
    (r"(?:area|superficie) %s(?:rectangulo|paralelogramo)" % _FIGURA, ("la base", "la altura"), "area", "base por altura",
     "El área del rectángulo es", True),
    (r"(?:area|superficie) %striangulo" % _FIGURA, ("la base", "la altura"), "area", "base por altura entre 2",
     "El área del triángulo es", True),
    (r"(?:area|superficie) %scuadrado" % _FIGURA, ("el lado",), "area", "lado al cuadrado", "El área del cuadrado es", True),
    (r"perimetro %srectangulo" % _FIGURA, ("la base", "la altura"), "perimetro", "2 por (base más altura)",
     "El perímetro del rectángulo es", True),
    (r"perimetro %scuadrado" % _FIGURA, ("el lado",), "perimetro", "4 por lado", "El perímetro del cuadrado es", True),
    (r"perimetro %striangulo" % _FIGURA, ("el primer lado", "el segundo lado", "el tercer lado"), "perimetro",
     "primer lado más segundo lado más tercer lado", "El perímetro del triángulo es", True),
    (r"volumen %scubo" % _FIGURA, ("el lado",), "volumen", "lado al cubo", "El volumen del cubo es", True),
    (r"volumen %sesfera" % _FIGURA, ("el radio",), "volumen", "4 entre 3 por pi por radio al cubo",
     "El volumen de la esfera es", True),
    (r"\bimc\b|indice de masa corporal", ("el peso", "la altura"), "imc", "peso entre altura al cuadrado", "El IMC es", True),
    (r"(?:celsius|centigrados) (?:a|en) (?:grados )?fahrenheit", ("los grados celsius",), "fahrenheit",
     "grados celsius por 9 entre 5 más 32", "En grados Fahrenheit son", True),
    (r"fahrenheit (?:a|en) (?:grados )?(?:celsius|centigrados)", ("los grados fahrenheit",), "celsius",
     "(grados fahrenheit menos 32) por 5 entre 9", "En grados Celsius son", True),
    (r"(?:kilometros|km) (?:a|en) millas", ("los kilómetros",), "millas", "kilómetros por 0.621371", "En millas son", True),
    (r"millas (?:a|en) (?:kilometros|km)", ("las millas",), "kilometros", "millas por 1.609344", "En kilómetros son", True),
    (r"(?:precio|importe|total) con (?:el )?iva|\b(?:anada|sume|aplique|ponga|calcule) (?:el )?iva\b|\biva de\b",
     ("el precio",), "total", "precio por 1.21", "Con IVA son", True),
    (r"\bdescuento\b|\brebaja\b", ("el precio", "el porcentaje de descuento"), "precio final",
     "precio menos precio por porcentaje de descuento entre 100", "El precio final es", True),
    (r"\bpropina\b", ("la cuenta", "el porcentaje de propina"), "propina",
     "cuenta por porcentaje de propina entre 100", "La propina es", True),
]
_VERBOS_DE_FORMULA = _SHOW | {"calcula", "haz", "halla", "obten", "averigua", "convierte", "pasa", "resuelve",
                              "realiza", "efectua", "anade", "suma", "aplica"}


def _regla_formulas(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """«calcule el área de un círculo», «pase de grados celsius a fahrenheit», «el precio con IVA»."""
    if trozo.verbo not in _VERBOS_DE_FORMULA:
        return None
    n = llano(trozo.original)
    for patron, pedir, resultado, cuenta, ensenar, decimales in _FORMULAS:
        if not re.search(patron, n):
            continue
        nuevas = list(lineas)
        for dicho in pedir:
            articulo, nombre = dicho.split(" ", 1)
            if ctx.buscar(llano(nombre)) is None:  # si ya se ha pedido («pida el radio y calcule...»), no se repite
                nuevas.append("pide %s como número" % dicho)
                ctx.variables.append(_Variable(nombre, True))
        nombre = ctx.libre(resultado)
        nuevas.append("%s vale %s" % (nombre, cuenta))
        if decimales:
            nuevas.append("%s vale %s redondeado a 2 decimales" % (nombre, nombre))
        nuevas.append('muestra "%s" %s' % (ensenar, nombre))
        ctx.variables.append(_Variable(nombre, True, pedida=False))
        ctx.sugerir(llano(resultado).replace(" ", "_"))
        return nuevas
    return None


def _regla_mostrar_variable(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """«muestre el nombre», «diga la edad»: una variable que se ha pedido antes."""
    if trozo.verbo not in _SHOW:
        return None
    n = re.sub(r"^(?:el|la|los|las|su|tu|sus|tus) ", "", trozo.n)
    variable = ctx.buscar(n)
    if variable is None or variable.clave != n:
        return None
    return list(lineas) + ["muestra %s" % variable.dicho]


_RE_Y_DENTRO = re.compile(
    r"\s+(?:y\s+(?:dentro|ahi|ahí|alli|allí)(?:\s+de\s+(?:ella|el|él))?|con)\s+"
    r"(?:(?:un|el|una|la)\s+(?:archivo|fichero|carpeta)\s+)?(?:(?:un|el|una|la)\s+)?(\S+)$",
    re.IGNORECASE,
)


def _regla_si(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """«si es par muestre "par"», «si la edad es mayor que 18 diga "adulto"»."""
    m = re.match(r"si\s+(.+)$", trozo.original.strip(), flags=re.IGNORECASE)
    if not m or _RE_SI_NO.match(trozo.original):
        return None
    palabras = m.group(1).split()
    for k in range(1, len(palabras)):
        if verbo_de(palabras[k]) in _SHOW | {"pide", "guarda", "espera", "repite", "crea", "borra", "saluda", "despide"}:
            break
    else:
        return None
    condicion = " ".join(palabras[:k])
    accion = _convertir_trozo(_trozo_de(" ".join(palabras[k:])), _Contexto(list(ctx.variables)), [])
    if not accion or len(accion) != 1:
        return None
    candidatas = ["si %s %s" % (condicion, accion[0])]
    c = llano(condicion)
    if ctx.variables and not ctx.buscar(c) and re.match(r"(?:es|son|esta|mayor|menor|igual|vale|tiene|no es)\b", c):
        variable = ctx.variables[-1]
        candidatas.append("si %s %s %s" % (variable.dicho, condicion, accion[0]))
    for candidata in candidatas:
        nuevas = list(lineas) + [candidata]
        if _entiende(nuevas) is not None:
            return nuevas
    return None


def _regla_tal_cual(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """Lo que ninguna regla conoce se prueba con el traductor, tal cual y con pequeños cambios."""
    if not trozo.verbo:
        candidatas = [trozo.original]
    else:
        resto = re.sub(r"^(?:su|tu)\s+", "el ", trozo.resto.strip(), flags=re.IGNORECASE)
        candidatas = ["%s %s" % (trozo.verbo, resto)]
        if trozo.pronombre and ctx.variables:
            candidatas.insert(0, "%s %s %s" % (trozo.verbo, ctx.variables[-1].dicho, resto))
        if trozo.verbo in _SOLO_ENSENAN:
            candidatas.insert(0, "muestra %s" % resto)
        elif trozo.verbo in _SHOW and trozo.verbo != "muestra":
            candidatas.append("muestra %s" % resto)
    # «crea la carpeta fotos y dentro el archivo notas.txt» → «crea la carpeta fotos, crea notas.txt dentro»
    candidatas += [_RE_Y_DENTRO.sub(r", crea \1 dentro", c) for c in candidatas if _RE_Y_DENTRO.search(c)]
    for candidata in candidatas:
        nuevas = list(lineas) + [candidata.strip()]
        if _entiende(nuevas) is not None:
            return nuevas
    return None


def _regla_texto(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """«que diga hola mundo», «que escriba "Bienvenido"»: un texto para enseñar."""
    if trozo.verbo not in _SHOW:
        return None
    resto = trozo.resto.strip()
    if not resto:
        return None
    m = re.fullmatch(r"\"([^\"]*)\"|«([^»]*)»|“([^”]*)”|'([^']*)'", resto)
    if m:
        texto = next(g for g in m.groups() if g is not None)
    else:
        if trozo.verbo == "escribe" and re.search(r"\ben (?:el )?(?:archivo )?\S+\.\w+$", resto):
            return None  # «escriba hola en saludo.txt» es cosa de archivos
        if ctx.buscar(trozo.n) is not None:
            return None  # habla de algo que se ha pedido: no es un texto
        m = re.match(r"(?:el (?:texto|mensaje)|la frase|el saludo|un mensaje que diga|el mensaje de)\s+", resto, flags=re.IGNORECASE)
        if m:
            resto = resto[m.end():]
        elif re.match(r"(?:el|la|los|las|lo|su|sus|tu|tus|un|una|unos|unas|cual|cuanto|cuanta|cuantos|cuantas|que|si)\b", llano(resto)):
            return None  # «muestre la suma» sin números: habla de algo, no es un texto que enseñar
        texto = _con_mayuscula(resto)
    ctx.sugerir("mensaje")
    return list(lineas) + ["muestra %s" % _comillas(texto)]


_REGLAS: List[Regla] = [
    _regla_pedir,
    _regla_saludar,
    _regla_tabla,
    _regla_contar,
    _regla_formulas,
    _regla_operaciones,
    _regla_un_numero,
    _regla_preguntas,
    _regla_textos,
    _regla_mostrar_variable,
    _regla_si,
    _regla_tal_cual,
    _regla_texto,
]


# ----------------------------------------------------------------------
# Repeticiones: «cada segundo», «3 veces», «sin parar», «repítelo todo»
# ----------------------------------------------------------------------
_UNIDADES = {"segundo": 1, "segundos": 1, "minuto": 60, "minutos": 60, "hora": 3600, "horas": 3600}
_RE_CADA = re.compile(r"\s*\bcada\s+(?:(\d+)\s+)?(segundos?|minutos?|horas?)\b\s*")
_RE_VECES = re.compile(r"\s*\b(\d+)\s+veces\b\s*")
_RE_SIEMPRE = re.compile(
    r"\s*\b(?:todo el rato|todo el tiempo|sin parar|para siempre|continuamente|siempre|en bucle|una y otra vez)\b\s*"
)
_RE_REPETIR_TODO = re.compile(
    r"(?:lo |eso |todo |todo eso |lo anterior |el programa )*(?:(\d+) veces|todo el rato|sin parar|para siempre|siempre|en bucle)?"
)


def _sin_trozo(texto: str, quitar: str) -> str:
    """El texto original sin las palabras ``quitar`` (comparadas sin tildes)."""
    palabras = texto.split()
    buscadas = quitar.split()
    for i in range(len(palabras) - len(buscadas) + 1):
        if [llano(p) for p in palabras[i:i + len(buscadas)]] == buscadas:
            return " ".join(palabras[:i] + palabras[i + len(buscadas):])
    return texto


def _convertir(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    """El programa con este trozo añadido (o None si no se entiende)."""
    n = trozo.n
    # «si no, muestre "impar"»: es la otra rama del «si» de antes.
    m = _RE_SI_NO.match(trozo.original)
    if m:
        if not lineas or not llano(lineas[-1]).startswith("si "):
            return None
        interior = _convertir_trozo(_trozo_de(trozo.original[m.end():]), _Contexto(list(ctx.variables)), [])
        if interior and len(interior) == 1:
            nuevas = lineas[:-1] + ["%s si no %s" % (lineas[-1], interior[0])]
            if _entiende(nuevas) is not None:
                return nuevas
        return None
    # «repítelo todo 3 veces», «y vuelva a empezar»: se repite todo lo de antes.
    if trozo.verbo in ("repite", "vuelve", "empieza") and lineas:
        resto = n
        if trozo.verbo in ("vuelve", "empieza"):
            if not re.fullmatch(r"(?:a empezar|a comenzar|al principio|al inicio|de nuevo|otra vez)(?: .*)?", resto):
                return None
            resto = ""
        m = _RE_REPETIR_TODO.fullmatch(resto)
        if m:
            veces = m.group(1)
            cabecera = "repite %s veces:" % veces if veces else "repite siempre:"
            nuevas = _bloque(cabecera, lineas)
            if _entiende(nuevas) is not None:
                ctx.sugerir("programa")
                return nuevas
            return None
    # «muestre la hora cada segundo», «salude 3 veces», «diga hola sin parar»: el trozo, dentro de un bucle.
    repeticion: Optional[Tuple[str, Optional[str]]] = None
    copia = _Trozo(trozo.original, trozo.verbo, trozo.resto)
    m = _RE_CADA.search(n)
    if m:
        copia.resto = _sin_trozo(copia.resto, m.group(0).strip())
        cuanto = int(m.group(1) or 1)
        unidad = m.group(2)
        repeticion = ("repite siempre:", "espera %d %s" % (cuanto, unidad if cuanto != 1 else unidad.rstrip("s")))
    else:
        m = _RE_VECES.search(n)
        if m and not re.search(r"\b\d+ numeros\b", n):
            copia.resto = _sin_trozo(copia.resto, m.group(0).strip())
            repeticion = ("repite %s veces:" % m.group(1), None)
        else:
            m = _RE_SIEMPRE.search(n)
            if m:
                copia.resto = _sin_trozo(copia.resto, m.group(0).strip())
                repeticion = ("repite siempre:", "espera 1 segundo")
    if repeticion is not None:
        interior = _convertir_trozo(copia, ctx, [])
        if not interior:
            return None
        cabecera, espera = repeticion
        if espera and any(llano(linea).startswith(("pide", "espera")) for linea in interior):
            espera = None  # ya se para a esperar a la persona
        nuevas = list(lineas) + _bloque(cabecera, interior, [espera] if espera else None)
        if _entiende(nuevas) is not None:
            if espera and "hora" in n:
                ctx.sugerir("reloj")
            return nuevas
        return None
    return _convertir_trozo(trozo, ctx, lineas)


def _trozo_de(texto: str) -> _Trozo:
    primera, _, resto = texto.strip().partition(" ")
    verbo = verbo_de(primera)
    return _Trozo(texto.strip(), verbo, resto if verbo else texto.strip())


def _convertir_trozo(trozo: _Trozo, ctx: _Contexto, lineas: List[str]) -> Optional[List[str]]:
    for regla in _REGLAS:
        guardado = (list(ctx.variables), ctx.nombre)
        try:
            nuevas = regla(trozo, ctx, lineas)
        except (ValueError, IndexError, KeyError, StopIteration):
            nuevas = None
        if nuevas is not None and nuevas != lineas and (regla is _regla_tal_cual or _entiende(nuevas) is not None):
            return nuevas
        ctx.variables, ctx.nombre = guardado
    return None


_NOMBRES_QUE_NO_DICEN_NADA = {"suma", "resta", "resultado", "mensaje", "texto", "frase", "palabra", "numero",
                              "numeros", "valor", "cosa", "cosas", "respuesta", "dato", "datos", "programa"}


def _nombre_de_lo_que_ensena(trozos: List[_Trozo]) -> str:
    """«que diga la hora» → «hora»: el nombre del archivo, si el programa solo enseña una cosa."""
    for trozo in trozos:
        if trozo.verbo in _SHOW:
            m = re.match(r"(?:el|la|los|las|mi|mis|tu|tus|su|sus) ([a-z]{3,})\b", llano(trozo.resto))
            if m and m.group(1) not in _NOMBRES_QUE_NO_DICEN_NADA:
                return m.group(1)
    return ""


def describir(texto: str) -> Descripcion:
    """Convierte una descripción («que pida el nombre y salude») en un programa en español telegráfico."""
    resultado = Descripcion()
    ctx = _Contexto()
    lineas: List[str] = []
    trozos = _trozos(texto)
    for trozo in trozos:
        nuevas = _convertir(trozo, ctx, lineas)
        if nuevas is None:
            resultado.no_entendido.append(trozo.original)
            continue
        lineas = nuevas
    resultado.lineas = lineas
    resultado.nombre = ctx.nombre or _nombre_de_lo_que_ensena(trozos) or "programa"
    if lineas and not resultado.no_entendido:
        resultado.traduccion = _entiende(lineas)
        if resultado.traduccion is None:
            resultado.no_entendido.append(texto)
    return resultado
