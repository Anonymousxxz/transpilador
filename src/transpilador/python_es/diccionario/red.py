"""La red y el sistema: los puertos abiertos, la dirección del ordenador, los
aparatos conectados a la misma red y los programas que están funcionando.

Todo se mira con lo que trae Python (``socket``, ``/proc`` en Linux, las
órdenes del sistema en macOS y Windows): no se pregunta a ningún servicio de
fuera. Para mirar los puertos de otro aparato se prueba a conectar con los
más usados, como hace cualquier analizador de puertos.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..nodos import Nodo, Resultado, literal
from . import Entrada

CATEGORIA = "La red y el sistema"

Valores = Dict[str, Any]

#: «de este ordenador», «aquí»...: lo mismo que no decir nada.
_ESTE = (
    "[de este ordenador|de mi ordenador|del ordenador|de este equipo|de mi equipo|del equipo|de mi pc|del pc|de este pc"
    "|de aqui|aqui"
    "|en este ordenador|en mi ordenador|en mi equipo|en mi pc]"
)
_PUERTOS = "(los puertos|mis puertos)"
_ABIERTOS = (
    "(abiertos|cercanos|en uso|activos|locales|que escuchan|que estan escuchando|que estan abiertos"
    "|que hay abiertos|que tengo abiertos|que estan en uso)"
)
#: Lo que se puede decir antes del nombre o la dirección de otro aparato.
_APARATO = (
    "[la maquina|el equipo|el ordenador|el servidor|el aparato|el router|la direccion|la ip|el host"
    "|maquina|equipo|ordenador|servidor|aparato|router|host]"  # «del router»: el artículo va en el «del»
)
_VER = "(<mostrar>|ver|mira|mirar|ensename|muestrame|a ver)"
_ESCANEAR = "(escanea|escanear|escaneame|analiza|analizar|revisa|revisar|comprueba|comprobar|mira|mirar|busca|buscar)"


#: Palabras que no son el nombre de un aparato, aunque vayan donde va el nombre.
_NO_SON_APARATOS = frozenset(
    "ordenador equipo servidor router maquina máquina aparato host pc red casa aqui aquí este esta".split()
)


def _es_suya(p: Any, *nombres: str) -> bool:
    """True si la persona tiene una variable con alguno de esos nombres (entonces la palabra es suya)."""
    return any(p.sim.buscar(nombre) is not None for nombre in nombres)


def _equipo(v: Valores, p: Any) -> Optional[Nodo]:
    """El aparato del hueco ``e``: un nombre o una dirección escritos tal cual, o una variable."""
    e = v.get("e")
    if not isinstance(e, Nodo) or e.fin <= e.inicio:
        return None
    if e.es_literal or e.desconocido:
        texto = p.texto_original(e.inicio, e.fin).strip().strip("'\"«»“”").strip().rstrip("?¿!¡.,")
        if not texto or " " in texto:
            return None  # «los puertos de la casa de mi abuela»: eso no es el nombre de un aparato
        if texto.lower() in _NO_SON_APARATOS:
            return None  # «los puertos del ordenador»: es este, no uno que se llame «ordenador»
        return literal(texto, inicio=e.inicio, fin=e.fin)
    if e.dudoso:
        return None
    return e


def _puertos_de_aqui(v: Valores, p: Any) -> Optional[Nodo]:
    if _es_suya(p, "puertos", "mis_puertos"):
        return None
    return p.nodo("_es.puertos_abiertos()", "list")


def _puertos_de(v: Valores, p: Any) -> Optional[Nodo]:
    """«los puertos abiertos de 192.168.1.1» (y «del 1 al 100», si se dice)."""
    argumentos: List[str] = []
    hijos: List[Nodo] = []
    if "e" in v:
        e = _equipo(v, p)
        if e is None:
            return None
        argumentos.append(e.codigo)
        hijos.append(e)
    if "a" in v:
        if not argumentos:
            argumentos.append("None")
        argumentos += [v["a"].codigo, v["b"].codigo]
        hijos += [v["a"], v["b"]]
    if not argumentos:
        return _puertos_de_aqui(v, p)
    return p.nodo("_es.puertos_abiertos(%s)" % ", ".join(argumentos), "list", hijos)


def _ensenar(expresion: Any) -> Any:
    """Una orden que enseña lo que da una de las expresiones de aquí."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        nodo = expresion(v, p)
        if nodo is None:
            return None
        return Resultado("print(%s)" % nodo.codigo)

    return codigo


