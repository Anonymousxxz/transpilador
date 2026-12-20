"""Motor de traducción: convierte frases en español en comandos.

Cada :class:`Regla` tiene uno o varios *patrones* y una *plantilla* de comando.
Sintaxis de los patrones (no distinguen mayúsculas ni tildes)::

    palabra          palabra obligatoria
    (a|b|c d)        una de las alternativas (pueden tener varias palabras)
    [a|b]            opcional: una de las alternativas, o nada
    <macro>          sinónimos predefinidos: <ver> = ver|muestra|enseña|lista...
    {nombre}         un argumento: una palabra o un "texto entre comillas"
    {nombre...}      uno o varios argumentos (a.txt b.txt "mi foto.png")
    {nombre*}        todo el texto que quede (texto libre)
    {nombre:num}     un número, en cifras o en palabras (3, tres)

Además, entre palabras se ignoran artículos y posesivos (el, la, los, un, mi,
tus, este...), y ``de``/``a`` aceptan también ``del``/``al``. Así el patrón
``entrar en [<carpeta>] {ruta}`` entiende "entrar en la carpeta Fotos".

La plantilla puede ser un texto como ``"mkdir {nombre}"`` (los huecos se
citan solos para bash) o una función ``f(valores, ctx) -> str`` para casos
con lógica.

Si varias reglas encajan, gana la de mayor ``prioridad``; a igualdad, la que
encaja con más palabras fijas (la más específica); después, la que usa menos
texto libre; y por último la que se definió antes.
"""

from __future__ import annotations

import difflib
import itertools
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple, Union

from .citar import citar_bash
from .contexto import Contexto
from .normalizar import en_infinitivo, normalizar, preparar

__all__ = [
    "Arg",
    "Coincidencia",
    "ErrorTraduccion",
    "MACROS",
    "NUMEROS",
    "RELLENO",
    "Regla",
    "compilar_patron",
    "definir_macros",
    "sugerir",
    "traducir",
]

# Longitud máxima de frase que se intenta traducir (lo demás se trata como código).
LONGITUD_MAXIMA = 300


class ErrorTraduccion(Exception):
    """Error con un mensaje pensado para mostrarse al usuario tal cual."""


class Arg(str):
    """Texto capturado de la frase del usuario.

    Se usa como un ``str`` normal. ``citado`` es True si el usuario lo
    escribió entre comillas (y entonces se respeta literalmente).
    """

    citado = False

    def __new__(cls, valor: str = "", citado: bool = False) -> "Arg":
        obj = super().__new__(cls, valor)
        obj.citado = citado
        return obj


# ---------------------------------------------------------------------------
# Vocabulario común
# ---------------------------------------------------------------------------

#: Palabras que se ignoran entre las palabras de un patrón.
RELLENO: Tuple[str, ...] = (
    "el", "la", "los", "las", "lo",
    "un", "una", "unos", "unas",
    "mi", "mis", "tu", "tus", "su", "sus",
    "este", "esta", "estos", "estas",
    "ese", "esa", "esos", "esas",
)
_RELLENO_SET = frozenset(RELLENO)

#: Números escritos con palabras.
NUMEROS: Dict[str, int] = {
    "cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4,
    "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
    "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
    "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19,
    "veinte": 20, "veinticinco": 25, "treinta": 30, "cuarenta": 40,
    "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80,
    "noventa": 90, "cien": 100, "ciento": 100, "doscientos": 200,
    "trescientos": 300, "quinientos": 500, "mil": 1000,
}

#: Grupos de sinónimos que se pueden usar en los patrones como ``<nombre>``.
MACROS: Dict[str, List[str]] = {}


def definir_macros(nuevas: Dict[str, Sequence[str]]) -> None:
    """Añade macros (grupos de sinónimos) para usar en los patrones.

    Redefinir una macro existente con otras palabras es un error, para que
    dos módulos no se pisen sin darse cuenta.
    """
    for nombre, alternativas in nuevas.items():
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", nombre):
            raise ValueError("Nombre de macro inválido: %r" % nombre)
        normalizadas: List[str] = []
        for alternativa in alternativas:
            texto = " ".join(normalizar(alternativa).split())
            if texto and texto not in normalizadas:
                normalizadas.append(texto)
        if not normalizadas:
            raise ValueError("La macro <%s> está vacía" % nombre)
        previa = MACROS.get(nombre)
        if previa is not None and previa != normalizadas:
            raise ValueError("La macro <%s> ya existe con otras palabras" % nombre)
        MACROS[nombre] = normalizadas


