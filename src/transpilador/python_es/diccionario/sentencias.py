"""Órdenes básicas: mostrar, guardar, pedir, decidir, repetir, funciones, errores..."""

from __future__ import annotations

import ast
import inspect
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from ...normalizar import normalizar
from .. import modulos_es
from ..errores import ErrorEspanol
from ..formas import RELLENO, definir_macros_py
from ..lexico import PALABRA, TEXTO, nombre_python
from ..nodos import Destino, Nodo, Resultado, literal
from . import COMPARACION, Entrada
from . import macros  # noqa: F401  (define los sinónimos <mostrar>, <pedir>...)

CATEGORIA = "Órdenes básicas"

Valores = Dict[str, Any]

definir_macros_py(
    {
        # «para cada n en lista al revés», «recorre frutas hacia atrás»
        "sentencias_al_reves": [
            "al reves", "del reves", "hacia atras", "en orden inverso", "en orden contrario", "desde el final",
            "empezando por el final", "del ultimo al primero", "de atras adelante", "de atras hacia delante",
            "de atras hacia adelante", "de atras para adelante", "empezando por el ultimo", "empezando por la ultima",
            "de la ultima a la primera", "desde el ultimo", "desde la ultima",
        ],
        # «espera a que pulse Enter»
        "sentencias_pulsar": [
            "pulse", "pulses", "presione", "presiones", "toque", "toques", "apriete", "aprietes", "teclee",
            "le de a", "le des a", "le den a", "den a", "de a", "des a",
        ],
        "sentencias_tecla": [
            "enter", "intro", "una tecla", "cualquier tecla", "alguna tecla", "la tecla enter", "la tecla intro",
        ],
        # «cuenta atrás desde 10»
        "sentencias_cuenta_atras": [
            "cuenta atras", "cuenta hacia atras", "cuenta para atras", "cuenta regresiva", "cuenta descendente",
            "cuenta al reves", "contar hacia atras", "contar atras", "haz una cuenta atras",
        ],
        "sentencias_contar": ["cuenta", "contar", "cuenta de nuevo"],
        "sentencias_vacio": ["vacio", "vacia", "vacios", "vacias"],
        "sentencias_elementos": ["elementos", "algo", "cosas", "datos", "valores", "numeros", "palabras", "letras"],
        # «produce x» (dentro de una función que va dando valores)
        "sentencias_producir": [
            "produce", "producir", "entrega", "entregar", "cede", "ceder", "ve dando", "va dando", "yield",
        ],
        # «vuelve a lanzar el error»
        "sentencias_relanzar": [
            "vuelve a lanzar", "volver a lanzar", "relanza", "relanzar", "lanza de nuevo", "lanza otra vez",
            "vuelve a provocar", "deja pasar", "deja seguir", "propaga", "propagar",
        ],
        # «para cada fruta y precio en frutas y numeros a la vez»
        "sentencias_a_la_vez": [
            "a la vez", "juntos", "juntas", "en paralelo", "al mismo tiempo", "emparejados", "emparejadas",
            "por parejas", "de dos en dos a la vez",
        ],
        # «hasta que x sea mayor que 10», «mientras los puntos sean menores que 5»
        "sentencias_sea": ["es", "sea", "sean", "son", "esta", "estan", "este", "esten"],
        "sentencias_mayor": [
            "mayor", "mayores", "mas grande", "mas grandes", "superior", "superiores", "mas alto", "mas alta",
            "mas altos", "mas altas",
        ],
        "sentencias_menor": [
            "menor", "menores", "mas pequeño", "mas pequeña", "mas pequeños", "mas pequeñas", "inferior",
            "inferiores", "mas bajo", "mas baja", "mas bajos", "mas bajas",
        ],
        "sentencias_distinto": ["distinto", "distinta", "distintos", "distintas", "diferente", "diferentes"],
        "sentencias_superar": [
            "supere", "superen", "sobrepase", "sobrepasen", "rebase", "rebasen", "supera", "superan",
            "sobrepasa", "sobrepasan", "rebasa", "rebasan",
        ],
        "sentencias_llegar": ["llegue a", "lleguen a", "llega a", "llegan a", "alcance", "alcancen", "alcanza", "alcanzan"],
        # «edad vale pide la edad»: pedir algo dentro de otra orden
        "sentencias_pedir_valor": [
            "pide", "pidele", "pregunta", "preguntale", "solicita", "pide al usuario", "pregunta al usuario",
            "pidele al usuario",
        ],
        # «pregunta cómo te llamas y guárdalo en nombre»
        "sentencias_y_guardalo": [
            "y guardalo", "y guardala", "y guardalos", "y guardalas", "y lo guardas", "y la guardas",
            "y los guardas", "y las guardas", "y guarda", "y lo guarda", "y la guarda", "y guardarlo",
            "y guardarla", "guardando", "guardandolo", "guardandola", "y metelo", "y lo metes", "y ponlo",
            "y lo pones", "y apuntalo", "y lo apuntas",
        ],
        # «pide edad diciendo cuántos años tienes» (tras un «con» a secas, la pregunta va entre comillas)
        "sentencias_diciendo": ["con el mensaje", "con el texto", "diciendo", "con la pregunta", "preguntando", "con"],
        # «lee un número del teclado»: por dónde se pide no cambia lo que se pide
        "sentencias_por_teclado": [
            "del teclado", "por teclado", "por el teclado", "desde el teclado", "desde teclado", "de teclado",
            "con el teclado", "por consola", "por la consola", "desde la consola", "de la consola", "por pantalla",
        ],
        # «un número que escriba el usuario»
        "sentencias_que_escriba": [
            "que escriba", "que escribe", "que diga", "que dice", "que responda", "que conteste", "que teclee",
            "que introduzca", "que ponga", "que elija", "que indique", "que meta", "que de",
        ],
        "sentencias_el_usuario": ["el usuario", "la persona", "el jugador", "la jugadora", "quien juega", "alguien"],
        # Más maneras de salir del bucle o de pasar a la siguiente vuelta
        "sentencias_romper": [
            "deten el bucle", "detener el bucle", "interrumpe el bucle", "interrumpir el bucle", "acaba el bucle",
            "sal de la repeticion", "sal del recorrido", "para de repetir", "deja de recorrer", "corta la repeticion",
            "deja el bucle", "abandona el bucle",
        ],
        "sentencias_continuar": [
            "salta a la siguiente vuelta", "salta al siguiente", "salta a la proxima", "salta al siguiente elemento",
            "pasa al siguiente", "pasa a la proxima", "pasa al siguiente elemento", "pasa a la proxima vuelta",
            "sigue con el siguiente", "sigue con la siguiente", "ve al siguiente", "ve a la siguiente",
            "vete al siguiente", "vuelve al principio del bucle", "vuelve al inicio del bucle", "saltate este",
            "saltate esta vuelta", "saltate este elemento", "salta este", "salta este elemento",
        ],
        # «mientras queden vidas», «hasta que no quede nada en lista»
        "sentencias_quedar": ["queden", "quede", "haya", "siga habiendo", "sigan quedando", "siga quedando"],
    }
)


# ---------------------------------------------------------------------------
# Mostrar
# ---------------------------------------------------------------------------

#: Separadores dichos con palabras: «separados por comas».
_SEPARADORES_DICHOS = {
    "coma": ", ", "comas": ", ", "espacio": " ", "espacios": " ", "guion": "-", "guiones": "-",
    "barra": "/", "barras": "/", "punto y coma": "; ", "puntos y comas": "; ", "dos puntos": ": ",
    "linea": "\n", "lineas": "\n", "salto de linea": "\n", "saltos de linea": "\n", "tabulador": "\t",
    "tabuladores": "\t", "nada": "", "punto": ".", "puntos": ".", "asterisco": "*", "asteriscos": "*",
}
_COLECCIONES = ("list", "tuple", "set", "range")


#: Marca con cuántos datos recibe cada función que se crea («función sumar con a y b»).
_MARCA_DATOS = "_sentencias_datos_de_"


def _aridad(real: str, p: Any) -> Optional[Tuple[int, int]]:
    """(mínimo, máximo) de datos que recibe una función (máximo -1: los que sean)."""
    marca = p.sim.buscar(_MARCA_DATOS + real)
    if marca is not None and isinstance(marca[1], str) and marca[1].startswith("datos:"):
        _, minimo, maximo = marca[1].split(":")
        return int(minimo), int(maximo)
    objeto = p.sim.ns.get(real)
    if not callable(objeto):
        return None
    try:
        firma = inspect.signature(objeto)
    except (TypeError, ValueError):
        return None
    minimo = maximo = 0
    for parametro in firma.parameters.values():
        if parametro.kind == parametro.VAR_POSITIONAL:
            maximo = -1
        elif parametro.kind in (parametro.POSITIONAL_ONLY, parametro.POSITIONAL_OR_KEYWORD):
            if maximo != -1:
                maximo += 1
            if parametro.default is parametro.empty:
                minimo += 1
    return minimo, maximo


def _cabe(n: int, aridad: Tuple[int, int]) -> bool:
    return aridad[0] <= n and (aridad[1] == -1 or n <= aridad[1])


def _llamada_entera(valores: Any, p: Any) -> Optional[Nodo]:
    """«muestra sumar con 1, 2 y 3»: todos los valores son para la función, no tres cosas sueltas."""
    inicio, fin = valores.inicio, valores.fin
    if fin - inicio < 4 or p.t[inicio].tipo != PALABRA or p.t[inicio + 1].clave not in ("con", "de", "del"):
        return None
    encontrado = p.sim.buscar(p.t[inicio].original)
    if encontrado is None or encontrado[1] != "func":
        return None
    entero = p.expresion_completa(inicio, fin)
    if entero is None or entero.desconocidas or entero.dudoso:
        return None
    try:
        cuerpo = ast.parse(entero.codigo, mode="eval").body
    except SyntaxError:
        return None
    if not (isinstance(cuerpo, ast.Call) and isinstance(cuerpo.func, ast.Name) and cuerpo.func.id == encontrado[0]):
        return None
    aridad = _aridad(encontrado[0], p)
    if aridad is not None:
        # «muestra doble de 4 y 5» con «doble de x»: el 5 va aparte.
        return entero if _cabe(len(cuerpo.args), aridad) else None
    # Sin saber cuántos datos recibe: solo si lo demás son valores sueltos, no otras llamadas
    # («muestra doble de 4 y doble de 5» son dos cosas).
    if any(isinstance(x, ast.Call) for a in cuerpo.args[1:] for x in ast.walk(a)):
        return None
    return entero


def _llamada_propia(nodo: Nodo, p: Any) -> bool:
    """«saludar con Ana»: una llamada a una función creada por el usuario (Ana es un texto)."""
    if nodo.dudoso:
        return False
    try:
        cuerpo = ast.parse(nodo.codigo, mode="eval").body
    except SyntaxError:
        return False
    if not (isinstance(cuerpo, ast.Call) and isinstance(cuerpo.func, ast.Name)):
        return False
    encontrado = p.sim.buscar(cuerpo.func.id)
    return encontrado is not None and encontrado[1] == "func" and encontrado[0] == cuerpo.func.id


def _argumentos_mostrar(v: Valores, p: Any) -> str:
    valores = v["valores"]
    inicio, fin = valores.inicio, valores.fin
    if len(valores) > 1:
        entero = _llamada_entera(valores, p)
        if entero is not None:
            valores = [entero]
    if any(x.desconocidas or x.dudoso for x in valores):
        if not (len(valores) == 1 and _llamada_propia(valores[0], p)):
            valores = [p.plantilla(inicio, fin)]
    # «muestra tirada»: de una función que no pide datos se enseña lo que devuelve.
    return ", ".join(p.valor_de(x).codigo for x in valores)


def _mostrar(v: Valores, p: Any) -> str:
    return "print(%s)" % _argumentos_mostrar(v, p)


def _calcular(v: Valores, p: Any) -> Optional[str]:
    """«cuánto es 7 por 6» → ``print(7 * 6)``; «qué es Ana» no es ninguna cuenta."""
    x: Nodo = v["x"]
    if x.desconocido or x.desconocidas:
        # «cuánto vale z», sin «z»: se pregunta por algo guardado, no por la letra
        # (así, al hacerlo, se dice que «z» no existe todavía).
        variable = p.como_variable(x)
        if variable is None:
            return None
        x = variable
    return "print(%s)" % x.codigo


def _mostrar_variable(v: Valores, p: Any) -> Optional[str]:
    """«muestra el valor de x», «muestra la variable x» → ``print(x)``."""
    x: Nodo = v["x"]
    if x.desconocido or not x.nombre_simple or x.codigo != x.nombre_simple:
        return None
    return "print(%s)" % x.codigo


def _mostrar_veces(v: Valores, p: Any) -> Optional[Resultado]:
    """«muestra hola 3 veces» → lo muestra tres veces (la variable «vuelta» cuenta)."""
    n: Nodo = v["n"]
    if n.desconocido or n.tipo in _NO_NUMEROS or (n.es_literal and p.entero(n) is None):
        return None
    # Si ya hay una «vuelta» (dentro de «repite 3 veces»), no se toca.
    variable = "vuelta" if p.sim.buscar("vuelta") is None else "_"
    orden = _mostrar(v, p)
    return Resultado(
        "for %s in range(1, %s):\n    %s" % (variable, p.desplazar(n, 1), orden),
        define=[(variable, "int")] if variable != "_" else [],
        asigna=[variable] if variable != "_" else [],
    )


def _mostrar_sin_salto(v: Valores, p: Any) -> str:
    return "print(%s, end='')" % _argumentos_mostrar(v, p)


def _separador(sep: Nodo, p: Any) -> str:
    """«comas» → ``', '``; un texto o una variable se dejan tal cual."""
    if sep.desconocidas or sep.codigo == "None":
        palabras = [w for w in normalizar(p.texto_original(sep.inicio, sep.fin)).split() if w not in RELLENO]
        texto = " ".join(palabras)
        if texto in _SEPARADORES_DICHOS:
            return repr(_SEPARADORES_DICHOS[texto])
    return sep.codigo


def _mostrar_separado(v: Valores, p: Any) -> str:
    valores = v["valores"]
    sep = _separador(v["sep"], p)
    if len(valores) == 1 and valores[0].tipo in _COLECCIONES and not (valores[0].desconocidas or valores[0].dudoso):
        # «muestra lista separados por comas»: los elementos, no la lista con corchetes.
        return "print(*%s, sep=%s)" % (p.envolver(valores[0]), sep)
    return "print(%s, sep=%s)" % (_argumentos_mostrar(v, p), sep)


def _mostrar_elementos(separador: Optional[str]):
    """«muestra lista uno por línea», «muestra lista sin corchetes»."""

    def codigo(v: Valores, p: Any) -> Optional[str]:
        x: Nodo = v["x"]
        if x.desconocido or x.tipo in ("int", "float", "bool", "none", "func", "clase", "modulo"):
            return None
        if separador is None:
            return "print(*%s)" % p.envolver(x)
        return "print(*%s, sep=%r)" % (p.envolver(x), separador)

    return codigo


# ---------------------------------------------------------------------------
# Guardar valores (asignaciones)
# ---------------------------------------------------------------------------


def _resultado_asignacion(destino: Destino, codigo: str, tipo: Optional[str]) -> Resultado:
    if destino.simple:
        define = [(destino.nombres[0], tipo)]
    else:
        define = [(n, None) for n in destino.nuevos]
    return Resultado(codigo, define=define, asigna=list(destino.nombres))


_TIPOS_CONSTANTE = {bool: "bool", int: "int", float: "float", str: "str", type(None): "none"}


def _tipo_ast(nodo: ast.AST) -> Optional[str]:
    if isinstance(nodo, ast.Constant):
        return _TIPOS_CONSTANTE.get(type(nodo.value))
    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.operand, ast.Constant):
        return _TIPOS_CONSTANTE.get(type(nodo.operand.value))
    if isinstance(nodo, (ast.List, ast.ListComp)):
        return "list"
    if isinstance(nodo, (ast.Dict, ast.DictComp)):
        return "dict"
    if isinstance(nodo, ast.JoinedStr):
        return "str"
    return None


def _partes_destino(codigo: str) -> List[str]:
    """``a, b`` → ``["a", "b"]``; un solo destino → ``[codigo]``."""
    try:
        cuerpo = ast.parse(codigo, mode="eval").body
    except SyntaxError:
        return [codigo]
    if isinstance(cuerpo, ast.Tuple) and not codigo.strip().startswith("("):
        partes = [ast.get_source_segment(codigo, e) for e in cuerpo.elts]
        if all(partes):
            return [x for x in partes if x]
    return [codigo]


def _elementos_sueltos(valor: Nodo) -> Optional[List[Tuple[str, Optional[str]]]]:
    """«1 y 2» (una lista dicha sin corchetes) → ``[("1", "int"), ("2", "int")]``.

    También «nombre y edad», que como valor suelto se lee como «nombre and edad».
    """
    try:
        cuerpo = ast.parse(valor.codigo, mode="eval").body
    except SyntaxError:
        return None
    if isinstance(cuerpo, ast.List) and valor.suelta:
        partes = cuerpo.elts
    elif isinstance(cuerpo, ast.BoolOp) and isinstance(cuerpo.op, ast.And) and not valor.desconocidas:
        partes = cuerpo.values
    else:
        return None
    elementos = []
    for e in partes:
        texto = ast.get_source_segment(valor.codigo, e)
        if not texto:
            return None
        elementos.append((texto, _tipo_ast(e)))
    return elementos


def _asignacion_multiple(destino: Destino, valor: Nodo) -> Optional[Resultado]:
    """«a y b valen 1 y 2» → ``a, b = 1, 2``; «a y b valen 0» → ``a = b = 0``."""
    destinos = _partes_destino(destino.codigo)
    if len(destinos) < 2:
        return None
    elementos = _elementos_sueltos(valor)
    fijo = valor.es_literal or valor.codigo in ("True", "False", "None")
    if elementos is not None and len(elementos) == len(destinos):
        codigo = "%s = %s" % (destino.codigo, ", ".join(e for e, _ in elementos))
        tipos = [t for _, t in elementos]
    elif fijo and valor.tipo in ("int", "float", "str", "bool", "none"):
        codigo = "%s = %s" % (" = ".join(destinos), valor.codigo)
        tipos = [valor.tipo] * len(destinos)
    else:
        return None
    if len(destino.nombres) == len(destinos):
        define: List[Tuple[str, Optional[str]]] = list(zip(destino.nombres, tipos))
    else:
        define = [(n, None) for n in destino.nuevos]
    return Resultado(codigo, define=define, asigna=list(destino.nombres))


#: «salta si n es par»: un «si» (o un «mientras»...) en medio no es parte del nombre de una variable.
_NO_EN_NOMBRE = frozenset(["si", "mientras", "cuando", "hasta"])


def _nombre_con_orden(destino: Destino) -> bool:
    palabras = [normalizar(x) for x in re.split(r"[\s_]+", destino.texto or "") if x]
    return bool(destino.nuevos) and len(palabras) > 1 and any(x in _NO_EN_NOMBRE for x in palabras[1:])


