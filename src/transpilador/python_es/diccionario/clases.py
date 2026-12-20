"""Clases y objetos: «clase Perro con nombre», «sabe ladrar», «su nombre»,
«nuevo Perro con Rex», «haz que rex ladre», «clase Perro hija de Animal»...

Una clase se cuenta como se describe un tipo de cosa: qué datos tiene cada
una («clase Perro con nombre y edad», o dentro «tiene nombre y edad»), qué
sabe hacer («sabe ladrar»), cómo se muestra («al mostrarlo devuelve su
nombre») y de qué otra clase sale («clase Perro hija de Animal»). Dentro,
«su nombre» o «mi nombre» es el dato del propio objeto. Fuera, «el nombre de
rex» lee un dato y «haz que rex ladre» le pide al objeto que haga algo (con
el verbo conjugado, como se habla).
"""

from __future__ import annotations

import ast
import builtins
import functools
import inspect
import json
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from ...normalizar import normalizar
from ..formas import definir_macros_py
from ..lexico import PALABRA
from ..nodos import Destino, Nodo, Parametro, Resultado, literal
from . import POSTFIJO, Entrada

CATEGORIA = "Clases y objetos"

Valores = Dict[str, Any]

definir_macros_py(
    {
        # «clase Perro hija de Animal»: de qué clase sale otra.
        "clase_padre": [
            "hija de", "hijo de", "hereda de", "que hereda de", "basada en", "basado en", "derivada de",
            "derivado de", "que es un", "que es una", "es un", "es una", "un tipo de", "una clase de",
            "subclase de", "a partir de",
        ],
        # «clase Perro con nombre y edad»: los datos de cada objeto.
        "clase_datos": [
            "con", "con los datos", "con datos", "con los campos", "con campos", "con los atributos",
            "con atributos", "que tiene", "que tienen", "tiene", "guarda", "que guarda", "que recibe",
            "recibe",
        ],
        # «sabe ladrar», «método saludar»: lo que sabe hacer cada objeto.
        "clase_metodo": [
            "metodo", "el metodo", "un metodo", "nuevo metodo", "define el metodo", "crea el metodo", "accion",
            "la accion", "una accion", "nueva accion", "sabe", "puede", "es capaz de",
        ],
        # «método saludar a otro», «sabe sumar con a y b»: lo que recibe.
        "clase_recibe": [
            "con", "a", "que recibe", "recibe", "con los datos", "con el dato", "usando", "segun", "de",
            "a partir de", "con parametros", "con los parametros", "pasandole", "dado", "dados",
            "al", "hasta", "hacia", "sobre", "contra",
        ],
        # «haz lo mismo que el padre»: la clase de la que sale.
        "clase_super": [
            "padre", "madre", "clase padre", "clase madre", "clase base", "superclase", "su padre", "su madre",
        ],
        # «al mostrarlo devuelve su nombre»: cómo se enseña un objeto.
        "clase_mostrar": [
            "al mostrarlo", "al mostrarla", "al mostrar", "al mostrarse", "al imprimirlo", "al imprimirla",
            "al imprimir", "al escribirlo", "al escribirla", "al ensenarlo", "al ensenarla", "cuando se muestra",
            "cuando se muestre", "cuando se imprime", "al convertirlo en texto", "al pasarlo a texto",
        ],
        # «al crear con nombre»: lo que se hace al crear cada objeto.
        "clase_crear": [
            "al crear", "al crearlo", "al crearla", "al crearse", "al nacer", "al construir", "al construirlo",
            "al construirla", "al empezar", "al iniciar", "al iniciarse", "cuando se crea", "cuando nace",
            "cuando se construye", "constructor",
        ],
        # «dile a rex que ladre».
        "clase_pedir": [
            "dile a", "di a", "pide a", "pidele a", "ordena a", "ordenale a", "manda a", "mandale a",
        ],
        # «llama al método ladrar de rex».
        "clase_llamar": ["llama a", "llama", "llamar a", "usa", "ejecuta", "invoca a", "invoca"],
        # «... con Ana»: lo que se le pasa a un método.
        "clase_pasando": ["con", "pasandole", "pasando", "usando"],
    }
)

# ---------------------------------------------------------------------------
# Lo que se recuerda de cada clase mientras se traduce
# ---------------------------------------------------------------------------
#
# Se guarda en la tabla de métodos de los símbolos (``p.sim.metodos``), la
# única que comparten todas las partes de una misma traducción. Las claves
# llevan un espacio, así nunca chocan con el nombre de un método (los
# métodos se buscan por una sola palabra).

_CLAVE_CLASE = " clase:"
_CLAVE_ACTUAL = " metodo actual"

_INMUTABLES = ("int", "float", "str", "bool", "none", "tuple", "range")
_MUTABLES = ("list", "dict", "set")
_PARECEN_ERRORES = ("Error", "Exception", "Excepcion", "Warning", "Aviso")

#: «puntos 0»: un dato y el número con el que empieza.
_RE_CON_NUMERO = re.compile(r"^([^\W\d_]\w*?)_(\d+)$")
#: Las palabras de un nombre de clase: «PerroPastor» → Perro, Pastor.
_RE_PARTES = re.compile(r"[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ0-9]*|[a-záéíóúüñ0-9]+")


def _guardar(p: Any, clave: str, datos: Dict[str, Any]) -> None:
    p.sim.metodos[clave] = json.dumps(datos)


def _leer(p: Any, clave: str) -> Optional[Dict[str, Any]]:
    texto = p.sim.metodos.get(clave)
    if not texto:
        return None
    try:
        datos = json.loads(texto)
    except ValueError:
        return None
    return datos if isinstance(datos, dict) else None


def _clase_viva(p: Any, nombre: str) -> Any:
    """La clase de verdad si ya existe en la sesión (o un tipo de Python)."""
    real = p.sim.buscar_clase(nombre)
    if real is not None:
        valor = p.sim.ns.get(real)
        if isinstance(valor, type):
            return valor
    valor = getattr(builtins, nombre, None)
    return valor if isinstance(valor, type) else None


def _literal_de(valor: Any) -> Optional[str]:
    if valor is None or isinstance(valor, (bool, int, float, str)):
        return repr(valor)
    return None


def _datos_de_clase(p: Any, nombre: Optional[str]) -> Optional[List[Tuple[str, str]]]:
    """Los datos que pide una clase al crear un objeto: ``[(nombre, código)]``.

    El código lleva el valor por defecto si lo hay (``edad=1``). None si no
    se sabe (por ejemplo, si la clase acepta cualquier cosa).
    """
    if not nombre:
        return None
    guardado = _leer(p, _CLAVE_CLASE + nombre)
    if guardado is not None:
        if guardado.get("nombres") is None:
            return None
        return list(zip(guardado.get("nombres", []), guardado.get("firma", [])))
    clase = _clase_viva(p, nombre)
    if clase is None:
        return None
    if clase.__init__ is object.__init__:
        return []
    try:
        firma = inspect.signature(clase.__init__)
    except (TypeError, ValueError):
        return None
    datos: List[Tuple[str, str]] = []
    for indice, parametro in enumerate(firma.parameters.values()):
        if indice == 0:
            continue  # el propio objeto
        if parametro.kind in (parametro.VAR_POSITIONAL, parametro.VAR_KEYWORD):
            return None
        if parametro.default is parametro.empty:
            datos.append((parametro.name, parametro.name))
            continue
        defecto = _literal_de(parametro.default)
        if defecto is None:
            return None
        datos.append((parametro.name, "%s=%s" % (parametro.name, defecto)))
    return datos


def _es_error(p: Any, nombre: str) -> bool:
    clase = _clase_viva(p, nombre)
    if clase is not None:
        return issubclass(clase, BaseException)
    guardado = _leer(p, _CLAVE_CLASE + nombre)
    if guardado is not None and guardado.get("padre"):
        return _es_error(p, guardado["padre"]) if guardado["padre"] != nombre else False
    return nombre.endswith(_PARECEN_ERRORES)


def _nombre_de_clase_valido(p: Any, nombre: str) -> bool:
    """«ficha vale diccionario con...» no es una ficha llamada «ValeDiccionario».

    Tampoco «clase Perro sabe ladrar» es la clase «PerroSabeLadrar»: ahí
    empieza lo que va dentro.
    """
    from ..parser import PALABRAS_FUNCION

    partes = [normalizar(x) for x in _RE_PARTES.findall(nombre)]
    if not partes or any(x in p.dic.claves_asignacion for x in partes):
        return False
    dic = p.dic
    return not any(
        x in dic.claves_sentencia or x in dic.claves_bloque or x in PALABRAS_FUNCION for x in partes[1:]
    )


def _con_valor_inicial(parametros: Sequence[Parametro]) -> List[Parametro]:
    """«puntos 0» → el dato «puntos», que empieza valiendo 0.

    Salvo que haya varios con el mismo nombre («jugador 1 y jugador 2»): ahí
    el número es parte del nombre.
    """
    encontrados = [_RE_CON_NUMERO.match(x.nombre) if x.defecto is None else None for x in parametros]
    bases = [m.group(1) for m in encontrados if m]
    nombres = {x.nombre for x in parametros}
    resultado: List[Parametro] = []
    for x, m in zip(parametros, encontrados):
        if m and bases.count(m.group(1)) == 1 and m.group(1) not in nombres:
            resultado.append(Parametro(m.group(1), literal(int(m.group(2)))))
        else:
            resultado.append(x)
    return resultado


