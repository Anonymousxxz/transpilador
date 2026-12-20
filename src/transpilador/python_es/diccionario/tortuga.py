"""Dibujar con la tortuga: «avanza 100», «gira a la derecha 90»,
«dibuja un círculo de 50», «color rojo», «levanta el lápiz»...

(En Python: el módulo ``turtle``. Abre una ventana para dibujar.)

Los colores se dicen en español («rojo», «azul claro», «verde oscuro»...) y
se cambian por el nombre que entiende la ventana de dibujo al traducir la
frase. Si el color está en una variable, se cambia al ejecutar
(``_es.tortuga_color``). «La tortuga avanza 100» es lo mismo que «avanza 100».
"""

from __future__ import annotations

import ast
import keyword
import re
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Tuple

from ...normalizar import normalizar
from ..formas import definir_macros_py
from ..lexico import NUMERO, PALABRA, SIMBOLO, TEXTO, nombre_python
from ..nodos import Nodo, Resultado, nombre
from . import Entrada
from . import macros  # noqa: F401  (los sinónimos compartidos: <mostrar>...)

CATEGORIA = "Dibujar con la tortuga"

Valores = Dict[str, Any]

#: Todas las entradas usan el módulo de la tortuga (se importa solo).
TORTUGA = ("turtle",)

#: «avanza 100 sin pintar»: moverse con el lápiz levantado solo esa vez.
_FRASES_SIN_PINTAR = [
    "sin pintar", "sin dibujar", "sin trazar", "sin dejar rastro", "sin rastro", "sin dejar raya",
    "sin pintar nada", "con el lapiz levantado", "con el lapiz arriba", "con el lapiz subido",
]
_ARTICULOS = frozenset("el la los las lo un una unos unas".split())
_SIN_PINTAR = tuple(
    sorted(
        {tuple(w for w in normalizar(f).split() if w not in _ARTICULOS) for f in _FRASES_SIN_PINTAR},
        key=len,
        reverse=True,
    )
)

definir_macros_py(
    {
        "tortuga_avanzar": [
            "avanza", "avanzar", "avance", "adelante", "anda", "andar", "ande", "camina", "caminar", "camine",
            "muevete", "moverse", "mueve", "mover", "desplazate", "desplazarse",
        ],
        "tortuga_retroceder": ["retrocede", "retroceder", "retroceda", "recula", "recular", "recule"],
        "tortuga_girar": [
            "gira", "girar", "gire", "giro", "tuerce", "torcer", "tuerza", "dobla", "doblar",
            "voltea", "voltear", "rota", "rotar", "rote",
        ],
        "tortuga_ir": [
            "ve", "vete", "ir", "vaya", "anda", "andar", "camina", "caminar", "muevete", "moverse",
            "desplazate", "desplazarse", "dirigete", "dirigirse",
        ],
        "tortuga_volver": ["vuelve", "volver", "vuelva", "regresa", "regresar", "regrese", "ve", "vete", "ir"],
        "tortuga_dibujar": ["dibuja", "dibujar", "dibuje", "haz", "hacer", "traza", "trazar", "trace", "pinta", "pintar"],
        "tortuga_pasos": ["pasos", "paso", "puntos", "pixeles", "pixel", "px", "unidades", "unidad"],
        "tortuga_grados": ["grados", "grado"],
        "tortuga_lapiz": ["lapiz", "pincel", "pluma", "boli", "boligrafo", "rotulador"],
        "tortuga_adelante": [
            "hacia adelante", "adelante", "para adelante", "hacia delante", "para delante", "al frente",
            "hacia el frente", "recto", "todo recto",
        ],
        "tortuga_atras": ["hacia atras", "atras", "para atras", "marcha atras"],
        "tortuga_pulsar": [
            "pulse", "pulses", "pulsen", "se pulse", "presione", "presiones", "presionen", "se presione",
            "toque", "toques", "toquen", "se toque", "aprieten", "aprietes", "apriete",
        ],
        "tortuga_sin_pintar": _FRASES_SIN_PINTAR,
        "tortuga_clic": [
            "hagan clic", "haga clic", "hagas clic", "se haga clic", "hagan click", "haga click", "hagas click",
            "pinchen", "pinche", "pinches", "cliquen", "clique",
        ],
    }
)

# ---------------------------------------------------------------------------
# Colores
# ---------------------------------------------------------------------------

#: Color en español (sin tildes) → nombre del color para la ventana de dibujo.
COLORES: Dict[str, str] = {
    "rojo": "red",
    "azul": "blue",
    "verde": "green",
    "amarillo": "yellow",
    "negro": "black",
    "blanco": "white",
    "naranja": "orange",
    "anaranjado": "orange",
    "morado": "purple",
    "purpura": "purple",
    "violeta": "violet",
    "lila": "plum",
    "rosa": "pink",
    "rosado": "pink",
    "marron": "brown",
    "cafe": "brown",
    "castano": "brown",
    "gris": "gray",
    "celeste": "skyblue",
    "dorado": "gold",
    "oro": "gold",
    "plateado": "gray75",
    "plata": "gray75",
    "cian": "cyan",
    "magenta": "magenta",
    "fucsia": "magenta",
    "turquesa": "turquoise",
    "granate": "maroon",
    "burdeos": "maroon",
    "beis": "beige",
    "beige": "beige",
    "salmon": "salmon",
    "coral": "coral",
    "caqui": "khaki",
    "lima": "limegreen",
    "azul claro": "lightblue",
    "azul oscuro": "darkblue",
    "azul marino": "navy",
    "azul cielo": "skyblue",
    "verde claro": "lightgreen",
    "verde oscuro": "darkgreen",
    "verde lima": "limegreen",
    "rojo oscuro": "darkred",
    "gris claro": "lightgray",
    "gris oscuro": "darkgray",
    "rosa claro": "lightpink",
    "rosa fuerte": "hotpink",
    "amarillo claro": "lightyellow",
    "naranja oscuro": "darkorange",
    "morado oscuro": "darkviolet",
    "violeta oscuro": "darkviolet",
    "rojo claro": "lightcoral",
    "rojo vivo": "red",
    "marron claro": "chocolate",
    "marron oscuro": "saddlebrown",
    "naranja claro": "lightsalmon",
    "morado claro": "mediumpurple",
    "amarillo oscuro": "goldenrod",
    "rosa oscuro": "deeppink",
    "cian claro": "lightcyan",
    "cian oscuro": "darkcyan",
    "turquesa oscuro": "darkturquoise",
    "azul real": "royalblue",
    "azul acero": "steelblue",
    "azul turquesa": "turquoise",
    "azul celeste": "skyblue",
    "verde oliva": "olivedrab",
    "oliva": "olivedrab",
    "verde agua": "aquamarine",
    "aguamarina": "aquamarine",
    "verde azulado": "darkcyan",
    "verde bosque": "forestgreen",
    "verde botella": "darkgreen",
    "verde mar": "seagreen",
    "tomate": "tomato",
    "chocolate": "chocolate",
    "marfil": "ivory",
    "anil": "#4b0082",
    "indigo": "#4b0082",
    "carmesi": "#dc143c",
}

_PALABRAS_COLOR = frozenset(p for clave in COLORES for p in clave.split()) | {"claro", "oscuro"}
#: Nombres que ya entiende la ventana de dibujo (por si alguien los escribe tal cual).
_COLORES_DIRECTOS = frozenset(COLORES.values()) | {"grey", "lightgrey", "darkgrey"}
#: Palabras que se saltan delante de un color: «de color rojo», «el rojo».
_ANTES_DE_COLOR = frozenset("de del color el la los las un una en con".split())
#: «color al azar»: un color distinto cada vez.
_AL_AZAR = {("al", "azar"), ("aleatorio",), ("aleatoria",), ("cualquiera",), ("a", "suerte"), ("sorpresa",)}
_COLOR_AL_AZAR = "(random.random(), random.random(), random.random())"


def _base_color(palabra: str) -> str:
    """«rojas» → «rojo», «azules» → «azul», «clara» → «claro»."""
    candidatos = [palabra]
    if palabra.endswith("es"):
        candidatos.append(palabra[:-2])
    if palabra.endswith("s"):
        candidatos.append(palabra[:-1])
    for candidato in list(candidatos):
        if candidato.endswith("a"):
            candidatos.append(candidato[:-1] + "o")
    for candidato in candidatos:
        if candidato in _PALABRAS_COLOR:
            return candidato
    return palabra


def _color_de_palabras(palabras: Sequence[str]) -> Optional[str]:
    lista = list(palabras)
    while lista and lista[0] in _ANTES_DE_COLOR:
        lista.pop(0)
    if not lista:
        return None
    if len(lista) == 1 and lista[0] in _COLORES_DIRECTOS:
        return lista[0]
    return COLORES.get(" ".join(_base_color(p) for p in lista))


def nombre_color(texto: str) -> Optional[str]:
    """El nombre del color para la ventana de dibujo: «Azul claro» → ``lightblue``.

    Devuelve None si el texto no es un color conocido.
    """
    return _color_de_palabras(re.findall(r"[^\W\d_]+", normalizar(texto)))


# ---------------------------------------------------------------------------
# Ayudas para leer los huecos
# ---------------------------------------------------------------------------

#: Palabras que no pueden empezar una cantidad («anda a x» no es avanzar «a por x»).
_NO_EMPIEZA_CANTIDAD = frozenset("a al hasta hacia de del en por con para sin y e o".split())
#: Medidas que se usan mucho como nombre de variable aunque el diccionario las
#: conozca: «avanza lado» avanza lo que valga «lado» (aunque todavía no exista).
_MEDIDAS = frozenset(
    "lado lados radio diametro tamano largo ancho alto altura anchura distancia angulo giro vueltas "
    "longitud medida grosor velocidad paso".split()
)


def _saltar(p: Any, i: int, j: int, palabras: FrozenSet[str]) -> int:
    """Salta las palabras de relleno del principio del trozo ``i..j``."""
    while i < j and p.t[i].tipo == PALABRA and p.t[i].clave in palabras:
        i += 1
    return i


def _claves(p: Any, i: int, j: int) -> Optional[Tuple[str, ...]]:
    """Las palabras del trozo (None si hay algo que no es una palabra)."""
    if i >= j or any(t.tipo != PALABRA for t in p.t[i:j]):
        return None
    return tuple(t.clave for t in p.t[i:j])


