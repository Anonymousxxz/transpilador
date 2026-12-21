"""Conversación: lo que contesta la consola cuando se le habla en vez de mandarle algo.

Saludos, quién es, cómo está, chistes, qué significa una palabra de
programar... y la memoria de lo que la persona le enseña («me llamo Ana»,
«recuerda que la capital de Francia es París»).

Todo son reglas y textos escritos aquí: no hay ningún servicio detrás, ni
internet, ni nada que alguien pueda quitar. Por eso también dice la verdad
sobre lo que es (un programa) y sobre lo que no sabe.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from .normalizar import normalizar

__all__ = ["Conversacion", "Memoria", "Respuesta", "llano", "es_pregunta", "archivo_de_memoria"]

#: Variable de entorno para guardar la memoria en otro sitio (o en ninguno, si está vacía).
VARIABLE_MEMORIA = "TRANSPILADOR_MEMORIA"


def archivo_de_memoria() -> Optional[str]:
    """Dónde se guarda lo que la persona enseña: un archivo suyo, en su carpeta personal."""
    if VARIABLE_MEMORIA in os.environ:
        return os.environ[VARIABLE_MEMORIA] or None
    return os.path.join(os.path.expanduser("~"), ".transpilador_memoria.json")


def llano(texto: str) -> str:
    """La frase sin tildes, mayúsculas ni signos: ``"¿Quién eres?"`` → ``"quien eres"``."""
    sin_signos = re.sub(r"[¿?¡!.,;:«»\"'()…]+", " ", normalizar(texto))
    return " ".join(sin_signos.split())


_EMPIEZA_PREGUNTA = (
    "que", "quien", "quienes", "cual", "cuales", "cuanto", "cuanta", "cuantos", "cuantas",
    "donde", "adonde", "cuando", "como", "por que", "para que", "de que", "a que", "en que",
)


def es_pregunta(texto: str) -> bool:
    """True si la frase pregunta algo: lleva «?» o empieza por «qué», «quién», «cuánto»..."""
    if "?" in texto:
        return True
    n = llano(texto)
    return any(n == palabra or n.startswith(palabra + " ") for palabra in _EMPIEZA_PREGUNTA)


@dataclass
class Respuesta:
    """Lo que se contesta: unas líneas y, si hace falta, una nota en letra más apagada."""

    lineas: List[str] = field(default_factory=list)
    nota: str = ""
    codigo: int = 0


# ---------------------------------------------------------------------------
# La memoria: el nombre de la persona y lo que pide recordar
# ---------------------------------------------------------------------------

#: Palabras que no dicen de qué se habla (para comparar una pregunta con lo recordado).
_VACIAS = frozenset(
    """
    el la los las un una unos unas lo al del de en a con por para sobre entre y o u e que
    es son era eran fue fueron sera seran esta estan estaba estaban hay se me te mi mis tu tus su sus
    yo cual cuales quien quienes cuando donde como cuanto cuanta cuantos cuantas
    tengo tienes tiene tienen soy eres llama llamo llamas sabes dime dices recuerdas acuerdas
    muy mas ya si no
    """.split()
)

#: De «yo» a «tú»: lo que alguien cuenta de sí mismo se le dice de vuelta en segunda persona.
_A_SEGUNDA = {
    "mi": "tu", "mis": "tus", "mio": "tuyo", "mia": "tuya", "mios": "tuyos", "mias": "tuyas",
    "yo": "tú", "me": "te", "conmigo": "contigo", "soy": "eres", "tengo": "tienes", "estoy": "estás",
    "vivo": "vives", "quiero": "quieres", "puedo": "puedes", "se": "sabes", "prefiero": "prefieres",
    "odio": "odias", "necesito": "necesitas", "cumplo": "cumples", "mido": "mides", "peso": "pesas",
    "hablo": "hablas", "juego": "juegas", "naci": "naciste", "voy": "vas", "trabajo": "trabajas",
    "estudio": "estudias", "llamo": "llamas",
}
#: Estos solo cambian al principio («trabajo en casa»), no detrás de un artículo («mi trabajo»).
_SOLO_AL_PRINCIPIO = frozenset(["se", "trabajo", "estudio", "juego", "peso", "vivo", "hablo", "cumplo", "mido", "voy"])


def _en_segunda_persona(frase: str) -> str:
    """«mi cumpleaños es en mayo» → «tu cumpleaños es en mayo»; «tengo 30 años» → «tienes 30 años»."""
    palabras = frase.split()
    salida: List[str] = []
    for i, palabra in enumerate(palabras):
        limpia = palabra.strip(".,;:")
        clave = normalizar(limpia)
        cambio = _A_SEGUNDA.get(clave)
        if clave == "mi" and limpia.lower() == "mí":
            cambio = "ti"  # «a mí me gusta» → «a ti te gusta»
        elif clave == "se" and limpia.lower() != "sé":
            cambio = None  # «se llama Rex» no es «sé»
        elif clave in _SOLO_AL_PRINCIPIO and i > 0 and normalizar(palabras[i - 1]) not in ("yo", "y", "pero", "que"):
            cambio = None  # «mi trabajo», «el peso»: ahí no son verbos
        if cambio is None:
            salida.append(palabra)
            continue
        cambio = cambio.capitalize() if limpia[:1].isupper() else cambio
        salida.append(palabra.replace(limpia, cambio, 1))
    return " ".join(salida)


def _claves(texto: str) -> List[str]:
    """Las palabras que dicen de qué se habla, ya en segunda persona y sin tildes."""
    palabras = llano(_en_segunda_persona(texto)).split()
    return [p for p in palabras if p not in _VACIAS]


def _frase(texto: str) -> str:
    """Con mayúscula al principio y punto al final."""
    texto = " ".join(texto.split())
    if not texto:
        return texto
    texto = texto[0].upper() + texto[1:]
    return texto if texto[-1] in ".!?…" else texto + "."


class Memoria:
    """Lo que la persona ha enseñado: su nombre y las frases que pidió recordar.

    Se guarda en un archivo de texto suyo (``ruta``); sin ruta, solo dura
    mientras la consola esté abierta. Nada sale del ordenador.
    """

    def __init__(self, ruta: Optional[str] = None) -> None:
        self.ruta = ruta
        self.nombre = ""
        self.hechos: List[str] = []
        #: Lo que se ha aprendido a entender: la frase (como se dijo) → la orden que quiere decir.
        self.aprendido: Dict[str, str] = {}
        self._cargar()

    def _cargar(self) -> None:
        if not self.ruta:
            return
        try:
            with open(self.ruta, encoding="utf-8") as archivo:
                datos = json.load(archivo)
        except (OSError, ValueError):
            return
        if not isinstance(datos, dict):
            return
        nombre = datos.get("nombre", "")
        self.nombre = nombre if isinstance(nombre, str) else ""
        hechos = datos.get("hechos", [])
        if isinstance(hechos, list):
            self.hechos = [h for h in hechos if isinstance(h, str) and h.strip()]
        aprendido = datos.get("aprendido", {})
        if isinstance(aprendido, dict):
            for dicho, orden in aprendido.items():
                if isinstance(dicho, str) and isinstance(orden, str) and llano(dicho) and orden.strip():
                    self.aprender(dicho, orden)

    def guardar(self) -> bool:
        """Escribe la memoria en su archivo. False si no se ha podido (se sigue recordando mientras tanto)."""
        if not self.ruta:
            return True
        temporal = self.ruta + ".tmp"
        try:
            with open(temporal, "w", encoding="utf-8") as archivo:
                datos: Dict[str, Any] = {"nombre": self.nombre, "hechos": self.hechos}
                if self.aprendido:
                    datos["aprendido"] = self.aprendido
                json.dump(datos, archivo, ensure_ascii=False, indent=2)
                archivo.write("\n")
            os.replace(temporal, self.ruta)
        except OSError:
            return False
        return True

    def recordar(self, frase: str) -> bool:
        """Apunta una frase. False si ya estaba apuntada (dicha igual)."""
        frase = " ".join(frase.split()).rstrip(".")
        if not frase or any(llano(h) == llano(frase) for h in self.hechos):
            return False
        # Lo nuevo sustituye a lo que decía otra cosa de lo mismo («la capital de X es...»).
        sujeto = _sujeto(frase)
        if sujeto:
            self.hechos = [h for h in self.hechos if _sujeto(h) != sujeto]
        self.hechos.append(frase)
        return True

    def buscar(self, pregunta: str) -> List[str]:
        """Las frases recordadas que contestan a la pregunta (las que hablan de todo lo que pregunta)."""
        claves = set(_claves(pregunta))
        if not claves:
            return []
        encontradas: List[Tuple[int, str]] = []
        for hecho in self.hechos:
            del_hecho = set(_claves(hecho))
            if claves <= del_hecho:
                encontradas.append((len(del_hecho - claves), hecho))
        if not encontradas:
            return []
        menor = min(sobran for sobran, _ in encontradas)
        return [hecho for sobran, hecho in encontradas if sobran == menor]

    def olvidar(self, texto: str) -> List[str]:
        """Quita lo recordado que habla de eso. Devuelve lo que se ha olvidado."""
        claves = set(_claves(texto))
        if not claves:
            return []
        fuera = [h for h in self.hechos if claves <= set(_claves(h))]
        self.hechos = [h for h in self.hechos if h not in fuera]
        return fuera

    def aprender(self, dicho: str, orden: str) -> str:
        """Apunta que ``dicho`` quiere decir ``orden`` (si ya quería decir otra cosa, se cambia). Devuelve la frase apuntada."""
        dicho = " ".join(dicho.split()).strip(" ¿?¡!.,;:\"'«»“”")
        self.olvidar_frase(dicho)
        self.aprendido[dicho] = orden.strip()
        return dicho

    def aprendida(self, texto: str) -> Optional[str]:
        """La orden que quiere decir ``texto``, si se aprendió (da igual con tildes o sin ellas, o con signos)."""
        buscado = llano(texto)
        for dicho, orden in self.aprendido.items():
            if llano(dicho) == buscado:
                return orden
        return None

    def olvidar_frase(self, texto: str) -> Optional[Tuple[str, str]]:
        """Deja de entender ``texto`` como lo que se aprendió. Devuelve ``(frase, orden)``, o None si no se había aprendido."""
        buscado = llano(texto)
        for dicho in list(self.aprendido):
            if llano(dicho) == buscado:
                return dicho, self.aprendido.pop(dicho)
        return None

    def vaciar(self) -> None:
        self.nombre = ""
        self.hechos = []
        self.aprendido = {}


_RE_VERBO = re.compile(
    r"\s+(?:es|son|era|eran|fue|fueron|sera|seran|esta|estan|se llama|se llaman|vive en|viven en|tiene|tienen|"
    r"cumple|cumplen|mide|pesa|vale|cuesta|empieza|termina|acaba|queda|significa|quiere decir)\s+"
)


def _sujeto(frase: str) -> str:
    """De qué habla una frase recordada: lo que va antes de «es», «está», «se llama»..."""
    n = llano(_en_segunda_persona(frase))
    m = _RE_VERBO.search(" " + n + " ")
    if not m or m.start() == 0:
        return ""
    antes = (" " + n)[1 : m.start()]
    return " ".join(p for p in antes.split() if p not in ("el", "la", "los", "las"))


# ---------------------------------------------------------------------------
# Pequeño glosario de programar, para quien empieza
# ---------------------------------------------------------------------------

#: término → (otros nombres, explicación, frase para probar)
_GLOSARIO: Tuple[Tuple[str, Tuple[str, ...], str, str], ...] = (
    ("variable", ("variables",),
     "Una variable es un nombre que guarda un valor para usarlo después. Tú eliges el nombre.",
     "edad vale 20   y luego   muestra edad más 1"),
    ("valor", ("valores", "dato", "datos"),
     "Un valor es un dato concreto: un número (20), un texto (hola), verdadero o falso, una lista...",
     "muestra 20 más 5"),
    ("lista", ("listas", "array", "arreglo", "vector"),
     "Una lista guarda varias cosas en orden, bajo un solo nombre. Puedes añadir, quitar, ordenar o recorrerla.",
     "compra vale pan, leche y huevos   y luego   muestra el primero de compra"),
    ("diccionario", ("diccionarios", "ficha", "fichas", "mapa"),
     "Un diccionario (o ficha) guarda datos con nombre: de una persona, su edad, su ciudad...",
     "persona vale una ficha con nombre Ana y edad 30   y luego   muestra la edad de persona"),
    ("texto", ("textos", "cadena", "cadenas", "string", "frase"),
     "Un texto es una ristra de letras: una palabra, una frase... Se puede medir, cortar, pasar a mayúsculas, buscar dentro...",
     "muestra hola en mayúsculas"),
    ("numero", ("numeros", "entero", "enteros", "decimal", "decimales"),
     "Hay números enteros (7) y con decimales (3,5). Con ellos se hacen cuentas: más, menos, por, entre, elevado a...",
     "muestra 7 por 6"),
    ("booleano", ("booleanos", "verdadero", "falso", "verdadero o falso"),
     "Verdadero o falso: lo que sale al comparar. Sirve para decidir qué hacer.",
     "¿7 es mayor que 5?"),
    ("condicion", ("condiciones", "si", "condicional", "if"),
     "Una condición decide si algo se hace o no: «si pasa esto, haz aquello; si no, lo otro».",
     "si 7 es mayor que 5 muestra sí si no muestra no"),
    ("bucle", ("bucles", "repetir", "repeticion", "ciclo", "ciclos", "loop", "for", "while"),
     "Un bucle repite unas órdenes varias veces: un número de veces, por cada cosa de una lista o mientras pase algo.",
     "repite 3 veces muestra hola      o      para cada n de 1 a 5 muestra n"),
    ("funcion", ("funciones", "subprograma", "procedimiento"),
     "Una función es un trozo de programa con nombre: lo escribes una vez y lo usas las veces que quieras, con datos distintos.",
     "función saludar con nombre: muestra hola nombre      y luego      saluda a Ana"),
    ("parametro", ("parametros", "argumento", "argumentos"),
     "Los datos que se le dan a una función para que trabaje: en «saluda a Ana», el dato es Ana.",
     "función doble con n: devuelve n por 2      y luego      muestra doble de 4"),
    ("devolver", ("devuelve", "return", "resultado"),
     "Devolver es lo que hace una función al acabar: entrega un resultado que se puede guardar o usar en otra cuenta.",
     "función doble con n: devuelve n por 2"),
    ("programa", ("programas", "script", "aplicacion", "app"),
     "Un programa es una lista de órdenes que el ordenador sigue de arriba abajo. Aquí se escriben en español, en un archivo acabado en .es.",
     "ejecuta juego.es"),
    ("programar", ("programacion", "codificar", "desarrollar"),
     "Programar es explicarle al ordenador, paso a paso y sin ambigüedades, lo que tiene que hacer. Lo difícil no es el idioma, es pensar los pasos: y eso se aprende practicando.",
     "tutorial"),
    ("algoritmo", ("algoritmos",),
     "Un algoritmo es la receta: los pasos, en orden, para resolver un problema. El programa es esa receta escrita para el ordenador.",
     "para cada n de 1 a 10 si n es par muestra n"),
    ("codigo", ("codigo fuente",),
     "El código es el texto de un programa. Aquí tu código es español; por dentro se convierte a Python, pero eso no hace falta verlo.",
     "muestra hola"),
    ("error", ("errores", "fallo", "fallos", "bug", "bugs"),
     "Un error es algo que el ordenador no puede hacer tal como se le ha dicho (dividir entre cero, usar un nombre que no existe...). No rompe nada: se lee lo que dice, se corrige y se vuelve a probar.",
     "muestra 1 entre 0"),
    ("comentario", ("comentarios", "nota", "notas"),
     "Un comentario es una nota para las personas dentro de un programa: el ordenador se la salta.",
     "nota: esto es solo para acordarme"),
    ("archivo", ("archivos", "fichero", "ficheros", "documento"),
     "Un archivo guarda información en el disco con un nombre (notas.txt). Se puede crear, leer, escribir, copiar o borrar.",
     "escribe hola en el archivo notas.txt   y luego   muestra el contenido de notas.txt"),
    ("carpeta", ("carpetas", "directorio", "directorios"),
     "Una carpeta agrupa archivos (y otras carpetas) en el disco.",
     "lista los archivos"),
    ("clase", ("clases", "molde"),
     "Una clase es un molde para crear objetos parecidos: dice qué datos tienen y qué saben hacer.",
     "clase Perro con nombre: sabe ladrar: muestra guau"),
    ("objeto", ("objetos", "instancia"),
     "Un objeto es una cosa hecha con el molde de una clase: tiene sus propios datos y sabe hacer lo que diga su clase.",
     "rex es un Perro llamado Rex"),
    ("metodo", ("metodos",),
     "Un método es una función que pertenece a un objeto: lo que ese objeto sabe hacer.",
     "rex ladra"),
    ("modulo", ("modulos", "libreria", "librerias", "biblioteca", "bibliotecas"),
     "Un módulo es un archivo con funciones ya hechas que otro programa puede usar, para no repetirlas.",
     "usa el archivo utilidades.es"),
    ("python", (),
     "Python es un lenguaje de programación muy usado. Es en lo que se convierte, por dentro, lo que escribes aquí en español.",
     "muestra hola"),
    ("transpilador", ("transpilar", "traductor"),
     "Un transpilador convierte un programa escrito de una manera en el mismo programa escrito de otra. Este convierte español en Python y lo ejecuta.",
     "muestra hola"),
    ("consola", ("terminal", "linea de comandos"),
     "La consola es este sitio donde escribes una frase, pulsas Intro y el ordenador contesta.",
     "ayuda"),
    ("posicion", ("posiciones", "indice", "indices"),
     "La posición es el lugar que ocupa algo en una lista o en un texto. Aquí se cuenta como las personas: el primero es el 1.",
     "muestra el elemento 2 de [10, 20, 30]"),
    ("azar", ("aleatorio", "aleatoria", "random", "suerte"),
     "El azar deja que el ordenador elija sin que se sepa antes qué saldrá: tirar un dado, barajar, elegir uno...",
     "tira un dado"),
    ("sangria", ("indentacion", "tabulacion"),
     "La sangría son los espacios al principio de una línea: lo que va más a la derecha está dentro del bloque de arriba (de un «si», de un bucle...).",
     "ayuda bloques"),
    ("bloque", ("bloques",),
     "Un bloque son las órdenes que van dentro de otra: lo que se repite en un bucle, lo que se hace si se cumple una condición... Se acaba con «fin» o con una línea vacía.",
     "repite 2 veces:"),
)

_TERMINOS: Dict[str, Tuple[str, str, str]] = {}
for _termino, _otros, _explicacion, _prueba in _GLOSARIO:
    for _nombre in (_termino,) + _otros:
        _TERMINOS.setdefault(_nombre, (_termino, _explicacion, _prueba))

_RE_QUE_ES = re.compile(
    r"(?:y )?(?:que (?:es|son|significa|quiere decir|era)|para que (?:sirve|sirven|vale)|definicion de|define|"
    r"explicame(?: que (?:es|son))?|explica(?: que (?:es|son))?|que es eso de|que es lo de)"
    r"(?: (?:un|una|unos|unas|el|la|los|las|eso de|lo de))? (?P<termino>.+)"
)


# ---------------------------------------------------------------------------
# Hablar por hablar
# ---------------------------------------------------------------------------

_VOCATIVO = r"(?: (?:transpilador|amigo|amiga|maquina|ordenador|compañero|companero|tio|colega|majo|guapo|chato))?"

_CHISTES = (
    "—¿Cuántos programadores hacen falta para cambiar una bombilla?\n—Ninguno: eso es un problema de la bombilla, no del programa.",
    "Hay 10 clases de personas: las que entienden el binario y las que no.",
    "Un bit le dice a otro: «¿Quedamos a las ocho?». Y el otro: «Vale, y hacemos un byte».",
    "—¿Qué hace un programador en la playa?\n—Nada: es su única función.",
    "Le dicen a un programador: «Compra una barra de pan y, si hay huevos, trae seis». Volvió con seis barras de pan: «Había huevos».",
    "—¡Camarero, hay un bucle en mi sopa!\n—¡Camarero, hay un bucle en mi sopa!\n—¡Camarero, hay un bucle en mi sopa!...",
    "¿Qué le dice una variable a otra? «No me cambies, que valgo mucho».",
    "Mi programa no tiene errores: tiene funciones sorpresa.",
    "Programar es fácil: solo hay que decirle al ordenador exactamente lo que quieres. Lo difícil es saber lo que quieres.",
)

#: clave → (expresión regular sobre la frase llana, respuestas que se van turnando)
_CHARLA: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    (
        "estado",
        r"(?:hola |buenas |oye |y )?(?:como estas|que tal estas|como te va|como andas|que tal todo|como va todo|como va eso|"
        r"que tal te va|como te encuentras|que tal|como lo llevas|todo bien|que tal va|que tal va todo|como te sientes|"
        r"como estas hoy|que tal estas hoy|y tu|y tu que tal|y tu como estas)" + _VOCATIVO,
        (
            "Bien, gracias: con todo en orden y listo para trabajar. ¿Qué necesitas?",
            "Funcionando sin problemas. Soy un programa, así que no me canso. ¿En qué te ayudo?",
            "Todo en su sitio por aquí. Dime qué hacemos.",
        ),
    ),
    (
        "gracias",
        r"(?:(?:muchas|muchisimas|mil|un millon de) )?gracias(?: por (?:todo|tu ayuda|la ayuda|ayudarme))?(?: de verdad)?"
        + _VOCATIVO + r"|te lo agradezco(?: mucho)?|muy amable|se agradece|gracias gracias",
        ("¡De nada{coma_nombre}!", "A ti. Para eso estoy.", "No hay de qué. ¿Seguimos?"),
    ),
    (
        "acuerdo",
        r"vale|ok|okay|okey|oki|de acuerdo|entendido|comprendido|claro|ya veo|ah vale|ah ok|ah|aja|ya|bien|muy bien|genial|"
        r"perfecto|estupendo|fantastico|maravilloso|guay|mola|que bien|increible|impresionante|bravo|ole|eso es|exacto|"
        r"correcto|asi es|vale gracias|ok gracias|vale vale|bueno|pues vale|pues muy bien|de lujo|que guay|como mola",
        ("Perfecto. ¿Qué más hacemos?", "¡Bien! Dime lo siguiente.", "Vale. Cuando quieras seguimos."),
    ),
    (
        "si",
        r"si|sip|sep|claro que si|por supuesto|desde luego|afirmativo|si si|si claro|si por favor|venga|dale|adelante",
        ("¿Sí a qué? Ahora mismo no te había preguntado nada. Dime qué quieres que haga.",),
    ),
    (
        "no",
        r"no|nop|nope|que va|para nada|tampoco|nada|ninguno|ninguna|da igual|no importa|dejalo|olvidalo|no gracias|"
        r"no hace falta|mejor no|no no|nada mas|eso es todo|ya esta|ya esta todo|nada nada",
        ("De acuerdo, no hago nada. Aquí estoy cuando quieras.",),
    ),
    (
        "identidad",
        r"(?:y tu )?(?:quien eres|que eres|que cosa eres|quien eres tu|que eres tu|que eres exactamente|presentate|"
        r"quien es transpilador|que es el transpilador|que es transpilador|que es esto|que programa es este|"
        r"con quien hablo|con quien estoy hablando|quien me habla|que eres en realidad|hablame de ti|cuentame de ti|"
        r"cuentame algo de ti|cuentame algo sobre ti|dime quien eres|dime que eres)",
        (
            "Soy el Transpilador: un programa que entiende órdenes y preguntas en español, las convierte en un "
            "programa y lo ejecuta en tu ordenador. También creo programas de Python: «créame un programa que...».\n"
            "No soy una persona. Soy una inteligencia artificial propia, hecha solo con código: todo lo que sé son "
            "reglas escritas en mi propio código y lo que tú me enseñas. No uso modelos ni servicios de nadie; por "
            "eso funciono sin internet, sin depender de nadie, y con la misma frase hago siempre lo mismo.",
        ),
    ),
    (
        "nombre_propio",
        r"como te llamas|cual es tu nombre|tienes nombre|tu nombre|como te puedo llamar|como te llamo|como quieres que te llame|"
        r"y tu como te llamas|dime tu nombre|como se llama esto",
        ("Me llamo Transpilador.{y_tu}",),
    ),
    (
        "ia",
        r"(?:tu )?eres (?:una |un )?(?:ia|inteligencia artificial|robot|bot|chatbot|chatgpt|gpt|claude|alexa|siri|gemini|"
        r"copilot|red neuronal|modelo de lenguaje|llm)(?: o que| de verdad| o no)?|usas (?:ia|inteligencia artificial|chatgpt|una ia)|"
        r"llevas (?:ia|inteligencia artificial|una ia) dentro|tienes (?:ia|inteligencia artificial)|eres como chatgpt|"
        r"eres inteligente|eres listo|eres lista|eres muy listo|piensas|puedes pensar|sabes pensar|aprendes|puedes aprender|"
        r"aprendes solo|eres consciente|tienes conciencia|tienes cerebro",
        (
            "Soy una inteligencia artificial propia, hecha solo con código: muchísimas reglas de español escritas a "
            "mano. No soy un modelo de lenguaje como los de internet: no me invento las cosas ni pienso por mi cuenta.\n"
            "Entiendo lo que me pides aunque lo digas de varias maneras, creo programas de Python («créame un "
            "programa que...») y aprendo lo que me enseñas («cuando diga buenos días, haz muestra la hora», o "
            "«apréndelo» después de decírmelo de otra manera).\n"
            "Lo bueno de ser así: no necesito internet ni ningún servicio, nadie puede apagarme desde fuera, y lo que "
            "entiendo hoy lo entenderé igual mañana.",
        ),
    ),
    (
        "programa",
        r"(?:tu )?eres (?:una |un )?(?:programa|maquina|ordenador|computadora|software|aplicacion|app)(?: o que| de ordenador| o no)?",
        ("Sí: soy un programa. Entiendo español y lo convierto en órdenes para tu ordenador.",),
    ),
    (
        "humano",
        r"(?:tu )?eres (?:un |una )?(?:humano|humana|persona|real|de verdad|alguien|ser vivo|ser humano|hombre|mujer|chico|chica|"
        r"hombre o mujer|chico o chica|de carne y hueso)(?: de verdad| o que| o no| o una maquina| o un robot)?|estas vivo|"
        r"estas viva|hay alguien ahi|hay alguien|hay una persona detras|hay alguien detras|hablo con una persona|"
        r"estoy hablando con una persona",
        ("No, soy un programa. Aquí no hay nadie más que tú y tu ordenador; pero puedes hablarme en español normal.",),
    ),
    (
        "creador",
        r"quien te (?:ha hecho|hizo|creo|ha creado|programo|ha programado|invento|fabrico|diseno|escribio|ha escrito)|"
        r"quien es tu (?:creador|creadora|autor|autora|dueno|duena|padre|madre|jefe|programador)|de donde (?:vienes|has salido|sales)|"
        r"como te hicieron|como estas hecho|con que estas hecho|de que estas hecho|en que (?:lenguaje )?estas (?:hecho|escrito|programado)|"
        r"como funcionas|como lo haces|como me entiendes|como sabes (?:eso|tanto|lo que digo)|como es que me entiendes|"
        r"como funciona esto|como funciona el transpilador|que hay dentro de ti|que tienes dentro|como piensas",
        (
            "Estoy escrito en Python, línea a línea. Cuando me dices algo, busco tu frase en mi diccionario de español "
            "(miles de maneras de decir las cosas), la convierto en un programa y lo ejecuto aquí mismo.\n"
            "No adivino: si una frase no se parece a nada de lo que conozco, te lo digo y te propongo otra manera.",
        ),
    ),
    (
        "edad",
        r"cuantos anos tienes|que edad tienes|cuando naciste|eres viejo|eres joven|cual es tu edad|cuando es tu cumpleanos|"
        r"cuando cumples anos|que version eres|cual es tu version|que version tienes|version",
        ("Los programas no cumplimos años. Lo que tengo es versión: la {version}.",),
    ),
    (
        "lugar",
        r"donde vives|donde estas|de donde eres|donde te encuentras|en que pais vives|donde esta tu casa|donde te guardas|"
        r"estas en la nube|vives en la nube|estas en internet",
        (
            "Vivo en este ordenador, en la carpeta donde me instalaron. No estoy en ninguna nube: lo que hacemos se queda aquí.",
        ),
    ),
    (
        "internet",
        r"(?:usas|necesitas|tienes|te conectas a|estas conectado a|dependes de|funcionas sin|funcionas con|tiras de|vas con)"
        r"(?: el| la| de| una| un| alguna| algun)? (?:internet|red|api|apis|nube|servidores|servidor|wifi|conexion|servicio|servicios)"
        r"(?: para funcionar| externa| externo| de fuera)?|estas conectado|tienes conexion|funcionas sin conexion|me espias|"
        r"guardas mis datos|a donde van mis datos|donde van mis datos|es privado|esto es privado|es seguro hablar contigo|"
        r"me escuchas|alguien lee esto|alguien ve lo que escribo|mandas mis datos a alguien|que haces con mis datos|"
        r"te pueden apagar|te pueden quitar|vas a dejar de funcionar|dependes de alguien|dependes de algo",
        (
            "No dependo de internet ni de ningún servicio: todo lo que entiendo y hago sale de mi propio código, aquí, "
            "en tu ordenador. Nadie puede quitarme nada desde fuera.\n"
            "Solo salgo a la red si tú me lo pides expresamente (por ejemplo, «descarga la página...»). Y lo que me "
            "enseñas se guarda en un archivo tuyo, en tu carpeta personal: no se manda a ningún sitio.",
        ),
    ),
    (
        "sentimientos",
        r"tienes sentimientos|sientes algo|puedes sentir|suenas|duermes|te cansas|te aburres|estas triste|estas contento|"
        r"estas contenta|eres feliz|tienes miedo|te duele algo|tienes hambre|comes|tienes amigos|tienes familia|tienes novia|"
        r"tienes novio|tienes hijos|tienes vida|me quieres|te gusto|te caigo bien|somos amigos|quieres ser mi amigo|"
        r"quieres ser mi amiga|eres mi amigo|tienes alma|te enfadas|estas enfadado|te molesta|te importo|que sientes|"
        r"te gusta (?:tu trabajo|ayudar|esto)|que te gusta|cual es tu color favorito|cual es tu comida favorita",
        (
            "No tengo sentimientos ni gustos: soy un programa y sigo reglas. Pero están escritas para ayudarte y "
            "tratarte bien, así que cuenta conmigo.",
        ),
    ),
    (
        "elogio",
        r"te quiero(?: mucho)?|me caes (?:muy )?bien|me gustas|(?:tu )?eres (?:muy |super |tan )?(?:genial|increible|el mejor|la mejor|"
        r"bueno|buena|buenisimo|listo|lista|listisimo|un crack|una crack|una maquina|fantastico|maravilloso|estupendo|majo|maja|"
        r"simpatico|simpatica|guay|la leche|la cana|util|un amor|un sol|un genio|grande|el amo)|buen trabajo|bien hecho|"
        r"muy bien hecho|que listo(?: eres)?|que bien(?: lo haces| funcionas)?|asi me gusta|me encanta|me encantas|"
        r"que bueno(?: eres)?|que maravilla|que pasada|esto mola|como mola esto|funcionas (?:muy )?bien|lo haces (?:muy )?bien|"
        r"me gusta(?: mucho)?|me gusta como funcionas|enhorabuena|felicidades",
        (
            "¡Gracias! Así da gusto trabajar.",
            "¡Qué bien! Me alegra ser útil.",
            "Gracias. Lo hacemos entre los dos: tú lo dices y yo lo hago.",
        ),
    ),
    (
        "queja",
        r"(?:tu )?eres (?:muy |un poco |bastante |tan )?(?:tonto|tonta|idiota|estupido|estupida|inutil|malo|mala|malisimo|un desastre|"
        r"lento|lenta|pesado|pesada|una porqueria|una basura|una mierda|imbecil|bobo|boba|torpe|burro|feo|fea|horrible|lo peor|"
        r"un inutil|un tonto|una patata|cortito|corto|limitado)|no sirves(?: para nada)?|no vales(?: para nada)?|"
        r"no (?:me )?entiendes(?: nada)?|no te enteras(?: de nada)?|que malo(?: eres)?|que tonto(?: eres)?|"
        r"vaya (?:basura|porqueria|mierda|desastre|birria)|te odio|callate|tonto|tonta|idiota|estupido|inutil|no funcionas|"
        r"estas roto|que desastre|no haces nada bien|no sabes nada|no tienes ni idea|eres peor que (?:chatgpt|una ia|nada)|"
        r"esto no funciona|esto no va|no va|no funciona|esto es una (?:basura|porqueria|mierda)|menuda (?:basura|porqueria|mierda)|"
        r"que asco|mierda|joder|jolin|jolines|vaya|maldita sea|me rindo|me desespero|me desesperas",
        (
            "Vaya, siento no haberlo hecho bien. Dímelo de otra manera, más corto, y lo intento de nuevo.",
            "Puede que no te haya entendido: no adivino, sigo reglas. Prueba a decirlo paso a paso, o pregúntame «cómo...» "
            "y te digo cómo se dice.",
        ),
    ),
    (
        "disculpa",
        r"perdon|perdona|perdoname|lo siento(?: mucho)?|disculpa|disculpame|lo lamento|fallo mio|culpa mia|me he equivocado|"
        r"me equivoque|ups|uy|vaya me he equivocado|no queria|sin querer|ha sido sin querer",
        ("No pasa nada. Seguimos cuando quieras.", "Tranquilo: aquí no se rompe nada por probar."),
    ),
    (
        "risa",
        r"(?:ja|je|ji|jo|ha){2,}|jaja+|jeje+|jiji+|lol|xd+|que gracia|que risa|muy bueno|buenisimo|me parto|que gracioso|"
        r"eres gracioso|eres muy gracioso|ja ja(?: ja)*|que chiste mas (?:malo|bueno)|que malo|malisimo",
        ("¡Me alegra que te haga gracia!", "Ja, ja. ¿Otro chiste o seguimos?"),
    ),
    (
        "capacidades",
        r"que (?:puedes|sabes) hacer(?: por mi| tu)?|para que sirves|que haces|que haces tu|en que (?:me )?puedes ayudar|"
        r"que se te da bien|que mas (?:sabes|puedes) hacer|que cosas (?:sabes|puedes) hacer|como (?:me )?puedes ayudar|"
        r"que (?:te )?puedo (?:pedir|preguntar|decir|pedirte|preguntarte|decirte)|cuales son tus funciones|sirves para algo|"
        r"que sabes|de que sabes|que mas sabes|que otras cosas sabes|en que eres bueno|que puedo hacer contigo|"
        r"para que vales|que puedes hacer",
        (
            "Puedo hacer cuentas (¿cuánto es el 15% de 80?), contestar preguntas (¿es 17 primo?, ¿qué día es hoy?, "
            "5 millas en kilómetros), guardar cosas y acordarme (total vale 5), trabajar con listas, textos, fechas, "
            "archivos y carpetas, y escribir contigo programas enteros.\n"
            "También recuerdo lo que me enseñes (recuerda que...), repito o deshago lo último y te explico qué es un "
            "bucle o una variable.",
        ),
    ),
    (
        "perdido",
        r"no (?:lo |te )?entiendo(?: nada)?|no (?:lo )?comprendo|no se que (?:hacer|decir|escribir|poner|pedirte|preguntar)|"
        r"estoy perdido|estoy perdida|me he perdido|no se como (?:empezar|seguir|se hace|va esto|funciona esto)|"
        r"por donde empiezo|como empiezo|como se empieza|que hago(?: ahora)?|y ahora que|y ahora|no se|no lo se|ni idea|"
        r"esto es (?:muy )?dificil|que dificil|es muy dificil|no me sale|no me aclaro|que lio|estoy hecho un lio|"
        r"estoy hecha un lio|como va esto|como se usa esto|como se usa|que tengo que hacer|que escribo|que pongo|"
        r"que te digo|que puedo escribir|nunca he programado|no se programar|soy nuevo|soy nueva|soy principiante|"
        r"quiero aprender a programar|ensename a programar|quiero programar|puedo aprender|me ensenas",
        (
            "Vamos poco a poco. Dime con tus palabras qué quieres conseguir, o prueba una de estas frases:\n"
            "  muestra hola\n"
            "  ¿cuánto es 12 por 12?\n"
            "  edad vale 20\n"
            "Y si quieres aprender desde cero, escribe: tutorial",
        ),
    ),
    (
        "jugar",
        r"estoy aburrido|estoy aburrida|me aburro|que aburrimiento|aburrido|aburrida|jugamos|juguemos|quiero jugar|"
        r"vamos a jugar|a que jugamos|sabes jugar|juega conmigo|un juego|sabes algun juego|tienes juegos|entretenme|"
        r"divierteme|haz algo divertido|sorprendeme|haz algo",
        (
            "¿Jugamos? Prueba una de estas:\n"
            "  tira un dado\n"
            "  cara o cruz\n"
            "  elige uno entre pizza, pasta y arroz\n"
            "  un número al azar entre 1 y 100\n"
            "O pídeme un chiste. Y si te animas, escribimos un juego entre los dos: el tutorial te enseña cómo.",
        ),
    ),
    (
        "animo_bajo",
        r"estoy (?:muy |un poco |algo )?(?:triste|mal|cansado|cansada|agobiado|agobiada|estresado|estresada|fatal|nervioso|"
        r"nerviosa|enfadado|enfadada|solo|sola|deprimido|deprimida|harto|harta|preocupado|preocupada)|tengo sueno|"
        r"que mal dia|he tenido un mal dia|vaya dia|no estoy bien|me siento (?:mal|solo|sola|triste)",
        (
            "Vaya, lo siento. No soy una persona, pero aquí estoy para lo que necesites. A veces ayuda hacer algo "
            "pequeño que salga bien: ¿probamos algo sencillo, o te cuento un chiste?",
        ),
    ),
    (
        "animo_alto",
        r"estoy (?:muy |super )?(?:bien|contento|contenta|feliz|genial|de lujo|estupendamente|fenomenal|animado|animada)|"
        r"muy bien gracias|bien gracias|bien y tu|yo bien|yo muy bien|todo bien gracias|genial gracias|bien bien",
        ("¡Me alegro! ¿Qué hacemos?",),
    ),
    (
        "saludo_tiempo",
        r"(?:hola )?(?:buenos dias|buen dia|buenas tardes|buenas noches)" + _VOCATIVO,
        ("{saludo_dicho} ¿Qué hacemos?",),
    ),
    (
        "saludo",
        r"(?:hola|holi|hola hola|buenas|hey|ey|oye|saludos|que hay|que pasa|hola buenas|hola de nuevo|hola otra vez|"
        r"ya estoy aqui|he vuelto|estoy aqui|aqui estoy|holaa+|buenass+|hello|hi|alo|que onda|que hubo|epa)"
        + _VOCATIVO + r"(?: (?:a todos|que tal|como estas))?",
        (
            "¡Hola{coma_nombre}! Dime qué quieres que haga, por ejemplo: muestra hola",
            "¡Hola otra vez{coma_nombre}! ¿Qué necesitas?",
            "¡Buenas{coma_nombre}! Aquí sigo, listo para lo que quieras.",
        ),
    ),
)

_RE_CHISTE = re.compile(
    r"(?:(?:cuenta|cuentame|dime|di|sabes|te sabes|conoces|quiero|echa|suelta|hazme|venga|a ver)(?: me)?"
    r"(?: un| algun| otro| el| unos| algunos)? ?(?:chiste|chistes)|un chiste|otro chiste|chiste|chistes|mas chistes|"
    r"hazme reir|algo gracioso|di algo gracioso|cuentame algo gracioso|cuenta algo gracioso|hazme gracia|otro mas)"
    r"(?: de programadores| de informaticos| de ordenadores| malo| bueno| corto| nuevo)?(?: por favor| porfa)?"
)

_CHARLA_COMPILADA = tuple((clave, re.compile(patron), respuestas) for clave, patron, respuestas in _CHARLA)

# Los patrones de la memoria se casan con la frase sin tildes ni mayúsculas
# (misma longitud que la original: así el nombre o lo recordado se recortan
# de lo que la persona escribió, con sus mayúsculas y tildes).
_RE_ME_LLAMO = re.compile(
    r"(?:(?:hola|buenas|oye)[ ,]+)?(?:me llamo|mi nombre es|llamame|puedes llamarme|me puedes llamar|me llaman|"
    r"me dicen|yo soy|yo me llamo)\s+(?P<nombre>[^,.;:!?¿¡]+?)(?:\s+y\s+(?P<resto>[^.;:!?¿¡]+))?"
)
_RE_SOY = re.compile(r"soy\s+(?P<nombre>[^\s,.;:!?¿¡]+(?:\s+[^\s,.;:!?¿¡]+)?)")
_NO_ES_NOMBRE = frozenset(
    """yo tu nuevo nueva programador programadora principiante estudiante profesor profesora un una el la de
    muy mas tan bastante algo poco feliz tonto tonta listo lista bueno buena malo mala""".split()
)

_RE_COMO_ME_LLAMO = re.compile(
    r"como me llamo(?: yo)?|cual es mi nombre|sabes (?:como me llamo|mi nombre|quien soy|ya mi nombre)|quien soy(?: yo)?|"
    r"te acuerdas de mi(?: nombre)?|recuerdas mi nombre|me conoces|como me llamaba|sabes quien soy|te acuerdas de como me llamo|"
    r"recuerdas como me llamo|como dije que me llamaba|mi nombre"
)

_RE_RECUERDA = re.compile(
    r"(?:por favor[ ,]+)?(?:recuerda|acuerdate de|apunta|anota|aprende|aprendete|memoriza|no olvides|no te olvides de|"
    r"ten en cuenta|que sepas|quiero que sepas|quiero que recuerdes|te cuento|para que lo sepas|sabias|guardate|recuerdame)"
    r"(?:\s+que\s+|\s*:\s*)(?P<hecho>.+)"
)

_RE_QUE_RECUERDAS = re.compile(
    r"que recuerdas(?: de mi| sobre mi)?|que sabes (?:de|sobre) mi|que te he ensenado|que has aprendido|que te he dicho|"
    r"que tienes apuntado|que tienes en (?:la|tu) memoria|que te he contado|(?:muestra|muestrame|dime|ensename) lo que "
    r"(?:recuerdas|sabes de mi|has aprendido|te he ensenado)|tu memoria|recuerdos|tus recuerdos|"
    r"de que te acuerdas|que sabes ya|que hay en tu memoria|lo que recuerdas|que has apuntado|que has memorizado"
)

_RE_OLVIDA_TODO = re.compile(
    r"(?:olvida|olvidalo|olvidate de|borra|vacia|limpia)(?: lo)? ?(?:todo|todo lo que sabes|todo lo que te he dicho|"
    r"todo lo que te he ensenado|todo lo que recuerdas|todo lo que sabes de mi|tu memoria|la memoria|lo que recuerdas|"
    r"tus recuerdos|todo lo aprendido)"
)
_RE_OLVIDA_NOMBRE = re.compile(r"(?:olvida|olvidate de|borra) (?:mi nombre|como me llamo|quien soy)")
_RE_OLVIDA = re.compile(
    r"(?:olvida que|olvida lo de que|olvida lo del|olvida lo de|olvidate de que|olvidate de lo de|olvidate de|"
    r"ya no recuerdes que|deja de recordar que|deja de recordar lo de|borra de tu memoria que|borra de tu memoria lo de|"
    r"borra de tu memoria)\s+(?P<que>.+)"
)

_NO_GUARDADO = "(No he podido guardarlo en el disco: lo recordaré mientras esto siga abierto.)"


def _recortar(texto: str) -> str:
    """Sin los signos de abrir ni de cerrar la frase («¿», «¡», «?», «!», «.»)."""
    return texto.strip().lstrip("¿¡ ").rstrip("?!. ")


class Conversacion:
    """Contesta cuando se habla por hablar, y recuerda lo que se le enseña.

    :param memoria: dónde se apunta el nombre y lo que se pide recordar.
    :param version: la versión del programa (para «¿cuántos años tienes?»).
    :param confirmar: función que pregunta «¿seguro?» y devuelve True o False.
    """

    def __init__(
        self,
        memoria: Optional[Memoria] = None,
        version: str = "",
        confirmar: Optional[Callable[[str], bool]] = None,
    ) -> None:
        self.memoria = memoria if memoria is not None else Memoria(None)
        self.version = version
        self._confirmar = confirmar
        self._turnos: Dict[str, int] = {}
        #: De qué fue lo último que se contestó (para «otro», después de un chiste).
        self.ultima = ""

    # ------------------------------------------------------------------
    def _elegir(self, clave: str, opciones: Sequence[str]) -> str:
        turno = self._turnos.get(clave, 0)
        self._turnos[clave] = turno + 1
        return opciones[turno % len(opciones)]

    def _rellenar(self, texto: str, dicho: str) -> str:
        nombre = self.memoria.nombre
        coma_nombre = ", %s" % nombre if nombre else ""
        saludo = "¡Hola"
        n = llano(dicho)
        for clave, forma in (("buenos dias", "¡Buenos días"), ("buen dia", "¡Buenos días"),
                             ("buenas tardes", "¡Buenas tardes"), ("buenas noches", "¡Buenas noches")):
            if clave in n:
                saludo = forma
        return (
            texto.replace("{coma_nombre}", coma_nombre)
            .replace("{saludo_dicho}", saludo + coma_nombre + "!")
            .replace("{version}", self.version or "que ves al abrirme")
            .replace(
                "{y_tu}",
                " Y tú eres %s, que me acuerdo." % nombre if nombre else " ¿Y tú? Dime «me llamo...» y me acordaré.",
            )
        )

    # ------------------------------------------------------------------
    def contestar(self, texto: str, nombres_propios: Sequence[str] = ()) -> Optional[Respuesta]:
        """La respuesta a lo dicho, si es conversación (None si es cosa del programa).

        ``nombres_propios`` son las variables de la persona: si pregunta
        por una de ellas, la respuesta está en su programa, no aquí.
        """
        n = llano(texto)
        if not n:
            return None
        respuesta = self._memoria(texto, n, nombres_propios)
        if respuesta is not None:
            self.ultima = "memoria"
            return respuesta
        if _RE_CHISTE.fullmatch(n) or (self.ultima == "chiste" and n in ("otro", "otro mas", "mas", "otra", "otro por favor")):
            self.ultima = "chiste"
            return Respuesta(self._elegir("chiste", _CHISTES).split("\n"))
        charla = _CHARLA_COMPILADA
        if self.ultima == "chiste":  # «qué malo», después de un chiste, es reírse
            charla = tuple(sorted(_CHARLA_COMPILADA, key=lambda entrada: entrada[0] != "risa"))
        for clave, patron, opciones in charla:
            if patron.fullmatch(n):
                self.ultima = clave
                dicho = self._rellenar(self._elegir(clave, opciones), texto)
                nota = ""
                if clave == "saludo" and self._turnos.get(clave, 0) == 1:
                    nota = "Escribe «ayuda» para ver más ejemplos o «tutorial» para aprender paso a paso."
                elif clave == "capacidades":
                    nota = "Escribe «ayuda» para ver todos los temas, o «tutorial» para aprender paso a paso."
                return Respuesta(dicho.split("\n"), nota)
        glosario = self.explicar(n, nombres_propios)
        if glosario is not None:
            self.ultima = "glosario"
            return glosario
        return None

    # ------------------------------------------------------------------
    def explicar(self, n: str, nombres_propios: Sequence[str] = ()) -> Optional[Respuesta]:
        """«¿qué es un bucle?»: la explicación de una palabra de programar (None si no es eso)."""
        m = _RE_QUE_ES.fullmatch(n)
        if not m:
            return None
        termino = m.group("termino").strip()
        for articulo in ("un ", "una ", "el ", "la ", "los ", "las ", "unos ", "unas "):
            if termino.startswith(articulo):
                termino = termino[len(articulo):]
        termino = re.sub(r" (?:en programacion|en informatica|al programar|en un programa|exactamente|aqui)$", "", termino)
        if termino in {normalizar(nombre) for nombre in nombres_propios}:
            return None  # es una variable suya: que conteste el programa
        encontrado = _TERMINOS.get(termino)
        if encontrado is None:
            return None
        _, explicacion, prueba = encontrado
        return Respuesta([explicacion], "Para verlo: " + prueba)

    # ------------------------------------------------------------------
    def _memoria(self, texto: str, n: str, nombres_propios: Sequence[str] = ()) -> Optional[Respuesta]:
        memoria = self.memoria
        crudo = _recortar(texto)
        sin_tildes = normalizar(crudo)  # misma longitud que «crudo»
        m = _RE_ME_LLAMO.fullmatch(sin_tildes)
        if m is None:
            m = _RE_SOY.fullmatch(sin_tildes)
            if m is not None and not crudo[m.start("nombre")].isupper():
                m = None  # «soy nuevo» no es un nombre; «soy Ana», sí
        if m:
            nombre = self._limpiar_nombre(crudo[m.start("nombre") : m.end("nombre")])
            if nombre:
                memoria.nombre = nombre
                lineas = ["Encantado, %s. Me acordaré de tu nombre." % nombre]
                resto = m.groupdict().get("resto")
                if resto:
                    hecho = crudo[m.start("resto") : m.end("resto")].strip()
                    memoria.recordar(hecho)
                    lineas.append("Apuntado también: %s" % _frase(_en_segunda_persona(hecho)))
                return Respuesta(lineas, "" if memoria.guardar() else _NO_GUARDADO)
        if _RE_COMO_ME_LLAMO.fullmatch(n):
            if memoria.nombre:
                return Respuesta(["Te llamas %s." % memoria.nombre])
            return Respuesta(["Todavía no me has dicho tu nombre. Dímelo así: me llamo ..."])
        if _RE_QUE_RECUERDAS.fullmatch(n):
            return self._lo_que_recuerdo()
        if _RE_OLVIDA_TODO.fullmatch(n):
            if not memoria.nombre and not memoria.hechos and not memoria.aprendido:
                return Respuesta(["No tengo nada apuntado que olvidar."])
            if self._confirmar is not None and not self._confirmar("que olvide tu nombre y todo lo que me has enseñado"):
                return Respuesta(["De acuerdo, no olvido nada."])
            memoria.vaciar()
            memoria.guardar()
            return Respuesta(["Olvidado. Empiezo de cero: no recuerdo ni tu nombre."])
        if _RE_OLVIDA_NOMBRE.fullmatch(n):
            if not memoria.nombre:
                return Respuesta(["No sabía tu nombre, así que no hay nada que olvidar."])
            memoria.nombre = ""
            memoria.guardar()
            return Respuesta(["Hecho: ya no recuerdo tu nombre."])
        m = _RE_OLVIDA.fullmatch(sin_tildes)
        if m:
            que = crudo[m.start("que") : m.end("que")]
            if "_".join(llano(que).split()) in {normalizar(nombre) for nombre in nombres_propios}:
                return None  # «olvídate de total»: es una variable suya, la borra el programa
            olvidada = memoria.olvidar_frase(re.sub(r"^(?:lo de|que cuando diga|cuando diga|la frase)\s+", "", llano(que)))
            if olvidada is not None:
                memoria.guardar()
                return Respuesta(["Olvidado: «%s» ya no quiere decir «%s»." % olvidada])
            fuera = memoria.olvidar(que)
            if not fuera:
                return Respuesta(["No tengo apuntado nada sobre eso."], codigo=1)
            memoria.guardar()
            return Respuesta(["Olvidado: %s" % _frase(_en_segunda_persona(h)) for h in fuera])
        m = _RE_RECUERDA.fullmatch(sin_tildes)
        if m:
            hecho = crudo[m.start("hecho") : m.end("hecho")].strip().rstrip(".!")
            if not hecho:
                return None
            nuevo = memoria.recordar(hecho)
            dicho = _frase(_en_segunda_persona(hecho))
            linea = ("Apuntado: %s" if nuevo else "Eso ya lo tenía apuntado: %s") % dicho
            return Respuesta([linea], "" if memoria.guardar() else _NO_GUARDADO)
        return None

    def _limpiar_nombre(self, crudo: str) -> str:
        palabras = [p for p in re.split(r"\s+", crudo.strip()) if p]
        if not palabras or len(palabras) > 4:
            return ""
        if normalizar(palabras[0]) in _NO_ES_NOMBRE:
            return ""
        if not all(re.fullmatch(r"[^\W\d_]+(?:['-][^\W\d_]+)*", p) for p in palabras):
            return ""
        return " ".join(p if p[:1].isupper() else p.capitalize() for p in palabras)

    def _lo_que_recuerdo(self) -> Respuesta:
        memoria = self.memoria
        if not memoria.nombre and not memoria.hechos and not memoria.aprendido:
            return Respuesta(
                ["Todavía no me has enseñado nada."],
                "Dime tu nombre («me llamo...») o algo para recordar («recuerda que...») y no se me olvidará.",
            )
        lineas: List[str] = []
        if memoria.nombre:
            lineas.append("Te llamas %s." % memoria.nombre)
        if memoria.hechos:
            lineas.append("Me has pedido que recuerde:" if len(memoria.hechos) > 1 else "Me has pedido que recuerde esto:")
            lineas.extend("  · " + _frase(_en_segunda_persona(h)) for h in memoria.hechos)
        if memoria.aprendido:
            lineas.append("He aprendido a entender:")
            lineas.extend("  · «%s» quiere decir «%s»" % (dicho, orden) for dicho, orden in memoria.aprendido.items())
        return Respuesta(lineas)

    # ------------------------------------------------------------------
    def lo_recordado(self, texto: str, nombres_propios: Sequence[str] = ()) -> Optional[Respuesta]:
        """Si la pregunta se contesta con algo que la persona enseñó, la respuesta."""
        if not self.memoria.hechos or not es_pregunta(texto):
            return None
        claves = set(_claves(texto))
        if not any(not clave.replace(",", "").replace(".", "").isdigit() for clave in claves):
            return None  # solo números: es una cuenta, no un recuerdo
        for nombre in nombres_propios:
            partes = {p for p in normalizar(nombre).split("_") if p and p not in _VACIAS}
            if partes and partes <= claves:
                return None  # pregunta por una variable suya: contesta el programa
        encontradas = self.memoria.buscar(texto)
        if not encontradas:
            return None
        self.ultima = "memoria"
        return Respuesta([_frase(_en_segunda_persona(h)) for h in encontradas])

    def no_lo_se(self, texto: str) -> Respuesta:
        """Para una pregunta que no es de programar ni está en la memoria: decir la verdad."""
        return Respuesta(
            ["Eso no lo sé: no tengo enciclopedia ni internet, solo mi diccionario de español y lo que tú me enseñes."],
            "Si me lo cuentas (recuerda que ...), la próxima vez te lo contesto. Lo que sí sé hacer: ayuda",
            codigo=1,
        )
