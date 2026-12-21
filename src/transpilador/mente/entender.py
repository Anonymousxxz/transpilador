"""Entender lo que se dice con libertad: «quiero ver mis puertos cercanos»,
«me gustaría saber mi ip», «¿me creas la carpeta fotos?», «¿qué programas hay
abiertos?».

No hay ningún modelo detrás: son reescrituras escritas a mano que llevan la
manera libre de decirlo a la manera telegráfica que entiende el traductor
(«quiero ver mis puertos» → «muestra los puertos»). Cada reescritura se prueba
con el traductor y solo vale si se entiende entera, sin palabras desconocidas;
si ninguna vale, no se hace nada.

Cada frase se entiende sola: no se aprende nada ni se guarda nada de lo dicho.
"""

from __future__ import annotations

import ast
import re
from typing import Callable, Iterable, List, Optional, Tuple

from ..normalizar import normalizar, orden_de, preparar
from ..python_es import ErrorEspanol
from ..python_es.programa import Traduccion
from .describir import _sin_definir

__all__ = ["interpretar", "reescrituras"]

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
#: «quiero que me digas la fecha», «necesito que crees la carpeta»: lo que se pide va detrás.
_RE_QUIERO_QUE = re.compile(
    r"^(?:quiero|necesito|me gustaria|quisiera|deseo|me encantaria|me haria falta|seria genial)\s+que\s+(?:me\s+|nos\s+|te\s+)?(?P<resto>.+)$"
)
#: «quiero saber qué hay en notas.txt», «puedes crear la carpeta», «me podrías decir la hora».
_RE_QUIERO = re.compile(
    r"^(?:quiero|necesito|me gustaria|quisiera|deseo|puedes|podrias|me puedes|me podrias|nos puedes|sabes|serias capaz de"
    r"|te importaria|tienes que|hay que|debes|voy a|vamos a)\s+(?P<resto>.+)$"
)
#: «necesito una carpeta llamada trabajo», «quiero un archivo notas.txt»: es crearlo.
_RE_QUIERO_UN = re.compile(r"^(?:quiero|necesito|me hace falta|me gustaria tener|quisiera|dame|hazme)\s+(?P<resto>(?:un|una|unos|unas)\s+.+)$")
#: «una carpeta que se llame trabajo» → «una carpeta llamada trabajo»; «…notas.txt, que se llame apuntes.txt» → «por».
_RE_QUE_SE_LLAME = re.compile(r"(?P<coma>,\s*)?\bque se (?:llame|llamen|nombre)\b")
#: «muestra puertos abiertos»: sin artículo («muestra los puertos abiertos» sí está en el diccionario).
_RE_MUESTRA_SIN_ARTICULO = re.compile(
    r"^muestra\s+(?!(?:el|la|los|las|lo|un|una|unos|unas|mi|mis|tu|tus|su|sus|este|esta|estos|estas|ese|esa|esos|esas"
    r"|todo|toda|todos|todas|que|cual|cuales|cuanto|cuanta|cuantos|cuantas|como|donde|cuando|quien|si|no|de|del|al|a|en|con"
    r"|por|para|y|o)\b)(?P<resto>[a-zñ]{3,}(?:\s+[a-zñ]+){0,4})$"
)
#: «una carpeta llamada trabajo» (el «quiero» ya se ha quitado): sin verbo y con «un/una», es crearlo.
_RE_UN_SIN_VERBO = re.compile(r"^(?:un|una|unos|unas)\s+\w+")
#: Palabras que no cambian lo que se pide.
_RELLENO = re.compile(
    r"\b(?:ahora mismo|de una vez|un momento|si puedes|si no te importa|rapidamente|rapido|simplemente|porfa|por favor"
    r"|anda|venga|oye|ya|todos|todas)\b\s*"
)
#: Tú en presente («¿me creas la carpeta?», «¿borras eso?»): la orden es la misma.
_TU_IRREGULARES = {
    "haces": "haz", "pones": "pon", "dices": "di", "sales": "sal", "vas": "ve", "tienes": "ten", "vienes": "ven",
    # «que me digas», «que hagas»: lo mismo pedido con «que»
    "digas": "di", "hagas": "haz", "pongas": "pon", "salgas": "sal", "vayas": "ve", "tengas": "ten", "vengas": "ven",
    "des": "da", "veas": "mira", "sepas": "dime",
}
#: Verbos que en el diccionario se dicen de otra manera.
_SINONIMOS = {
    "ensena": "muestra", "ensename": "muestra", "lista": "muestra", "listame": "muestra", "dime": "muestra",
    "sacame": "muestra", "visualiza": "muestra", "imprime": "muestra", "elimina": "borra", "suprime": "borra",
    "quita": "borra", "fabrica": "crea", "genera": "crea", "haz": "crea",
    # Solo se usan si la frase no se entiende tal cual («pon 5 en x» ya se entiende, y es otra cosa).
    "pon": "muestra", "ponme": "muestra", "saca": "muestra", "dame": "muestra", "muestrame": "muestra",
    "escribeme": "muestra", "cuentame": "muestra", "averigua": "muestra", "di": "muestra",
}

_MAX_CANDIDATAS = 40


def _trozo(original: str, normal: str, inicio: int) -> Tuple[str, str]:
    return original[inicio:].strip(), normal[inicio:].strip()


