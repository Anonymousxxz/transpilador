"""Busca en el diccionario las frases que sirven para algo.

«cómo ordeno una lista» o «ayuda mayúsculas» no se ejecutan: se contestan con
las frases en español que hacen eso. Para encontrarlas se comparan las
palabras de la pregunta con la descripción, los ejemplos y las formas de cada
entrada del diccionario, sin fijarse en cómo acaba cada palabra («ordeno»,
«ordenar» y «ordena» son la misma).
"""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Sequence, Set, Tuple

from .normalizar import normalizar

__all__ = ["Buscador", "raiz", "raices"]

#: Palabras que no dicen de qué va la pregunta.
_VACIAS = set(
    """
    a al algo algun alguna alguno algunas algunos ante aqui asi cada como con cual cuales cuando de del
    desde donde dos e el ella ellas ello ellos en entre era es esa esas ese eso esos esta estas este esto
    estos forma formas ha hace hacer haces hacen hacia haga hago haria hay la las le les lo los manera
    maneras mas me mi mis mucho muy ni no nos o os otra otro para pero por puede pueden puedes puedo
    podria podrias que quiero quisiera se sea ser si sin sirve sobre son su sus tal tan te tener tengo
    tiene todo todos tu tus un una unas uno unos usa usar uso va voy y ya yo dice decir digo dicen
    escribe escribo consigo conseguir cosa cosas programa python
    """.split()
)

#: Terminaciones que se quitan para comparar (las más largas, primero).
_SUFIJOS = sorted(
    """
    andolo andola iendolo iendola andose iendose amente aciones acion iones ion
    amos emos imos ando iendo adas ados idas idos arlo arla erlo erla irlo irla
    aras eras iras aria eria iria ada ado ida ido alo ala elo ela ale ele ame eme
    aba ian ar er ir as es an en os is o a e s
    """.split(),
    key=len,
    reverse=True,
)

_RE_PALABRA = re.compile(r"[a-zñ0-9_]+")

#: Verbos que cambian por dentro al conjugarse: «muestra» y «mostrar» son el mismo.
_IRREGULARES = {
    "muestr": "mostr", "cuent": "cont", "vuelv": "volv", "devuelv": "devolv", "pid": "ped", "repit": "repet",
    "elig": "eleg", "elij": "eleg", "mid": "med", "pued": "pod", "quier": "quer", "tien": "ten", "dic": "dec",
    "dig": "dec", "hag": "hac", "pong": "pon", "encuentr": "encontr", "prueb": "prob", "empiez": "empez",
    "comienz": "comenz", "cierr": "cerr", "jueg": "jug", "muev": "mov", "duerm": "dorm", "sig": "segu",
    "conviert": "convert", "inviert": "invert", "sustituy": "sustitu", "construy": "constru", "recorr": "recorr",
    "sueld": "sold", "cuelg": "colg", "ordenad": "orden", "guardad": "guard",
}

#: Lo mismo dicho de otra manera (raíz que se busca → raíces que hay en el diccionario).
_SINONIMOS = {
    "ficher": ("archiv",),
    "document": ("archiv",),
    "directori": ("carpet",),
    "caden": ("text",),
    "string": ("text",),
    "fras": ("text",),
    "imprim": ("mostr",),
    "print": ("mostr",),
    "ensen": ("mostr",),
    "bucl": ("repet", "recorr"),
    "cicl": ("repet", "recorr"),
    "variabl": ("guard",),
    "elimin": ("borr",),
    "suprim": ("borr",),
    "aleatori": ("azar",),
    "random": ("azar",),
    "vector": ("list",),
    "array": ("list",),
    "arregl": ("list",),
    "pregunt": ("ped",),
    "condicion": ("cumpl",),
    "decid": ("cumpl",),
}


def raiz(palabra: str) -> str:
    """La palabra sin su terminación: «ordenar», «ordeno», «ordena» → «orden»."""
    palabra = normalizar(palabra)
    for sufijo in _SUFIJOS:
        if palabra.endswith(sufijo) and len(palabra) - len(sufijo) >= 3:
            palabra = palabra[: -len(sufijo)]
            break
    return _IRREGULARES.get(palabra, palabra)


