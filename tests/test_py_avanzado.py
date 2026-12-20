"""Para ir más lejos: «según... caso...», decoradores, propiedades, tareas,
enumeraciones y patrones de texto. Todo dicho en español y ejecutado de verdad."""

import pytest

from transpilador.python_es import SesionPython

from util import codigo_de, consola_de_prueba, ejecutar


def codigo(frase, antes=()):
    """El Python de ``frase`` (sin las importaciones), después de ejecutar ``antes``."""
    sesion = SesionPython()
    for linea in antes:
        assert sesion.ejecutar(linea)
    lineas = sesion.traducir(frase).codigo.strip().splitlines()
    return "\n".join(x for x in lineas if not x.startswith("import "))


# ---------------------------------------------------------------------------
# según... caso...
# ---------------------------------------------------------------------------

SEMANA = """según día:
    caso lunes:
        muestra a trabajar
    caso sábado o domingo:
        muestra a descansar
    en otro caso:
        muestra ánimo
"""


@pytest.mark.parametrize(
    "dia, esperado",
    [("lunes", "a trabajar"), ("sábado", "a descansar"), ("domingo", "a descansar"), ("jueves", "ánimo")],
)
def test_segun_elige_el_caso(dia, esperado):
    assert ejecutar("día vale '%s'\n%s" % (dia, SEMANA)) == esperado + "\n"


@pytest.mark.parametrize(
    "cabecera",
    [
        "según x:",
        "según sea x:",
        "según el valor de x:",
        "según lo que valga x:",
        "dependiendo de x:",
        "en función de x:",
    ],
)
def test_segun_se_dice_de_muchas_formas(cabecera):
    programa = "x vale 2\n%s\n    caso 1:\n        muestra poco\n    caso 2:\n        muestra justo\n" % cabecera
    assert ejecutar(programa) == "justo\n"


@pytest.mark.parametrize(
    "caso",
    ["caso 2:", "en caso de 2:", "en el caso de 2:", "cuando sea 2:", "cuando valga 2:", "caso 1, 2, 3:", "caso 2 o 3:", "caso 1 u 2:"],
)
def test_caso_se_dice_de_muchas_formas(caso):
    assert ejecutar("x vale 2\nsegún x:\n    %s\n        muestra justo\n" % caso) == "justo\n"


@pytest.mark.parametrize(
    "otro",
    ["en otro caso:", "si no:", "por defecto:", "en cualquier otro caso:", "si no es ninguno:", "en el resto de casos:", "de lo contrario:"],
)
def test_el_caso_de_cuando_no_es_ninguno(otro):
    programa = "x vale 9\nsegún x:\n    caso 1:\n        muestra poco\n    %s\n        muestra otro\n" % otro
    assert ejecutar(programa) == "otro\n"


NOTAS = """según nota:
    caso menor que 5:
        muestra suspenso
    caso entre 5 y 6:
        muestra aprobado
    caso 7, 8:
        muestra notable
    caso mayor o igual que 9:
        muestra sobresaliente
"""


@pytest.mark.parametrize(
    "nota, esperado",
    [(3, "suspenso"), (5, "aprobado"), (6, "aprobado"), (8, "notable"), (10, "sobresaliente")],
)
def test_casos_con_comparaciones(nota, esperado):
    assert ejecutar("nota vale %d\n%s" % (nota, NOTAS)) == esperado + "\n"


def test_casos_con_varias_condiciones_y_con_texto():
    programa = "x vale 7\nsegún x:\n    caso mayor que 5 y menor que 10:\n        muestra dentro\n    si no:\n        muestra fuera\n"
    assert ejecutar(programa) == "dentro\n"
    programa = "día vale 'viernes'\nsegún día:\n    caso empieza por 'do':\n        muestra finde\n    caso contiene 'nes':\n        muestra laborable\n"
    assert ejecutar(programa) == "laborable\n"
    assert ejecutar("x vale 4\nsegún x:\n    caso es par:\n        muestra par\n    caso es impar:\n        muestra impar\n") == "par\n"


def test_las_vocales_sueltas_son_valores_y_no_conjunciones():
    programa = "letra vale 'o'\nsegún letra:\n    caso a, e, i, o, u:\n        muestra vocal\n    si no:\n        muestra consonante\n"
    assert ejecutar(programa) == "vocal\n"
    assert ejecutar(programa.replace("'o'", "'m'")) == "consonante\n"


def test_segun_en_una_sola_linea():
    assert ejecutar("x vale 2\nsegún x: caso 1: muestra poco; caso 2: muestra justo") == "justo\n"
    assert ejecutar("x vale 5\nsegún x: caso 1: muestra poco. si no: muestra mucho") == "mucho\n"


