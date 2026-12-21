"""Leer un pedido: la frase normalizada (sin perder el texto original) y lo que se puede sacar de ella.

:class:`Frase` guarda el texto tal como se escribió y, al lado, una copia del
mismo largo en minúsculas, sin tildes ni signos. Así lo que se encuentra con
una regla en la copia se recorta del original (con sus mayúsculas y tildes).
Lo que no se debe tocar (lo que va entre comillas, las webs, las rutas, los
nombres de archivo, las horas) se guarda aparte y en la copia queda marcado.

Todo son reglas escritas a mano: no hay ningún modelo detrás.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from ..normalizar import normalizar_caracter

__all__ = ["Frase", "Protegido", "numero", "patron"]

#: Las marcas que sustituyen en la copia a lo protegido (un carácter por cada carácter).
_MARCA = "\ue000"
_TIPOS = {"comillas": "\ue001", "url": "\ue002", "ruta": "\ue003", "archivo": "\ue004", "hora": "\ue005",
          "numero": "\ue006", "email": "\ue007", "ip": "\ue008", "extension": "\ue009"}
#: Una cosa protegida cualquiera, en una regla.
P = "[\ue001-\ue009]\ue000*"

_EXTENSIONES = (
    "txt|csv|tsv|log|json|py|pdf|zip|rar|7z|md|html|htm|xml|doc|docx|xls|xlsx|odt|ods|odp|ppt|pptx|jpg|jpeg|png|gif"
    "|bmp|webp|svg|mp3|mp4|wav|ogg|flac|mkv|avi|mov|tar|gz|tgz|bz2|xz|ini|cfg|conf|yml|yaml|sql|db|sqlite|sh|bat"
    "|es|epub|iso|exe|msi|deb|apk|dmg|heic"
)
_DOMINIOS = (
    "com|es|org|net|io|dev|app|info|eu|co|me|tv|edu|gov|cat|gal|eus|mx|ar|cl|pe|uk|de|fr|it|pt|us|ai|xyz|site"
    "|online|tech|blog|shop|store|news|cloud|page|biz"
)
_PROTEGER: Sequence[Tuple[str, "re.Pattern[str]"]] = (
    ("comillas", re.compile(r'"([^"\n]+)"|«([^»\n]+)»|“([^”\n]+)”|‘([^’\n]+)’|(?<!\w)\'([^\'\n]+)\'(?!\w)')),
    ("url", re.compile(r"\bhttps?://[^\s,;«»\"']+|\bwww\.[^\s,;«»\"']+|\blocalhost(?::\d+)?(?:/[^\s,;]*)?", re.I)),
    ("email", re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")),
    ("ip", re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?(?![\w.])")),
    ("url", re.compile(r"(?<![\w@./\\-])(?:[a-z0-9\-]+\.)+(?:%s)(?::\d+)?(?:/[^\s,;«»\"']*)?(?![\w.])" % _DOMINIOS, re.I)),
    ("ruta", re.compile(r"(?<!\S)(?:~[/\\]?|/|[A-Za-z]:\\|\.{1,2}[/\\])[^\s,;«»\"']*")),
    ("ruta", re.compile(r"(?<![\w/\\])[\w.\-~]+(?:[/\\][\w.\-]+)+[/\\]?")),
    ("archivo", re.compile(r"(?<![\w/\\.])[\w\-]+(?:\.[\w\-]+)*\.(?:%s)(?![\w.])" % _EXTENSIONES, re.I)),
    ("extension", re.compile(r"(?<![\w.])\*?\.(?:%s)(?![\w.])" % _EXTENSIONES, re.I)),
    ("hora", re.compile(r"(?<![\d:])\d{1,2}:\d{2}(?![\d:])")),
    ("numero", re.compile(r"(?<![\d,.])\d+,\d+(?![\d,])")),
)


@dataclass
class Protegido:
    inicio: int
    fin: int
    tipo: str
    valor: str


def _normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, del mismo largo; los signos son espacios (menos . / - % que van dentro de las palabras)."""
    salida = []
    for i, c in enumerate(texto):
        n = normalizar_caracter(c)
        if n in "¿?¡!,;:()[]{}\"«»“”‘’" or n == "\n" or n == "\t":
            n = " "
        elif n == "." and (i + 1 == len(texto) or not texto[i + 1].isalnum()):
            n = " "  # el punto del final de una frase
        salida.append(n if len(n) == 1 else " ")
    return "".join(salida)