def _atributo(parametro: str) -> str:
    """``id_`` → ``id``: el dato se guarda con el nombre que se dijo."""
    return parametro.rstrip("_") if parametro.endswith("_") else parametro


def _firma_y_datos(parametros: Sequence[Parametro]) -> Tuple[List[Tuple[str, str, bool]], List[str]]:
    """Los parámetros (nombre, código, tiene valor por defecto) y cómo se guardan.

    Un valor por defecto que se puede cambiar (una lista vacía...) se crea de
    nuevo para cada objeto: si no, todos los objetos compartirían el mismo.
    """
    firma: List[Tuple[str, str, bool]] = []
    guardar: List[str] = []
    for x in parametros:
        atributo = _atributo(x.nombre)
        if x.defecto is not None and x.defecto.tipo in _MUTABLES:
            firma.append((x.nombre, "%s=None" % x.nombre, True))
            guardar.append(
                "self.%s = %s if %s is None else %s" % (atributo, x.defecto.codigo, x.nombre, x.nombre)
            )
            continue
        firma.append((x.nombre, x.codigo, x.defecto is not None))
        guardar.append("self.%s = %s" % (atributo, x.nombre))
    return firma, guardar


def _ordenar_firma(partes: Iterable[Tuple[str, str, bool]]) -> List[Tuple[str, str, bool]]:
    """Los que tienen valor por defecto, al final (si no, no vale)."""
    lista = list(partes)
    return [x for x in lista if not x[2]] + [x for x in lista if x[2]]


def _init_de_clase(
    p: Any, padre: Optional[str], propios: Sequence[Parametro]
) -> Tuple[List[Tuple[str, str, bool]], List[str]]:
    """La firma y las líneas del ``__init__`` de una clase que guarda ``propios``.

    Si sale de otra clase que ya guarda datos, también los pide y se los pasa.
    """
    heredados = _datos_de_clase(p, padre) if padre else None
    firma, guardar = _firma_y_datos(propios)
    if padre and heredados:
        conocidos = {n for n, _ in heredados}
        partes = [(n, c, "=" in c) for n, c in heredados] + [x for x in firma if x[0] not in conocidos]
        lineas = ["super().__init__(%s)" % ", ".join(n for n, _ in heredados)]
        lineas += [g for x, g in zip(firma, guardar) if x[0] not in conocidos]
        return _ordenar_firma(partes), lineas
    if padre:
        if heredados is None and _es_error(p, padre):
            lineas = ["super().__init__(%s)" % ", ".join(x[0] for x in firma)]
        else:
            lineas = ["super().__init__()"]
        return _ordenar_firma(firma), lineas + guardar
    return _ordenar_firma(firma), guardar


def _definicion_init(firma: Sequence[Tuple[str, str, bool]], lineas: Sequence[str]) -> str:
    cabecera = "def __init__(%s):" % ", ".join(["self"] + [c for _, c, _ in firma])
    return "\n".join([cabecera] + ["    " + linea for linea in (lineas or ["pass"])])


def _recordar_clase(
    p: Any, nombre: str, firma: Optional[Sequence[Tuple[str, str, bool]]], lineas: Sequence[str], padre: str
) -> None:
    _guardar(
        p,
        _CLAVE_CLASE + nombre,
        {
            "nombres": None if firma is None else [n for n, _, _ in firma],
            "firma": None if firma is None else [c for _, c, _ in firma],
            "init": list(lineas),
            "padre": padre,
        },
    )


def _metodo_actual(p: Any) -> Optional[Dict[str, Any]]:
    datos = _leer(p, _CLAVE_ACTUAL)
    if datos is None or datos.get("clase") != p.sim.clase:
        return None
    return datos


def _empezar_metodo(p: Any, nombre: str, parametros: Sequence[str], super_auto: Optional[str] = None) -> None:
    """Apunta en qué método estamos (para «haz lo mismo que el padre»).

    ``super_auto``: lo que ya se le pasó a la clase de arriba al crear (para
    no hacerlo dos veces si luego se pide «créate como el padre»).
    """
    _guardar(
        p,
        _CLAVE_ACTUAL,
        {"clase": p.sim.clase, "nombre": nombre, "parametros": list(parametros), "super_auto": super_auto},
    )


def _bloque_metodo(cabecera: str, lineas: Sequence[str]) -> str:
    """La cabecera de un método y sus primeras líneas, ya con su sangría.

    Van en el mismo código (y no como «líneas de dentro») para que el bloque
    siga abierto y la consola pida lo que va dentro.
    """
    return "\n".join([cabecera] + ["    " + linea for linea in lineas])


# ---------------------------------------------------------------------------
# Verbos: «rex ladra», «haz que rex ladre» → el método «ladrar»
# ---------------------------------------------------------------------------

#: Verbos que no siguen las reglas: infinitivo → (él lo hace, que él lo haga).
_IRREGULARES: Dict[str, Tuple[str, str]] = {
    "ser": ("es", "sea"), "estar": ("esta", "este"), "ir": ("va", "vaya"), "dar": ("da", "de"),
    "ver": ("ve", "vea"), "haber": ("ha", "haya"), "saber": ("sabe", "sepa"), "caber": ("cabe", "quepa"),
    "hacer": ("hace", "haga"), "decir": ("dice", "diga"), "tener": ("tiene", "tenga"), "venir": ("viene", "venga"),
    "poner": ("pone", "ponga"), "salir": ("sale", "salga"), "valer": ("vale", "valga"), "traer": ("trae", "traiga"),
    "caer": ("cae", "caiga"), "oir": ("oye", "oiga"), "oler": ("huele", "huela"), "querer": ("quiere", "quiera"),
    "poder": ("puede", "pueda"), "jugar": ("juega", "juegue"), "dormir": ("duerme", "duerma"),
    "morir": ("muere", "muera"), "volar": ("vuela", "vuele"), "contar": ("cuenta", "cuente"),
    "mostrar": ("muestra", "muestre"), "encontrar": ("encuentra", "encuentre"), "recordar": ("recuerda", "recuerde"),
    "sonar": ("suena", "suene"), "probar": ("prueba", "pruebe"), "costar": ("cuesta", "cueste"),
    "acostar": ("acuesta", "acueste"), "soltar": ("suelta", "suelte"), "rodar": ("rueda", "ruede"),
    "volver": ("vuelve", "vuelva"), "mover": ("mueve", "mueva"), "morder": ("muerde", "muerda"),
    "llover": ("llueve", "llueva"), "doler": ("duele", "duela"), "pensar": ("piensa", "piense"),
    "cerrar": ("cierra", "cierre"), "empezar": ("empieza", "empiece"), "comenzar": ("comienza", "comience"),
    "despertar": ("despierta", "despierte"), "sentar": ("sienta", "siente"), "calentar": ("calienta", "caliente"),
    "perder": ("pierde", "pierda"), "entender": ("entiende", "entienda"), "encender": ("enciende", "encienda"),
    "defender": ("defiende", "defienda"), "atender": ("atiende", "atienda"), "sentir": ("siente", "sienta"),
    "mentir": ("miente", "mienta"), "preferir": ("prefiere", "prefiera"), "pedir": ("pide", "pida"),
    "servir": ("sirve", "sirva"), "repetir": ("repite", "repita"), "medir": ("mide", "mida"),
    "vestir": ("viste", "vista"), "seguir": ("sigue", "siga"), "elegir": ("elige", "elija"),
    "corregir": ("corrige", "corrija"), "reir": ("rie", "ria"), "sonreir": ("sonrie", "sonria"),
    "freir": ("frie", "fria"), "nevar": ("nieva", "nieve"), "regar": ("riega", "riegue"),
    "fregar": ("friega", "friegue"), "colgar": ("cuelga", "cuelgue"), "almorzar": ("almuerza", "almuerce"),
    "forzar": ("fuerza", "fuerce"), "tropezar": ("tropieza", "tropiece"), "gobernar": ("gobierna", "gobierne"),
    "negar": ("niega", "niegue"), "apretar": ("aprieta", "apriete"), "atravesar": ("atraviesa", "atraviese"),
    "volcar": ("vuelca", "vuelque"), "torcer": ("tuerce", "tuerza"), "cocer": ("cuece", "cueza"),
}


def _regular(infinitivo: str) -> Optional[Tuple[str, str]]:
    raiz, final = infinitivo[:-2], infinitivo[-2:]
    if not raiz:
        return None
    if final == "ar":
        if raiz.endswith("c"):
            subjuntivo = raiz[:-1] + "que"
        elif raiz.endswith("g"):
            subjuntivo = raiz + "ue"
        elif raiz.endswith("z"):
            subjuntivo = raiz[:-1] + "ce"
        else:
            subjuntivo = raiz + "e"
        return raiz + "a", subjuntivo
    if final not in ("er", "ir"):
        return None
    if final == "ir" and raiz.endswith("u") and not raiz.endswith(("gu", "qu")):
        return raiz + "ye", raiz + "ya"  # construir → construye, construya
    if raiz.endswith("g"):
        subjuntivo = raiz[:-1] + "ja"  # coger → coja
    elif final == "ir" and raiz.endswith("gu"):
        subjuntivo = raiz[:-1] + "a"  # distinguir → distinga
    elif raiz.endswith("c") and len(raiz) > 1 and raiz[-2] in "aeiou":
        subjuntivo = raiz[:-1] + "zca"  # conocer → conozca
    elif raiz.endswith("c"):
        subjuntivo = raiz[:-1] + "za"  # vencer → venza
    else:
        subjuntivo = raiz + "a"
    return raiz + "e", subjuntivo