def _variantes(original: str, normal: str) -> List[Tuple[str, str]]:
    """Una vuelta de reescrituras: cada una cambia una sola cosa de la frase."""
    salen: List[Tuple[str, str]] = []
    for patron in (_RE_QUIERO_QUE, _RE_QUIERO):
        m = patron.match(normal)
        if m:  # «quiero que me digas la hora» → «digas la hora»; «puedes crear la carpeta» → «crear la carpeta»
            salen.append(_trozo(original, normal, m.start("resto")))
    m = _RE_QUIERO_UN.match(normal)
    if m:  # «necesito una carpeta llamada trabajo» → «crea una carpeta llamada trabajo»
        resto_o, resto_n = _trozo(original, normal, m.start("resto"))
        salen.append(("crea " + resto_o, "crea " + resto_n))
    m = _RE_MUESTRA_SIN_ARTICULO.match(normal)
    if m:  # «muestra puertos abiertos» → «muestra los puertos abiertos»
        resto_o, resto_n = _trozo(original, normal, m.start("resto"))
        for articulo in ("los", "las", "el", "la", "mi", "mis"):
            salen.append(("muestra %s %s" % (articulo, resto_o), "muestra %s %s" % (articulo, resto_n)))
    m = _RE_QUE_SE_LLAME.search(normal)
    if m:  # «una carpeta que se llame trabajo» → «llamada trabajo»; «notas.txt, que se llame apuntes.txt» → «por»
        cambio = " por " if m.group("coma") else " llamada "
        salen.append((original[: m.start()].rstrip() + cambio + original[m.end():].lstrip(),
                      normal[: m.start()].rstrip() + cambio + normal[m.end():].lstrip()))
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
            if primera.endswith("es"):  # «crees» (que crees la carpeta) → «crea»; «busques» → «busca»
                raiz = primera[:-2]
                raiz = raiz[:-2] + "c" if raiz.endswith("qu") else raiz[:-1] if raiz.endswith("gu") else raiz
                salen.append((raiz + "a " + resto_o, raiz + "a " + resto_n))
            else:  # «abras» (que abras la carpeta) → «abre»
                salen.append((primera[:-2] + "e " + resto_o, primera[:-2] + "e " + resto_n))
        # «pásame», «búscame», «enséñame»: la orden sin el «me»
        if primera.endswith("me") and len(primera) > 4 and primera not in ("dime",):
            salen.append((primera[:-2] + " " + resto_o, primera[:-2] + " " + resto_n))
        # «cámbiale el nombre a…», «dale la vuelta a…»: el «le» es lo que viene detrás
        if primera.endswith(("le", "les")) and len(primera) > 4 and re.search(r"\b(?:a|al)\b", resto_n):
            raiz = primera[:-3] if primera.endswith("les") else primera[:-2]
            salen.append((raiz + " " + resto_o, raiz + " " + resto_n))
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
    if _RE_UN_SIN_VERBO.match(normal):
        # «(quiero) una carpeta llamada trabajo», «(necesito) un archivo notas.txt»: es crearlo
        salida.append("crea " + original)
        vistas.add("crea " + normal)
        nivel.append(("crea " + original, "crea " + normal))
    elif not normal.startswith(("muestra ", "crea ", "borra ")) and len(normal.split()) <= 6:
        # «puertos abiertos», «dirección ip», «la batería»: sin verbo, es que se quiere ver
        salida.append("muestra " + original)
        vistas.add("muestra " + normal)
        nivel.append(("muestra " + original, "muestra " + normal))
    for _ in range(4):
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


def _solo_guarda(traduccion: Traduccion) -> bool:
    """True si lo único que hace es guardar algo en una variable (sin enseñar nada)."""
    try:
        arbol = ast.parse(traduccion.codigo)
    except SyntaxError:
        return False
    cuerpo = [n for n in arbol.body if not isinstance(n, (ast.Import, ast.ImportFrom))]
    return bool(cuerpo) and all(isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)) for n in cuerpo)


def interpretar(
    texto: str, traducir: Callable[[str], Traduccion], conocidos: Iterable[str] = (), tal_cual: bool = False
) -> Optional[Tuple[str, Traduccion]]:
    """La reescritura de ``texto`` que se entiende entera (y su traducción), o None si ninguna.

    :param conocidos: los nombres que ya existen (las variables de la sesión).
    :param tal_cual: probar también ``texto`` tal cual, antes que sus reescrituras
        (para una frase ya corregida, que quizá se entiende sin cambiar nada más).
    """
    conocidos = set(conocidos)
    if "\n" in texto.strip() or any(comilla in texto for comilla in "\"«»“”"):
        return None  # lo que va entre comillas se dice tal cual: no se reinterpreta
    pregunta = "?" in texto or bool(re.match(r"^(?:que|cual|cuales|cuanto|cuanta|cuantos|cuantas|como|donde|cuando|quien)\b",
                                             normalizar(texto.strip("¿¡ "))))
    mejor: Optional[Tuple[str, Traduccion]] = None
    candidatas = reescrituras(texto)
    if tal_cual:
        candidatas.insert(0, " ".join(texto.split()))
    for candidata in candidatas:
        try:
            traduccion = traducir(candidata)
        except ErrorEspanol:
            continue
        except Exception:  # noqa: BLE001 - una frase rara no puede tirar la consola
            continue
        if not _limpia(traduccion, conocidos):
            continue
        if pregunta and _solo_guarda(traduccion):
            continue  # «qué día será dentro de 10 días» no es guardar algo en «día»
        if traduccion.dudas == 0:
            return candidata, traduccion
        if mejor is None or traduccion.dudas < mejor[1].dudas:
            mejor = (candidata, traduccion)
    return mejor
