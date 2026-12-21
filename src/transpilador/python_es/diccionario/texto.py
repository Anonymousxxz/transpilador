"""Texto: mayúsculas, quitar espacios, letras por posición, buscar, comprobar, dar formato...

También qué tiene un texto (cifras, mayúsculas...), lo largo que es, el orden
alfabético y recorrer sus palabras o sus líneas.

Las posiciones se cuentan como las personas: la primera letra es la 1.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from ..formas import RELLENO, definir_macros_py
from ..lexico import NUMERO, PALABRA, SIMBOLO, TEXTO
from ..nodos import Destino, Nodo, Resultado, literal
from ...normalizar import normalizar
from . import ADJETIVO, COMPARACION, POSTFIJO, Entrada

CATEGORIA = "Texto"

Valores = Dict[str, Any]

#: Tipos a los que se les puede aplicar algo de texto (None: no se sabe).
_TEXTUALES = (None, "str", "objeto")
#: Tipos que nunca son un número.
_NO_NUMERO = ("str", "list", "dict", "set", "tuple", "range", "bool", "none", "func", "clase", "modulo")
#: Tipos que nunca son un texto ni un número.
_NO_ESCALAR = ("list", "dict", "set", "tuple", "range", "func", "clase", "modulo")
#: Tipos que nunca son un texto.
_NO_TEXTO = ("int", "float", "bool", "none") + _NO_ESCALAR

#: Las vocales, en minúsculas (con tildes y diéresis).
VOCALES = "aeiouáéíóúü"
_VOCALES = repr(VOCALES)

#: El abecedario español (con la ñ).
ABECEDARIO = "abcdefghijklmnñopqrstuvwxyz"

definir_macros_py(
    {
        "texto_letra": ["letra", "caracter", "simbolo"],
        "texto_letras": ["letras", "caracteres", "simbolos"],
        "texto_mayus": ["mayusculas", "mayuscula", "letras mayusculas", "letra mayuscula", "mayus"],
        "texto_minus": ["minusculas", "minuscula", "letras minusculas", "letra minuscula", "minus"],
        "texto_ordinal": [
            "primera", "primer", "primero", "segunda", "segundo", "tercera", "tercer", "tercero", "cuarta",
            "cuarto", "quinta", "quinto", "sexta", "sexto", "septima", "septimo", "octava", "octavo", "novena",
            "noveno", "decima", "decimo", "ultima", "ultimo", "penultima", "penultimo", "antepenultima",
            "antepenultimo",
        ],
        "texto_sin_mirar": [
            "sin mirar", "sin importar", "sin distinguir", "sin diferenciar", "sin tener en cuenta",
            "sin fijarse en", "sin hacer caso a", "sin hacer caso de", "sin contar", "ignorando", "da igual",
        ],
        "texto_pasar": [
            "pasa", "pasar", "pon", "poner", "convierte", "convertir", "cambia", "cambiar", "transforma",
            "transformar", "deja", "dejar",
        ],
        "texto_inicio": [
            "del principio", "al principio", "del inicio", "al inicio", "de delante", "delante", "por delante",
            "de la izquierda", "a la izquierda", "iniciales", "inicial", "de antes",
        ],
        "texto_final": [
            "del final", "al final", "de detras", "detras", "por detras", "de la derecha", "a la derecha",
            "finales", "final", "de despues",
        ],
        "texto_lados": [
            "de los lados", "a los lados", "sobrantes", "de sobra", "de los extremos", "de los bordes",
            "del principio y del final", "del principio y el final", "de principio y final",
            "al principio y al final", "de delante y de detras", "de alrededor",
        ],
    }
)

#: Posiciones con nombre (la primera es la 1; la última, la -1).
ORDINALES = {
    "primera": 1, "primer": 1, "primero": 1, "inicial": 1, "segunda": 2, "segundo": 2, "tercera": 3, "tercer": 3,
    "tercero": 3, "cuarta": 4, "cuarto": 4, "quinta": 5, "quinto": 5, "sexta": 6, "sexto": 6, "septima": 7,
    "septimo": 7, "octava": 8, "octavo": 8, "novena": 9, "noveno": 9, "decima": 10, "decimo": 10,
    "ultima": -1, "ultimo": -1, "final": -1, "penultima": -2, "penultimo": -2, "antepenultima": -3,
    "antepenultimo": -3,
}

#: Caracteres dichos con palabras: «sin comas», «cambia los espacios por guiones».
CARACTERES = {
    "espacio": " ", "espacios": " ", "blanco": " ", "blancos": " ", "espacio en blanco": " ",
    "espacios en blanco": " ", "coma": ",", "comas": ",", "punto": ".", "puntos": ".", "punto y coma": ";",
    "puntos y comas": ";", "puntos y coma": ";", "dos puntos": ":", "guion": "-", "guiones": "-",
    "guion bajo": "_", "guiones bajos": "_", "barra": "/", "barras": "/", "barra invertida": "\\",
    "barras invertidas": "\\", "asterisco": "*", "asteriscos": "*", "almohadilla": "#", "almohadillas": "#",
    "arroba": "@", "arrobas": "@", "comilla": '"', "comillas": '"', "comillas dobles": '"',
    "comilla simple": "'", "comillas simples": "'", "apostrofo": "'", "apostrofos": "'",
    "salto de linea": "\n", "saltos de linea": "\n", "tabulador": "\t", "tabuladores": "\t",
    "cero": "0", "ceros": "0", "igual": "=", "iguales": "=", "signo igual": "=", "signos igual": "=",
    "signo de igual": "=", "signos de igual": "=", "estrella": "*", "estrellas": "*",
}

#: Separadores para unir: «une palabras con comas» → «hola, adiós».
_UNIR_CON = dict(CARACTERES)
_UNIR_CON.update(
    {
        "coma": ", ", "comas": ", ", "punto y coma": "; ", "puntos y comas": "; ", "puntos y coma": "; ",
        "lineas": "\n", "linea": "\n", "renglones": "\n", "nada": "", "nada en medio": "",
    }
)

#: Lo que se puede quitar de un texto además de un carácter suelto.
_QUITAR_GRUPOS = {
    "vocales": "vocales", "consonantes": "consonantes", "numeros": "cifras", "cifras": "cifras",
    "digitos": "cifras", "tildes": "tildes", "acentos": "tildes", "signos de puntuacion": "signos",
    "puntuacion": "signos", "signos": "signos",
}

_PALABRAS_LETRA = frozenset("letra letras caracter caracteres simbolo simbolos signo signos".split())


# ---------------------------------------------------------------------------
# Ayudas para las funciones de código
# ---------------------------------------------------------------------------


def _textual(*nodos: Nodo) -> bool:
    return all(n.tipo in _TEXTUALES for n in nodos)


def _como_texto(x: Nodo, p: Any) -> str:
    """Código del valor como texto (un número se escribe como lo enseña «muestra»)."""
    if x.tipo == "str":
        return p.envolver(x)
    return "_es.texto(%s)" % x.codigo


def _palabras(p: Any, desde: Optional[int] = None) -> List[str]:
    """Las palabras (sin tildes ni mayúsculas) del trozo que se está traduciendo."""
    inicio, fin = p.actual
    if desde is not None:
        inicio = desde
    return [p.t[k].clave for k in range(max(inicio, 0), min(fin, len(p.t))) if p.t[k].tipo == PALABRA]


def _clave(n: Nodo) -> Optional[str]:
    """Las palabras de un texto suelto sin artículos: «las comas» → ``"comas"``."""
    if not (n.desconocido and isinstance(n.valor, str)):
        return None
    palabras = normalizar(n.valor).split()
    while palabras and (palabras[0] in RELLENO or palabras[0] in ("todas", "todos", "cada")):
        palabras.pop(0)
    return " ".join(palabras) or None


def _tras_palabra_letra(n: Nodo, p: Any) -> bool:
    """True si justo antes de ``n`` pone «letra», «carácter»... («la letra a»)."""
    k = n.inicio - 1
    while k >= 0 and p.t[k].tipo == PALABRA and p.t[k].clave in RELLENO:
        k -= 1
    return k >= 0 and p.t[k].tipo == PALABRA and p.t[k].clave in _PALABRAS_LETRA


def _letra_suelta(n: Nodo, p: Any) -> Nodo:
    """Una letra escrita sola es esa letra: «la letra a» → ``'a'``.

    Aunque haya una variable «a»: si delante pone «letra», o si la variable
    no es un texto (buscar o quitar el número 1 en un texto no tiene sentido).
    """
    k = n.inicio
    while k < n.fin - 1 and 0 <= k < len(p.t) and p.t[k].tipo == PALABRA and p.t[k].clave in RELLENO:
        k += 1  # «la a»: el artículo no cuenta
    if n.fin - k != 1 or not 0 <= k < len(p.t):
        return n
    t = p.t[k]
    if t.tipo != PALABRA or len(t.original) != 1 or not t.original.isalpha():
        return n
    if n.nombre_simple and n.tipo == "str" and not _tras_palabra_letra(n, p):
        return n
    return literal(t.original, inicio=n.inicio, fin=n.fin)


def _escrito(n: Nodo, p: Any) -> str:
    """Las palabras con las que se escribió ``n``, sin artículos: «los puntos» → ``"puntos"``."""
    palabras = [p.t[k].clave for k in range(max(n.inicio, 0), min(n.fin, len(p.t))) if p.t[k].tipo == PALABRA]
    while palabras and (palabras[0] in RELLENO or palabras[0] in ("todas", "todos", "cada")):
        palabras.pop(0)
    return " ".join(palabras)


def _caracter(n: Nodo, p: Any) -> Nodo:
    """Un carácter dicho con palabras («comas», «la letra a») o el valor tal cual."""
    n = _letra_suelta(n, p)
    clave = _clave(n)
    if clave is None and n.nombre_simple and n.tipo in _NO_TEXTO:
        # «frase sin puntos» aunque haya una variable «puntos» (un número):
        # quitar un número de un texto no tiene sentido; es el signo.
        clave = _escrito(n, p)
    if clave is not None and clave in CARACTERES:
        return literal(CARACTERES[clave], inicio=n.inicio, fin=n.fin)
    return n


def _suelto(n: Nodo) -> Nodo:
    """Palabras sueltas donde va un texto («busca mundo en texto»): son ese texto.

    No cuentan como palabras que no se entienden.
    """
    if n.desconocido and n.es_literal and isinstance(n.valor, str):
        return n.con(desconocido=False, desconocidas=())
    return n


def _codigo_texto(n: Nodo, p: Any) -> str:
    """Código de ``n`` como texto: ``3`` → ``'3'``; una variable de número → ``_es.texto(n)``."""
    if n.tipo == "str" or n.tipo is None:
        return n.codigo
    if n.es_literal and isinstance(n.valor, int) and not isinstance(n.valor, bool):
        return repr(str(n.valor))
    return "_es.texto(%s)" % n.codigo


def _indice(n: Nodo, p: Any) -> Optional[str]:
    """Posición de persona (desde 1) → índice de Python (desde 0)."""
    valor = p.entero(n)
    if valor is not None:
        if valor == 0:
            return None
        return repr(valor - 1 if valor > 0 else valor)
    if n.tipo in _NO_NUMERO or n.desconocido:
        return None
    return p.desplazar(n, -1)


def _posicion(v: Valores, p: Any) -> Optional[str]:
    """Índice de Python para «la letra 3» (hueco ``n``) o «la tercera letra» (palabra)."""
    if "n" in v:
        return _indice(v["n"], p)
    for palabra in _palabras(p):
        if palabra in ORDINALES:
            k = ORDINALES[palabra]
            return repr(k - 1 if k > 0 else k)
    return None


def _desde(n: Nodo, p: Any) -> Optional[str]:
    """Principio de un trozo: «desde la letra 3» → ``2``."""
    valor = p.entero(n)
    if valor is not None:
        if valor < 1:
            return None
        return "" if valor == 1 else repr(valor - 1)
    if n.tipo in _NO_NUMERO or n.desconocido:
        return None
    return p.desplazar(n, -1)


def _hasta(n: Nodo, p: Any) -> Optional[str]:
    """Final de un trozo (incluido): «hasta la letra 5» → ``5``."""
    valor = p.entero(n)
    if valor is not None:
        return repr(valor) if valor >= 1 else None
    if n.tipo in _NO_NUMERO or n.desconocido:
        return None
    return n.codigo


# ---------------------------------------------------------------------------
# Funciones de código
# ---------------------------------------------------------------------------


def _metodo(nombre: str, tipo: Optional[str] = "str", argumentos: str = ""):
    """``x.metodo(argumentos)``; marca como dudoso aplicarlo a algo que no es texto."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in _TEXTUALES:
            return None
        args = p.rellenar(argumentos, v) if argumentos else ""
        return p.nodo("%s.%s(%s)" % (p.envolver(x), nombre, args), tipo, [x] + [v[k] for k in v if k != "x" and isinstance(v[k], Nodo)])

    return codigo


def _destino_de_texto(destino: Destino, p: Any, tipos: tuple = (None, "str")) -> bool:
    """Una variable que ya existe y se puede cambiar entera.

    No vale un trozo de un texto («la primera letra de nombre» → ``nombre[0]``):
    en Python un texto no se cambia por trozos, se hace otro.
    """
    if destino.nuevos or destino.tipo not in tipos:
        return False
    if "[" in destino.codigo:
        base = destino.codigo.split("[", 1)[0]
        encontrado = p.sim.buscar(base) if base.isidentifier() else None
        if encontrado is not None and encontrado[1] == "str":
            return False
    return True


def _en_sitio(plantilla: str):
    """Cambia una variable de texto: «pasa nombre a mayúsculas» → ``nombre = nombre.upper()``."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        destino: Destino = v["d"]
        if not _destino_de_texto(destino, p):
            return None
        valor = plantilla.replace("{x}", destino.codigo)
        return Resultado("%s = %s" % (destino.codigo, valor), asigna=list(destino.nombres))

    return codigo


def _reemplazar(v: Valores, p: Any) -> Optional[Nodo]:
    """«texto cambiando los espacios por guiones» → ``texto.replace(' ', '-')``."""
    x: Nodo = v["x"]
    if x.tipo not in _TEXTUALES:
        return None
    a = _caracter(v["a"], p)
    b = v["b"]
    b = literal("", inicio=b.inicio, fin=b.fin) if b.tipo == "none" else _caracter(b, p)
    if a.tipo in _NO_ESCALAR or b.tipo in _NO_ESCALAR:
        return None
    a, b = _suelto(a), _suelto(b)
    return p.nodo("%s.replace(%s, %s)" % (p.envolver(x), _codigo_texto(a, p), _codigo_texto(b, p)), "str", [x, a, b])


def _cambiar_en(v: Valores, p: Any) -> Optional[Resultado]:
    """«cambia a por b en frase» → ``frase = frase.replace('a', 'b')``."""
    destino: Destino = v["destino"]
    if destino.tipo not in (None, "str") or destino.nuevos:
        return None  # «reemplaza a por e en casa»: «casa» no es una variable, es el texto
    a = _caracter(v["a"], p)
    b = v["b"]
    b = literal("", inicio=b.inicio, fin=b.fin) if b.tipo == "none" else _caracter(b, p)
    if a.tipo in _NO_ESCALAR or b.tipo in _NO_ESCALAR:
        return None
    a, b = _suelto(a), _suelto(b)
    v["a"], v["b"] = a, b  # las palabras sueltas son el texto: ya no son desconocidas
    return Resultado(
        "%s = %s.replace(%s, %s)" % (destino.codigo, destino.codigo, _codigo_texto(a, p), _codigo_texto(b, p)),
        asigna=list(destino.nombres),
    )


def _quitar_codigo(que: str, x: str) -> Optional[str]:
    """Código de «``x`` sin ``que``» (``que``: un grupo de :data:`_QUITAR_GRUPOS` o un carácter)."""
    grupo = _QUITAR_GRUPOS.get(que)
    if grupo == "vocales":
        return "''.join(letra for letra in %s if letra.lower() not in %s)" % (x, _VOCALES)
    if grupo == "consonantes":
        return "''.join(letra for letra in %s if not letra.isalpha() or letra.lower() in %s)" % (x, _VOCALES)
    if grupo == "cifras":
        return "''.join(letra for letra in %s if not letra.isdigit())" % x
    if grupo == "tildes":
        return "_es.texto_sin_tildes(%s)" % x
    if grupo == "signos":
        return "''.join(letra for letra in %s if letra.isalnum() or letra.isspace())" % x
    if que in CARACTERES and CARACTERES[que]:
        return "%s.replace(%r, '')" % (x, CARACTERES[que])
    return None


def _sin_grupo(que: str):
    """«texto sin vocales», «texto sin espacios»."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in _TEXTUALES:
            return None
        resultado = _quitar_codigo(que, p.envolver(x))
        return p.nodo(resultado, "str", [x]) if resultado else None

    return codigo