def _conjugar(nombre: str) -> List[str]:
    """Cómo se dice el verbo de un método: «ladrar» → ladra, ladre, ladran, ladren.

    Solo para métodos que son un verbo en infinitivo (también «sentarse»). Si
    el nombre tiene varias palabras («cumplir años»), se conjuga la primera:
    cumpla años.
    """
    verbo = normalizar(nombre)
    if "_" in verbo:
        primera, resto = verbo.split("_", 1)
        return [forma + "_" + resto for forma in _conjugar(primera)] if resto else []
    if len(verbo) < 2 or not verbo.isalpha():
        return []
    if verbo.endswith(("arse", "erse", "irse")) and len(verbo) > 4:
        verbo = verbo[:-2]
    formas: Optional[Tuple[str, str]] = _IRREGULARES.get(verbo)
    if formas is None:
        for irregular, (hace, haga) in _IRREGULARES.items():
            if len(irregular) >= 5 and verbo.endswith(irregular):
                prefijo = verbo[: -len(irregular)]
                formas = (prefijo + hace, prefijo + haga)
                break
    resultado: List[str] = []
    # También las formas regulares: «presentar» parece «pre» + «sentar», pero
    # se dice «presente», no «presiente».
    for par in (formas, _regular(verbo) if verbo not in _IRREGULARES else None):
        if par is not None:
            hace, haga = par
            resultado += [hace, haga, hace + "n", haga + "n"]
    return [f for i, f in enumerate(resultado) if f and f not in resultado[:i]]


_ENCLITICOS = ("te", "se", "lo", "la", "le", "me", "nos")


def _coincide(palabra: str, metodo: str) -> bool:
    """¿Es ``palabra`` (ya normalizada) una forma del verbo del método?"""
    base = normalizar(metodo)
    if palabra == base:
        return True
    formas = _conjugar(metodo)
    if palabra in formas:
        return True
    for enclitico in _ENCLITICOS:  # «siéntate», «preséntate»
        if palabra.endswith(enclitico) and palabra[: -len(enclitico)] in formas:
            return True
    return False


def _metodos_de(p: Any, objeto: Optional[str]) -> List[str]:
    """Los métodos que se conocen: los de las clases de esta traducción y los del objeto."""
    nombres = [v for k, v in p.sim.metodos.items() if not k.startswith(" ") and not v.startswith("_")]
    if objeto:
        vivo = p.sim.ns.get(objeto)
        if vivo is not None:
            clase = vivo if isinstance(vivo, type) else type(vivo)
            for nombre in dir(clase):
                if not nombre.startswith("_") and callable(getattr(clase, nombre, None)) and nombre not in nombres:
                    nombres.append(nombre)
    return nombres


def metodos_propios(p: Any, objeto: Optional[str]) -> List[str]:
    """Los métodos de las clases de la persona: los de esta traducción y los del objeto, si es de una clase suya."""
    nombres = [v for k, v in p.sim.metodos.items() if not k.startswith(" ") and not v.startswith("_")]
    vivo = p.sim.ns.get(objeto) if objeto else None
    if vivo is not None:
        clase = vivo if isinstance(vivo, type) else type(vivo)
        if getattr(clase, "__module__", "") == "__main__":
            nombres += [m for m in dir(clase) if not m.startswith("_") and callable(getattr(clase, m, None))]
    return nombres


def _buscar_metodo(p: Any, objeto: Optional[str], palabra: str) -> Optional[str]:
    palabra = normalizar(palabra)
    candidatos = _metodos_de(p, objeto)
    for metodo in candidatos:
        if normalizar(metodo) == palabra:
            return metodo
    for metodo in candidatos:
        if _coincide(palabra, metodo):
            return metodo
    return None


def metodo_que_sabe(p: Any, objeto: Optional[str], palabra: str) -> Optional[str]:
    """El método al que se refiere un verbo dicho detrás de un objeto: «rex juega» → «jugar».

    Vale aunque el verbo sea también otra orden («juega», «salta», «cuenta»):
    detrás de un objeto que sabe hacerlo, es cosa suya.
    """
    if len(normalizar(palabra)) < 3:
        return None
    return _buscar_metodo(p, objeto, palabra)


@functools.lru_cache(maxsize=128)
def verbos_de(funciones: Tuple[str, ...]) -> Dict[Tuple[str, ...], str]:
    """Cómo se dice cada función como una orden: («borra», «todo») → «borrar_todo»."""
    indice: Dict[Tuple[str, ...], str] = {}
    for real in funciones:
        partes = normalizar(real).split("_")
        formas = _conjugar(partes[0])
        for forma in formas + [f + enclitico for f in formas for enclitico in _ENCLITICOS]:
            if forma != partes[0]:  # también «despídete» para «despedirse»
                indice.setdefault((forma,) + tuple(partes[1:]), real)
    return indice


def funcion_del_verbo(
    p: Any,
    palabras: Sequence[str],
    verbos: Optional[Dict[Tuple[str, ...], str]] = None,
    aunque_sea_otra: bool = False,
) -> Optional[str]:
    """«borra todo» → la función «borrar todo»; «saluda» → «saludar»: su verbo, conjugado.

    Solo para funciones creadas por la persona. Un verbo suelto que ya es
    palabra de otras órdenes («muestra», «avisa») no vale, salvo que se pida
    con ``aunque_sea_otra`` (cuando la frase no se entiende de otra manera).
    """
    claves = tuple(normalizar(x) for x in palabras)
    if not claves or (len(claves) == 1 and not aunque_sea_otra and not _palabra_libre(p.dic, claves[0])):
        return None
    if verbos is None:
        verbos = verbos_de(tuple(p.sim.funciones()))
    return verbos.get(claves)


def _palabra_libre(dic: Any, palabra: str) -> bool:
    """Un verbo conjugado puede ser el nombre de un método si no es otra palabra conocida."""
    from ..parser import PALABRAS_FUNCION

    return not (
        len(palabra) < 3
        or palabra in dic.palabras
        or palabra in dic.claves_sentencia
        or palabra in dic.led
        or palabra in dic.nud
        or palabra in PALABRAS_FUNCION
    )


def _alias_seguro(p: Any, palabra: str) -> bool:
    return _palabra_libre(p.dic, palabra) and palabra not in p.sim.metodos


def metodo_del_verbo(objeto: Any, palabra: str, dic: Any) -> Optional[str]:
    """«ladra» → «ladrar» si el objeto (ya creado) sabe ladrar: «rex ladra» en la consola.

    Solo para objetos de clases creadas por la persona.
    """
    clase = objeto if isinstance(objeto, type) else type(objeto)
    clave = normalizar(palabra)
    if getattr(clase, "__module__", "") != "__main__" or not _palabra_libre(dic, clave):
        return None
    for nombre in dir(clase):
        if not nombre.startswith("_") and callable(getattr(clase, nombre, None)) and _coincide(clave, nombre):
            return nombre
    return None


def _registrar_verbos(p: Any, nombre: str) -> None:
    """«rex ladra» también llama a «ladrar» (en el mismo programa)."""
    if "_" in nombre:
        return  # «rex cumple años»: eso se dice con «haz que» («haz que rex cumpla años»)
    for forma in _conjugar(nombre):
        if forma != normalizar(nombre) and _alias_seguro(p, forma):
            p.sim.metodos[forma] = nombre


# ---------------------------------------------------------------------------
# Definir clases
# ---------------------------------------------------------------------------


def _clase(v: Valores, p: Any) -> Optional[Resultado]:
    nombre: str = v["nombre"]
    padre: Optional[str] = v.get("padre")
    propios = _con_valor_inicial(list(v.get("params") or []))
    if (padre and padre == nombre) or not _nombre_de_clase_valido(p, nombre):
        return None
    cabecera = "class %s(%s):" % (nombre, padre) if padre else "class %s:" % nombre
    if propios:
        firma, lineas = _init_de_clase(p, padre, propios)
        cabecera += "\n" + "\n".join("    " + linea for linea in _definicion_init(firma, lineas).split("\n"))
        _recordar_clase(p, nombre, firma, lineas, padre or "")
    else:
        heredados = _datos_de_clase(p, padre) if padre else []
        firma_padre = None if heredados is None else [(n, c, "=" in c) for n, c in heredados]
        _recordar_clase(p, nombre, firma_padre, [], padre or "")
    return Resultado(cabecera, define=[(nombre, "clase")], ambito="clase", nombre=nombre)


def _registro(v: Valores, p: Any) -> Optional[Resultado]:
    """«ficha Libro con título y autor»: una clase que solo guarda datos."""
    nombre: str = v["nombre"]
    if not _nombre_de_clase_valido(p, nombre):
        return None
    campos = _con_valor_inicial(list(v.get("params") or []))
    campos = [x for x in campos if x.defecto is None] + [x for x in campos if x.defecto is not None]
    lineas: List[str] = []
    for x in campos:
        atributo = _atributo(x.nombre)
        if x.defecto is None:
            lineas.append("%s: object" % atributo)
        elif x.defecto.tipo in _MUTABLES:
            lineas.append("%s: object = dataclasses.field(default_factory=lambda: %s)" % (atributo, x.defecto.codigo))
        else:
            lineas.append("%s: object = %s" % (atributo, x.defecto.codigo))
    codigo = "@dataclasses.dataclass(repr=False)\nclass %s:\n%s" % (
        nombre,
        "\n".join("    " + linea for linea in (lineas or ["pass"])),
    )
    firma = [
        (_atributo(x.nombre), "%s=%s" % (_atributo(x.nombre), x.defecto.codigo) if x.defecto else _atributo(x.nombre),
         x.defecto is not None)
        for x in campos
    ]
    _recordar_clase(p, nombre, firma, [], "")
    return Resultado(codigo, define=[(nombre, "clase")], importa=frozenset(["dataclasses"]))