def patron(texto: str) -> "re.Pattern[str]":
    """Una regla escrita con espacios simples: cada espacio vale por uno o más."""
    return re.compile(texto.replace(" ", r"\s+"))


class Frase:
    """Un trozo de pedido: el original, su copia normalizada y lo protegido."""

    def __init__(self, original: str, n: Optional[str] = None, protegidos: Optional[List[Protegido]] = None,
                 nombres_de_carpeta: Optional[set] = None) -> None:
        self.original = original
        if n is None:
            n, protegidos = self._proteger(original)
        self.n = n
        self.protegidos = protegidos or []
        #: Nombres que en este pedido son carpetas aunque no se diga «carpeta» delante («copias»).
        self.nombres_de_carpeta = set(nombres_de_carpeta or ())

    @staticmethod
    def _proteger(original: str) -> Tuple[str, List[Protegido]]:
        ocupado = [False] * len(original)
        encontrados: List[Protegido] = []
        for tipo, regla in _PROTEGER:
            for m in regla.finditer(original):
                inicio, fin = m.span()
                valor = m.group(0)
                if tipo in ("url", "ruta"):
                    while valor and valor[-1] in ".)!?":
                        valor = valor[:-1]
                        fin -= 1
                if fin <= inicio or any(ocupado[inicio:fin]):
                    continue
                if tipo == "comillas":
                    valor = next(g for g in m.groups() if g is not None)
                for i in range(inicio, fin):
                    ocupado[i] = True
                encontrados.append(Protegido(inicio, fin, tipo, valor))
        encontrados.sort(key=lambda p: p.inicio)
        n = list(_normalizar(original))
        for p in encontrados:
            n[p.inicio] = _TIPOS[p.tipo]
            for i in range(p.inicio + 1, p.fin):
                n[i] = _MARCA
        return "".join(n), encontrados

    # ------------------------------------------------------------------
    def __repr__(self) -> str:
        return "Frase(%r)" % self.original

    @property
    def llano(self) -> str:
        """La copia normalizada con un solo espacio entre palabras (para enseñarla o comparar)."""
        return " ".join(self.n.split())

    def trozo(self, inicio: int, fin: int) -> "Frase":
        """Un trozo de la frase (por posiciones), con lo protegido que cae dentro."""
        dentro = [Protegido(p.inicio - inicio, p.fin - inicio, p.tipo, p.valor) for p in self.protegidos
                  if p.inicio >= inicio and p.fin <= fin]
        return Frase(self.original[inicio:fin], self.n[inicio:fin], dentro, self.nombres_de_carpeta)

    def sin(self, inicio: int, fin: int) -> "Frase":
        """La misma frase con ese trozo borrado (se queda en blanco: las posiciones no cambian)."""
        blanco = " " * (fin - inicio)
        quedan = [p for p in self.protegidos if p.fin <= inicio or p.inicio >= fin]
        return Frase(self.original[:inicio] + blanco + self.original[fin:], self.n[:inicio] + blanco + self.n[fin:], quedan,
                     self.nombres_de_carpeta)

    def protegido_en(self, posicion: int) -> Optional[Protegido]:
        for p in self.protegidos:
            if p.inicio <= posicion < p.fin:
                return p
        return None

    def texto(self, inicio: int, fin: int) -> str:
        """El texto original de ese trozo (lo protegido, con su valor: lo de dentro de las comillas)."""
        partes = []
        i = inicio
        for p in self.protegidos:
            if p.fin <= inicio or p.inicio >= fin:
                continue
            partes.append(self.original[i:p.inicio])
            partes.append(p.valor)
            i = p.fin
        partes.append(self.original[i:fin])
        return " ".join("".join(partes).split())

    def valor(self, m: "re.Match[str]", grupo="x") -> str:
        inicio, fin = m.span(grupo)
        return self.texto(inicio, fin)

    def buscar(self, regla, desde: int = 0) -> "Optional[re.Match[str]]":
        if isinstance(regla, str):
            regla = patron(regla)
        return regla.search(self.n, desde)

    def todos(self, regla) -> "List[re.Match[str]]":
        if isinstance(regla, str):
            regla = patron(regla)
        return list(regla.finditer(self.n))

    def de_tipo(self, *tipos: str) -> List[Protegido]:
        return [p for p in self.protegidos if p.tipo in tipos]

    def vacia(self) -> bool:
        return not re.search(r"[a-z0-9\ue001-\ue009]", self.n)