def _asignar(v: Valores, p: Any) -> Optional[Resultado]:
    destino: Destino = v["destino"]
    valor: Nodo = v["valor"]
    if _nombre_con_orden(destino):
        return None
    multiple = _asignacion_multiple(destino, valor)
    if multiple is not None:
        return multiple
    valor = p.valor_de(valor)  # «x vale tirada»: lo que devuelve la función, no la función
    return _resultado_asignacion(destino, "%s = %s" % (destino.codigo, valor.codigo), valor.tipo)


#: Formas de «ser» y «estar» que no pueden ser el nombre de una variable nueva.
_VERBOS_SER = {
    "sea", "sean", "es", "son", "este", "esten", "esta", "estan", "estas", "estes", "sera", "seran", "fuera", "fueran",
    "valga", "valgan", "eres", "soy", "somos", "estoy", "estamos",
}


def _asignar_es(v: Valores, p: Any) -> Optional[Resultado]:
    """«x es 5» guarda; pero «x es mayor que 5» o «x es par» es una pregunta."""
    valor: Nodo = v["valor"]
    destino: Destino = v["destino"]
    nombre = normalizar(destino.texto or destino.codigo)
    if destino.nuevos and len(nombre) > 1 and nombre in p.dic.claves_bloque:
        return None  # «función es par de n...», «mientras es...»: no es guardar nada («y es 3» sí: es la letra)
    partes = re.split(r"[\s_]+", normalizar(destino.texto or destino.codigo))
    if destino.nuevos and (partes[0] == "no" or any(x in _VERBOS_SER for x in partes)):
        return None  # «hasta que x | (no) sea igual a 10»: «sea» no es una variable nueva
    if valor.desconocidas:
        a, b = p.actual
        pregunta = p.expresion_completa(a, b, True)
        if (
            pregunta is not None
            and pregunta.tipo == "bool"
            and not pregunta.dudoso
            and len(pregunta.desconocidas) < len(valor.desconocidas)
        ):
            return None
    return _asignar(v, p)


def _guardar_en(v: Valores, p: Any) -> Resultado:
    """«guarda 5 en x»; si x es una lista, se añade al final."""
    destino: Destino = v["destino"]
    valor: Nodo = v["valor"]
    if destino.tipo == "list" and valor.tipo != "list":
        return Resultado("%s.append(%s)" % (destino.codigo, valor.codigo))
    return _asignar(v, p)


#: «guarda en el archivo...», «guarda en pantalla...»: eso no es guardar en una variable.
_NO_SON_VARIABLES = {"archivo", "fichero", "documento", "carpeta", "pantalla", "consola"}


def _guardar_en_destino(v: Valores, p: Any) -> Optional[Resultado]:
    """«guarda en total 5»: primero se dice dónde y luego qué.

    Dónde acaba el nombre y dónde empieza el valor no lo marca ninguna
    palabra: se prueba primero con el nombre más corto y se elige el primer
    corte en el que el valor se entiende entero.
    """
    resto: Nodo = v.pop("resto")
    inicio, fin = resto.inicio, resto.fin
    de_reserva = None
    for corte in range(inicio + 1, fin):
        if "." in (p.t[corte].clave, p.t[corte - 1].clave):
            continue  # «notas.txt»: el nombre de un archivo
        destino = p._hueco("destino", inicio, corte)
        if destino is None:
            continue
        dicho = normalizar(destino.texto or destino.codigo).replace("_", " ").split()
        if destino.nuevos and (set(dicho) & _NO_SON_VARIABLES or p.t[corte - 1].clave in RELLENO):
            continue
        valor = p._hueco("valor", corte, fin)
        if valor is None:
            continue
        if not valor.desconocidas and not valor.dudoso:
            de_reserva = (destino, valor)
            break
        if de_reserva is None and (not destino.nuevos or len(dicho) == 1):
            de_reserva = (destino, valor)  # «guarda en nombre Ana»: el valor es un texto sin comillas
    if de_reserva is None:
        return None
    v["destino"], v["valor"] = de_reserva
    return _guardar_en(v, p)


def _crear_variable(v: Valores, p: Any) -> Resultado:
    destino: Destino = v["destino"]
    valor = v.get("valor")
    if valor is None:
        return _resultado_asignacion(destino, "%s = None" % destino.codigo, None)
    return _asignar(v, p)


def _intercambiar(v: Valores, p: Any) -> Resultado:
    a: Destino = v["a"]
    b: Destino = v["b"]
    return Resultado("%s, %s = %s, %s" % (a.codigo, b.codigo, b.codigo, a.codigo), asigna=list(a.nombres + b.nombres))


def _aumentar(operador: str, por_defecto: Optional[str] = None):
    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        destino: Destino = v["destino"]
        valor = v.get("valor")
        texto = valor.codigo if valor is not None else por_defecto
        if texto is None:
            return None
        if valor is not None and not valor.atomico and operador in ("*=", "/=", "//=", "%=", "**="):
            texto = "(%s)" % texto
        return Resultado("%s %s %s" % (destino.codigo, operador, texto), asigna=list(destino.nombres))

    return codigo


def _se_lo_piden(destino: Destino, p: Any) -> bool:
    """«a sube» cuando «sube» es un método del programa y de «a» no se sabe nada.

    Entonces no es una cuenta: a «a» se le pide que suba (``a.sube()``).
    De un dato del propio objeto («piso sube») sí se hace la cuenta.
    """
    if destino.tipo is not None or destino.codigo.startswith("self."):
        return False
    return any(t.tipo == PALABRA and t.clave in p.sim.metodos for t in p.t)


def _le_pasa(operador: str, por_defecto: Optional[str] = None):
    """«contador aumenta en 1»: primero la variable y luego lo que le pasa.

    Solo vale para una variable que ya existe y guarda un número (o no se
    sabe qué): «lista crece» o «rex sube» son otras cosas.
    """
    cambiar = _aumentar(operador, por_defecto)

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        destino: Destino = v["destino"]
        valor = v.get("valor")
        if destino.nuevos or destino.tipo not in (None, "int", "float") or _se_lo_piden(destino, p):
            return None
        if valor is not None and (valor.desconocido or valor.tipo in ("str", "list", "dict", "set", "tuple")):
            return None
        return cambiar(v, p)

    return codigo


def _pasa_a_valer(v: Valores, p: Any) -> Optional[Resultado]:
    """«la temperatura sube a 30» → ``temperatura = 30``."""
    destino: Destino = v["destino"]
    valor: Nodo = v["valor"]
    if destino.nuevos or destino.tipo not in (None, "int", "float") or valor.desconocido or _se_lo_piden(destino, p):
        return None
    return Resultado("%s = %s" % (destino.codigo, valor.codigo), asigna=list(destino.nombres))


def _sumar_a(v: Valores, p: Any) -> Optional[Resultado]:
    """«suma 1 a contador», «suma a y b a total» (las dos cosas) y «suma los precios al total» (todos)."""
    destino: Destino = v["destino"]
    dicho = v["valor"]
    valores: List[Nodo] = [dicho] if isinstance(dicho, Nodo) else list(dicho)
    if len(valores) == 1:
        valor = valores[0]
        if destino.tipo == "list" and valor.tipo not in ("list", "tuple"):
            return Resultado("%s.append(%s)" % (destino.codigo, valor.codigo))
        if destino.tipo in ("int", "float") and valor.tipo in ("list", "tuple", "set"):
            return Resultado("%s += sum(%s)" % (destino.codigo, valor.codigo), asigna=list(destino.nombres))
        return Resultado("%s += %s" % (destino.codigo, valor.codigo), asigna=list(destino.nombres))
    if destino.tipo == "list":
        return Resultado("%s.extend([%s])" % (destino.codigo, ", ".join(valor.codigo for valor in valores)))
    suma = " + ".join(p.envolver(valor) for valor in valores)
    return Resultado("%s += %s" % (destino.codigo, suma), asigna=list(destino.nombres))


def _restar_a(v: Valores, p: Any) -> Optional[Resultado]:
    destino: Destino = v["destino"]
    valor: Nodo = v["valor"]
    if destino.tipo in ("list", "dict", "set", "str"):
        return None
    return Resultado("%s -= %s" % (destino.codigo, valor.codigo), asigna=list(destino.nombres))


def _resto_de_si_mismo(v: Valores, p: Any) -> Optional[Resultado]:
    """«x pasa a ser el resto de x entre 3» → ``x %= 3`` (si es la misma variable)."""
    destino: Destino = v["destino"]
    otro: Nodo = v["otro"]
    if otro.codigo != destino.codigo:
        return None
    return _aumentar("%=")(v, p)


def _resto(v: Valores, p: Any) -> Optional[Resultado]:
    if "otro" in v:
        return _resto_de_si_mismo(v, p)
    return _aumentar("%=")(v, p)


def _cambiar_signo(v: Valores, p: Any) -> Optional[Resultado]:
    destino: Destino = v["destino"]
    if destino.nuevos or destino.tipo in ("str", "list", "dict", "set", "tuple", "bool", "none"):
        return None
    return Resultado("%s = -%s" % (destino.codigo, destino.codigo), asigna=list(destino.nombres))


def _alternar(v: Valores, p: Any) -> Optional[Resultado]:
    """«alterna activo»: de verdadero a falso y al revés."""
    destino: Destino = v["destino"]
    if destino.nuevos or destino.tipo not in (None, "bool"):
        return None
    return Resultado("%s = not %s" % (destino.codigo, destino.codigo), asigna=list(destino.nombres))


# ---------------------------------------------------------------------------
# Pedir datos
# ---------------------------------------------------------------------------


def _mensaje_para(destino: Destino) -> str:
    texto = destino.texto if destino.simple and destino.texto else destino.codigo
    if texto.startswith("self."):
        texto = texto[5:]
    texto = re.sub(r"[_\s]+", " ", texto).strip() or "Dato"
    return repr(texto[:1].upper() + texto[1:] + ": ")


def _mensaje(nodo: Nodo, p: Any) -> str:
    if nodo.es_literal and isinstance(nodo.valor, str):
        pregunta = _texto_pregunta(p, nodo.inicio, nodo.fin) if nodo.fin > nodo.inicio else None
        if pregunta is not None:
            return repr(pregunta)  # «diciendo cómo te llamas» → «¿Cómo te llamas? »
        texto = nodo.valor
        if texto and nodo.fin > nodo.inicio and not _es_un_texto_dicho(nodo, p):
            texto = texto[:1].upper() + texto[1:]  # «pide una frase y guárdala» → «Una frase: »
        if texto and not texto.endswith((" ", ":", "?", ">")):
            texto += ": "
        elif texto and not texto.endswith(" "):
            texto += " "
        return repr(texto)
    return nodo.codigo


def _borrar_variable(v: Valores, p: Any) -> Optional[Resultado]:
    destino: Destino = v["destino"]
    if destino.nuevos:
        return None
    return Resultado("del %s" % destino.codigo)


#: Lo que se guarda al pedir con cada ayuda (para saber luego qué tipo de dato es).
_TIPO_PEDIDO = {"pedir_numero": "float", "sentencias_pedir_entero": "int"}
#: «pide un número entero»: estas palabras dicen cómo es el número, no cómo se llama.
_COMO_ES_EL_NUMERO = {"entero", "decimal", "real", "cualquiera", "positivo", "natural"}


#: Palabras que no forman parte del nombre del dato que se pide.
_NO_EN_DATO_PEDIDO = {"diciendo", "preguntando", "mensaje", "pregunta", "escribe", "escriba", "pon", "muestra", "si"}


#: Lo que solo dice por dónde se pide el dato: «lee la edad del teclado».
_POR_DONDE_SE_PIDE = {"teclado", "consola", "pantalla"}


def _es_un_texto_dicho(nodo: Nodo, p: Any) -> bool:
    """True si el valor es un texto entre comillas: «"¿Cómo te llamas?"»."""
    return nodo.fin - nodo.inicio == 1 and p.t[nodo.inicio].tipo == TEXTO


def _con_a_secas(mensaje: Nodo, p: Any) -> bool:
    """«pide nombre con apellidos»: tras un «con» a secas solo vale una pregunta entre comillas."""
    if mensaje.inicio < 1 or p.t[mensaje.inicio - 1].clave != "con":
        return False
    return not _es_un_texto_dicho(mensaje, p)


def _como_se_dijo(p: Any, nombre: str) -> str:
    """«teléfono» para ``telefono``: el nombre tal como lo escribió la persona."""
    a, b = p.actual
    partes = nombre.split("_")
    for k in range(a, b - len(partes) + 1):
        trozo = p.t[k:k + len(partes)]
        if all(t.tipo == PALABRA and nombre_python(t.original) == parte for t, parte in zip(trozo, partes)):
            return " ".join(t.original for t in trozo)
    return nombre.replace("_", " ")


def _pedir_varios(destino: Destino, funcion: str, p: Any) -> Resultado:
    """«pide nombre y edad»: se hace una pregunta por cada dato."""
    tipo = _TIPO_PEDIDO.get(funcion)
    lineas = []
    for nombre in destino.nombres:
        dicho = _como_se_dijo(p, nombre)
        lineas.append("%s = _es.%s(%r)" % (nombre, funcion, dicho[:1].upper() + dicho[1:] + ": "))
    return Resultado("\n".join(lineas), define=[(n, tipo) for n in destino.nombres], asigna=list(destino.nombres))


def _pedir(funcion: str):
    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        destino: Optional[Destino] = v.get("destino")
        if destino is None:
            # «pide un número entero»: se guarda en «numero».
            mensaje = v.get("mensaje")
            if mensaje is not None and _con_a_secas(mensaje, p):
                return None
            texto = _mensaje(mensaje, p) if mensaje is not None else "'Número: '"
            codigo = "numero = _es.%s(%s)" % (funcion, texto)
            return Resultado(codigo, define=[("numero", _TIPO_PEDIDO.get(funcion))], asigna=["numero"])
        palabras = normalizar(destino.texto or destino.codigo).replace("_", " ").split()
        if destino.nuevos and (len(palabras) > 4 or any(x in _NO_EN_DATO_PEDIDO for x in palabras)):
            return None  # «pide nombre diciendo escribe aquí»: eso no es el nombre del dato
        como_es = normalizar(destino.texto or destino.codigo) in _COMO_ES_EL_NUMERO
        if funcion != "pedir" and destino.nuevos and destino.simple and como_es:
            return None  # «pide un número entero»: «entero» no es el nombre
        if destino.nuevos and palabras and palabras[-1] in _POR_DONDE_SE_PIDE:
            return None  # «lee la edad del teclado»: el dato es la edad
        mensaje = v.get("mensaje")
        if mensaje is not None and _con_a_secas(mensaje, p):
            return None  # «pide nombre con apellidos»: tras un «con» a secas, la pregunta va entre comillas
        if mensaje is None and len(destino.nombres) > 1 and destino.codigo == ", ".join(destino.nombres):
            return _pedir_varios(destino, funcion, p)  # «pide nombre y edad»: una pregunta por cada dato
        texto = _mensaje(mensaje, p) if mensaje is not None else _mensaje_para(destino)
        nombre_funcion = funcion
        if funcion == "pedir" and destino.simple and destino.codigo in ("numero", "numeros"):
            nombre_funcion = "pedir_numero"  # «pide un número»
        tipo = _TIPO_PEDIDO.get(nombre_funcion)
        return _resultado_asignacion(destino, "%s = _es.%s(%s)" % (destino.codigo, nombre_funcion, texto), tipo)

    return codigo


def _pedir_texto(v: Valores, p: Any) -> Optional[Resultado]:
    """«pide código postal como texto»: se guarda tal cual, aunque sean cifras."""
    destino: Destino = v["destino"]
    mensaje = v.get("mensaje")
    if mensaje is not None and _con_a_secas(mensaje, p):
        return None
    texto = _mensaje(mensaje, p) if mensaje is not None else _mensaje_para(destino)
    return _resultado_asignacion(destino, "%s = input(%s)" % (destino.codigo, texto), "str")


def _pedir_expresion(v: Valores, p: Any) -> Nodo:
    mensaje = v.get("mensaje")
    texto = _mensaje(mensaje, p) if mensaje is not None else "''"
    return p.nodo("_es.pedir(%s)" % texto, None, [mensaje] if mensaje is not None else [])


def _pedir_dato(v: Valores, p: Any) -> Optional[Nodo]:
    """«edad vale pide la edad» → ``_es.pedir('Edad: ')`` (la pregunta sale del nombre del dato)."""
    dato: str = v["dato"]
    if normalizar(dato) in _PALABRAS_PREGUNTA or normalizar(dato) == "si":
        return None  # «pregunta cómo te llamas», «pregunta si...»: es una pregunta entera, no un dato
    a, b = p.actual
    palabras = [t.original for t in p.t[a:b] if t.tipo == PALABRA and t.clave not in RELLENO]
    cuantas = dato.count("_") + 1
    if len(palabras) <= cuantas:
        return None
    texto = " ".join(palabras[-cuantas:])
    return p.nodo("_es.pedir(%r)" % (texto[:1].upper() + texto[1:] + ": "), None)


def _pedir_numero_expresion(v: Valores, p: Any) -> Optional[Nodo]:
    """«n vale pide un número» → ``_es.pedir_numero('Número: ')``."""
    mensaje = v.get("mensaje")
    if mensaje is None:
        return p.nodo("_es.pedir_numero('Número: ')", "float")
    if _con_a_secas(mensaje, p):
        return None
    return p.nodo("_es.pedir_numero(%s)" % _mensaje(mensaje, p), "float", [mensaje])


#: Palabras con las que empieza una pregunta: «pregunta cómo te llamas».
_PALABRAS_PREGUNTA = {
    "como", "cual", "cuales", "que", "cuanto", "cuanta", "cuantos", "cuantas", "donde", "adonde", "quien",
    "quienes", "cuando", "por",
}


#: Palabras que empiezan otra orden: una pregunta no llega hasta ellas.
_EMPIEZAN_OTRA_ORDEN = {
    "si", "sino", "mientras", "entonces", "luego", "muestra", "muestrame", "escribe", "di", "dime", "imprime",
    "ensena", "pinta", "devuelve", "haz", "repite", "guarda", "guardalo", "guardala", "guardarlo", "guardando",
}


#: Palabras que comparan: en una condición, la pregunta acaba antes de ellas.
_COMPARAN = {"es", "sea", "son", "sean", "vale", "valga", "igual", "mayor", "menor", "distinto", "distinta"}