definir_macros(
    {
        # --- verbos ---
        "ver": [
            "ver", "veo", "verme", "mira", "mirar", "muestra", "muestrame",
            "mostrar", "mostrarme", "muestre", "ensena", "ensename", "ensenar",
            "ensenarme", "lista", "listar", "listame", "enumera", "enumerar",
            "visualiza", "visualizar",
        ],
        "dime": [
            "dime", "dame", "decir", "decirme", "di", "cual es", "cuales son",
            "quiero saber", "sabes", "saber",
        ],
        "crear": [
            "crear", "crea", "creame", "cree", "crealo", "hacer", "haz", "hazme",
            "generar", "genera", "generame",
        ],
        "borrar": [
            "borrar", "borra", "borre", "borrame", "borralo", "borrala",
            "eliminar", "elimina", "elimine", "eliminame", "eliminalo",
            "quitar", "quita", "quite", "suprimir", "suprime",
        ],
        "copiar": ["copiar", "copia", "copie", "copiame", "duplicar", "duplica"],
        "mover": [
            "mover", "mueve", "mueva", "trasladar", "traslada", "llevar", "lleva",
        ],
        "renombrar": [
            "renombrar", "renombra", "renombre", "cambiar nombre de",
            "cambia nombre de", "cambiale nombre a", "cambiarle nombre a",
        ],
        "entrar": [
            "entrar", "entra", "entre", "ir", "ve", "vete", "voy", "vamos",
            "meterse", "metete", "meterme", "cambiar", "cambia", "cambiate",
            "moverme", "muevete", "moverse", "moverte", "movernos", "me muevo",
            "nos movemos", "me meto", "nos metemos", "me voy", "nos vamos",
            "acceder", "accede",
        ],
        "buscar": [
            "buscar", "busca", "busque", "buscame", "encontrar", "encuentra",
            "encuentre", "encuentrame", "localizar", "localiza", "hallar", "halla",
        ],
        "ejecutar": [
            "ejecutar", "ejecuta", "ejecute", "ejecutame", "correr", "corre",
            "corra", "lanzar", "lanza", "arrancar", "arranca", "iniciar", "inicia",
        ],
        "abrir": ["abrir", "abre", "abra", "abreme"],
        "instalar": ["instalar", "instala", "instale", "instalame"],
        "desinstalar": ["desinstalar", "desinstala", "desinstale"],
        "actualizar": ["actualizar", "actualiza", "actualice", "actualizame"],
        "editar": [
            "editar", "edita", "edite", "modificar", "modifica", "modifique",
        ],
        "leer": ["leer", "lee", "lea", "leeme"],
        "escribir": [
            "escribir", "escribe", "escriba", "poner", "pon", "ponme", "meter",
            "mete", "guardar", "guarda", "anotar", "anota",
        ],
        "anadir": [
            "anadir", "anade", "anademe", "agregar", "agrega", "agregame",
            "incluir", "incluye",
        ],
        "descargar": [
            "descargar", "descarga", "descargue", "descargame", "bajar", "baja",
            "bajame", "bajarme",
        ],
        "comprobar": [
            "comprobar", "comprueba", "compruebe", "revisar", "revisa",
            "verificar", "verifica", "chequear", "chequea", "probar", "prueba",
        ],
        # --- nombres ---
        "archivo": ["archivo", "archivos", "fichero", "ficheros"],
        "carpeta": ["carpeta", "carpetas", "directorio", "directorios"],
        "todo": ["todo", "todos", "toda", "todas"],
        "aqui": [
            "aqui", "aca", "de aqui", "en esta carpeta", "en este directorio",
            "en la carpeta actual", "en el directorio actual", "de esta carpeta",
            "de este directorio", "de la carpeta actual", "del directorio actual",
            "de la carpeta en la que estoy", "de donde estoy",
        ],
    }
)


# ---------------------------------------------------------------------------
# Compilación de patrones
# ---------------------------------------------------------------------------