def _puerto_abierto(v: Valores, p: Any) -> Optional[Nodo]:
    argumentos = [v["n"].codigo]
    hijos = [v["n"]]
    if "e" in v:
        e = _equipo(v, p)
        if e is None:
            return None
        argumentos.append(e.codigo)
        hijos.append(e)
    return p.nodo("_es.puerto_abierto(%s)" % ", ".join(argumentos), "bool", hijos)


def _fija(codigo: str, tipo: str, *suyas: str) -> Any:
    """Una expresión que siempre es la misma llamada (salvo que la persona tenga una variable que se llame así)."""

    def hacer(v: Valores, p: Any) -> Optional[Nodo]:
        if suyas and _es_suya(p, *suyas):
            return None
        return p.nodo(codigo, tipo)

    return hacer


_MI_IP = _fija("_es.mi_ip()", "str")
_DISPOSITIVOS = _fija("_es.dispositivos_de_la_red()", "list", "dispositivos", "aparatos")
_PROGRAMAS = _fija("_es.programas_abiertos()", "list", "programas", "procesos")
_MEMORIA = _fija("_es.memoria()", "str", "memoria")

ENTRADAS: List[Entrada] = [
    # --- Puertos ------------------------------------------------------------------------
    Entrada(
        python="_es.puertos_abiertos()",
        formas=[
            _PUERTOS + " " + _ABIERTOS + " " + _ESTE,
            "mis puertos",
            "los puertos " + _ESTE,
        ],
        codigo=_puertos_de_aqui,
        tipo="list",
        descripcion=(
            "Los puertos de este ordenador en los que escucha algún programa: el número, si es TCP o UDP, "
            "quién puede entrar (toda la red o solo este ordenador), qué programa es y para qué se suele usar"
        ),
        nota="Como lista son los números de los puertos: se pueden recorrer, contar o preguntar si está uno.",
        ejemplos=[
            ("muestra los puertos abiertos", "print(_es.puertos_abiertos())"),
            ("muestra mis puertos cercanos", "print(_es.puertos_abiertos())"),
            ("abiertos vale los puertos abiertos", "abiertos = _es.puertos_abiertos()"),
        ],
    ),
    Entrada(
        python="print(_es.puertos_abiertos())",
        formas=[
            "(que|cuales) puertos (tengo|hay|estan|tiene el ordenador|tiene mi ordenador|tiene este ordenador|uso) "
            "[abiertos|en uso] " + _ESTE,
            _ESCANEAR + " [los|mis] puertos [abiertos] " + _ESTE,
        ],
        codigo="print(_es.puertos_abiertos())",
        clase="sentencia",
        descripcion="Enseña los puertos abiertos de este ordenador, con el programa que usa cada uno",
        ejemplos=[
            ("qué puertos tengo abiertos", "print(_es.puertos_abiertos())"),
            ("escanea mis puertos", "print(_es.puertos_abiertos())"),
        ],
    ),
    Entrada(
        python="_es.puertos_abiertos(equipo)",
        formas=[
            "(los puertos|puertos) [abiertos|que estan abiertos|que tiene abiertos|en uso] (de|del|en) "
            + _APARATO
            + " {e:texto}",
            "(los puertos|puertos) [abiertos] (del|de|desde el|desde) {a} (al|a|hasta el|hasta) {b} (de|del|en) "
            + _APARATO
            + " {e:texto}",
            "(los puertos|puertos) [abiertos] (de|del|en) " + _APARATO
            + " {e:texto} (del|de|desde el|desde) [puerto] {a} (al|a|hasta el|hasta) [puerto] {b}",
            "(los puertos|puertos) [abiertos] (del|de|desde el|desde) {a} (al|a|hasta el|hasta) {b}",
        ],
        codigo=_puertos_de,
        tipo="list",
        texto_en=("e",),
        descripcion=(
            "Los puertos abiertos de otro aparato de la red (un router, un servidor...): se prueba a conectar "
            "con los más usados, o con los que se digan"
        ),
        nota="Mira solo un aparato cada vez, y como mucho 5000 puertos.",
        ejemplos=[
            ("muestra los puertos abiertos de 192.168.1.1", "print(_es.puertos_abiertos('192.168.1.1'))"),
            ("muestra los puertos del 8000 al 8100", "print(_es.puertos_abiertos(None, 8000, 8100))"),
            ("muestra los puertos de 192.168.1.1 del 20 al 80", "print(_es.puertos_abiertos('192.168.1.1', 20, 80))"),
        ],
    ),
    Entrada(
        python="print(_es.puertos_abiertos(equipo))",
        formas=[
            _VER + " (los puertos|puertos) [abiertos|que estan abiertos|que tiene abiertos|en uso] (de|del|en) "
            + _APARATO
            + " {e:texto}",
            _ESCANEAR + " [los] puertos [abiertos] (de|del|en) " + _APARATO + " {e:texto}",
            _ESCANEAR + " [los] puertos [abiertos] (de|del|en) " + _APARATO
            + " {e:texto} (del|de|desde el|desde) [puerto] {a} (al|a|hasta el|hasta) [puerto] {b}",
            "(escanea|escanear|escaneame) " + _APARATO + " {e:texto}",
            "(que|cuales) puertos (tiene|hay) [abiertos] (en) " + _APARATO + " {e:texto}",
            "(que|cuales) puertos tiene abiertos " + _APARATO + " {e:texto}",
        ],
        codigo=_ensenar(_puertos_de),
        clase="sentencia",
        texto_en=("e",),
        descripcion="Enseña los puertos abiertos de otro aparato de la red",
        ejemplos=[
            ("escanea los puertos de 192.168.1.1", "print(_es.puertos_abiertos('192.168.1.1'))"),
            ("escanea el router 192.168.1.1", "print(_es.puertos_abiertos('192.168.1.1'))"),
        ],
    ),
    Entrada(
        python="_es.puerto_abierto(puerto)",
        formas=[
            "(esta|sigue) abierto el puerto {n} [(de|del|en) " + _APARATO + " {e:texto}]",
            "el puerto {n} (esta|sigue) abierto [(de|del|en) " + _APARATO + " {e:texto}]",
        ],
        codigo=_puerto_abierto,
        tipo="bool",
        texto_en=("e",),
        descripcion="Si hay algo escuchando en ese puerto (de este ordenador o del aparato que se diga)",
        ejemplos=[
            ("¿está abierto el puerto 8080?", "_es.contestar(_es.puerto_abierto(8080))"),
            ("si el puerto 22 está abierto muestra hay acceso", "if _es.puerto_abierto(22):\n    print('hay acceso')"),
        ],
    ),
    # --- La dirección y el nombre del ordenador --------------------------------------------------
    Entrada(
        python="_es.mi_ip()",
        formas=[
            "(mi|la) (ip|direccion ip) [local|privada|de red|en la red|de mi ordenador|del ordenador|de este ordenador]",
            "mi direccion [ip|local|de red|en la red]",
        ],
        codigo=_MI_IP,
        tipo="str",
        descripcion="La dirección de este ordenador dentro de su red (la que ven los demás aparatos de casa o de la oficina)",
        nota="Se mira en el propio ordenador: no se pregunta a ningún servicio de internet.",
        ejemplos=[("muéstrame mi ip", "print(_es.mi_ip())"), ("ip vale mi ip", "ip = _es.mi_ip()")],
    ),
    Entrada(
        python="print(platform.node())",
        formas=["como se llama (mi|este|el) (ordenador|equipo|pc|maquina)"],
        codigo="print(platform.node())",
        clase="sentencia",
        importa=("platform",),
        descripcion="Dice cómo se llama este ordenador en la red",
        ejemplos=[("cómo se llama mi ordenador", "print(platform.node())")],
    ),
    # --- Los aparatos de la red ---------------------------------------------------------------
    Entrada(
        python="_es.dispositivos_de_la_red()",
        formas=[
            "(los|mis) (dispositivos|aparatos|equipos|ordenadores) (de|en|conectados a|conectados en) (mi|la|esta) "
            "(red|wifi) [local|de casa|wifi]",
            "(los|mis) (dispositivos|aparatos|equipos) (cercanos|conectados|de la red|de mi red)",
        ],
        codigo=_DISPOSITIVOS,
        tipo="list",
        descripcion="Los aparatos conectados a la misma red que este ordenador: su dirección, su nombre y su MAC",
        nota=(
            "En una red de casa o de oficina se saluda antes a cada dirección para que contesten los que están "
            "encendidos. A redes de fuera no se le pregunta a nadie."
        ),
        ejemplos=[
            ("muestra los dispositivos de mi red", "print(_es.dispositivos_de_la_red())"),
            ("muestra los aparatos conectados a la wifi", "print(_es.dispositivos_de_la_red())"),
        ],
    ),
    Entrada(
        python="print(_es.dispositivos_de_la_red())",
        formas=[
            "(quien|que aparatos|que dispositivos|que equipos) (esta|estan|hay) (conectado|conectados) (a|en) (mi|la) "
            "(red|wifi)",
            "(quien|que aparatos|que dispositivos|que equipos) (hay) (en) (mi|la) (red|wifi)",
            "(escanea|escanear|analiza|analizar) (mi|la) (red|wifi) [local|de casa]",
        ],
        codigo="print(_es.dispositivos_de_la_red())",
        clase="sentencia",
        descripcion="Enseña los aparatos conectados a la misma red que este ordenador",
        ejemplos=[("quién está conectado a mi wifi", "print(_es.dispositivos_de_la_red())")],
    ),
    # --- Los programas y la memoria ----------------------------------------------------------
    Entrada(
        python="_es.programas_abiertos()",
        formas=[
            "(los|mis) (programas|procesos|aplicaciones) (abiertos|abiertas|en marcha|activos|activas|en ejecucion"
            "|que estan funcionando|que se estan ejecutando|que estan abiertos|que estan abiertas)",
            "(los|mis|todos los) procesos [del ordenador|del sistema|que hay]",
        ],
        codigo=_PROGRAMAS,
        tipo="list",
        descripcion="Los programas que están funcionando en el ordenador, primero los que más memoria gastan",
        ejemplos=[("muestra los programas abiertos", "print(_es.programas_abiertos())")],
    ),
    Entrada(
        python="print(_es.programas_abiertos())",
        formas=[
            "(que|cuales) (programas|procesos|aplicaciones) (hay|tengo|estan|se estan) (abiertos|abiertas|en marcha"
            "|funcionando|ejecutando)",
        ],
        codigo="print(_es.programas_abiertos())",
        clase="sentencia",
        descripcion="Enseña los programas que están funcionando, con lo que gasta cada uno",
        ejemplos=[("qué programas hay abiertos", "print(_es.programas_abiertos())")],
    ),
    Entrada(
        python="_es.memoria()",
        formas=[
            "la memoria [ram] (libre|que queda|disponible|del ordenador|de mi ordenador|de este ordenador)",
            "la (ram|memoria ram)",
        ],
        codigo=_MEMORIA,
        tipo="str",
        descripcion="La memoria que queda libre y la que tiene el ordenador en total",
        ejemplos=[("muestra la memoria libre", "print(_es.memoria())")],
    ),
    Entrada(
        python="print(_es.memoria())",
        formas=[
            "(cuanta|que) memoria [ram] (queda|tengo|hay|me queda|tiene el ordenador) [libre]",
            "(cuanta|que) ram (queda|tengo|hay|me queda|tiene el ordenador) [libre]",
        ],
        codigo="print(_es.memoria())",
        clase="sentencia",
        descripcion="Dice cuánta memoria queda libre",
        ejemplos=[("cuánta memoria queda", "print(_es.memoria())")],
    ),
]