def _texto_pregunta(p: Any, inicio: int, fin: int) -> Optional[str]:
    """«cómo te llamas» → ``'¿Cómo te llamas? '`` (None si no parece una pregunta)."""
    texto = p.texto_original(inicio, fin).strip()
    if any(normalizar(x) in _EMPIEZAN_OTRA_ORDEN for x in texto.split()[1:]):
        return None  # «pregunta cómo estás y muestra...»: la pregunta acaba antes
    if getattr(p, "condicion", False) and any(normalizar(x) in _COMPARAN for x in texto.split()[2:]):
        return None  # «si pregunta cómo estás es bien»: lo de «es bien» ya no es la pregunta
    if texto.startswith("¿"):
        cuerpo = texto.lstrip("¿").rstrip("?").strip()
    else:
        palabras = texto.split()
        if not palabras:
            return None
        primera = normalizar(palabras[0])
        if primera == "si" and len(palabras) > 1:
            # «pregunta si quieres seguir» → «¿Quieres seguir?»
            palabras = palabras[1:]
            texto = " ".join(palabras)
            primera = ""
        elif primera not in _PALABRAS_PREGUNTA:
            return None
        if primera == "por":
            if len(palabras) < 2 or palabras[1].lower() != "qué":
                return None
        elif primera == "que" and palabras[0].lower() != "qué":
            return None  # «pide que escriba...» no es una pregunta
        cuerpo = texto.rstrip("?").strip()
    if len(cuerpo.split()) < 2 or re.search(r"\blo guardas\b", normalizar(cuerpo)):
        # «pregunta cómo» sola no es una pregunta; «...y lo guardas en nombre» es otra orden.
        return None
    return "¿%s%s? " % (cuerpo[:1].upper(), cuerpo[1:])


def _pregunta_dicha(p: Any, inicio: int, fin: int, solo_entre_comillas: bool = False) -> Optional[Nodo]:
    """Lo que se pregunta: un texto entre comillas, tal cual, o la pregunta dicha sin comillas.

    «pregunta "¿Cómo te llamas?"» y «pregunta cómo te llamas» preguntan lo mismo.
    """
    if fin - inicio == 1 and p.t[inicio].tipo == TEXTO:
        dicho = p.expresion_completa(inicio, fin)  # con {variables} dentro, también
        if dicho is None or dicho.desconocido:
            return None
        return p.nodo(_mensaje(dicho, p), "str", [dicho])
    pregunta = None if solo_entre_comillas else _texto_pregunta(p, inicio, fin)
    return None if pregunta is None else p.nodo(repr(pregunta), "str")


def _preguntar_expresion(v: Valores, p: Any) -> Optional[Nodo]:
    """«nombre vale pregunta cómo te llamas» → ``_es.pedir('¿Cómo te llamas? ')``."""
    mensaje: Nodo = v["regla_pregunta"]
    pregunta = _pregunta_dicha(p, mensaje.inicio, mensaje.fin)
    if pregunta is None:
        return None
    return p.nodo("_es.pedir(%s)" % pregunta.codigo, None, [pregunta])


def _preguntar(v: Valores, p: Any) -> Optional[Resultado]:
    """«pregunta cómo te llamas» → ``respuesta = _es.pedir('¿Cómo te llamas? ')``."""
    mensaje: Nodo = v["mensaje"]
    # «pide edad» pide la edad: con «pide», la pregunta va entre comillas.
    pide = p._clave(p.actual[0]) in ("pide", "pidele", "solicita")
    pregunta = _pregunta_dicha(p, mensaje.inicio, mensaje.fin, solo_entre_comillas=pide)
    if pregunta is None:
        return None
    nombre = p.sim.nombre_nuevo("respuesta")
    return Resultado(
        "%s = _es.pedir(%s)" % (nombre, pregunta.codigo),
        define=[(nombre, None)],
        asigna=[nombre],
        importa=pregunta.importa,
    )


def _pedir_entero_expresion(v: Valores, p: Any) -> Optional[Nodo]:
    """«n vale pide un número entero» → ``_es.sentencias_pedir_entero('Número: ')``."""
    mensaje = v.get("mensaje")
    if mensaje is None:
        return p.nodo("_es.sentencias_pedir_entero('Número: ')", "int")
    if _con_a_secas(mensaje, p):
        return None
    return p.nodo("_es.sentencias_pedir_entero(%s)" % _mensaje(mensaje, p), "int", [mensaje])


# ---------------------------------------------------------------------------
# Bucles
# ---------------------------------------------------------------------------

#: «para cada posición y fruta en frutas»: la primera variable cuenta las vueltas.
_POSICIONES = frozenset(["posicion", "indice", "puesto", "lugar", "pos"])
#: «con su número», «con su posición»...: nombre de la variable que cuenta.
_POSICIONES_SU = {
    "numero": "numero", "numeros": "numero", "posicion": "posicion", "posiciones": "posicion",
    "indice": "indice", "indices": "indice", "puesto": "puesto", "puestos": "puesto", "lugar": "lugar",
    "lugares": "lugar", "orden": "orden",
}
#: «para cada número y fruta en frutas»: cuentan si la otra variable es un elemento de la lista.
_CONTADORES = frozenset(["numero", "num", "orden", "i", "n", "contador", "vuelta"])
_CLAVES = frozenset(["clave", "claves", "llave", "llaves"])
_VALORES = frozenset(["valor", "valores", "dato"])
_NO_RECORRIBLES = ("int", "float", "bool", "none", "func", "clase", "modulo")
_NO_NUMEROS = ("str", "list", "dict", "bool", "none", "set", "tuple", "range", "func", "clase", "modulo")
#: Se les puede dar la vuelta sin convertirlos antes en lista.
_REVERSIBLES = ("list", "str", "tuple", "range", "dict")


def _cuenta_posiciones(nodo: Nodo, nombres: List[str]) -> bool:
    """¿La primera de dos variables cuenta las vueltas? («posición y fruta», «número y fruta en frutas»)."""
    if len(nombres) != 2:
        return False
    if nombres[0] in _POSICIONES or nodo.tipo in ("str", "range"):
        return True  # las letras de un texto o los números de un rango no se pueden repartir en dos
    return (
        nombres[0] in _CONTADORES
        and bool(nodo.nombre_simple)
        and normalizar(_singular(nodo.nombre_simple)) == nombres[1]
    )


def _iterable(nodo: Nodo, p: Any, variables: List[str]) -> str:
    if nodo.tipo == "int" or (p.entero(nodo) is not None):
        return "range(1, %s)" % p.desplazar(nodo, 1)
    nombres = [normalizar(n) for n in variables]
    if _cuenta_posiciones(nodo, nombres):
        return "enumerate(%s, 1)" % nodo.codigo
    if nodo.tipo == "dict" and len(variables) == 2:
        return "%s.items()" % p.envolver(nodo)
    if nodo.tipo == "dict" and len(variables) == 1 and nombres[0] in _VALORES:
        return "%s.values()" % p.envolver(nodo)
    if nodo.tipo is None and len(variables) == 2 and nombres[0] in _CLAVES and nombres[1] in _VALORES:
        return "%s.items()" % p.envolver(nodo)
    return nodo.codigo


def _tipo_elemento(nodo: Nodo, p: Any) -> Optional[str]:
    if nodo.tipo in ("range", "int") or p.entero(nodo) is not None:
        return "int"
    if nodo.tipo == "str":
        return "str"
    return None


def _al_reves(codigo: str, nodo: Nodo) -> str:
    if codigo.startswith(("enumerate(", "zip(")) or nodo.tipo not in _REVERSIBLES:
        return "reversed(list(%s))" % codigo
    return "reversed(%s)" % codigo


def _resultado_bucle(
    variables: Sequence[str], iterable: str, tipos: Sequence[Optional[str]], bucle: str = ""
) -> Resultado:
    return Resultado(
        "for %s in %s:" % (", ".join(variables), iterable),
        define=list(zip(variables, tipos)),
        asigna=list(variables),
        bucle=bucle,
    )


def _bucle_sobre(variables: List[str], iterable: Nodo, p: Any, al_reves: bool = False) -> Resultado:
    codigo = _iterable(iterable, p, variables)
    if len(variables) == 1:
        tipos: List[Optional[str]] = [_tipo_elemento(iterable, p)]
        bucle = variables[0]
    elif codigo.startswith("enumerate("):
        tipos = ["int", _tipo_elemento(iterable, p)]
        bucle = variables[1]
    else:
        tipos = [None] * len(variables)
        bucle = ""
    if al_reves:
        codigo = _al_reves(codigo, iterable)
    return _resultado_bucle(variables, codigo, tipos, bucle)


#: Lo que va entre la variable y lo que se recorre: «para cada n en lista».
_ANTES_DEL_RECORRIDO = frozenset(["en", "de", "del", "dentro", "in", "hay", "esta"])


def _para_cada(v: Valores, p: Any) -> Optional[Resultado]:
    iterable: Nodo = v["iterable"]
    inicio = iterable.inicio
    if iterable.desconocido and inicio and p.t[inicio - 1].clave not in _ANTES_DEL_RECORRIDO:
        return None  # «para cada n lista...»: sin «en», unas palabras sueltas no se recorren
    return _bucle_sobre(v["var"], iterable, p)


def _para_cada_al_reves(v: Valores, p: Any) -> Optional[Resultado]:
    iterable: Nodo = v["iterable"]
    if iterable.desconocido or iterable.tipo in _NO_RECORRIBLES:
        return None
    return _bucle_sobre(v["var"], iterable, p, al_reves=True)


def _singular(nombre: str) -> str:
    base = nombre.split(".")[-1].split("[")[0]
    if base.endswith("es") and len(base) > 4 and base[-3] not in "aeiou":
        return base[:-2]
    if base.endswith("s") and len(base) > 3:
        return base[:-1]
    return "elemento"


def _variables_recorrer(v: Valores, iterable: Nodo) -> List[str]:
    variables = v.get("var") or [_singular(iterable.nombre_simple or "elemento")]
    if variables == [iterable.nombre_simple]:
        variables = ["elemento"]
    return variables


def _recorrer(v: Valores, p: Any) -> Resultado:
    iterable: Nodo = v["iterable"]
    return _bucle_sobre(_variables_recorrer(v, iterable), iterable, p)


def _recorrer_al_reves(v: Valores, p: Any) -> Optional[Resultado]:
    iterable: Nodo = v["iterable"]
    if iterable.desconocido or iterable.tipo in _NO_RECORRIBLES:
        return None
    return _bucle_sobre(_variables_recorrer(v, iterable), iterable, p, al_reves=True)


def _contador(v: Valores, por_defecto: str = "numero") -> Optional[str]:
    """La variable que cuenta: «con su número» → ``numero``."""
    palabra = v.get("pos")
    if palabra is None:
        return por_defecto
    return _POSICIONES_SU.get(normalizar(palabra))


def _numerado(v: Valores, p: Any, variable: str) -> Optional[Resultado]:
    iterable: Nodo = v["iterable"]
    contador = _contador(v)
    if contador is None or iterable.desconocido or iterable.tipo in _NO_RECORRIBLES:
        return None
    if variable == contador:
        return None
    codigo = "enumerate(%s, 1)" % iterable.codigo
    return _resultado_bucle([contador, variable], codigo, ["int", _tipo_elemento(iterable, p)], variable)


def _para_cada_numerado(v: Valores, p: Any) -> Optional[Resultado]:
    """«para cada fruta de frutas con su número» → ``enumerate(frutas, 1)``."""
    return _numerado(v, p, v["var"])


def _recorrer_numerado(v: Valores, p: Any) -> Optional[Resultado]:
    iterable: Nodo = v["iterable"]
    return _numerado(v, p, _variables_recorrer(v, iterable)[0])


def _para_cada_en_varias(v: Valores, p: Any) -> Optional[Resultado]:
    """«para cada fruta y precio en frutas y numeros» → ``zip``; «para cada n en 1, 2 y 3» → lista."""
    variables: List[str] = v["var"]
    iterables = list(v["its"])
    if len(iterables) < 2:
        return None
    if len(variables) == 1:
        tipos = {x.tipo for x in iterables}
        tipo = tipos.pop() if len(tipos) == 1 else None
        return _resultado_bucle(variables, "[%s]" % ", ".join(x.codigo for x in iterables), [tipo], variables[0])
    if len(variables) != len(iterables):
        return None
    if any(x.desconocido or x.tipo in _NO_RECORRIBLES for x in iterables):
        return None
    codigo = "zip(%s)" % ", ".join(x.codigo for x in iterables)
    return _resultado_bucle(variables, codigo, [_tipo_elemento(x, p) for x in iterables])


def _para_cada_emparejado(v: Valores, p: Any) -> Optional[Resultado]:
    """«para cada fruta en frutas y precio en numeros» → ``zip(frutas, numeros)``."""
    variables = [v["var"], v["var2"]]
    iterables = [v["it"], v["it2"]]
    if variables[0] == variables[1] or any(x.desconocido or x.tipo in _NO_RECORRIBLES for x in iterables):
        return None
    codigo = "zip(%s)" % ", ".join(x.codigo for x in iterables)
    return _resultado_bucle(variables, codigo, [_tipo_elemento(x, p) for x in iterables])


def _recorrer_a_la_vez(v: Valores, p: Any) -> Optional[Resultado]:
    """«recorre frutas y numeros a la vez» → ``for fruta, numero in zip(frutas, numeros)``."""
    iterables = list(v["its"])
    if len(iterables) < 2 or any(x.desconocido or x.tipo in _NO_RECORRIBLES for x in iterables):
        return None
    variables = v.get("var") or [_singular(x.nombre_simple or "elemento") for x in iterables]
    if len(variables) != len(iterables):
        return None
    if len(set(variables)) != len(variables):
        variables = ["%s%d" % (nombre, i) for i, nombre in enumerate(variables, 1)]
    codigo = "zip(%s)" % ", ".join(x.codigo for x in iterables)
    return _resultado_bucle(variables, codigo, [_tipo_elemento(x, p) for x in iterables])


def _rango(a: Nodo, b: Nodo, paso: Optional[Nodo], p: Any, atras: bool = False) -> Optional[str]:
    """De ``a`` a ``b`` (los dos incluidos), contando de ``paso`` en ``paso``."""
    for x in (a, b, paso):
        if x is not None and (x.desconocido or x.tipo in _NO_NUMEROS or x.comparacion):
            return None
    ea, eb = p.entero(a), p.entero(b)
    ep = p.entero(paso) if paso is not None else 1
    if ep is None:
        return "_es.rango(%s, %s, %s)" % (a.codigo, b.codigo, paso.codigo if paso is not None else "1")
    salto = abs(ep)
    if salto == 0:
        return None
    paso_texto = ", %d" % salto if salto != 1 else ""
    if ea is not None and eb is not None:
        if atras:
            alto, bajo = max(ea, eb), min(ea, eb)
            return "range(%d, %d, %d)" % (alto, bajo - 1, -salto)
        if ea <= eb:
            return "range(%d, %d%s)" % (ea, eb + 1, paso_texto)
        return "range(%d, %d, %d)" % (ea, eb - 1, -salto)
    if atras:
        return "range(%s, %s, %d)" % (a.codigo, p.desplazar(b, -1), -salto)
    if ea is not None:
        return "range(%d, %s%s)" % (ea, p.desplazar(b, 1), paso_texto)
    return "_es.rango(%s, %s%s)" % (a.codigo, b.codigo, paso_texto)


def _contar(atras: bool):
    """«cuenta de 1 a 10», «cuenta hasta 5», «cuenta atrás desde 10»."""

    def codigo(v: Valores, p: Any) -> Optional[Resultado]:
        a = v.get("a") or literal(1)
        b = v.get("b")
        paso = v.get("p")
        if "p2" in v and (paso is None or v["p2"].codigo != paso.codigo):
            return None
        if b is None:
            if not atras:
                return None
            b = literal(1)
        variable = (v.get("var") or ["n"])[0]
        rango = _rango(a, b, paso, p, atras)
        if rango is None:
            return None
        return _resultado_bucle([variable], rango, ["int"], variable)

    return codigo


def _para_desde_hasta(v: Valores, p: Any) -> Optional[Resultado]:
    """«para i desde 1 hasta 10 con paso 2» (como en el pseudocódigo de clase)."""
    variable: str = v["var"]
    if "p2" in v and v["p2"].codigo != v["p"].codigo:
        return None  # «de 10 en 10»: los dos números son el mismo salto
    rango = _rango(v["a"], v["b"], v.get("p"), p)
    if rango is None:
        return None
    return _resultado_bucle([variable], rango, ["int"], variable)


def _orden_a_un_objeto(n: Nodo, p: Any) -> bool:
    """True si ``n`` es pedirle algo, con datos, a un objeto de la persona («rex ladra 2»)."""
    from .clases import metodos_propios

    pedido = re.match(r"([^\W\d]\w*)\.([^\W\d]\w*)\(.+\)$", n.codigo)
    return bool(pedido) and n.tipo not in ("int", "float") and pedido.group(2) in metodos_propios(p, pedido.group(1))


def _repetir(v: Valores, p: Any) -> Optional[Resultado]:
    n: Nodo = v["n"]
    if p._clave(p.actual[0]) not in ("repite", "repetir", "haz", "hazlo") and _orden_a_un_objeto(n, p):
        return None  # «rex ladra 2 veces»: es rex quien ladra dos veces, no una cuenta
    variable = (v.get("var") or ["vuelta"])[0]
    return Resultado(
        "for %s in range(1, %s):" % (variable, p.desplazar(n, 1)),
        define=[(variable, "int")],
        asigna=[variable],
        bucle=variable,
    )


def _mientras_tenga(v: Valores, p: Any) -> Optional[str]:
    """«mientras queden elementos en lista» → ``while lista:``."""
    x: Nodo = v["x"]
    if x.desconocido or x.es_literal or x.tipo in _NO_RECORRIBLES:
        return None
    return "while %s:" % x.codigo


def _mientras_queden(v: Valores, p: Any) -> Optional[str]:
    """«mientras queden vidas» → ``while vidas > 0:``; con una lista, ``while lista:``."""
    x: Nodo = v["x"]
    if x.desconocido or x.es_literal:
        return None
    if x.tipo in ("int", "float"):
        return "while %s > 0:" % p.envolver(x)
    return _mientras_tenga(v, p)


def _comparacion(operador: str) -> Callable[[Valores, Any], Nodo]:
    """«hasta que x sea mayor que 10» → ``x > 10``."""

    def codigo(v: Valores, p: Any) -> Nodo:
        return p.comparar(v["a"], operador, v["b"])

    return codigo


def _esta_si_o_no(v: Valores, p: Any) -> Optional[Nodo]:
    """«si está terminado», «mientras no esté listo»: una variable que vale verdadero o falso."""
    x: Nodo = v["x"]
    if x.tipo != "bool" or not x.nombre_simple or x.codigo != x.nombre_simple:
        return None
    return p.nodo(x.codigo, "bool", [x])


# ---------------------------------------------------------------------------
# Funciones
# ---------------------------------------------------------------------------

#: «función sumar con varios números» → ``def sumar(*numeros)``.
_VARIOS = ("varios_", "varias_", "muchos_", "muchas_", "todos_", "todas_")


def _parametro(x: Any, p: Any) -> Tuple[str, str, Optional[str], bool]:
    """(código, nombre, tipo, si recoge varios) de un parámetro."""
    if x.defecto is None:
        for prefijo in _VARIOS:
            if x.nombre.startswith(prefijo) and len(x.nombre) > len(prefijo):
                nombre = p.sim.nombre_nuevo(x.nombre[len(prefijo):])
                return "*" + nombre, nombre, "tuple", True
    return x.codigo, x.nombre, x.defecto.tipo if x.defecto is not None else None, False