# ----------------------------------------------------------------------
# Números escritos con letras
# ----------------------------------------------------------------------
_UNIDADES = {
    "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
    "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16,
    "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21, "veintiuno": 21,
    "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26,
    "veintisiete": 27, "veintiocho": 28, "veintinueve": 29, "treinta": 30, "cuarenta": 40, "cincuenta": 50,
    "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100, "doscientos": 200,
    "trescientos": 300, "quinientos": 500, "mil": 1000, "medio": 0.5, "media": 0.5,
}
#: Un número, en cifras o con letras («5», «1.5», «cinco», «treinta y cinco»).
NUMERO = (r"(?:\d+(?:[.,]\d+)?|\ue006\ue000*|(?:%s)(?: y (?:%s))?)"
          % ("|".join(sorted(_UNIDADES, key=len, reverse=True)), "un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve"))


#: Una unidad de tiempo («minutos», «h», «días»...).
UNIDAD_DE_TIEMPO = r"(?:segundos?|segs?|minutos?|mins?|horas?|dias?|semanas?|mes|meses|anos?)"
_SEGUNDOS_POR = {"seg": 1, "min": 60, "hor": 3600, "dia": 86400, "sem": 604800, "mes": 2592000, "ano": 31536000}


def segundos(n: Optional[str], unidad: str, media: bool = False) -> int:
    """(«5», «minutos») → 300; («una», «hora», media=True) → 5400."""
    valor = numero(n) if n else 1.0
    if valor is None:
        valor = 1.0
    if media:
        valor += 0.5
    return int(valor * _SEGUNDOS_POR[unidad[:3]])


def numero(texto: str) -> Optional[float]:
    """«5» → 5; «1,5» → 1.5; «treinta y cinco» → 35; None si no es un número."""
    t = " ".join(texto.lower().split())
    if not t:
        return None
    try:
        return float(t.replace(",", "."))
    except ValueError:
        pass
    total = 0.0
    for parte in t.split(" y "):
        parte = parte.strip()
        if parte not in _UNIDADES:
            return None
        total += _UNIDADES[parte]
    return total


def entero(texto: str) -> Optional[int]:
    valor = numero(texto)
    return int(valor) if valor is not None else None