def _tiene_datos(v: Valores, p: Any) -> Optional[Resultado]:
    """«tiene nombre y edad» dentro de una clase: lo que guarda cada objeto al crearlo."""
    clase = p.sim.clase
    nuevos = _con_valor_inicial(list(v.get("params") or []))
    if not clase or not nuevos:
        return None
    guardado = _leer(p, _CLAVE_CLASE + clase) or {}
    padre = guardado.get("padre") or None
    if guardado.get("init") and guardado.get("nombres") is not None:
        firma = [(n, c, "=" in c) for n, c in zip(guardado["nombres"], guardado["firma"])]
        conocidos = {n for n, _, _ in firma}
        mas_firma, mas_lineas = _firma_y_datos([x for x in nuevos if x.nombre not in conocidos])
        firma = _ordenar_firma(firma + mas_firma)
        lineas = list(guardado["init"]) + mas_lineas
    else:
        firma, lineas = _init_de_clase(p, padre, nuevos)
    _recordar_clase(p, clase, firma, lineas, padre or "")
    return Resultado(_definicion_init(firma, lineas))


def _tiene_fijo(v: Valores, p: Any) -> Optional[Resultado]:
    """«tiene 4 patas» dentro de una clase: todos los objetos tienen ese dato igual."""
    valor: Nodo = v["valor"]
    if not valor.es_literal or valor.desconocidas or valor.tipo not in ("int", "float", "bool", "str"):
        return None
    return _para_todos(v, p)


def _nombre_compuesto(p: Any, verbo: str, resto: str) -> Optional[str]:
    """«sabe mostrar datos» → ``mostrar_datos``. Un nombre de varias palabras que
    empieza por un verbo de orden («mostrar», «leer», «contar»...) no vale como
    nombre suelto (sería otra orden), pero detrás de «sabe» o «método» sí."""
    from ..parser import PALABRAS_FUNCION, VERBOS_MOSTRAR

    primera = normalizar(verbo)
    if not primera.endswith(("ar", "er", "ir")) or len(primera) < 4:
        return None  # solo verbos en infinitivo
    if primera not in VERBOS_MOSTRAR and primera not in p.dic.claves_bloque:
        return None  # ese nombre ya lo lee la forma de siempre
    for palabra in normalizar(resto).split("_"):
        if (
            palabra in VERBOS_MOSTRAR
            or palabra in PALABRAS_FUNCION
            or palabra in p.dic.claves_sentencia
            or palabra in p.dic.claves_bloque
            or palabra in p.dic.claves_continuacion
        ):
            return None
    return verbo + "_" + resto


def _definir_metodo(v: Valores, p: Any) -> Optional[Resultado]:
    if "verbo" in v:
        compuesto = _nombre_compuesto(p, v["verbo"], v["resto"])
        if compuesto is None:
            return None
        nombre = compuesto
    else:
        nombre = v["nombre"]
    parametros: List[Parametro] = list(v.get("params") or [])
    if nombre.startswith("__"):
        return None
    _empezar_metodo(p, nombre, [x.nombre for x in parametros])
    _registrar_verbos(p, nombre)
    return Resultado(
        "def %s(%s):" % (nombre, ", ".join(["self"] + [x.codigo for x in parametros])),
        define=[(nombre, "func")],
        define_dentro=[(x.nombre, x.defecto.tipo if x.defecto is not None else None) for x in parametros],
        ambito="funcion",
        nombre=nombre,
    )


def _llamada_al_padre(lineas: Sequence[str]) -> Optional[str]:
    """Lo que se le pasa a la clase de arriba en ``lineas`` (si se le pasa algo)."""
    for linea in lineas:
        if linea.startswith("super().__init__(") and linea.endswith(")"):
            return linea[len("super().__init__("):-1]
    return None


def _constructor(v: Valores, p: Any) -> Resultado:
    """«al crear con nombre»: lo que se hace al crear cada objeto.

    Si la clase ya guardaba datos («clase Perro con nombre») o sale de otra
    («hija de Animal»), se siguen guardando: así no se pierde nada.
    """
    propios: List[Parametro] = list(v.get("params") or [])
    clase = p.sim.clase or ""
    guardado = _leer(p, _CLAVE_CLASE + clase) or {}
    firma: List[Tuple[str, str, bool]] = []
    lineas: List[str] = []
    if guardado.get("init") and guardado.get("nombres") is not None:
        firma = [(n, c, "=" in c) for n, c in zip(guardado["nombres"], guardado["firma"])]
        lineas = list(guardado["init"])
    elif guardado.get("padre"):
        heredados = _datos_de_clase(p, guardado["padre"])
        if heredados is not None:
            firma = [(n, c, "=" in c) for n, c in heredados]
            lineas = ["super().__init__(%s)" % ", ".join(n for n, _ in heredados)]
    conocidos = {n for n, _, _ in firma}
    nuevos = [(x.nombre, x.codigo, x.defecto is not None) for x in propios if x.nombre not in conocidos]
    firma = _ordenar_firma(firma + nuevos)
    nombres = [n for n, _, _ in firma]
    if clase:
        _recordar_clase(p, clase, firma, lineas, guardado.get("padre", ""))
    _empezar_metodo(p, "__init__", nombres, _llamada_al_padre(lineas))
    return Resultado(
        _bloque_metodo("def __init__(%s):" % ", ".join(["self"] + [c for _, c, _ in firma]), lineas),
        define_dentro=[(n, None) for n in nombres],
        ambito="funcion",
        nombre="__init__",
    )


def _al_mostrar(v: Valores, p: Any) -> Resultado:
    """«al mostrarlo:» y lo de dentro: cómo se enseña el objeto.

    Lo que devuelva se convierte en texto (si devuelve su edad, un número,
    se ve el número; en Python tal cual daría un error).
    """
    _empezar_metodo(p, "__repr__", [])
    return Resultado("@_es.clases_texto\ndef __repr__(self):", ambito="funcion", nombre="__repr__")


def _sin_clases(sim: Any) -> Any:
    """Unos símbolos en los que las palabras no son clases («perro» no es la clase Perro)."""
    buscar = sim.buscar

    def buscar_sin_clases(palabra: str) -> Any:
        encontrado = buscar(palabra)
        return None if encontrado is not None and encontrado[1] == "clase" else encontrado

    sim._clases = {}
    sim.buscar = buscar_sin_clases
    sim.buscar_clase = lambda palabra: None
    return sim


def _dentro_de_metodo(p: Any, parametros: Sequence[Tuple[str, Optional[str]]] = (), clases: bool = True) -> Any:
    """Un analizador para leer un trozo de la frase como si estuviera dentro de un método."""
    from ..parser import Parser

    sim = p.sim.entrar("funcion")
    for nombre, tipo in parametros:
        sim.definir(nombre, tipo)
    if not clases:
        _sin_clases(sim)
    return Parser(p.dic, sim, p.linea, p.t)


def _como_texto(sub: Any, i: int, j: int) -> Nodo:
    n = sub.expresion_completa(i, j)
    if n is None or n.desconocido or n.dudoso or n.desconocidas or n.tipo == "bool":
        n = sub.plantilla(i, j)
    return n


def _se_muestra_como(v: Valores, p: Any) -> Optional[Resultado]:
    """«se muestra como su nombre»: el método entero en una línea."""
    texto: Nodo = v["x"]
    sub = _dentro_de_metodo(p, clases=False)
    n = _como_texto(sub, texto.inicio, texto.fin)
    valor = n.codigo if n.tipo == "str" else "_es.texto(%s)" % n.codigo
    return Resultado("def __repr__(self):\n    return %s" % valor, importa=n.importa)


def _comparar_por(operador: str, metodo: str):
    """«se ordenan por edad», «son iguales si tienen el mismo nombre»."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        atributos: List[str] = list(v["attrs"])
        if not atributos:
            return None
        if operador == "<":
            izquierda = ", ".join("self.%s" % a for a in atributos)
            derecha = ", ".join("otro.%s" % a for a in atributos)
            if len(atributos) > 1:
                izquierda, derecha = "(%s)" % izquierda, "(%s)" % derecha
            condicion = "%s < %s" % (izquierda, derecha)
        else:
            condicion = " and ".join("self.%s == otro.%s" % (a, a) for a in atributos)
        return Resultado("def %s(self, otro):\n    return %s" % (metodo, condicion))

    return codigo


def _comparar_si(metodo: str):
    """«es menor que otro si su edad es menor que la edad de otro»."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        texto: Nodo = v["cond"]
        sub = _dentro_de_metodo(p, [("otro", "objeto")], clases=False)
        condicion = sub.expresion_completa(texto.inicio, texto.fin, True)
        if condicion is None or condicion.desconocido or condicion.dudoso or condicion.desconocidas:
            return None
        return Resultado("def %s(self, otro):\n    return %s" % (metodo, condicion.codigo), importa=condicion.importa)

    return codigo


