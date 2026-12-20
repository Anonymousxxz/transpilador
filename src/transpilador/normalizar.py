"""Limpieza y normalización de frases en español.

La normalización conserva la longitud del texto (cambia un carácter por otro),
así una posición encontrada en el texto normalizado sirve para recortar el
texto original. Gracias a eso los nombres de archivo conservan sus mayúsculas
y tildes aunque la comparación de palabras las ignore.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import List

__all__ = ["Texto", "en_infinitivo", "infinitivos", "normalizar", "normalizar_caracter", "orden_de", "preparar"]

# Comillas "tipográficas" (las que ponen algunos teclados y editores) y
# espacios raros se convierten en sus equivalentes simples.
_REEMPLAZOS = str.maketrans(
    {
        "\u201c": '"',  # “
        "\u201d": '"',  # ”
        "\u201e": '"',  # „
        "\u00ab": '"',  # «
        "\u00bb": '"',  # »
        "\u2018": "'",  # ‘
        "\u2019": "'",  # ’
        "\u201a": "'",  # ‚
        "\t": " ",
        "\r": " ",
        "\n": " ",
        "\u00a0": " ",  # espacio duro
    }
)

# Palabras de cortesía o de petición que no cambian lo que se quiere hacer.
_CORTESIA_INICIO = [
    "por favor",
    "porfavor",
    "porfa",
    "oye",
    "hey",
    "hola",
    "buenas",
    "venga",
    "vale",
    "ok",
    "okay",
    "bueno",
    "quiero",
    "quisiera",
    "necesito",
    "me gustaria",
    "puedes",
    "podrias",
    "me puedes",
    "me podrias",
    "haz el favor de",
    "hazme el favor de",
    "intenta",
    # Lo que se dice al contar lo que se va a hacer: «tengo que crear...».
    "tengo que",
    "tenemos que",
    "hay que",
    "quiero saber",
    "quisiera saber",
    "necesito saber",
    "me gustaria saber",
    "dejame",
    "ahora",
    "primero",
    "y ahora",
    "y luego",
    "y despues",
    "luego",
    "despues",
    "entonces",
]
_CORTESIA_FINAL = ["por favor", "porfavor", "porfa", "gracias", "please", "plis"]


def _alternativas(palabras):
    return "|".join(sorted((re.escape(p) for p in palabras), key=len, reverse=True))


_RE_INICIO = re.compile(r"(?:[\s,¿¡]+|(?:%s)(?=[\s,]|$))+" % _alternativas(_CORTESIA_INICIO))
_RE_FINAL_CORTESIA = re.compile(r"(?:^|[\s,])(?:%s)$" % _alternativas(_CORTESIA_FINAL))
_RE_FINAL_SIGNOS = re.compile(r"[\s,?!¿¡]+$")


# ---------------------------------------------------------------------------
# Primera persona: «entro en fotos», «creo la carpeta web», «lo borro»
# ---------------------------------------------------------------------------

#: Verbos que en primera persona no siguen la regla general.
_YO_IRREGULARES = {
    "voy": "ir", "vamos": "ir", "doy": "dar", "damos": "dar", "vuelvo": "volver", "devuelvo": "devolver", "muevo": "mover",
    "cuento": "contar", "pruebo": "probar", "encuentro": "encontrar", "cierro": "cerrar",
    "empiezo": "empezar", "enciendo": "encender", "pido": "pedir", "sigo": "seguir",
    "repito": "repetir", "mido": "medir", "elijo": "elegir", "escojo": "escoger", "recojo": "recoger",
    "pongo": "poner", "hago": "hacer", "digo": "decir", "salgo": "salir", "traigo": "traer",
    "tengo": "tener", "veo": "ver", "leo": "leer", "suelto": "soltar", "incluyo": "incluir",
    "sustituyo": "sustituir", "destruyo": "destruir", "construyo": "construir", "conozco": "conocer",
    "uso": "usar",
}

#: Palabras acabadas en -o que no son verbos (y una que se confundiría: «listo»).
_NO_SON_VERBOS = {
    "listo", "todo", "nuevo", "solo", "como", "cuanto", "otro", "mismo", "luego", "dentro", "algo",
    "nada", "cero", "uno", "tanto", "poco", "mucho", "claro", "seguro", "perfecto", "hecho",
}


def infinitivos(palabra: str) -> List[str]:
    """Lo que puede querer decir un verbo en primera persona, ya normalizado.

    Devuelve infinitivos y órdenes (las dos formas que usan las frases):
    ``"entro"`` → ``["entrar", "entrer", "entrir", "entra", "entre"]``;
    ``"vuelvo"`` → ``["volver", "vuelve", "vuelva"]``; ``"creamos"`` →
    ``["crear", "crea"]``. Lista vacía si no lo parece.
    """
    if palabra in _NO_SON_VERBOS or len(palabra) < 3 or not palabra.isalpha():
        return []
    if palabra in _YO_IRREGULARES:
        infinitivo = _YO_IRREGULARES[palabra]
        if palabra.endswith("o") and len(palabra) > 3:
            raiz = palabra[:-1]
            return [infinitivo, raiz + "e", raiz + "a"]
        return [infinitivo]
    for final, terminaciones in (("amos", ("ar", "a")), ("emos", ("er", "e")), ("imos", ("ir", "e"))):
        if palabra.endswith(final) and len(palabra) > len(final) + 1:
            raiz = palabra[: -len(final)]
            return [raiz + t for t in terminaciones]
    if palabra.endswith("o") and len(palabra) >= 4:
        raiz = palabra[:-1]
        return [raiz + "ar", raiz + "er", raiz + "ir", raiz + "a", raiz + "e"]
    return []


#: Órdenes que no salen de quitar la «r» al infinitivo.
_ORDENES_IRREGULARES = {
    "mostrar": "muestra", "volver": "vuelve", "devolver": "devuelve", "mover": "mueve", "contar": "cuenta",
    "probar": "prueba", "encontrar": "encuentra", "cerrar": "cierra", "empezar": "empieza", "comenzar": "comienza",
    "pedir": "pide", "repetir": "repite", "medir": "mide", "elegir": "elige", "seguir": "sigue",
    "poner": "pon", "hacer": "haz", "decir": "di", "salir": "sal", "ir": "ve", "tener": "ten", "venir": "ven",
    "soltar": "suelta", "recordar": "recuerda", "sustituir": "sustituye", "incluir": "incluye",
    "construir": "construye", "destruir": "destruye", "encender": "enciende", "invertir": "invierte",
    "convertir": "convierte", "dormir": "duerme", "jugar": "juega", "comprobar": "comprueba",
    "recorrer": "recorre", "calentar": "calienta", "pensar": "piensa", "sonar": "suena", "colgar": "cuelga",
}


def orden_de(infinitivo: str) -> str:
    """La orden que corresponde a un infinitivo ya normalizado: ``"borrar"`` → ``"borra"``.

    Cadena vacía si la palabra no parece un infinitivo.
    """
    if infinitivo in _ORDENES_IRREGULARES:
        return _ORDENES_IRREGULARES[infinitivo]
    if len(infinitivo) < 4 or not infinitivo.isalpha():
        return ""
    if infinitivo.endswith("ar"):
        return infinitivo[:-2] + "a"
    if infinitivo.endswith(("er", "ir")):
        return infinitivo[:-2] + "e"
    return ""


def en_infinitivo(frase: str) -> List[str]:
    """La frase con su primer verbo en la forma de las órdenes.

    «entro en fotos» → «entrar en fotos», «entra en fotos»...; «voy a crear
    la carpeta web» → «crear la carpeta web». Sirve cuando alguien cuenta lo
    que hace en primera persona. Lista vacía si no hay nada que probar.
    """
    palabras = frase.split()
    if not palabras:
        return []
    claves = [normalizar(p) for p in palabras]
    if len(claves) > 2 and claves[0] in ("voy", "vamos") and claves[1] in ("a", "al"):
        return [" ".join(palabras[2:])]  # «voy a crear...»
    return [" ".join([forma] + palabras[1:]) for forma in infinitivos(claves[0])]


def normalizar_caracter(c: str) -> str:
    """Devuelve ``c`` en minúsculas y sin tilde, siempre como UN carácter."""
    descompuesto = unicodedata.normalize("NFD", c)
    base = "".join(x for x in descompuesto if not unicodedata.combining(x)) or c
    base = base.lower()
    return base[0] if base else c


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, conservando la longitud: ``"Música"`` → ``"musica"``."""
    return "".join(normalizar_caracter(c) for c in texto)