def test_un_segun_dentro_de_otro_no_se_lian():
    programa = (
        "nota vale 6\nx vale 7\n"
        "según nota:\n"
        "    caso 5:\n"
        "        según x:\n"
        "            caso 7:\n"
        "                muestra dentro\n"
        "    caso 6:\n"
        "        muestra seis justo\n"
        "    por defecto:\n"
        "        muestra fuera\n"
    )
    assert ejecutar(programa) == "seis justo\n"
    assert ejecutar(programa.replace("nota vale 6", "nota vale 5")) == "dentro\n"
    # Con otra orden en medio, el caso siguiente empieza de nuevo (y mira el valor de fuera).
    programa = (
        "x vale 2\nz vale 9\n"
        "según x:\n"
        "    caso 1:\n"
        "        muestra a\n"
        "    según z:\n"
        "        caso 9:\n"
        "            muestra medio\n"
        "    caso 2:\n"
        "        muestra b\n"
    )
    assert ejecutar(programa) == "medio\nb\n"


def test_segun_dentro_de_una_funcion_y_de_un_bucle():
    programa = (
        "función tamaño con n:\n"
        "    según n:\n"
        "        caso 1, 2, 3:\n"
        "            devuelve 'pequeño'\n"
        "        caso 4:\n"
        "            devuelve 'mediano'\n"
        "        en otro caso:\n"
        "            devuelve 'grande'\n"
        "para cada n en 2, 4, 40:\n"
        "    muestra tamaño de n\n"
    )
    assert ejecutar(programa) == "pequeño\nmediano\ngrande\n"


def test_caso_fuera_de_un_segun_se_explica():
    assert ejecutar("caso 3: muestra hola") == "«caso» tiene que ir dentro de un «según».\n"
    # Después de un «según», «caso» vuelve a no significar nada.
    salida = ejecutar("x vale 1\nsegún x:\n    caso 1:\n        muestra a\ncaso 2:\n    muestra b\n")
    assert "dentro de un «según»" in salida


def test_caso_y_segun_siguen_valiendo_como_nombres_de_variables():
    assert ejecutar("caso vale 2\nmuestra caso más 1") == "3\n"
    programa = "x vale 1\ncerrado vale falso\nsegún x:\n    caso 1:\n        cerrado vale verdadero\nmuestra cerrado\n"
    assert ejecutar(programa) == "verdadero\n"


# ---------------------------------------------------------------------------
# Decoradores
# ---------------------------------------------------------------------------

AVISAR = "función avisar con f:\n    función envuelta con x:\n        muestra antes\n        devuelve f(x)\n    devuelve envuelta\n"


@pytest.mark.parametrize(
    "decorador",
    ["decora con avisar", "decorada con avisar", "usa el decorador avisar", "con el decorador avisar", "decorador avisar", "@avisar"],
)
def test_decorar_una_funcion(decorador):
    programa = AVISAR + decorador + "\nfunción triple con n:\n    devuelve n por 3\nmuestra triple de 4\n"
    assert ejecutar(programa) == "antes\n12\n"


def test_un_decorador_con_datos_y_de_otro_modulo():
    programa = "decora con functools.lru_cache(maxsize=10)\nfunción cubo con n:\n    muestra calculo\n    devuelve n por n por n\nmuestra cubo de 3\nmuestra cubo de 3\n"
    assert ejecutar(programa) == "calculo\n27\n27\n"


@pytest.mark.parametrize("frase", ["recuerda los resultados", "con memoria", "apunta los resultados"])
def test_recordar_los_resultados(frase):
    programa = (
        frase + "\n"
        "función fibonacci con n:\n"
        "    si n menor que 2 devuelve n\n"
        "    devuelve fibonacci de (n menos 1) más fibonacci de (n menos 2)\n"
        "muestra fibonacci de 80\n"
    )
    assert ejecutar(programa) == "23416728348467685\n"


def test_un_decorador_sin_funcion_detras_se_explica():
    assert "Después de un decorador" in ejecutar(AVISAR + "decora con avisar\nmuestra hola\n")
    assert "después de un decorador" in ejecutar(AVISAR + "decora con avisar\n")
    assert ejecutar("decorador vale 3\nmuestra decorador") == "3\n"


def test_en_la_consola_el_decorador_espera_a_su_funcion():
    consola, salida = consola_de_prueba(["función doble con n:", "    devuelve n por 2", ""])
    assert consola.procesar("recuerda los resultados") == 0
    assert consola.procesar("muestra doble de 21") == 0
    assert salida.getvalue() == "42\n"