def _cantidad(n: Optional[Nodo], p: Any, variable: bool = True) -> Optional[Nodo]:
    """Un número (o una cuenta, o una variable) para avanzar, girar...

    Con ``variable``, una palabra suelta desconocida se toma como una variable
    que todavía no existe (así, al ejecutar, el aviso dice que no existe).
    """
    if n is None:
        return None
    if 0 <= n.inicio < len(p.t) and p.t[n.inicio].tipo == PALABRA and p.t[n.inicio].clave in _NO_EMPIEZA_CANTIDAD:
        return None
    if n.desconocido:
        if not variable or n.fin - n.inicio != 1 or len(n.desconocidas) != 1:
            return None
        t = p.t[n.inicio]
        if t.tipo != PALABRA:
            return None
        if t.clave not in _MEDIDAS and (t.clave in p.dic.palabras or t.clave in p.dic.claves_sentencia):
            return None
        if t.original[:1].isupper():
            return None  # un nombre propio es un texto, no una cantidad
        real = p.sim.nombre_nuevo(t.original)
        if not real.isidentifier() or keyword.iskeyword(real):
            return None
        return nombre(real, inicio=n.inicio, fin=n.fin)
    if n.dudoso:
        return None
    if n.es_literal and (isinstance(n.valor, bool) or not isinstance(n.valor, (int, float))):
        return None
    if n.tipo in ("str", "bool", "none", "list", "dict", "set", "tuple", "func", "clase", "modulo", "range"):
        return None
    return n


def _cantidad_en(p: Any, i: int, j: int, variable: bool = True) -> Optional[Nodo]:
    if i >= j:
        return None
    return _cantidad(p.expresion_completa(i, j), p, variable)


def _negativo(n: Nodo, p: Any) -> str:
    entero = p.entero(n)
    if entero is not None:
        return repr(-entero)
    if n.es_literal and isinstance(n.valor, float):
        return repr(-n.valor)
    return "-" + p.envolver(n)


def _numeros_sueltos(p: Any, i: int, j: int) -> Optional[List[float]]:
    """«255, 128, 0» o «255 128 0»: solo números, separados por comas o espacios."""
    valores: List[float] = []
    tras_numero = False
    for t in p.t[i:j]:
        if t.tipo == SIMBOLO and t.clave == "," and tras_numero:
            tras_numero = False
            continue
        if t.tipo != NUMERO:
            return None
        try:
            valores.append(float(t.clave))
        except ValueError:
            return None
        tras_numero = True
    return valores if valores and tras_numero else None


def _rgb(numeros: Sequence[float]) -> str:
    """Tres números de color. De 0 a 255 (lo normal en los programas de dibujo) se
    pasan a la escala de 0 a 1, que es la que usa la ventana de dibujo."""
    if any(c > 1 for c in numeros):
        partes: List[Any] = [round(max(0.0, min(1.0, c / 255)), 4) for c in numeros]
    else:
        partes = [int(c) if c == int(c) else c for c in numeros]
    return "(%s)" % ", ".join(repr(c) for c in partes)


def _codigo_color(p: Any, i: int, j: int) -> Optional[Tuple[str, FrozenSet[str]]]:
    """El código de un color dicho en las piezas ``i..j`` (y lo que hay que importar)."""
    i = _saltar(p, i, j, _ANTES_DE_COLOR | {"rgb"})
    if i >= j:
        return None
    piezas = p.t[i:j]
    if len(piezas) == 1 and piezas[0].tipo == TEXTO:
        contenido = piezas[0].clave.strip()
        return repr(nombre_color(contenido) or contenido), frozenset()
    numeros = _numeros_sueltos(p, i, j)
    if numeros is not None:
        return (_rgb(numeros), frozenset()) if len(numeros) == 3 else None
    claves = _claves(p, i, j)
    if claves is not None:
        ingles = _color_de_palabras(claves)
        if ingles:
            return repr(ingles), frozenset()
        if claves in _AL_AZAR:
            return _COLOR_AL_AZAR, frozenset(["random"])
    n = p.expresion_completa(i, j)
    if n is None or n.desconocido or n.dudoso or n.desconocidas:
        return None
    if n.es_literal:
        if isinstance(n.valor, str):
            return repr(nombre_color(n.valor) or n.valor), frozenset()
        return None
    if n.tipo in ("int", "float", "bool", "none", "dict", "set", "func", "clase", "modulo", "range"):
        return None
    if n.tipo == "tuple":
        try:
            valor = ast.literal_eval(n.codigo)
        except (ValueError, SyntaxError):
            valor = None
        if (
            isinstance(valor, tuple)
            and len(valor) == 3
            and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in valor)
        ):
            return _rgb(valor), n.importa
    return "_es.tortuga_color(%s)" % n.codigo, n.importa


def _colores(p: Any, i: int, j: int, cuantos: int = 2) -> Optional[Tuple[List[str], FrozenSet[str]]]:
    """Uno o dos colores: «rojo» o «rojo y amarillo» (el del lápiz y el del relleno)."""
    unico = _codigo_color(p, i, j)
    if unico is not None:
        return [unico[0]], unico[1]
    if cuantos < 2:
        return None
    for k in range(i + 1, j - 1):
        if p.t[k].clave not in ("y", "e", ",", "con"):
            continue
        a = _codigo_color(p, i, k)
        b = _codigo_color(p, k + 1, j)
        if a is not None and b is not None:
            return [a[0], b[0]], a[1] | b[1]
    return None


def _primera_palabra(p: Any) -> str:
    """La primera palabra de la orden que se está traduciendo."""
    inicio = p.actual[0]
    return p.t[inicio].clave if 0 <= inicio < len(p.t) else ""


def _claves_orden(p: Any) -> List[str]:
    """Las palabras (y los «=») de la orden que se está traduciendo."""
    inicio, fin = p.actual
    return [t.clave for t in p.t[inicio:fin] if t.tipo == PALABRA or t.clave == "="]


def _es_variable(p: Any, palabra: str) -> bool:
    return p.sim.buscar(palabra) is not None


def _es_funcion_propia(p: Any, palabra: str) -> Optional[str]:
    """El nombre real si ``palabra`` es una función que ha creado la persona («cuadrado»)."""
    encontrado = p.sim.buscar(palabra)
    if encontrado is not None and encontrado[1] in ("func", "clase"):
        return encontrado[0]
    return None


def _tortuga_en_uso(p: Any) -> bool:
    """True si el programa (o la sesión) ya ha usado la tortuga antes de esta orden."""
    encontrado = p.sim.buscar("turtle")
    return encontrado is not None and encontrado[1] == "modulo"


#: Verbos con los que también se guarda un valor en una variable («pon x a 5»).
_VERBOS_GUARDAR = frozenset("pon poner cambia cambiar asigna asignar establece fija fijar deja dejar".split())
_CONECTORES_GUARDAR = frozenset(["a", "al", "como", "="])
#: Palabras que dejan claro que se habla del dibujo («la velocidad de la tortuga»).
_PALABRAS_DE_DIBUJO = frozenset(
    "tortuga lapiz pincel pluma boli boligrafo rotulador dibujo ventana pantalla lienzo trazo linea raya".split()
)


def _para_la_tortuga(p: Any, sujeto: str) -> bool:
    """False si la orden se entiende mejor como guardar un valor en la variable ``sujeto``.

    «pon la velocidad a 5» también es guardar 5 en «velocidad». Es de la
    tortuga si se nombra el dibujo («de la tortuga», «del lápiz»...) o si el
    programa ya usa la tortuga; nunca si ``sujeto`` ya es una variable.
    """
    claves = _claves_orden(p)
    if not claves or claves[0] not in _VERBOS_GUARDAR:
        return True
    if not any(c in _CONECTORES_GUARDAR for c in claves[1:]):
        return True  # «pon el color rojo»: así no se guarda nada
    if any(c in _PALABRAS_DE_DIBUJO for c in claves[1:]):
        return True
    if _es_variable(p, sujeto):
        return False
    return _tortuga_en_uso(p)


def _con_importa(codigo: str, importa: FrozenSet[str]) -> Any:
    return Resultado(codigo, importa=importa) if importa else codigo


# ---------------------------------------------------------------------------
# Funciones de código
# ---------------------------------------------------------------------------


def _inicio_sin_pintar(p: Any, i: int, j: int) -> Optional[int]:
    """Dónde empieza el «sin pintar» (o «con el lápiz levantado»...) del final de ``i..j``."""
    piezas = [(k, p.t[k].clave) for k in range(i, j) if not (p.t[k].tipo == PALABRA and p.t[k].clave in _ARTICULOS)]
    for frase in _SIN_PINTAR:
        cola = piezas[-len(frase):]
        if len(cola) == len(frase) and all(p.t[k].tipo == PALABRA for k, _ in cola):
            if tuple(c for _, c in cola) == frase:
                return cola[0][0]
    return None


def _sin_pintar(p: Any) -> bool:
    """True si la orden acaba en «sin pintar» (o «con el lápiz levantado»...)."""
    inicio, fin = p.actual
    return _inicio_sin_pintar(p, inicio, fin) is not None


def _quitar_sin_pintar(p: Any, i: int, j: int) -> int:
    """El final de ``i..j`` sin el «sin pintar» de detrás (si lo tiene)."""
    k = _inicio_sin_pintar(p, i, j)
    return k if k is not None and k > i else j


def _moverse(p: Any, orden: str) -> str:
    """La orden de moverse; con «sin pintar», con el lápiz levantado solo para ese
    movimiento (después, el lápiz queda como estaba)."""
    if not _sin_pintar(p):
        return orden
    return "_pintaba = turtle.isdown()\nturtle.penup()\n%s\nif _pintaba:\n    turtle.pendown()" % orden


def _orden(metodo: str, defecto: Optional[str] = None, moverse: bool = False):
    """``turtle.metodo(n)``; sin cantidad, ``defecto`` (o no encaja).

    Con ``moverse``, entiende también «... sin pintar».
    """

    def codigo(v: Valores, p: Any) -> Optional[str]:
        if "n" not in v:
            if defecto is None:
                return None
            orden = "turtle.%s(%s)" % (metodo, defecto)
        else:
            n = _cantidad(v["n"], p)
            if n is None:
                return None
            orden = "turtle.%s(%s)" % (metodo, n.codigo)
        return _moverse(p, orden) if moverse else orden

    return codigo


def _poner_color(metodo: str, sujeto: str = "color", cuantos: int = 1):
    """``turtle.color('red')``: el color dicho en español (o el de una variable)."""

    def codigo(v: Valores, p: Any) -> Any:
        c: Nodo = v["c"]
        if not _para_la_tortuga(p, sujeto):
            return None  # «cambia el color a rojo» sin dibujo: es guardar un valor en «color»
        leidos = _colores(p, c.inicio, c.fin, cuantos)
        if leidos is None:
            return None
        codigos, importa = leidos
        return _con_importa("turtle.%s(%s)" % (metodo, ", ".join(codigos)), importa)

    return codigo


