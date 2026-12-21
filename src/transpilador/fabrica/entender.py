"""Entender un pedido de herramienta: qué tiene que hacer, con qué y cuándo.

«cada vez que llegue un pdf a descargas, muévelo a documentos y avísame» se
convierte en un :class:`Plan`:

* cuándo: vigilando la carpeta Descargas,
* los pasos: elegir los pdf nuevos → moverlos a Documentos → avisar,
* y, para cada paso, sus datos (lo que se puede cambiar luego y lo que no).

Cómo se entiende, todo con reglas escritas a mano (no hay ningún modelo):

1. Se corrigen las faltas de ortografía por cómo suenan y se protege lo que
   no se debe tocar: lo que va entre comillas, webs, rutas, archivos y horas.
2. Se quita el envoltorio («créame una herramienta que...») y el nombre que se
   pida («...que se llame limpiador»).
3. Se sacan las opciones de tiempo: «cada 5 minutos», «a las 22:00», «de lunes
   a viernes», «cuando llegue un archivo a descargas», «dentro de una hora»,
   «hasta que...», «sin preguntar».
4. Se parte en trozos por las comas y por «y», «luego», «después»... (un trozo
   sin verbo ni acción se junta con el anterior: «las fotos y los vídeos»).
5. En cada trozo se buscan las acciones del catálogo (:mod:`.acciones`) y se
   leen sus datos. Un trozo con verbo que no es del catálogo se prueba con el
   español telegráfico del transpilador («crea la carpeta prueba»).
6. Se encadenan: si una acción necesita archivos y no los hay, se añade
   «elegir archivos»; lo que se mira con una condición, se avisa; lo que sale
   y no se enseña, se enseña.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from . import acciones as A
from . import lectura as L
from .acciones import ACCIONES, Accion, accion, bonito
from .lectura import NUMERO, P, Frase, patron

__all__ = ["Paso", "Plan", "entender"]


# ======================================================================
# Lo que sale de entender un pedido
# ======================================================================
@dataclass
class Paso:
    accion: Accion
    valores: Dict[str, Any] = field(default_factory=dict)
    #: Dónde empieza en el pedido (para el orden) y el trozo del que sale.
    inicio: int = 0
    trozo: Optional[Frase] = None
    #: Lo ha añadido la fábrica (no se ha pedido con esas palabras).
    implicito: bool = False

    @property
    def clave(self) -> str:
        return self.accion.clave

    @property
    def explicacion(self) -> str:
        try:
            return self.accion.explicar(self.valores)
        except (KeyError, TypeError, ValueError):
            return self.accion.titulo

    def __repr__(self) -> str:
        return "Paso(%s, %r%s)" % (self.clave, self.valores, ", implícito" if self.implicito else "")


@dataclass
class Plan:
    pedido: str
    pasos: List[Paso] = field(default_factory=list)
    #: «una_vez», «cada», «vigilar», «esperar» o «hasta».
    modo: str = "una_vez"
    intervalo: int = 0
    a_las: str = ""
    dias: List[int] = field(default_factory=list)
    #: La carpeta que se vigila (en el modo «vigilar»).
    vigila: Optional[str] = None
    sin_preguntar: bool = False
    #: El nombre que se ha pedido para la herramienta («que se llame limpiador»).
    nombre: str = ""
    #: Los trozos del pedido que no se han entendido (tal como se escribieron).
    no_entendido: List[str] = field(default_factory=list)
    #: Se ha dicho cuándo («cada hora», «a las 8», «cuando llegue...»).
    automatico: bool = False
    #: El pedido con las faltas corregidas, si había alguna.
    corregido: str = ""

    @property
    def claves(self) -> List[str]:
        return [p.clave for p in self.pasos]

    @property
    def principales(self) -> List[Paso]:
        """Los pasos que hacen algo de lo pedido (sin los añadidos ni los de enseñar o avisar)."""
        return [p for p in self.pasos if not p.implicito and p.accion.papel != "salida"]

    @property
    def completo(self) -> bool:
        hace_algo = bool(self.principales) or (self.modo == "vigilar" and any(not p.implicito for p in self.pasos))
        return hace_algo and not self.no_entendido

    @property
    def cuando(self) -> str:
        """Cuándo hace lo que hace, dicho para la explicación."""
        from .base import cada, texto_intervalo

        if self.modo == "vigilar":
            return "Cada vez que llega un archivo nuevo a %s" % bonito(self.vigila, "carpeta")
        if self.modo == "esperar":
            return ("A las %s" % self.a_las) if self.a_las else "Dentro de %s" % texto_intervalo(self.intervalo)
        if self.modo == "hasta":
            return "%s, hasta que se cumpla" % _mayuscula(cada(self.intervalo or 60))
        if self.modo == "cada":
            if self.a_las:
                return "%s a las %s" % (_cuando_toca(self.dias, self.intervalo), self.a_las)
            return _mayuscula(cada(self.intervalo or 60))
        return "Cuando la pones en marcha"


def _mayuscula(texto: str) -> str:
    return texto[:1].upper() + texto[1:]


_NOMBRES_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábados", "domingos")


def _cuando_toca(dias: List[int], intervalo: int) -> str:
    from .base import cada

    if dias == [0, 1, 2, 3, 4]:
        return "De lunes a viernes"
    if dias == [5, 6]:
        return "Los fines de semana"
    if dias:
        nombres = [_NOMBRES_DIAS[d] for d in dias]
        return "Los " + (", ".join(nombres[:-1]) + " y " + nombres[-1] if len(nombres) > 1 else nombres[0])
    if not intervalo or intervalo == 86400:
        return "Cada día"
    return _mayuscula(cada(intervalo))


# ======================================================================
# 1. Faltas de ortografía
# ======================================================================
_EXTRA = (
    "herramienta herramientas programa programas script utilidad aplicacion bot robot cada vez veces cuando segundo "
    "segundos minuto minutos hora horas dia dias semana semanas mes meses ano anos lunes martes miercoles jueves "
    "viernes sabado sabados domingo domingos manana mananas tarde tardes noche noches mediodia medianoche diario "
    "diariamente semanal semanalmente mensual mensualmente siempre nunca nuevo nuevos nueva nuevas llegue lleguen llega "
    "llegan aparezca aparezcan carpeta carpetas archivo archivos fichero ficheros todos todas solo sin preguntar "
    "dentro luego despues entonces ademas tambien quiero necesito quisiera gustaria crea creame cree crear haz hazme "
    "genera generame que para con los las del por segun mis tus sus esta este estos estas cuando mientras hasta "
    "llame llamada llamado nombre automatica automatico automaticamente interactiva interactivo vigilando avises "
    "mandes muevas borres copies organices renombres comprimas descomprimas descargues guardes apuntes digas muestres "
    "ensenes avise notifique alerte despues antes primero ultimo ultimos ultimas grande grandes pequeno pequenos "
    "viejos antiguos recientes repetidos repetidas duplicados iguales vacias vacios ordenador equipo portatil pc movil "
    "internet red wifi router web pagina paginas precio tienda mensaje texto palabra palabras linea lineas registro "
    "aviso avisos alarma pitido voz alta pantalla"
)
_NOMBRAN = {"carpeta", "llamada", "llamado", "nombre", "archivo", "fichero", "palabra", "texto", "programa", "proceso",
            "aplicacion", "app", "juego", "llame", "llamen", "directorio", "subcarpeta", "titulado", "titulada", "frase"}
_PROPIO: Optional[Set[str]] = None


def _literales(regla: str) -> Set[str]:
    """Las palabras que salen enteras en una regla («archivos?» da «archivos» y «archivo»)."""
    texto = regla.replace("\\w", "#")
    texto = re.sub(r"\\[a-zA-Z]", " ", texto)
    salida = set()
    for m in re.finditer(r"(?<![a-z])([a-z]{3,})(\?)?(?![a-z#\[(])", texto):
        salida.add(m.group(1))
        if m.group(2):
            salida.add(m.group(1)[:-1])
    return salida


def _vocabulario_propio() -> Set[str]:
    global _PROPIO
    if _PROPIO is None:
        palabras: Set[str] = set(A.VERBOS) | set(_EXTRA.split())
        for a in ACCIONES:
            for regla, _ in a.reglas:
                palabras |= _literales(regla)
            for regla in a.contra:
                palabras |= _literales(regla)
        for diccionario in (L.CARPETAS_CONOCIDAS, L.TIPOS_DE_ARCHIVO, L._UNIDADES):
            for clave in diccionario:
                palabras |= set(clave.split())
        _PROPIO = {p for p in palabras if p.isalpha()}
    return _PROPIO


def corregir(texto: str) -> str:
    """El pedido con las faltas de ortografía corregidas (sin tocar lo protegido ni los nombres)."""
    from ..mente import faltas
    from ..normalizar import normalizar

    propio = _vocabulario_propio()
    general = faltas._vocabulario()
    sonidos = faltas._Vocabulario(propio)
    protegido = [False] * len(texto)
    for p in Frase(texto).protegidos:
        for i in range(p.inicio, min(p.fin, len(texto))):
            protegido[i] = True
    salida: List[str] = []
    anterior = ""
    i = 0
    primera = True
    for m in re.finditer(r"[^\W\d_]+", texto):
        salida.append(texto[i:m.start()])
        i = m.end()
        palabra = m.group(0)
        n = normalizar(palabra)
        cambiar = None
        if not protegido[m.start()] and not (palabra[:1].isupper() and not primera) and anterior not in _NOMBRAN:
            if n in faltas._CORTAS and n not in propio:
                cambiar = faltas._CORTAS[n]
            elif len(n) >= 3 and n not in propio and n not in general.palabras:
                # Por cómo suena («vaja» → «baja»); por parecido solo en palabras largas («gatos» no es «datos»)
                cambiar = sonidos.que_suena_igual(n) or (sonidos.parecida(n) if len(n) >= 6 else None)
                if cambiar is None and len(n) >= 4:
                    cambiar = general.que_suena_igual(n) or (general.parecida(n) if len(n) >= 6 else None)
        salida.append(cambiar if cambiar else palabra)
        anterior = n
        primera = False
    salida.append(texto[i:])
    return "".join(salida)


# ======================================================================
# 2. El envoltorio y el nombre
# ======================================================================
_COSA = r"(?:herramientas?|programas?|programita|script|utilidad|app|aplicacion|bot|robot|automatizacion|asistente|vigilante)"
_RE_NOMBRE = patron(
    r"\b%s (?:que se llame|que se llama|llamad[oa]|con (?:el )?nombre(?: de)?|de nombre|con nombre) (?P<x>%s|[\w\-]+)" % (_COSA, P))
_RE_ENVOLTORIO = patron(
    r"^\s*(?:(?:por favor|oye|hola|venga|porfa) )*"
    r"(?:(?:me )?(?:puedes|podrias|quiero que|quisiera que|necesito que|me gustaria que) (?:me )?)?"
    r"(?:crea|crear|creame|crees|haz|hacer|hazme|hagas|genera|generar|generame|generes|programa|programar|programame"
    r"|programes|escribe|escribeme|escribir|escribas|monta|montame|montar|montes|prepara|preparame|prepares|construye"
    r"|construyeme|construyas|dame|quiero|necesito|quisiera|me gustaria|me haria falta|desarrolla|desarrollame|disena"
    r"|disename|fabrica|fabricame|inventa|inventame|hace falta) "
    r"(?:(?:un|una|el|la|otro|otra|mi|nuevo|nueva|pequeno|pequena|sencillo|sencilla|simple) )*"
    r"%s(?: (?:de python|en python|automatica|automatico|interactiva|interactivo|automatizada|automatizado|nueva|nuevo"
    r"|sencilla|sencillo|pequena|pequeno))*"
    r"(?: (?:que (?:me |se |nos |te )?|para que (?:me |se )?|para |con (?:la|el) (?:que|cual) (?:pueda )?|capaz de "
    r"|que sirva para |que me sirva para |que me permita |que pueda |de |:))?" % _COSA)
_RE_COSA_SOLA = patron(r"^\s*(?:(?:un|una) )?%s (?:que (?:me |se )?|para (?:que (?:me )?)?)" % _COSA)
_RE_QUIERO = patron(r"^\s*(?:(?:yo )?(?:quiero|necesito|quisiera|me gustaria|deseo)) (?:que (?:me |nos )?)?")
_RE_ALGO = patron(r"^\s*(?:algo|alguna cosa) (?:que (?:me )?|para (?:que )?)")


def _sin_envoltorio(frase: Frase) -> Tuple[Frase, str]:
    """La frase sin «créame una herramienta que...» ni «...que se llame X», y el nombre si se ha dicho."""
    nombre = ""
    m = frase.buscar(_RE_NOMBRE)
    if m:
        nombre = frase.valor(m, "x")
        fin_cosa = re.match(r"\w+", frase.n[m.start():]).end() + m.start()
        frase = frase.sin(fin_cosa, m.end())
    # «crea limpiador.py que...»: el nombre es el del archivo
    n = frase.n
    for p in frase.de_tipo("archivo"):
        if p.valor.lower().endswith(".py") and p.inicio < 40:
            nombre = nombre or p.valor[:-3]
            n = n[:p.inicio] + "app".ljust(p.fin - p.inicio) + n[p.fin:]
            frase = Frase(frase.original, n, [q for q in frase.protegidos if q is not p])
            break
    for regla in (_RE_ENVOLTORIO, _RE_COSA_SOLA, _RE_QUIERO, _RE_ALGO):
        m = regla.match(frase.n)
        if m and m.end() > 0:
            frase = frase.sin(0, m.end())
            break
    return frase, nombre.strip()


# ======================================================================
# 3. Cuándo: las opciones de tiempo
# ======================================================================
_UNIDAD = L.UNIDAD_DE_TIEMPO
_segundos = L.segundos


_RE_CADA = patron(r"\bcada (?:(?P<n>%s) )?(?P<u>%s)(?P<media> y media)?\b" % (NUMERO, _UNIDAD))
_FRASES_CADA = [
    (r"\bcada cuarto de hora\b", 900, ""),
    (r"\b(?:cada manana|todas las mananas|por las mananas)\b", 86400, "09:00"),
    (r"\b(?:cada tarde|todas las tardes|por las tardes)\b", 86400, "18:00"),
    (r"\b(?:cada noche|todas las noches|por las noches)\b", 86400, "22:00"),
    (r"\b(?:todos los dias|diariamente|a diario|una vez al dia|una vez cada dia|todos los santos dias|cada jornada)\b", 86400, ""),
    (r"\b(?:todas las semanas|semanalmente|una vez (?:a|por|cada) semana|una vez a la semana)\b", 604800, ""),
    (r"\b(?:todos los meses|mensualmente|una vez al mes|una vez (?:por|cada) mes)\b", 2592000, ""),
    (r"\btodas las horas\b", 3600, ""),
    (r"\bcada poco(?: tiempo| rato)?\b", 60, ""),
    (r"\bcada (?:cierto tiempo|rato|un rato)\b", 600, ""),
    (r"\bde vez en cuando\b", 1800, ""),
    (r"\b(?:constantemente|continuamente|sin parar|todo el rato|todo el tiempo|en todo momento|en tiempo real|a todas horas)\b", 10, ""),
]
_RE_HORA_TOKEN = patron(r"(?:\b(?:a|sobre|hacia|para|desde|a eso de) (?:la|las) )?\ue005\ue000*")
_RE_HORA_PALABRAS = patron(
    r"\b(?:a|sobre|hacia|a eso de) (?:la|las) (?P<h>%s)(?: y (?P<y>media|cuarto|%s))?(?: menos (?P<menos>cuarto|%s))?"
    r"(?: en punto| horas| h)?(?: de la (?P<parte>manana|tarde|noche|madrugada)| (?P<ampm>am|pm|a m|p m))?(?![\w\ue000])"
    % (NUMERO, NUMERO, NUMERO))
_RE_MEDIODIA = patron(r"\b(?:a|al|sobre el|hacia el|a eso del?) (?:mediodia|medio dia)\b")
_RE_MEDIANOCHE = patron(r"\b(?:a|sobre|hacia) (?:la )?medianoche\b")
_PARTES_DEL_DIA = [(r"\bpor la manana\b", "09:00"), (r"\bpor la tarde\b", "18:00"), (r"\bpor la noche\b", "22:00"),
                   (r"\bal (?:levantarme|despertarme|empezar el dia)\b", "08:00"), (r"\bantes de (?:dormir|acostarme)\b", "23:00")]
_DIA = r"(?:lunes|martes|miercoles|jueves|viernes|sabados?|domingos?)"
_NUMERO_DIA = {"lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3, "viernes": 4, "sabado": 5, "sabados": 5,
               "domingo": 6, "domingos": 6}
_RE_RANGO_DIAS = patron(r"\bde (?P<a>%s) a (?P<b>%s)\b" % (_DIA, _DIA))
_RE_LABORABLES = patron(r"\b(?:entre semana|los dias laborables|dias laborables|laborables|los dias de diario|dias de diario)\b")
_RE_FINDE = patron(r"\b(?:todos )?(?:los fines de semana|el fin de semana|fines de semana|fin de semana|el finde|los findes|findes)\b")
_RE_DIAS = patron(r"\b(?:(?:todos )?(?:los|las|cada|el) )?(?P<d>%s)\b" % _DIA)
_RE_DENTRO = patron(r"\b(?:dentro de|en|pasados|pasadas|de aqui a|tras) (?P<n>%s) (?P<u>%s)(?P<media> y media)?\b" % (NUMERO, _UNIDAD))
_RE_DENTRO_SIN_NUMERO = patron(r"\bdentro de (?:(?:un|una) )?(?P<u>minuto|hora|dia|semana|rato)\b")
_RE_HASTA = patron(r"\bhasta que\b")
_RE_SIN_PREGUNTAR = patron(
    r"\b(?:sin (?:preguntar|preguntarme|preguntarle|confirmar|confirmacion|pedir confirmacion|pedirme confirmacion"
    r"|pedir permiso|pedirme permiso|consultar|consultarme|avisar antes|preguntar nada|preguntarme nada)"
    r"|sin que (?:me )?pregunte(?: nada)?)\b")
_LLEGAR = (r"(?:llegue|lleguen|llega|llegan|aparezca|aparezcan|aparece|aparecen|entre|entren|entra|entran"
           r"|se descargue|se descarguen|se descarga|se descargan|descargue|descargues|descargo|se guarde|se guarden"
           r"|guarde|guardes|guardo|se cree|se creen|se crea|se crean|ponga|pongas|pongo|meta|metas|meto|copie|copies"
           r"|haya|hay|caiga|caigan|se anada|se anadan|anada|anadas|baje|bajes|bajo)")
_RE_VIGILAR = patron(r"\b(?:cuando|cada vez que|en cuanto|siempre que|nada mas que|tan pronto como|apenas|si) (?:yo )?%s\b" % _LLEGAR)
_RE_RELATIVO = patron(
    r"\bque (?:lleguen|llegue|entren|entre|aparezcan|aparezca|se descarguen|se descargue|se guarden|se guarde|se creen"
    r"|se cree|caigan|caiga|vayan llegando|vaya llegando|se vayan descargando|se vaya descargando|descargue|descargues)\b")
_RE_VIGILA_CARPETA = patron(
    r"\b(?:vigila|vigilar|vigile|vigilando|monitoriza|monitorizar|monitorice|monitorizando|observa|observar|observe"
    r"|controla|controlar|controle)(?: (?:constantemente|siempre|continuamente))?\b")
_ARCHIVOS_O_ALGO = r"\b(?:archivos?|ficheros?|documentos?|fotos?|imagen|imagenes|videos?|canciones|cancion|pdfs?|cosas?|algo|descargas?|zips?|nuevos?|nuevas?)\b"
_NO_ES_CARPETA = patron(r"\b(?:en|a) (?:el|la) (?:archivo|fichero|log|registro|web|pagina)\b|\ue001|\ue004|\ue002")


@dataclass
class _Cuando:
    intervalo: int = 0
    a_las: str = ""
    dias: List[int] = field(default_factory=list)
    repite: bool = False
    vigilar: bool = False
    vigila: Optional[str] = None
    vigila_trozo: Optional[Frase] = None
    relativo: bool = False
    esperar: int = 0
    hasta: bool = False
    sin_preguntar: bool = False
    monitor: bool = False


def _hora(h: Optional[str], y: Optional[str], menos: Optional[str], parte: Optional[str], ampm: Optional[str]) -> Optional[str]:
    horas = L.numero(h or "")
    if horas is None or horas != int(horas) or not 0 <= horas <= 24:
        return None
    horas = int(horas)
    minutos = 0
    if y:
        minutos = 30 if y == "media" else 15 if y == "cuarto" else int(L.numero(y) or 0)
    if menos:
        horas -= 1
        minutos = 45 if menos == "cuarto" else 60 - int(L.numero(menos) or 0)
    if not 0 <= minutos <= 59:
        return None
    if parte in ("tarde", "noche") and horas < 12 and not (parte == "noche" and horas <= 4):
        horas += 12
    if parte == "noche" and horas == 12:
        horas = 0
    if ampm and ampm.replace(" ", "") == "pm" and horas < 12:
        horas += 12
    return "%02d:%02d" % (horas % 24, minutos)


def _opciones(frase: Frase) -> Tuple[Frase, _Cuando]:
    """Saca de la frase cuándo se hace (y lo borra de ella para que no estorbe al buscar las acciones)."""
    c = _Cuando()
    # «sin preguntar»
    for m in frase.todos(_RE_SIN_PREGUNTAR):
        c.sin_preguntar = True
        frase = frase.sin(*m.span())
    # «cuando llegue un archivo a descargas»: vigilar una carpeta
    for m in frase.todos(_RE_VIGILAR):
        resto_fin = min(len(frase.n), m.end() + 90)
        corte = _primer_corte(frase, m.end(), resto_fin)
        ventana = frase.trozo(m.end(), corte)
        carpeta = next((x for x in L.carpetas(ventana) if x.preposicion in ("a", "al", "en", "dentro de", "de", "hacia", "")
                        and not ventana.buscar(_NO_ES_CARPETA, 0) or
                        (x.preposicion in ("a", "al", "en", "dentro de") and
                         not ventana.trozo(0, x.inicio).buscar(_NO_ES_CARPETA))), None)
        antes = ventana.trozo(0, carpeta.inicio) if carpeta is not None else ventana
        if antes.buscar(_NO_ES_CARPETA) or (carpeta is None and not ventana.buscar(_ARCHIVOS_O_ALGO)):
            continue  # «cuando aparezca "ERROR"», «cuando haya un fallo»: no es vigilar una carpeta
        if m.group(0).startswith("si ") and carpeta is None:
            continue
        fin = m.end() + (carpeta.fin if carpeta is not None else _fin_del_sujeto(ventana))
        c.vigilar = True
        if carpeta is not None:
            c.vigila = carpeta.valor
        elif re.search(r"descarg|baje|bajes|bajo", m.group(0)):
            c.vigila = "descargas"
        c.vigila_trozo = frase.trozo(m.start(), fin)
        frase = frase.sin(m.start(), fin)
        break
    if not c.vigilar and frase.buscar(_RE_RELATIVO):
        c.vigilar = c.relativo = True
    # «vigila la carpeta descargas»
    for m in frase.todos(_RE_VIGILA_CARPETA):
        siguiente = next((x for x in L.carpetas(frase) if 0 <= x.inicio - m.end() <= 25), None)
        if siguiente is not None and not frase.trozo(m.end(), siguiente.inicio).buscar(r"\ue004|\ue002|\b(?:archivo|fichero|log|web|pagina)\b"):
            c.vigilar = True
            c.vigila = c.vigila or siguiente.valor
            frase = frase.sin(m.start(), siguiente.fin)
        else:
            c.monitor = True
    # «dentro de 10 minutos»
    for regla in (_RE_DENTRO, _RE_DENTRO_SIN_NUMERO):
        m = frase.buscar(regla)
        if m:
            u = m.group("u")
            c.esperar = 600 if u == "rato" else _segundos(m.groupdict().get("n"), u, bool(m.groupdict().get("media")))
            frase = frase.sin(*m.span())
            break
    # «cada 5 minutos», «todos los días», «cada mañana»
    for m in frase.todos(_RE_CADA):
        c.intervalo = _segundos(m.group("n"), m.group("u"), bool(m.group("media")))
        c.repite = True
        frase = frase.sin(*m.span())
    for regla, segundos, hora in _FRASES_CADA:
        for m in frase.todos(regla):
            if not c.intervalo or segundos < 86400 <= c.intervalo:
                c.intervalo = segundos
            c.repite = True
            if hora and not c.a_las:
                c.a_las = hora
            frase = frase.sin(*m.span())
    # «a las 22:00», «a las ocho y media de la tarde», «a mediodía»
    hora_dicha = ""
    for m in frase.todos(_RE_HORA_TOKEN):
        token = next((p for p in frase.protegidos if p.tipo == "hora" and m.start() <= p.inicio < m.end()), None)
        if token is not None:
            hh, mm = token.valor.split(":")
            if int(hh) <= 23 and int(mm) <= 59:
                hora_dicha = hora_dicha or "%02d:%02d" % (int(hh), int(mm))
                frase = frase.sin(*m.span())
    if not hora_dicha:
        for m in frase.todos(_RE_HORA_PALABRAS):
            valor = _hora(m.group("h"), m.group("y"), m.group("menos"), m.group("parte"), m.group("ampm"))
            if valor:
                hora_dicha = valor
                frase = frase.sin(*m.span())
                break
    if not hora_dicha:
        for regla, valor in ((_RE_MEDIODIA, "12:00"), (_RE_MEDIANOCHE, "00:00")):
            m = frase.buscar(regla)
            if m:
                hora_dicha = valor
                frase = frase.sin(*m.span())
                break
    if not hora_dicha:
        for regla, valor in _PARTES_DEL_DIA:
            m = frase.buscar(regla)
            if m:
                hora_dicha = valor
                frase = frase.sin(*m.span())
                break
    if hora_dicha:
        c.a_las = hora_dicha
    # «de lunes a viernes», «los fines de semana», «los lunes y jueves»
    m = frase.buscar(_RE_RANGO_DIAS)
    if m:
        a, b = _NUMERO_DIA[m.group("a")], _NUMERO_DIA[m.group("b")]
        c.dias = list(range(a, b + 1)) if a <= b else list(range(a, 7)) + list(range(0, b + 1))
        frase = frase.sin(*m.span())
    for regla, dias in ((_RE_LABORABLES, [0, 1, 2, 3, 4]), (_RE_FINDE, [5, 6])):
        m = frase.buscar(regla)
        if m:
            c.dias = sorted(set(c.dias) | set(dias))
            frase = frase.sin(*m.span())
    sueltos = frase.todos(_RE_DIAS)
    if sueltos and (any(re.match(r"(?:todos |los |las |cada |el )", s.group(0)) for s in sueltos) or len(sueltos) > 1):
        for s in sueltos:
            c.dias = sorted(set(c.dias) | {_NUMERO_DIA[s.group("d")]})
        for s in reversed(sueltos):
            frase = frase.sin(*s.span())
    if c.dias:
        c.repite = True
        c.intervalo = c.intervalo if c.intervalo and c.intervalo % 86400 == 0 else 86400
        c.a_las = c.a_las or "09:00"
    m = frase.buscar(_RE_HASTA)
    if m:
        c.hasta = True
        frase = frase.sin(*m.span())
    return frase, c


def _primer_corte(frase: Frase, inicio: int, fin: int) -> int:
    """Donde acaba el trozo que empieza en ``inicio``: en la primera coma o en la primera orden («muévelo»)."""
    for i in range(inicio, fin):
        if frase.original[i] in ",;:" and frase.protegido_en(i) is None:
            return i
    m = frase.buscar(r"\s(?:y|e|luego|despues|entonces)\s", inicio)
    if m and m.start() < fin:
        fin = m.start()
    for m in re.finditer(r"[a-z]+", frase.n[inicio:fin]):
        palabra = m.group(0)
        if palabra in A.VERBOS and palabra not in ("llegue", "lleguen", "entre", "entren", "aparezca", "aparezcan") \
                and m.start() > 0:
            return inicio + m.start()
    return fin


def _fin_del_sujeto(ventana: Frase) -> int:
    """Hasta dónde llega «un archivo nuevo», «algo», «un pdf» en la ventana (si no hay carpeta)."""
    fin = 0
    for m in re.finditer(r"[^\s]+", ventana.n):
        palabra = m.group(0)
        if re.fullmatch(r"(?:un|una|unos|unas|algun|alguna|algo|el|la|los|las|mas|otro|otra|de|tipo|nuevos?|nuevas?"
                        r"|archivos?|ficheros?|documentos?|fotos?|imagen|imagenes|videos?|canciones|cancion|pdfs?|cosas?"
                        r"|descargas?|zips?)", palabra) or palabra in L.TIPOS_DE_ARCHIVO or palabra.startswith("\ue009"):
            fin = m.end()
        else:
            break
    return fin


# ======================================================================
# 4. Partir en trozos
# ======================================================================
_RE_NEXO = re.compile(
    r"\s(?:y\s+luego|y\s+despues|y\s+entonces|y\s+ademas|y\s+tambien|y\s+a\s+continuacion|y\s+que|y\s+me|y\s+te"
    r"|a\s+continuacion|tras\s+eso|despues\s+de\s+eso|luego|despues|entonces|ademas|tambien|y|e)(?=\s)")
_NUMEROS_PEQUENOS = {"un", "uno", "una", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "media", "cuarto"}
_DECENAS = {"veinte", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa"}


def _trozos(frase: Frase) -> List[Tuple[int, int]]:
    """Los trozos (posiciones) en que se parte el pedido: por las comas y por «y», «luego», «después»..."""
    cortes: List[Tuple[int, int]] = []
    for i, letra in enumerate(frase.original):
        if letra in ",;" and frase.protegido_en(i) is None:
            cortes.append((i, i + 1))
        elif letra == "." and frase.n[i] == " " and frase.protegido_en(i) is None:
            cortes.append((i, i + 1))
    for m in _RE_NEXO.finditer(frase.n):
        if frase.protegido_en(m.start() + 1) is not None:
            continue
        antes = frase.n[:m.start()].split()
        despues = frase.n[m.end():].split()
        if m.group(0).strip() == "y" and antes and despues and antes[-1] in _DECENAS and despues[0] in _NUMEROS_PEQUENOS:
            continue  # «treinta y cinco»
        cortes.append((m.start(), m.end()))
    cortes.sort()
    trozos = []
    inicio = 0
    for a, b in cortes:
        if a < inicio:
            continue
        trozos.append((inicio, a))
        inicio = b
    trozos.append((inicio, len(frase.n)))
    return [(a, b) for a, b in trozos if frase.trozo(a, b).n.strip()]


_PALABRAS_VACIAS = {"que", "me", "lo", "la", "los", "las", "le", "les", "se", "te", "nos", "y", "e", "o", "a", "en", "de",
                    "del", "al", "el", "un", "una", "por", "favor", "para", "con", "si", "tambien", "ademas", "luego",
                    "despues", "entonces", "todo", "eso", "esto", "ello", "ya", "pues", "bueno", "vale"}


def _tiene_verbo(trozo: Frase) -> bool:
    from ..mente.describir import verbo_de

    for palabra in re.findall(r"[a-z]+", trozo.n):
        if palabra in _PALABRAS_VACIAS:
            continue
        if palabra in A.VERBOS or verbo_de(palabra):
            return True
    return False


# ======================================================================
# 5. Las acciones de cada trozo
# ======================================================================
def _solapan(a: Optional[Tuple[int, int]], b: Optional[Tuple[int, int]]) -> bool:
    return a is not None and b is not None and a[0] < b[1] and b[0] < a[1]


_RE_RECORDAR = patron(r"\b(?:recuerd\w*|record\w*|acuerd\w*|recordatorio|recordatorios|alarma|despertador|avis\w* (?:de que|para que|para))\b")


def _acciones_de(trozo: Frase) -> List[Tuple[Accion, int, Tuple[int, int]]]:
    candidatos = []
    for a in ACCIONES:
        if not a.reglas:
            continue
        puntos, sitio = a.puntos(trozo)
        if puntos >= 3 and sitio is not None:
            candidatos.append((a, puntos, sitio))
    candidatos.sort(key=lambda c: (-c[1], c[2][0]))
    elegidos: List[Tuple[Accion, int, Tuple[int, int]]] = []
    for c in candidatos:
        if any(_solapan(c[2], e[2]) for e in elegidos):
            continue
        elegidos.append(c)
    # «recuérdame llamar a mamá»: lo que va detrás es el mensaje, no otras acciones
    recordar = next((e for e in elegidos if e[0].clave == "recordatorio"), None)
    if recordar is not None and trozo.buscar(_RE_RECORDAR):
        elegidos = [e for e in elegidos if e[0].clave in ("recordatorio", "hablar")]
    # «un temporizador de 25 minutos que diga "descanso"»: lo que diga es el aviso del final
    if any(e[0].clave == "temporizador" for e in elegidos):
        elegidos = [e for e in elegidos if e[0].clave not in ("mostrar", "avisar")]
    return elegidos


_ORDEN = {"fuente": 0, "filtro": 1, "medida": 2, "accion": 3, "salida": 4}
#: Las acciones que dejan los archivos en otro sitio (en su trozo, «en X» es adónde van).
_CON_DESTINO = {"mover", "copiar", "organizar", "comprimir", "descomprimir", "unir", "convertir"}
#: Las medidas que siempre traen una condición (funciona / no funciona, ha cambiado...).
_CONDICION_SIEMPRE = {"web_funciona", "ping", "programa_abierto", "cambios_web", "web_contiene"}
_FILAS_QUE_SE_VIGILAN = {"dispositivos", "puertos", "enlaces_web", "titulares_web", "procesos", "buscar_texto", "extraer",
                         "carpetas_vacias"}
_EXTENSIONES_POR_DEFECTO = {"descomprimir": ["comprimidos"], "resumen_csv": [".csv"]}
_CONVERTIR_DE = {"json": [".csv"], "csv": [".json"], "html": [".csv"], "utf8": [".txt", ".csv"],
                 "txt": [".pdf", ".docx", ".odt", ".html", ".json", ".csv"]}
_CONVERTIR_DE.update({a: ["imagenes"] for a in ("jpg", "png", "webp", "gif", "bmp", "tiff", "ico", "avif")})
_CONVERTIR_DE.update({a: ["musica", "videos"] for a in ("mp3", "wav", "ogg", "flac", "m4a", "aac", "opus")})
_CONVERTIR_DE.update({a: ["videos"] for a in ("mp4", "mkv", "avi", "mov", "webm")})
_CONVERTIR_DE.update({"pdf": [".docx", ".doc", ".odt", ".rtf", ".pptx", ".xlsx"], "docx": [".odt", ".doc", ".rtf"],
                      "odt": [".docx", ".doc", ".rtf"], "xlsx": [".ods", ".xls", ".csv"], "ods": [".xlsx", ".xls", ".csv"]})


def _con_condicion(paso: Paso) -> bool:
    if paso.accion.papel != "medida":
        return False
    if paso.clave in _CONDICION_SIEMPRE:
        return True
    return paso.valores.get("umbral") not in (None, "") or paso.valores.get("_sentido") == "cambia"


def _codigo_de(texto: str) -> Optional[Paso]:
    """Un trozo dicho en español telegráfico («crea la carpeta prueba»), como paso; None si no se entiende."""
    from ..mente.describir import describir
    from ..mente.exportar import NoSePuedeExportar, programa_python

    try:
        hecha = describir(texto)
        if not hecha.entendida:
            return None
        programa = programa_python(hecha.traduccion.codigo, titulo=texto, explicacion="Un paso de la herramienta.",
                                   en_espanol="\n".join(hecha.lineas))
    except NoSePuedeExportar:
        return None
    except Exception:  # noqa: BLE001 - una frase rara no puede tirar la fábrica
        return None
    return Paso(accion("codigo"), {"_codigo": programa, "_frase": texto})


# ======================================================================
# Todo junto
# ======================================================================
def entender(texto: str) -> Plan:
    """El plan de la herramienta que se pide en ``texto``."""
    texto = " ".join(texto.split())
    corregido = corregir(texto)
    plan = Plan(pedido=texto, corregido=corregido if corregido != texto else "")
    frase = Frase(corregido)
    frase.nombres_de_carpeta = {" ".join(m.group("x").split()) for m in re.finditer(
        r"\b(?:carpeta|directorio|subcarpeta)\s+(?:(?:llamada|llamado|que\s+se\s+llama|que\s+se\s+llame|de\s+nombre)\s+)?(?P<x>[a-z0-9_\-]{2,})",
        frase.n) if m.group("x") not in L._NO_SON_CARPETAS and m.group("x") not in L.CARPETAS_CONOCIDAS}
    frase, plan.nombre = _sin_envoltorio(frase)
    frase, cuando = _opciones(frase)
    plan.sin_preguntar = cuando.sin_preguntar
    nuevos = bool(frase.buscar(r"\b(?:nuevos?|nuevas?|novedades|de nuevo)\b")) or (
        cuando.vigila_trozo is not None and bool(cuando.vigila_trozo.buscar(r"\bnuev")))

    # Los trozos y sus acciones
    crudos = _trozos(frase)
    trozos: List[Tuple[int, int, List[Tuple[Accion, int, Tuple[int, int]]]]] = []
    for a, b in crudos:
        trozo = frase.trozo(a, b)
        encontradas = _acciones_de(trozo)
        if not encontradas and trozos and not _tiene_verbo(trozo):
            pa, _, _ = trozos[-1]
            junto = frase.trozo(pa, b)
            trozos[-1] = (pa, b, _acciones_de(junto))  # «las fotos y los vídeos»: es parte del anterior
            continue
        trozos.append((a, b, encontradas))

    solo_salidas = all(e[0].papel == "salida" for _, _, encontradas in trozos for e in encontradas)
    if solo_salidas and len(trozos) > 1 and not cuando.vigilar:
        entero = _codigo_de(frase.original[trozos[0][0]:trozos[-1][1]].strip(" ,;."))
        if entero is not None:  # «que pida un número y muestre su doble»: es un programa en español telegráfico
            entero.inicio, entero.trozo = trozos[0][0], frase.trozo(trozos[0][0], trozos[-1][1])
            plan.pasos = [entero]
            _modo(plan, cuando, nuevos)
            return plan
    pasos: List[Paso] = []
    for a, b, encontradas in trozos:
        trozo = frase.trozo(a, b)
        if not encontradas:
            if _tiene_verbo(trozo):
                paso = _codigo_de(frase.original[a:b].strip(" ,;.") if frase.original[a:b].strip() else "")
                if paso is not None:
                    paso.inicio, paso.trozo = a, trozo
                    pasos.append(paso)
                    continue
            if re.search(r"[a-z]{3,}", trozo.n) and not set(re.findall(r"[a-z]+", trozo.n)) <= _PALABRAS_VACIAS:
                plan.no_entendido.append(trozo.texto(0, len(trozo.original)) or trozo.original.strip())
            continue
        encontradas = sorted(encontradas, key=lambda e: (_ORDEN[e[0].papel], e[2][0]))
        for acc, _, sitio in encontradas:
            ctx = {"con_destino": acc.clave in _CON_DESTINO, "repite": cuando.repite, "solo_salidas": solo_salidas}
            try:
                valores = acc.leer(trozo, ctx)
            except (ValueError, TypeError, AttributeError):
                valores = {}
            pasos.append(Paso(acc, {k: v for k, v in valores.items() if v is not None}, a + sitio[0], trozo))

    pasos = _encadenar(pasos, frase, cuando, nuevos)
    plan.pasos = pasos
    _modo(plan, cuando, nuevos)
    return plan


def _seleccion(trozo: Optional[Frase], para: Optional[Paso], cuando: _Cuando) -> Paso:
    """El paso de elegir archivos que se añade delante de una acción que los necesita."""
    valores: Dict[str, Any] = {}
    if trozo is not None:
        ctx = {"con_destino": para is not None and para.clave in _CON_DESTINO}
        valores = {k: v for k, v in A.leer_seleccion(trozo, ctx).items() if v is not None}
    if cuando.vigila_trozo is not None:
        for clave, valor in A.leer_seleccion(cuando.vigila_trozo, {"con_destino": False, "no_nombrados": True}).items():
            if clave != "carpeta" and valor is not None:
                valores.setdefault(clave, valor)
    if cuando.vigilar and cuando.vigila and not valores.get("carpeta"):
        valores["carpeta"] = cuando.vigila
    return Paso(accion("seleccionar"), valores, para.inicio if para is not None else 0, trozo, implicito=True)


def _encadenar(pasos: List[Paso], frase: Frase, cuando: _Cuando, nuevos: bool) -> List[Paso]:
    """Ordena los pasos, añade los que faltan para que encajen y ajusta los datos que pasan de uno a otro."""
    i = 0
    while i < len(pasos):  # las salidas de una enumeración van al final: «muestra la cpu, la memoria y el disco»
        if pasos[i].accion.papel == "salida":
            k = i
            while k < len(pasos) and pasos[k].accion.papel == "salida":
                k += 1
            j = k
            while j < len(pasos) and pasos[j].accion.papel == "medida":
                j += 1
            if j > k and (j == len(pasos) or pasos[j].accion.papel != "salida"):
                pasos = pasos[:i] + pasos[k:j] + pasos[i:k] + pasos[j:]
                i = j
                continue
            i = k
        else:
            i += 1
    # Lo que va detrás de un aviso se aplica a lo que se mira: «vigila el precio..., avísame si baja de 300»
    for i, paso in enumerate(pasos):
        if paso.accion.papel != "salida" or paso.trozo is None:
            continue
        medida = next((p for p in reversed(pasos[:i]) if p.accion.papel == "medida"), None)
        if medida is not None and not _con_condicion(medida):
            try:
                extra = medida.accion.leer(paso.trozo, {})
            except (ValueError, TypeError, AttributeError):
                extra = {}
            for clave in ("umbral", "_sentido"):
                if extra.get(clave) is not None:
                    medida.valores.setdefault(clave, extra[clave])
    # El texto entre comillas de «avísame cuando aparezca "ERROR"» es lo que se busca en las líneas
    texto_condicion = None
    for paso in pasos:
        if paso.trozo is not None and paso.accion.papel == "salida":
            m = paso.trozo.buscar(r"\b(?:aparezca|aparece|salga|sale|ponga|pone|diga|dice|contenga|contiene|haya|lleve|incluya)\b (?:\w+ ){0,3}?(?P<x>\ue001\ue000*)")
            if m and not paso.valores.get("mensaje"):
                texto_condicion = paso.trozo.valor(m, "x")
    salida: List[Paso] = []
    datos = "nada"
    for paso in pasos:
        a = paso.accion
        if a.entra == "archivos" and datos != "archivos":
            salida.append(_seleccion(paso.trozo, paso, cuando))
            datos = "archivos"
        if a.clave == "seleccionar" and cuando.vigilar and cuando.vigila and not paso.valores.get("carpeta"):
            paso.valores["carpeta"] = cuando.vigila
        salida.append(paso)
        if a.clave == "seguir_archivo":
            texto = paso.valores.pop("texto", None) or texto_condicion
            if texto:
                salida.append(Paso(accion("filtrar_lineas"), {"texto": texto}, paso.inicio, paso.trozo, implicito=True))
        if a.sale != "igual":
            datos = a.sale
    pasos = salida
    # En el modo vigilar, lo primero es elegir los archivos que llegan
    if cuando.vigilar and (not pasos or pasos[0].clave != "seleccionar"):
        if not any(p.clave in ("seleccionar", "seguir_archivo") for p in pasos):
            pasos.insert(0, _seleccion(None, None, cuando))
    if cuando.vigilar:
        for paso in pasos:
            if paso.clave == "seleccionar" and (paso.valores.get("carpeta") in (None, cuando.vigila) or cuando.relativo):
                if cuando.vigila is None and paso.valores.get("carpeta"):
                    cuando.vigila = paso.valores["carpeta"]
                paso.valores["_nuevos"] = True
                break
    # Ajustes que dependen de lo que viene después
    for i, paso in enumerate(pasos):
        siguiente = pasos[i + 1] if i + 1 < len(pasos) else None
        if paso.clave == "seleccionar" and siguiente is not None:
            if siguiente.clave == "duplicados":
                paso.valores.setdefault("subcarpetas", True)
            if not paso.valores.get("extensiones") and not paso.valores.get("nombre"):
                if siguiente.clave in _EXTENSIONES_POR_DEFECTO:
                    paso.valores["extensiones"] = list(_EXTENSIONES_POR_DEFECTO[siguiente.clave])
                elif siguiente.clave == "convertir":
                    paso.valores["extensiones"] = list(_CONVERTIR_DE.get(siguiente.valores.get("_a", "json"), [".csv"]))
                elif siguiente.clave == "unir" and str(siguiente.valores.get("archivo", "")).endswith(".csv"):
                    paso.valores["extensiones"] = [".csv"]
    # Lo nuevo: «avísame si se conecta un aparato nuevo», «copia las fotos nuevas»
    if nuevos and not cuando.vigilar:
        for i, paso in enumerate(pasos):
            es_fuente = paso.clave in _FILAS_QUE_SE_VIGILAN or paso.clave == "seleccionar"
            if not es_fuente or any(p.clave == "solo_nuevos" for p in pasos):
                continue
            despues = pasos[i + 1:]
            while despues and despues[0].accion.papel == "filtro":
                despues = despues[1:]
            primera_vez = "todo" if any(p.accion.papel == "accion" for p in despues) else "nada"
            j = i + 1
            while j < len(pasos) and pasos[j].accion.papel == "filtro":
                j += 1
            pasos.insert(j, Paso(accion("solo_nuevos"), {"_primera_vez": primera_vez}, paso.inicio, paso.trozo, implicito=True))
            break
    # «mientras»: se avisa en cada vuelta mientras se cumpla
    if frase.buscar(r"\bmientras\b"):
        for paso in pasos:
            if paso.clave == "avisar":
                paso.valores["_mientras"] = True
    # Solo avisos y nada que mirar: es un recordatorio («avísame cada hora que beba agua»)
    if pasos and all(p.accion.papel == "salida" for p in pasos) and any(p.clave == "avisar" for p in pasos):
        aviso = next(p for p in pasos if p.clave == "avisar")
        mensaje = aviso.valores.get("mensaje")
        if not mensaje and aviso.trozo is not None:
            m = aviso.trozo.buscar(r"\b(?:avisa|avisame|avise|avisarme|avisanos|notificame|notifica|alertame)\b(?: (?:de que|para que|que|de|para))?")
            if m:
                resto = aviso.trozo.texto(m.end(), len(aviso.trozo.original)).strip(" .,;")
                mensaje = A._con_mayuscula(resto) if resto else None
        pasos = [Paso(accion("recordatorio"), {"mensaje": mensaje} if mensaje else {}, aviso.inicio, aviso.trozo)] + \
                [p for p in pasos if p.clave == "hablar"]
    # Lo que se mira con una condición se avisa; lo que sale y no se enseña, se enseña
    if pasos:
        ultimo = pasos[-1]
        medida = next((p for p in reversed(pasos) if p.accion.papel == "medida"), None)
        condicion = medida is not None and _con_condicion(medida)
        ya_se_ensena = any(p.clave in ("mostrar", "guardar") for p in pasos)
        if ultimo.accion.papel != "salida":
            datos_finales = ultimo.accion.sale if ultimo.accion.sale != "igual" else datos
            if condicion and ultimo is medida:
                pasos.append(Paso(accion("mostrar"), {}, ultimo.inicio, None, implicito=True))
                pasos.append(Paso(accion("avisar"), {}, ultimo.inicio, None, implicito=True))
            elif ultimo.clave in ("recordatorio", "codigo", "temporizador"):
                pass
            elif condicion and not ya_se_ensena:
                # «si el disco pasa del 90%, vacía la papelera»: se enseña cómo está en cada vuelta
                pasos.insert(pasos.index(medida) + 1, Paso(accion("mostrar"), {}, medida.inicio, None, implicito=True))
            elif datos_finales in ("filas", "medida", "texto", "lineas") or (
                    datos_finales == "archivos" and not any(p.accion.papel == "accion" for p in pasos)):
                pasos.append(Paso(accion("mostrar"), {}, ultimo.inicio, None, implicito=True))
        elif condicion and not ya_se_ensena:
            # «avísame si la batería baja del 20%»: también se enseña cómo está, para verlo en la pantalla
            pasos.insert(pasos.index(medida) + 1, Paso(accion("mostrar"), {}, medida.inicio, None, implicito=True))
    return pasos


def _modo(plan: Plan, cuando: _Cuando, nuevos: bool) -> None:
    """Cuándo hace lo que hace la herramienta: una vez, cada cierto tiempo, vigilando una carpeta..."""
    plan.dias = list(cuando.dias)
    plan.automatico = bool(cuando.vigilar or cuando.repite or cuando.a_las or cuando.esperar or cuando.hasta)
    if cuando.vigilar:
        plan.modo, plan.vigila = "vigilar", cuando.vigila
        plan.intervalo = cuando.intervalo if cuando.intervalo and cuando.intervalo < 600 else 5
        if plan.vigila is None:
            sel = next((p for p in plan.pasos if p.clave == "seleccionar"), None)
            plan.vigila = sel.valores.get("carpeta") if sel is not None else None
        return
    if cuando.esperar and not cuando.repite:
        plan.modo, plan.intervalo = "esperar", cuando.esperar
        return
    sugerido = [p.accion.intervalo for p in plan.pasos if p.accion.modo == "cada" and p.accion.intervalo
                and (p.accion.papel != "medida" or _con_condicion(p) or p.clave in ("seguir_archivo",))]
    if any(p.clave == "solo_nuevos" for p in plan.pasos) and not any(p.clave == "seleccionar" for p in plan.pasos):
        sugerido.append(300)
    if cuando.hasta:
        plan.modo = "hasta"
        plan.intervalo = cuando.intervalo or (min(sugerido) if sugerido else 60)
        return
    if cuando.a_las and not cuando.repite:
        plan.modo, plan.a_las = "esperar", cuando.a_las  # «apaga el ordenador a las 23:30»: una vez, a esa hora
        return
    if cuando.repite or cuando.a_las:
        plan.modo = "cada"
        plan.intervalo = cuando.intervalo or 86400
        plan.a_las = cuando.a_las if (plan.intervalo >= 86400 or cuando.dias) else ""
        if plan.a_las and plan.intervalo < 86400:
            plan.intervalo = 86400
        return
    if not sugerido and any(_con_condicion(p) for p in plan.pasos) and any(
            p.clave in ("avisar", "hablar") or p.accion.papel == "accion" for p in plan.pasos):
        sugerido.append(60)
    if sugerido or cuando.monitor and any(p.accion.papel == "medida" for p in plan.pasos):
        plan.modo = "cada"
        plan.intervalo = min(sugerido) if sugerido else 60
        return
    plan.modo = "una_vez"