def _para_todos(v: Valores, p: Any) -> Optional[Resultado]:
    """«todos los perros tienen 4 patas»: un dato que comparten todos."""
    atributo: str = v["attr"]
    valor: Optional[Nodo] = v.get("valor")
    if valor is not None and (valor.desconocido or valor.dudoso):
        return None
    return Resultado("%s = %s" % (atributo, valor.codigo if valor is not None else "True"), define=[(atributo, None)])


def _dato_inicial(v: Valores, p: Any) -> Optional[Resultado]:
    """«sus trucos valen lista vacía» en la clase: cada objeto tiene su propia lista."""
    destino: Destino = v["destino"]
    valor: Nodo = v["valor"]
    a, _ = p.actual
    if p.t[a].tipo != PALABRA or p.t[a].clave not in ("su", "sus", "mi", "mis"):
        return None
    if not destino.simple or valor.tipo not in _MUTABLES or valor.desconocido:
        return None  # lo de siempre: un dato de la clase
    return Resultado(
        "%s = _es.clases_por_objeto(%s)" % (destino.codigo, valor.codigo),
        define=[(n, valor.tipo) for n in destino.nuevos],
    )


# ---------------------------------------------------------------------------
# Usar objetos
# ---------------------------------------------------------------------------


def _objeto(p: Any, codigo: str, hijos: Sequence[Nodo]) -> Nodo:
    """Un objeto nuevo. Los datos que se le dan sueltos («un Perro llamado Rex»)
    son textos a propósito: no cuentan como palabras desconocidas."""
    return p.nodo(codigo, "objeto", list(hijos)).con(desconocidas=())


def un_solo_objeto(x: Nodo, p: Any) -> bool:
    """«un Producto con pan, 1.5 y 10»: un objeto con sus datos, no tres cosas sueltas.

    Solo si la clase pide (al menos) tantos datos como se le dan: en «un
    Perro con Rex, 5 y 6», el 5 y el 6 son otras cosas.
    """
    if x.tipo != "objeto" or x.desconocido:
        return False
    try:
        llamada = ast.parse(x.codigo, mode="eval").body
    except SyntaxError:
        return False
    if not (isinstance(llamada, ast.Call) and isinstance(llamada.func, ast.Name)):
        return False
    datos = _datos_de_clase(p, llamada.func.id)
    return datos is not None and len(llamada.args) + len(llamada.keywords) <= len(datos)


def _crear(p: Any, clase: str, argumentos: Sequence[Nodo], hijos: Sequence[Nodo] = ()) -> Optional[Nodo]:
    """``Clase(datos)``. Si la clase no pide tantos datos y lo que sobra son otros
    objetos («nuevo Perro con Rex y nuevo Perro con Toby»), son varios objetos:
    dentro de una lista, la lista los separa (aquí no vale); suelto, una lista."""
    datos = _datos_de_clase(p, p.sim.buscar_clase(clase) or clase)
    if datos is not None and len(argumentos) > len(datos):
        sobran = list(argumentos[len(datos):])
        if all(a.tipo == "objeto" for a in sobran):
            if getattr(p, "en_lista", 0) > 0:
                return None
            propios = list(argumentos[:len(datos)])
            primero = _objeto(p, "%s(%s)" % (clase, ", ".join(a.codigo for a in propios)), list(hijos) + propios)
            return p.nodo("[%s]" % ", ".join([primero.codigo] + [a.codigo for a in sobran]), "list", [primero] + sobran)
    return _objeto(p, "%s(%s)" % (clase, ", ".join(a.codigo for a in argumentos)), list(hijos) + list(argumentos))


def _nuevo(v: Valores, p: Any) -> Optional[Nodo]:
    nombre: str = v["c"]
    if p.sim.buscar_clase(nombre) is None and not isinstance(getattr(builtins, nombre, None), type):
        return None
    return _crear(p, nombre, list(v.get("args") or []))


def _nuevo_con_nombres(v: Valores, p: Any) -> Optional[Nodo]:
    """«nuevo Perro con nombre Rex y edad 3» → con el nombre de cada dato."""
    nombre: str = v["c"]
    if p.sim.buscar_clase(nombre) is None:
        return None
    datos = _datos_de_clase(p, nombre)
    if not datos:
        return None
    conocidos = {normalizar(n): n for n, _ in datos}
    partes: List[str] = []
    hijos: List[Nodo] = []
    for clave, valor in v["kw"]:
        real = conocidos.get(normalizar(str(clave.valor)))
        if real is None or real in [x.split("=")[0] for x in partes]:
            return None
        partes.append("%s=%s" % (real, valor.codigo))
        hijos.append(valor)
    return _objeto(p, "%s(%s)" % (nombre, ", ".join(partes)), hijos)


def _llamado_con_datos(v: Valores, p: Any) -> Optional[Nodo]:
    """«un Perro llamado Rex con edad 3»: el nombre es el primer dato; los demás, por su nombre."""
    nombre: str = v["c"]
    if p.sim.buscar_clase(nombre) is None:
        return None
    datos = _datos_de_clase(p, nombre)
    if not datos or len(datos) < 2:
        return None
    primero: Nodo = v["n"]
    conocidos = {normalizar(n): n for n, _ in datos[1:]}
    partes: List[str] = [primero.codigo]
    hijos: List[Nodo] = [primero]
    for clave, valor in v["kw"]:
        real = conocidos.get(normalizar(str(clave.valor)))
        if real is None or real in [x.split("=")[0] for x in partes[1:]]:
            return None
        partes.append("%s=%s" % (real, valor.codigo))
        hijos.append(valor)
    return _objeto(p, "%s(%s)" % (nombre, ", ".join(partes)), hijos)


def _llamado(v: Valores, p: Any) -> Optional[Nodo]:
    """«un Perro llamado Rex»."""
    clase: Nodo = v["c"]
    if clase.tipo != "clase" or not clase.nombre_simple:
        return None
    return _crear(p, clase.codigo, list(v.get("args") or []), [clase])


def _objeto_conocido(p: Any, nombre: str) -> Optional[str]:
    encontrado = p.sim.buscar(nombre)
    if encontrado is None or encontrado[1] not in (None, "objeto", "clase"):
        return None
    return encontrado[0]


def _llamada(objeto: str, metodo: str, argumentos: Sequence[Nodo]) -> str:
    return "%s.%s(%s)" % (objeto, metodo, ", ".join(a.codigo for a in argumentos))


def _pedir_metodo(v: Valores, p: Any) -> Optional[str]:
    """«haz que rex ladre», «dile a rex que salude a Ana», «haz que rex ladre 3 veces»."""
    objeto = _objeto_conocido(p, v["obj"])
    if objeto is None:
        return None
    argumentos = list(v.get("args") or [])
    metodo = _metodo_de_varias_palabras(p, objeto, v["verbo"], v.get("args"))
    if metodo is not None:
        argumentos = []
    else:
        metodo = _buscar_metodo(p, objeto, v["verbo"])
    if metodo is None:
        return None
    llamada = _llamada(objeto, metodo, argumentos)
    veces: Optional[Nodo] = v.get("n")
    if veces is None:
        return llamada
    if veces.desconocido or veces.tipo not in (None, "int"):
        return None
    return "for _ in range(%s):\n    %s" % (veces.codigo, llamada)


def _metodo_de_varias_palabras(p: Any, objeto: str, verbo: str, detras: Any) -> Optional[str]:
    """«haz que ana muestre datos» → el método «mostrar datos»: el verbo y una o
    dos palabras sueltas de detrás (si hay un método que se llame así)."""
    inicio, fin = getattr(detras, "inicio", None), getattr(detras, "fin", None)
    if inicio is None or fin is None or not 0 < fin - inicio <= 2:
        return None
    if any(p.t[k].tipo != PALABRA for k in range(inicio, fin)):
        return None
    metodo = _buscar_metodo(p, objeto, "_".join([verbo] + [p.t[k].original for k in range(inicio, fin)]))
    return metodo if metodo is not None and "_" in metodo else None


def _llamar_metodo(v: Valores, p: Any) -> Optional[str]:
    """«llama al método ladrar de rex», «llama a ladrar de rex», «llama a mostrar datos de rex»."""
    objeto = _objeto_conocido(p, v["obj"])
    if objeto is None:
        return None
    if "resto" in v:
        v = dict(v, m="%s_%s" % (v["m"], v["resto"]))
    metodo = _buscar_metodo(p, objeto, v["m"])
    if metodo is None:
        a, b = p.actual
        dicho = any(p.t[k].clave in ("metodo", "accion") for k in range(a, b))
        if not dicho:
            return None  # sin decir «método», tiene que ser uno que se conozca
        metodo = v["m"]
    return _llamada(objeto, metodo, list(v.get("args") or []))


def _mi_metodo(v: Valores, p: Any) -> Optional[str]:
    """«llama a mi método ladrar» dentro de un método: otro método del mismo objeto."""
    metodo = _buscar_metodo(p, None, v["m"]) or v["m"]
    return _llamada("self", metodo, list(v.get("args") or []))


