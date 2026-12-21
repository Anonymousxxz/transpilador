"""Entender lo que se dice con libertad: «quiero ver mis puertos cercanos»,
«me gustaría saber mi ip», «¿me creas la carpeta fotos?», «¿qué programas hay
abiertos?».

No hay ningún modelo detrás: son reescrituras escritas a mano que llevan la
manera libre de decirlo a la manera telegráfica que entiende el traductor
(«quiero ver mis puertos» → «muestra los puertos»). Cada reescritura se prueba
con el traductor y solo vale si se entiende entera, sin palabras desconocidas;
si ninguna vale, no se hace nada.

Lo que la persona enseña («cuando diga *buenos días*, haz *muestra la hora*»)
se guarda en su memoria, en su ordenador (ver :class:`~transpilador.conversacion.Memoria`).
"""

from __future__ import annotations

import ast
import re
from typing import Callable, Iterable, List, Optional, Tuple

from ..normalizar import normalizar, orden_de, preparar
from ..python_es import ErrorEspanol
from ..python_es.programa import Traduccion
from .describir import _sin_definir

__all__ = ["ensenanza", "interpretar", "reescrituras", "se_puede_hacer"]

#: Verbos de ver o saber: «quiero ver X», «me gustaría saber X» es «muestra X».
_VER = (
    r"ver|veo|mirar|saber|conocer|consultar|comprobar|revisar|averiguar|echar un vistazo a|echale un vistazo a"
    r"|ensename|ensenarme|ensena|ensenar|mostrarme|mostrar|muestrame|dime|decirme|listar|listame|sacar|sacame"
    r"|visualizar|visualiza|ojear|chequear|checar|enterarme de|tener"
)
_RE_VER = re.compile(r"^(?:%s)\s+(?P<resto>.+)$" % _VER)
#: «cuál es mi ip», «cuáles son los puertos», «qué hora es»: lo que se quiere ver va detrás.
_RE_CUAL_ES = re.compile(r"^(?:cual es|cuales son|que es|que son|como es|como son|que|cual|cuales|cuantos|cuantas)\s+(?P<resto>.+)$")
#: «qué programas hay abiertos», «qué puertos tengo», «qué aparatos están conectados».
_RE_QUE_HAY = re.compile(
    r"^(?:que|cuales|cuales son los|cuales son las)\s+(?P<cosa>\w+)\s+(?:tengo|hay|tienes|tiene|estan|existen|corren|funcionan"
    r"|se estan ejecutando|estan funcionando|estan abiertos|estan abiertas)\b\s*(?P<resto>.*)$"
)
#: Palabras que no cambian lo que se pide.
_RELLENO = re.compile(
    r"\b(?:ahora mismo|de una vez|un momento|si puedes|si no te importa|rapidamente|rapido|simplemente|porfa|por favor"
    r"|anda|venga|oye|ya|todos|todas)\b\s*"
)
#: Tú en presente («¿me creas la carpeta?», «¿borras eso?»): la orden es la misma.
_TU_IRREGULARES = {"haces": "haz", "pones": "pon", "dices": "di", "sales": "sal", "vas": "ve", "tienes": "ten", "vienes": "ven"}
#: Verbos que en el diccionario se dicen de otra manera.
_SINONIMOS = {
    "ensena": "muestra", "ensename": "muestra", "lista": "muestra", "listame": "muestra", "dime": "muestra",
    "sacame": "muestra", "visualiza": "muestra", "imprime": "muestra", "elimina": "borra", "suprime": "borra",
    "quita": "borra", "fabrica": "crea", "genera": "crea", "haz": "crea",
    # Solo se usan si la frase no se entiende tal cual («pon 5 en x» ya se entiende, y es otra cosa).
    "pon": "muestra", "ponme": "muestra", "saca": "muestra", "dame": "muestra", "muestrame": "muestra",
    "escribeme": "muestra", "cuentame": "muestra", "averigua": "muestra",
}

_MAX_CANDIDATAS = 40


def _trozo(original: str, normal: str, inicio: int) -> Tuple[str, str]:
    return original[inicio:].strip(), normal[inicio:].strip()