# ---------------------------------------------------------------------------
# Propiedades y métodos sin objeto
# ---------------------------------------------------------------------------

CUADRADO = (
    "clase Cuadrado con lado:\n"
    "    propiedad área:\n"
    "        devuelve su lado por su lado\n"
    "    al cambiar área con valor:\n"
    "        su lado vale raíz cuadrada de valor\n"
    "    método estático saludo:\n"
    "        devuelve 'hola'\n"
    "    método de clase mini con veces:\n"
    "        devuelve un objeto nuevo con 2 por veces\n"
)


def test_una_propiedad_se_usa_como_un_dato_mas():
    assert ejecutar(CUADRADO + "c vale Cuadrado de 3\nmuestra el área de c\nmuestra área de c\n") == "9\n9\n"


def test_al_cambiar_una_propiedad():
    assert ejecutar(CUADRADO + "c vale Cuadrado de 3\nárea de c vale 16\nmuestra lado de c\n") == "4\n"


def test_metodo_estatico_y_metodo_de_clase():
    programa = CUADRADO + "muestra el resultado de llamar a saludo de Cuadrado\npequeño vale el resultado de llamar a mini de Cuadrado con 3\nmuestra lado de pequeño\n"
    assert ejecutar(programa) == "hola\n6\n"
    assert "@staticmethod\n    def saludo():" in codigo_de(CUADRADO)
    assert "@classmethod\n    def mini(cls, veces):\n        return cls(2 * veces)" in codigo_de(CUADRADO)


def test_propiedad_fuera_de_una_clase_se_explica_y_sigue_siendo_un_nombre():
    assert "dentro de una clase" in ejecutar("propiedad área:\n    devuelve 3\n")
    assert ejecutar("propiedad vale 3\nmuestra propiedad") == "3\n"


# ---------------------------------------------------------------------------
# Tareas (funciones que esperan sin parar el programa)
# ---------------------------------------------------------------------------

DESAYUNO = (
    "tarea preparar con cosa, segundos:\n"
    "    espera segundos segundos sin parar el programa\n"
    "    muestra 'lista: {cosa}'\n"
    "    devuelve cosa\n"
    "tarea desayuno:\n"
    "    cosas vale a la vez preparar('café', 0.05) y preparar('tostada', 0.01)\n"
    "    muestra cosas\n"
    "    zumo vale espera a preparar('zumo', 0)\n"
    "    muestra zumo\n"
)


@pytest.mark.parametrize(
    "lanzar",
    ["lanza la tarea desayuno", "ejecuta la tarea desayuno", "pon en marcha la tarea desayuno", "arranca la tarea desayuno()"],
)
def test_tareas_a_la_vez(lanzar):
    # La tostada tarda menos y acaba antes, pero los resultados salen en el orden en que se pidieron.
    assert ejecutar(DESAYUNO + lanzar + "\n") == "lista: tostada\nlista: café\n['café', 'tostada']\nlista: zumo\nzumo\n"


@pytest.mark.parametrize("cabecera", ["tarea doble con n:", "función asíncrona doble con n:", "tarea asíncrona doble con n:", "corrutina doble con n:", "define una tarea doble con n:"])
def test_el_resultado_de_una_tarea(cabecera):
    programa = cabecera + "\n    devuelve n por 2\ntotal vale el resultado de lanzar la tarea doble de 21\nmuestra total\n"
    assert ejecutar(programa) == "42\n"


def test_esperar_a_una_tarea_solo_vale_dentro_de_otra():
    salida = ejecutar("tarea saludar:\n    muestra hola\nespera a saludar()\n")
    assert "solo vale dentro de una tarea" in salida and "lanza la tarea" in salida


def test_tarea_y_opciones_siguen_siendo_nombres_de_variables():
    programa = (
        "tareas vale lista vacía\n"
        "tarea vale 'comprar pan'\n"
        "añade tarea a tareas\n"
        "tarea es 'regar'\n"
        "añade tarea a tareas\n"
        "para cada tarea en tareas muestra tarea\n"
        "opciones vale 1, 2 y 3\n"
        "muestra opciones\n"
    )
    assert ejecutar(programa) == "comprar pan\nregar\n[1, 2, 3]\n"
    assert codigo("opciones es una lista con rojo y verde") == "opciones = ['rojo', 'verde']"


def test_una_tarea_se_puede_volver_a_definir_y_convive_con_la_variable_tarea():
    programa = "tarea saludar:\n    muestra hola\ntarea saludar:\n    muestra adiós\nlanza la tarea saludar\n"
    assert ejecutar(programa) == "adiós\n"
    programa = "tarea vale 3\ntarea asíncrona saludar:\n    muestra hola\nlanza la tarea saludar\nmuestra tarea\n"
    assert ejecutar(programa) == "hola\n3\n"
    assert "tarea asíncrona" in ejecutar("tarea vale 3\ntarea saludar:\n    muestra hola\n")