_RELLENO_RX = "|".join(sorted((re.escape(p) for p in RELLENO), key=len, reverse=True))
# Separador entre palabras: espacios, con artículos/posesivos opcionales en medio.
_SEP = r"(?:\s+(?:%s))*\s+" % _RELLENO_RX
# Un argumento: "entre comillas dobles", 'simples' o una palabra sin espacios.
_ARG = r"""(?:"[^"]*"|'[^']*'|[^\s"']\S*)"""
_NUM = r"(?:\d+|%s)" % "|".join(sorted(NUMEROS, key=len, reverse=True))

_RE_ELEMENTO = re.compile(
    r"""
      \((?P<req>[^()\[\]{}]*)\)
    | \[(?P<opt>[^()\[\]{}]*)\]
    | \{(?P<hueco>[A-Za-z][A-Za-z0-9_]*)(?P<mod>\.\.\.|\*|:num)?\}
    | <(?P<macro>[a-z_][a-z0-9_]*)>
    | (?P<palabra>[^\s()\[\]{}<>|]+)
    | (?P<espacio>\s+)
    | (?P<error>.)
    """,
    re.VERBOSE,
)
_RE_HUECO_PLANTILLA = re.compile(r"(?<!\$)( ?)\{([A-Za-z][A-Za-z0-9_]*)\}")

_TIPOS_HUECO = {None: "uno", "...": "varios", "*": "libre", ":num": "num"}


@dataclass
class _Literal:
    alternativas: List[Tuple[str, ...]]
    opcional: bool


@dataclass
class _Hueco:
    nombre: str
    tipo: str  # "uno", "varios", "libre" o "num"


@dataclass
class PatronCompilado:
    """Un patrón ya convertido en expresión regular."""

    texto: str
    regex: Any
    literales: List[str]
    huecos: List[_Hueco]
    n_libres: int
    n_varios: int


def _expandir_alternativa(texto: str, patron: str) -> List[Tuple[str, ...]]:
    palabras = texto.split()
    if not palabras:
        raise ValueError("Alternativa vacía en el patrón %r" % patron)
    opciones: List[List[Tuple[str, ...]]] = []
    for palabra in palabras:
        macro = re.fullmatch(r"<([a-z_][a-z0-9_]*)>", palabra)
        if macro:
            nombre = macro.group(1)
            if nombre not in MACROS:
                raise ValueError("Macro desconocida <%s> en el patrón %r" % (nombre, patron))
            opciones.append([tuple(a.split()) for a in MACROS[nombre]])
        else:
            opciones.append([(normalizar(palabra),)])
    return [tuple(p for parte in combinacion for p in parte) for combinacion in itertools.product(*opciones)]


def _parsear(patron: str) -> List[Union[_Literal, _Hueco]]:
    elementos: List[Union[_Literal, _Hueco]] = []
    nombres: Set[str] = set()
    for m in _RE_ELEMENTO.finditer(patron):
        if m.group("espacio"):
            continue
        if m.group("error") is not None:
            raise ValueError("Símbolo inesperado %r en el patrón %r" % (m.group("error"), patron))
        if m.group("req") is not None or m.group("opt") is not None:
            opcional = m.group("opt") is not None
            contenido = m.group("opt") if opcional else m.group("req")
            alternativas: List[Tuple[str, ...]] = []
            for alternativa in contenido.split("|"):
                for expandida in _expandir_alternativa(alternativa, patron):
                    if expandida not in alternativas:
                        alternativas.append(expandida)
            elementos.append(_Literal(alternativas, opcional))
        elif m.group("hueco"):
            nombre = m.group("hueco")
            if nombre in nombres:
                raise ValueError("Hueco {%s} repetido en el patrón %r" % (nombre, patron))
            nombres.add(nombre)
            elementos.append(_Hueco(nombre, _TIPOS_HUECO[m.group("mod")]))
        elif m.group("macro"):
            elementos.append(_Literal(_expandir_alternativa("<%s>" % m.group("macro"), patron), False))
        else:
            elementos.append(_Literal([(normalizar(m.group("palabra")),)], False))
    if not elementos:
        raise ValueError("Patrón vacío")
    if all(isinstance(e, _Literal) and e.opcional for e in elementos):
        raise ValueError("El patrón %r necesita al menos un elemento obligatorio" % patron)
    return elementos