def _copia_objeto(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if x.tipo != "objeto":
        return None
    return p.nodo("copy.copy(%s)" % x.codigo, "objeto", [x], importa=("copy",))


def _datos_objeto(v: Valores, p: Any) -> Optional[Nodo]:
    x: Nodo = v["x"]
    if x.tipo != "objeto":
        return None
    return p.nodo("vars(%s)" % x.codigo, "dict", [x])


# ---------------------------------------------------------------------------
# La clase de la que sale («el padre»)
# ---------------------------------------------------------------------------


def _argumentos_padre(p: Any, metodo: Dict[str, Any], dados: Optional[Sequence[Nodo]]) -> Optional[str]:
    if dados:
        return ", ".join(a.codigo for a in dados)
    propios = list(metodo.get("parametros", []))
    if metodo.get("nombre") == "__init__":
        guardado = _leer(p, _CLAVE_CLASE + (p.sim.clase or "")) or {}
        heredados = _datos_de_clase(p, guardado.get("padre"))
        if heredados is not None:
            return ", ".join(n for n, _ in heredados if n in propios)
    return ", ".join(propios)


def _ya_se_hizo(p: Any, metodo: Dict[str, Any], texto: str) -> bool:
    """True si al crear ya se le pasó eso mismo a la clase de arriba (y lo apunta)."""
    if metodo.get("nombre") != "__init__" or metodo.get("super_auto") is None:
        return False
    if metodo["super_auto"].replace(" ", "") != texto.replace(" ", ""):
        return False
    _guardar(p, _CLAVE_ACTUAL, dict(metodo, super_auto=None))
    return True


def _como_el_padre(v: Valores, p: Any) -> Optional[Nodo]:
    """«lo mismo que el padre»: lo que devuelve este mismo método en la clase de la que sale."""
    metodo = _metodo_actual(p)
    if metodo is None:
        return None
    argumentos = list(v.get("args") or [])
    texto = _argumentos_padre(p, metodo, argumentos)
    if texto is None:
        return None
    return p.nodo("super().%s(%s)" % (metodo["nombre"], texto), None, argumentos)


def _hacer_como_el_padre(v: Valores, p: Any) -> Optional[str]:
    """«haz lo mismo que el padre»: hace lo que hace este mismo método en la clase de la que sale."""
    metodo = _metodo_actual(p)
    if metodo is None:
        return None
    texto = _argumentos_padre(p, metodo, list(v.get("args") or []))
    if texto is None:
        return None
    if _ya_se_hizo(p, metodo, texto):
        return "pass"  # al crear ya se hizo: no hace falta repetirlo
    return "super().%s(%s)" % (metodo["nombre"], texto)


def _crear_como_el_padre(v: Valores, p: Any) -> Optional[str]:
    """«créate como el padre con nombre»: lo que hace la clase de la que sale al crear."""
    metodo = _metodo_actual(p) or {"nombre": "__init__", "parametros": []}
    texto = _argumentos_padre(p, dict(metodo, nombre="__init__"), list(v.get("args") or [])) or ""
    if _ya_se_hizo(p, metodo, texto):
        return "pass"  # al crear ya se hizo: no hace falta repetirlo
    return "super().__init__(%s)" % texto


def _metodo_del_padre(v: Valores, p: Any) -> Optional[Nodo]:
    """«llama al saludar del padre» → el «saludar» de la clase de la que sale."""
    nombre = v["m"]
    if isinstance(nombre, Nodo):
        if not (nombre.nombre_simple or (nombre.desconocido and len(nombre.desconocidas) == 1)):
            return None
        nombre = nombre.nombre_simple or str(nombre.valor)
    nombre = normalizar(nombre)
    if not nombre.isidentifier():
        return None
    metodo = _buscar_metodo(p, None, nombre) or nombre
    argumentos = list(v.get("args") or [])
    return p.nodo("super().%s(%s)" % (metodo, ", ".join(a.codigo for a in argumentos)), None, argumentos)


#: Cómo empieza una clase. «define la clase» va aparte, con más palabras
#: fijas, para que gane a «define» (una función).
_CLASE = (
    "(clase|la clase|una clase|nueva clase|una nueva clase) [llamada|que se llama]",
    "(define|crea) (la|una|una nueva) clase [llamada|que se llama]",
)

ENTRADAS: List[Entrada] = [
    # --- Definir una clase ----------------------------------------------------
    Entrada(
        python="class",
        formas=[x + " {nombre:clase} [<clase_datos> {params:parametros}]" for x in _CLASE],
        codigo=_clase,
        clase="bloque",
        bloque="clase",
        descripcion="Crea una clase: un molde para hacer objetos que guardan sus datos y saben hacer cosas",
        nota="Con «con nombre y edad» cada objeto guarda esos datos al crearse; «puntos 0» empieza en 0.",
        ejemplos=[
            (
                "clase Perro con nombre y edad",
                "class Perro:\n    def __init__(self, nombre, edad):\n        self.nombre = nombre\n        self.edad = edad\n    pass",
            ),
            ("clase Punto con x e y", "class Punto:\n    def __init__(self, x, y):\n        self.x = x\n        self.y = y\n    pass"),
            ("clase Jugador con nombre y puntos 0",
             "class Jugador:\n    def __init__(self, nombre, puntos=0):\n        self.nombre = nombre\n        self.puntos = puntos\n    pass"),
        ],
    ),
    Entrada(
        python="class Hija(Padre)",
        formas=[
            x + " {nombre:clase} <clase_padre> {padre:%s} [<clase_datos> {params:parametros}]" % padre
            for x in _CLASE
            for padre in ("error", "clase")
        ],
        codigo=_clase,
        clase="bloque",
        bloque="clase",
        descripcion="Crea una clase que sale de otra: tiene todo lo de la otra y lo que se le añada",
        nota="Si la de arriba ya guarda datos, la nueva también los pide y los guarda igual. "
        "Una clase hija de «error» sirve para avisar de errores propios.",
        ejemplos=[
            (
                "clase Animal con nombre\nfin\nclase Perro hija de Animal\n  sabe ladrar\n    muestra guau",
                "class Animal:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    pass\n"
                "class Perro(Animal):\n    def ladrar(self):\n        print('guau')",
            ),
            (
                "clase Animal con nombre\nfin\nclase Gato que es un Animal con color",
                "class Animal:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    pass\n"
                "class Gato(Animal):\n    def __init__(self, nombre, color):\n        super().__init__(nombre)\n"
                "        self.color = color\n    pass",
            ),
            ("clase SinSaldo hija de error", "class SinSaldo(Exception):\n    pass"),
        ],
    ),
    Entrada(
        python="@dataclass",
        formas=[
            "(ficha|la ficha|una ficha|registro|el registro|un registro|estructura|la estructura) [llamada|llamado|que se llama] {nombre:clase} (con|con los datos|con los campos|que tiene|que guarda|tiene|guarda) {params:parametros}",
        ],
        codigo=_registro,
        clase="sentencia",
        descripcion="Crea una ficha: una clase que solo guarda datos; dos fichas con los mismos datos "
        "cuentan como iguales",
        ejemplos=[
            (
                "ficha Libro con título, autor y año",
                "import dataclasses\n@dataclasses.dataclass(repr=False)\nclass Libro:\n    titulo: object\n    autor: object\n    año: object",
            ),
            (
                "registro Jugador con nombre y puntos 0",
                "@dataclasses.dataclass(repr=False)\nclass Jugador:\n    nombre: object\n    puntos: object = 0",
            ),
        ],
    ),
    # --- Dentro de la clase -------------------------------------------------
    Entrada(
        python="def __init__(self, datos)",
        formas=["(tiene|tienen|guarda|guardan) {params:parametros}"],
        codigo=_tiene_datos,
        clase="sentencia",
        contexto="clase",
        descripcion="Dentro de una clase, dice qué datos guarda cada objeto: se dan al crearlo",
        ejemplos=[
            (
                "clase Perro\n  tiene nombre y edad",
                "class Perro:\n    def __init__(self, nombre, edad):\n        self.nombre = nombre\n        self.edad = edad",
            ),
        ],
    ),
    Entrada(
        python="atributo = valor (de la clase)",
        formas=[
            "(todos|todas) [{quienes:nombre}] (tienen|llevan|comparten) [{valor:expr}] {attr:nombre}",
        ],
        codigo=_para_todos,
        clase="sentencia",
        contexto="clase",
        descripcion="Un dato que comparten todos los objetos de la clase",
        ejemplos=[
            ("clase Perro: todos los perros tienen 4 patas", "class Perro:\n    patas = 4"),
            ("clase Perro: todos tienen cola", "class Perro:\n    cola = True"),
        ],
    ),
    Entrada(
        python="atributo = número (de la clase)",
        formas=["(tiene|tienen|lleva|llevan) {valor:expr} {attr:nombre}"],
        codigo=_tiene_fijo,
        clase="sentencia",
        contexto="clase",
        descripcion="Un dato fijo de cada objeto de la clase, el mismo para todos: «tiene 4 patas»",
        ejemplos=[("clase Perro\n  tiene 4 patas", "class Perro:\n    patas = 4")],
    ),
    Entrada(
        python="def método(self)",
        formas=[
            "(<clase_metodo>|<funcion>) [llamado|llamada|que se llama|de nombre] {nombre:nombre} [<clase_recibe> {params:parametros}] [:]",
            "(<clase_metodo>|<funcion>) [llamado|llamada|que se llama|de nombre] {verbo:nombre} {resto:nombre} [<clase_recibe> {params:parametros}] [:]",
        ],
        codigo=_definir_metodo,
        clase="bloque",
        bloque="funcion",
        contexto="clase",
        descripcion="Lo que sabe hacer cada objeto de la clase (un método)",
        nota="Dentro, «su nombre» o «mi nombre» es el dato del propio objeto.",
        ejemplos=[
            ("clase Perro: sabe ladrar: muestra guau", "class Perro:\n    def ladrar(self):\n        print('guau')"),
            ("clase Perro: método saludar a otro: muestra hola otro",
             "class Perro:\n    def saludar(self, otro):\n        print(f'hola {_es.texto(otro)}')"),
            ("clase Perro: puede correr con metros: muestra metros",
             "class Perro:\n    def correr(self, metros):\n        print(metros)"),
            ("clase Persona: sabe mostrar datos: muestra hola",
             "class Persona:\n    def mostrar_datos(self):\n        print('hola')"),
        ],
    ),
    Entrada(
        python="def __init__(self)",
        formas=["<clase_crear> [(con|recibe|que recibe|a partir de|dado|dados) {params:parametros}] [:]"],
        codigo=_constructor,
        clase="bloque",
        bloque="funcion",
        contexto="clase",
        descripcion="Lo que se hace al crear cada objeto",
        nota="Si la clase ya guarda datos («clase Perro con nombre»), los sigue guardando.",
        ejemplos=[
            ("clase Perro: al crear: su energía vale 10",
             "class Perro:\n    def __init__(self):\n        self.energia = 10"),
            ("clase Perro: al nacer con nombre: su nombre vale nombre",
             "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre"),
        ],
    ),
    Entrada(
        python="def __repr__(self)",
        formas=["<clase_mostrar> [:]"],
        codigo=_al_mostrar,
        clase="bloque",
        bloque="funcion",
        contexto="clase",
        descripcion="Cómo se enseña cada objeto al mostrarlo: lo que devuelva es lo que se ve",
        ejemplos=[
            ("clase Perro con nombre: al mostrarlo: devuelve su nombre",
             "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n"
             "    @_es.clases_texto\n    def __repr__(self):\n        return self.nombre"),
        ],
    ),
    Entrada(
        python="def __repr__(self): return ...",
        formas=[
            "(se muestra como|se ve como|se ensena como|se escribe como) {x:texto}",
            "<clase_mostrar> (devuelve|muestra|di|dice|pon|escribe|sale|se ve|aparece|ensena|es|da) {x:texto}",
        ],
        codigo=_se_muestra_como,
        clase="sentencia",
        contexto="clase",
        descripcion="Cómo se enseña cada objeto, dicho en una línea",
        ejemplos=[
            ("clase Perro con nombre: se muestra como perro su nombre",
             "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n"
             "    def __repr__(self):\n        return f'perro {_es.texto(self.nombre)}'"),
            ("clase Perro con nombre: al mostrarlo devuelve su nombre",
             "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n"
             "    def __repr__(self):\n        return _es.texto(self.nombre)"),
        ],
    ),
    Entrada(
        python="def __lt__(self, otro)",
        formas=["(se ordenan|se ordena|se comparan|se compara) (por|segun) {attrs:nombres}"],
        codigo=_comparar_por("<", "__lt__"),
        clase="sentencia",
        contexto="clase",
        descripcion="Cómo se ordenan los objetos de la clase (para poder ordenar una lista de ellos)",
        ejemplos=[
            ("clase Perro con nombre y edad: se ordenan por edad",
             "class Perro:\n    def __init__(self, nombre, edad):\n        self.nombre = nombre\n        self.edad = edad\n"
             "    def __lt__(self, otro):\n        return self.edad < otro.edad"),
        ],
    ),
    Entrada(
        python="def __eq__(self, otro)",
        formas=[
            "(son iguales|son el mismo|son lo mismo) (si|cuando) (tienen|tiene) [el|la|los|las] (mismo|misma|mismos|mismas) {attrs:nombres}",
            "{quienes:nombre} (son iguales|son el mismo|son lo mismo) (si|cuando) (tienen|tiene) [el|la|los|las] (mismo|misma|mismos|mismas) {attrs:nombres}",
            "(es igual a otro|es igual que otro) (si|cuando) (tienen|tiene) [el|la|los|las] (mismo|misma|mismos|mismas) {attrs:nombres}",
        ],
        codigo=_comparar_por("==", "__eq__"),
        clase="sentencia",
        contexto="clase",
        descripcion="Cuándo dos objetos de la clase cuentan como iguales",
        ejemplos=[
            ("clase Punto con x e y: son iguales si tienen la misma x e y",
             "class Punto:\n    def __init__(self, x, y):\n        self.x = x\n        self.y = y\n"
             "    def __eq__(self, otro):\n        return self.x == otro.x and self.y == otro.y"),
        ],
    ),
    Entrada(
        python="def __lt__(self, otro): return ...",
        formas=[
            "(es menor que otro|va antes que otro|va delante de otro|es mas pequeño que otro) (si|cuando) {cond:texto}",
        ],
        codigo=_comparar_si("__lt__"),
        clase="sentencia",
        contexto="clase",
        descripcion="Cuándo un objeto va antes que otro al ordenar, con una condición",
        ejemplos=[
            ("clase Perro con edad: es menor que otro si su edad es menor que la edad de otro",
             "class Perro:\n    def __init__(self, edad):\n        self.edad = edad\n"
             "    def __lt__(self, otro):\n        return self.edad < otro.edad"),
        ],
    ),
    Entrada(
        python="def __eq__(self, otro): return ...",
        formas=["(es igual a otro|es igual que otro|es el mismo que otro) (si|cuando) {cond:texto}"],
        codigo=_comparar_si("__eq__"),
        clase="sentencia",
        contexto="clase",
        descripcion="Cuándo un objeto cuenta como igual a otro, con una condición",
        ejemplos=[
            ("clase Perro con nombre: es igual a otro si su nombre es igual al nombre de otro",
             "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n"
             "    def __eq__(self, otro):\n        return self.nombre == otro.nombre"),
        ],
    ),
    Entrada(
        python="atributo propio de cada objeto",
        formas=["{destino:destino} [ahora] (vale|valen|es|son|=) {valor:valor}"],
        codigo=_dato_inicial,
        clase="sentencia",
        contexto="clase",
        texto_en=("valor",),
        descripcion="Un dato con el que empieza cada objeto; si es una lista, cada uno tiene la suya",
        ejemplos=[
            ("clase Perro: sus trucos valen lista vacía", "class Perro:\n    trucos = _es.clases_por_objeto([])"),
        ],
    ),
    # --- La clase de arriba -------------------------------------------------
    Entrada(
        python="super().método(...)",
        formas=[
            "(haz|hacer) (lo mismo que|igual que|como|lo que hace) <clase_super> [<clase_pasando> {args:lista}]",
        ],
        codigo=_hacer_como_el_padre,
        clase="sentencia",
        contexto="metodo",
        descripcion="Hace lo mismo que la clase de la que sale (en el método en el que se está)",
        ejemplos=[
            (
                "clase Animal\n  sabe hablar\n    muestra hola\nclase Perro hija de Animal\n  sabe hablar\n"
                "    haz lo mismo que el padre\n    muestra guau",
                "class Animal:\n    def hablar(self):\n        print('hola')\nclass Perro(Animal):\n"
                "    def hablar(self):\n        super().hablar()\n        print('guau')",
            ),
        ],
    ),
    Entrada(
        python="super().método(...) (valor)",
        formas=["(lo mismo que|igual que|como) <clase_super> [<clase_pasando> {args:lista}]"],
        codigo=_como_el_padre,
        contexto="metodo",
        descripcion="Lo que devuelve este mismo método en la clase de la que sale",
        ejemplos=[
            (
                "clase Animal\n  sabe hablar\n    devuelve hola\nclase Perro hija de Animal\n  sabe hablar\n"
                "    devuelve lo mismo que el padre",
                "class Animal:\n    def hablar(self):\n        return 'hola'\nclass Perro(Animal):\n"
                "    def hablar(self):\n        return super().hablar()",
            ),
        ],
    ),
    Entrada(
        python="super().__init__(...)",
        formas=[
            "(crea|create|nace|inicia|iniciate|empieza|construye|construyete) como <clase_super> [<clase_pasando> {args:lista}]",
        ],
        codigo=_crear_como_el_padre,
        clase="sentencia",
        contexto="metodo",
        descripcion="Al crear el objeto, hace lo que hace al crear la clase de la que sale",
        nota="Si al crear ya se le pasan los datos a la clase de arriba, no se repite.",
        ejemplos=[
            (
                "clase Animal con nombre\nfin\nclase Perro hija de Animal\n  al crear con nombre\n"
                "    créate como el padre con nombre\n    su energía vale 10",
                "class Animal:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    pass\n"
                "class Perro(Animal):\n    def __init__(self, nombre):\n        super().__init__(nombre)\n"
                "        pass\n        self.energia = 10",
            ),
        ],
    ),
    Entrada(
        python="super().otro_método(...)",
        formas=[
            "(<clase_llamar>|haz) [el|la] [metodo|accion] {m:nombre} (de|del) <clase_super> [<clase_pasando> {args:lista}]",
        ],
        codigo=_metodo_del_padre,
        clase="sentencia",
        contexto="metodo",
        descripcion="Usa un método de la clase de la que sale",
        ejemplos=[
            (
                "clase Animal\n  sabe comer\n    muestra ñam\nclase Perro hija de Animal\n  sabe cenar\n"
                "    llama al comer del padre",
                "class Animal:\n    def comer(self):\n        print('ñam')\nclass Perro(Animal):\n"
                "    def cenar(self):\n        super().comer()",
            ),
        ],
    ),
    Entrada(
        python="super().otro_método(...) (valor)",
        formas=["{m} (de|del) <clase_super> [<clase_pasando> {args:lista}]"],
        codigo=_metodo_del_padre,
        precedencia=POSTFIJO,
        contexto="metodo",
        descripcion="Lo que devuelve un método de la clase de la que sale",
        ejemplos=[
            (
                "clase Animal\n  sabe hablar\n    devuelve hola\nclase Perro hija de Animal\n  sabe ladrar\n"
                "    devuelve hablar del padre",
                "class Animal:\n    def hablar(self):\n        return 'hola'\nclass Perro(Animal):\n"
                "    def ladrar(self):\n        return super().hablar()",
            ),
        ],
    ),
    Entrada(
        python="self.método(...)",
        formas=[
            "(<clase_llamar>|haz) (mi|su) (metodo|accion) {m:nombre} [<clase_pasando> {args:lista}]",
        ],
        codigo=_mi_metodo,
        clase="sentencia",
        contexto="metodo",
        descripcion="Dentro de un método, usa otro método del mismo objeto",
        ejemplos=[
            (
                "clase Perro\n  sabe ladrar\n    muestra guau\n  sabe saludar\n    llama a mi método ladrar",
                "class Perro:\n    def ladrar(self):\n        print('guau')\n    def saludar(self):\n        self.ladrar()",
            ),
        ],
    ),
    # --- Crear y usar objetos -----------------------------------------------
    Entrada(
        python="Clase(dato=valor)",
        formas=[
            "(nuevo|nueva|un nuevo|una nueva|crea un|crea una|crear un|crear una|otro|otra|un|una) {c:clase} (con|de|con los datos|que tiene|con el|con la) {kw:pares}",
        ],
        codigo=_nuevo_con_nombres,
        tipo="objeto",
        descripcion="Crea un objeto diciendo el nombre de cada dato",
        ejemplos=[
            (
                "clase Perro con nombre y edad\nfin\nrex vale nuevo Perro con nombre Rex y edad 3",
                "class Perro:\n    def __init__(self, nombre, edad):\n        self.nombre = nombre\n        self.edad = edad\n"
                "    pass\nrex = Perro(nombre='Rex', edad=3)",
            ),
            (
                "clase Perro con nombre y edad\nfin\nrex es un Perro con nombre Rex y edad 3",
                "class Perro:\n    def __init__(self, nombre, edad):\n        self.nombre = nombre\n        self.edad = edad\n"
                "    pass\nrex = Perro(nombre='Rex', edad=3)",
            ),
        ],
    ),
    Entrada(
        python="Clase('nombre', dato=valor)",
        formas=[
            "(nuevo|nueva|un nuevo|una nueva|otro|otra|un|una) {c:clase} (llamado|llamada|que se llama|de nombre) {n:valor} (con|de|y con|que tiene|y) {kw:pares}",
        ],
        codigo=_llamado_con_datos,
        tipo="objeto",
        descripcion="Crea un objeto dando su nombre y, además, otros datos",
        ejemplos=[
            (
                "clase Perro con nombre y edad\nfin\nrex es un Perro llamado Rex con edad 3",
                "class Perro:\n    def __init__(self, nombre, edad):\n        self.nombre = nombre\n        self.edad = edad\n"
                "    pass\nrex = Perro('Rex', edad=3)",
            ),
        ],
    ),
    Entrada(
        python="Clase(...)",
        formas=[
            "(nuevo|nueva|un nuevo|una nueva|crea un|crea una|crear un|crear una|otro|otra|instancia de|una instancia de|objeto de|un objeto de|ejemplar de|un ejemplar de) {c:clase} [(con|llamado|llamada|que se llama|de|con los datos) {args:lista}]",
            "(un|una) {c:clase} [(con|llamado|llamada|que se llama|con los datos) {args:lista}]",
        ],
        codigo=_nuevo,
        tipo="objeto",
        descripcion="Crea un objeto de una clase",
        ejemplos=[
            (
                "clase Perro con nombre\nfin\nrex vale nuevo Perro con Rex",
                "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    pass\nrex = Perro('Rex')",
            ),
            ("clase Punto con x e y\nfin\np vale un nuevo Punto con 1 y 2",
             "class Punto:\n    def __init__(self, x, y):\n        self.x = x\n        self.y = y\n    pass\np = Punto(1, 2)"),
        ],
    ),
    Entrada(
        python="Clase('nombre')",
        formas=["{c} (llamado|llamada|que se llama|de nombre) {args:lista}"],
        codigo=_llamado,
        precedencia=POSTFIJO,
        tipo="objeto",
        descripcion="Crea un objeto dando su nombre: «un Perro llamado Rex»",
        ejemplos=[
            ("clase Perro con nombre\nfin\nrex es un Perro llamado Rex",
             "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    pass\nrex = Perro('Rex')"),
        ],
    ),
    Entrada(
        python="objeto.método()",
        formas=[
            "(haz que|hacer que) [el|la] {obj:nombre} [se] {verbo:nombre} (una vez|otra vez|de nuevo)",
            "<clase_pedir> [el|la] {obj:nombre} que [se] {verbo:nombre} (una vez|otra vez|de nuevo)",
            "(haz que|hacer que) [el|la] {obj:nombre} [se] {verbo:nombre} {n:expr} (veces|vez)",
            "<clase_pedir> [el|la] {obj:nombre} que [se] {verbo:nombre} {n:expr} (veces|vez)",
            "(haz que|hacer que) [el|la] {obj:nombre} [se] {verbo:nombre} [(a|al|con|de|del|en|por) {args:lista}]",
            "(haz que|hacer que) [el|la] {obj:nombre} [se] {verbo:nombre} {args:lista}",
            "<clase_pedir> [el|la] {obj:nombre} que [se] {verbo:nombre} [(a|al|con|de|del|en|por) {args:lista}]",
            "<clase_pedir> [el|la] {obj:nombre} que [se] {verbo:nombre} {args:lista}",
        ],
        codigo=_pedir_metodo,
        clase="sentencia",
        descripcion="Le pide a un objeto que haga algo que sabe hacer: «haz que rex ladre»",
        nota="El verbo va conjugado, como se habla: «ladrar» se pide con «ladre» o «ladra».",
        ejemplos=[
            (
                "clase Perro\n  sabe ladrar\n    muestra guau\nrex vale nuevo Perro\nhaz que rex ladre",
                "class Perro:\n    def ladrar(self):\n        print('guau')\nrex = Perro()\nrex.ladrar()",
            ),
            (
                "clase Perro\n  sabe saludar a otro\n    muestra hola otro\nrex vale nuevo Perro\ndile a rex que salude a Ana",
                "class Perro:\n    def saludar(self, otro):\n        print(f'hola {_es.texto(otro)}')\nrex = Perro()\nrex.saludar('Ana')",
            ),
            (
                "clase Perro\n  sabe ladrar\n    muestra guau\nrex vale nuevo Perro\nhaz que rex ladre 3 veces",
                "class Perro:\n    def ladrar(self):\n        print('guau')\nrex = Perro()\nfor _ in range(3):\n    rex.ladrar()",
            ),
        ],
    ),
    Entrada(
        python="objeto.método() (llamándolo)",
        formas=[
            "<clase_llamar> [el|la] [metodo|accion] {m:nombre} (de|del) [el|la] {obj:nombre} [<clase_pasando> {args:lista}]",
            "<clase_llamar> [el|la] [metodo|accion] {m:nombre} {resto:nombre} (de|del) [el|la] {obj:nombre} [<clase_pasando> {args:lista}]",
        ],
        codigo=_llamar_metodo,
        clase="sentencia",
        descripcion="Usa un método de un objeto, nombrándolo: «llama al método ladrar de rex»",
        ejemplos=[
            (
                "clase Perro\n  sabe ladrar\n    muestra guau\nrex vale nuevo Perro\nllama al método ladrar de rex",
                "class Perro:\n    def ladrar(self):\n        print('guau')\nrex = Perro()\nrex.ladrar()",
            ),
            (
                "clase Perro\n  sabe saludar a otro\n    muestra hola otro\nrex vale nuevo Perro\nllama a saludar de rex con Ana",
                "class Perro:\n    def saludar(self, otro):\n        print(f'hola {_es.texto(otro)}')\nrex = Perro()\nrex.saludar('Ana')",
            ),
        ],
    ),
    Entrada(
        python="copy.copy(objeto)",
        formas=["(copia|una copia|copia de|una copia de|un clon de|clon de) {x}"],
        codigo=_copia_objeto,
        tipo="objeto",
        descripcion="Otro objeto igual (una copia), para cambiarlo sin tocar el original",
        ejemplos=[
            (
                "clase Perro con nombre\nfin\nrex vale nuevo Perro con Rex\ntoby vale una copia de rex",
                "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    pass\n"
                "rex = Perro('Rex')\ntoby = copy.copy(rex)",
            ),
        ],
    ),
    Entrada(
        python="vars(objeto)",
        formas=["(datos|los datos|todos los datos|atributos|los atributos|lo que guarda|todo lo que guarda) (de|del) {x}"],
        codigo=_datos_objeto,
        tipo="dict",
        descripcion="Todos los datos que guarda un objeto, con su nombre",
        ejemplos=[
            (
                "clase Perro con nombre\nfin\nrex vale nuevo Perro con Rex\nmuestra los datos de rex",
                "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    pass\n"
                "rex = Perro('Rex')\nprint(vars(rex))",
            ),
        ],
    ),
]