# ----------------------------------------------------------------------
# Lo que se puede sacar de una frase
# ----------------------------------------------------------------------
#: Las carpetas que todo el mundo tiene, por como se dicen.
CARPETAS_CONOCIDAS = {
    "descargas": "descargas", "downloads": "descargas", "documentos": "documentos", "documents": "documentos",
    "escritorio": "escritorio", "desktop": "escritorio", "imagenes": "imagenes", "fotos": "imagenes",
    "pictures": "imagenes", "musica": "musica", "music": "musica", "videos": "videos", "temporales": "temporales",
    "temporal": "temporales", "carpeta temporal": "temporales", "archivos temporales": "temporales",
    "carpeta personal": "personal", "personal": "personal", "casa": "personal", "aqui": "aqui",
    "esta carpeta": "aqui", "la carpeta actual": "aqui", "carpeta actual": "aqui",
}
_CONOCIDA = r"(?:%s)" % "|".join(sorted((k.replace(" ", r"\s+") for k in CARPETAS_CONOCIDAS), key=len, reverse=True))
_REGLA_CARPETA = re.compile(
    r"(?:^|\s)(?:(?P<prep>de|del|desde|en|a|al|hacia|para|dentro\s+de|que\s+hay\s+en|que\s+haya\s+en|que\s+esten\s+en"
    r"|que\s+este\s+en|que\s+lleguen\s+a|que\s+llegue\s+a|que\s+entren\s+en)\s+)?"
    r"(?:(?P<antes>(?:(?:la|una|mi|tu|su|nueva|otra|esa|esta)\s+)?(?:carpeta|directorio|subcarpeta)"
    r"(?:\s+(?:de|llamada|llamado|que\s+se\s+llama))?\s+)(?P<x1>%s|[\w\-]+)"
    r"|(?:(?:el|la|los|las|mi|mis|tu|tus)\s+)?(?P<x2>%s|%s))(?![\w\ue000])" % (P, P, _CONOCIDA)
)
_NO_SON_CARPETAS = {"de", "del", "que", "con", "por", "para", "los", "las", "el", "la", "un", "una", "y", "o", "a", "en",
                    "nueva", "nuevo", "donde", "cada", "segun", "vacia", "vacias", "llena"}


@dataclass
class Carpeta:
    valor: str
    inicio: int
    fin: int
    preposicion: str
    articulo: str = ""


#: Carpetas que también son clases de archivo («las fotos», «los documentos»).
_TAMBIEN_TIPOS = {"imagenes", "documentos", "musica", "videos"}


def carpetas(frase: Frase) -> List[Carpeta]:
    """Las carpetas que se nombran, con la preposición que llevan delante («de descargas», «a documentos»)."""
    encontradas: List[Carpeta] = []
    for m in _REGLA_CARPETA.finditer(frase.n):
        grupo = "x1" if m.group("x1") else "x2"
        x = " ".join(m.group(grupo).split())
        prot = frase.protegido_en(m.start(grupo))
        if prot is not None and not (prot.tipo == "ruta" or prot.tipo == "comillas" and grupo == "x1"):
            continue  # una web, una hora o un texto entre comillas suelto no son carpetas
        if prot is None and x in _NO_SON_CARPETAS:
            continue
        valor = frase.valor(m, grupo)
        if prot is None and grupo == "x2":
            valor = CARPETAS_CONOCIDAS.get(x, valor)
        elif prot is None and x in CARPETAS_CONOCIDAS:
            valor = CARPETAS_CONOCIDAS[x]
        inicio = m.start("antes") if grupo == "x1" else m.start(grupo)
        articulo = re.search(r"\b(los|las|el|la|mi|mis|tu|tus)\s+$", frase.n[max(0, m.start(grupo) - 6):m.start(grupo)])
        encontradas.append(Carpeta(valor, m.start("prep") if m.group("prep") else inicio, m.end(grupo),
                                   " ".join((m.group("prep") or "").split()),
                                   articulo.group(1) if articulo and grupo == "x2" else ""))
    for nombre in sorted(frase.nombres_de_carpeta, key=len, reverse=True):
        regla = r"(?:^|\s)(?P<prep>de|del|desde|en|a|al|hacia|para|dentro\s+de)\s+(?P<x>%s)(?![\w\ue000])" % re.escape(nombre).replace(r"\ ", r"\s+")
        for m in re.finditer(regla, frase.n):
            if not any(c.inicio <= m.start("x") < c.fin for c in encontradas):
                encontradas.append(Carpeta(frase.valor(m, "x"), m.start("prep"), m.end("x"), " ".join(m.group("prep").split())))
    encontradas.sort(key=lambda c: c.inicio)
    # «las fotos de descargas»: «las fotos» es la clase de archivo y la carpeta es «descargas»
    if len(encontradas) > 1:
        encontradas = [c for c in encontradas
                       if not (c.preposicion == "" and c.articulo in ("los", "las") and c.valor in _TAMBIEN_TIPOS)]
    return encontradas