def _rx_palabra(palabra: str) -> str:
    if palabra == "de":
        return "(?:de|del)"
    if palabra == "a":
        return "(?:a|al)"
    return re.escape(palabra)


def _rx_alternativa(alternativa: Tuple[str, ...]) -> str:
    return _SEP.join(_rx_palabra(p) for p in alternativa)


def compilar_patron(patron: str) -> PatronCompilado:
    """Convierte un patrón en una expresión regular (ver la ayuda del módulo).

    La expresión se aplica sobre ``" " + frase_normalizada``: cada elemento
    empieza por un separador, así los elementos opcionales iniciales funcionan.
    """
    partes: List[str] = []
    literales: List[str] = []
    huecos: List[_Hueco] = []
    for i, elemento in enumerate(_parsear(patron)):
        if isinstance(elemento, _Literal):
            nombre = "_l%d" % i
            literales.append(nombre)
            alternativas = sorted(elemento.alternativas, key=lambda a: (len(a), len(" ".join(a))), reverse=True)
            cuerpo = "(?P<%s>%s)" % (nombre, "|".join(_rx_alternativa(a) for a in alternativas))
            partes.append("(?:%s%s)?" % (_SEP, cuerpo) if elemento.opcional else _SEP + cuerpo)
        else:
            huecos.append(elemento)
            if elemento.tipo == "libre":
                # El texto libre se copia entero: no se saltan artículos delante.
                partes.append(r"\s+(?P<%s>.+?)" % elemento.nombre)
            else:
                rx = {"uno": _ARG, "varios": r"%s(?:\s+%s)*?" % (_ARG, _ARG), "num": _NUM}[elemento.tipo]
                partes.append("%s(?P<%s>%s)" % (_SEP, elemento.nombre, rx))
    return PatronCompilado(
        texto=patron,
        regex=re.compile("".join(partes), re.DOTALL),
        literales=literales,
        huecos=huecos,
        n_libres=sum(1 for h in huecos if h.tipo == "libre"),
        n_varios=sum(1 for h in huecos if h.tipo == "varios"),
    )


# ---------------------------------------------------------------------------
# Reglas
# ---------------------------------------------------------------------------

Plantilla = Union[str, Callable[[Dict[str, Any], Contexto], str]]
Peligro = Union[bool, Callable[[Dict[str, Any], Contexto], bool]]