def _sin(v: Valores, p: Any) -> Optional[Nodo]:
    """«texto sin la letra a», «texto sin comas», «texto sin '!'» → ``texto.replace('a', '')``."""
    x: Nodo = v["x"]
    c: Nodo = v["c"]
    if x.tipo not in _TEXTUALES or x.desconocido:
        return None
    clave = _clave(c)
    if clave is not None and clave in _QUITAR_GRUPOS:
        return p.nodo(_quitar_codigo(clave, p.envolver(x)) or "", "str", [x])
    c = _caracter(c, p)
    if c.desconocido or c.tipo != "str" and not (c.tipo is None and c.nombre_simple):
        return None  # «hola sin acento»: es un texto, no quitar nada
    if c.es_literal and not c.valor:
        return None
    return p.nodo("%s.replace(%s, '')" % (p.envolver(x), c.codigo), "str", [x, c])


def _quitar_en(v: Valores, p: Any) -> Optional[Resultado]:
    """«quita las comas de texto» → ``texto = texto.replace(',', '')``."""
    destino: Destino = v["d"]
    c: Nodo = v["c"]
    if not _destino_de_texto(destino, p) or not isinstance(c.valor, str):
        return None
    palabras = c.valor.split()
    while palabras and (normalizar(palabras[0]) in RELLENO or normalizar(palabras[0]) in ("todas", "todos")):
        palabras.pop(0)
    if not palabras:
        return None
    resultado: Optional[str]
    if normalizar(palabras[0]) in _PALABRAS_LETRA and len(palabras) == 2:
        letra = palabras[1]
        if len(letra) >= 3 and letra[0] == letra[-1] and letra[0] in "'\"":
            letra = letra[1:-1]
        if not letra:
            return None
        resultado = "%s.replace(%r, '')" % (destino.codigo, letra)
    elif normalizar(palabras[0]) in ("palabra", "trozo") and len(palabras) >= 2:
        resultado = "%s.replace(%r, '')" % (destino.codigo, " ".join(palabras[1:]))
    else:
        resultado = _quitar_codigo(normalizar(" ".join(palabras)), destino.codigo)
    if resultado is None:
        return None
    return Resultado("%s = %s" % (destino.codigo, resultado), asigna=list(destino.nombres))


#: Lo que se puede quitar nombrándolo («las vocales», «las comas»...).
_QUITABLES = sorted(set(_QUITAR_GRUPOS) | {k for k, c in CARACTERES.items() if c}, key=lambda k: (-len(k.split()), k))


def _quitar_de_en(v: Valores, p: Any) -> Optional[Resultado]:
    """«quita de texto las vocales», «borra de frase la letra a» (primero dónde, luego qué)."""
    destino: Destino = v["d"]
    if not _destino_de_texto(destino, p):
        return None
    c: Optional[Nodo] = v.get("c")
    if c is not None:
        signo = _signo(_letra_suelta(c, p), p)
        if signo is None:
            return None
        return Resultado("%s = %s.replace(%r, '')" % (destino.codigo, destino.codigo, signo), asigna=list(destino.nombres))
    palabras = _palabras(p)
    for n in (3, 2, 1):
        que = " ".join(palabras[-n:])
        if len(palabras) > n and que in _QUITABLES:
            resultado = _quitar_codigo(que, destino.codigo)
            if resultado is None:
                return None
            return Resultado("%s = %s" % (destino.codigo, resultado), asigna=list(destino.nombres))
    return None


def _falsa_variable(x: Nodo, p: Any) -> bool:
    """«si edad son cifras» con «edad» un número: el parser prueba también a leer
    «edad» como una variable nueva; si ya existe, esa lectura sobra."""
    return bool(x.desconocidas) and bool(x.nombre_simple) and p.sim.buscar(x.nombre_simple) is not None


def _comprobar(plantilla: str, tipos: tuple = _TEXTUALES):
    """Una comprobación sobre un texto: ``"{x}.isalpha()"``, ``"not {x}.isalpha()"``..."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in tipos or _falsa_variable(x, p):
            return None
        texto = p.envolver(x) if x.tipo in _TEXTUALES else _como_texto(x, p)
        return p.nodo(plantilla.replace("{x}", texto), "bool", [x])

    return codigo


def _no(formas: List[str]) -> List[str]:
    """Las mismas formas, negadas: «{x} es todo letras» → «{x} no es todo letras»."""
    return ["{x} no " + f[len("{x} "):] for f in formas]


def _comparar_sin_mayusculas(plantilla: str):
    """«si nombre es ana sin mirar mayúsculas» → ``nombre.lower() == 'ana'``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        y = _letra_suelta(v["y"], p)
        if not _textual(x, y) or _falsa_variable(x, p):
            return None
        hijos = [x]
        if y.es_literal and isinstance(y.valor, str):
            otro = repr(y.valor.lower())
        else:
            otro = "%s.lower()" % p.envolver(y)
            hijos.append(y)
        codigo = plantilla.replace("{x}", "%s.lower()" % p.envolver(x)).replace("{y}", otro)
        return p.nodo(codigo, "bool", hijos)

    return codigo