def _variantes(original: str, normal: str) -> List[Tuple[str, str]]:
    """Una vuelta de reescrituras: cada una cambia una sola cosa de la frase."""
    salen: List[Tuple[str, str]] = []
    m = _RE_VER.match(normal)
    if m:  # «ver mis puertos» → «muestra mis puertos» (y también «mis puertos», que a veces se entiende solo)
        resto_o, resto_n = _trozo(original, normal, m.start("resto"))
        salen.append(("muestra " + resto_o, "muestra " + resto_n))
        salen.append((resto_o, resto_n))
    m = _RE_QUE_HAY.match(normal)
    if m:
        cosa = original[m.start("cosa"):m.end("cosa")]
        resto_o = original[m.start("resto"):].strip()
        resto_n = normal[m.start("resto"):].strip()
        for articulo in ("los", "las"):
            salen.append((("muestra %s %s %s" % (articulo, cosa, resto_o)).strip(), ("muestra %s %s %s" % (articulo, normal[m.start("cosa"):m.end("cosa")], resto_n)).strip()))
    m = _RE_CUAL_ES.match(normal)
    if m:  # «cuál es mi ip» → «muestra mi ip»
        resto_o, resto_n = _trozo(original, normal, m.start("resto"))
        salen.append(("muestra " + resto_o, "muestra " + resto_n))
    # «mis puertos» → «los puertos», «mi carpeta» → «la carpeta»
    for patron, cambio in ((r"\bmis\b", "los"), (r"\btus\b", "los"), (r"\bsus\b", "los"), (r"\bmi\b", "el"), (r"\bmi\b", "la")):
        if re.search(patron, normal):
            nuevo_n = re.sub(patron, cambio, normal, count=1)
            m2 = re.search(patron, normal)
            assert m2 is not None
            nuevo_o = original[: m2.start()] + cambio + original[m2.end():]
            salen.append((nuevo_o, nuevo_n))
    # Palabras de relleno fuera
    if _RELLENO.search(normal):
        salen.append(_sin_relleno(original, normal))
    palabras_n = normal.split()
    if palabras_n:
        primera, resto_n = palabras_n[0], normal[len(palabras_n[0]):].strip()
        resto_o = original[len(palabras_n[0]):].strip()
        # «me creas la carpeta x», «te importaría borrar…»: sin el «me» del principio
        if primera in ("me", "te", "nos", "que") and len(palabras_n) > 1:
            salen.append((resto_o, resto_n))
        # «creas» → «crea»; «haces» → «haz»
        if primera in _TU_IRREGULARES:
            salen.append((_TU_IRREGULARES[primera] + " " + resto_o, _TU_IRREGULARES[primera] + " " + resto_n))
        elif primera.endswith(("as", "es")) and len(primera) > 4:
            salen.append((primera[:-1] + " " + resto_o, primera[:-1] + " " + resto_n))
            if primera.endswith("es"):  # «crees» (que crees la carpeta) → «crea»
                salen.append((primera[:-2] + "a " + resto_o, primera[:-2] + "a " + resto_n))
        # «querer crear», «poder borrar»...: el infinitivo es la orden
        orden = orden_de(primera) if primera.endswith(("ar", "er", "ir")) else ""
        if orden and orden != primera:
            salen.append((orden + " " + resto_o, orden + " " + resto_n))
        if primera in _SINONIMOS:
            salen.append((_SINONIMOS[primera] + " " + resto_o, _SINONIMOS[primera] + " " + resto_n))
    return [(o, n) for o, n in salen if o and n]


def _sin_relleno(original: str, normal: str) -> Tuple[str, str]:
    trozos_o: List[str] = []
    trozos_n: List[str] = []
    hasta = 0
    for m in _RELLENO.finditer(normal):
        trozos_o.append(original[hasta:m.start()])
        trozos_n.append(normal[hasta:m.start()])
        hasta = m.end()
    trozos_o.append(original[hasta:])
    trozos_n.append(normal[hasta:])
    return " ".join("".join(trozos_o).split()), " ".join("".join(trozos_n).split())