@dataclass
class Regla:
    """Una forma de decir algo en español y el comando que le corresponde.

    :param id: identificador único, p. ej. ``"archivos.crear_carpeta"``.
    :param patrones: frases que reconoce (ver la sintaxis arriba).
    :param comando: plantilla ``"mkdir {nombre}"`` o función ``f(valores, ctx)``.
    :param descripcion: qué hace, en una frase corta (se muestra al aprender).
    :param ejemplos: pares ``(frase, comando_esperado)``. Salen en la ayuda y se
        comprueban en las pruebas. ``None`` como comando = solo comprobar que
        la frase usa esta regla.
    :param peligroso: True (o función) si puede borrar o sobrescribir cosas:
        se pedirá confirmación antes de ejecutar.
    :param aviso: mensaje para la confirmación, p. ej. ``"Vas a borrar {archivos}"``.
    :param prioridad: para desempatar a mano (más alto gana).
    :param en_ayuda: False si la regla no sale en la ayuda ni en las
        sugerencias (p. ej. la que ejecuta un comando de bash tal cual).
    """

    id: str
    patrones: List[str]
    comando: Plantilla
    descripcion: str
    ejemplos: List[Tuple[str, Optional[str]]] = field(default_factory=list)
    categoria: str = ""
    peligroso: Peligro = False
    aviso: Optional[str] = None
    prioridad: int = 0
    en_ayuda: bool = True
    _compilados: Optional[List[PatronCompilado]] = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if not self.id or not re.fullmatch(r"[a-z0-9_]+(\.[a-z0-9_]+)+", self.id):
            raise ValueError("id de regla inválido: %r (usa 'categoria.nombre')" % self.id)
        if isinstance(self.patrones, str):
            self.patrones = [self.patrones]
        if not self.patrones:
            raise ValueError("La regla %s no tiene patrones" % self.id)
        if not self.descripcion:
            raise ValueError("La regla %s no tiene descripción" % self.id)

    @property
    def compilados(self) -> List[PatronCompilado]:
        if self._compilados is None:
            self._compilados = [compilar_patron(p) for p in self.patrones]
        return self._compilados

    @property
    def huecos(self) -> Set[str]:
        """Nombres de todos los huecos declarados en los patrones."""
        return {h.nombre for p in self.compilados for h in p.huecos}

    def generar(self, valores: Dict[str, Any], ctx: Contexto, citar: Callable[[Any], str] = citar_bash) -> str:
        """Construye el comando final con los valores capturados."""
        if callable(self.comando):
            return self.comando(valores, ctx)
        declarados = self.huecos

        def sustituir(m: "re.Match[str]") -> str:
            espacio, nombre = m.group(1), m.group(2)
            if nombre not in declarados:
                return m.group(0)  # no es un hueco: llaves de bash, awk...
            if nombre not in valores:
                return ""  # hueco opcional que no se usó: se quita con su espacio
            return espacio + _formatear(valores[nombre], citar)

        return _RE_HUECO_PLANTILLA.sub(sustituir, self.comando).strip()

    def es_peligrosa(self, valores: Dict[str, Any], ctx: Contexto) -> bool:
        if callable(self.peligroso):
            return bool(self.peligroso(valores, ctx))
        return bool(self.peligroso)

    def texto_aviso(self, valores: Dict[str, Any]) -> Optional[str]:
        if not self.aviso:
            return None

        def sustituir(m: "re.Match[str]") -> str:
            nombre = m.group(2)
            if nombre not in valores:
                return m.group(0)
            valor = valores[nombre]
            texto = ", ".join(str(v) for v in valor) if isinstance(valor, list) else str(valor)
            return m.group(1) + texto

        return _RE_HUECO_PLANTILLA.sub(sustituir, self.aviso)


def _formatear(valor: Any, citar: Callable[[Any], str]) -> str:
    if isinstance(valor, list):
        return " ".join(citar(v) for v in valor)
    if isinstance(valor, bool):
        return str(valor)
    if isinstance(valor, int):
        return str(valor)
    return citar(valor)


# ---------------------------------------------------------------------------
# Traducción
# ---------------------------------------------------------------------------


@dataclass
class Coincidencia:
    """Resultado de traducir una frase."""

    regla: Regla
    valores: Dict[str, Any]
    comando: str
    texto: str
    peligroso: bool = False
    aviso: Optional[str] = None
    patron: str = ""


def _crear_arg(bruto: str) -> Arg:
    if len(bruto) >= 2 and bruto[0] == bruto[-1] and bruto[0] in "\"'":
        return Arg(bruto[1:-1], citado=True)
    return Arg(bruto)


def _separar_varios(bruto: str) -> List[Arg]:
    resultado: List[Arg] = []
    for m in re.finditer(_ARG, bruto):
        token = m.group(0)
        if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'":
            resultado.append(Arg(token[1:-1], citado=True))
            continue
        token = token.rstrip(",")
        if not token:
            continue
        clave = normalizar(token)
        if clave in ("y", "e") or clave in _RELLENO_SET:
            continue
        resultado.append(Arg(token))
    return resultado


def _a_numero(texto: str) -> int:
    texto = normalizar(texto.strip())
    if texto.isdigit():
        return int(texto)
    return NUMEROS[texto]


def _puntuar(m: "re.Match[str]", patron: PatronCompilado) -> int:
    total = 0
    for nombre in patron.literales:
        grupo = m.group(nombre)
        if grupo:
            total += sum(1 for p in grupo.split() if p not in _RELLENO_SET)
    return total


def _extraer(m: "re.Match[str]", patron: PatronCompilado, original: str) -> Dict[str, Any]:
    valores: Dict[str, Any] = {}
    for hueco in patron.huecos:
        inicio, fin = m.span(hueco.nombre)
        if inicio < 0:
            continue
        bruto = original[inicio:fin]
        if hueco.tipo == "uno":
            valores[hueco.nombre] = _crear_arg(bruto)
        elif hueco.tipo == "libre":
            valores[hueco.nombre] = _crear_arg(bruto.strip())
        elif hueco.tipo == "num":
            valores[hueco.nombre] = _a_numero(bruto)
        else:
            valores[hueco.nombre] = _separar_varios(bruto)
    return valores