def _empieza_con(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if x.tipo not in _TEXTUALES or _falsa_variable(x, p):
        return None
    y = _suelto(_caracter(v["y"], p))
    if y.tipo in _NO_ESCALAR:
        return None
    return p.nodo("%s.startswith(%s)" % (p.envolver(x), _codigo_texto(y, p)), "bool", [x, y])


def _termina_en(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if x.tipo not in _TEXTUALES or _falsa_variable(x, p):
        return None
    y = _suelto(_caracter(v["y"], p))
    if y.tipo in _NO_ESCALAR:
        return None
    return p.nodo("%s.endswith(%s)" % (p.envolver(x), _codigo_texto(y, p)), "bool", [x, y])


def _no_empieza_con(v: Valores, p: Any) -> Optional[Nodo]:
    r = _empieza_con(v, p)
    return r.con(codigo="not " + r.codigo) if r is not None else None


def _no_termina_en(v: Valores, p: Any) -> Optional[Nodo]:
    r = _termina_en(v, p)
    return r.con(codigo="not " + r.codigo) if r is not None else None


def _contar(v: Valores, p: Any) -> Optional[Nodo]:
    """«cuántas veces aparece la letra a en texto» → ``texto.count('a')``."""
    x: Nodo = v["x"]
    if x.tipo in ("int", "float", "bool", "none", "func", "modulo") or x.desconocido:
        return None
    y = _suelto(_caracter(v["y"], p)) if x.tipo in (None, "str") else v["y"]
    return p.nodo("%s.count(%s)" % (p.envolver(x), y.codigo), "int", [x, y])


#: «cuántas vocales tiene texto»: qué se cuenta.
_CONTAR_CLASE = {
    "vocales": "sum(1 for letra in {x}.lower() if letra in %s)" % _VOCALES,
    "consonantes": "sum(1 for letra in {x}.lower() if letra.isalpha() and letra not in %s)" % _VOCALES,
    "mayusculas": "sum(1 for letra in {x} if letra.isupper())",
    "minusculas": "sum(1 for letra in {x} if letra.islower())",
    "cifras": "sum(1 for letra in {x} if letra.isdigit())",
    "digitos": "sum(1 for letra in {x} if letra.isdigit())",
    "numeros": "sum(1 for letra in {x} if letra.isdigit())",
    "espacios": "{x}.count(' ')",
}


def _contar_clase(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if x.tipo not in (None, "str") or x.desconocido:
        return None
    for palabra in _palabras(p):
        if palabra in _CONTAR_CLASE:
            return p.nodo(_CONTAR_CLASE[palabra].replace("{x}", p.envolver(x)), "int", [x])
    return None


def _buscar(metodo: str):
    """«dónde aparece 'mundo' en texto» → ``texto.find('mundo') + 1`` (0 si no está)."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in (None, "str") or x.desconocido:
            return None
        y = _caracter(v["y"], p)
        if y.tipo in _NO_ESCALAR or y.tipo in ("bool", "none"):
            return None
        y = _suelto(y)
        return p.nodo("%s.%s(%s) + 1" % (p.envolver(x), metodo, _codigo_texto(y, p)), "int", [x, y])

    return codigo


def _letra(v: Valores, p: Any) -> Optional[Nodo]:
    """«la letra 3 de nombre», «la última letra de nombre» → ``nombre[2]``, ``nombre[-1]``."""
    x: Nodo = v["x"]
    if x.tipo not in _TEXTUALES:
        return None
    indice = _posicion(v, p)
    if indice is None:
        return None
    return p.nodo("%s[%s]" % (p.envolver(x), indice), "str", [x] + ([v["n"]] if "n" in v else []))


def _de_partes(partir: str):
    """«la palabra 2 de texto» → ``texto.split()[1]``; «la última línea de texto» → ``...splitlines()[-1]``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in (None, "str") or x.desconocido:
            return None
        indice = _posicion(v, p)
        if indice is None:
            return None
        return p.nodo("%s.%s()[%s]" % (p.envolver(x), partir, indice), "str", [x] + ([v["n"]] if "n" in v else []))

    return codigo


def _trozo(v: Valores, p: Any) -> Optional[Nodo]:
    """«las letras de la 2 a la 4 de texto» → ``texto[1:4]`` (las dos incluidas)."""
    x: Nodo = v["x"]
    if x.tipo not in _TEXTUALES:
        return None
    a: Optional[Nodo] = v.get("a")
    b: Optional[Nodo] = v.get("b")
    inicio = "" if a is None else _desde(a, p)
    fin = "" if b is None else _hasta(b, p)
    if inicio is None or fin is None or (not inicio and not fin):
        return None
    hijos = [n for n in (x, a, b) if n is not None]
    return p.nodo("%s[%s:%s]" % (p.envolver(x), inicio, fin), "str", hijos)


def _sin_primeras(v: Valores, p: Any) -> Optional[Nodo]:
    """«texto sin la primera letra» → ``texto[1:]``; «sin las 2 primeras letras» → ``texto[2:]``."""
    x: Nodo = v["x"]
    n: Optional[Nodo] = v.get("n")
    if x.tipo not in _TEXTUALES:
        return None
    if n is None:
        return p.nodo("%s[1:]" % p.envolver(x), "str", [x])
    valor = p.entero(n)
    if (valor is not None and valor < 1) or n.tipo in _NO_NUMERO or n.desconocido:
        return None
    return p.nodo("%s[%s:]" % (p.envolver(x), n.codigo), "str", [x, n])


def _sin_ultimas(v: Valores, p: Any) -> Optional[Nodo]:
    """«texto sin la última letra» → ``texto[:-1]``; «sin las 3 últimas letras» → ``texto[:-3]``."""
    x: Nodo = v["x"]
    n: Optional[Nodo] = v.get("n")
    if x.tipo not in _TEXTUALES:
        return None
    if n is None:
        return p.nodo("%s[:-1]" % p.envolver(x), "str", [x])
    valor = p.entero(n)
    if (valor is not None and valor < 1) or n.tipo in _NO_NUMERO or n.desconocido:
        return None
    return p.nodo("%s[:-%s]" % (p.envolver(x), p.envolver(n)), "str", [x, n])


def _partir(v: Valores, p: Any) -> Optional[Nodo]:
    """``x.split(sep)``; «por espacios» → ``x.split()``, «por líneas» → ``x.splitlines()``."""
    x: Nodo = v["x"]
    sep: Nodo = v["sep"]
    if x.tipo not in _TEXTUALES:
        return None
    clave = _clave(sep)
    if clave is not None:
        if clave in ("espacios", "espacio", "blancos", "espacios en blanco", "palabras"):
            return p.nodo("%s.split()" % p.envolver(x), "list", [x])
        if clave in ("lineas", "linea", "saltos de linea", "renglones"):
            return p.nodo("%s.splitlines()" % p.envolver(x), "list", [x])
        if clave in CARACTERES:
            return p.nodo("%s.split(%r)" % (p.envolver(x), CARACTERES[clave]), "list", [x])
    sep = _letra_suelta(sep, p)
    return p.nodo("%s.split(%s)" % (p.envolver(x), sep.codigo), "list", [x, sep])


def _unir(v: Valores, p: Any) -> Optional[Nodo]:
    """«une palabras con comas» → ``_es.unir(palabras, ', ')``; «une nombre y texto» → con un espacio."""
    xs = v["xs"]
    elementos = list(xs) if isinstance(xs, list) else [xs]
    if not elementos:
        return None
    if len(elementos) == 1:
        if elementos[0].tipo in ("int", "float", "bool", "none", "func", "modulo"):
            return None
        lista = elementos[0].codigo
    else:
        if any(e.tipo in _NO_ESCALAR for e in elementos):
            return None  # «junta lista y numeros»: eso es juntar listas
        lista = "[%s]" % ", ".join(e.codigo for e in elementos)
    sep: Optional[Nodo] = v.get("sep")
    hijos = list(elementos)
    if sep is None:
        separador = "''" if "sin" in _palabras(p) else "' '"
    else:
        clave = _clave(sep)
        if clave is not None and clave in _UNIR_CON:
            separador = repr(_UNIR_CON[clave])
        elif sep.tipo == "none":
            separador = "''"
        else:
            separador = sep.codigo
            hijos.append(sep)
    return p.nodo("_es.unir(%s, %s)" % (lista, separador), "str", hijos)


def _formato(x: Nodo, especificacion: str, final: str = "") -> str:
    """``f'{x:.2f}'`` (o ``format(x, '.2f')`` si ``x`` no cabe bien en una f-string)."""
    codigo = x.codigo if x.atomico else "(%s)" % x.codigo
    if any(c in codigo for c in "'\"{}\\!:\n") or any(c in final for c in "'\\{}\n"):
        return "format(%s, %r)%s" % (x.codigo, especificacion, " + %r" % final if final else "")
    return "f'{%s:%s}%s'" % (codigo, especificacion, final)


def _decimales_de(n: Optional[Nodo], p: Any, defecto: int) -> Optional[str]:
    """El número de decimales para la especificación de formato (``2`` o ``{n}``)."""
    if n is None:
        return str(defecto)
    valor = p.entero(n)
    if valor is not None:
        return str(valor) if 0 <= valor <= 20 else None
    if n.nombre_simple and n.tipo in (None, "int"):
        return "{%s}" % n.codigo
    return None


def _con_decimales(v: Valores, p: Any) -> Optional[Nodo]:
    """«precio con 2 decimales» → ``f'{precio:.2f}'``, con coma decimal como el resto: «2,50»."""
    x: Nodo = v["x"]
    if x.tipo in _NO_NUMERO or x.desconocido:
        return None
    n = _decimales_de(v["n"], p, 2)
    if n is None:
        return None
    codigo = _formato(x, ".%sf" % n)
    if n != "0":
        codigo += ".replace('.', ',')"
    return p.nodo(codigo, "str", [x, v["n"]])


def _dinero(v: Valores, p: Any) -> Optional[Nodo]:
    """«precio en euros» → ``f'{precio:.2f} €'`` (con coma decimal: «2,50 €»)."""
    x: Nodo = v["x"]
    if x.tipo in _NO_NUMERO or x.desconocido:
        return None
    return p.nodo(_formato(x, ".2f", " €") + ".replace('.', ',')", "str", [x])


def _porcentaje(v: Valores, p: Any) -> Optional[Nodo]:
    """«x como porcentaje» → ``f'{x:.0%}'`` (0,25 → «25%»)."""
    x: Nodo = v["x"]
    if x.tipo in _NO_NUMERO or x.desconocido:
        return None
    n = _decimales_de(v.get("n"), p, 0)
    if n is None:
        return None
    codigo = _formato(x, ".%s%%" % n)
    if n != "0":
        codigo += ".replace('.', ',')"
    return p.nodo(codigo, "str", [x] + ([v["n"]] if "n" in v else []))


def _miles(v: Valores, p: Any) -> Optional[Nodo]:
    """«x con separador de miles» → ``f'{x:_}'`` con puntos: 1234567 → «1.234.567»."""
    x: Nodo = v["x"]
    if x.tipo in _NO_NUMERO or x.desconocido:
        return None
    if "n" in v:
        n = _decimales_de(v["n"], p, 2)
        if n is None:
            return None
        especificacion = "_.%sf" % n
    else:
        especificacion = "_"
    codigo = _formato(x, especificacion) + ".replace('.', ',').replace('_', '.')"
    return p.nodo(codigo, "str", [x] + ([v["n"]] if "n" in v else []))


def _rellenar(metodo: str):
    """``x.zfill(n)``, ``x.center(n)``, ``x.ljust(n)``, ``x.rjust(n)`` (un número se pasa a texto)."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        n: Nodo = v["n"]
        if x.tipo in _NO_ESCALAR or n.tipo not in (None, "int") or n.desconocido:
            return None
        argumentos = n.codigo
        hijos = [x, n]
        c: Optional[Nodo] = v.get("c")
        if c is not None:
            c = _caracter(c, p)
            if c.tipo not in (None, "str") or c.desconocido:
                return None
            argumentos += ", " + c.codigo
            hijos.append(c)
        return p.nodo("%s.%s(%s)" % (_como_texto(x, p), metodo, argumentos), "str", hijos)

    return codigo


def _repetido(v: Valores, p: Any) -> Optional[Nodo]:
    """«'-' repetido 10 veces» → ``'-' * 10``; «7 repetido 3 veces» → «777» (el número como texto)."""
    x: Nodo = v["x"]
    n: Nodo = v["n"]
    if n.tipo not in (None, "int") or n.desconocido or x.tipo in ("dict", "set", "range", "func", "clase", "modulo"):
        return None
    x = _suelto(x)
    if x.tipo in ("int", "float", "bool", "none"):
        return p.nodo("%s * %s" % (_codigo_texto(x, p), p.envolver(n)), "str", [x, n])
    return p.nodo("%s * %s" % (p.envolver(x), p.envolver(n)), x.tipo if x.tipo in ("str", "list", "tuple") else None, [x, n])


def _codigo_de_letra(v: Valores, p: Any) -> Optional[Nodo]:
    """«el código de la letra a» → ``ord('a')``."""
    x = _letra_suelta(v["x"], p)
    if x.tipo not in (None, "str"):
        return None
    if not _tras_palabra_letra(x, p) and not (x.es_literal and not x.desconocido) and x.tipo != "str":
        return None  # «el código de cliente»: puede ser un dato del diccionario cliente
    if x.es_literal and isinstance(x.valor, str) and len(x.valor) != 1:
        return None
    return p.nodo("ord(%s)" % x.codigo, "int", [x])


def _letra_de_codigo(v: Valores, p: Any) -> Optional[Nodo]:
    """«la letra con código 65» → ``chr(65)``."""
    n: Nodo = v["n"]
    if n.tipo not in (None, "int") or n.desconocido:
        return None
    return p.nodo("chr(%s)" % n.codigo, "str", [n])


def _iniciales(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if x.tipo not in (None, "str") or x.desconocido:
        return None
    return p.nodo("''.join(palabra[0].upper() for palabra in %s.split())" % p.envolver(x), "str", [x])


def _palabras_contadas(partir: str):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in (None, "str") or x.desconocido:
            return None
        return p.nodo("len(%s.%s())" % (p.envolver(x), partir), "int", [x])

    return codigo


def _palindromo(negado: bool):
    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in (None, "str", "int", "objeto"):
            return None
        texto = "_es.texto_es_palindromo(%s)" % x.codigo
        return p.nodo(("not " if negado else "") + texto, "bool", [x])

    return codigo


def _signo(n: Nodo, p: Any) -> Optional[str]:
    """El carácter (o el trozo) que nombra ``n``: «los puntos» → ``"."``, «la letra a», «'!'»."""
    c = _caracter(n, p)
    if c.es_literal and isinstance(c.valor, str) and c.valor and not c.desconocido:
        return c.valor
    if c.es_literal and c.tipo == "int" and isinstance(c.valor, int) and 0 <= c.valor <= 9:
        return str(c.valor)
    return None


def _quitar_lados(metodo: str):
    """«frase sin el punto del final» → ``frase.rstrip('.')`` (los espacios, sin decir nada: ``rstrip()``)."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in _TEXTUALES:
            return None
        c = _signo(v["c"], p)
        if c is None:
            return None
        return p.nodo("%s.%s(%s)" % (p.envolver(x), metodo, "" if c == " " else repr(c)), "str", [x])

    return codigo


def _quitar_lados_en(metodo: str):
    """«quita los puntos del final de frase» → ``frase = frase.rstrip('.')``."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        destino: Destino = v["d"]
        if not _destino_de_texto(destino, p):
            return None
        c = _signo(v["c"], p)
        if c is None:
            return None
        argumento = "" if c == " " else repr(c)
        return Resultado("%s = %s.%s(%s)" % (destino.codigo, destino.codigo, metodo, argumento), asigna=list(destino.nombres))

    return codigo


def _recortar_en(cuales: str):
    """«quita la primera letra de nombre» → ``nombre = nombre[1:]``; «las 2 últimas» → ``nombre[:-2]``."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        destino: Destino = v["d"]
        if not _destino_de_texto(destino, p):
            return None
        n: Optional[Nodo] = v.get("n")
        if n is None:
            cuantas = "1"
        else:
            valor = p.entero(n)
            if (valor is not None and valor < 1) or n.tipo not in (None, "int") or n.desconocido:
                return None
            cuantas = n.codigo if n.atomico else "(%s)" % n.codigo
        trozo = "[%s:]" % cuantas if cuales == "primeras" else "[:-%s]" % cuantas
        return Resultado("%s = %s%s" % (destino.codigo, destino.codigo, trozo), asigna=list(destino.nombres))

    return codigo


def _poner_delante(v: Valores, p: Any) -> Optional[Resultado]:
    """«añade '¡' al principio de frase» → ``frase = '¡' + frase`` (solo con textos)."""
    destino: Destino = v["d"]
    x: Nodo = v["x"]
    if not _destino_de_texto(destino, p, ("str",)) or x.tipo in _NO_ESCALAR:
        return None
    x = _suelto(x)
    v["x"] = x
    return Resultado(
        "%s = %s + %s" % (destino.codigo, p.envolver(x) if x.tipo == "str" else _codigo_texto(x, p), destino.codigo),
        asigna=list(destino.nombres),
    )


def _un_espacio(v: Valores, p: Any) -> Optional[Nodo]:
    """«texto sin espacios de más» → ``' '.join(texto.split())``."""
    x: Nodo = v["x"]
    if x.tipo not in _TEXTUALES:
        return None
    return p.nodo("' '.join(%s.split())" % p.envolver(x), "str", [x])


def _anagrama(negado: bool):
    """«nombre es anagrama de frase» → ``_es.texto_es_anagrama(nombre, frase)``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x = _suelto(v["x"])
        y = _suelto(v["y"])
        if x.tipo not in _TEXTUALES or y.tipo not in _TEXTUALES or _falsa_variable(x, p):
            return None
        texto = "_es.texto_es_anagrama(%s, %s)" % (x.codigo, y.codigo)
        return p.nodo("not " + texto if negado else texto, "bool", [x, y])

    return codigo


def _sin_palabra(primera: bool):
    """«texto sin la primera palabra» → ``' '.join(texto.split()[1:])``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in _TEXTUALES or x.desconocido:
            return None
        trozo = "[1:]" if primera else "[:-1]"
        return p.nodo("' '.join(%s.split()%s)" % (p.envolver(x), trozo), "str", [x])

    return codigo


def _sin_trozo(v: Valores, p: Any) -> Optional[Nodo]:
    """«texto sin la palabra mundo» → ``texto.replace('mundo', '')``."""
    x: Nodo = v["x"]
    if x.tipo not in _TEXTUALES or x.desconocido:
        return None
    c = _suelto(v["c"])
    if c.tipo not in (None, "str") or (c.es_literal and not c.valor):
        return None
    return p.nodo("%s.replace(%s, '')" % (p.envolver(x), c.codigo), "str", [x, c])


def _intercalar(v: Valores, p: Any) -> Optional[Nodo]:
    """«texto con un guion entre cada letra» → ``'-'.join(texto)``; «... entre palabras» → ``'-'.join(texto.split())``."""
    x: Nodo = v["x"]
    if x.tipo not in _TEXTUALES or x.desconocido:
        return None
    c = _signo(v["c"], p)
    if c is None:
        return None
    if {"palabra", "palabras"} & set(_palabras(p, desde=v["c"].fin)):
        c = _UNIR_CON.get(_escrito(v["c"], p), c)  # «con comas entre las palabras»: coma y espacio
        return p.nodo("%r.join(%s.split())" % (c, p.envolver(x)), "str", [x])
    return p.nodo("%r.join(%s)" % (c, x.codigo), "str", [x])


def _mitad(primera: bool):
    """«la primera mitad de texto» → ``texto[:len(texto) // 2]``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in _TEXTUALES + ("list", "tuple") or x.desconocido:
            return None
        corte = "len(%s) // 2" % x.codigo
        trozo = "[:%s]" % corte if primera else "[%s:]" % corte
        return p.nodo(p.envolver(x) + trozo, x.tipo if x.tipo in ("str", "list", "tuple") else None, [x])

    return codigo


def _saltando(inicio: str):
    """«las letras pares de texto» → ``texto[1::2]`` (la 2.ª, la 4.ª...); impares → ``texto[::2]``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in _TEXTUALES or x.desconocido:
            return None
        return p.nodo("%s[%s::2]" % (p.envolver(x), inicio), "str", [x])

    return codigo


def _posicion_letra(v: Valores, p: Any) -> Optional[Nodo]:
    """«la posición de la letra m en texto» → ``_es.posicion(texto, 'm')`` (como en las listas)."""
    x: Nodo = v["x"]
    if x.tipo not in (None, "str") or x.desconocido:
        return None
    y = _suelto(_caracter(v["y"], p))
    if y.tipo in _NO_ESCALAR or y.tipo in ("float", "bool", "none"):
        return None
    return p.nodo("_es.posicion(%s, %s)" % (x.codigo, _codigo_texto(y, p)), "int", [x, y])


def _primera_mayuscula_en(v: Valores, p: Any) -> Optional[Resultado]:
    """«pon la primera letra de nombre en mayúscula» → ``nombre = nombre[:1].upper() + nombre[1:]``."""
    destino: Destino = v["d"]
    if not _destino_de_texto(destino, p):
        return None
    d = destino.codigo
    return Resultado("%s = %s[:1].upper() + %s[1:]" % (d, d, d), asigna=list(destino.nombres))


#: Signos que van a los dos lados: «nombre entre comillas» → ``'"' + nombre + '"'``.
_ENVOLTORIOS = {
    "comillas": ('"', '"'), "dobles": ('"', '"'), "simples": ("'", "'"), "parentesis": ("(", ")"),
    "corchetes": ("[", "]"), "llaves": ("{", "}"), "exclamacion": ("¡", "!"), "exclamaciones": ("¡", "!"),
    "interrogacion": ("¿", "?"), "interrogaciones": ("¿", "?"), "asteriscos": ("*", "*"),
}


def _entre_signos(v: Valores, p: Any) -> Optional[Nodo]:
    """«nombre entre comillas» → ``'"' + nombre + '"'``; «hola entre paréntesis» → ``'(hola)'``."""
    x = _suelto(v["x"])
    if x.tipo in _NO_ESCALAR:
        return None
    signos = None
    for palabra in _palabras(p, desde=x.fin):
        if palabra in _ENVOLTORIOS:
            signos = _ENVOLTORIOS[palabra]  # la última manda: «comillas simples»
    if signos is None:
        return None
    abre, cierra = signos
    if x.es_literal and isinstance(x.valor, str):
        return p.nodo(repr(abre + x.valor + cierra), "str", [x])
    if x.es_literal and x.tipo == "int" and isinstance(x.valor, int):
        return p.nodo(repr("%s%d%s" % (abre, x.valor, cierra)), "str", [x])
    return p.nodo("%r + %s + %r" % (abre, _como_texto(x, p), cierra), "str", [x])


_NUMERICOS = ("int", "float")


def _minusculas(n: Nodo, p: Any) -> str:
    if n.es_literal and isinstance(n.valor, str):
        return repr(n.valor.lower())
    return "%s.lower()" % p.envolver(n)


def _orden_alfabetico(operador: str):
    """«nombre va antes que frase» → ``nombre.lower() < frase.lower()`` (sin mirar mayúsculas)."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x = _suelto(v["x"])
        y = _suelto(v["y"])
        if x.tipo in _NO_ESCALAR or y.tipo in _NO_ESCALAR or {x.tipo, y.tipo} & {"none", "bool"}:
            return None
        if _falsa_variable(x, p):
            return None
        if x.tipo in _NUMERICOS and y.tipo in _NUMERICOS:
            return p.nodo("%s %s %s" % (p.envolver(x), operador, p.envolver(y)), "bool", [x, y])
        if x.tipo in _NUMERICOS or y.tipo in _NUMERICOS:
            return None
        return p.nodo("%s %s %s" % (_minusculas(x, p), operador, _minusculas(y, p)), "bool", [x, y])

    return codigo


#: Qué se cuenta para ver lo largo que es un texto.
_UNIDADES = {
    "letras": "letras", "letra": "letras", "caracteres": "letras", "caracter": "letras", "simbolos": "letras",
    "palabras": "palabras", "palabra": "palabras", "lineas": "lineas", "linea": "lineas",
    "renglones": "lineas", "renglon": "lineas",
}

#: Lo que no tiene largo.
_SIN_LARGO = ("int", "float", "bool", "none", "func", "clase", "modulo")


def _medida(x: Nodo, p: Any, unidad: str) -> str:
    if unidad == "palabras":
        return "len(%s.split())" % p.envolver(x)
    if unidad == "lineas":
        return "len(%s.splitlines())" % p.envolver(x)
    return "len(%s)" % x.codigo


def _unidad(p: Any, desde: int) -> Optional[str]:
    for palabra in _palabras(p, desde=desde):
        if palabra in _UNIDADES:
            return _UNIDADES[palabra]
    return None


def _largo(operador: str):
    """«texto tiene más de 5 letras» → ``len(texto) > 5``; «... palabras» → ``len(texto.split()) > 5``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        n: Nodo = v["n"]
        if x.tipo not in _TEXTUALES or x.desconocido or n.tipo not in (None, "int") or n.desconocido:
            return None
        if _falsa_variable(x, p):
            return None
        unidad = _unidad(p, n.fin)
        if unidad is None:
            return None
        return p.nodo("%s %s %s" % (_medida(x, p, unidad), operador, p.envolver(n)), "bool", [x, n])

    return codigo


def _comparar_largos(operador: str):
    """«nombre es más largo que frase» → ``len(nombre) > len(frase)``; «... que 5» → ``len(nombre) > 5``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        y = _suelto(v["y"])
        if x.tipo in _SIN_LARGO or x.desconocido or _falsa_variable(x, p):
            return None
        unidad = _unidad(p, x.fin) or "letras"
        if unidad != "letras" and x.tipo not in _TEXTUALES:
            return None
        if y.tipo == "int" or p.entero(y) is not None:
            otro = p.envolver(y)
        elif y.tipo in _SIN_LARGO or (unidad != "letras" and y.tipo not in _TEXTUALES):
            return None
        else:
            otro = _medida(y, p, unidad)
        return p.nodo("%s %s %s" % (_medida(x, p, unidad), operador, otro), "bool", [x, y])

    return codigo


#: «texto tiene números»: si alguna letra cumple algo.
_HAY = {
    "cifras": "any({l}.isdigit() for {l} in {x})",
    "mayusculas": "any({l}.isupper() for {l} in {x})",
    "minusculas": "any({l}.islower() for {l} in {x})",
    "letras": "any({l}.isalpha() for {l} in {x})",
    "vocales": "any({l}.lower() in %r for {l} in {x})" % VOCALES,
    "signos": "any(not {l}.isalnum() and not {l}.isspace() for {l} in {x})",
    "espacios": "' ' in {x}",
}


def _sigue_un_valor(p: Any) -> bool:
    """Si detrás de la forma viene un valor suelto: «tiene el número 5», «tiene el signo @»."""
    k = p.actual[1]
    if k >= len(p.t):
        return False
    t = p.t[k]
    if t.tipo in (NUMERO, TEXTO):
        return True
    if t.tipo == PALABRA:
        return len(t.clave) == 1 and t.clave not in ("y", "e", "o", "u")
    return t.tipo == SIMBOLO and t.clave not in (",", ";", ":", ")", ".")


def _hay(que: str, negado: bool = False):
    """«clave tiene números» → ``any(letra.isdigit() for letra in clave)``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in _TEXTUALES or x.desconocido or _sigue_un_valor(p) or _falsa_variable(x, p):
            return None
        letra = "caracter" if re.search(r"\bletra\b", x.codigo) else "letra"
        texto = _HAY[que].replace("{l}", letra).replace("{x}", p.envolver(x))
        if negado:
            texto = texto.replace(" in ", " not in ") if que == "espacios" else "not " + texto
        return p.nodo(texto, "bool", [x])

    return codigo


def _tiene_trozo(negado: bool):
    """«nombre tiene la letra a» → ``'a' in nombre``; «texto tiene la cifra 5» → ``'5' in texto``."""

    def codigo(v: Valores, p: Any) -> Optional[Nodo]:
        x: Nodo = v["x"]
        if x.tipo not in _TEXTUALES or x.desconocido or _falsa_variable(x, p):
            return None
        y = _suelto(_caracter(v["y"], p))
        if y.tipo in _NO_ESCALAR or y.tipo in ("float", "bool", "none"):
            return None
        operador = "not in" if negado else "in"
        return p.nodo("%s %s %s" % (_codigo_texto(y, p), operador, p.envolver(x)), "bool", [x, y])

    return codigo


def _letra_del_medio(v: Valores, p: Any) -> Optional[Nodo]:
    """«la letra del medio de texto» → ``texto[len(texto) // 2]``."""
    x: Nodo = v["x"]
    if x.tipo not in _TEXTUALES or x.desconocido:
        return None
    return p.nodo("%s[len(%s) // 2]" % (p.envolver(x), x.codigo), "str", [x])


def _tira(v: Valores, p: Any) -> Optional[Nodo]:
    """«una línea de 10 guiones» → ``'-' * 10``."""
    n: Nodo = v["n"]
    if n.tipo not in (None, "int") or n.desconocido:
        return None
    c = _signo(v["c"], p)
    if c is None:
        return None
    return p.nodo("%r * %s" % (c, p.envolver(n)), "str", [n])


def _seguidos(v: Valores, p: Any) -> Optional[Nodo]:
    """«10 guiones seguidos» → ``'-' * 10``."""
    n: Nodo = v["n"]
    if n.tipo not in (None, "int") or n.desconocido:
        return None
    palabras = _palabras(p, desde=n.fin)
    while palabras and palabras[-1] in ("seguidos", "seguidas", "juntos", "juntas", "en", "fila", "linea"):
        palabras.pop()
    c = CARACTERES.get(" ".join(palabras))
    if c is None:
        return None
    return p.nodo("%r * %s" % (c, p.envolver(n)), "str", [n])


#: Pistas de que un texto es el nombre de un archivo (eso lo recorre «archivos»).
_PISTAS_RUTA = ("ruta", "archivo", "fichero", "carpeta", "directorio", "path", "file", "camino", "destino", "origen")


def _parece_ruta(n: Nodo, p: Any) -> bool:
    nombre = normalizar(n.nombre_simple or "")
    if any(pista in nombre for pista in _PISTAS_RUTA):
        return True
    valor = n.valor if n.es_literal else p.sim.ns.get(n.nombre_simple) if n.nombre_simple else None
    return isinstance(valor, str) and bool(re.search(r"[/\\]|\.[A-Za-z0-9]{1,5}$", valor))


def _para_cada_trozo(metodo: str):
    """«para cada palabra de texto» → ``for palabra in texto.split():``."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        iterable: Nodo = v["iterable"]
        if iterable.tipo != "str" or iterable.desconocido or _parece_ruta(iterable, p):
            return None
        variable = next((w for w in _palabras(p) if w in ("palabra", "linea", "renglon")), None)
        if variable is None:
            return None
        return Resultado(
            "for %s in %s.%s():" % (variable, p.envolver(iterable), metodo),
            define=[(variable, "str")],
            asigna=[variable],
            bucle=variable,
        )

    return codigo


# ---------------------------------------------------------------------------
# Formas que se repiten (comprobaciones con y sin «no»)
# ---------------------------------------------------------------------------

_SON_CIFRAS = [
    "{x} (es|son) (todo|solo|solamente) (cifras|numeros|digitos)",
    "{x} son (cifras|numeros|digitos)",
    "{x} (tiene|tienen|lleva|llevan|contiene) (solo|solamente) (cifras|numeros|digitos)",
    "{x} (solo|solamente) (tiene|tienen|lleva|llevan) (cifras|numeros|digitos)",
    "{x} (esta|estan) (hecho|hecha|formado|formada) (de|por) (cifras|numeros|digitos)",
    "{x} (es|sea) (una cifra|un digito)",
]
_SON_LETRAS = [
    "{x} (es|son) (todo|solo|solamente) letras",
    "{x} son letras",
    "{x} (tiene|tienen|lleva|llevan|contiene) (solo|solamente) letras",
    "{x} (solo|solamente) (tiene|tienen|lleva|llevan) letras",
    "{x} (esta|estan) (hecho|hecha|formado|formada) (de|por) letras",
    "{x} (es|sea) una letra",
]
_SON_LETRAS_Y_CIFRAS = [
    "{x} (es|son) (todo|solo|solamente) letras y (cifras|numeros|digitos)",
    "{x} son letras y (cifras|numeros|digitos)",
    "{x} (tiene|tienen|lleva|llevan|contiene) (solo|solamente) letras y (cifras|numeros|digitos)",
    "{x} (solo|solamente) (tiene|tienen|lleva|llevan) letras y (cifras|numeros|digitos)",
    "{x} (es|son|sea|sean) (alfanumerico|alfanumerica|alfanumericos|alfanumericas)",
    "{x} (es|son) (todo|solo|solamente) (cifras|numeros) y letras",
]
_EN_MAYUSCULAS = [
    "{x} (esta|estan|este|esten|es|son|sea|sean) [todo|toda|entero|entera] en <texto_mayus>",
    "{x} (es|son|sea|sean) [todo|toda] <texto_mayus>",
    "{x} (tiene|lleva) (todo|todas las letras|solo letras) en <texto_mayus>",
]
_EN_MINUSCULAS = [
    "{x} (esta|estan|este|esten|es|son|sea|sean) [todo|toda|entero|entera] en <texto_minus>",
    "{x} (es|son|sea|sean) [todo|toda] <texto_minus>",
    "{x} (tiene|lleva) (todo|todas las letras|solo letras) en <texto_minus>",
]
_SON_ESPACIOS = [
    "{x} (es|son) (todo|solo|solamente) espacios",
    "{x} son espacios",
    "{x} (tiene|tienen|lleva|llevan|contiene) (solo|solamente) espacios",
    "{x} (solo|solamente) (tiene|tienen|lleva|llevan) espacios",
    "{x} (es|sea) un espacio",
]
_EN_BLANCO = [
    "{x} (esta|estan|este|esten|es|son|sea|sean) en blanco",
    "{x} (esta|este|es|sea) vacio o (con|tiene|lleva) (solo|solamente) espacios",
]
_CONTIENE = "(tiene|tienen|contiene|contienen|lleva|llevan|incluye|incluyen)"


def _formas_hay(plurales: str, singulares: str, singular_suelto: bool = True) -> List[str]:
    """«{x} tiene [algunos] números», «{x} tiene [algún] número» (y las mismas con «no»)."""
    algun = "[algun|alguna]" if singular_suelto else "(algun|alguna)"
    return [
        "{x} %s [algun|alguna|algunos|algunas] %s" % (_CONTIENE, plurales),
        "{x} %s %s %s" % (_CONTIENE, algun, singulares),
    ]


def _formas_no_hay(plurales: str, singulares: str) -> List[str]:
    return [
        "{x} no %s [ningun|ninguna] %s" % (_CONTIENE, plurales),
        "{x} no %s [ningun|ninguna] %s" % (_CONTIENE, singulares),
    ]


_GRUPOS_HAY = {
    "cifras": ("(numeros|cifras|digitos)", "(numero|cifra|digito)", True),
    "mayusculas": (
        "(mayusculas|letras mayusculas|letras en mayusculas|letras en mayuscula)",
        "(mayuscula|letra mayuscula|letra en mayuscula)",
        True,
    ),
    "minusculas": (
        "(minusculas|letras minusculas|letras en minusculas|letras en minuscula)",
        "(minuscula|letra minuscula|letra en minuscula)",
        True,
    ),
    "letras": ("letras", "letra", False),
    "vocales": ("vocales", "vocal", True),
    "espacios": ("(espacios|espacios en blanco|blancos)", "(espacio|espacio en blanco)", True),
    "signos": (
        "(signos|simbolos|signos de puntuacion|caracteres especiales|simbolos raros|caracteres raros)",
        "(signo|simbolo|signo de puntuacion|caracter especial|simbolo raro|caracter raro)",
        True,
    ),
}

_TENER = "(tiene|tienen|lleva|llevan)"
_UNIDAD = "(letras|letra|caracteres|caracter|palabras|palabra|lineas|linea|renglones|renglon)"
_ANTES = "(va|viene|esta|queda|sale|iria|ira)"
_ALFABETICO = "[alfabeticamente|en orden alfabetico|por orden alfabetico|en el abecedario|en el diccionario|segun el abecedario]"
#: Signos que se repiten en fila: «10 guiones seguidos».
_EN_FILA = "|".join(sorted(k for k in CARACTERES if k.split()[0].endswith("s") and k.split()[0] != "dos"))

_SON_LETRAS_Y_ESPACIOS = [
    "{x} (es|son) (todo|solo|solamente) letras y espacios",
    "{x} (tiene|tienen|lleva|llevan|contiene) (solo|solamente) letras y espacios",
    "{x} (solo|solamente) (tiene|tienen|lleva|llevan) letras y espacios",
]
_ES_VOCAL = ["{x} (es|sea|son|sean) [una] (vocal|vocales)"]
_ES_CONSONANTE = ["{x} (es|sea|son|sean) [una] (consonante|consonantes)"]
_ES_PALINDROMO = ["{x} (es|sea|son|sean) [un|una] (palindromo|palindroma|palindromos|capicua|capicuas)"]
_EMPIEZA_MAYUSCULA = [
    "{x} (empieza|comienza|arranca|empiece|comience) (por|con|en) <texto_mayus>",
    "{x} (tiene|lleva) (la primera letra|la inicial|la primera) en <texto_mayus>",
]
_EMPIEZA_MINUSCULA = [
    "{x} (empieza|comienza|arranca|empiece|comience) (por|con|en) <texto_minus>",
    "{x} (tiene|lleva) (la primera letra|la inicial|la primera) en <texto_minus>",
]
_EMPIEZA_POR = ["{x} (empieza|comienza|arranca|empiece|comience|empiezan|comienzan) (por|con) [<texto_letra>] {y}"]
_TERMINA_EN = ["{x} (termina|acaba|finaliza|termine|acabe|terminan|acaban) (en|con|por) [<texto_letra>] {y}"]
_SIN_MIRAR = " <texto_sin_mirar> <texto_mayus> [y minusculas|ni minusculas|de minusculas|o minusculas]"


ENTRADAS: List[Entrada] = [
    # --- Mayúsculas y minúsculas -----------------------------------------
    Entrada(
        python="x.upper()",
        formas=[
            "{x} (en mayusculas|en mayuscula|con mayusculas|todo en mayusculas|en letras mayusculas|en letra mayuscula|con letras mayusculas|pasado a mayusculas|convertido a mayusculas|en mayus)",
            "(mayusculas de|pasa a mayusculas|convierte a mayusculas|version en mayusculas de|todo en mayusculas) {x}",
        ],
        codigo=_metodo("upper"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto en MAYÚSCULAS",
        ejemplos=[
            ("muestra nombre en mayúsculas", "print(nombre.upper())"),
            ("grito vale frase en letras mayúsculas", "grito = frase.upper()"),
        ],
    ),
    Entrada(
        python="x.lower()",
        formas=[
            "{x} (en minusculas|en minuscula|con minusculas|todo en minusculas|en letras minusculas|en letra minuscula|con letras minusculas|pasado a minusculas|convertido a minusculas|en minus)",
            "(minusculas de|pasa a minusculas|convierte a minusculas|version en minusculas de|todo en minusculas) {x}",
        ],
        codigo=_metodo("lower"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto en minúsculas",
        ejemplos=[("muestra nombre en minúsculas", "print(nombre.lower())")],
    ),
    Entrada(
        python="x.capitalize()",
        formas=[
            "{x} (con mayuscula inicial|con la primera en mayuscula|con la primera letra en mayuscula|con la inicial en mayuscula|con mayuscula al principio|empezando por mayuscula|empezando con mayuscula)",
        ],
        codigo=_metodo("capitalize"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="La primera letra en mayúscula (y el resto en minúsculas)",
        ejemplos=[("muestra texto con mayúscula inicial", "print(texto.capitalize())")],
    ),
    Entrada(
        python="x.title()",
        formas=[
            "{x} (como titulo|en forma de titulo|en formato titulo|con cada palabra en mayuscula|con mayuscula en cada palabra|cada palabra con mayuscula|con las iniciales en mayuscula)",
            "{x} con (primera letra|inicial|primera) de cada palabra en <texto_mayus>",
        ],
        codigo=_metodo("title"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Cada palabra empieza en mayúscula",
        ejemplos=[("muestra texto como título", "print(texto.title())")],
    ),
    Entrada(
        python="x.swapcase()",
        formas=[
            "{x} con <texto_mayus> y <texto_minus> (cambiadas|intercambiadas|al reves|del reves|invertidas|cambiados)",
            "{x} (cambiando|intercambiando|invirtiendo) <texto_mayus> (y|por) <texto_minus>",
        ],
        codigo=_metodo("swapcase"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Cambia las mayúsculas por minúsculas y al revés",
        ejemplos=[("muestra nombre con las mayúsculas y minúsculas cambiadas", "print(nombre.swapcase())")],
    ),
    Entrada(
        python="x = x.upper()",
        formas=[
            "<texto_pasar> {d:destino} (a|en) <texto_mayus>",
            "<texto_pasar> a <texto_mayus> {d:destino}",
            "(mayusculas|en mayusculas) {d:destino}",
        ],
        codigo=_en_sitio("{x}.upper()"),
        clase="sentencia",
        descripcion="Pasa a mayúsculas el texto guardado en una variable",
        ejemplos=[("pasa nombre a mayúsculas", "nombre = nombre.upper()"), ("pon texto en mayúsculas", "texto = texto.upper()")],
    ),
    Entrada(
        python="x = x.lower()",
        formas=[
            "<texto_pasar> {d:destino} (a|en) <texto_minus>",
            "<texto_pasar> a <texto_minus> {d:destino}",
            "(minusculas|en minusculas) {d:destino}",
        ],
        codigo=_en_sitio("{x}.lower()"),
        clase="sentencia",
        descripcion="Pasa a minúsculas el texto guardado en una variable",
        ejemplos=[("convierte frase a minúsculas", "frase = frase.lower()")],
    ),
    Entrada(
        python="x = x.swapcase()",
        formas=[
            "(intercambia|intercambiar|cambia|cambiar|invierte|invertir) <texto_mayus> (y|por) <texto_minus> (de|en|a) {d:destino}",
        ],
        codigo=_en_sitio("{x}.swapcase()"),
        clase="sentencia",
        descripcion="Cambia las mayúsculas por minúsculas (y al revés) en una variable de texto",
        ejemplos=[("intercambia mayúsculas y minúsculas de texto", "texto = texto.swapcase()")],
    ),
    Entrada(
        python="x = x.capitalize()",
        formas=[
            "<texto_pasar> {d:destino} (con mayuscula inicial|con la primera en mayuscula|con la primera letra en mayuscula|con la inicial en mayuscula|empezando por mayuscula)",
            "(pon|poner) (mayuscula inicial|inicial en mayuscula|primera letra en mayuscula|primera en mayuscula) (a|en) {d:destino}",
        ],
        codigo=_en_sitio("{x}.capitalize()"),
        clase="sentencia",
        descripcion="Deja una variable de texto con la primera letra en mayúscula (y el resto en minúsculas)",
        ejemplos=[("pon nombre con mayúscula inicial", "nombre = nombre.capitalize()")],
    ),
    Entrada(
        python="x = x[:1].upper() + x[1:]",
        formas=["<texto_pasar> (primera letra|inicial|primera) de {d:destino} (en|a) <texto_mayus>"],
        codigo=_primera_mayuscula_en,
        clase="sentencia",
        descripcion="Pone en mayúscula solo la primera letra de una variable de texto (el resto se queda igual)",
        ejemplos=[("pon la primera letra de nombre en mayúscula", "nombre = nombre[:1].upper() + nombre[1:]")],
    ),
    Entrada(
        python="x = x.title()",
        formas=[
            "<texto_pasar> {d:destino} (como titulo|en formato titulo|en forma de titulo|con cada palabra en mayuscula|con mayuscula en cada palabra|con iniciales en mayuscula)",
        ],
        codigo=_en_sitio("{x}.title()"),
        clase="sentencia",
        descripcion="Deja una variable de texto con cada palabra empezando en mayúscula",
        ejemplos=[("pon texto como título", "texto = texto.title()")],
    ),
    # --- Espacios --------------------------------------------------------
    Entrada(
        python="x.strip()",
        formas=[
            "{x} sin espacios <texto_lados>",
            "{x} sin espacios (al principio ni al final|delante ni detras|ni al principio ni al final)",
            "{x} (limpio|limpia|limpios|recortado|recortada)",
        ],
        codigo=_metodo("strip"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Sin espacios al principio ni al final",
        nota="Los espacios de en medio se quedan. Para quitarlos todos: «texto sin espacios».",
        ejemplos=[
            ("muestra texto sin espacios a los lados", "print(texto.strip())"),
            ("nombre limpio vale nombre recortado", "nombre_limpio = nombre.strip()"),
        ],
    ),
    Entrada(
        python="x.lstrip()",
        formas=["{x} sin espacios <texto_inicio>"],
        codigo=_metodo("lstrip"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Sin los espacios del principio",
        ejemplos=[("muestra texto sin espacios al principio", "print(texto.lstrip())")],
    ),
    Entrada(
        python="x.rstrip()",
        formas=["{x} sin (espacios|saltos de linea|espacios ni saltos de linea) <texto_final>"],
        codigo=_metodo("rstrip"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Sin los espacios (ni saltos de línea) del final",
        ejemplos=[("muestra texto sin espacios al final", "print(texto.rstrip())")],
    ),
    Entrada(
        python="x = x.strip()",
        formas=[
            "<quitar> espacios <texto_lados> (de|a|en) {d:destino}",
            "(limpia|limpiar|recorta|recortar) [espacios (de|a|en)] {d:destino}",
        ],
        codigo=_en_sitio("{x}.strip()"),
        clase="sentencia",
        descripcion="Quita los espacios del principio y del final de una variable de texto",
        ejemplos=[("quita los espacios sobrantes de texto", "texto = texto.strip()"), ("limpia nombre", "nombre = nombre.strip()")],
    ),
    Entrada(
        python="x = x.lstrip()",
        formas=["<quitar> espacios <texto_inicio> (de|a|en) {d:destino}"],
        codigo=_en_sitio("{x}.lstrip()"),
        clase="sentencia",
        descripcion="Quita los espacios del principio de una variable de texto",
        ejemplos=[("quita los espacios del principio de texto", "texto = texto.lstrip()")],
    ),
    Entrada(
        python="x = x.rstrip()",
        formas=["<quitar> (espacios|saltos de linea) <texto_final> (de|a|en) {d:destino}"],
        codigo=_en_sitio("{x}.rstrip()"),
        clase="sentencia",
        descripcion="Quita los espacios del final de una variable de texto",
        ejemplos=[("quita los espacios del final de frase", "frase = frase.rstrip()")],
    ),
    Entrada(
        python="x.strip(c)",
        formas=["{x} sin {c} <texto_lados>"],
        codigo=_quitar_lados("strip"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Sin un signo (o una letra) al principio ni al final: «frase sin puntos a los lados»",
        ejemplos=[("muestra frase sin guiones a los lados", "print(frase.strip('-'))")],
    ),
    Entrada(
        python="x.lstrip(c)",
        formas=["{x} sin {c} <texto_inicio>"],
        codigo=_quitar_lados("lstrip"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Sin un signo (o una letra) al principio: «n sin los ceros de delante»",
        ejemplos=[("muestra respuesta sin los ceros de delante", "print(respuesta.lstrip('0'))")],
    ),
    Entrada(
        python="x.rstrip(c)",
        formas=["{x} sin {c} <texto_final>"],
        codigo=_quitar_lados("rstrip"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Sin un signo (o una letra) al final: «frase sin el punto del final»",
        ejemplos=[("muestra frase sin el punto del final", "print(frase.rstrip('.'))")],
    ),
    Entrada(
        python="x = x.strip(c)",
        formas=["<quitar> {c} <texto_lados> (de|a|en) {d:destino}"],
        codigo=_quitar_lados_en("strip"),
        clase="sentencia",
        descripcion="Quita un signo (o una letra) del principio y del final de una variable de texto",
        ejemplos=[("quita las comillas de los lados de texto", "texto = texto.strip('\"')")],
    ),
    Entrada(
        python="x = x.lstrip(c)",
        formas=["<quitar> {c} <texto_inicio> (de|a|en) {d:destino}"],
        codigo=_quitar_lados_en("lstrip"),
        clase="sentencia",
        descripcion="Quita un signo (o una letra) del principio de una variable de texto",
        ejemplos=[("quita los ceros del principio de respuesta", "respuesta = respuesta.lstrip('0')")],
    ),
    Entrada(
        python="x = x.rstrip(c)",
        formas=["<quitar> {c} <texto_final> (de|a|en) {d:destino}"],
        codigo=_quitar_lados_en("rstrip"),
        clase="sentencia",
        descripcion="Quita un signo (o una letra) del final de una variable de texto",
        ejemplos=[("quita el punto del final de frase", "frase = frase.rstrip('.')"), ("quita el punto final de frase", "frase = frase.rstrip('.')")],
    ),
    Entrada(
        python="' '.join(x.split())",
        formas=[
            "{x} (sin espacios de mas|sin espacios dobles|sin dobles espacios|sin espacios repetidos|con un solo espacio|con espacios simples|con los espacios arreglados)",
        ],
        codigo=_un_espacio,
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Sin espacios de más: ni a los lados ni dos seguidos en medio",
        ejemplos=[("muestra texto sin espacios de más", "print(' '.join(texto.split()))")],
    ),
    Entrada(
        python="x = ' '.join(x.split())",
        formas=[
            "<quitar> (espacios de mas|espacios dobles|dobles espacios|espacios repetidos) (de|a|en) {d:destino}",
            "(arregla|arreglar|limpia|limpiar) [los] espacios (de|a|en) {d:destino}",
        ],
        codigo=_en_sitio("' '.join({x}.split())"),
        clase="sentencia",
        descripcion="Quita los espacios de más de una variable de texto (a los lados y repetidos)",
        ejemplos=[("quita los espacios de más de texto", "texto = ' '.join(texto.split())")],
    ),
    # --- Quitar letras ---------------------------------------------------
    Entrada(
        python="x.replace(' ', '')",
        formas=["{x} sin (espacios|ningun espacio|blancos|espacios en blanco)", "{x} todo junto"],
        codigo=_sin_grupo("espacios"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto sin ningún espacio (ni en medio)",
        ejemplos=[("muestra texto sin espacios", "print(texto.replace(' ', ''))")],
    ),
    Entrada(
        python="' '.join(x.split()[1:])",
        formas=["{x} sin (primera|primer) palabra"],
        codigo=_sin_palabra(True),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto sin su primera palabra",
        ejemplos=[("muestra texto sin la primera palabra", "print(' '.join(texto.split()[1:]))")],
    ),
    Entrada(
        python="' '.join(x.split()[:-1])",
        formas=["{x} sin (ultima|ultimo) palabra"],
        codigo=_sin_palabra(False),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto sin su última palabra",
        ejemplos=[("muestra texto sin la última palabra", "print(' '.join(texto.split()[:-1]))")],
    ),
    Entrada(
        python="x.replace(palabra, '')",
        formas=["{x} sin (palabra|trozo) {c}"],
        codigo=_sin_trozo,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto sin una palabra (o un trozo) que se diga: «texto sin la palabra mundo»",
        ejemplos=[("muestra texto sin la palabra mundo", "print(texto.replace('mundo', ''))")],
    ),
    Entrada(
        python="x.replace(c, '')",
        formas=["{x} sin <texto_letra> {c}", "{x} sin <texto_letras> {c}", "{x} sin {c}"],
        codigo=_sin,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        texto_en=("c",),
        descripcion="El texto sin una letra (o un signo): «texto sin la letra a», «frase sin comas»",
        nota="Se pueden nombrar: comas, puntos, guiones, barras, asteriscos, comillas, saltos de línea...",
        ejemplos=[
            ("muestra texto sin la letra o", "print(texto.replace('o', ''))"),
            ("muestra frase sin comas", "print(frase.replace(',', ''))"),
        ],
    ),
    Entrada(
        python="''.join(letra for letra in x if letra no es vocal)",
        formas=["{x} sin vocales"],
        codigo=_sin_grupo("vocales"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto sin las vocales",
        ejemplos=[("muestra texto sin vocales", "print(''.join(letra for letra in texto if letra.lower() not in 'aeiouáéíóúü'))")],
    ),
    Entrada(
        python="''.join(letra for letra in x if not letra.isdigit())",
        formas=["{x} sin (numeros|cifras|digitos)"],
        codigo=_sin_grupo("cifras"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto sin las cifras (los números)",
        ejemplos=[("muestra texto sin números", "print(''.join(letra for letra in texto if not letra.isdigit()))")],
    ),
    Entrada(
        python="quitar las tildes (á → a)",
        formas=["{x} sin (tildes|acentos)"],
        codigo=_sin_grupo("tildes"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto sin tildes: «canción» → «cancion» (la ñ se queda)",
        ejemplos=[("muestra frase sin tildes", "print(_es.texto_sin_tildes(frase))")],
    ),
    Entrada(
        python="''.join(letra for letra in x if letra.isalnum() or letra.isspace())",
        formas=["{x} sin (signos de puntuacion|puntuacion|signos)"],
        codigo=_sin_grupo("signos"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto sin signos de puntuación (solo letras, cifras y espacios)",
        ejemplos=[("muestra frase sin signos de puntuación", "print(''.join(letra for letra in frase if letra.isalnum() or letra.isspace()))")],
    ),
    Entrada(
        python="x = x.replace(c, '')",
        formas=["<quitar> {c:texto} (de|del|en|a) {d:destino}"],
        codigo=_quitar_en,
        clase="sentencia",
        descripcion="Quita de una variable de texto una letra o un grupo: comas, espacios, vocales, tildes...",
        ejemplos=[
            ("quita las comas de texto", "texto = texto.replace(',', '')"),
            ("quita la letra a de frase", "frase = frase.replace('a', '')"),
            ("quita los espacios de texto", "texto = texto.replace(' ', '')"),
            ("quita las tildes de texto", "texto = _es.texto_sin_tildes(texto)"),
        ],
    ),
    Entrada(
        python="x = x.replace(c, '') (primero dónde)",
        formas=[
            "<quitar> (de|del|a) {d:destino} (%s)" % "|".join(_QUITABLES),
            "<quitar> (de|del|a) {d:destino} <texto_letra> {c}",
        ],
        codigo=_quitar_de_en,
        clase="sentencia",
        descripcion="Lo mismo dicho al revés: primero de dónde y luego qué se quita",
        ejemplos=[
            ("quita de texto las vocales", "texto = ''.join(letra for letra in texto if letra.lower() not in 'aeiouáéíóúü')"),
            ("borra de frase la letra a", "frase = frase.replace('a', '')"),
        ],
    ),
    Entrada(
        python="x = x[1:]",
        formas=[
            "<quitar> (primera|primer) <texto_letra> (de|a) {d:destino}",
            "<quitar> (primeras|primeros) {n} <texto_letras> (de|a) {d:destino}",
            "<quitar> {n} (primeras|primeros) <texto_letras> (de|a) {d:destino}",
        ],
        codigo=_recortar_en("primeras"),
        clase="sentencia",
        descripcion="Quita la primera letra (o las primeras que se digan) de una variable de texto",
        ejemplos=[("quita la primera letra de nombre", "nombre = nombre[1:]"), ("quita las 2 primeras letras de texto", "texto = texto[2:]")],
    ),
    Entrada(
        python="x = x[:-1]",
        formas=[
            "<quitar> (ultima|ultimo) <texto_letra> (de|a) {d:destino}",
            "<quitar> (ultimas|ultimos) {n} <texto_letras> (de|a) {d:destino}",
            "<quitar> {n} (ultimas|ultimos) <texto_letras> (de|a) {d:destino}",
        ],
        codigo=_recortar_en("ultimas"),
        clase="sentencia",
        descripcion="Quita la última letra (o las últimas que se digan) de una variable de texto",
        ejemplos=[("quita la última letra de nombre", "nombre = nombre[:-1]"), ("borra las 3 últimas letras de frase", "frase = frase[:-3]")],
    ),
    Entrada(
        python="x = y + x",
        formas=[
            "(<anadir>|inserta|insertar) {x:valor} (al principio de|al inicio de|al comienzo de|delante de) {d:destino}",
        ],
        codigo=_poner_delante,
        clase="sentencia",
        descripcion="Pone un texto delante de lo que ya tiene una variable de texto",
        ejemplos=[("añade '¡' al principio de frase", "frase = '¡' + frase")],
    ),
    # --- Cambiar trozos --------------------------------------------------
    Entrada(
        python="x.replace(a, b)",
        formas=[
            "{x} (cambiando|reemplazando|sustituyendo|poniendo) [<texto_letra>] {a} por [<texto_letra>] {b}",
            "(reemplaza|sustituye|cambia) [<texto_letra>] {a} por [<texto_letra>] {b} en {x}",
            "{x} con [<texto_letra>] {b} (en vez de|en lugar de) [<texto_letra>] {a}",
        ],
        codigo=_reemplazar,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        texto_en=("a", "b"),
        descripcion="Cambia un trozo de texto por otro",
        nota="«por nada» lo quita. Se pueden nombrar signos: «cambiando los espacios por guiones».",
        ejemplos=[
            ("muestra texto cambiando 'o' por 'a'", "print(texto.replace('o', 'a'))"),
            ("muestra texto cambiando los espacios por guiones", "print(texto.replace(' ', '-'))"),
        ],
    ),
    Entrada(
        python="x = x.replace(a, b)",
        formas=["(cambia|reemplaza|sustituye) [<texto_letra>] {a:valor} por [<texto_letra>] {b:valor} en {destino:destino}"],
        codigo=_cambiar_en,
        clase="sentencia",
        texto_en=("a", "b"),
        descripcion="Cambia, dentro de una variable de texto, un trozo por otro",
        ejemplos=[
            ("cambia 'o' por 'a' en texto", "texto = texto.replace('o', 'a')"),
            ("cambia la letra a por la e en frase", "frase = frase.replace('a', 'e')"),
        ],
    ),
    # --- Partir y unir ---------------------------------------------------
    Entrada(
        python="x.split()",
        formas=[
            "(palabras de|parte en palabras|divide en palabras) {x}",
            "lista de palabras de {x}",
            "{x} (en palabras|partido en palabras|separado en palabras|dividido en palabras|palabra a palabra|palabra por palabra)",
            "{x} (como|en forma de|convertido en|convertida en|pasado a|pasada a) lista de palabras",
        ],
        codigo=_metodo("split", "list"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Las palabras de un texto, en una lista",
        ejemplos=[("muestra las palabras de texto", "print(texto.split())")],
    ),
    Entrada(
        python="x.split(sep)",
        formas=["{x} (partido por|separado por|dividido por|cortado por|cortando por) {sep}", "(parte|divide|corta) {x} (por|en cada) {sep}"],
        codigo=_partir,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Parte un texto cada vez que aparece un separador",
        ejemplos=[
            ("muestra texto partido por ','", "print(texto.split(','))"),
            ("palabras vale texto separado por espacios", "palabras = texto.split()"),
            ("muestra texto partido por comas", "print(texto.split(','))"),
        ],
    ),
    Entrada(
        python="x.splitlines()",
        formas=[
            "(lineas|renglones) de {x}",
            "lista de (lineas|renglones) de {x}",
            "{x} (en lineas|partido en lineas|separado en lineas|linea a linea|linea por linea|por lineas)",
            "{x} (como|en forma de|convertido en|convertida en|pasado a|pasada a) lista de (lineas|renglones)",
        ],
        codigo=_metodo("splitlines", "list"),
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Las líneas de un texto, en una lista",
        ejemplos=[("muestra las líneas de texto", "print(texto.splitlines())")],
    ),
    Entrada(
        python="list(x)",
        formas=["(letras|caracteres) de {x}", "{x} letra a letra"],
        codigo="list({x})",
        tipo="list",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Las letras de un texto, en una lista",
        ejemplos=[("muestra las letras de nombre", "print(list(nombre))")],
    ),
    Entrada(
        python="for palabra in x.split()",
        formas=["(para|por) cada palabra (de|en|dentro de|que hay en|del) {iterable:expr}"],
        codigo=_para_cada_trozo("split"),
        clase="bloque",
        bloque="para",
        descripcion="Repite algo con cada palabra de un texto",
        nota="Si es una lista, recorre la lista; si es el nombre de un archivo, recorre las palabras del archivo.",
        ejemplos=[("para cada palabra de texto muestra palabra", "for palabra in texto.split():\n    print(palabra)")],
    ),
    Entrada(
        python="for linea in x.splitlines()",
        formas=["(para|por) cada (linea|renglon) (de|en|dentro de|que hay en|del) {iterable:expr}"],
        codigo=_para_cada_trozo("splitlines"),
        clase="bloque",
        bloque="para",
        descripcion="Repite algo con cada línea de un texto",
        nota="Si es un archivo, se leen sus líneas.",
        ejemplos=[("para cada línea de texto muestra linea", "for linea in texto.splitlines():\n    print(linea)")],
    ),
    Entrada(
        python="sep.join(lista)",
        formas=[
            "(une|junta|unir|juntar|pega|pegar) {xs:lista} sin (espacios|separador|separacion|nada en medio|nada)",
            "(une|junta|unir|juntar|pega|pegar) {xs:lista} [(con|separados por|separando con|usando|poniendo) {sep}]",
            "{xs} (unidos|unidas|juntos|juntas|pegados|pegadas) (con|por|separados por|usando) {sep}",
            "{xs} (unidos|unidas|juntos|juntas|pegados|pegadas) sin (espacios|separador|separacion|nada)",
        ],
        codigo=_unir,
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Une los elementos de una lista (o varios textos) en un texto",
        nota="Sin decir con qué, se unen con un espacio. «con comas» pone una coma y un espacio.",
        ejemplos=[
            ("muestra une palabras con ', '", "print(_es.unir(palabras, ', '))"),
            ("muestra une palabras con comas", "print(_es.unir(palabras, ', '))"),
            ("muestra une las letras de nombre sin espacios", "print(_es.unir(list(nombre), ''))"),
            ("saludo vale une frase y nombre", "saludo = _es.unir([frase, nombre], ' ')"),
        ],
    ),
    Entrada(
        python="'-'.join(x)",
        formas=[
            "{x} con {c} entre (cada letra|letras|letra y letra|cada caracter|caracteres|cada palabra|palabras|palabra y palabra)",
        ],
        codigo=_intercalar,
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto con un signo metido entre cada letra (o entre cada palabra)",
        ejemplos=[
            ("muestra texto con un guion entre cada letra", "print('-'.join(texto))"),
            ("muestra texto con comas entre las palabras", "print(', '.join(texto.split()))"),
        ],
    ),
    # --- Empieza, termina, contiene ---------------------------------------
    Entrada(
        python="x.startswith(y)",
        formas=_EMPIEZA_POR,
        codigo=_empieza_con,
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto empieza por otro",
        ejemplos=[("si nombre empieza por 'A'", "if nombre.startswith('A'):\n    pass")],
    ),
    Entrada(
        python="not x.startswith(y)",
        formas=_no(_EMPIEZA_POR),
        codigo=_no_empieza_con,
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no empieza por otro",
        ejemplos=[("si nombre no empieza por 'A'", "if not nombre.startswith('A'):\n    pass")],
    ),
    Entrada(
        python="x.endswith(y)",
        formas=_TERMINA_EN,
        codigo=_termina_en,
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto termina en otro",
        ejemplos=[("si archivo termina en '.txt'", "if archivo.endswith('.txt'):\n    pass")],
    ),
    Entrada(
        python="not x.endswith(y)",
        formas=_no(_TERMINA_EN),
        codigo=_no_termina_en,
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no termina en otro",
        ejemplos=[("si frase no termina en un punto", "if not frase.endswith('.'):\n    pass")],
    ),
    Entrada(
        python="x[:1].isupper()",
        formas=_EMPIEZA_MAYUSCULA,
        codigo=_comprobar("{x}[:1].isupper()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto empieza por mayúscula",
        ejemplos=[("si nombre empieza por mayúscula", "if nombre[:1].isupper():\n    pass")],
    ),
    Entrada(
        python="not x[:1].isupper()",
        formas=_no(_EMPIEZA_MAYUSCULA),
        codigo=_comprobar("not {x}[:1].isupper()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no empieza por mayúscula",
        ejemplos=[("si nombre no empieza con mayúscula", "if not nombre[:1].isupper():\n    pass")],
    ),
    Entrada(
        python="x[:1].islower()",
        formas=_EMPIEZA_MINUSCULA,
        codigo=_comprobar("{x}[:1].islower()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto empieza por minúscula",
        ejemplos=[("si frase empieza por minúscula", "if frase[:1].islower():\n    pass")],
    ),
    # --- Sin mirar mayúsculas --------------------------------------------
    Entrada(
        python="x.lower() == y.lower()",
        formas=[
            "{x} (es|sea|son|sean|vale) {y}" + _SIN_MIRAR,
            "{x} <igual> {y}" + _SIN_MIRAR,
        ],
        codigo=_comparar_sin_mayusculas("{x} == {y}"),
        tipo="bool",
        precedencia=COMPARACION,
        texto_en=("y",),
        descripcion="Si dos textos son iguales aunque cambien las mayúsculas",
        ejemplos=[
            ("si nombre es ana sin mirar mayúsculas", "if nombre.lower() == 'ana':\n    pass"),
            ("si respuesta es igual a frase ignorando las mayúsculas", "if respuesta.lower() == frase.lower():\n    pass"),
        ],
    ),
    Entrada(
        python="x.lower() != y.lower()",
        formas=[
            "{x} no (es|sea|son|sean|vale) {y}" + _SIN_MIRAR,
            "{x} <distinto> {y}" + _SIN_MIRAR,
        ],
        codigo=_comparar_sin_mayusculas("{x} != {y}"),
        tipo="bool",
        precedencia=COMPARACION,
        texto_en=("y",),
        descripcion="Si dos textos son distintos aunque no se miren las mayúsculas",
        ejemplos=[("si respuesta no es si sin mirar mayúsculas", "if respuesta.lower() != 'si':\n    pass")],
    ),
    Entrada(
        python="y.lower() in x.lower()",
        formas=["{x} (contiene|incluye|tiene|lleva) {y}" + _SIN_MIRAR],
        codigo=_comparar_sin_mayusculas("{y} in {x}"),
        tipo="bool",
        precedencia=COMPARACION,
        texto_en=("y",),
        descripcion="Si un texto contiene otro, aunque cambien las mayúsculas",
        ejemplos=[("si frase contiene hola sin mirar mayúsculas", "if 'hola' in frase.lower():\n    pass")],
    ),
    Entrada(
        python="x.lower().startswith(y.lower())",
        formas=["{x} (empieza|comienza|arranca) (por|con) [<texto_letra>] {y}" + _SIN_MIRAR],
        codigo=_comparar_sin_mayusculas("{x}.startswith({y})"),
        tipo="bool",
        precedencia=COMPARACION,
        texto_en=("y",),
        descripcion="Si un texto empieza por otro, aunque cambien las mayúsculas",
        ejemplos=[("si nombre empieza por a sin mirar mayúsculas", "if nombre.lower().startswith('a'):\n    pass")],
    ),
    Entrada(
        python="x.lower().endswith(y.lower())",
        formas=["{x} (termina|acaba|finaliza) (en|con|por) [<texto_letra>] {y}" + _SIN_MIRAR],
        codigo=_comparar_sin_mayusculas("{x}.endswith({y})"),
        tipo="bool",
        precedencia=COMPARACION,
        texto_en=("y",),
        descripcion="Si un texto termina en otro, aunque cambien las mayúsculas",
        ejemplos=[("si archivo termina en '.TXT' sin mirar mayúsculas", "if archivo.lower().endswith('.txt'):\n    pass")],
    ),
    # --- Orden alfabético ------------------------------------------------
    Entrada(
        python="x.lower() < y.lower()",
        formas=["{x} %s antes (que|de) {y} %s" % (_ANTES, _ALFABETICO), "{x} no %s despues (que|de) {y} %s" % (_ANTES, _ALFABETICO)],
        codigo=_orden_alfabetico("<"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto va antes que otro por orden alfabético (sin mirar mayúsculas)",
        nota="Las letras con tilde y la ñ van detrás de la z.",
        ejemplos=[("si nombre va antes que frase alfabéticamente", "if nombre.lower() < frase.lower():\n    pass")],
    ),
    Entrada(
        python="x.lower() > y.lower()",
        formas=["{x} %s despues (que|de) {y} %s" % (_ANTES, _ALFABETICO), "{x} no %s antes (que|de) {y} %s" % (_ANTES, _ALFABETICO)],
        codigo=_orden_alfabetico(">"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto va después que otro por orden alfabético (sin mirar mayúsculas)",
        ejemplos=[("si nombre va después de frase", "if nombre.lower() > frase.lower():\n    pass")],
    ),
    # --- Comprobar cómo es un texto ---------------------------------------
    Entrada(
        python="x.isdigit()",
        formas=_SON_CIFRAS,
        codigo=_comprobar("{x}.isdigit()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene solo cifras",
        nota="Sirve para saber si lo que ha escrito alguien es un número entero.",
        ejemplos=[("si respuesta son cifras", "if respuesta.isdigit():\n    pass"), ("si respuesta es todo números", "if respuesta.isdigit():\n    pass")],
    ),
    Entrada(
        python="not x.isdigit()",
        formas=_no(_SON_CIFRAS),
        codigo=_comprobar("not {x}.isdigit()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene algo que no es una cifra",
        ejemplos=[("si respuesta no son cifras", "if not respuesta.isdigit():\n    pass")],
    ),
    Entrada(
        python="x.isalpha()",
        formas=_SON_LETRAS,
        codigo=_comprobar("{x}.isalpha()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene solo letras (sin espacios ni cifras)",
        ejemplos=[("si nombre es todo letras", "if nombre.isalpha():\n    pass"), ("si nombre tiene solo letras", "if nombre.isalpha():\n    pass")],
    ),
    Entrada(
        python="not x.isalpha()",
        formas=_no(_SON_LETRAS),
        codigo=_comprobar("not {x}.isalpha()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene algo que no es una letra",
        ejemplos=[("si nombre no es todo letras", "if not nombre.isalpha():\n    pass")],
    ),
    Entrada(
        python="x.isalnum()",
        formas=_SON_LETRAS_Y_CIFRAS,
        codigo=_comprobar("{x}.isalnum()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene solo letras y cifras (sin espacios ni signos)",
        ejemplos=[("si clave es todo letras y números", "if clave.isalnum():\n    pass")],
    ),
    Entrada(
        python="not x.isalnum()",
        formas=_no(_SON_LETRAS_Y_CIFRAS),
        codigo=_comprobar("not {x}.isalnum()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene algo que no es una letra ni una cifra",
        ejemplos=[("si clave no tiene solo letras y números", "if not clave.isalnum():\n    pass")],
    ),
    Entrada(
        python="all(letra.isalpha() or letra.isspace() for letra in x)",
        formas=_SON_LETRAS_Y_ESPACIOS,
        codigo=_comprobar("all(letra.isalpha() or letra.isspace() for letra in {x})"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene solo letras y espacios (sirve para nombres y apellidos)",
        ejemplos=[("si nombre tiene solo letras y espacios", "if all(letra.isalpha() or letra.isspace() for letra in nombre):\n    pass")],
    ),
    Entrada(
        python="not all(letra.isalpha() or letra.isspace() for letra in x)",
        formas=_no(_SON_LETRAS_Y_ESPACIOS),
        codigo=_comprobar("not all(letra.isalpha() or letra.isspace() for letra in {x})"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene algo que no es una letra ni un espacio",
        ejemplos=[("si nombre no tiene solo letras y espacios", "if not all(letra.isalpha() or letra.isspace() for letra in nombre):\n    pass")],
    ),
    Entrada(
        python="x.isupper()",
        formas=_EN_MAYUSCULAS,
        codigo=_comprobar("{x}.isupper()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto está en mayúsculas",
        ejemplos=[("si texto está en mayúsculas", "if texto.isupper():\n    pass"), ("si letra es mayúscula", "if letra.isupper():\n    pass")],
    ),
    Entrada(
        python="not x.isupper()",
        formas=_no(_EN_MAYUSCULAS),
        codigo=_comprobar("not {x}.isupper()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no está en mayúsculas",
        ejemplos=[("si texto no está en mayúsculas", "if not texto.isupper():\n    pass")],
    ),
    Entrada(
        python="x.islower()",
        formas=_EN_MINUSCULAS,
        codigo=_comprobar("{x}.islower()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto está en minúsculas",
        ejemplos=[("si texto está en minúsculas", "if texto.islower():\n    pass")],
    ),
    Entrada(
        python="not x.islower()",
        formas=_no(_EN_MINUSCULAS),
        codigo=_comprobar("not {x}.islower()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no está en minúsculas",
        ejemplos=[("si frase no está en minúsculas", "if not frase.islower():\n    pass")],
    ),
    Entrada(
        python="x.isspace()",
        formas=_SON_ESPACIOS,
        codigo=_comprobar("{x}.isspace()"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene solo espacios",
        ejemplos=[("si texto es todo espacios", "if texto.isspace():\n    pass")],
    ),
    Entrada(
        python="x.strip() == ''",
        formas=_EN_BLANCO,
        codigo=_comprobar("{x}.strip() == ''"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto está en blanco: vacío o con solo espacios",
        ejemplos=[("si respuesta está en blanco", "if respuesta.strip() == '':\n    pass")],
    ),
    Entrada(
        python="x.strip() != ''",
        formas=_no(_EN_BLANCO),
        codigo=_comprobar("{x}.strip() != ''"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene algo escrito (no está en blanco)",
        ejemplos=[("si respuesta no está en blanco", "if respuesta.strip() != '':\n    pass")],
    ),
    Entrada(
        python="x.lower() in 'aeiou'",
        formas=_ES_VOCAL,
        codigo=_comprobar("{x}.lower() in %s" % _VOCALES),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si una letra es una vocal (con tilde o sin ella)",
        ejemplos=[("si letra es una vocal", "if letra.lower() in 'aeiouáéíóúü':\n    pass")],
    ),
    Entrada(
        python="x.lower() not in 'aeiou'",
        formas=_no(_ES_VOCAL),
        codigo=_comprobar("{x}.lower() not in %s" % _VOCALES),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si una letra no es una vocal",
        ejemplos=[("si letra no es vocal", "if letra.lower() not in 'aeiouáéíóúü':\n    pass")],
    ),
    Entrada(
        python="x.isalpha() and x.lower() not in 'aeiou'",
        formas=_ES_CONSONANTE,
        codigo=_comprobar("{x}.isalpha() and {x}.lower() not in %s" % _VOCALES),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si una letra es una consonante",
        ejemplos=[("si letra es consonante", "if letra.isalpha() and letra.lower() not in 'aeiouáéíóúü':\n    pass")],
    ),
    Entrada(
        python="palíndromo (igual del derecho y del revés)",
        formas=_ES_PALINDROMO,
        codigo=_palindromo(False),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si se lee igual del derecho y del revés (sin mirar mayúsculas, espacios ni tildes)",
        ejemplos=[("si palabra es palíndromo", "if _es.texto_es_palindromo(palabra):\n    pass")],
    ),
    Entrada(
        python="no palíndromo",
        formas=_no(_ES_PALINDROMO),
        codigo=_palindromo(True),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si no se lee igual del derecho y del revés",
        ejemplos=[("si palabra no es capicúa", "if not _es.texto_es_palindromo(palabra):\n    pass")],
    ),
    # --- Lo largo que es un texto -----------------------------------------
    Entrada(
        python="_es.texto_es_anagrama(x, y)",
        formas=["{x} (es|son|sea|sean) [un|una] anagrama (de|que) {y}", "{x} y {y} (son|sean) anagramas"],
        codigo=_anagrama(False),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si dos textos tienen las mismas letras en otro orden («amor» y «Roma»)",
        nota="No mira mayúsculas, espacios, signos ni tildes.",
        ejemplos=[("si nombre es anagrama de frase", "if _es.texto_es_anagrama(nombre, frase):\n    pass")],
    ),
    Entrada(
        python="not _es.texto_es_anagrama(x, y)",
        formas=["{x} no (es|son|sea|sean) [un|una] anagrama (de|que) {y}", "{x} y {y} no (son|sean) anagramas"],
        codigo=_anagrama(True),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si dos textos no tienen las mismas letras",
        ejemplos=[("si nombre no es anagrama de texto", "if not _es.texto_es_anagrama(nombre, texto):\n    pass")],
    ),
    Entrada(
        python="len(x) > n",
        formas=["{x} %s mas de {n} %s" % (_TENER, _UNIDAD)],
        codigo=_largo(">"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene más letras (o palabras, o líneas) que un número",
        ejemplos=[
            ("si texto tiene más de 5 letras", "if len(texto) > 5:\n    pass"),
            ("si frase tiene más de 3 palabras", "if len(frase.split()) > 3:\n    pass"),
        ],
    ),
    Entrada(
        python="len(x) < n",
        formas=["{x} %s menos de {n} %s" % (_TENER, _UNIDAD)],
        codigo=_largo("<"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene menos letras (o palabras, o líneas) que un número",
        ejemplos=[("si nombre tiene menos de 3 letras", "if len(nombre) < 3:\n    pass")],
    ),
    Entrada(
        python="len(x) >= n",
        formas=[
            "{x} %s (al menos|como minimo|minimo|por lo menos) {n} %s" % (_TENER, _UNIDAD),
            "{x} no %s menos de {n} %s" % (_TENER, _UNIDAD),
        ],
        codigo=_largo(">="),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene por lo menos tantas letras (o palabras, o líneas)",
        ejemplos=[("si respuesta tiene al menos 8 caracteres", "if len(respuesta) >= 8:\n    pass")],
    ),
    Entrada(
        python="len(x) <= n",
        formas=[
            "{x} %s (como mucho|como maximo|maximo|a lo sumo) {n} %s" % (_TENER, _UNIDAD),
            "{x} no %s mas de {n} %s" % (_TENER, _UNIDAD),
        ],
        codigo=_largo("<="),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene como mucho tantas letras (o palabras, o líneas)",
        ejemplos=[("si nombre tiene como máximo 10 letras", "if len(nombre) <= 10:\n    pass")],
    ),
    Entrada(
        python="len(x) == n",
        formas=["{x} %s [exactamente|justo|justamente] {n} %s" % (_TENER, _UNIDAD)],
        codigo=_largo("=="),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene justo tantas letras (o palabras, o líneas)",
        ejemplos=[("si texto tiene 10 letras", "if len(texto) == 10:\n    pass")],
    ),
    Entrada(
        python="len(x) != n",
        formas=["{x} no %s [exactamente|justo|justamente] {n} %s" % (_TENER, _UNIDAD)],
        codigo=_largo("!="),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no tiene justo tantas letras (o palabras, o líneas)",
        ejemplos=[("si respuesta no tiene 4 letras", "if len(respuesta) != 4:\n    pass")],
    ),
    Entrada(
        python="len(x) > len(y)",
        formas=[
            "{x} (es|sea|son|sean) mas (largo|larga|largos|largas) (que|de) {y} [%s]" % _UNIDAD,
            "{x} %s mas %s (que|de) {y}" % (_TENER, _UNIDAD),
        ],
        codigo=_comparar_largos(">"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto es más largo que otro (o que un número de letras)",
        ejemplos=[
            ("si nombre es más largo que frase", "if len(nombre) > len(frase):\n    pass"),
            ("si texto tiene más palabras que frase", "if len(texto.split()) > len(frase.split()):\n    pass"),
        ],
    ),
    Entrada(
        python="len(x) < len(y)",
        formas=[
            "{x} (es|sea|son|sean) mas (corto|corta|cortos|cortas) (que|de) {y} [%s]" % _UNIDAD,
            "{x} %s menos %s (que|de) {y}" % (_TENER, _UNIDAD),
        ],
        codigo=_comparar_largos("<"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto es más corto que otro (o que un número de letras)",
        ejemplos=[("si nombre tiene menos letras que texto", "if len(nombre) < len(texto):\n    pass")],
    ),
    Entrada(
        python="len(x) == len(y)",
        formas=[
            "{x} (es|sea|son|sean) igual de (largo|larga|largos|largas) que {y}",
            "{x} (es|sea|son|sean) (tan largo|tan larga|tan largos|tan largas) como {y}",
            "{x} %s (tantas|tantos) %s como {y}" % (_TENER, _UNIDAD),
        ],
        codigo=_comparar_largos("=="),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si dos textos son igual de largos",
        ejemplos=[("si nombre es igual de largo que frase", "if len(nombre) == len(frase):\n    pass")],
    ),
    # --- Qué tiene un texto -----------------------------------------------
    Entrada(
        python="any(letra.isdigit() for letra in x)",
        formas=_formas_hay(*_GRUPOS_HAY["cifras"]),
        codigo=_hay("cifras"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene alguna cifra",
        ejemplos=[("si respuesta tiene números", "if any(letra.isdigit() for letra in respuesta):\n    pass")],
    ),
    Entrada(
        python="not any(letra.isdigit() for letra in x)",
        formas=_formas_no_hay(*_GRUPOS_HAY["cifras"][:2]),
        codigo=_hay("cifras", negado=True),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no tiene ninguna cifra",
        ejemplos=[("si nombre no tiene ningún número", "if not any(letra.isdigit() for letra in nombre):\n    pass")],
    ),
    Entrada(
        python="any(letra.isupper() for letra in x)",
        formas=_formas_hay(*_GRUPOS_HAY["mayusculas"]),
        codigo=_hay("mayusculas"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene alguna letra mayúscula",
        ejemplos=[("si respuesta tiene alguna mayúscula", "if any(letra.isupper() for letra in respuesta):\n    pass")],
    ),
    Entrada(
        python="not any(letra.isupper() for letra in x)",
        formas=_formas_no_hay(*_GRUPOS_HAY["mayusculas"][:2]),
        codigo=_hay("mayusculas", negado=True),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no tiene ninguna letra mayúscula",
        ejemplos=[("si texto no tiene mayúsculas", "if not any(letra.isupper() for letra in texto):\n    pass")],
    ),
    Entrada(
        python="any(letra.islower() for letra in x)",
        formas=_formas_hay(*_GRUPOS_HAY["minusculas"]),
        codigo=_hay("minusculas"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene alguna letra minúscula",
        ejemplos=[("si respuesta tiene minúsculas", "if any(letra.islower() for letra in respuesta):\n    pass")],
    ),
    Entrada(
        python="not any(letra.islower() for letra in x)",
        formas=_formas_no_hay(*_GRUPOS_HAY["minusculas"][:2]),
        codigo=_hay("minusculas", negado=True),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no tiene ninguna letra minúscula",
        ejemplos=[("si texto no tiene minúsculas", "if not any(letra.islower() for letra in texto):\n    pass")],
    ),
    Entrada(
        python="any(letra.isalpha() for letra in x)",
        formas=_formas_hay(*_GRUPOS_HAY["letras"]),
        codigo=_hay("letras"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene alguna letra",
        ejemplos=[("si respuesta tiene letras", "if any(letra.isalpha() for letra in respuesta):\n    pass")],
    ),
    Entrada(
        python="not any(letra.isalpha() for letra in x)",
        formas=_formas_no_hay("letras", "(alguna|ninguna) letra"),
        codigo=_hay("letras", negado=True),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no tiene ninguna letra",
        ejemplos=[("si respuesta no tiene letras", "if not any(letra.isalpha() for letra in respuesta):\n    pass")],
    ),
    Entrada(
        python="any(letra in vocales for letra in x)",
        formas=_formas_hay(*_GRUPOS_HAY["vocales"]),
        codigo=_hay("vocales"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene alguna vocal",
        ejemplos=[("si frase tiene vocales", "if any(letra.lower() in 'aeiouáéíóúü' for letra in frase):\n    pass")],
    ),
    Entrada(
        python="not any(letra in vocales for letra in x)",
        formas=_formas_no_hay(*_GRUPOS_HAY["vocales"][:2]),
        codigo=_hay("vocales", negado=True),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no tiene ninguna vocal",
        ejemplos=[("si texto no tiene vocales", "if not any(letra.lower() in 'aeiouáéíóúü' for letra in texto):\n    pass")],
    ),
    Entrada(
        python="' ' in x",
        formas=_formas_hay(*_GRUPOS_HAY["espacios"]),
        codigo=_hay("espacios"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene algún espacio",
        ejemplos=[("si texto tiene espacios", "if ' ' in texto:\n    pass")],
    ),
    Entrada(
        python="' ' not in x",
        formas=_formas_no_hay(*_GRUPOS_HAY["espacios"][:2]),
        codigo=_hay("espacios", negado=True),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no tiene ningún espacio",
        ejemplos=[("si nombre no tiene espacios", "if ' ' not in nombre:\n    pass")],
    ),
    Entrada(
        python="any(not letra.isalnum() ... for letra in x)",
        formas=_formas_hay(*_GRUPOS_HAY["signos"]),
        codigo=_hay("signos"),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene algún signo (algo que no es letra, cifra ni espacio)",
        ejemplos=[
            (
                "si respuesta tiene algún símbolo",
                "if any(not letra.isalnum() and not letra.isspace() for letra in respuesta):\n    pass",
            )
        ],
    ),
    Entrada(
        python="not any(not letra.isalnum() ... for letra in x)",
        formas=_formas_no_hay(*_GRUPOS_HAY["signos"][:2]),
        codigo=_hay("signos", negado=True),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no tiene ningún signo (solo letras, cifras y espacios)",
        ejemplos=[
            (
                "si nombre no tiene signos",
                "if not any(not letra.isalnum() and not letra.isspace() for letra in nombre):\n    pass",
            )
        ],
    ),
    Entrada(
        python="'a' in x",
        formas=[
            "{x} %s <texto_letra> {y}" % _CONTIENE,
            "{x} %s (palabra|trozo|cifra|digito|numero|signo) {y}" % _CONTIENE,
        ],
        codigo=_tiene_trozo(False),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto tiene una letra, una cifra, un signo o una palabra",
        ejemplos=[
            ("si nombre tiene la letra a", "if 'a' in nombre:\n    pass"),
            ("si texto contiene la palabra mundo", "if 'mundo' in texto:\n    pass"),
            ("si respuesta tiene el número 7", "if '7' in respuesta:\n    pass"),
        ],
    ),
    Entrada(
        python="'a' not in x",
        formas=[
            "{x} no %s <texto_letra> {y}" % _CONTIENE,
            "{x} no %s (palabra|trozo|cifra|digito|numero|signo) {y}" % _CONTIENE,
        ],
        codigo=_tiene_trozo(True),
        tipo="bool",
        precedencia=COMPARACION,
        descripcion="Si un texto no tiene una letra, una cifra, un signo o una palabra",
        ejemplos=[("si nombre no tiene la letra e", "if 'e' not in nombre:\n    pass")],
    ),
    # --- Buscar y contar -------------------------------------------------
    Entrada(
        python="x.find(y) + 1",
        formas=[
            "(busca|buscar|encuentra|localiza) [<texto_letra>] {y} (en|dentro de) {x}",
            "(donde aparece|donde empieza|donde comienza|donde sale|en que posicion aparece|en que posicion esta|en que posicion empieza|en que lugar aparece|en que letra empieza|primera posicion de|primera vez que aparece|primera aparicion de) [<texto_letra>] {y} (en|dentro de) {x}",
        ],
        codigo=_buscar("find"),
        tipo="int",
        texto_en=("y",),
        descripcion="En qué posición aparece un trozo dentro de un texto (la primera letra es la 1)",
        nota="Si no aparece, da 0.",
        ejemplos=[
            ("muestra dónde aparece 'mundo' en texto", "print(texto.find('mundo') + 1)"),
            ("muestra busca la letra o en texto", "print(texto.find('o') + 1)"),
        ],
    ),
    Entrada(
        python="x.rfind(y) + 1",
        formas=[
            "(ultima posicion de|ultima vez que aparece|ultima aparicion de|donde aparece por ultima vez|donde esta por ultima vez) [<texto_letra>] {y} (en|dentro de) {x}",
            "donde (aparece|esta|sale) [<texto_letra>] {y} por ultima vez (en|dentro de) {x}",
            "(busca|buscar) desde el final [<texto_letra>] {y} (en|dentro de) {x}",
        ],
        codigo=_buscar("rfind"),
        tipo="int",
        texto_en=("y",),
        descripcion="La posición de la última vez que aparece un trozo en un texto (la primera letra es la 1)",
        nota="Si no aparece, da 0.",
        ejemplos=[("muestra la última posición de 'o' en texto", "print(texto.rfind('o') + 1)")],
    ),
    Entrada(
        python="x.count(y)",
        formas=[
            "(cuantas veces aparece|cuantas veces esta|cuantas veces sale|cuantas veces se repite|cuantas veces hay|veces que aparece|veces que sale|numero de veces que aparece|numero de veces que sale) [<texto_letra>] {y} (en|dentro de) {x}",
            "(cuenta|contar) [cuantas|cuantos] [<texto_letras>] {y} (de|en|que hay en) {x}",
        ],
        codigo=_contar,
        tipo="int",
        texto_en=("y",),
        descripcion="Cuántas veces aparece algo en un texto o una lista",
        ejemplos=[
            ("muestra cuántas veces aparece 'a' en texto", "print(texto.count('a'))"),
            ("muestra cuántas veces sale la letra o en texto", "print(texto.count('o'))"),
            ("n vale cuenta las comas de frase", "n = frase.count(',')"),
        ],
    ),
    Entrada(
        python="sum(1 for letra in x if es vocal)",
        formas=[
            "(cuantas|cuantos|numero de|cantidad de|total de) (vocales|consonantes|mayusculas|minusculas|cifras|digitos|numeros|espacios) (tiene|tienen|lleva|hay en|de|en) {x}",
            "(cuenta|contar) [las|los] (vocales|consonantes|mayusculas|minusculas|cifras|digitos|espacios) (de|en|que hay en) {x}",
        ],
        codigo=_contar_clase,
        tipo="int",
        descripcion="Cuántas vocales (o consonantes, mayúsculas, cifras, espacios) tiene un texto",
        ejemplos=[
            ("muestra cuántas vocales tiene texto", "print(sum(1 for letra in texto.lower() if letra in 'aeiouáéíóúü'))"),
            ("n vale cuántas mayúsculas tiene frase", "n = sum(1 for letra in frase if letra.isupper())"),
        ],
    ),
    Entrada(
        python="len(x.split())",
        formas=[
            "(cuantas palabras tiene|cuantas palabras hay en|cuantas palabras lleva|numero de palabras de|numero de palabras en|cantidad de palabras de|cantidad de palabras en|total de palabras de) {x}",
            "(cuenta|contar) [las] palabras (de|en|que hay en) {x}",
        ],
        codigo=_palabras_contadas("split"),
        tipo="int",
        descripcion="Cuántas palabras tiene un texto",
        ejemplos=[("muestra cuántas palabras tiene texto", "print(len(texto.split()))")],
    ),
    Entrada(
        python="len(x.splitlines())",
        formas=[
            "(cuantas lineas tiene|cuantas lineas hay en|cuantos renglones tiene|numero de lineas de|numero de lineas en|cantidad de lineas de|total de lineas de) {x}",
            "(cuenta|contar) [las] lineas (de|en|que hay en) {x}",
        ],
        codigo=_palabras_contadas("splitlines"),
        tipo="int",
        descripcion="Cuántas líneas tiene un texto",
        ejemplos=[("muestra cuántas líneas tiene texto", "print(len(texto.splitlines()))")],
    ),
    # --- Letras por posición (la primera es la 1) -------------------------
    Entrada(
        python="x[:len(x) // 2]",
        formas=["primera mitad de {x}", "mitad (primera|de delante|izquierda) de {x}"],
        codigo=_mitad(True),
        descripcion="La primera mitad de un texto (o de una lista)",
        ejemplos=[("muestra la primera mitad de texto", "print(texto[:len(texto) // 2])")],
    ),
    Entrada(
        python="x[len(x) // 2:]",
        formas=["(segunda|ultima) mitad de {x}", "mitad (segunda|de detras|derecha) de {x}"],
        codigo=_mitad(False),
        descripcion="La segunda mitad de un texto (o de una lista)",
        ejemplos=[("muestra la segunda mitad de texto", "print(texto[len(texto) // 2:])")],
    ),
    Entrada(
        python="x[1::2]",
        formas=["<texto_letras> (pares|en posiciones pares|en posicion par|de posiciones pares) de {x}"],
        codigo=_saltando("1"),
        descripcion="Las letras de las posiciones pares (la 2.ª, la 4.ª, la 6.ª...)",
        ejemplos=[("muestra las letras pares de texto", "print(texto[1::2])")],
    ),
    Entrada(
        python="x[::2]",
        formas=[
            "<texto_letras> (impares|en posiciones impares|en posicion impar|de posiciones impares) de {x}",
            "<texto_letras> de {x} (de dos en dos|una si y otra no|una si y una no|saltando una)",
        ],
        codigo=_saltando(""),
        descripcion="Una letra sí y otra no, empezando por la primera (la 1.ª, la 3.ª, la 5.ª...)",
        ejemplos=[("muestra las letras impares de texto", "print(texto[::2])"), ("muestra las letras de nombre de dos en dos", "print(nombre[::2])")],
    ),
    Entrada(
        python="_es.posicion(x, letra)",
        formas=["(posicion|lugar|sitio) de <texto_letra> {y} (en|dentro de) {x}"],
        codigo=_posicion_letra,
        tipo="int",
        descripcion="En qué posición está una letra dentro de un texto (la primera es la 1)",
        nota="Igual que en las listas: si no está, avisa con un error.",
        ejemplos=[("muestra la posición de la letra m en texto", "print(_es.posicion(texto, 'm'))")],
    ),
    Entrada(
        python="x[len(x) // 2]",
        formas=["<texto_letra> (del medio|central|de en medio|de enmedio|del centro) de {x}"],
        codigo=_letra_del_medio,
        tipo="str",
        descripcion="La letra que está en el centro de un texto (con un número par de letras, la segunda de las dos del centro)",
        ejemplos=[("muestra la letra del medio de texto", "print(texto[len(texto) // 2])")],
    ),
    Entrada(
        python="x[n - 1]",
        formas=[
            "<texto_letra> [numero] {n} de {x}",
            "<texto_letra> (en|de) [la] posicion {n} de {x}",
            "<texto_ordinal> <texto_letra> de {x}",
            "(inicial|letra inicial) de {x}",
        ],
        codigo=_letra,
        tipo="str",
        descripcion="La letra que está en una posición (la primera es la 1)",
        nota="Se cuenta como las personas: la primera letra es la 1. La última es «la última letra».",
        ejemplos=[
            ("muestra la primera letra de nombre", "print(nombre[0])"),
            ("muestra la última letra de nombre", "print(nombre[-1])"),
            ("muestra la letra 3 de texto", "print(texto[2])"),
        ],
    ),
    Entrada(
        python="x.split()[n - 1]",
        formas=["palabra [numero] {n} de {x}", "<texto_ordinal> palabra de {x}"],
        codigo=_de_partes("split"),
        tipo="str",
        descripcion="La palabra que está en una posición (la primera es la 1)",
        ejemplos=[("muestra la última palabra de texto", "print(texto.split()[-1])"), ("muestra la palabra 2 de texto", "print(texto.split()[1])")],
    ),
    Entrada(
        python="x.splitlines()[n - 1]",
        formas=["(linea|renglon) [numero] {n} de {x}", "<texto_ordinal> (linea|renglon) de {x}"],
        codigo=_de_partes("splitlines"),
        tipo="str",
        descripcion="La línea que está en una posición (la primera es la 1)",
        ejemplos=[("muestra la primera línea de texto", "print(texto.splitlines()[0])")],
    ),
    Entrada(
        python="x[a - 1:b]",
        formas=[
            "<texto_letras> (de|desde) {a} (a|hasta) {b} de {x}",
            "<texto_letras> {a} (a|hasta) {b} de {x}",
            "(de|desde) <texto_letra> {a} (a|hasta) [<texto_letra>] {b} de {x}",
            "(trozo|parte|pedazo|fragmento) de {x} (de|desde) [<texto_letra>] {a} (a|hasta) [<texto_letra>] {b}",
        ],
        codigo=_trozo,
        tipo="str",
        descripcion="Un trozo de un texto: de una letra a otra (las dos incluidas, la primera es la 1)",
        ejemplos=[
            ("muestra las letras de la 2 a la 4 de texto", "print(texto[1:4])"),
            ("muestra los caracteres del 1 al 3 de nombre", "print(nombre[:3])"),
        ],
    ),
    Entrada(
        python="x[a - 1:b]",
        formas=["{x} (de|desde) <texto_letra> {a} (a|hasta) [<texto_letra>] {b}"],
        codigo=_trozo,
        tipo="str",
        precedencia=ADJETIVO,
        sufijo=ADJETIVO,
        descripcion="El texto de una letra a otra: «texto desde la letra 2 hasta la 4»",
        ejemplos=[("muestra texto desde la letra 2 hasta la 4", "print(texto[1:4])")],
    ),
    Entrada(
        python="x[n - 1:]",
        formas=[
            "{x} (desde|a partir de|empezando en|empezando por) <texto_letra> {a}",
            "<texto_letras> de {x} (desde|a partir de) [<texto_letra>] {a}",
        ],
        codigo=_trozo,
        tipo="str",
        precedencia=ADJETIVO,
        sufijo=ADJETIVO,
        descripcion="El texto desde una letra hasta el final (la primera es la 1)",
        ejemplos=[("muestra texto desde la letra 3", "print(texto[2:])")],
    ),
    Entrada(
        python="x[:n]",
        formas=["{x} hasta <texto_letra> {b} [incluida|incluido]"],
        codigo=_trozo,
        tipo="str",
        precedencia=ADJETIVO,
        sufijo=ADJETIVO,
        descripcion="El texto desde el principio hasta una letra (incluida)",
        ejemplos=[("muestra texto hasta la letra 5", "print(texto[:5])")],
    ),
    Entrada(
        python="x[:n]",
        formas=[
            "(primeras|primeros) {n} [letras|caracteres|elementos|simbolos] de {x}",
            "(las|los) {n} (primeras|primeros) [letras|caracteres|elementos|simbolos] de {x}",
        ],
        codigo=lambda v, p: p.nodo("%s[:%s]" % (p.envolver(v["x"]), v["n"].codigo), v["x"].tipo, [v["x"], v["n"]]),
        descripcion="El principio de un texto o una lista",
        ejemplos=[("muestra las primeras 3 letras de nombre", "print(nombre[:3])"), ("muestra las 2 primeras letras de texto", "print(texto[:2])")],
    ),
    Entrada(
        python="x[-n:]",
        formas=[
            "(ultimas|ultimos) {n} [letras|caracteres|elementos|simbolos] de {x}",
            "(las|los) {n} (ultimas|ultimos) [letras|caracteres|elementos|simbolos] de {x}",
        ],
        codigo=lambda v, p: p.nodo("%s[-%s:]" % (p.envolver(v["x"]), p.envolver(v["n"])), v["x"].tipo, [v["x"], v["n"]]),
        descripcion="El final de un texto o una lista",
        ejemplos=[("muestra las últimas 2 letras de nombre", "print(nombre[-2:])")],
    ),
    Entrada(
        python="x[1:]",
        formas=[
            "{x} sin (primera|primer|inicial) [<texto_letra>]",
            "{x} sin (primeras|primeros) {n} <texto_letras>",
            "{x} sin {n} (primeras|primeros) <texto_letras>",
        ],
        codigo=_sin_primeras,
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto sin la primera letra (o sin las primeras que se digan)",
        ejemplos=[("muestra nombre sin la primera letra", "print(nombre[1:])"), ("muestra texto sin las 2 primeras letras", "print(texto[2:])")],
    ),
    Entrada(
        python="x[:-1]",
        formas=[
            "{x} sin (ultima|ultimo) [<texto_letra>]",
            "{x} sin (ultimas|ultimos) {n} <texto_letras>",
            "{x} sin {n} (ultimas|ultimos) <texto_letras>",
        ],
        codigo=_sin_ultimas,
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto sin la última letra (o sin las últimas que se digan)",
        ejemplos=[("muestra nombre sin la última letra", "print(nombre[:-1])"), ("muestra texto sin las 3 últimas letras", "print(texto[:-3])")],
    ),
    Entrada(
        python="''.join(palabra[0] for palabra in x.split())",
        formas=["iniciales de {x}"],
        codigo=_iniciales,
        tipo="str",
        descripcion="Las iniciales de las palabras de un texto, en mayúsculas: «Ana López» → «AL»",
        ejemplos=[("muestra las iniciales de texto", "print(''.join(palabra[0].upper() for palabra in texto.split()))")],
    ),
    # --- Repetir, rellenar y alinear -------------------------------------
    Entrada(
        python="'-' * n",
        formas=["(linea|raya|tira|hilera|ristra|fila) de {n} {c}"],
        codigo=_tira,
        tipo="str",
        descripcion="Una línea hecha con un signo repetido: guiones, asteriscos, iguales...",
        ejemplos=[("muestra una línea de 20 guiones", "print('-' * 20)"), ("muestra una fila de 5 '*'", "print('*' * 5)")],
    ),
    Entrada(
        python="'-' * n (seguidos)",
        formas=["{n} (%s) (seguidos|seguidas|juntos|juntas|en fila|en linea)" % _EN_FILA],
        codigo=_seguidos,
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Un signo repetido tantas veces seguidas: «10 guiones seguidos»",
        ejemplos=[("muestra 10 asteriscos seguidos", "print('*' * 10)")],
    ),
    Entrada(
        python="'\"' + x + '\"'",
        formas=[
            "{x} entre (comillas|comillas dobles|comillas simples|parentesis|corchetes|llaves|signos de exclamacion|signos de interrogacion|exclamaciones|interrogaciones|asteriscos)",
        ],
        codigo=_entre_signos,
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto con un signo a cada lado: entre comillas, entre paréntesis, entre signos de exclamación...",
        ejemplos=[
            ("muestra nombre entre comillas", "print('\"' + nombre + '\"')"),
            ("muestra hola entre paréntesis", "print('(hola)')"),
            ("muestra frase entre signos de exclamación", "print('¡' + frase + '!')"),
        ],
    ),
    Entrada(
        python="x * n",
        formas=["{x} repetido {n} (veces|vez)", "{x} repetida {n} (veces|vez)", "repite {x} {n} veces seguidas"],
        codigo=_repetido,
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Un texto repetido varias veces",
        ejemplos=[("muestra '-' repetido 10 veces", "print('-' * 10)")],
    ),
    Entrada(
        python="x.zfill(n)",
        formas=[
            "{x} (con ceros|rellenado con ceros|rellenada con ceros|relleno de ceros|completado con ceros|completada con ceros) [delante|a la izquierda|por delante|al principio] (hasta|a|en|con) {n} [cifras|digitos|caracteres|posiciones|numeros]",
            "{x} con {n} (cifras|digitos) [con ceros delante|con ceros]",
        ],
        codigo=_rellenar("zfill"),
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Un número (o texto) con ceros delante hasta tener las cifras que se digan: 7 → «007»",
        ejemplos=[("muestra n con ceros delante hasta 3 cifras", "print(_es.texto(n).zfill(3))"), ("muestra x con 2 cifras", "print(_es.texto(x).zfill(2))")],
    ),
    Entrada(
        python="x.center(n)",
        formas=[
            "{x} (centrado|centrada|en el centro|en medio) (en|de|a|con) {n} [espacios|caracteres|letras|huecos|columnas|posiciones] [(con|rellenando con|relleno de|rellenado con) {c}]",
        ],
        codigo=_rellenar("center"),
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto en el centro de un hueco de tantos espacios (o del signo que se diga)",
        ejemplos=[
            ("muestra nombre centrado en 20 espacios", "print(nombre.center(20))"),
            ("muestra texto centrado en 30 con asteriscos", "print(texto.center(30, '*'))"),
        ],
    ),
    Entrada(
        python="x.ljust(n)",
        formas=[
            "{x} (alineado|alineada|ajustado|ajustada|pegado|pegada) a izquierda (en|de|a|con|hasta) {n} [espacios|caracteres|letras|huecos|columnas|posiciones] [(con|rellenando con|relleno de|rellenado con) {c}]",
            "{x} rellenado (con espacios|por la derecha) hasta {n} [espacios|caracteres|letras|posiciones]",
        ],
        codigo=_rellenar("ljust"),
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto a la izquierda de un hueco de tantos espacios (para hacer columnas)",
        ejemplos=[("muestra nombre alineado a la izquierda en 10", "print(nombre.ljust(10))")],
    ),
    Entrada(
        python="x.rjust(n)",
        formas=[
            "{x} (alineado|alineada|ajustado|ajustada|pegado|pegada) a derecha (en|de|a|con|hasta) {n} [espacios|caracteres|letras|huecos|columnas|posiciones] [(con|rellenando con|relleno de|rellenado con) {c}]",
            "{x} rellenado por la izquierda hasta {n} [espacios|caracteres|letras|posiciones]",
        ],
        codigo=_rellenar("rjust"),
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="El texto (o número) a la derecha de un hueco de tantos espacios (para hacer columnas)",
        ejemplos=[("muestra precio alineado a la derecha en 8", "print(_es.texto(precio).rjust(8))")],
    ),
    # --- Números con formato ---------------------------------------------
    Entrada(
        python="f'{x:.2f}'",
        formas=[
            "{x} con {n} (decimales|decimal|cifras decimales) [fijos|exactos|siempre]",
            "{x} (formateado|escrito|mostrado) (con|a) {n} (decimales|decimal|cifras decimales)",
        ],
        codigo=_con_decimales,
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Un número escrito siempre con los decimales que se digan: 2,5 → «2,50»",
        nota="Es para enseñarlo: el resultado es un texto. Para hacer cuentas, «redondeado a 2 decimales».",
        ejemplos=[("muestra precio con 2 decimales", "print(f'{precio:.2f}'.replace('.', ','))")],
    ),
    Entrada(
        python="f'{x:.2f} €'",
        formas=[
            "{x} (en euros|como euros|con el simbolo del euro|con simbolo de euro|como dinero|como moneda|en formato dinero|en formato de dinero|en formato moneda)",
        ],
        codigo=_dinero,
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Una cantidad de dinero con dos decimales y el euro: 2,5 → «2,50 €»",
        ejemplos=[("muestra precio en euros", "print(f'{precio:.2f} €'.replace('.', ','))")],
    ),
    Entrada(
        python="f'{x:.0%}'",
        formas=["{x} (como|en|en forma de|en formato) (porcentaje|tanto por ciento) [con {n} (decimales|decimal)]"],
        codigo=_porcentaje,
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Un número como porcentaje: 0,25 → «25%»",
        nota="El número tiene que ser la parte de uno: 0,5 es el 50%.",
        ejemplos=[("muestra 0,25 como porcentaje", "print(f'{0.25:.0%}')"), ("muestra nota entre 10 como porcentaje", "print(f'{(nota / 10):.0%}')")],
    ),
    Entrada(
        python="f'{x:_}' (con puntos de miles)",
        formas=["{x} con (separador|separadores|separacion|puntos|punto) de (miles|millares) [y {n} (decimales|decimal)]"],
        codigo=_miles,
        tipo="str",
        precedencia=POSTFIJO,
        sufijo=ADJETIVO,
        descripcion="Un número con puntos para separar los miles: 1234567 → «1.234.567»",
        ejemplos=[("muestra 1234567 con separador de miles", "print(f'{1234567:_}'.replace('.', ',').replace('_', '.'))")],
    ),
    # --- Letras y códigos ------------------------------------------------
    Entrada(
        python="ord(c)",
        formas=[
            "(codigo|numero|valor|codigo ascii|codigo unicode|valor ascii|numero ascii) de <texto_letra> {x}",
            "(codigo|codigo ascii|codigo unicode|valor ascii|numero ascii) de {x}",
        ],
        codigo=_codigo_de_letra,
        tipo="int",
        descripcion="El número (código) que tiene una letra en el ordenador: la «a» es el 97",
        ejemplos=[("muestra el código de la letra a", "print(ord('a'))")],
    ),
    Entrada(
        python="chr(n)",
        formas=[
            "<texto_letra> (con|de|del|que tiene|cuyo) (codigo|numero|valor|codigo ascii|codigo unicode) {n}",
            "<texto_letra> (que corresponde a|que corresponde al|que va con|del) (codigo|numero) {n}",
        ],
        codigo=_letra_de_codigo,
        tipo="str",
        descripcion="La letra que tiene un número (código) en el ordenador: el 65 es la «A»",
        ejemplos=[("muestra la letra con código 65", "print(chr(65))")],
    ),
    Entrada(
        python="'abcdefghijklmnñopqrstuvwxyz'",
        formas=["(abecedario|alfabeto)"],
        codigo=repr(ABECEDARIO),
        tipo="str",
        descripcion="Las letras del abecedario, en minúsculas y en orden (con la ñ)",
        ejemplos=[("para cada letra en el abecedario", "for letra in 'abcdefghijklmnñopqrstuvwxyz':\n    pass")],
    ),
    Entrada(
        python="'\\n'",
        formas=["(salto|saltos) de (linea|renglon)", "(nueva linea|cambio de linea)"],
        codigo=repr("\n"),
        tipo="str",
        descripcion="Un salto de línea, para meterlo en un texto",
        ejemplos=[("mensaje vale 'hola' más salto de línea más 'adiós'", "mensaje = 'hola' + '\\n' + 'adiós'")],
    ),
    Entrada(
        python="'\\t'",
        formas=["(tabulador|tabulacion)"],
        codigo=repr("\t"),
        tipo="str",
        descripcion="Un tabulador (un hueco grande), para hacer columnas en un texto",
        ejemplos=[("muestra nombre más tabulador más texto", "print(nombre + '\\t' + texto)")],
    ),
]