def _empieza_valor_por_defecto(claves: List[str]) -> bool:
    """¿Empiezan estas palabras como el valor por defecto de un dato («= 1», «que vale 1», «por defecto 1»)?"""
    return bool(claves) and (
        claves[0] in ("=", "vale")
        or claves[:2] in (["por", "defecto"], ["igual", "a"], ["que", "vale"], ["que", "por"])
        or (claves[0] == "que" and claves[1:2] in (["es"], ["sea"]) and "defecto" in claves)
    )


def _sigue_otro_parametro(params: List[Any], p: Any) -> bool:
    """«función f con a = 1 y b = 2»: lo que sigue a la cabecera es parte de los datos, no el cuerpo."""
    if not params:
        return False
    _, fin = p.actual
    claves = [t.clave for t in p.t[fin:fin + 8]]
    if _empieza_valor_por_defecto(claves):
        return True
    return claves[:1] in (["y"], ["e"], [","]) and len(claves) > 2 and _empieza_valor_por_defecto(claves[2:])


#: Tras «función f con x que...», estas palabras siguen hablando de los datos
#: («que por defecto es Ana», «que es un número»), no de lo que hace la función.
_NO_EMPIEZA_CUERPO = {"por", "es", "son", "sea", "sean", "vale", "valen", "valga", "valgan", "tiene", "tienen"}


def _cuerpo_tras_que(p: Any) -> bool:
    """«función saludar que muestra hola»: tras el «que» tiene que empezar una orden."""
    _, fin = p.actual
    if fin >= len(p.t):
        return False
    clave = p.t[fin].clave
    if clave in _NO_EMPIEZA_CUERPO:
        return False
    return clave in p.dic.claves_sentencia or clave in p.dic.claves_bloque


def _funcion(v: Valores, p: Any) -> Optional[Resultado]:
    nombre: str = v["nombre"]
    if nombre in RELLENO or nombre == "que":
        return None  # «define una función...», «función que...»: eso no es el nombre
    a, b = p.actual
    if b > a and p.t[b - 1].clave == "que" and not _cuerpo_tras_que(p):
        return None
    params = list(v.get("params") or [])
    if _sigue_otro_parametro(params, p):
        return None
    defectos = [x.defecto is not None for x in params]
    if True in defectos and not all(defectos[defectos.index(True):]):
        return None  # un dato sin valor por defecto detrás de uno con valor no vale en Python
    parametros = [_parametro(x, p) for x in params]
    estrellas = [k for k, x in enumerate(parametros) if x[3]]
    if estrellas and estrellas != [len(parametros) - 1]:
        # «con varios números» solo recoge todos los que lleguen si va al final.
        parametros = [(x.codigo, x.nombre, x.defecto.tipo if x.defecto is not None else None, False) for x in params]
    lista = [x[0] for x in parametros]
    minimo = sum(1 for x in params if x.defecto is None) - (1 if estrellas == [len(parametros) - 1] else 0)
    maximo = -1 if estrellas == [len(parametros) - 1] and estrellas else len(parametros)
    if p.en_clase:
        lista.insert(0, "self")
    return Resultado(
        "def %s(%s):" % (nombre, ", ".join(lista)),
        define=[(nombre, "func"), (_MARCA_DATOS + nombre, "datos:%d:%d" % (minimo, maximo))],
        define_dentro=[(x[1], x[2]) for x in parametros],
        ambito="funcion",
        nombre=nombre,
    )


def _funcion_varios(v: Valores, p: Any) -> Optional[Resultado]:
    """«función sumar con cualquier cantidad de números» → ``def sumar(*numeros):``."""
    nombre: str = v["nombre"]
    varios: str = v["varios"]
    if varios == nombre:
        return None
    lista = ["*" + varios]
    if p.en_clase:
        lista.insert(0, "self")
    return Resultado(
        "def %s(%s):" % (nombre, ", ".join(lista)),
        define=[(nombre, "func"), (_MARCA_DATOS + nombre, "datos:0:-1")],
        define_dentro=[(varios, "tuple")],
        ambito="funcion",
        nombre=nombre,
    )


def _llamar(v: Valores, p: Any) -> Optional[Nodo]:
    funcion: Nodo = v["f"]
    argumentos = v.get("args") or []
    codigo = p.envolver(funcion)
    if funcion.desconocido:
        # Una función que todavía no existe (se definirá más tarde).
        if len(funcion.desconocidas) != 1 or not isinstance(funcion.valor, str):
            return None
        codigo = nombre_python(funcion.valor.replace(" ", "_"))
        funcion = funcion.con(desconocido=False, desconocidas=())
    return p.nodo(
        "%s(%s)" % (codigo, ", ".join(a.codigo for a in argumentos)),
        None,
        [funcion] + list(argumentos),
    )


def _devolver_varios(v: Valores, p: Any) -> Optional[str]:
    """«devuelve a y b» → ``return a, b`` (pero «devuelve x mayor que 1 y menor que 9» es un «y»)."""
    valores = list(v["valores"])
    if len(valores) < 2:
        return None
    if any(x.desconocido or x.dudoso or x.tipo == "bool" or x.comparacion for x in valores):
        return None
    return "return %s" % ", ".join(x.codigo for x in valores)


def _devolver_uno_u_otro(v: Valores, p: Any) -> Optional[str]:
    """«devuelve x si x mayor que 0 si no devuelve 0» → ``return x if x > 0 else 0``."""
    a: Nodo = v["a"]
    b: Nodo = v["b"]
    condicion: Nodo = v["cond"]
    if condicion.desconocido or condicion.dudoso:
        return None
    return "return %s if %s else %s" % (a.codigo, condicion.codigo, b.codigo)


def _cuerpo_devolver(v: Valores, p: Any) -> str:
    return "return %s" % v["valor"].codigo if "valor" in v else "return"


def _cuerpo_romper(v: Valores, p: Any) -> str:
    return "break"


def _cuerpo_continuar(v: Valores, p: Any) -> str:
    return "continue"


def _sino_detras(p: Any) -> bool:
    """True si en la orden hay un «si no» después del primer «si» (es un «a si c si no b»)."""
    a, b = p.actual
    claves = [t.clave for t in p.t[a:b]]
    if "si" not in claves:
        return False
    resto = claves[claves.index("si") + 1:]
    return "sino" in resto or any(x == "si" and y == "no" for x, y in zip(resto, resto[1:]))


def _siempre(v: Valores, p: Any) -> Optional[str]:
    """«repite siempre», «bucle»; «repite» a secas solo si lo que se repite va entre paréntesis."""
    inicio, fin = p.actual
    if fin - inicio == 1 and p.t[inicio].clave in ("repite", "repetir") and (fin >= p.n or p.t[fin].clave != "("):
        return None  # «repite» sin decir qué ni cuántas veces: le falta algo
    return "while True:"


def _si_detras(cuerpo: Callable[[Valores, Any], Optional[str]]):
    """«rompe si x es 5» → ``if x == 5: break`` (la condición va detrás)."""

    def codigo(v: Valores, p: Any) -> Optional[str]:
        condicion: Nodo = v["cond"]
        if condicion.desconocido or _sino_detras(p):
            return None
        if p.t[p.actual[0] + 1].clave not in ("si", "cuando", "en", "una", "nada") and condicion.dudoso:
            return None  # «para x»: sin «si» delante, tiene que ser una condición de verdad
        texto = cuerpo(v, p)
        if texto is None:
            return None
        return "if %s:\n    %s" % (condicion.codigo, texto)

    return codigo


# ---------------------------------------------------------------------------
# Módulos
# ---------------------------------------------------------------------------


def _lo_que_trae(p: Any, modulo: str) -> Dict[str, Optional[str]]:
    """Lo que hay en un módulo (nombre → tipo), para entender después «doble de 4».

    Si es otro programa en español, de paso se aprende lo que se sabe de sus
    clases («rex ladra» se entiende igual que si la clase estuviera aquí).
    """
    visto = modulos_es.lo_que_trae(modulo)
    if visto.fallo:
        raise ErrorEspanol("No puedo usar ese programa. " + visto.fallo)
    for clave, valor in visto.metodos.items():
        if clave != " metodo actual":
            p.sim.metodos.setdefault(clave, valor)
    return visto.nombres


def _programa_en_espanol(p: Any, modulo: str) -> bool:
    """True si ``modulo`` es otro programa en español (se pidió por su archivo o está en la carpeta)."""
    if isinstance(modulo, modulos_es.Archivo):
        if modulos_es.hay_modulo_de_python(modulo):
            archivo = modulo.split(".")[-1]
            raise ErrorEspanol(
                "«%s.es» se llama igual que el módulo «%s» de Python y no se puede usar así. "
                "Ponle otro nombre al archivo (por ejemplo «mi_%s.es»)." % (archivo, modulo, archivo)
            )
        return True
    return modulos_es.es_programa(modulo) is not None


def _todo_de(p: Any, modulo: str) -> Resultado:
    """``from modulo import *``: todo lo que hay en un módulo queda a mano."""
    if p.sim.ambito != "modulo":
        raise ErrorEspanol("Eso va fuera de las funciones y de las clases (lo normal es al principio del programa).")
    return Resultado("from %s import *" % modulo, define=sorted(_lo_que_trae(p, modulo).items()))


def _importar(v: Valores, p: Any) -> Resultado:
    modulos = [v["m"]] + ([v["m2"]] if "m2" in v else [])
    enteros: List[str] = []  # los que se cargan con su nombre («import math»)
    lineas: List[str] = []
    define: List[Tuple[str, Optional[str]]] = []
    for m in modulos:
        es_programa = _programa_en_espanol(p, m)
        if not isinstance(m, modulos_es.Archivo):
            enteros.append(m)
            define.append((m.split(".")[0], "modulo"))
        if es_programa:
            # Otro programa en español: lo normal es querer usar lo que tiene sin más.
            todo = _todo_de(p, m)
            lineas.append(todo.codigo)
            define.extend(todo.define)
    if enteros:
        lineas.insert(0, "import %s" % ", ".join(enteros))
    return Resultado("\n".join(lineas), define=define)


def _usar_archivo(v: Valores, p: Any) -> Optional[Resultado]:
    """«usa el archivo utilidades.es»: solo para programas en español (lo demás sigue su camino)."""
    if not isinstance(v["m"], modulos_es.Archivo):
        return None
    return _importar(v, p)


def _importar_todo(v: Valores, p: Any) -> Resultado:
    modulo: str = v["m"]
    _programa_en_espanol(p, modulo)  # si se llama como un módulo de Python, se avisa
    return _todo_de(p, modulo)


def _importar_como(v: Valores, p: Any) -> Optional[Resultado]:
    modulo: str = v["m"]
    alias: str = v["alias"]
    if alias == modulo:
        return None
    if _programa_en_espanol(p, modulo):
        _lo_que_trae(p, modulo)
    return Resultado("import %s as %s" % (modulo, alias), define=[(alias, "modulo")])


def _importar_de(v: Valores, p: Any) -> Optional[Resultado]:
    modulo: str = v["m"]
    texto: str = v["nombres"].valor
    if normalizar(texto) in ("todo", "todo lo que tiene", "todo lo que hay", "todos", "todas", "todas las funciones"):
        return _importar_todo(v, p)
    nombres = [n for n in re.split(r"\s*(?:,|\by\b|\be\b)\s*", texto.strip()) if n]
    if not nombres or not all(n.isidentifier() for n in nombres):
        return None
    _programa_en_espanol(p, modulo)
    tipos = _lo_que_trae(p, modulo)
    reales = []
    for n in nombres:
        # «importa Doble de utilidades»: vale aunque no se escriba igual de mayúsculas o tildes.
        iguales = [real for real in tipos if normalizar(real) == normalizar(n)]
        reales.append(n if n in tipos or not iguales else iguales[0])
    return Resultado(
        "from %s import %s" % (modulo, ", ".join(reales)), define=[(n, tipos.get(n)) for n in reales]
    )


# ---------------------------------------------------------------------------
# Errores
# ---------------------------------------------------------------------------

#: Nombre interno que marca que estamos dentro de un «si falla» (no sale en el código).
_MARCA_ERROR = "_sentencias_dentro_de_si_falla"


def _si_falla(v: Valores, p: Any) -> Resultado:
    error = v.get("error") or "Exception"
    nombre = v.get("nombre")
    marca = [(_MARCA_ERROR, "error")]
    if nombre:
        return Resultado("except %s as %s:" % (error, nombre), define_dentro=[(nombre, "objeto")] + marca)
    return Resultado("except %s:" % error, define_dentro=marca)


def _el_error(v: Valores, p: Any) -> Optional[Nodo]:
    """«muestra el error» dentro de un «si falla»: qué ha fallado, explicado en español."""
    if p.sim.buscar(_MARCA_ERROR) is None:
        return None
    return p.nodo("_es.sentencias_error()", "str")


#: «lanza un error», «lanza otro error»: un error nuevo, no el mismo otra vez.
_ERROR_NUEVO = frozenset(["un", "una", "otro", "otra", "nuevo", "nueva"])


def _relanzar(v: Valores, p: Any) -> Optional[str]:
    """«vuelve a lanzar el error» (dentro de un «si falla») → ``raise``."""
    if p.sim.buscar(_MARCA_ERROR) is None:
        return None
    a, b = p.actual
    claves = [t.clave for t in p.t[a:b]]
    for k, c in enumerate(claves):
        if c in ("error", "fallo"):
            break
        siguiente = claves[k + 1] if k + 1 < len(claves) else ""
        anterior = claves[k - 1] if k > 0 else ""
        if c in _ERROR_NUEVO and not (c == "otra" and siguiente == "vez") and not (c == "nuevo" and anterior == "de"):
            return None  # pero «lánzalo otra vez» o «de nuevo» sí es el mismo
    return "raise"


def _lanzar(v: Valores, p: Any) -> str:
    error = v.get("error") or "Exception"
    mensaje = v.get("mensaje")
    if mensaje is not None:
        return "raise %s(%s)" % (error, mensaje.codigo)
    return "raise %s" % error


def _asegurar(v: Valores, p: Any) -> str:
    condicion: Nodo = v["cond"]
    mensaje = v.get("mensaje")
    if mensaje is not None:
        return "assert %s, %s" % (condicion.codigo, mensaje.codigo)
    return "assert %s" % condicion.codigo


def _global(v: Valores, p: Any) -> Optional[str]:
    nombres = [n for n in re.split(r"\s*(?:,|\by\b|\be\b)\s*", v["nombres"].valor.strip()) if n]
    if not nombres:
        return None
    reales = []
    for n in nombres:
        encontrado = p.sim.buscar(n)
        reales.append(encontrado[0] if encontrado else n)
    if not all(n.isidentifier() for n in reales):
        return None
    return "global %s" % ", ".join(reales)


def _esperar(multiplicador: int):
    def codigo(v: Valores, p: Any) -> str:
        n: Nodo = v["n"]
        if multiplicador == 1:
            return "time.sleep(%s)" % n.codigo
        valor = p.entero(n)
        if valor is not None:
            return "time.sleep(%d)" % (valor * multiplicador)
        return "time.sleep(%s * %d)" % (p.envolver(n), multiplicador)

    return codigo


#: Lo que se escribe al esperar a que se pulse Enter.
_PULSA_ENTER = "input('Pulsa Enter para seguir...')"