_VELOCIDADES = {
    ("maxima",): 0, ("la", "maxima"): 0, ("maxima", "posible"): 0, ("rapidisima",): 0, ("instantanea",): 0,
    ("rapida",): 10, ("rapido",): 10, ("alta",): 10, ("deprisa",): 10,
    ("normal",): 6, ("media",): 6,
    ("lenta",): 3, ("lento",): 3, ("baja",): 3, ("despacio",): 3,
    ("minima",): 1, ("la", "minima"): 1, ("muy", "lenta"): 1, ("muy", "lento"): 1, ("muy", "despacio"): 1,
}
_ANTES_DE_VELOCIDAD = frozenset("de del la el tortuga dibujo".split())


def _velocidad(v: Valores, p: Any) -> Optional[str]:
    if not _para_la_tortuga(p, "velocidad"):
        return None
    c: Nodo = v["v"]
    i = _saltar(p, c.inicio, c.fin, _ANTES_DE_VELOCIDAD)
    claves = _claves(p, i, c.fin)
    if claves in _VELOCIDADES:
        return "turtle.speed(%d)" % _VELOCIDADES[claves]
    n = _cantidad_en(p, i, c.fin, variable=False)
    return "turtle.speed(%s)" % n.codigo if n is not None else None


_GROSORES = {
    ("fino",): 1, ("fina",): 1, ("delgado",): 1, ("delgada",): 1, ("normal",): 1, ("muy", "fino"): 1,
    ("muy", "fina"): 1, ("medio",): 3, ("mediano",): 3, ("grueso",): 5, ("gruesa",): 5, ("gordo",): 5,
    ("gorda",): 5, ("muy", "grueso"): 10, ("muy", "gruesa"): 10, ("muy", "gordo"): 10, ("muy", "gorda"): 10,
}
_ANTES_DE_GROSOR = frozenset("de del el la lapiz pincel linea trazo raya".split())


def _grosor(v: Valores, p: Any) -> Optional[str]:
    if "g" not in v:
        return _grosor_palabra(p)
    if not _para_la_tortuga(p, "grosor"):
        return None
    c: Nodo = v["g"]
    i = _saltar(p, c.inicio, c.fin, _ANTES_DE_GROSOR)
    j = c.fin
    if j > i and p.t[j - 1].clave in ("pixeles", "pixel", "px", "puntos", "de", "grosor"):
        j -= 1
    claves = _claves(p, i, j)
    if claves in _GROSORES:
        return "turtle.pensize(%d)" % _GROSORES[claves]
    n = _cantidad_en(p, i, j, variable=False)
    return "turtle.pensize(%s)" % n.codigo if n is not None else None


def _grosor_palabra(p: Any) -> Optional[str]:
    """«lápiz grueso», «trazo muy fino»: el grosor dicho con palabras."""
    inicio, fin = p.actual
    claves = _claves(p, inicio + 1, fin)
    return "turtle.pensize(%d)" % _GROSORES[claves] if claves in _GROSORES else None


_ANTES_DE_RADIO = frozenset("de del radio con el un una tamano".split())
_ANTES_DE_LADO = frozenset("a al hacia por la el mano su".split())


def _radio_y_lado(p: Any, i: int, j: int, defecto: str = "50") -> Optional[str]:
    """El radio dicho en ``i..j`` («de radio 50», «de 50 hacia la derecha»)."""
    derecha = False
    if j > i and p.t[j - 1].tipo == PALABRA and p.t[j - 1].clave in ("derecha", "izquierda"):
        derecha = p.t[j - 1].clave == "derecha"
        j -= 1
        while j > i and p.t[j - 1].tipo == PALABRA and p.t[j - 1].clave in _ANTES_DE_LADO:
            j -= 1
    i = _saltar(p, i, j, _ANTES_DE_RADIO)
    if j > i and p.t[j - 1].tipo == PALABRA and p.t[j - 1].clave in ("pasos", "pixeles", "puntos", "px"):
        j -= 1
    if i >= j:
        radio = defecto
        if derecha:
            radio = "-" + radio
        return radio
    n = _cantidad_en(p, i, j)
    if n is None:
        return None
    return _negativo(n, p) if derecha else n.codigo


def _circulo(v: Valores, p: Any) -> Optional[str]:
    resto = v.get("resto")
    radio = "50" if resto is None else _radio_y_lado(p, resto.inicio, resto.fin)
    if radio is None:
        return None
    return "turtle.circle(%s)" % radio


def _arco(grados: Optional[str]):
    """Medio círculo, un cuarto de círculo o un arco de los grados que se digan."""

    def codigo(v: Valores, p: Any) -> Optional[str]:
        r = _cantidad(v["r"], p)
        if r is None:
            return None
        if grados is not None:
            return "turtle.circle(%s, %s)" % (r.codigo, grados)
        g = _cantidad(v["g"], p)
        if g is None:
            return None
        return "turtle.circle(%s, %s)" % (r.codigo, g.codigo)

    return codigo


_ANTES_DE_TAMANO = frozenset("de del tamano un una el la".split())


def _punto(v: Valores, p: Any) -> Any:
    resto = v.get("resto")
    if resto is None:
        return "turtle.dot()"
    i = _saltar(p, resto.inicio, resto.fin, _ANTES_DE_TAMANO)
    j = resto.fin
    if i >= j:
        return "turtle.dot()"
    color = _codigo_color(p, i, j)
    if color is not None:
        return _con_importa("turtle.dot(%s)" % color[0], color[1])
    tamano = _cantidad_en(p, i, j)
    if tamano is not None:
        return "turtle.dot(%s)" % tamano.codigo
    for k in range(i + 1, j):
        # «de 20 rojo», «de 20 de color rojo», «de tamaño 20 y rojo»
        tamano = _cantidad_en(p, i, k)
        if tamano is not None:
            resto_color = _saltar(p, k, j, frozenset(["y", "e"]))
            color = _codigo_color(p, resto_color, j)
            if color is not None:
                return _con_importa("turtle.dot(%s, %s)" % (tamano.codigo, color[0]), color[1])
        # «rojo de 20», «rojo de tamaño 20»
        color = _codigo_color(p, i, k)
        if color is not None:
            inicio_tamano = _saltar(p, k, j, _ANTES_DE_TAMANO | {"y", "e"})
            tamano = _cantidad_en(p, inicio_tamano, j)
            if tamano is not None:
                return _con_importa("turtle.dot(%s, %s)" % (tamano.codigo, color[0]), color[1])
    return None


def _coma_decimal(n: Nodo, p: Any) -> Optional[Tuple[str, str]]:
    """«0,0» se lee como un número decimal; para ir a un punto son dos números."""
    if not (n.es_literal and isinstance(n.valor, float)):
        return None
    texto = p.texto_original(n.inicio, n.fin).replace(" ", "")
    m = re.fullmatch(r"(-?\d+),(\d+)", texto)
    if not m:
        return None
    return str(int(m.group(1))), str(int(m.group(2)))


#: Palabras que se saltan delante de un punto: «al punto 100, 50», «a la posición x, y».
_ANTES_DE_PUNTO = frozenset("el la un una punto posicion coordenadas coordenada sitio lugar".split())


def _dos_numeros(p: Any, i: int, j: int) -> Optional[Tuple[str, str]]:
    """«100 50» o «-100 -20»: dos números seguidos, sin coma."""
    numeros: List[str] = []
    k = i
    while k < j:
        signo = ""
        if p.t[k].tipo == SIMBOLO and p.t[k].clave == "-" and k + 1 < j:
            signo = "-"
            k += 1
        if p.t[k].tipo != NUMERO:
            return None
        numeros.append(signo + p.t[k].clave)
        k += 1
    if len(numeros) != 2:
        return None
    return numeros[0], numeros[1]


def _argumentos_punto(p: Any, i: int, j: int) -> Optional[List[str]]:
    """Un punto dicho en ``i..j``: «100, 50», «100 50», «100 y 50», «0,0» o una
    variable que guarda el punto. Devuelve ``[x, y]`` o ``[punto]``."""
    i = _saltar(p, i, j, _ANTES_DE_PUNTO)
    if i >= j:
        return None
    for k in range(i + 1, j - 1):
        t = p.t[k]
        if (t.tipo == SIMBOLO and t.clave == ",") or (t.tipo == PALABRA and t.clave in ("y", "e")):
            x = _cantidad_en(p, i, k)
            y = _cantidad_en(p, k + 1, j)
            if x is not None and y is not None:
                return [x.codigo, y.codigo]
    dos = _dos_numeros(p, i, j)
    if dos is not None:
        return list(dos)
    q = p.expresion_completa(i, j)
    if q is None:
        return None
    partes = _coma_decimal(q, p)
    if partes is not None:
        return list(partes)
    if q.desconocido or q.dudoso or q.desconocidas or q.es_literal:
        return None
    if q.tipo in ("int", "float", "str", "bool", "none", "dict", "set", "func", "clase", "modulo", "range"):
        return None
    return [q.codigo]


def _ir_a(v: Valores, p: Any) -> Optional[str]:
    if "q" not in v:
        x = _cantidad(v["x"], p)
        y = _cantidad(v["y"], p)
        if x is None or y is None:
            return None
        return _moverse(p, "turtle.goto(%s, %s)" % (x.codigo, y.codigo))
    q: Nodo = v["q"]
    argumentos = _argumentos_punto(p, q.inicio, _quitar_sin_pintar(p, q.inicio, q.fin))
    if argumentos is None:
        return None
    return _moverse(p, "turtle.goto(%s)" % ", ".join(argumentos))


#: Palabras que pueden ser el sitio al que se vuelve: «vuelve al centro».
_SITIOS_DE_INICIO = ("centro", "inicio", "origen")


def _volver_al_centro(v: Valores, p: Any) -> Optional[str]:
    claves = _claves_orden(p)
    sitio = next((c for c in claves if c in _SITIOS_DE_INICIO), "")
    if sitio and _es_variable(p, sitio):
        return None  # «ve al centro» con una variable «centro»: es ir a ese punto
    if sitio == "inicio" and p.sim.bucles and not _tortuga_en_uso(p):
        return None  # dentro de un bucle, «vuelve al inicio» puede ser pasar a la siguiente vuelta
    return _moverse(p, "turtle.home()")


def _ir_a_un_lado(metodo: str):
    def codigo(v: Valores, p: Any) -> Optional[str]:
        n = _cantidad(v["n"], p)
        return _moverse(p, "turtle.%s(%s)" % (metodo, n.codigo)) if n is not None else None

    return codigo


_DIRECCIONES = {
    "arriba": 90, "norte": 90, "abajo": 270, "sur": 270, "derecha": 0, "este": 0, "izquierda": 180,
    "oeste": 180, "noreste": 45, "nordeste": 45, "noroeste": 135, "suroeste": 225, "sudoeste": 225,
    "sureste": 315, "sudeste": 315,
}
_ANTES_DE_DIRECCION = frozenset("el la lo a al hacia de del".split())


#: «gira hacia arriba» mira hacia arriba; «gira hacia la derecha» es girar 90 grados.
_VERBOS_GIRAR = frozenset(
    "gira girar gire giro tuerce torcer tuerza dobla doblar voltea voltear rota rotar rote girate vuelvete".split()
)