_ORIGEN = ("de", "del", "desde", "dentro de", "que hay en", "que haya en", "que esten en", "que este en",
           "que lleguen a", "que llegue a", "que entren en")
_DESTINO = ("a", "al", "hacia", "para")


def origen_y_destino(frase: Frase, con_destino: bool = True) -> Tuple[Optional[Carpeta], Optional[Carpeta]]:
    """(carpeta de donde, carpeta a donde) de una frase como «mueve los pdf de descargas a documentos»."""
    lista = carpetas(frase)
    origen = next((c for c in lista if c.preposicion in _ORIGEN), None)
    destino = next((c for c in lista if c.preposicion in _DESTINO), None) if con_destino else None
    for c in lista:
        if c is origen or c is destino or c.preposicion in _ORIGEN or c.preposicion in _DESTINO:
            continue
        if con_destino and destino is None and c.preposicion == "en":
            destino = c
        elif origen is None:
            origen = c
        elif con_destino and destino is None:
            destino = c
    if not con_destino and origen is None:
        origen = next((c for c in lista if c.preposicion in _DESTINO), None)  # «borra lo que hay a...»: mejor eso que nada
    return origen, destino


def comillas(frase: Frase) -> List[str]:
    return [p.valor for p in frase.de_tipo("comillas")]


def urls(frase: Frase) -> List[str]:
    salida = []
    for p in frase.de_tipo("url"):
        valor = p.valor
        salida.append(valor if "://" in valor else ("http://" + valor if valor.startswith("localhost") else "https://" + valor))
    return salida


def hosts(frase: Frase) -> List[str]:
    """Los ordenadores que se nombran: IP, web («google.com»), «localhost»."""
    salida = [p.valor.split(":")[0] for p in frase.de_tipo("ip")]
    for p in frase.de_tipo("url"):
        valor = re.sub(r"^https?://", "", p.valor).split("/")[0].split(":")[0]
        salida.append(valor)
    m = frase.buscar(r"\b(?:mi (?:ordenador|equipo|pc|maquina)|este (?:ordenador|equipo)|localhost)\b")
    if m:
        salida.append("127.0.0.1")
    return salida


def archivos_nombrados(frase: Frase) -> List[str]:
    return [p.valor for p in frase.de_tipo("archivo", "ruta")]


_TAMANO = re.compile(r"(?P<n>%s) ?(?P<u>kb|kilobytes?|k|mb|megas?|megabytes?|m|gb|gigas?|gigabytes?|g|tb|teras?|bytes?)\b"
                     .replace(" ", r"\s*") % NUMERO)


def tamano_en(frase: Frase, inicio: int, fin: int) -> Optional[int]:
    """Un tamaño («100 MB», «1,5 gigas») entre esas posiciones, en bytes."""
    m = _TAMANO.search(frase.n, inicio, fin)
    if not m:
        return None
    valor = numero(frase.valor(m, "n"))
    if valor is None:
        return None
    u = m.group("u")
    potencia = 0 if u.startswith("byte") else 1 if u.startswith("k") else 2 if u.startswith("m") else 3 if u.startswith("g") else 4
    return int(valor * 1024 ** potencia)