def buscar(texto: str, reglas: Sequence[Regla]) -> Optional[Tuple[Regla, PatronCompilado, Dict[str, Any], str]]:
    """Encuentra la regla que mejor encaja, sin generar el comando.

    Si no encaja ninguna, prueba también la frase contada en primera persona:
    «entro en fotos» como «entrar en fotos», «voy a crear la carpeta web»
    como «crear la carpeta web».
    """
    encontrado = _buscar(texto, reglas)
    if encontrado is not None:
        return encontrado
    preparado = preparar(texto)
    for alternativa in en_infinitivo(preparado.original):
        encontrado = _buscar(alternativa, reglas)
        if encontrado is not None:
            return encontrado
    return None


def _buscar(texto: str, reglas: Sequence[Regla]) -> Optional[Tuple[Regla, PatronCompilado, Dict[str, Any], str]]:
    preparado = preparar(texto)
    if not preparado or len(preparado.original) > LONGITUD_MAXIMA:
        return None
    normalizado = " " + preparado.normalizado
    original = " " + preparado.original
    mejor = None
    mejor_puntos = None
    for indice, regla in enumerate(reglas):
        for patron in regla.compilados:
            m = patron.regex.fullmatch(normalizado)
            if m is None:
                continue
            puntos = (regla.prioridad, _puntuar(m, patron), -patron.n_libres, -patron.n_varios, -indice)
            if mejor_puntos is None or puntos > mejor_puntos:
                mejor_puntos = puntos
                mejor = (regla, patron, m)
    if mejor is None:
        return None
    regla, patron, m = mejor
    return regla, patron, _extraer(m, patron, original), preparado.original


def traducir(
    texto: str,
    reglas: Sequence[Regla],
    ctx: Contexto,
    citar: Callable[[Any], str] = citar_bash,
) -> Optional[Coincidencia]:
    """Traduce ``texto`` con la regla que mejor encaja, o devuelve None.

    Puede lanzar :class:`ErrorTraduccion` si la regla encaja pero no puede
    generar el comando (por ejemplo, "ejecutar .py" sin archivos .py).
    """
    encontrado = buscar(texto, reglas)
    if encontrado is None:
        return None
    regla, patron, valores, limpio = encontrado
    comando = regla.generar(valores, ctx, citar)
    return Coincidencia(
        regla=regla,
        valores=valores,
        comando=comando,
        texto=limpio,
        peligroso=regla.es_peligrosa(valores, ctx),
        aviso=regla.texto_aviso(valores),
        patron=patron.texto,
    )


def frases_ejemplo(reglas: Iterable[Regla]) -> List[str]:
    """Todas las frases de ejemplo de las reglas que salen en la ayuda, sin repetir."""
    vistas: Dict[str, str] = {}
    for regla in reglas:
        if not regla.en_ayuda:
            continue
        for frase, _ in regla.ejemplos:
            vistas.setdefault(normalizar(frase), frase)
    return list(vistas.values())


def sugerir(texto: str, reglas: Sequence[Regla], n: int = 3, corte: float = 0.55) -> List[str]:
    """Frases de ejemplo parecidas a ``texto`` (para "¿quisiste decir...?")."""
    preparado = preparar(texto)
    if not preparado:
        return []
    frases = frases_ejemplo(reglas)
    por_clave = {normalizar(f): f for f in frases}
    objetivo = " ".join(preparado.normalizado.split())
    cercanas = difflib.get_close_matches(objetivo, list(por_clave), n=n, cutoff=corte)
    resultado = [por_clave[c] for c in cercanas]
    if len(resultado) < n:
        # Frases que empiezan con la misma palabra (mismo verbo).
        primera = objetivo.split()[0] if objetivo.split() else ""
        for clave, frase in por_clave.items():
            if len(resultado) >= n:
                break
            if primera and clave.split()[0] == primera and frase not in resultado:
                resultado.append(frase)
    return resultado