def _mirar(v: Valores, p: Any) -> Optional[str]:
    d: Nodo = v["d"]
    girando = _primera_palabra(p) in _VERBOS_GIRAR
    i = _saltar(p, d.inicio, d.fin, _ANTES_DE_DIRECCION)
    j = d.fin
    claves = _claves(p, i, j)
    if claves is not None and len(claves) == 1 and claves[0] in _DIRECCIONES:
        if girando and claves[0] in ("derecha", "izquierda"):
            return None
        return "turtle.setheading(%d)" % _DIRECCIONES[claves[0]]
    if claves in (("centro",), ("origen",)) and not _es_variable(p, claves[0]):
        return "turtle.setheading(turtle.towards(0, 0))"
    k = _saltar(p, i, j, _ANTES_DE_PUNTO)
    punto = _argumentos_punto(p, k, j)
    if punto is not None and (k > i or len(punto) == 2):
        return "turtle.setheading(turtle.towards(%s))" % ", ".join(punto)
    if girando:
        return None
    if j > i and p.t[j - 1].clave in ("grados", "grado"):
        j -= 1
    n = _cantidad_en(p, i, j, variable=False)
    return "turtle.setheading(%s)" % n.codigo if n is not None else None


def _empezar_relleno(v: Valores, p: Any) -> Any:
    c = v.get("c")
    if c is None:
        return "turtle.begin_fill()"
    leido = _codigo_color(p, c.inicio, c.fin)
    if leido is None:
        return None
    return _con_importa("turtle.fillcolor(%s)\nturtle.begin_fill()" % leido[0], leido[1])


def _bloque_relleno(v: Valores, p: Any) -> Any:
    c = v.get("c")
    if c is None:
        return "with _es.tortuga_relleno(turtle):"
    leido = _codigo_color(p, c.inicio, c.fin)
    if leido is None:
        return None
    return _con_importa("with _es.tortuga_relleno(turtle, %s):" % leido[0], leido[1])


_VERBOS_MOSTRAR = frozenset("muestra muestrame mostrar ensena ensename ensenar".split())


def _mostrar_tortuga(v: Valores, p: Any) -> Optional[str]:
    if _primera_palabra(p) in _VERBOS_MOSTRAR and (_es_variable(p, "tortuga") or not _tortuga_en_uso(p)):
        return None  # «muestra la tortuga» sin dibujo: es enseñar ese texto (o la variable)
    return "turtle.showturtle()"


def _borrar_dibujo(v: Valores, p: Any) -> Optional[str]:
    if "pantalla" in _claves_orden(p) and not _tortuga_en_uso(p):
        return None  # sin dibujo, «limpia la pantalla» es la de la terminal
    return "turtle.clear()"


_FORMAS = {
    "tortuga": "turtle", "flecha": "arrow", "circulo": "circle", "redonda": "circle", "redondo": "circle",
    "bola": "circle", "pelota": "circle", "cuadrado": "square", "cuadrada": "square", "triangulo": "triangle",
    "triangular": "triangle", "clasica": "classic", "clasico": "classic", "normal": "classic",
    "original": "classic",
}
_ANTES_DE_FORMA = frozenset("de del a al en un una el la".split())


def _forma(v: Valores, p: Any) -> Optional[str]:
    if not _para_la_tortuga(p, "forma"):
        return None
    s: Nodo = v["s"]
    i = _saltar(p, s.inicio, s.fin, _ANTES_DE_FORMA)
    claves = _claves(p, i, s.fin)
    if claves is None or len(claves) != 1 or claves[0] not in _FORMAS:
        return None
    return "turtle.shape(%r)" % _FORMAS[claves[0]]


_CENTRADO = frozenset(["centrado", "centrada", "centro"])


def _escribir(v: Valores, p: Any) -> Optional[str]:
    t: Nodo = v["t"]
    if t.dudoso:
        return None
    argumentos = [p.texto_de(t)]
    fin = p.actual[1]
    if any(x.tipo == PALABRA and x.clave in _CENTRADO for x in p.t[t.fin:fin]):
        argumentos.append("align='center'")
    if "s" in v:
        s = _cantidad(v["s"], p)
        if s is None:
            return None
        argumentos.append("font=('Arial', %s, 'normal')" % s.codigo)
    return "turtle.write(%s)" % ", ".join(argumentos)


def _titulo(v: Valores, p: Any) -> Optional[str]:
    if not _para_la_tortuga(p, "titulo"):
        return None
    t: Nodo = v["t"]
    if t.dudoso:
        return None
    return "turtle.title(%s)" % p.texto_de(t)


def _ventana(v: Valores, p: Any) -> Optional[str]:
    ancho = _cantidad(v["w"], p)
    alto = _cantidad(v["h"], p)
    if ancho is None or alto is None:
        return None
    return "turtle.setup(%s, %s)" % (ancho.codigo, alto.codigo)


def _imagen_de_fondo(v: Valores, p: Any) -> Optional[str]:
    r: Nodo = v["r"]
    piezas = p.t[r.inicio:r.fin]
    if len(piezas) == 1 and piezas[0].tipo == TEXTO:
        return "turtle.bgpic(%r)" % piezas[0].clave
    if len(piezas) == 1 and piezas[0].tipo == PALABRA:
        encontrado = p.sim.buscar(piezas[0].original)
        if encontrado is not None:
            return "turtle.bgpic(%s)" % encontrado[0]
    texto = p.texto_original(r.inicio, r.fin).strip()
    if not re.fullmatch(r"[\w./\\:-]+\.(gif|png|ppm|pgm)", texto, re.IGNORECASE):
        return None
    return "turtle.bgpic(%r)" % texto


def _distancia(v: Valores, p: Any) -> Optional[Nodo]:
    if "q" in v:
        q: Nodo = v["q"]
        partes = _coma_decimal(q, p)
        if partes is not None:
            return p.nodo("turtle.distance(%s, %s)" % partes, "float")
        if q.desconocido or q.dudoso or q.es_literal or q.tipo in ("int", "float", "str", "bool", "none"):
            return None
        return p.nodo("turtle.distance(%s)" % q.codigo, "float", [q])
    x = _cantidad(v["x"], p)
    y = _cantidad(v["y"], p)
    if x is None or y is None:
        return None
    return p.nodo("turtle.distance(%s, %s)" % (x.codigo, y.codigo), "float", [x, y])


#: Teclas dichas en español → nombre de la tecla para la ventana de dibujo.
_TECLAS = {
    "arriba": "Up", "flecha arriba": "Up", "abajo": "Down", "flecha abajo": "Down", "izquierda": "Left",
    "flecha izquierda": "Left", "derecha": "Right", "flecha derecha": "Right", "espacio": "space",
    "barra espaciadora": "space", "intro": "Return", "enter": "Return", "escape": "Escape", "esc": "Escape",
    "tabulador": "Tab", "borrar": "BackSpace", "retroceso": "BackSpace",
}
_ANTES_DE_TECLA = frozenset("la el una un tecla de del boton".split())


def _tecla(p: Any, i: int, j: int) -> Optional[str]:
    i = _saltar(p, i, j, _ANTES_DE_TECLA)
    if i >= j:
        return None
    piezas = p.t[i:j]
    if len(piezas) == 1 and piezas[0].tipo == TEXTO and len(piezas[0].clave) == 1:
        return piezas[0].clave
    claves = _claves(p, i, j)
    if claves is None:
        if len(piezas) == 1 and piezas[0].tipo == NUMERO and len(piezas[0].original) == 1:
            return piezas[0].original
        return None
    texto = " ".join(claves)
    if texto in _TECLAS:
        return _TECLAS[texto]
    if len(claves) == 1 and len(claves[0]) == 1:
        return claves[0]
    if len(claves) == 2 and claves[0] == "letra" and len(claves[1]) == 1:
        return claves[1]
    return None


def _funcion_evento(f: Nodo, p: Any) -> Optional[str]:
    """La función que se llama al pulsar una tecla o hacer clic."""
    if f.tipo == "func" and f.nombre_simple:
        return f.codigo
    if f.desconocido and len(f.desconocidas) == 1 and isinstance(f.valor, str) and f.fin - f.inicio == 1:
        real = nombre_python(f.valor)  # una función que se define más abajo
        return real if real.isidentifier() else None
    return None


def _al_pulsar(v: Valores, p: Any) -> Optional[str]:
    k: Nodo = v["k"]
    tecla = _tecla(p, k.inicio, k.fin)
    funcion = _funcion_evento(v["f"], p)
    if tecla is None or funcion is None:
        return None
    return "turtle.onkey(%s, %r)\nturtle.listen()" % (funcion, tecla)


def _al_hacer_clic(v: Valores, p: Any) -> Optional[str]:
    funcion = _funcion_evento(v["f"], p)
    return "turtle.onscreenclick(%s)" % funcion if funcion is not None else None


def _vueltas(lados: int, lado: str, giro: str) -> str:
    return "for _ in range(%d):\n    turtle.forward(%s)\n    turtle.left(%s)" % (lados, lado, giro)