def reescrituras(texto: str) -> List[str]:
    """Maneras telegráficas de decir lo mismo que ``texto``: primero las que cambian menos."""
    limpio = preparar(texto)
    original = " ".join(limpio.original.split())
    normal = normalizar(original)
    if not original:
        return []
    vistas = {normal}
    salida: List[str] = []
    nivel = [(original, normal)]
    for _ in range(3):
        siguiente: List[Tuple[str, str]] = []
        for o, n in nivel:
            for nuevo_o, nuevo_n in _variantes(o, n):
                clave = " ".join(nuevo_n.split())
                if clave in vistas:
                    continue
                vistas.add(clave)
                salida.append(" ".join(nuevo_o.split()))
                siguiente.append((nuevo_o, nuevo_n))
                if len(salida) >= _MAX_CANDIDATAS:
                    return salida
        nivel = siguiente
    return salida


def _limpia(traduccion: Traduccion, conocidos: Iterable[str]) -> bool:
    """True si se ha entendido entera: sin palabras desconocidas ni nombres que no existen («tal» a secas)."""
    if not traduccion.codigo.strip() or traduccion.desconocidas or traduccion.pendiente:
        return False
    try:
        arbol = ast.parse(traduccion.codigo)
    except SyntaxError:
        return False
    return not (_sin_definir(arbol) - set(conocidos))


def se_puede_hacer(traduccion: Traduccion, conocidos: Iterable[str] = ()) -> bool:
    """True si la orden traducida se puede guardar para hacerla más tarde (lo que se enseña con «cuando diga…»).

    Valen las palabras que no conoce, porque se dicen tal cual («muestra hola»),
    pero no los nombres de cosas que no existen («xyzzy» a secas).
    """
    if not traduccion.codigo.strip() or traduccion.pendiente or traduccion.abiertos:
        return False
    try:
        arbol = ast.parse(traduccion.codigo)
    except SyntaxError:
        return False
    return not (_sin_definir(arbol) - set(conocidos))


def interpretar(
    texto: str, traducir: Callable[[str], Traduccion], conocidos: Iterable[str] = ()
) -> Optional[Tuple[str, Traduccion]]:
    """La reescritura de ``texto`` que se entiende entera (y su traducción), o None si ninguna.

    :param conocidos: los nombres que ya existen (las variables de la sesión).
    """
    conocidos = set(conocidos)
    if "\n" in texto.strip() or any(comilla in texto for comilla in "\"«»“”"):
        return None  # lo que va entre comillas se dice tal cual: no se reinterpreta
    mejor: Optional[Tuple[str, Traduccion]] = None
    for candidata in reescrituras(texto):
        try:
            traduccion = traducir(candidata)
        except ErrorEspanol:
            continue
        except Exception:  # noqa: BLE001 - una frase rara no puede tirar la consola
            continue
        if not _limpia(traduccion, conocidos):
            continue
        if traduccion.dudas == 0:
            return candidata, traduccion
        if mejor is None or traduccion.dudas < mejor[1].dudas:
            mejor = (candidata, traduccion)
    return mejor


# ----------------------------------------------------------------------
# Aprender de la persona: «cuando diga X, haz Y»
# ----------------------------------------------------------------------
_COMILLAS = "\"'«»“”"
_RE_CUANDO_DIGA = re.compile(
    r"^(?:cuando|si|siempre que|cada vez que)\s+(?:te\s+)?(?:diga|digo|escriba|escribo|ponga|pongo)\s+"
    r"(?P<dicho>.+?)\s*,?\s+(?:haz|hazme|ejecuta|quiero decir|me refiero a|quiero que hagas|significa|es)\s+(?P<orden>.+)$",
    re.IGNORECASE,
)
_RE_SIGNIFICA = re.compile(
    r"^(?P<dicho>[\"«“'][^\"»”']+[\"»”'])\s+(?:significa|quiere decir|es lo mismo que|equivale a)\s+(?P<orden>.+)$",
    re.IGNORECASE,
)


def ensenanza(texto: str) -> Optional[Tuple[str, str]]:
    """«cuando diga buenos días, haz muestra la hora» → («buenos días», «muestra la hora»). None si no es eso."""
    limpio = " ".join(texto.strip().split()).rstrip(".")
    for regex in (_RE_CUANDO_DIGA, _RE_SIGNIFICA):
        m = regex.match(limpio)
        if m:
            dicho = m.group("dicho").strip().strip(_COMILLAS + ",").strip()
            orden = m.group("orden").strip()
            if orden[:1] in _COMILLAS and orden[-1:] in _COMILLAS:
                orden = orden[1:-1].strip()
            if dicho and orden:
                return dicho, orden
    return None