#: Lo que se dice al pedir que algo supere un valor o no llegue.
_MAS = r"(?:pasa|pase|pasara|supera|supere|sobrepasa|sobrepase|sube|suba|sube de|esta por encima|este por encima|por encima|es mayor|sea mayor|mayor|mas|excede|exceda|llega|llegue|alcanza|alcance|esta a mas|este a mas)"
_MENOS = r"(?:baja|baje|bajara|cae|caiga|esta por debajo|este por debajo|por debajo|es menor|sea menor|menor|menos|no llega|no llegue|queda|quede|esta a menos|este a menos)"
_REGLA_UMBRAL = patron(
    r"(?P<sentido>%s|%s)(?: (?:de|del|a|al|que|el|la|los|las|hasta|hasta el))*(?: (?:un|el|la))? (?P<n>%s)(?: ?(?P<u>%%|por ?ciento|grados|ms|milisegundos|euros|€|dias))?"
    % (_MAS, _MENOS, NUMERO)
)


def umbral(frase: Frase) -> Tuple[Optional[float], Optional[str], Optional[Tuple[int, int]]]:
    """(valor, «mas» o «menos», posiciones) de «si pasa del 90%», «si baja de 20», «más de 5»."""
    for m in _REGLA_UMBRAL.finditer(frase.n):
        valor = numero(frase.valor(m, "n"))
        if valor is None:
            continue
        palabra = m.group("sentido")
        sentido = "menos" if re.match(_MENOS + "$", " ".join(palabra.split())) else "mas"
        if palabra.startswith(("llega", "alcanza")):
            sentido = "minimo"
        return valor, sentido, m.span()
    return None, None, None


def numero_antes(frase: Frase, palabras: str) -> Optional[int]:
    """El número que va justo antes de esas palabras: «los 10 archivos» → 10."""
    m = frase.buscar(r"(?P<n>%s) (?:%s)\b" % (NUMERO, palabras))
    return entero(frase.valor(m, "n")) if m else None


def dias_en(texto_n: str, m: "re.Match[str]") -> Optional[float]:
    """Los días de «30 días», «2 semanas», «3 meses», «un año» (en una coincidencia con los grupos n y u)."""
    valor = numero(m.group("n")) if m.group("n") else 1
    if valor is None:
        return None
    u = m.group("u")
    return valor * (1 if u.startswith("dia") else 7 if u.startswith("semana") else 30 if u.startswith("mes") else
                    365 if u.startswith("ano") else 1 / 24.0)


_RE_DIAS = r"(?P<n>%s )?(?P<u>dias?|semanas?|mes|meses|anos?|horas?)" % NUMERO


def antiguedad(frase: Frase) -> Dict[str, float]:
    """«de más de 30 días», «más antiguos de una semana», «de hoy», «de los últimos 7 días»."""
    salida: Dict[str, float] = {}
    for regla in (r"\bmas de %s",
                  r"(?:mas antiguos|mas antiguas|mas viejos|mas viejas|anteriores) (?:de|que|a) %s",
                  r"(?:que no se han tocado|sin tocar|sin usar|sin abrir|que no se usan|sin modificar) (?:en|desde hace|hace) (?:mas de )?%s",
                  r"(?:de|creados hace|modificados hace|de hace) %s o mas"):
        m = frase.buscar(regla % _RE_DIAS)
        if m:
            salida["mas_de_dias"] = dias_en(frase.n, m) or 30
            break
    else:
        if frase.buscar(r"\b(?:antiguos|antiguas|viejos|viejas)\b") and not frase.buscar(r"\bmas (?:antiguos|antiguas|viejos|viejas)\b"):
            salida["mas_de_dias"] = 30
    for regla in (r"(?:de|con) menos de %s", r"de (?:los|las) ultim[oa]s %s", r"(?:modificados|creados|descargados|cambiados) en (?:los|las) ultim[oa]s %s"):
        m = frase.buscar(regla % _RE_DIAS)
        if m:
            salida["menos_de_dias"] = dias_en(frase.n, m) or 1
            break
    else:
        if frase.buscar(r"\b(?:de hoy|de este dia|creados hoy|modificados hoy|descargados hoy)\b"):
            salida["menos_de_dias"] = 1
        elif frase.buscar(r"\bde (?:esta|la ultima) semana\b"):
            salida["menos_de_dias"] = 7
        elif frase.buscar(r"\b(?:recientes|nuevos de hoy)\b"):
            salida["menos_de_dias"] = 7
    return salida