def raices(texto: str, todas: bool = False) -> List[str]:
    """Las raíces de las palabras de ``texto`` (sin las que no dicen nada)."""
    resultado: List[str] = []
    for palabra in _RE_PALABRA.findall(normalizar(texto)):
        if not todas and (palabra in _VACIAS or len(palabra) < 2):
            continue
        r = raiz(palabra)
        if r not in resultado:
            resultado.append(r)
    return resultado


class Buscador:
    """Índice de las entradas del diccionario que salen en la ayuda."""

    def __init__(self, entradas: Iterable) -> None:
        self.entradas = [e for e in entradas if e.descripcion and e.ejemplos]
        self._indice: List[Tuple[Set[str], Set[str], Set[str], Set[str]]] = []
        for entrada in self.entradas:
            descripcion = set(raices(entrada.descripcion))
            ejemplos: Set[str] = set()
            verbos: Set[str] = set()  # la primera palabra de cada ejemplo: lo que se pide
            for frase, _ in entrada.ejemplos:
                ejemplos.update(raices(frase))
                verbos.update(raices(frase, todas=True)[:1])
            formas: Set[str] = set()
            for forma in entrada.formas:
                formas.update(raices(re.sub(r"\{[^}]*\}|<[^>]*>", " ", forma)))
            # El nombre de Python también sirve para buscar (no se enseña).
            formas.update(p for p in _RE_PALABRA.findall(entrada.python.lower()) if len(p) > 1)
            self._indice.append((descripcion, ejemplos, formas, verbos))

    def buscar(self, texto: str, cuantas: int = 6) -> List:
        """Las entradas que mejor contestan a ``texto`` (lista vacía si ninguna)."""
        claves = raices(texto)
        if not claves:
            return []
        puntuadas: List[Tuple[int, int, int]] = []
        for numero, (descripcion, ejemplos, formas, verbos) in enumerate(self._indice):
            encontradas = 0
            puntos = 0
            for clave in claves:
                variantes = {clave, *_SINONIMOS.get(clave, ())}
                if variantes & verbos:
                    puntos += 3
                if variantes & descripcion:
                    encontradas += 1
                    puntos += 4
                elif variantes & ejemplos:
                    encontradas += 1
                    puntos += 2
                elif variantes & formas:
                    encontradas += 1
                    puntos += 1
            if encontradas:
                puntuadas.append((encontradas, puntos, numero))
        if not puntuadas:
            return []
        mejor = max(p[0] for p in puntuadas)
        if len(claves) > 1 and mejor * 2 < len(claves):
            return []  # coincide menos de la mitad: no tiene que ver
        elegidas = sorted((p for p in puntuadas if p[0] == mejor), key=lambda p: (-p[1], p[2]))
        return [self.entradas[numero] for _, _, numero in elegidas[:cuantas]]

    def por_palabra(self, palabra: str) -> List:
        """Todas las entradas que hablan de ``palabra`` (para «ayuda ordenar»).

        Primero las que lo hacen (su frase empieza por esa palabra), luego las
        que lo dicen en su descripción y al final las demás.
        """
        claves = raices(palabra) or raices(palabra, todas=True)
        if not claves:
            return []
        puntuadas: List[Tuple[int, int]] = []
        for numero, (descripcion, ejemplos, formas, verbos) in enumerate(self._indice):
            if not all(c in descripcion or c in ejemplos or c in formas for c in claves):
                continue
            puntos = sum(4 * (c in verbos) + 2 * (c in descripcion) + (c in ejemplos) for c in claves)
            puntuadas.append((-puntos, numero))
        return [self.entradas[numero] for _, numero in sorted(puntuadas)]


def temas(entradas: Sequence) -> Dict[str, List]:
    """Las entradas de la ayuda agrupadas por tema, en el orden del diccionario."""
    resultado: Dict[str, List] = {}
    for entrada in entradas:
        if entrada.descripcion and entrada.ejemplos:
            resultado.setdefault(entrada.categoria, []).append(entrada)
    return resultado