def _giro_de(lados: int) -> str:
    return str(360 // lados) if 360 % lados == 0 else "360 / %d" % lados


def _lado(v: Valores, p: Any, defecto: str) -> Optional[str]:
    if "n" not in v:
        return defecto
    n = _cantidad(v["n"], p)
    return n.codigo if n is not None else None


def _figura(lados: int, defecto: str = "100"):
    def codigo(v: Valores, p: Any) -> Optional[str]:
        lado = _lado(v, p, defecto)
        return _vueltas(lados, lado, _giro_de(lados)) if lado is not None else None

    return codigo


_POLIGONOS = {
    "triangulo": 3, "cuadrado": 4, "pentagono": 5, "hexagono": 6, "heptagono": 7, "octogono": 8,
    "octagono": 8, "eneagono": 9, "nonagono": 9, "decagono": 10, "dodecagono": 12,
}


def _poligono(v: Valores, p: Any) -> Optional[str]:
    if "k" in v:
        k = p.entero(v["k"])
        if k is None or k < 3:
            return None
        lados = k
    else:
        inicio, fin = p.actual
        lados = next((_POLIGONOS[t.clave] for t in p.t[inicio:fin] if t.tipo == PALABRA and t.clave in _POLIGONOS), 0)
        if not lados:
            return None
    lado = _lado(v, p, "50")
    return _vueltas(lados, lado, _giro_de(lados)) if lado is not None else None


def _rectangulo(v: Valores, p: Any) -> Optional[str]:
    a = _cantidad(v["a"], p)
    b = _cantidad(v["b"], p)
    if a is None or b is None:
        return None
    return (
        "for _ in range(2):\n    turtle.forward(%s)\n    turtle.left(90)\n    turtle.forward(%s)\n    turtle.left(90)"
        % (a.codigo, b.codigo)
    )


def _estrella(v: Valores, p: Any) -> Optional[str]:
    lado = _lado(v, p, "100")
    if lado is None:
        return None
    return "for _ in range(5):\n    turtle.forward(%s)\n    turtle.right(144)" % lado


def _la_tortuga(v: Valores, p: Any) -> Any:
    """«La tortuga avanza 100», «tortuga, gira a la derecha»: lo mismo que la orden sola.

    También varias seguidas: «la tortuga avanza 100 y gira a la derecha».
    """
    orden: Nodo = v["orden"]
    analisis = p.sentencias(orden.inicio, orden.fin)
    if analisis is None or not analisis.lista or analisis.penalizacion:
        return None
    codigos: List[str] = []
    importa: FrozenSet[str] = frozenset()
    for s in analisis.lista:
        if s.clase != "sentencia" or s.entrada is None or not any(s.entrada is e for e in ENTRADAS):
            return None
        if getattr(s.entrada.codigo, "original", None) is _la_tortuga:
            return None
        codigos.append(s.codigo)
        importa |= frozenset(s.importa)
    return Resultado("\n".join(codigos), importa=importa)


# ---------------------------------------------------------------------------
# Entradas
# ---------------------------------------------------------------------------

_DE_LA_TORTUGA = "(de|del) [la] tortuga"

ENTRADAS: List[Entrada] = [
    # --- Moverse -----------------------------------------------------------
    Entrada(
        python="turtle.forward(n)",
        formas=[
            "<tortuga_avanzar> {n} [<tortuga_pasos>]",
            "<tortuga_avanzar> (hacia|para) (adelante|delante) {n} [<tortuga_pasos>]",
            "<tortuga_avanzar> {n} [<tortuga_pasos>] <tortuga_adelante>",
            "(ve|vete|ir|sigue|seguir|tira) <tortuga_adelante> {n} [<tortuga_pasos>]",
            "da {n} <tortuga_pasos> [<tortuga_adelante>]",
            "(mueve|mover|lleva|llevar|desplaza|desplazar) [a] tortuga {n} [<tortuga_pasos>] [<tortuga_adelante>]",
            "<tortuga_dibujar> [una] (linea|raya|recta) [recta] [de] {n} [<tortuga_pasos>]",
        ],
        codigo=_orden("forward"),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="La tortuga avanza hacia donde mira (y pinta la raya si el lápiz está bajado)",
        nota="Se puede decir con pasos o sin ellos: «avanza 100», «anda 100 pasos», «adelante 50».",
        ejemplos=[
            ("avanza 100", "turtle.forward(100)"),
            ("adelante 100", "turtle.forward(100)"),
            ("anda 100 pasos", "turtle.forward(100)"),
            ("camina x pasos hacia adelante", "turtle.forward(x)"),
            ("dibuja una línea de 80", "turtle.forward(80)"),
        ],
    ),
    Entrada(
        python="turtle.backward(n)",
        formas=[
            "<tortuga_retroceder> {n} [<tortuga_pasos>]",
            "<tortuga_avanzar> {n} [<tortuga_pasos>] <tortuga_atras>",
            "(<tortuga_avanzar>|ve|vete|ir|vuelve|volver|da) <tortuga_atras> {n} [<tortuga_pasos>]",
            "da {n} <tortuga_pasos> <tortuga_atras>",
            "<tortuga_atras> {n} [<tortuga_pasos>]",
            "(retrocede|retroceder) {n} [<tortuga_pasos>] <tortuga_atras>",
        ],
        codigo=_orden("backward"),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="La tortuga va hacia atrás sin darse la vuelta",
        ejemplos=[
            ("retrocede 50", "turtle.backward(50)"),
            ("anda 30 pasos hacia atrás", "turtle.backward(30)"),
            ("marcha atrás 20", "turtle.backward(20)"),
        ],
    ),
    Entrada(
        python="turtle.right(grados)",
        formas=[
            "<tortuga_girar> [hacia|para|a] derecha [{n} [<tortuga_grados>]]",
            "<tortuga_girar> {n} [<tortuga_grados>] [hacia|para|a] derecha",
            "derecha {n} [<tortuga_grados>]",
            "<tortuga_girar> {n} [<tortuga_grados>]",
            "giraderecha [{n}]",
        ],
        codigo=_orden("right", "90"),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="La tortuga gira a la derecha, como las agujas del reloj (90 grados si no se dice cuánto)",
        nota="«gira 45» sin decir hacia dónde también gira a la derecha.",
        ejemplos=[
            ("gira a la derecha 90", "turtle.right(90)"),
            ("gira 90 grados a la derecha", "turtle.right(90)"),
            ("derecha 90", "turtle.right(90)"),
            ("gira a la derecha", "turtle.right(90)"),
            ("tuerce 45 hacia la derecha", "turtle.right(45)"),
        ],
    ),
    Entrada(
        python="turtle.left(grados)",
        formas=[
            "<tortuga_girar> [hacia|para|a] izquierda [{n} [<tortuga_grados>]]",
            "<tortuga_girar> {n} [<tortuga_grados>] [hacia|para|a] izquierda",
            "izquierda {n} [<tortuga_grados>]",
            "giraizquierda [{n}]",
        ],
        codigo=_orden("left", "90"),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="La tortuga gira a la izquierda (90 grados si no se dice cuánto)",
        ejemplos=[
            ("gira a la izquierda 90", "turtle.left(90)"),
            ("gira 60 grados a la izquierda", "turtle.left(60)"),
            ("izquierda 120", "turtle.left(120)"),
            ("gira a la izquierda", "turtle.left(90)"),
        ],
    ),
    Entrada(
        python="turtle.right(180)",
        formas=["(da|dar|haz|hacer|gira|girar|date) media vuelta", "(date|da|dar|dale) la vuelta"],
        codigo="turtle.right(180)",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="La tortuga se da la vuelta y mira hacia el otro lado",
        ejemplos=[("da media vuelta", "turtle.right(180)")],
    ),
    Entrada(
        python="turtle.goto(x, y)",
        formas=[
            "<tortuga_ir> (a|al|hasta|hacia) [punto|posicion|coordenadas|coordenada|sitio|lugar] {x} , {y}",
            "<tortuga_ir> (a|al|hasta) [punto|posicion|coordenadas|coordenada] {x} (y|e) {y}",
            "<tortuga_ir> (a|al|hasta) (x|equis) {x} [,] (y|ye) {y}",
            "(colocate|ponte|situate|posicionate|coloca|pon|lleva|mueve) [a] [tortuga] (en|a|al) [punto|posicion|coordenadas] {x} , {y}",
            "<tortuga_ir> (a|al|hasta) [punto|posicion|coordenadas|coordenada] {q}",
            "(colocate|ponte|situate|posicionate) (en|a|al) [punto|posicion|coordenadas] {q}",
        ],
        codigo=_ir_a,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="La tortuga va a un punto: primero la distancia a lo ancho y luego a lo alto (el centro es 0, 0)",
        nota="Si el lápiz está bajado, pinta el camino. Con «0,0» sin espacio también entiende dos números.",
        ejemplos=[
            ("ve a 0, 0", "turtle.goto(0, 0)"),
            ("ve al punto 100, 50", "turtle.goto(100, 50)"),
            ("ve a x 30 y -40", "turtle.goto(30, -40)"),
            ("colócate en -100, 20", "turtle.goto(-100, 20)"),
        ],
    ),
    Entrada(
        python="turtle.setx(x)",
        formas=[
            "(<tortuga_ir>|mueve la tortuga) (en|por la) horizontal (a|al|hasta) {n}",
            "(pon|cambia) [la] (x|equis) de [la] tortuga (a|en) {n}",
        ],
        codigo=_ir_a_un_lado("setx"),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Mueve la tortuga a lo ancho hasta ese punto, sin cambiar la altura",
        ejemplos=[("ve en horizontal hasta 100", "turtle.setx(100)")],
    ),
    Entrada(
        python="turtle.sety(y)",
        formas=[
            "(<tortuga_ir>|mueve la tortuga) (en|por la) vertical (a|al|hasta) {n}",
            "(pon|cambia) [la] (coordenada y|altura) de [la] tortuga (a|en) {n}",
        ],
        codigo=_ir_a_un_lado("sety"),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Mueve la tortuga a lo alto hasta ese punto, sin moverla a lo ancho",
        ejemplos=[("ve en vertical hasta 50", "turtle.sety(50)")],
    ),
    Entrada(
        python="turtle.home()",
        formas=[
            "<tortuga_volver> (al|a) (centro|inicio|origen)",
            "(colocate|ponte|situate) en el centro",
        ],
        codigo="turtle.home()",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="La tortuga vuelve al centro mirando a la derecha, como al principio",
        ejemplos=[("vuelve al centro", "turtle.home()"), ("ve al origen", "turtle.home()")],
    ),
    Entrada(
        python="turtle.setheading(grados)",
        formas=[
            "(mira|mirar|apunta|apuntar|orientate|ponte mirando|quedate mirando) hacia {d:texto}",
            "(mira|mirar|orientate) (a|al) {d:texto}",
            "(direccion|rumbo|orientacion) {d:texto}",
        ],
        codigo=_mirar,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="La tortuga mira hacia un lado (arriba, abajo, derecha, izquierda) o hacia unos grados",
        nota="0 grados es la derecha, 90 arriba, 180 la izquierda y 270 abajo. También vale norte, sur, este y oeste.",
        ejemplos=[
            ("mira hacia arriba", "turtle.setheading(90)"),
            ("mira al oeste", "turtle.setheading(180)"),
            ("apunta hacia 45 grados", "turtle.setheading(45)"),
            ("dirección 270", "turtle.setheading(270)"),
        ],
    ),
    # --- El lápiz -----------------------------------------------------------
    Entrada(
        python="turtle.penup()",
        formas=[
            "(levanta|levantar|levante|sube|subir|suba|alza|alzar|quita|quitar) [el] <tortuga_lapiz>",
            "<tortuga_lapiz> (arriba|levantado|fuera|alzado)",
            "(deja|dejar|para|parar) de (pintar|dibujar|trazar)",
            "no (pintes|dibujes|pintar|dibujar|pinte|dibuje)",
            "subelapiz",
        ],
        codigo="turtle.penup()",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Levanta el lápiz: la tortuga se mueve sin pintar",
        ejemplos=[("levanta el lápiz", "turtle.penup()"), ("deja de pintar", "turtle.penup()")],
    ),
    Entrada(
        python="turtle.pendown()",
        formas=[
            "(baja|bajar|baje|apoya|apoyar|pon|poner) [el] <tortuga_lapiz>",
            "<tortuga_lapiz> (abajo|bajado|apoyado)",
            "(empieza|empezar|comienza|comenzar|vuelve|volver) a (pintar|dibujar|trazar)",
            "sigue (pintando|dibujando)",
            "bajalapiz",
        ],
        codigo="turtle.pendown()",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Baja el lápiz: la tortuga pinta al moverse",
        ejemplos=[("baja el lápiz", "turtle.pendown()"), ("empieza a pintar", "turtle.pendown()")],
    ),
    Entrada(
        python="turtle.pensize(grosor)",
        formas=[
            "grosor {g:texto}",
            "(lapiz|linea|trazo|raya) de grosor {g:texto}",
            "(lapiz|linea|trazo|raya) (fino|fina|delgado|delgada|grueso|gruesa|gordo|gorda|muy grueso|muy gruesa|muy fino|muy fina)",
            "(pon|poner|cambia|cambiar|usa|usar) [el] grosor [del lapiz|de la linea|del trazo] (a|en|de) {g:texto}",
        ],
        codigo=_grosor,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Lo gruesa que pinta la tortuga (1 es fino; 5, gordo)",
        nota="También se puede decir con palabras: lápiz fino, lápiz grueso, lápiz muy grueso.",
        ejemplos=[
            ("grosor 3", "turtle.pensize(3)"),
            ("grosor del lápiz 5", "turtle.pensize(5)"),
            ("lápiz grueso", "turtle.pensize(5)"),
        ],
    ),
    # --- Colores ------------------------------------------------------------
    Entrada(
        python="turtle.color(color)",
        formas=[
            "color {c:texto}",
            "(colorea|colorear|pinta|pintar|dibuja|dibujar|traza|trazar) (de|en|con) {c:texto}",
            "(usa|usar|pon|poner|elige|elegir|escoge|escoger|coge|coger|toma|tomar) [el] color {c:texto}",
            "(cambia|cambiar) [el] color (a|al|por) {c:texto}",
            "(cambia|cambiar) (a|al) [color] {c:texto}",
        ],
        codigo=_poner_color("color", "color", 2),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Cambia el color con el que pinta y rellena la tortuga",
        nota=(
            "Colores: rojo, azul, verde, amarillo, negro, blanco, naranja, morado, violeta, lila, rosa, marrón, "
            "gris, celeste, dorado, plateado, cian, magenta, turquesa, granate... y con «claro» u «oscuro» detrás "
            "(azul claro, verde oscuro). Con dos colores («rojo y amarillo»), el segundo es el del relleno. "
            "«Color al azar» elige uno distinto cada vez."
        ),
        ejemplos=[
            ("color rojo", "turtle.color('red')"),
            ("pinta de rojo", "turtle.color('red')"),
            ("usa el color azul", "turtle.color('blue')"),
            ("color azul claro", "turtle.color('lightblue')"),
            ("color rojo y amarillo", "turtle.color('red', 'yellow')"),
            ("color al azar", "turtle.color((random.random(), random.random(), random.random()))"),
        ],
    ),
    Entrada(
        python="turtle.pencolor(color)",
        formas=[
            "color (de|del) (lapiz|pincel|linea|trazo|raya|borde) {c:texto}",
            "<tortuga_lapiz> [de color] {c:texto}",
            "(pinta|dibuja|traza) (las lineas|el trazo|el borde) (de|en|con) {c:texto}",
        ],
        codigo=_poner_color("pencolor"),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Cambia solo el color de las rayas que pinta la tortuga",
        ejemplos=[("color del lápiz verde", "turtle.pencolor('green')"), ("lápiz negro", "turtle.pencolor('black')")],
    ),
    Entrada(
        python="turtle.fillcolor(color)",
        formas=[
            "color (de|del|para el) relleno {c:texto}",
            "relleno [de color|de|en] {c:texto}",
            "(pon|poner|cambia|cambiar|usa|usar) [el] (relleno|color de relleno) (de|a|en) {c:texto}",
        ],
        codigo=_poner_color("fillcolor", "relleno"),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Elige el color con el que se rellenarán las figuras (sin empezar a rellenar todavía)",
        ejemplos=[("color de relleno amarillo", "turtle.fillcolor('yellow')"), ("relleno verde", "turtle.fillcolor('green')")],
    ),
    Entrada(
        python="turtle.bgcolor(color)",
        formas=[
            "fondo [de pantalla|de la ventana|del dibujo] {c:texto}",
            "color (de|del) fondo {c:texto}",
            "(pinta|pintar|colorea|colorear|pon|poner|cambia|cambiar) [el] fondo [de|en|a|al|con] {c:texto}",
        ],
        codigo=_poner_color("bgcolor", "fondo"),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Cambia el color del fondo de la ventana de dibujo",
        ejemplos=[("fondo negro", "turtle.bgcolor('black')"), ("pinta el fondo de azul oscuro", "turtle.bgcolor('darkblue')")],
    ),
    Entrada(
        python="turtle.bgpic('imagen.gif')",
        formas=["(imagen|foto|dibujo) de fondo {r:texto}", "(pon|poner|usa|usar) [la] (imagen|foto) {r:texto} de fondo"],
        codigo=_imagen_de_fondo,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Pone una imagen (gif o png) de fondo en la ventana de dibujo",
        ejemplos=[("imagen de fondo playa.gif", "turtle.bgpic('playa.gif')")],
    ),
    # --- Rellenar -----------------------------------------------------------
    Entrada(
        python="turtle.begin_fill()",
        formas=[
            "(empieza|empezar|comienza|comenzar|inicia|iniciar) (a rellenar|el relleno|relleno|rellenar) [(de|con|en) {c:texto}]",
            "(rellena|rellenar|rellenalo|rellenala|rellenando) (de|con|en) {c:texto}",
        ],
        codigo=_empezar_relleno,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Empieza una figura rellena: lo que se dibuje hasta acabar el relleno se pinta por dentro",
        nota="Por ejemplo: «rellena de azul», luego la figura, y al final «acaba el relleno».",
        ejemplos=[
            ("rellena de azul", "turtle.fillcolor('blue')\nturtle.begin_fill()"),
            ("empieza a rellenar", "turtle.begin_fill()"),
            ("empieza a rellenar de verde", "turtle.fillcolor('green')\nturtle.begin_fill()"),
        ],
    ),
    Entrada(
        python="turtle.end_fill()",
        formas=[
            "(acaba|acabar|completa|completar) el relleno",
            "(acaba|acabar|deja|dejar|para|parar) de rellenar",
            "rellena (la figura|el dibujo|ya)",
        ],
        codigo="turtle.end_fill()",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Acaba la figura rellena y la pinta por dentro",
        ejemplos=[("acaba el relleno", "turtle.end_fill()"), ("deja de rellenar", "turtle.end_fill()")],
    ),
    Entrada(
        python="with relleno: ...",
        formas=["con relleno [[de|en|color|de color] {c:texto}]", "rellenando [[de|con|en] {c:texto}]"],
        codigo=_bloque_relleno,
        clase="bloque",
        bloque="relleno",
        importa=TORTUGA,
        descripcion="Lo que se dibuja dentro del bloque sale relleno (del color que se diga)",
        nota="Por ejemplo: «con relleno rojo: repite 4 veces: avanza 100, gira a la derecha. fin. fin.»",
        ejemplos=[
            ("con relleno azul", "with _es.tortuga_relleno(turtle, 'blue'):\n    pass"),
            ("con relleno rojo: avanza 100", "with _es.tortuga_relleno(turtle, 'red'):\n    turtle.forward(100)"),
        ],
    ),
    # --- Círculos, puntos y figuras -------------------------------------------
    Entrada(
        python="turtle.circle(radio)",
        formas=[
            "(circulo|circunferencia) {resto:texto}",
            "<tortuga_dibujar> [un|una] (circulo|circunferencia) [{resto:texto}]",
        ],
        codigo=_circulo,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Dibuja un círculo del radio que se diga (50 si no se dice); el centro queda a la izquierda",
        nota="«hacia la derecha» lo dibuja hacia el otro lado.",
        ejemplos=[
            ("círculo de radio 50", "turtle.circle(50)"),
            ("haz un círculo de 50", "turtle.circle(50)"),
            ("dibuja un círculo", "turtle.circle(50)"),
            ("círculo de 30 hacia la derecha", "turtle.circle(-30)"),
        ],
    ),
    Entrada(
        python="turtle.circle(radio, grados)",
        formas=[
            "[<tortuga_dibujar>] [un] arco de [radio] {r} (y|con|de) {g} <tortuga_grados>",
            "[<tortuga_dibujar>] [un] arco de {g} <tortuga_grados> (y|con|de) radio {r}",
        ],
        codigo=_arco(None),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Dibuja solo un trozo de círculo (un arco) de los grados que se digan",
        ejemplos=[("arco de radio 50 y 90 grados", "turtle.circle(50, 90)"), ("dibuja un arco de 180 grados de radio 40", "turtle.circle(40, 180)")],
    ),
    Entrada(
        python="turtle.circle(radio, 180)",
        formas=[
            "[<tortuga_dibujar>] [un] (medio circulo|semicirculo|media circunferencia|semicircunferencia) [de] [radio] {r}",
        ],
        codigo=_arco("180"),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Dibuja medio círculo",
        ejemplos=[("medio círculo de 50", "turtle.circle(50, 180)")],
    ),
    Entrada(
        python="turtle.circle(radio, 90)",
        formas=["[<tortuga_dibujar>] [un] cuarto de (circulo|circunferencia) [de] [radio] {r}"],
        codigo=_arco("90"),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Dibuja un cuarto de círculo",
        ejemplos=[("dibuja un cuarto de círculo de radio 60", "turtle.circle(60, 90)")],
    ),
    Entrada(
        python="turtle.dot(tamaño, color)",
        formas=[
            "(haz|hacer|dibuja|dibujar|pinta|pintar|pon|poner|marca|marcar) [un] punto [{resto:texto}]",
            "punto {resto:texto}",
        ],
        codigo=_punto,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Pinta un punto redondo donde está la tortuga (del tamaño y color que se digan)",
        ejemplos=[
            ("punto de 10", "turtle.dot(10)"),
            ("haz un punto rojo", "turtle.dot('red')"),
            ("pon un punto de 20 azul", "turtle.dot(20, 'blue')"),
        ],
    ),
    Entrada(
        python="for _ in range(4): forward(n); left(90)",
        formas=["<tortuga_dibujar> [un] cuadrado [[de lado|de|con lado|lado] {n} [<tortuga_pasos>]]"],
        codigo=_figura(4),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Dibuja un cuadrado del lado que se diga (100 si no se dice)",
        ejemplos=[("dibuja un cuadrado de 100", "for _ in range(4):\n    turtle.forward(100)\n    turtle.left(90)")],
    ),
    Entrada(
        python="for _ in range(3): forward(n); left(120)",
        formas=["<tortuga_dibujar> [un] triangulo [equilatero] [[de lado|de|con lado|lado] {n} [<tortuga_pasos>]]"],
        codigo=_figura(3),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Dibuja un triángulo con los tres lados iguales",
        ejemplos=[("haz un triángulo de 80", "for _ in range(3):\n    turtle.forward(80)\n    turtle.left(120)")],
    ),
    Entrada(
        python="for _ in range(2): forward(a); left(90); forward(b); left(90)",
        formas=["<tortuga_dibujar> [un] rectangulo [de] {a} (por|x) {b}"],
        codigo=_rectangulo,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Dibuja un rectángulo: primero lo ancho y luego lo alto",
        ejemplos=[
            (
                "dibuja un rectángulo de 100 por 50",
                "for _ in range(2):\n    turtle.forward(100)\n    turtle.left(90)\n    turtle.forward(50)\n    turtle.left(90)",
            )
        ],
    ),
    Entrada(
        python="for _ in range(lados): forward(n); left(360 / lados)",
        formas=[
            "<tortuga_dibujar> [un] poligono [regular] de {k} lados [(de|con lado|de lado|lado) {n} [<tortuga_pasos>]]",
            "<tortuga_dibujar> [un] (pentagono|hexagono|heptagono|octogono|octagono|eneagono|nonagono|decagono|dodecagono) [[de lado|de|con lado|lado] {n} [<tortuga_pasos>]]",
        ],
        codigo=_poligono,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Dibuja una figura con todos los lados iguales (pentágono, hexágono, octógono...)",
        ejemplos=[
            ("dibuja un hexágono de 50", "for _ in range(6):\n    turtle.forward(50)\n    turtle.left(60)"),
            ("haz un polígono de 7 lados de 40", "for _ in range(7):\n    turtle.forward(40)\n    turtle.left(360 / 7)"),
        ],
    ),
    Entrada(
        python="for _ in range(5): forward(n); right(144)",
        formas=["<tortuga_dibujar> [una] estrella [[de lado|de|con lado|lado] {n} [<tortuga_pasos>]]"],
        codigo=_estrella,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Dibuja una estrella de cinco puntas",
        ejemplos=[("dibuja una estrella de 100", "for _ in range(5):\n    turtle.forward(100)\n    turtle.right(144)")],
    ),
    Entrada(
        python="turtle.stamp()",
        formas=[
            "(estampa|estampar|sella|sellar) [la tortuga]",
            "(deja|dejar|haz|hacer) (una huella|una marca|una copia|un sello|una estampa) [de la tortuga]",
        ],
        codigo="turtle.stamp()",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Deja pintada la silueta de la tortuga donde está",
        ejemplos=[("estampa", "turtle.stamp()"), ("deja una huella", "turtle.stamp()")],
    ),
    # --- Texto en el dibujo -----------------------------------------------------
    Entrada(
        python="turtle.write(texto)",
        formas=[
            "(rotula|rotular|rotule) {t:valor} [(con|de|a) (tamaño|letra|letras|tamaño de letra|letra de tamaño) {s}] [centrado|centrada|en el centro|al centro]",
            "escribe (en|sobre) [el] (dibujo|lienzo|ventana|tablero) {t:valor} [(con|de|a) (tamaño|letra|letras|tamaño de letra|letra de tamaño) {s}] [centrado|centrada|en el centro|al centro]",
            "escribe {t:valor} (en|sobre) [el] (dibujo|lienzo|ventana|tablero) [(con|de|a) (tamaño|letra|letras|tamaño de letra|letra de tamaño) {s}] [centrado|centrada]",
            "(pon|poner) [el] texto {t:valor} (en|sobre) [el] (dibujo|lienzo|ventana)",
        ],
        codigo=_escribir,
        clase="sentencia",
        importa=TORTUGA,
        texto_en=("t",),
        descripcion="Escribe un texto en el dibujo, donde está la tortuga",
        nota="Se puede decir el tamaño de la letra («con tamaño 20») y «centrado».",
        ejemplos=[
            ("rotula hola", "turtle.write('hola')"),
            ("escribe en el dibujo hola", "turtle.write('hola')"),
            ("rotula hola nombre", "turtle.write(f'hola {nombre}')"),
            ("rotula fin del juego con tamaño 30 centrado", "turtle.write('fin del juego', align='center', font=('Arial', 30, 'normal'))"),
        ],
    ),
    # --- La tortuga -------------------------------------------------------------
    Entrada(
        python="turtle.hideturtle()",
        formas=[
            "(esconde|esconder|oculta|ocultar) [a] [la] tortuga",
            "(escondete|ocultate|desaparece|hazte invisible|vuelvete invisible|se esconde|se oculta)",
            "tortuga invisible",
            "(haz|hacer|pon|poner) invisible [a] [la] tortuga",
            "ocultatortuga",
        ],
        codigo="turtle.hideturtle()",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Esconde la tortuga (lo dibujado se queda)",
        ejemplos=[("esconde la tortuga", "turtle.hideturtle()"), ("desaparece", "turtle.hideturtle()")],
    ),
    Entrada(
        python="turtle.showturtle()",
        formas=[
            "(muestra|muestrame|mostrar|enseña|enseñame|enseñar) [a] [la] tortuga",
            "(aparece|muestrate|hazte visible|vuelvete visible|se muestra)",
            "tortuga visible",
            "(haz|hacer|pon|poner) visible [a] [la] tortuga",
            "muestratortuga",
        ],
        codigo=_mostrar_tortuga,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Vuelve a enseñar la tortuga si estaba escondida",
        nota="«muestra la tortuga» la enseña cuando ya se está dibujando; si no, enseña ese texto.",
        ejemplos=[
            ("aparece", "turtle.showturtle()"),
            ("esconde la tortuga\nmuestra la tortuga", "turtle.hideturtle()\nturtle.showturtle()"),
        ],
    ),
    Entrada(
        python="turtle.shape('turtle')",
        formas=[
            "forma {s:texto}",
            "(cambia|cambiar|pon|poner|usa|usar|elige|elegir) [la] forma {s:texto}",
            "(conviertete|transformate) en {s:texto}",
            "(disfrazate|disfrazar) de {s:texto}",
        ],
        codigo=_forma,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Cambia el dibujo de la tortuga: tortuga, flecha, círculo, cuadrado, triángulo o clásica",
        ejemplos=[("forma de tortuga", "turtle.shape('turtle')"), ("pon la forma de flecha", "turtle.shape('arrow')")],
    ),
    Entrada(
        python="turtle.shapesize(veces)",
        formas=[
            "tamaño de [la] tortuga {n}",
            "tortuga (de tamaño|tamaño) {n}",
            "(agranda|agrandar|amplia|ampliar) [a] [la] tortuga [x|por] {n} [veces]",
        ],
        codigo=_orden("shapesize"),
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Hace la tortuga más grande o más pequeña (1 es su tamaño normal)",
        ejemplos=[("tamaño de la tortuga 3", "turtle.shapesize(3)")],
    ),
    Entrada(
        python="turtle.speed(velocidad)",
        formas=[
            "velocidad {v:texto}",
            "(pon|poner|cambia|cambiar|usa|usar) [la] velocidad (a|en|de) {v:texto}",
        ],
        codigo=_velocidad,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Lo rápido que se mueve la tortuga: de 1 (muy despacio) a 10 (rápido); 0 es lo más rápido",
        nota="También con palabras: velocidad máxima, rápida, normal, lenta o mínima.",
        ejemplos=[("velocidad 10", "turtle.speed(10)"), ("velocidad lenta", "turtle.speed(3)")],
    ),
    Entrada(
        python="turtle.speed(0)",
        formas=[
            "(lo mas rapido posible|a toda velocidad|a toda prisa|a la maxima velocidad|a maxima velocidad)",
            "(ve|anda|dibuja|pinta|muevete) (lo mas rapido posible|a toda velocidad|a toda prisa|muy rapido|rapidisimo)",
        ],
        codigo="turtle.speed(0)",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="La tortuga dibuja lo más rápido que puede",
        ejemplos=[("lo más rápido posible", "turtle.speed(0)"), ("dibuja a toda velocidad", "turtle.speed(0)")],
    ),
    Entrada(
        python="turtle.speed(1)",
        formas=[
            "(lo mas lento posible|a camara lenta|muy despacito)",
            "(ve|anda|dibuja|pinta|muevete) (lo mas lento posible|a camara lenta|muy despacio|despacito|despacio)",
        ],
        codigo="turtle.speed(1)",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="La tortuga va muy despacio (para ver bien cómo dibuja)",
        ejemplos=[("dibuja despacio", "turtle.speed(1)")],
    ),
    # --- Borrar y deshacer ------------------------------------------------------
    Entrada(
        python="turtle.clear()",
        formas=[
            "(borra|borrar|limpia|limpiar) [todo] [el|la] (dibujo|pantalla|lienzo|ventana|tablero)",
            "borrapantalla",
        ],
        codigo=_borrar_dibujo,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Borra lo dibujado (la tortuga se queda donde está)",
        nota="«limpia la pantalla» borra el dibujo si se está dibujando; si no, deja la terminal en blanco.",
        ejemplos=[
            ("borra el dibujo", "turtle.clear()"),
            ("avanza 100\nlimpia la pantalla", "turtle.forward(100)\nturtle.clear()"),
        ],
    ),
    Entrada(
        python="turtle.reset()",
        formas=[
            "(reinicia|reiniciar|resetea) [el|la] (dibujo|tortuga|pantalla|lienzo|todo)",
            "(empieza|empezar|comienza|comenzar) [el dibujo] de nuevo",
            "(borra|borrar|limpia|limpiar) todo y (vuelve|volver|ve) al centro",
        ],
        codigo="turtle.reset()",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Borra el dibujo y deja la tortuga en el centro, como al principio",
        ejemplos=[("reinicia el dibujo", "turtle.reset()"), ("empieza de nuevo", "turtle.reset()")],
    ),
    Entrada(
        python="turtle.undo()",
        formas=[
            "(deshaz|deshacer|deshazlo) [lo ultimo|el ultimo paso|el ultimo trazo|el ultimo movimiento]",
            "(borra|borrar|quita|quitar) (el ultimo paso|el ultimo trazo|el ultimo movimiento|la ultima raya|la ultima linea)",
        ],
        codigo="turtle.undo()",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Deshace lo último que hizo la tortuga",
        ejemplos=[("deshaz", "turtle.undo()"), ("borra el último paso", "turtle.undo()")],
    ),
    # --- La ventana -------------------------------------------------------------
    Entrada(
        python="turtle.done()",
        formas=[
            "(deja|dejar|manten|mantener) [el|la] (ventana|dibujo) (abierta|abierto|en pantalla|a la vista)",
            "no (cierres|cerrar|cierre) [el|la] (ventana|dibujo)",
            "(espera|esperar) [hasta] (a que|que) [se] (cierre|cierren|cierres) [el|la] (ventana|dibujo)",
        ],
        codigo="turtle.done()",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Deja la ventana del dibujo abierta hasta que se cierre (va al final del programa)",
        nota="Al ejecutar un programa guardado no hace falta: la ventana se queda abierta sola.",
        ejemplos=[("deja la ventana abierta", "turtle.done()"), ("espera a que cierre la ventana", "turtle.done()")],
    ),
    Entrada(
        python="turtle.exitonclick()",
        formas=[
            "(espera|esperar) [a] [un] (clic|click) para (salir|cerrar|acabar)",
            "(sal|salir) al hacer (clic|click)",
            "haz (clic|click) para (salir|cerrar|acabar)",
        ],
        codigo="turtle.exitonclick()",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Deja el dibujo abierto hasta que se haga clic en la ventana",
        ejemplos=[("espera un clic para salir", "turtle.exitonclick()")],
    ),
    Entrada(
        python="turtle.title('título')",
        formas=[
            "titulo [de la ventana|del dibujo] {t:valor}",
            "(pon|poner|cambia|cambiar) [el] titulo [de la ventana|del dibujo] [a] {t:valor}",
            "titula [la ventana|el dibujo] {t:valor}",
            "(ventana|dibujo) (titulada|titulado|llamada|llamado) {t:valor}",
        ],
        codigo=_titulo,
        clase="sentencia",
        importa=TORTUGA,
        texto_en=("t",),
        descripcion="Pone un título arriba de la ventana del dibujo",
        ejemplos=[("título de la ventana Mi dibujo", "turtle.title('Mi dibujo')")],
    ),
    Entrada(
        python="turtle.setup(ancho, alto)",
        formas=[
            "ventana de {w} (por|x) {h} [<tortuga_pasos>]",
            "tamaño de [la] ventana [de] {w} (por|x) {h} [<tortuga_pasos>]",
            "(haz|hacer|pon|poner) [la] ventana de {w} (por|x) {h} [<tortuga_pasos>]",
        ],
        codigo=_ventana,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Cambia el tamaño de la ventana del dibujo: ancho por alto",
        ejemplos=[("ventana de 800 por 600", "turtle.setup(800, 600)")],
    ),
    Entrada(
        python="turtle.setup(1.0, 1.0)",
        formas=["[ventana] [a|en] pantalla completa", "(pon|poner|haz|hacer) [la] ventana (a|en) pantalla completa"],
        codigo="turtle.setup(1.0, 1.0)",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Hace la ventana del dibujo tan grande como la pantalla",
        ejemplos=[("ventana a pantalla completa", "turtle.setup(1.0, 1.0)")],
    ),
    Entrada(
        python="turtle.tracer(0)",
        formas=[
            "(dibuja|dibujar|pinta|pintar) (sin animacion|de golpe|al instante|de una vez|sin esperar)",
            "sin animacion",
        ],
        codigo="turtle.tracer(0)",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Dibuja sin animación, todo de golpe (hay que actualizar el dibujo para verlo)",
        nota="Después de dibujar, «actualiza el dibujo» lo enseña entero.",
        ejemplos=[("dibuja de golpe", "turtle.tracer(0)")],
    ),
    Entrada(
        python="turtle.update()",
        formas=["(actualiza|actualizar|refresca|refrescar) [el|la] (dibujo|pantalla|ventana)"],
        codigo="turtle.update()",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Enseña lo dibujado hasta ahora (después de dibujar sin animación)",
        ejemplos=[("actualiza el dibujo", "turtle.update()")],
    ),
    # --- Teclas y clics -----------------------------------------------------------
    Entrada(
        python="turtle.onkey(función, tecla)",
        formas=[
            "cuando <tortuga_pulsar> [la tecla] {k:texto} (llama a|llama|haz|ejecuta|usa) {f}",
            "(al pulsar|si pulsa|si pulsan|si se pulsa) [la tecla] {k:texto} (llama a|llama|haz|ejecuta|usa) {f}",
        ],
        codigo=_al_pulsar,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Al pulsar una tecla (arriba, abajo, izquierda, derecha, espacio, una letra...) se hace una función",
        nota="Primero hay que crear la función. Para que funcione, la ventana del dibujo tiene que seguir abierta.",
        ejemplos=[("cuando pulse la tecla arriba llama a subir", "turtle.onkey(subir, 'Up')\nturtle.listen()")],
    ),
    Entrada(
        python="turtle.onscreenclick(función)",
        formas=["cuando <tortuga_clic> [en la ventana|en el dibujo|en la pantalla] (llama a|llama|haz|ejecuta|usa) {f}"],
        codigo=_al_hacer_clic,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Al hacer clic en la ventana se hace una función (recibe el punto donde se hizo clic)",
        ejemplos=[("cuando hagan clic llama a pintar", "turtle.onscreenclick(pintar)")],
    ),
    Entrada(
        python="turtle.onscreenclick(turtle.goto)",
        formas=[
            "(<tortuga_ir>|ve) (donde|adonde|a donde) <tortuga_clic>",
            "cuando <tortuga_clic> (ve|vete|muevete|anda) (alli|ahi|alla|hasta alli|hasta ahi)",
        ],
        codigo="turtle.onscreenclick(turtle.goto)",
        clase="sentencia",
        importa=TORTUGA,
        descripcion="La tortuga va a donde se haga clic (y pinta el camino si el lápiz está bajado)",
        ejemplos=[("ve donde hagan clic", "turtle.onscreenclick(turtle.goto)")],
    ),
    # --- Preguntar a la tortuga -------------------------------------------------
    Entrada(
        python="turtle.position()",
        formas=["(posicion|lugar|sitio) " + _DE_LA_TORTUGA, "donde (esta|estas) [la tortuga]"],
        codigo="turtle.position()",
        tipo="tuple",
        importa=TORTUGA,
        descripcion="Dónde está la tortuga (a lo ancho y a lo alto)",
        ejemplos=[("muestra la posición de la tortuga", "print(turtle.position())")],
    ),
    Entrada(
        python="turtle.xcor()",
        formas=["(x|equis|coordenada x|posicion x) " + _DE_LA_TORTUGA],
        codigo="turtle.xcor()",
        tipo="float",
        importa=TORTUGA,
        descripcion="Dónde está la tortuga a lo ancho",
        ejemplos=[("muestra la x de la tortuga", "print(turtle.xcor())")],
    ),
    Entrada(
        python="turtle.ycor()",
        formas=["(coordenada y|posicion y|altura) " + _DE_LA_TORTUGA],
        codigo="turtle.ycor()",
        tipo="float",
        importa=TORTUGA,
        descripcion="Dónde está la tortuga a lo alto",
        ejemplos=[("muestra la altura de la tortuga", "print(turtle.ycor())")],
    ),
    Entrada(
        python="turtle.heading()",
        formas=["(direccion|rumbo|orientacion|angulo) " + _DE_LA_TORTUGA, "hacia donde mira [la tortuga]"],
        codigo="turtle.heading()",
        tipo="float",
        importa=TORTUGA,
        descripcion="Hacia dónde mira la tortuga, en grados (0 es la derecha y 90, arriba)",
        ejemplos=[("muestra la dirección de la tortuga", "print(turtle.heading())")],
    ),
    Entrada(
        python="turtle.distance(x, y)",
        formas=[
            "(distancia|lo que falta) (a|al|hasta|hacia) [punto] {x} , {y}",
            "(distancia|lo que falta) (a|al|hasta|hacia) [punto] {q}",
        ],
        codigo=_distancia,
        tipo="float",
        importa=TORTUGA,
        descripcion="Lo lejos que está la tortuga de un punto",
        ejemplos=[("muestra la distancia a 100, 0", "print(turtle.distance(100, 0))")],
    ),
    Entrada(
        python="turtle.distance(0, 0)",
        formas=["(distancia|lo que falta) (al|hasta el) centro"],
        codigo="turtle.distance(0, 0)",
        tipo="float",
        importa=TORTUGA,
        descripcion="Lo lejos que está la tortuga del centro",
        ejemplos=[("muestra la distancia al centro", "print(turtle.distance(0, 0))")],
    ),
    Entrada(
        python="turtle.isdown()",
        formas=["(lapiz bajado|lapiz esta bajado|esta pintando|tortuga esta pintando|tortuga pinta)"],
        codigo="turtle.isdown()",
        tipo="bool",
        importa=TORTUGA,
        descripcion="Si el lápiz está bajado (si la tortuga pinta al moverse)",
        ejemplos=[("si el lápiz está bajado muestra pinta", "if turtle.isdown():\n    print('pinta')")],
    ),
    Entrada(
        python="turtle.isvisible()",
        formas=["(tortuga es visible|tortuga esta visible|se ve la tortuga|tortuga se ve)"],
        codigo="turtle.isvisible()",
        tipo="bool",
        importa=TORTUGA,
        descripcion="Si la tortuga se ve (o está escondida)",
        ejemplos=[("si la tortuga es visible esconde la tortuga", "if turtle.isvisible():\n    turtle.hideturtle()")],
    ),
    # --- «La tortuga ...» -----------------------------------------------------
    Entrada(
        python="(la tortuga hace algo)",
        formas=["[la] tortuga [,] {orden:texto}"],
        codigo=_la_tortuga,
        clase="sentencia",
        importa=TORTUGA,
        descripcion="Contarlo como una historia: «la tortuga avanza 100» es lo mismo que «avanza 100»",
        ejemplos=[
            ("la tortuga avanza 100", "turtle.forward(100)"),
            ("tortuga, gira a la izquierda", "turtle.left(90)"),
        ],
    ),
]


# ---------------------------------------------------------------------------
# Cada orden de la tortuga deja apuntado que el programa ya la usa
# ---------------------------------------------------------------------------

#: Lo que se apunta: el módulo de la tortuga ya está en uso (ver :func:`_tortuga_en_uso`).
_TORTUGA_EN_USO = ("turtle", "modulo")


def _apuntar_tortuga(codigo: Any) -> Any:
    """Envuelve el código de una orden para que deje apuntada la tortuga.

    Así, «cambia el color a rojo» después de «avanza 100» es de la tortuga
    (y en un programa que no dibuja, es guardar «rojo» en «color»).
    """

    def con_tortuga(v: Valores, p: Any) -> Any:
        r = codigo(v, p) if callable(codigo) else p.rellenar(codigo, v)
        if r is None:
            return None
        if not isinstance(r, Resultado):
            r = Resultado(r)
        if _TORTUGA_EN_USO not in r.define:
            r.define = list(r.define) + [_TORTUGA_EN_USO]
        return r

    con_tortuga.original = codigo  # type: ignore[attr-defined]
    return con_tortuga


for _entrada in ENTRADAS:
    if _entrada.clase in ("sentencia", "bloque"):
        _entrada.codigo = _apuntar_tortuga(_entrada.codigo)
del _entrada