@dataclass(frozen=True)
class Texto:
    """Una frase preparada: el texto original recortado y su versión normalizada.

    Ambos tienen siempre la misma longitud.
    """

    original: str
    normalizado: str

    def __bool__(self) -> bool:
        return bool(self.original)


def preparar(texto: str) -> Texto:
    """Quita signos y fórmulas de cortesía del principio y del final.

    >>> preparar("¿Puedes ver los archivos, por favor?").original
    'ver los archivos'
    """
    original = texto.translate(_REEMPLAZOS)
    normalizado = normalizar(original)
    inicio, fin = 0, len(original)
    while inicio < fin:
        trozo = normalizado[inicio:fin]
        m = _RE_INICIO.match(trozo)
        if m and m.end() > 0:
            inicio += m.end()
            continue
        m = _RE_FINAL_SIGNOS.search(trozo)
        if m:
            fin = inicio + m.start()
            continue
        m = _RE_FINAL_CORTESIA.search(trozo)
        if m:
            fin = inicio + m.start()
            continue
        # Un punto final de frase ("entrar en fotos.") pero no ".." ni "/."
        if len(trozo) >= 2 and trozo.endswith(".") and trozo[-2].isalnum():
            fin -= 1
            continue
        break
    return Texto(original[inicio:fin], normalizado[inicio:fin])