# ---------------------------------------------------------------------------
# Variables de la función de fuera
# ---------------------------------------------------------------------------

CONTADOR = (
    "función contador:\n"
    "    veces vale 0\n"
    "    función sumar:\n"
    "        %s\n"
    "        veces vale veces más 1\n"
    "        devuelve veces\n"
    "    devuelve sumar\n"
    "siguiente vale contador()\n"
    "siguiente()\n"
    "muestra siguiente()\n"
)


@pytest.mark.parametrize("frase", ["usa la variable de fuera veces", "no local veces", "nonlocal veces"])
def test_usar_una_variable_de_la_funcion_de_fuera(frase):
    assert ejecutar(CONTADOR % frase).splitlines()[-1] == "2"


def test_la_variable_de_fuera_gana_a_una_del_programa_que_se_llama_igual():
    assert ejecutar("veces vale 100\n" + CONTADOR % "usa la variable de fuera veces" + "muestra veces\n").splitlines()[-2:] == ["2", "100"]


def test_la_variable_de_fuera_necesita_una_funcion_dentro_de_otra():
    assert "dentro de otra función" in ejecutar("función suelta:\n    no local veces\n    veces vale 3\n")


# ---------------------------------------------------------------------------
# Enumeraciones
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        "enumeración Color con rojo, verde y azul",
        "enumeración Color: rojo, verde y azul",
        "opciones Color con rojo, verde y azul",
        "define una enumeración Color con los valores rojo, verde y azul",
        "enumeración llamada Color que puede ser rojo, verde y azul",
    ],
)
def test_crear_una_enumeracion(frase):
    assert codigo(frase) == "class Color(enum.Enum):\n    rojo = 1\n    verde = 2\n    azul = 3"


def test_usar_una_enumeracion():
    programa = (
        "enumeración Color con rojo, verde y azul\n"
        "color vale verde de Color\n"
        "muestra color\n"
        "si color es verde de Color muestra 'pasa'\n"
        "para cada c en Color muestra c\n"
        "según color:\n"
        "    caso rojo de Color:\n"
        "        muestra para\n"
        "    caso verde de Color:\n"
        "        muestra sigue\n"
    )
    assert ejecutar(programa) == "verde\npasa\nrojo\nverde\nazul\nsigue\n"


# ---------------------------------------------------------------------------
# Patrones de texto
# ---------------------------------------------------------------------------

FRASE = "texto vale 'Tengo 2 gatos, 3 perros; y 15 peces'\n"


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("muestra las coincidencias del patrón '[0-9]+' en texto", "['2', '3', '15']"),
        ("muestra todo lo que encaja con el patrón '[0-9]+' en texto", "['2', '3', '15']"),
        ("muestra los trozos de texto que encajan con el patrón '[a-z]+os'", "['gatos', 'perros']"),
        ("muestra texto cambiando el patrón '[0-9]+' por 'muchos'", "Tengo muchos gatos, muchos perros; y muchos peces"),
        ("muestra texto sustituyendo lo que encaja con el patrón ' [0-9]+' por ''", "Tengo gatos, perros; y peces"),
        ("muestra texto partido por el patrón '[,;] *'", "['Tengo 2 gatos', '3 perros', 'y 15 peces']"),
        ("muestra texto encaja con el patrón '^Tengo'", "verdadero"),
        ("muestra texto encaja con la expresión regular 'gatos$'", "falso"),
        ("si texto tiene algo como el patrón '[0-9]{2}' muestra 'dos cifras'", "dos cifras"),
    ],
)
def test_patrones_de_texto(frase, esperado):
    assert ejecutar(FRASE + frase + "\n") == esperado + "\n"


def test_el_patron_puede_estar_en_una_variable():
    assert ejecutar(FRASE + "cifras vale '[0-9]+'\nmuestra las coincidencias del patrón cifras en texto\n") == "['2', '3', '15']\n"


# ---------------------------------------------------------------------------
# Textos con la f de Python delante
# ---------------------------------------------------------------------------


def test_la_f_de_python_delante_de_un_texto_sobra_pero_no_molesta():
    assert ejecutar("nombre vale 'Ana'\nmuestra f'hola {nombre}'\nmuestra f\"adiós {nombre}\"\n") == "hola Ana\nadiós Ana\n"
    assert ejecutar("f vale 3\nmuestra f más 1\n") == "4\n"