def tamanos(frase: Frase) -> Dict[str, int]:
    """«de más de 100 MB», «mayores de 1 GB», «más pequeños de 10 KB», «grandes», «vacíos»."""
    salida: Dict[str, int] = {}
    for m in frase.todos(r"(?P<sentido>mas de|mayores de|mayor de|mas grandes de|mas grandes que|que ocupen mas de|que ocupe mas de|que pesen mas de|que pese mas de|de mas de|por encima de|menos de|menores de|menor de|mas pequenos de|mas pequenos que|que ocupen menos de|que pesen menos de|de menos de|por debajo de) "):
        tamano = tamano_en(frase, m.end(), min(len(frase.n), m.end() + 30))
        if tamano is not None:
            salida["menor_que" if re.search(r"menos|menor|pequenos|debajo", m.group("sentido")) else "mayor_que"] = tamano
    if "mayor_que" not in salida and frase.buscar(r"\b(?:grandes|enormes|que ocupan mucho|que pesan mucho|pesados)\b") \
            and not frase.buscar(r"\bmas grandes\b"):
        salida["mayor_que"] = 100 * 1024 ** 2
    return salida


#: Las clases de archivo por como se nombran (si no, se toma la palabra como extensión).
TIPOS_DE_ARCHIVO = {
    "fotos": "imagenes", "foto": "imagenes", "imagenes": "imagenes", "imagen": "imagenes", "fotografias": "imagenes",
    "capturas": ".png", "videos": "videos", "video": "videos", "peliculas": "videos", "pelis": "videos",
    "musica": "musica", "canciones": "musica", "cancion": "musica", "audios": "musica", "audio": "musica",
    "documentos": "documentos", "documento": "documentos", "pdf": ".pdf", "pdfs": ".pdf",
    "textos": ".txt", "texto": ".txt", "txt": ".txt", "comprimidos": "comprimidos", "zip": ".zip", "zips": ".zip",
    "rar": ".rar", "programas": "programas", "instaladores": "programas", "ejecutables": "programas",
    "hojas de calculo": ".xlsx .xls .ods .csv", "excel": ".xlsx .xls", "excels": ".xlsx .xls", "word": ".docx .doc",
    "csv": ".csv", "json": ".json", "logs": ".log", "registros": ".log", "log": ".log", "codigo": "codigo",
    "presentaciones": ".pptx .ppt .odp", "libros": ".epub .pdf", "ebooks": ".epub", "isos": ".iso", "torrents": ".torrent",
    "mp3": ".mp3", "mp4": ".mp4", "jpg": ".jpg .jpeg", "jpeg": ".jpg .jpeg", "png": ".png", "gif": ".gif",
    "docx": ".docx", "xlsx": ".xlsx", "html": ".html .htm", "py": ".py", "pythons": ".py",
}
_TIPO = r"(?:hojas de calculo|%s)" % "|".join(sorted((k for k in TIPOS_DE_ARCHIVO if " " not in k), key=len, reverse=True))


#: Extensiones que se nombran sueltas detrás de una clase («imágenes png», «vídeos mp4»).
_EXTENSIONES_SUELTAS = {
    "jpg", "jpeg", "png", "gif", "webp", "bmp", "tif", "tiff", "heic", "svg", "ico", "raw", "avif", "mp3", "wav",
    "flac", "ogg", "m4a", "aac", "opus", "wma", "mp4", "mkv", "avi", "mov", "webm", "wmv", "m4v", "mpg", "pdf", "doc",
    "docx", "odt", "rtf", "txt", "csv", "xls", "xlsx", "ods", "ppt", "pptx", "odp", "zip", "rar", "7z", "tar", "gz",
    "json", "xml", "html", "md", "py", "js", "log", "epub",
}
_RE_CLASE_Y_EXTENSION = re.compile(
    r"\b(?P<g>imagenes|imagen|fotos|foto|fotografias|videos|video|peliculas|musica|canciones|audios|audio|documentos"
    r"|archivos|ficheros|libros|comprimidos)\s+(?:en\s+)?(?P<x>(?:%s)(?:\s*(?:,|y|o|e)\s*(?:%s))*)\b"
    % (("|".join(sorted(_EXTENSIONES_SUELTAS, key=len, reverse=True)),) * 2))