ENTRADAS: List[Entrada] = [
    # --- Mostrar ---------------------------------------------------------
    Entrada(
        python="print(..., end='')",
        formas=[
            "<mostrar> {valores:lista} sin [salto de] linea",
            "<mostrar> {valores:lista} sin saltar [de] linea",
            "<mostrar> {valores:lista} en la misma linea",
            "<mostrar> {valores:lista} sin bajar [de linea]",
            "<mostrar> {valores:lista} sin cambiar de linea",
        ],
        codigo=_mostrar_sin_salto,
        clase="sentencia",
        descripcion="Muestra algo sin pasar a la línea siguiente",
        ejemplos=[("muestra cargando sin salto de línea", "print('cargando', end='')")],
    ),
    Entrada(
        python="print(..., sep=...)",
        formas=[
            "<mostrar> {valores:lista} (separados|separadas|separado|separada) (por|con) {sep:expr}",
            "<mostrar> {valores:lista} con {sep:expr} entre medias",
        ],
        codigo=_mostrar_separado,
        clase="sentencia",
        descripcion="Muestra varias cosas con un separador entre ellas",
        nota="Se puede decir con palabras: «separados por comas», «por guiones», «por espacios»...",
        ejemplos=[
            ("muestra 1, 2 y 3 separados por '-'", "print(1, 2, 3, sep='-')"),
            ("muestra a, b y c separados por comas", "print(a, b, c, sep=', ')"),
            ("muestra lista separada por guiones", "print(*lista, sep='-')"),
        ],
    ),
    Entrada(
        python="print(*lista, sep='\\n')",
        formas=[
            "<mostrar> {x:expr} (uno por linea|una por linea|uno debajo de otro|una debajo de otra|cada uno en una linea|cada una en una linea|en lineas separadas|linea a linea|en columna)",
        ],
        codigo=_mostrar_elementos("\n"),
        clase="sentencia",
        descripcion="Muestra los elementos de una lista, cada uno en su línea",
        ejemplos=[("muestra frutas una por línea", "print(*frutas, sep='\\n')")],
    ),
    Entrada(
        python="print(*lista)",
        formas=["<mostrar> {x:expr} (sin corchetes|sin comas ni corchetes|uno detras de otro|una detras de otra)"],
        codigo=_mostrar_elementos(None),
        clase="sentencia",
        descripcion="Muestra los elementos de una lista seguidos, sin corchetes ni comillas",
        ejemplos=[("muestra numeros sin corchetes", "print(*numeros)")],
    ),
    Entrada(
        python="print()",
        formas=[
            "<mostrar> [una] linea (en blanco|vacia)",
            "<mostrar> [un] salto de linea",
            "(salta|deja|saltar|dejar) [una] linea [(en blanco|vacia)]",
            "(salta|saltar|cambia|cambiar) de linea",
            "[una] linea (en blanco|vacia)",
            "<mostrar>",
        ],
        codigo="print()",
        clase="sentencia",
        descripcion="Deja una línea en blanco",
        ejemplos=[("deja una línea", "print()")],
    ),
    Entrada(
        python="print(x) (el valor de x)",
        formas=[
            "<mostrar> (el valor de|lo que vale|lo que guarda|lo que tiene|el valor que tiene) [la variable] {x:expr}",
            "<mostrar> la variable {x:expr}",
        ],
        codigo=_mostrar_variable,
        clase="sentencia",
        descripcion="Muestra lo que guarda una variable",
        ejemplos=[("muestra el valor de x", "print(x)"), ("muestra la variable nombre", "print(nombre)")],
    ),
    Entrada(
        python="for ...: print(x)",
        formas=["<mostrar> {valores:lista} {n:expr} (veces|vez) [seguidas|seguidos|seguido]"],
        codigo=_mostrar_veces,
        clase="sentencia",
        texto_en=("valores",),
        descripcion="Muestra lo mismo varias veces, una debajo de otra",
        ejemplos=[("muestra hola 3 veces", "for vuelta in range(1, 4):\n    print('hola')")],
    ),
    Entrada(
        python="print(x)",
        formas=[
            "<mostrar> {valores:lista}",
            "<mostrar> (en|por) pantalla {valores:lista}",
            "<mostrar> {valores:lista} (en|por) pantalla",
        ],
        codigo=_mostrar,
        clase="sentencia",
        texto_en=("valores",),
        descripcion="Muestra en pantalla un texto, un número o el valor de una variable",
        nota="Las palabras que no son variables se muestran tal cual: «muestra hola nombre» → hola Ana.",
        ejemplos=[
            ("muestra hola", "print('hola')"),
            ("muestra nombre", "print(nombre)"),
            ("muestra hola nombre", "print(f'hola {nombre}')"),
            ("imprime 5 más 3", "print(5 + 3)"),
            ("escribe nombre y edad", "print(nombre, edad)"),
            ("di 'el total es' total", "print(f'el total es {_es.texto(total)}')"),
        ],
    ),
    # --- Calcular --------------------------------------------------------
    Entrada(
        python="print(expresión)",
        formas=[
            "(cuanto es|cuanto son|cuanto vale|cuanto da|calcula|calcular|que es|que vale|dime cuanto es) {x:expr}",
            "(cual es|cuales son|cual seria|cuanto seria|cuanto hacen|cuanto dan|cuanto valen|a cuanto equivale|a cuanto equivalen) {x:expr}",
            "(dime|di|dinos|sabes|sabrias decirme|me dices|me puedes decir|puedes decirme) (cuanto es|cuanto son|cuanto vale|cuanto da|cual es|cuales son|que es) {x:expr}",
            "(el resultado de|resultado de|haz la cuenta) {x:expr}",
            "(cual es|dime|di|cuanto es|sabes|me dices) el valor de {x:expr}",
        ],
        codigo=_calcular,
        clase="sentencia",
        descripcion="Calcula algo y enseña el resultado",
        ejemplos=[("cuánto es 7 por 6", "print(7 * 6)"), ("calcula largo de lista", "print(len(lista))")],
    ),
    # --- Guardar ---------------------------------------------------------
    Entrada(
        python="x = valor",
        formas=[
            "{destino:destino} (vale|valen|=|sera|seran|pasa a valer|pasa a ser|ahora vale|ahora es|tiene el valor|toma el valor|queda en) {valor:valor}",
        ],
        codigo=_asignar,
        clase="sentencia",
        texto_en=("valor",),
        descripcion="Guarda un valor en una variable (la crea si no existe)",
        nota="Varias a la vez: «a y b valen 1 y 2» guarda 1 en a y 2 en b; «a y b valen 0» pone las dos a 0.",
        ejemplos=[
            ("edad vale 20", "edad = 20"),
            ("nombre vale Ana", "nombre = 'Ana'"),
            ("x = 5 más 3", "x = 5 + 3"),
            ("precio total vale 10", "precio_total = 10"),
            ("colores vale rojo, verde y azul", "colores = ['rojo', 'verde', 'azul']"),
            ("saludo vale hola nombre", "saludo = f'hola {nombre}'"),
            ("a y b valen 1 y 2", "a, b = 1, 2"),
            ("ancho y alto valen 0", "ancho = alto = 0"),
        ],
    ),
    Entrada(
        python="x = valor",
        formas=["{destino:destino} (es|son|es igual a|son iguales a|igual a|iguales a) {valor:valor}"],
        codigo=_asignar_es,
        clase="sentencia",
        texto_en=("valor",),
        descripcion="Guarda un valor con «es» (si no es una pregunta como «x es mayor que 5»)",
        ejemplos=[("ciudad es Madrid", "ciudad = 'Madrid'"), ("x es 7", "x = 7"), ("x igual a 5", "x = 5")],
    ),
    Entrada(
        python="x = valor",
        formas=["(guarda|guardar|almacena|almacenar|apunta|pon|mete) {valor:valor} en {destino:destino}"],
        codigo=_guardar_en,
        clase="sentencia",
        texto_en=("valor",),
        descripcion="Guarda un valor en una variable (si es una lista, lo añade al final)",
        ejemplos=[("guarda 5 en puntos", "puntos = 5"), ("guarda 3 en lista", "lista.append(3)")],
    ),
    Entrada(
        python="x = valor",
        formas=["(guarda|guardar|almacena|almacenar|apunta|anota) en {resto:texto}"],
        codigo=_guardar_en_destino,
        clase="sentencia",
        texto_en=("valor",),
        descripcion="Guarda un valor diciendo antes dónde: «guarda en total 5»",
        ejemplos=[
            ("guarda en total 5", "total = 5"),
            ("guarda en lista 3", "lista.append(3)"),
            ("guarda en nombre lo que escriba el usuario", "nombre = _es.pedir('')"),
        ],
    ),
    Entrada(
        python="x = valor",
        formas=[
            "(pon|cambia|asigna|establece|fija|deja) {destino:destino} (a|como|=|con valor|con el valor) {valor:valor}",
            "asigna {valor:valor} a {destino:destino}",
            "sea {destino:destino} (igual a|=) {valor:valor}",
            "(inicializa|inicializar|inicia|iniciar|reinicia|reiniciar) {destino:destino} (a|en|con|=|con valor|con el valor|con un valor de) {valor:valor}",
            "(haz que|hacer que) {destino:destino} (valga|pase a valer|tenga el valor) {valor:valor}",
        ],
        codigo=_asignar,
        clase="sentencia",
        texto_en=("valor",),
        descripcion="Cambia el valor de una variable",
        ejemplos=[
            ("pon x a 10", "x = 10"),
            ("asigna 3 a vidas", "vidas = 3"),
            ("sea z igual a 2", "z = 2"),
            ("inicializa contador a 0", "contador = 0"),
        ],
    ),
    Entrada(
        python="x = valor",
        formas=[
            "(crea|crear|declara|declarar|haz|nueva|define) [una|la] [nueva] variable {destino:destino} [(con|=|que valga|igual a|con valor|con el valor|valiendo|que vale) {valor:valor}]",
            "(crea|crear|declara|declarar) [las] variables {destino:destino} [(con|=|que valgan|valiendo|con valor|con el valor) {valor:valor}]",
        ],
        codigo=_crear_variable,
        clase="sentencia",
        texto_en=("valor",),
        descripcion="Crea una variable (vacía, o con un valor)",
        ejemplos=[
            ("crea una variable puntos con 0", "puntos = 0"),
            ("crea la variable resultado", "resultado = None"),
            ("crea las variables ancho y alto con 0", "ancho = alto = 0"),
        ],
    ),
    Entrada(
        python="a, b = b, a",
        formas=["(intercambia|intercambiar|cambia de sitio) {a:destino} (y|e|con|por) {b:destino}"],
        codigo=_intercambiar,
        clase="sentencia",
        descripcion="Intercambia los valores de dos variables",
        ejemplos=[("intercambia a y b", "a, b = b, a")],
    ),
    Entrada(
        python="x += n",
        formas=[
            "(suma|sumale|sumar) {valor:lista} a {destino:destino}",
            "{destino:destino} +=  {valor:expr}",
        ],
        codigo=_sumar_a,
        clase="sentencia",
        descripcion="Suma una cantidad a una variable (o varias: «suma a y b a total»)",
        ejemplos=[
            ("suma 1 a contador", "contador += 1"),
            ("suma precio a total", "total += precio"),
            ("suma 2 y 3 a total", "total += 2 + 3"),
        ],
    ),
    Entrada(
        python="x -= n",
        formas=[
            "(resta|restale|restar|descuenta) {valor:expr} (a|de) {destino:destino}",
            "(quita|quitale) {valor:expr} a {destino:destino}",
            "{destino:destino} -= {valor:expr}",
        ],
        codigo=_restar_a,
        clase="sentencia",
        descripcion="Resta una cantidad a una variable",
        ejemplos=[("resta 1 a vidas", "vidas -= 1"), ("quita 5 a puntos", "puntos -= 5")],
    ),
    Entrada(
        python="x *= n",
        formas=["(multiplica|multiplicar) {destino:destino} (por|x) {valor:expr}", "{destino:destino} *= {valor:expr}"],
        codigo=_aumentar("*="),
        clase="sentencia",
        descripcion="Multiplica una variable por algo",
        ejemplos=[("multiplica precio por 2", "precio *= 2")],
    ),
    Entrada(
        python="x //= n",
        formas=[
            "(divide|dividir) {destino:destino} (entre|por) {valor:expr} (sin decimales|quitando los decimales|y quita los decimales|division entera|con division entera)",
            "(divide|dividir) {destino:destino} sin decimales (entre|por) {valor:expr}",
            "{destino:destino} //= {valor:expr}",
        ],
        codigo=_aumentar("//="),
        clase="sentencia",
        descripcion="Divide una variable y se queda solo con la parte entera",
        ejemplos=[("divide x entre 2 sin decimales", "x //= 2")],
    ),
    Entrada(
        python="x /= n",
        formas=["(divide|dividir) {destino:destino} (entre|por) {valor:expr}", "{destino:destino} /= {valor:expr}"],
        codigo=_aumentar("/="),
        clase="sentencia",
        descripcion="Divide una variable entre algo",
        ejemplos=[("divide total entre 2", "total /= 2")],
    ),
    Entrada(
        python="x /= 2",
        formas=[
            "(reduce|reducir|divide|dividir|parte|partir|deja) {destino:destino} (a|en|por) (mitad|la mitad)",
        ],
        codigo=_aumentar("/=", "2"),
        clase="sentencia",
        descripcion="Deja una variable en la mitad de lo que valía",
        ejemplos=[("reduce precio a la mitad", "precio /= 2")],
    ),
    Entrada(
        python="x %= n",
        formas=[
            "{destino:destino} (pasa a ser|pasa a valer|se queda con|ahora es|ahora vale|queda en) [el] resto de [dividir] {otro:expr} (entre|por) {valor:expr}",
            "(quedate con|quedarse con|guarda) [el] resto de [dividir] {destino:destino} (entre|por) {valor:expr}",
            "{destino:destino} %= {valor:expr}",
        ],
        codigo=_resto,
        clase="sentencia",
        descripcion="Cambia una variable por el resto de dividirla entre algo",
        ejemplos=[
            ("x pasa a ser el resto de x entre 3", "x %= 3"),
            ("quédate con el resto de dividir n entre 10", "n %= 10"),
        ],
    ),
    Entrada(
        python="x **= 2",
        formas=["(eleva|elevar) {destino:destino} al cuadrado", "(eleva|elevar) {destino:destino} a (dos|2)"],
        codigo=_aumentar("**=", "2"),
        clase="sentencia",
        descripcion="Cambia una variable por su cuadrado (multiplicada por sí misma)",
        ejemplos=[("eleva x al cuadrado", "x **= 2")],
    ),
    Entrada(
        python="x **= 3",
        formas=["(eleva|elevar) {destino:destino} al cubo"],
        codigo=_aumentar("**=", "3"),
        clase="sentencia",
        descripcion="Cambia una variable por su cubo",
        ejemplos=[("eleva lado al cubo", "lado **= 3")],
    ),
    Entrada(
        python="x **= n",
        formas=[
            "(eleva|elevar) {destino:destino} (a|a potencia|a potencia de|a la potencia|a la potencia de) {valor:expr}",
            "{destino:destino} **= {valor:expr}",
        ],
        codigo=_aumentar("**="),
        clase="sentencia",
        descripcion="Eleva una variable a una potencia",
        ejemplos=[("eleva x a 4", "x **= 4")],
    ),
    Entrada(
        python="x += 1",
        formas=[
            "(aumenta|incrementa|sube|aumentar|incrementar|subir) {destino:destino} [en {valor:expr}]",
            "{destino:destino} ++",
            "{destino:destino} mas mas",
        ],
        codigo=_aumentar("+=", "1"),
        clase="sentencia",
        descripcion="Aumenta una variable (en 1 si no se dice cuánto)",
        ejemplos=[("aumenta contador", "contador += 1"), ("sube nivel en 2", "nivel += 2")],
    ),
    Entrada(
        python="x -= 1",
        formas=[
            "(disminuye|decrementa|baja|reduce|disminuir|decrementar|bajar|reducir) {destino:destino} [en {valor:expr}]",
            "{destino:destino} --",
            "{destino:destino} menos menos",
        ],
        codigo=_aumentar("-=", "1"),
        clase="sentencia",
        descripcion="Disminuye una variable (en 1 si no se dice cuánto)",
        ejemplos=[("disminuye vidas", "vidas -= 1"), ("baja x en 3", "x -= 3")],
    ),
    Entrada(
        python="x *= 2",
        formas=["(duplica|dobla|duplicar|doblar) {destino:destino}"],
        codigo=_aumentar("*=", "2"),
        clase="sentencia",
        descripcion="Multiplica una variable por dos",
        ejemplos=[("duplica puntos", "puntos *= 2")],
    ),
    Entrada(
        python="x *= 3",
        formas=["(triplica|triplicar) {destino:destino}"],
        codigo=_aumentar("*=", "3"),
        clase="sentencia",
        descripcion="Multiplica una variable por tres",
        ejemplos=[("triplica puntos", "puntos *= 3")],
    ),
    # --- Contado al revés: primero la variable y luego lo que le pasa -----
    Entrada(
        python="x += 1",
        formas=[
            "{destino:destino} <sube> en {valor:expr}",
            "{destino:destino} <sube> {valor:expr}",
            "{destino:destino} <sube>",
            "{destino:destino} (gana|ganan|suma|suman) {valor:expr}",
        ],
        codigo=_le_pasa("+=", "1"),
        clase="sentencia",
        descripcion="Una variable sube (contado al revés: primero la variable y luego lo que le pasa)",
        ejemplos=[
            ("contador aumenta en 1", "contador += 1"),
            ("los puntos suben en 10", "puntos += 10"),
            ("puntos gana 5", "puntos += 5"),
            ("contador aumenta", "contador += 1"),
        ],
    ),
    Entrada(
        python="x -= 1",
        formas=[
            "{destino:destino} <baja> en {valor:expr}",
            "{destino:destino} <baja> {valor:expr}",
            "{destino:destino} <baja>",
            "{destino:destino} (pierde|pierden) {valor:expr}",
        ],
        codigo=_le_pasa("-=", "1"),
        clase="sentencia",
        descripcion="Una variable baja (contado al revés)",
        ejemplos=[
            ("las vidas bajan en 1", "vidas -= 1"),
            ("vidas disminuye", "vidas -= 1"),
            ("puntos pierde 3", "puntos -= 3"),
        ],
    ),
    Entrada(
        python="x = valor",
        formas=["{destino:destino} (<sube>|<baja>) (a|hasta) {valor:expr}"],
        codigo=_pasa_a_valer,
        clase="sentencia",
        descripcion="Una variable sube o baja hasta un valor",
        ejemplos=[("nivel sube a 3", "nivel = 3"), ("precio baja hasta 10", "precio = 10")],
    ),
    Entrada(
        python="x *= 2",
        formas=["{destino:destino} (se duplica|se duplican|se dobla|se doblan)"],
        codigo=_le_pasa("*=", "2"),
        clase="sentencia",
        descripcion="Una variable pasa a valer el doble",
        ejemplos=[("puntos se duplica", "puntos *= 2")],
    ),
    Entrada(
        python="x *= 3",
        formas=["{destino:destino} (se triplica|se triplican)"],
        codigo=_le_pasa("*=", "3"),
        clase="sentencia",
        descripcion="Una variable pasa a valer el triple",
        ejemplos=[("puntos se triplica", "puntos *= 3")],
    ),
    Entrada(
        python="x *= n",
        formas=["{destino:destino} (se multiplica|se multiplican) por {valor:expr}"],
        codigo=_le_pasa("*="),
        clase="sentencia",
        descripcion="Una variable se multiplica por un número",
        ejemplos=[("precio se multiplica por 2", "precio *= 2")],
    ),
    Entrada(
        python="x /= n",
        formas=[
            "{destino:destino} (se divide|se dividen) (entre|por) {valor:expr}",
            "{destino:destino} (se reduce|se reducen|baja|bajan|queda|quedan) a la mitad",
        ],
        codigo=_le_pasa("/=", "2"),
        clase="sentencia",
        descripcion="Una variable se divide entre un número",
        ejemplos=[("precio se divide entre 2", "precio /= 2"), ("precio se reduce a la mitad", "precio /= 2")],
    ),
    Entrada(
        python="x = -x",
        formas=["(cambia|cambiar|invierte|invertir|dale la vuelta a) [el] signo (de|a) {destino:destino}"],
        codigo=_cambiar_signo,
        clase="sentencia",
        descripcion="Cambia el signo de un número (de positivo a negativo y al revés)",
        ejemplos=[("cambia el signo de x", "x = -x")],
    ),
    Entrada(
        python="x = not x",
        formas=["(alterna|alternar|conmuta|conmutar) {destino:destino}", "(invierte|invertir) [el] valor de {destino:destino}"],
        codigo=_alternar,
        clase="sentencia",
        descripcion="Cambia un verdadero por falso y al revés (como un interruptor)",
        ejemplos=[("alterna terminado", "terminado = not terminado")],
    ),
    Entrada(
        python="del x",
        formas=[
            "(borra|elimina|olvida) la variable {destino:destino}",
            "(borra|elimina|olvida) [las] variables {destino:destino}",
            "(olvida|borra|elimina) {destino:destino}",
        ],
        codigo=_borrar_variable,
        clase="sentencia",
        descripcion="Borra una variable",
        ejemplos=[("borra la variable x", "del x"), ("borra las variables a y b", "del a, b")],
    ),
    # --- Pedir datos -----------------------------------------------------
    Entrada(
        python="x = input() (número)",
        formas=[
            "<pedir> un numero [<sentencias_por_teclado>] [<sentencias_y_guardalo> en] {destino:destino}",
            "<pedir> {destino:destino} como numero",
            "<pedir> el numero {destino:destino}",
            "<pedir> un numero (decimal|real|cualquiera|con decimales) [<sentencias_por_teclado>] [<sentencias_y_guardalo> en] {destino:destino}",
            "<pedir> un numero (decimal|real|cualquiera|con decimales) [<sentencias_por_teclado>]",
            "<pedir> {destino:destino} como numero <sentencias_diciendo> {mensaje:valor}",
            "<pedir> un numero [decimal|real|cualquiera|con decimales] {destino:destino} <sentencias_diciendo> {mensaje:valor}",
            "<pedir> un numero (decimal|real|cualquiera|con decimales) <sentencias_diciendo> {mensaje:valor}",
            "<pedir> un numero [decimal|real|cualquiera|con decimales] <sentencias_diciendo> {mensaje:valor} <sentencias_y_guardalo> en {destino:destino}",
            "<pedir> {mensaje:valor} <sentencias_y_guardalo> en {destino:destino} como numero",
            "<pedir> {mensaje:valor} <sentencias_y_guardalo> como numero en {destino:destino}",
        ],
        codigo=_pedir("pedir_numero"),
        clase="sentencia",
        texto_en=("mensaje",),
        descripcion="Pide un número (vuelve a preguntar si no se escribe un número)",
        ejemplos=[
            ("pide un número n", "n = _es.pedir_numero('N: ')"),
            ("pide un número decimal", "numero = _es.pedir_numero('Número: ')"),
            ('pide edad como número diciendo "¿Cuántos años tienes?"', "edad = _es.pedir_numero('¿Cuántos años tienes? ')"),
            ('pregunta "¿Cuántos años tienes?" y guárdalo en edad como número', "edad = _es.pedir_numero('¿Cuántos años tienes? ')"),
            ("lee un número del teclado y guárdalo en n", "n = _es.pedir_numero('N: ')"),
        ],
    ),
    Entrada(
        python="x = int(input()) (número entero)",
        formas=[
            "<pedir> un numero entero [<sentencias_por_teclado>] [<sentencias_y_guardalo> en] {destino:destino}",
            "<pedir> {destino:destino} como numero entero",
            "<pedir> el numero entero {destino:destino}",
            "<pedir> un numero entero [<sentencias_por_teclado>]",
            "<pedir> {destino:destino} como numero entero <sentencias_diciendo> {mensaje:valor}",
            "<pedir> un numero entero {destino:destino} <sentencias_diciendo> {mensaje:valor}",
            "<pedir> un numero entero <sentencias_diciendo> {mensaje:valor} [<sentencias_y_guardalo> en {destino:destino}]",
            "<pedir> {mensaje:valor} <sentencias_y_guardalo> en {destino:destino} como numero entero",
            "<pedir> {mensaje:valor} <sentencias_y_guardalo> como numero entero en {destino:destino}",
        ],
        codigo=_pedir("sentencias_pedir_entero"),
        clase="sentencia",
        texto_en=("mensaje",),
        descripcion="Pide un número sin decimales (vuelve a preguntar si se escribe otra cosa)",
        ejemplos=[
            ("pide un número entero n", "n = _es.sentencias_pedir_entero('N: ')"),
            ("pide un número entero", "numero = _es.sentencias_pedir_entero('Número: ')"),
        ],
    ),
    Entrada(
        python="x = input() (texto)",
        formas=[
            "<pedir> {destino:destino} (como texto|en texto|como palabra|tal cual|sin convertir)",
            "<pedir> {destino:destino} como texto <sentencias_diciendo> {mensaje:valor}",
            "<pedir> {mensaje:valor} <sentencias_y_guardalo> en {destino:destino} como texto",
            "<pedir> {mensaje:valor} <sentencias_y_guardalo> como texto en {destino:destino}",
        ],
        codigo=_pedir_texto,
        clase="sentencia",
        texto_en=("mensaje",),
        descripcion="Pide un dato y lo guarda como texto, aunque se escriban cifras (un teléfono, un código...)",
        ejemplos=[("pide teléfono como texto", "telefono = input('Teléfono: ')")],
    ),
    Entrada(
        python="x = input('mensaje')",
        formas=[
            "<pedir> {destino:destino} <sentencias_diciendo> {mensaje:valor}",
            "<pedir> {mensaje:valor} <sentencias_y_guardalo> en {destino:destino}",
        ],
        codigo=_pedir("pedir"),
        clase="sentencia",
        texto_en=("mensaje",),
        descripcion="Pide un dato con una pregunta",
        ejemplos=[
            ("pide nombre diciendo cómo te llamas", "nombre = _es.pedir('¿Cómo te llamas? ')"),
            ('pregunta "¿Cómo te llamas?" y guárdalo en nombre', "nombre = _es.pedir('¿Cómo te llamas? ')"),
            ('pide el nombre con "¿Cómo te llamas?"', "nombre = _es.pedir('¿Cómo te llamas? ')"),
        ],
    ),
    Entrada(
        python="x = input()",
        formas=[
            "<pedir> {destino:destino} [<sentencias_por_teclado>]",
            "(pregunta|preguntar|preguntale|pregunta al usuario|preguntale al usuario) por {destino:destino}",
        ],
        codigo=_pedir("pedir"),
        clase="sentencia",
        descripcion="Pide un dato al usuario (si escribe un número, se guarda como número)",
        ejemplos=[
            ("pide edad", "edad = _es.pedir('Edad: ')"),
            ("pregunta el nombre", "nombre = _es.pedir('Nombre: ')"),
            ("pide nombre y edad", "nombre = _es.pedir('Nombre: ')\nedad = _es.pedir('Edad: ')"),
            ("pregunta por el nombre", "nombre = _es.pedir('Nombre: ')"),
            ("lee la edad del teclado", "edad = _es.pedir('Edad: ')"),
        ],
    ),
    Entrada(
        python="input('mensaje')",
        formas=[
            "lo que (escriba|escribe|diga|dice|responda|conteste|teclee|introduzca|ponga) [el usuario|la persona] [(a|tras|despues de) {mensaje:valor}]",
            "(la respuesta a|respuesta a) {mensaje:valor}",
            "lo que <sentencias_el_usuario> (escriba|escribe|diga|dice|responda|conteste|teclee|introduzca|ponga)",
            "(un|el|una|la) (texto|dato|valor|palabra|frase) <sentencias_que_escriba> [<sentencias_el_usuario>]",
        ],
        codigo=_pedir_expresion,
        texto_en=("mensaje",),
        descripcion="Lo que el usuario escriba (para guardarlo en una variable)",
        ejemplos=[("nombre vale lo que escriba el usuario", "nombre = _es.pedir('')")],
    ),
    Entrada(
        python="_es.pedir_numero('Número: ')",
        formas=[
            "<sentencias_pedir_valor> un numero [decimal|real|cualquiera|con decimales] [<sentencias_por_teclado>] [<sentencias_diciendo> {mensaje:valor}]",
            "(lee|leer) un numero [decimal|real|cualquiera|con decimales] [<sentencias_por_teclado>]",
            "(un|el) numero [decimal|real] <sentencias_que_escriba> [<sentencias_el_usuario>]",
            "(un|el) numero (escrito|tecleado|introducido|dado|elegido|indicado|dicho) por <sentencias_el_usuario>",
            "(un|el) numero (leido|pedido|escrito|tecleado) <sentencias_por_teclado>",
            "(un|el) numero pedido (al usuario|a la persona|al jugador)",
        ],
        codigo=_pedir_numero_expresion,
        texto_en=("mensaje",),
        descripcion="Un número que escribe el usuario, dentro de otra orden (vuelve a preguntar si no es un número)",
        ejemplos=[
            ("n vale pide un número", "n = _es.pedir_numero('Número: ')"),
            ("n vale un número que escriba el usuario", "n = _es.pedir_numero('Número: ')"),
            ('edad vale pide un número diciendo "¿Cuántos años tienes?"', "edad = _es.pedir_numero('¿Cuántos años tienes? ')"),
        ],
    ),
    Entrada(
        python="int(input('Número: '))",
        formas=[
            "<sentencias_pedir_valor> un numero entero [<sentencias_por_teclado>] [<sentencias_diciendo> {mensaje:valor}]",
            "(lee|leer) un numero entero [<sentencias_por_teclado>]",
            "(un|el) numero entero <sentencias_que_escriba> [<sentencias_el_usuario>]",
        ],
        codigo=_pedir_entero_expresion,
        texto_en=("mensaje",),
        descripcion="Un número sin decimales que escribe el usuario, dentro de otra orden",
        ejemplos=[("n vale pide un número entero", "n = _es.sentencias_pedir_entero('Número: ')")],
    ),
    Entrada(
        python="input('Dato: ')",
        formas=["<sentencias_pedir_valor> [su|tu|el|la|los|las] {dato:nombre}"],
        codigo=_pedir_dato,
        descripcion="Lo que escribe el usuario, dentro de otra orden: «edad vale pide la edad»",
        ejemplos=[("edad vale pide la edad", "edad = _es.pedir('Edad: ')")],
    ),
    Entrada(
        python="input('¿Pregunta? ')",
        # «regla...»: el texto llega hasta donde haga falta (primero lo más largo).
        formas=["<sentencias_pedir_valor> {regla_pregunta:texto}"],
        codigo=_preguntar_expresion,
        descripcion="Lo que contesta el usuario a una pregunta, dentro de otra orden",
        ejemplos=[
            ("nombre vale pregunta cómo te llamas", "nombre = _es.pedir('¿Cómo te llamas? ')"),
            ('nombre vale pregunta "¿Cómo te llamas?"', "nombre = _es.pedir('¿Cómo te llamas? ')"),
        ],
    ),
    Entrada(
        python="respuesta = input('¿Pregunta? ')",
        formas=[
            "(pregunta|preguntale|pregunta al usuario|preguntale al usuario) {mensaje:texto}",
            "(pide|pidele|solicita|pide al usuario|pidele al usuario) {mensaje:texto}",
        ],
        codigo=_preguntar,
        clase="sentencia",
        descripcion="Hace una pregunta al usuario; lo que conteste se guarda en «respuesta»",
        ejemplos=[
            ("pregunta cómo te llamas", "respuesta = _es.pedir('¿Cómo te llamas? ')"),
            ('pregunta "¿Cómo te llamas?"', "respuesta = _es.pedir('¿Cómo te llamas? ')"),
        ],
    ),
    Entrada(
        python="input()",
        formas=[
            "(espera|esperar|aguarda|aguardar) a que [el usuario|la persona|alguien] <sentencias_pulsar> <sentencias_tecla>",
            "(espera|esperar|aguarda|pausa|pausar|para|haz una pausa) hasta que [el usuario|la persona|alguien] <sentencias_pulsar> <sentencias_tecla>",
            "(espera|esperar|aguarda) (una tecla|a una tecla|a enter|al enter|el enter|un enter|a intro|al intro)",
            "(pulsa|pulse|presiona) <sentencias_tecla> para (seguir|continuar)",
            "(pausa|pausar|haz una pausa|una pausa)",
        ],
        codigo=_PULSA_ENTER,
        clase="sentencia",
        descripcion="Espera a que se pulse Enter para seguir",
        ejemplos=[
            ("espera a que pulse enter", _PULSA_ENTER),
            ("pausa hasta que pulse una tecla", _PULSA_ENTER),
            ("haz una pausa", _PULSA_ENTER),
        ],
    ),
    # --- Decidir ---------------------------------------------------------
    Entrada(
        python="if",
        formas=[
            "si {cond:cond}",
            "cuando {cond:cond}",
            "en caso de que {cond:cond}",
            "solo si {cond:cond}",
            "si es que {cond:cond}",
            "siempre que {cond:cond}",
            "suponiendo que {cond:cond}",
            "si se cumple que {cond:cond}",
            "if {cond:cond}",
        ],
        codigo="if {cond}:",
        clase="bloque",
        bloque="si",
        descripcion="Hace algo solo si se cumple una condición",
        ejemplos=[
            ("si edad mayor que 18", "if edad > 18:\n    pass"),
            ("si x es 5 entonces muestra hola", "if x == 5:\n    print('hola')"),
            ("siempre que x sea positivo muestra x", "if x > 0:\n    print(x)"),
        ],
    ),
    Entrada(
        python="if __name__ == '__main__'",
        formas=[
            "si (es|este es|estamos en|esta en|se ejecuta como|se arranca como) [el] programa principal",
            "si se (ejecuta|arranca|lanza|abre) (directamente|este archivo|el archivo)",
        ],
        codigo="if __name__ == '__main__':",
        clase="bloque",
        bloque="si",
        descripcion="Lo de dentro solo se hace si se ejecuta este archivo directamente (no si otro lo usa)",
        ejemplos=[("si es el programa principal muestra hola", "if __name__ == '__main__':\n    print('hola')")],
    ),
    Entrada(
        python="elif",
        formas=[
            "(o si|sino si|si no si|o bien si|y si|pero si|en cambio si|elif) {cond:cond}",
            # «si no, si...», «de lo contrario, si...»: otra condición, no un «si» dentro del «si no».
            "<sino> [,] si {cond:cond}",
        ],
        codigo="elif {cond}:",
        clase="continuacion",
        bloque="osi",
        continua=("si", "osi"),
        descripcion="Otra condición, si la anterior no se cumplió",
        ejemplos=[
            (
                "si x es 1 muestra poco si no, si x es 2 muestra justo si no muestra mucho",
                "if x == 1:\n    print('poco')\nelif x == 2:\n    print('justo')\nelse:\n    print('mucho')",
            ),
        ],
    ),
    Entrada(
        python="else",
        formas=["<sino>"],
        codigo="else:",
        clase="continuacion",
        bloque="sino",
        continua=("si", "osi"),
        descripcion="Lo que se hace si no se cumple la condición",
        ejemplos=[],
    ),
    # --- Condiciones dichas con «sea», «llegue a», «supere»... -----------
    Entrada(
        python="> (con «sea»)",
        formas=[
            "{a} <sentencias_sea> <sentencias_mayor> (que|a) {b}",
            "{a} <sentencias_sea> por encima (de|del) {b}",
            "{a} <sentencias_superar> [a] {b}",
            "{a} (pase de|pasen de) {b}",
        ],
        codigo=_comparacion(">"),
        precedencia=COMPARACION,
        tipo="bool",
        contexto="condicion",
        descripcion="En una condición: es mayor que otro valor («hasta que x sea mayor que 10», «si x supera 5»)",
        ejemplos=[
            ("repite hasta que x sea mayor que 10", "while not x > 10:\n    pass"),
            ("mientras puntos estén por encima de 5", "while puntos > 5:\n    pass"),
            ("si precio supera 100 muestra caro", "if precio > 100:\n    print('caro')"),
        ],
    ),
    Entrada(
        python="< (con «sea»)",
        formas=[
            "{a} <sentencias_sea> <sentencias_menor> (que|a) {b}",
            "{a} <sentencias_sea> por debajo (de|del) {b}",
            "{a} (baje de|bajen de|baja de|bajan de) {b}",
            "{a} no (llegue a|lleguen a) {b}",
        ],
        codigo=_comparacion("<"),
        precedencia=COMPARACION,
        tipo="bool",
        contexto="condicion",
        descripcion="En una condición: es menor que otro valor («mientras x sea menor que 10»)",
        ejemplos=[
            ("mientras x sea menor que 10 suma 1 a x", "while x < 10:\n    x += 1"),
            ("si nota está por debajo de 5 muestra suspenso", "if nota < 5:\n    print('suspenso')"),
            ("repite hasta que vidas baje de 1", "while not vidas < 1:\n    pass"),
        ],
    ),
    Entrada(
        python=">= (con «sea»)",
        formas=[
            "{a} <sentencias_sea> <sentencias_mayor> o (igual|iguales) (que|a) {b}",
            "{a} <sentencias_llegar> {b}",
            "{a} no <sentencias_sea> <sentencias_menor> (que|a) {b}",
            "{a} no <sentencias_sea> por debajo (de|del) {b}",
        ],
        codigo=_comparacion(">="),
        precedencia=COMPARACION,
        tipo="bool",
        contexto="condicion",
        descripcion="En una condición: llega a un valor o lo pasa («hasta que x llegue a 10»)",
        ejemplos=[
            ("repite hasta que x llegue a 10", "while not x >= 10:\n    pass"),
            ("hasta que puntos sean mayores o iguales que 100", "while not puntos >= 100:\n    pass"),
            ("hasta que contador alcance 5", "while not contador >= 5:\n    pass"),
        ],
    ),
    Entrada(
        python="<= (con «sea»)",
        formas=[
            "{a} <sentencias_sea> <sentencias_menor> o (igual|iguales) (que|a) {b}",
            "{a} no <sentencias_superar> [a] {b}",
            "{a} no (pase de|pasen de|pasa de|pasan de) {b}",
            "{a} no <sentencias_sea> <sentencias_mayor> (que|a) {b}",
            "{a} no <sentencias_sea> por encima (de|del) {b}",
        ],
        codigo=_comparacion("<="),
        precedencia=COMPARACION,
        tipo="bool",
        contexto="condicion",
        descripcion="En una condición: no pasa de un valor («mientras x no supere 10»)",
        ejemplos=[
            ("mientras x no supere 10 suma 1 a x", "while x <= 10:\n    x += 1"),
            ("si edad no pasa de 12 muestra niño", "if edad <= 12:\n    print('niño')"),
        ],
    ),
    Entrada(
        python="x (con «está»)",
        formas=["(esta|este|estan|esten) {x:expr}"],
        codigo=_esta_si_o_no,
        precedencia=COMPARACION,
        tipo="bool",
        contexto="condicion",
        descripcion="En una condición, «está» delante de algo que vale verdadero o falso: «mientras no esté terminado»",
        ejemplos=[("mientras no esté terminado muestra hola", "while not terminado:\n    print('hola')")],
    ),
    Entrada(
        python="== (con «sea igual»)",
        formas=[
            "{a} <sentencias_sea> (igual|iguales) (a|que) {b}",
            "{a} (coincida|coincidan) con {b}",
            "{a} y {b} <sentencias_sea> (iguales|identicos|identicas|lo mismo)",
            "{a} y {b} (coinciden|coincidan)",
        ],
        codigo=_comparacion("=="),
        precedencia=COMPARACION,
        tipo="bool",
        contexto="condicion",
        descripcion="En una condición: es igual a otro valor («hasta que x sea igual a 10»)",
        ejemplos=[
            ("repite hasta que x sea igual a 10", "while not x == 10:\n    pass"),
            ("si a y b son iguales muestra iguales", "if a == b:\n    print('iguales')"),
        ],
    ),
    Entrada(
        python="!= (con «sea distinto»)",
        formas=[
            "{a} <sentencias_sea> <sentencias_distinto> (de|a|que) {b}",
            "{a} no <sentencias_sea> (igual|iguales) (a|que) {b}",
            "{a} no (coincida|coincidan) con {b}",
            "{a} y {b} <sentencias_sea> <sentencias_distinto>",
            "{a} y {b} no <sentencias_sea> (iguales|identicos|identicas|lo mismo)",
            "{a} y {b} no (coinciden|coincidan)",
        ],
        codigo=_comparacion("!="),
        precedencia=COMPARACION,
        tipo="bool",
        contexto="condicion",
        descripcion="En una condición: es distinto de otro valor («mientras respuesta sea distinta de fin»)",
        ejemplos=[
            ("mientras respuesta sea distinta de fin", "while respuesta != 'fin':\n    pass"),
            ("si x es distinto de 10 muestra x", "if x != 10:\n    print(x)"),
            ("si a y b son diferentes muestra distintos", "if a != b:\n    print('distintos')"),
        ],
    ),
    # --- Repetir ---------------------------------------------------------
    Entrada(
        python="while x > 0 (con «queden»)",
        formas=[
            "mientras <sentencias_quedar> {x:expr}",
            "[repite|repetir|haz|hazlo|sigue] hasta que no <sentencias_quedar> {x:expr}",
        ],
        codigo=_mientras_queden,
        clase="bloque",
        bloque="mientras",
        descripcion="Repite mientras quede algo: vidas, intentos o cosas en una lista",
        ejemplos=[
            ("mientras queden vidas", "while vidas > 0:\n    pass"),
            ("repite hasta que no queden vidas", "while vidas > 0:\n    pass"),
            ("mientras queden frutas quita la última de frutas", "while frutas:\n    frutas.pop()"),
        ],
    ),
    Entrada(
        python="while x:",
        formas=[
            "mientras (haya|queden|quede|existan|tenga|siga habiendo) <sentencias_elementos> en {x:expr}",
            "mientras {x:expr} (tenga|tengan) <sentencias_elementos>",
            "mientras {x:expr} no (este|esten|sea|sean|quede|se quede) <sentencias_vacio>",
            "mientras {x:expr} no se (vacie|acabe|termine|agote)",
            "[repite|repetir|haz|hazlo|sigue] hasta que no <sentencias_quedar> (nada|<sentencias_elementos>) en {x:expr}",
            "[repite|repetir|haz|hazlo|sigue] hasta que {x:expr} (este|esten|quede|se quede|sea|sean) <sentencias_vacio>",
            "[repite|repetir|haz|hazlo|sigue] hasta que se (vacie|acabe|agote|termine) {x:expr}",
            "[repite|repetir|haz|sigue] hasta vaciar {x:expr}",
        ],
        codigo=_mientras_tenga,
        clase="bloque",
        bloque="mientras",
        descripcion="Repite mientras a una lista (o un texto) le quede algo",
        ejemplos=[
            ("mientras haya elementos en lista", "while lista:\n    pass"),
            ("mientras lista no esté vacía", "while lista:\n    pass"),
            ("hasta que lista esté vacía quita el último de lista", "while lista:\n    lista.pop()"),
        ],
    ),
    Entrada(
        python="while not",
        formas=[
            "(repite|repetir|haz|hazlo|sigue) [esto|lo siguiente] hasta que {cond:cond}",
            "hasta que {cond:cond}",
        ],
        codigo="while not {cond}:",
        clase="bloque",
        bloque="mientras",
        descripcion="Repite hasta que se cumpla una condición",
        ejemplos=[
            ("repite hasta que x mayor que 10", "while not x > 10:\n    pass"),
            ("repite hasta que x sea 10", "while not x == 10:\n    pass"),
        ],
    ),
    Entrada(
        python="while True",
        formas=[
            "(repite|repetir|haz) (siempre|para siempre|sin parar|sin fin|todo el rato|indefinidamente|eternamente|en bucle|sin descanso|una y otra vez)",
            "(siempre|para siempre|bucle infinito|todo el rato|en bucle|un bucle infinito|en un bucle infinito|bucle sin fin|una y otra vez)",
            "[haz|crea] [un|el] bucle",
            "(repite|repetir|repetir esto|repite esto)",
        ],
        codigo=_siempre,
        clase="bloque",
        bloque="mientras",
        descripcion="Repite para siempre (hasta un «para» o «rompe»)",
        nota=(
            "Lo que se repite puede ir entre paréntesis, y lo de después del paréntesis ya va fuera: "
            "«bucle (suma 1 a x, para si x vale 10), muestra x». También «repite (...) hasta que ...»."
        ),
        ejemplos=[
            ("repite siempre", "while True:\n    pass"),
            (
                "x vale 0, bucle (suma 1 a x, para si x vale 3), muestra x",
                "x = 0\nwhile True:\n    x += 1\n    if x == 3:\n        break\nprint(x)",
            ),
            (
                "x vale 0, repite (suma 1 a x, muestra x) hasta que x valga 3",
                "x = 0\nwhile True:\n    x += 1\n    print(x)\n    if x == 3:\n        break",
            ),
            ("bucle (muestra hola) 3 veces", "for vuelta in range(1, 4):\n    print('hola')"),
        ],
    ),
    Entrada(
        python="while",
        formas=["[repite|haz] mientras [que] {cond:cond}", "while {cond:cond}"],
        codigo="while {cond}:",
        clase="bloque",
        bloque="mientras",
        descripcion="Repite mientras se cumpla una condición",
        ejemplos=[("mientras x menor que 10", "while x < 10:\n    pass")],
    ),
    Entrada(
        python="for _ in range(n)",
        formas=[
            "(repite|repetir|haz|hazlo) [esto|lo siguiente] {n:expr} (veces|vez) [(contando con|con|usando) {var:nombres}]",
            "{n:expr} veces",
        ],
        codigo=_repetir,
        clase="bloque",
        bloque="para",
        descripcion=(
            "Repite algo un número de veces (la variable «vuelta» cuenta: 1, 2, 3...). "
            "También detrás de una orden: «suma 1 a contador 5 veces», «saluda 3 veces»"
        ),
        ejemplos=[
            ("repite 3 veces", "for vuelta in range(1, 4):\n    pass"),
            ("repite 3 veces muestra hola", "for vuelta in range(1, 4):\n    print('hola')"),
            ("suma 1 a contador 5 veces", "for vuelta in range(1, 6):\n    contador += 1"),
            ("añade 0 a lista 3 veces", "for vuelta in range(1, 4):\n    lista.append(0)"),
        ],
    ),
    Entrada(
        python="for n in range(a, 0, -1)",
        formas=[
            "<sentencias_cuenta_atras> (desde|de) {a:expr} [(hasta|a) {b:expr}] [(con|usando|contando con) {var:nombres}]",
            "<sentencias_cuenta_atras> (desde|de) {a:expr} [(hasta|a) {b:expr}] de {p:expr} en {p2:expr} [(con|usando|contando con) {var:nombres}]",
            "<sentencias_cuenta_atras> (desde|de) {a:expr} [(hasta|a) {b:expr}] (con paso|saltando de|en pasos de|con saltos de) {p:expr} [(con|usando|contando con) {var:nombres}]",
        ],
        codigo=_contar(True),
        clase="bloque",
        bloque="para",
        descripcion="Cuenta hacia atrás desde un número (hasta 1 si no se dice otra cosa)",
        ejemplos=[
            ("cuenta atrás desde 10", "for n in range(10, 0, -1):\n    pass"),
            ("cuenta hacia atrás de 5 a 0 muestra n", "for n in range(5, -1, -1):\n    print(n)"),
        ],
    ),
    Entrada(
        python="for n in range(a, b + 1)",
        formas=[
            "<sentencias_contar> (de|desde) {a:expr} (a|hasta) {b:expr} [(con|usando|contando con) {var:nombres}]",
            "<sentencias_contar> (de|desde) {a:expr} (a|hasta) {b:expr} de {p:expr} en {p2:expr} [(con|usando|contando con) {var:nombres}]",
            "<sentencias_contar> (de|desde) {a:expr} (a|hasta) {b:expr} (con paso|saltando de|en pasos de|con saltos de) {p:expr} [(con|usando|contando con) {var:nombres}]",
            "<sentencias_contar> hasta {b:expr} [(con|usando|contando con) {var:nombres}]",
            "(repite|repetir) (de|desde) {a:expr} (a|hasta) {b:expr} [(con|usando|contando con) {var:nombres}]",
            "(repite|repetir) (de|desde) {a:expr} (a|hasta) {b:expr} de {p:expr} en {p2:expr} [(con|usando|contando con) {var:nombres}]",
        ],
        codigo=_contar(False),
        clase="bloque",
        bloque="para",
        descripcion="Cuenta de un número a otro, los dos incluidos (la variable «n» lleva la cuenta)",
        ejemplos=[
            ("cuenta de 1 a 5 y muestra n", "for n in range(1, 6):\n    print(n)"),
            ("cuenta hasta 3 con i", "for i in range(1, 4):\n    pass"),
            ("cuenta de 0 a 10 de 2 en 2", "for n in range(0, 11, 2):\n    pass"),
        ],
    ),
    Entrada(
        python="for x, y in zip(a, b)",
        formas=[
            "(para|por) cada {var:nombres} (en|de|dentro de) {its:lista} [[,] <sentencias_a_la_vez>]",
        ],
        codigo=_para_cada_en_varias,
        clase="bloque",
        bloque="para",
        descripcion="Recorre dos listas a la vez, emparejando sus elementos",
        nota="Con una sola variable recorre los valores dichos: «para cada n en 1, 2 y 3».",
        ejemplos=[
            ("para cada fruta y precio en frutas y numeros", "for fruta, precio in zip(frutas, numeros):\n    pass"),
            ("para cada n en 1, 2 y 3 muestra n", "for n in [1, 2, 3]:\n    print(n)"),
        ],
    ),
    Entrada(
        python="for x, y in zip(a, b)",
        formas=[
            "(para|por) cada {var:nombre} (en|de|dentro de) {it:expr} [,] (y|con) [cada|su|sus] {var2:nombre} (en|de|dentro de) {it2:expr} [[,] <sentencias_a_la_vez>]",
        ],
        codigo=_para_cada_emparejado,
        clase="bloque",
        bloque="para",
        descripcion="Recorre dos listas a la vez, diciendo cada variable con su lista",
        ejemplos=[
            ("para cada fruta en frutas y precio en numeros", "for fruta, precio in zip(frutas, numeros):\n    pass"),
            ("para cada fruta de frutas y cada precio de numeros", "for fruta, precio in zip(frutas, numeros):\n    pass"),
        ],
    ),
    Entrada(
        python="for i, x in enumerate(lista, 1)",
        formas=[
            "(para|por) cada {var:nombre} (en|de|dentro de) {iterable:expr} [,] (con|y) (su|sus) {pos:nombre}",
            "(para|por) cada {var:nombre} (y|con) (su|sus) {pos:nombre} (en|de|dentro de) {iterable:expr}",
            "(para|por) cada {var:nombre} (en|de|dentro de) {iterable:expr} (numerando|numerandolos|numerandolas|numerados|numeradas|numerado|numerada|con numeros)",
        ],
        codigo=_para_cada_numerado,
        clase="bloque",
        bloque="para",
        descripcion="Recorre una lista sabiendo en qué posición va cada elemento (la primera es la 1)",
        nota="También: «para cada posición y fruta en frutas» o «para cada número y fruta en frutas».",
        ejemplos=[
            ("para cada fruta de frutas con su número", "for numero, fruta in enumerate(frutas, 1):\n    pass"),
            ("para cada posición y fruta en frutas", "for posicion, fruta in enumerate(frutas, 1):\n    pass"),
            ("para cada fruta y su posición en frutas", "for posicion, fruta in enumerate(frutas, 1):\n    pass"),
            ("para cada número y fruta en frutas", "for numero, fruta in enumerate(frutas, 1):\n    pass"),
            ("para cada palabra en palabras numerándolas", "for numero, palabra in enumerate(palabras, 1):\n    pass"),
        ],
    ),
    Entrada(
        python="for x in reversed(lista)",
        formas=[
            "(para|por) cada {var:nombres} (en|de|dentro de) {iterable:expr} <sentencias_al_reves>",
        ],
        codigo=_para_cada_al_reves,
        clase="bloque",
        bloque="para",
        descripcion="Recorre una lista (o un rango) del último al primero",
        ejemplos=[("para cada n en lista al revés", "for n in reversed(lista):\n    pass")],
    ),
    Entrada(
        python="for i in range(a, b + 1, paso)",
        formas=[
            "(para|por) [cada] {var:nombre} (desde|=|<-|igual a|valiendo|empezando en) {a:expr} (hasta|a) {b:expr} [(con paso|de paso|saltando de|con saltos de|en pasos de) {p:expr}]",
            "(para|por) [cada] {var:nombre} (de|desde) {a:expr} (hasta|a) {b:expr} (con paso|de paso|saltando de|con saltos de|en pasos de) {p:expr}",
            "(para|por) [cada] {var:nombre} entre {a:expr} y {b:expr} [(con paso|de paso|saltando de|con saltos de|en pasos de) {p:expr}]",
            "(para|por) [cada] {var:nombre} (de|desde|entre) {a:expr} (hasta|a|y) {b:expr} de {p:expr} en {p2:expr}",
        ],
        codigo=_para_desde_hasta,
        clase="bloque",
        bloque="para",
        descripcion="Cuenta con una variable desde un número hasta otro (los dos incluidos)",
        ejemplos=[
            ("para i desde 1 hasta 10", "for i in range(1, 11):\n    pass"),
            ("para i = 0 hasta 10 con paso 5", "for i in range(0, 11, 5):\n    pass"),
            ("para i entre 1 y 5 muestra i", "for i in range(1, 6):\n    print(i)"),
        ],
    ),
    Entrada(
        python="for x in lista",
        formas=[
            "(para|por) [cada|todo|toda|todos los|todas las] {var:nombres} (en|de|dentro de|que hay en|que esta en|del) {iterable:expr}",
            "(para|por) cada {var:nombres} {iterable:expr}",
            "for {var:nombres} in {iterable:expr}",
        ],
        codigo=_para_cada,
        clase="bloque",
        bloque="para",
        descripcion="Repite algo para cada elemento de una lista, texto o rango",
        nota="Con un diccionario y dos variables recorre sus pares: «para cada clave y valor en persona».",
        ejemplos=[
            ("para cada n en lista", "for n in lista:\n    pass"),
            ("para cada n de 1 a 10 muestra n", "for n in range(1, 11):\n    print(n)"),
            ("para cada letra en nombre", "for letra in nombre:\n    pass"),
            ("para cada clave y valor en persona", "for clave, valor in persona.items():\n    pass"),
            ("para cada valor en persona", "for valor in persona.values():\n    pass"),
        ],
    ),
    Entrada(
        python="for x in reversed(lista)",
        formas=[
            "(recorre|recorrer|repasa|revisa) {iterable:expr} <sentencias_al_reves> [(con|usando|llamando a cada uno|llamando a cada elemento) {var:nombres}]",
        ],
        codigo=_recorrer_al_reves,
        clase="bloque",
        bloque="para",
        descripcion="Recorre una lista empezando por el final",
        ejemplos=[("recorre frutas al revés", "for fruta in reversed(frutas):\n    pass")],
    ),
    Entrada(
        python="for i, x in enumerate(lista, 1)",
        formas=[
            "(recorre|recorrer|repasa|revisa) {iterable:expr} (con|y) (su|sus) {pos:nombre}",
            "(recorre|recorrer|repasa|revisa) {iterable:expr} (numerando|numerados|numeradas|numerado|numerada|con numeros)",
        ],
        codigo=_recorrer_numerado,
        clase="bloque",
        bloque="para",
        descripcion="Recorre una lista contando las posiciones (1, 2, 3...)",
        ejemplos=[("recorre frutas con su posición", "for posicion, fruta in enumerate(frutas, 1):\n    pass")],
    ),
    Entrada(
        python="for x, y in zip(a, b)",
        formas=[
            "(recorre|recorrer|repasa|revisa) {its:lista} <sentencias_a_la_vez> [(con|usando|llamando a cada uno) {var:nombres}]",
        ],
        codigo=_recorrer_a_la_vez,
        clase="bloque",
        bloque="para",
        descripcion="Recorre varias listas a la vez (el primero con el primero, el segundo con el segundo...)",
        ejemplos=[("recorre frutas y numeros a la vez", "for fruta, numero in zip(frutas, numeros):\n    pass")],
    ),
    Entrada(
        python="for x in lista",
        formas=[
            "(recorre|recorrer|repasa|revisa) {iterable:expr} [(con|usando|llamando a cada uno|llamando a cada elemento) {var:nombres}]",
            "(itera|iterar|ve recorriendo|ir recorriendo) (sobre|por|en) {iterable:expr} [(con|usando|llamando a cada uno|llamando a cada elemento) {var:nombres}]",
        ],
        codigo=_recorrer,
        clase="bloque",
        bloque="para",
        descripcion="Recorre una lista (cada elemento se llama como la lista en singular)",
        ejemplos=[("recorre numeros", "for numero in numeros:\n    pass")],
    ),
    Entrada(
        python="else (después de un bucle)",
        formas=[
            "si [bucle|repeticion|recorrido] (termina|acaba|ha terminado|ha acabado|termino|acabo|llega al final|llego al final) sin (romperse|romper|parar|pararse|cortarse|cortar|interrumpirse|salir antes)",
            "si (nunca|en ningun momento) se (rompe|rompio|ha roto|para|paro|ha parado|corta|corto|ha cortado|interrumpe) [bucle]",
            "si se (recorre|recorrio|ha recorrido) (entero|entera|todo|toda|completo|completa)",
        ],
        codigo="else:",
        clase="continuacion",
        bloque="sino",
        continua=("para", "mientras"),
        descripcion="Lo que se hace si el bucle llega al final sin cortarse con «para» o «rompe»",
        ejemplos=[
            (
                "para cada n en lista: si n es 5: rompe. si el bucle termina sin romperse: muestra no está",
                "for n in lista:\n    if n == 5:\n        break\nelse:\n    print('no está')",
            ),
        ],
    ),
    Entrada(
        python="if ...: break",
        formas=[
            "<romper> (si|cuando|en cuanto|una vez que|nada mas) {cond:cond}",
            "<sentencias_romper> (si|cuando|en cuanto) {cond:cond}",
            # «parar x vale 10»: la condición justo detrás
            "(parar|para|termina|terminar|acaba|acabar|detente|sal del bucle) {cond:cond}",
        ],
        codigo=_si_detras(_cuerpo_romper),
        clase="sentencia",
        descripcion="Sale del bucle si se cumple una condición (y sigue con lo que va después del bucle)",
        ejemplos=[
            ("rompe si x es 5", "if x == 5:\n    break"),
            ("para cuando x valga 5", "if x == 5:\n    break"),
            ("parar x mayor que 10", "if x > 10:\n    break"),
        ],
    ),
    Entrada(
        python="if ...: continue",
        formas=["<continuar> si {cond:cond}", "<sentencias_continuar> si {cond:cond}"],
        codigo=_si_detras(_cuerpo_continuar),
        clase="sentencia",
        descripcion="Pasa a la siguiente vuelta si se cumple una condición",
        ejemplos=[("salta a la siguiente si n es par", "if n % 2 == 0:\n    continue")],
    ),
    Entrada(
        python="break",
        formas=["<romper>", "<sentencias_romper>"],
        codigo="break",
        clase="sentencia",
        descripcion="Sale del bucle",
        ejemplos=[("rompe el bucle", "break")],
    ),
    Entrada(
        python="continue",
        formas=["<continuar>", "<sentencias_continuar>"],
        codigo="continue",
        clase="sentencia",
        descripcion="Pasa a la siguiente vuelta del bucle",
        ejemplos=[("salta a la siguiente", "continue")],
    ),
    Entrada(
        python="pass",
        formas=["(nada|no hagas nada|no hacer nada|pasa|sin hacer nada|pass)"],
        codigo="pass",
        clase="sentencia",
        descripcion="No hace nada (para dejar un bloque vacío)",
        ejemplos=[("no hagas nada", "pass")],
    ),
    # --- Funciones -------------------------------------------------------
    Entrada(
        python="def",
        formas=[
            "<funcion> [llamada|llamado|que se llama|de nombre] {nombre:funcion} [(con|que recibe|recibe|de|a|al|usando|que usa|con los datos|con el dato|con parametros|con los parametros|a partir de|segun) {params:parametros}]",
            "<funcion> [llamada|llamado|que se llama|de nombre] {nombre:funcion} (sin parametros|sin datos|sin argumentos|sin nada|que no recibe nada|que no recibe datos|sin recibir nada)",
            "(haz|escribe|programa|construye|define|crea) [una|la] [nueva] funcion [llamada|llamado|que se llama|de nombre] {nombre:funcion} [(con|que recibe|recibe|de|a|al|usando|que usa|con los datos|con el dato|con parametros|con los parametros|a partir de|segun) {params:parametros}]",
            # «función saludar que muestra hola»: lo que va tras «que» es lo que hace.
            "<funcion> [llamada|llamado|que se llama|de nombre] {nombre:funcion} [(con|que recibe|recibe|de|a|al|usando|con los datos|con el dato|con parametros|con los parametros|a partir de|segun) {params:parametros}] que",
            "(haz|escribe|programa|construye|define|crea) [una|la] [nueva] funcion [llamada|llamado|que se llama|de nombre] {nombre:funcion} [(con|que recibe|recibe|de|a|al|usando|con los datos|con el dato|con parametros|con los parametros|a partir de|segun) {params:parametros}] que",
        ],
        codigo=_funcion,
        clase="bloque",
        bloque="funcion",
        descripcion=(
            "Crea una función (una receta con nombre que se puede usar luego). "
            "El nombre puede tener varias palabras: «función mostrar el menú», «función saludar a alguien»"
        ),
        nota=(
            "Un dato con valor por defecto: «con nombre que por defecto es Ana». "
            "Cualquier cantidad de datos: «con varios números»."
        ),
        ejemplos=[
            ("función saludar", "def saludar():\n    pass"),
            ("función sumar con a y b", "def sumar(a, b):\n    pass"),
            ("función doble de x devuelve x por 2", "def doble(x):\n    return x * 2"),
            ("función saludar que muestra hola", "def saludar():\n    print('hola')"),
            ("función saludar con nombre que por defecto es Ana", "def saludar(nombre='Ana'):\n    pass"),
            ("función sumar con varios números", "def sumar(*numeros):\n    pass"),
            ("función mostrar el menú", "def mostrar_menu():\n    pass"),
            ("función calcular media con notas", "def calcular_media(notas):\n    pass"),
            ("función saludar a alguien", "def saludar(alguien):\n    pass"),
        ],
    ),
    Entrada(
        python="def f(*datos)",
        formas=[
            "<funcion> [llamada|llamado|que se llama|de nombre] {nombre:nombre} (con|que recibe|recibe|usando|de|a|para) (cualquier cantidad de|cualquier numero de|una cantidad cualquiera de|un numero cualquiera de|tantos|tantas) {varios:nombre} [como (quieras|quiera|haga falta|hagan falta|sea|sean|se quiera)]",
        ],
        codigo=_funcion_varios,
        clase="bloque",
        bloque="funcion",
        descripcion="Crea una función que recibe todos los datos que le den (los guarda juntos con ese nombre)",
        ejemplos=[
            ("función sumar con cualquier cantidad de números", "def sumar(*numeros):\n    pass"),
            ("función saludar a tantas personas como quieras", "def saludar(*personas):\n    pass"),
        ],
    ),
    Entrada(
        python="if ...: return x",
        formas=["<devolver> {valor:valor} si {cond:cond}", "(sal de la funcion|vuelve) si {cond:cond}"],
        codigo=_si_detras(_cuerpo_devolver),
        clase="sentencia",
        texto_en=("valor",),
        descripcion="Devuelve un resultado (y sale de la función) si se cumple una condición",
        ejemplos=[("función signo de n: devuelve 1 si n mayor que 0", "def signo(n):\n    if n > 0:\n        return 1")],
    ),
    Entrada(
        python="return a if c else b",
        formas=[
            "<devolver> {a:expr} si {cond:cond} [,] (si no|sino|y si no|o si no|en otro caso|de lo contrario|en caso contrario) [,] [<devolver>] {b:expr}",
        ],
        codigo=_devolver_uno_u_otro,
        clase="sentencia",
        descripcion="Devuelve una cosa u otra según una condición",
        ejemplos=[("devuelve x si x mayor que 0 si no devuelve 0", "return x if x > 0 else 0")],
    ),
    Entrada(
        python="return a, b",
        formas=["<devolver> {valores:lista}"],
        codigo=_devolver_varios,
        clase="sentencia",
        descripcion="Devuelve varios resultados a la vez",
        ejemplos=[("función extremos: devuelve a y b", "def extremos():\n    return a, b")],
    ),
    Entrada(
        python="return",
        formas=["<devolver> {valor:valor}"],
        codigo="return {valor}",
        clase="sentencia",
        texto_en=("valor",),
        descripcion="Devuelve el resultado de una función",
        ejemplos=[("devuelve x más 1", "return x + 1")],
    ),
    Entrada(
        python="return",
        formas=["<devolver>", "(sal de la funcion|termina la funcion|vuelve)"],
        codigo="return",
        clase="sentencia",
        descripcion="Sale de la función sin devolver nada",
        ejemplos=[("sal de la función", "return")],
    ),
    Entrada(
        python="yield from x",
        formas=[
            "<sentencias_producir> (todos los de|todos los elementos de|todas las de|cada elemento de|cada uno de|uno a uno los de|uno a uno los elementos de|uno por uno los de) {x:expr}",
        ],
        codigo="yield from {x}",
        clase="sentencia",
        descripcion="Dentro de una función que va dando valores: da uno a uno todos los de una lista",
        ejemplos=[("función todos: produce todos los de lista", "def todos():\n    yield from lista")],
    ),
    Entrada(
        python="yield x",
        formas=["<sentencias_producir> {valor:valor}"],
        codigo="yield {valor}",
        clase="sentencia",
        texto_en=("valor",),
        descripcion="Dentro de una función: da un valor y sigue luego por donde iba (la función va dando valores)",
        nota="Una función con «produce» se puede recorrer con «para cada». Fuera de una función no se puede usar.",
        ejemplos=[
            ("función pares: produce 2", "def pares():\n    yield 2"),
            ("función cuenta de n: entrega n", "def cuenta(n):\n    yield n"),
        ],
    ),
    Entrada(
        python="f(argumentos)",
        formas=[
            "(llama a|llama|ejecuta|usa la funcion|llamar a|invoca a|invoca) {f:expr} [(con|pasandole|pasando|usando) {args:lista}]",
        ],
        codigo=_llamar,
        descripcion=(
            "Usa una función. Las tuyas también son órdenes, con su nombre o con su verbo: "
            "«mostrar el menú», «muestra el menú», «saluda a Ana», «saluda a Ana y a Luis», «despídete»"
        ),
        ejemplos=[
            ("llama a saludar", "saludar()"),
            ("llama a saludar con Ana", "saludar('Ana')"),
            (
                "función saludar a alguien: muestra alguien\nsaluda a Ana",
                "def saludar(alguien):\n    print(alguien)\n_es.ver(saludar('Ana'))",
            ),
            (
                "función mostrar el menú: muestra hola\nmuestra el menú",
                "def mostrar_menu():\n    print('hola')\n_es.ver(mostrar_menu())",
            ),
            (
                "función despedirse: muestra adiós\ndespídete",
                "def despedirse():\n    print('adiós')\n_es.ver(despedirse())",
            ),
        ],
    ),
    # --- Módulos ---------------------------------------------------------
    Entrada(
        python="import ... as ...",
        formas=[
            "<importar> [<el_modulo>] {m:modulo} (como|con el nombre|con el nombre de|llamandolo|llamandola|y llamalo|y llamala) {alias:nombre}",
        ],
        codigo=_importar_como,
        clase="sentencia",
        descripcion="Carga un módulo y le pone otro nombre más corto",
        ejemplos=[("importa matemáticas como mates", "import math as mates")],
    ),
    Entrada(
        python="import",
        formas=["<importar> [<el_modulo>] {m:modulo} [y [<el_modulo>] {m2:modulo}]"],
        codigo=_importar,
        clase="sentencia",
        descripcion="Carga un módulo de Python (matemáticas, aleatorio, tiempo...)",
        ejemplos=[("importa matemáticas", "import math"), ("usa aleatorio", "import random")],
    ),
    Entrada(
        python="from programa import *",
        formas=["<importar> (el archivo|el programa|el fichero|archivo|programa|fichero) {m:modulo}"],
        codigo=_usar_archivo,
        clase="sentencia",
        descripcion="Usa otro programa escrito en español (un archivo .es): sus funciones, clases y variables quedan a mano. Así un programa grande se reparte en varios archivos",
        ejemplos=[
            ("usa el archivo utilidades.es", "from utilidades import *"),
            ("incluye el archivo mis funciones.es", "from mis_funciones import *"),
            ("necesito el programa herramientas/dibujos.es", "from herramientas.dibujos import *"),
        ],
        nota="El archivo tiene que estar en la misma carpeta que el programa (o en una carpeta de dentro). "
        "Con «usa utilidades» (sin el .es) también vale si en la carpeta hay un «utilidades.es».",
    ),
    Entrada(
        python="from ... import *",
        formas=[
            "<importar> (todo lo de|todo lo del|todo lo que hay en|todo lo que tiene|todas las funciones de|todas las funciones del|las funciones de|las funciones del|lo de|lo del|lo que hay en|lo que tiene) [<el_modulo>] {m:modulo}",
        ],
        codigo=_importar_todo,
        clase="sentencia",
        descripcion="Carga todo lo que hay en un módulo (o en otro programa en español)",
        ejemplos=[
            ("usa todo lo de matemáticas", "from math import *"),
            ("trae las funciones de utilidades.es", "from utilidades import *"),
        ],
    ),
    Entrada(
        python="from ... import",
        formas=[
            "(de|desde) [<el_modulo>] {m:modulo} <importar> {nombres:texto}",
            "<importar> {nombres:texto} (de|desde) [<el_modulo>] {m:modulo}",
        ],
        codigo=_importar_de,
        clase="sentencia",
        descripcion="Carga algunas cosas de un módulo (o de otro programa en español)",
        ejemplos=[
            ("de matemáticas importa sqrt y pi", "from math import sqrt, pi"),
            ("importa doble y triple de utilidades.es", "from utilidades import doble, triple"),
        ],
    ),
    # --- Errores ---------------------------------------------------------
    Entrada(
        python="try",
        formas=["<intentar> [hacer|esto|lo siguiente|que]"],
        codigo="try:",
        clase="bloque",
        bloque="intenta",
        descripcion="Intenta hacer algo que puede fallar",
        ejemplos=[
            (
                "intenta muestra 10 entre x si falla muestra no se puede",
                "try:\n    print(10 / x)\nexcept Exception:\n    print('no se puede')",
            ),
        ],
    ),
    Entrada(
        python="except",
        formas=[
            "si (falla|fallo|falla algo|algo falla|da error|sale mal|hay un problema|hay problema|hay un error|hay error|hay algun error|ocurre un error|pasa algo) [(por|de tipo|del tipo|con) {error:error}] [(como|guardando en|llamado|y lo llamamos) {nombre:nombre}]",
            "si hay [un|una|algun|alguna] {error:error} [(como|guardando en|llamado) {nombre:nombre}]",
            "(en caso de|excepto si hay|excepto|except|si ocurre) [un|una] {error:error} [(como|guardando en|llamado) {nombre:nombre}]",
            "(en caso de error|si no funciona|si no sale|si no se puede|si no ha funcionado|excepto|except)",
            "si (falla|fallo|da error|sale mal) (por otra cosa|por otro motivo|por cualquier otra cosa|por cualquier otro motivo|por otro error|por cualquier otro error) [(como|guardando en|llamado) {nombre:nombre}]",
            "si (hay|ocurre|sale|da) (otro error|cualquier otro error|otro fallo|otro problema) [(como|guardando en|llamado) {nombre:nombre}]",
            "(con|ante|para) cualquier otro (error|fallo|problema) [(como|guardando en|llamado) {nombre:nombre}]",
        ],
        codigo=_si_falla,
        clase="continuacion",
        bloque="sifalla",
        continua=("intenta", "sifalla"),
        descripcion="Lo que se hace si lo que se intentó falla",
        nota="Dentro, «muestra el error» enseña qué ha fallado.",
        ejemplos=[
            (
                "intenta muestra 10 entre x si falla muestra el error",
                "try:\n    print(10 / x)\nexcept Exception:\n    print(_es.sentencias_error())",
            ),
        ],
    ),
    Entrada(
        python="(el error que se atiende)",
        formas=[
            "(el|ese|este) (error|fallo)",
            "(el|ese) (mensaje|motivo|texto|aviso) (de|del) (error|fallo)",
            "lo que (ha fallado|fallo|ha salido mal|salio mal)",
            "(que|por que) (ha fallado|fallo|ha salido mal|salio mal)",
        ],
        codigo=_el_error,
        tipo="str",
        descripcion="Dentro de «si falla»: qué ha fallado, explicado en español",
        ejemplos=[
            (
                "intenta muestra 1 entre 0 si falla muestra qué ha fallado",
                "try:\n    print(1 / 0)\nexcept Exception:\n    print(_es.sentencias_error())",
            ),
        ],
    ),
    Entrada(
        python="else (de try)",
        formas=["si (no falla|todo va bien|todo sale bien|funciona|no hay error|no hay errores|no hay problemas)"],
        codigo="else:",
        clase="continuacion",
        bloque="sinofalla",
        continua=("sifalla",),
        descripcion="Lo que se hace si no hubo errores",
        ejemplos=[],
    ),
    Entrada(
        python="finally",
        formas=["(al final|finalmente|pase lo que pase|en cualquier caso|siempre al final|y al final|para terminar|finally)"],
        codigo="finally:",
        clase="continuacion",
        bloque="final",
        continua=("intenta", "sifalla", "sinofalla"),
        descripcion="Lo que se hace al final, falle o no",
        ejemplos=[],
    ),
    Entrada(
        python="raise (otra vez)",
        formas=[
            "<sentencias_relanzar> [ese|este|mismo] (error|fallo) [de nuevo|otra vez|hacia fuera|hacia arriba]",
            "<lanzar> [ese|este|mismo] (error|fallo) (de nuevo|otra vez|hacia fuera|hacia arriba)",
            "<lanzar> [ese|este|mismo] (error|fallo)",
            "(relanza|relanzar|relanzalo|propaga|propagalo|vuelve a lanzarlo|lanzalo de nuevo|lanzalo otra vez|dejalo pasar)",
        ],
        codigo=_relanzar,
        clase="sentencia",
        descripcion="Dentro de «si falla»: deja que el error siga hacia fuera (para que lo atienda otro)",
        ejemplos=[
            (
                "intenta muestra 1 entre 0 si falla vuelve a lanzar el error",
                "try:\n    print(1 / 0)\nexcept Exception:\n    raise",
            ),
        ],
    ),
    Entrada(
        python="if ...: raise",
        formas=[
            "<lanzar> [un|una|otro|otra] [nuevo|nueva] {error:error} [(con el mensaje|diciendo|que diga|con|que ponga|:) {mensaje:valor}] si {cond:cond}",
        ],
        codigo=_si_detras(_lanzar),
        clase="sentencia",
        texto_en=("mensaje",),
        descripcion="Provoca un error si se cumple una condición",
        ejemplos=[
            (
                "lanza un error de valor diciendo 'edad incorrecta' si edad menor que 0",
                "if edad < 0:\n    raise ValueError('edad incorrecta')",
            ),
        ],
    ),
    Entrada(
        python="raise",
        formas=[
            "<lanzar> [un|una|otro|otra] [nuevo|nueva] {error:error} [(con el mensaje|diciendo|que diga|con|que ponga|:) {mensaje:valor}]",
            "(da|da un|da una|muestra un) error [(diciendo|que diga|con el mensaje|:)] {mensaje:valor}",
        ],
        codigo=_lanzar,
        clase="sentencia",
        texto_en=("mensaje",),
        descripcion="Provoca un error a propósito",
        ejemplos=[
            ("lanza un error de valor diciendo 'edad incorrecta'", "raise ValueError('edad incorrecta')"),
            ("lanza un error", "raise Exception"),
        ],
    ),
    Entrada(
        python="assert",
        formas=[
            "(asegura|asegurate de|comprueba|verifica|asegurar|comprobar|exige|exigir) [que] {cond:cond} [(si no|o si no|sino|o) [di|muestra|avisa|con el mensaje|diciendo] {mensaje:valor}]",
        ],
        codigo=_asegurar,
        clase="sentencia",
        texto_en=("mensaje",),
        descripcion="Comprueba que algo se cumple (si no, para con un error)",
        ejemplos=[("comprueba que x mayor que 0", "assert x > 0")],
    ),
    # --- Otros -----------------------------------------------------------
    Entrada(
        python="time.sleep(segundos)",
        formas=[
            "<esperar> {n:expr} (segundos|segundo|seg|s)",
            "<esperar> (durante|de) {n:expr} (segundos|segundo|seg|s)",
            "haz una pausa de {n:expr} (segundos|segundo|seg|s)",
            "<esperar> {n:expr}",
        ],
        codigo=_esperar(1),
        clase="sentencia",
        importa=("time",),
        descripcion="Espera unos segundos",
        ejemplos=[("espera 2 segundos", "time.sleep(2)"), ("haz una pausa de 3 segundos", "time.sleep(3)")],
    ),
    Entrada(
        python="time.sleep(minutos * 60)",
        formas=["<esperar> {n:expr} (minutos|minuto|min)", "<esperar> (durante|de) {n:expr} (minutos|minuto|min)"],
        codigo=_esperar(60),
        clase="sentencia",
        importa=("time",),
        descripcion="Espera unos minutos",
        ejemplos=[("espera 2 minutos", "time.sleep(120)")],
    ),
    Entrada(
        python="time.sleep(1)",
        formas=["<esperar> un (segundo|momento|instante|poco|segundito)"],
        codigo="time.sleep(1)",
        clase="sentencia",
        importa=("time",),
        descripcion="Espera un segundo",
        ejemplos=[("espera un momento", "time.sleep(1)")],
    ),
    Entrada(
        python="time.sleep(0.5)",
        formas=["<esperar> medio segundo"],
        codigo="time.sleep(0.5)",
        clase="sentencia",
        importa=("time",),
        descripcion="Espera medio segundo",
        ejemplos=[("espera medio segundo", "time.sleep(0.5)")],
    ),
    Entrada(
        python="global",
        formas=["global {nombres:texto}", "usa la variable global {nombres:texto}", "(usa|usar) las variables globales {nombres:texto}"],
        codigo=_global,
        clase="sentencia",
        descripcion="Usa una variable de fuera de la función (normalmente no hace falta: se pone sola)",
        ejemplos=[("global puntos", "global puntos")],
    ),
    # --- Cerrar bloques --------------------------------------------------
    Entrada(
        python="(fin de bloque)",
        formas=[
            "(fin|termina|terminar|cierra|end) [de|del] [la|el] [bloque|si|condicion|bucle|para|mientras|repite|repeticion|funcion|clase|metodo|intento|intenta|todo|programa|recorrido|cada|recorre]",
            "(fin|termina) [de] [lo de] (si|repetir|repite|la funcion|la clase|el bucle)",
            "(finsi|finmientras|finpara|finfuncion|finsubproceso|finalgoritmo|finproceso|finrepetir|fin_si|fin_mientras|fin_para|fin_funcion|endif|endwhile|endfor)",
            "(ya esta|listo)",
        ],
        codigo="",
        clase="cierre",
        descripcion="Cierra el bloque abierto (si, mientras, para cada, función...)",
        ejemplos=[],
    ),
]