def tipos(frase: Frase) -> Tuple[List[str], List[Tuple[int, int]]]:
    """Las clases de archivo que se nombran («los pdf», «las fotos y los vídeos», «archivos .txt») y dónde."""
    encontrados: List[str] = []
    sitios: List[Tuple[int, int]] = []
    for p in frase.de_tipo("extension"):
        encontrados.append(p.valor.lstrip("*"))
        sitios.append((p.inicio, p.fin))
    regla = re.compile(
        r"(?:^|\s)(?P<det>los|las|todos\s+los|todas\s+las|tus|mis|sus|archivos|ficheros|archivo|fichero|unos|unas|un|una|el|la"
        r"|algun|alguna|nuevos|nuevas|cualquier|y|o|e|solo|solamente)\s+(?:(?:archivos|ficheros)\s+)?(?:(?:de|en)\s+)?"
        r"(?P<x>%s)\b" % _TIPO.replace(" ", r"\s+"))
    for m in regla.finditer(frase.n):
        if m.group("det") in ("mis", "tus", "sus") and m.group("x") in CARPETAS_CONOCIDAS:
            continue  # «mis documentos», «mis fotos»: es la carpeta
        if m.group("det") in ("un", "una", "el", "la") and re.search(r"\b(?:en|a|como|al|formato)\s+$", frase.n[:m.start("det")]):
            continue  # «en un zip», «a un pdf»: es en lo que se convierte, no lo que se elige
        encontrados.append(TIPOS_DE_ARCHIVO[" ".join(m.group("x").split())])
        sitios.append(m.span("x"))
    for m in frase.todos(r"(?:de tipo|con extension|con la extension|acabados en|acabadas en|que acaben en|terminados en|que terminen en) \.?(?P<x>[a-z0-9]{1,5})\b"):
        encontrados.append("." + m.group("x"))
        sitios.append(m.span("x"))
    # «las imágenes png», «los vídeos mp4 y avi»: manda lo concreto
    for m in _RE_CLASE_Y_EXTENSION.finditer(frase.n):
        concretas = " ".join("." + e for e in re.findall(r"[a-z0-9]+", m.group("x")) if e in _EXTENSIONES_SUELTAS)
        if not concretas:
            continue
        if m.span("g") in sitios:
            i = sitios.index(m.span("g"))
            encontrados[i], sitios[i] = concretas, m.span()
        else:
            encontrados.append(concretas)
            sitios.append(m.span())
    unicos = list(dict.fromkeys(e for grupo in encontrados for e in grupo.split()))
    return unicos, sitios


def nombre_de_archivo(frase: Frase) -> Optional[str]:
    """«que contengan "factura" en el nombre», «que se llamen informe*», «que empiecen por IMG»."""
    m = frase.buscar(r"(?:que (?:contengan|contenga|tengan|tenga|lleven|lleve)|con|cuyo nombre (?:contenga|tenga|lleve)) (?:la palabra |el texto )?(?P<x>%s|[\w\-]+) en (?:el|su) nombre" % P)
    if m:
        return frase.valor(m, "x")
    m = frase.buscar(r"(?:que se llamen|que se llame|llamados|llamadas|con el nombre|con nombre) (?P<x>%s|[\w\-*?]+)" % P)
    if m:
        return frase.valor(m, "x")
    m = frase.buscar(r"(?:que empiecen|que empiece|que comiencen|que comience|empezados|empezadas) (?:por|con) (?P<x>%s|[\w\-]+)" % P)
    if m:
        return frase.valor(m, "x") + "*"
    return None
