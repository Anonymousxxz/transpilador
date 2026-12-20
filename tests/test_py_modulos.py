"""Python en español: módulos (matemáticas, azar, tiempo, fechas, estadística y recuentos).

Las frases se comparan con el Python que tienen que dar (como árbol, sin las
líneas de importar). Lo que depende del día de hoy solo se comprueba por el
código que sale; lo que es fijo también se ejecuta.
"""

from __future__ import annotations

import ast
import datetime
import random

import pytest

from test_python_es import CTX, DICCIONARIO, correr, traducir
from transpilador.python_es import Traductor
from transpilador.python_es.ayudas import Ayudas


def _normal(codigo: str) -> str:
    return ast.dump(ast.parse(codigo))


def _python(frase: str) -> str:
    """El Python de la frase; una cuenta suelta («tira un dado») sin el ``_es.ver`` que la enseña."""
    obtenido = traducir(frase)
    if obtenido.startswith("_es.ver(") and "\n" not in obtenido:
        obtenido = obtenido[len("_es.ver("):-1]
    return obtenido


def _igual(frase: str, esperado: str) -> None:
    obtenido = _python(frase)
    assert _normal(obtenido) == _normal(esperado), obtenido


def _importa(frase: str) -> set:
    codigo = Traductor(dict(CTX), DICCIONARIO).traducir(frase).codigo
    return {linea.split()[1] for linea in codigo.splitlines() if linea.startswith("import ")}


# ---------------------------------------------------------------------------
# Azar
# ---------------------------------------------------------------------------

AZAR = [
    ("muestra un número al azar entre 1 y 10", "print(random.randint(1, 10))"),
    ("muestra un número al azar del 1 al 6", "print(random.randint(1, 6))"),
    ("x vale un número aleatorio entre 5 y 50", "x = random.randint(5, 50)"),
    ("muestra un número aleatorio", "print(random.random())"),
    ("muestra un número decimal aleatorio", "print(random.random())"),
    ("muestra un decimal al azar entre 1 y 10", "print(random.uniform(1, 10))"),
    ("muestra uno al azar de frutas", "print(random.choice(frutas))"),
    ("muestra elige uno de lista", "print(random.choice(lista))"),
    ("muestra 3 elementos al azar de lista", "print(random.sample(lista, 3))"),
    ("muestra 2 al azar de palabras", "print(random.sample(palabras, 2))"),
    ("baraja lista", "random.shuffle(lista)"),
    ("mezcla frutas", "random.shuffle(frutas)"),
    ("tira un dado", "random.randint(1, 6)"),
    ("muestra tira un dado", "print(random.randint(1, 6))"),
    ("lanza una moneda", "random.choice(['cara', 'cruz'])"),
    ("muestra cara o cruz", "print(random.choice(['cara', 'cruz']))"),
    ("usa la semilla 42", "random.seed(42)"),
    ("fija la semilla en 7", "random.seed(7)"),
    ("muestra elige entre cara y cruz", "print(random.choice(['cara', 'cruz']))"),
    ("jugada vale elige entre piedra, papel y tijera", "jugada = random.choice(['piedra', 'papel', 'tijera'])"),
    ("muestra elige entre piedra, papel y tijera", "print(random.choice(['piedra', 'papel', 'tijera']))"),
    ("ganador vale elige frutas", "ganador = random.choice(frutas)"),
    ("x vale elige [1, 2, 3]", "x = random.choice([1, 2, 3])"),
    ("muestra un número al azar con decimales entre 1 y 10", "print(random.uniform(1, 10))"),
    ("muestra un número al azar entre 1 y 10 con decimales", "print(random.uniform(1, 10))"),
    ("muestra 3 al azar sin repetir de lista", "print(random.sample(lista, 3))"),
    ("muestra 3 sin repetir al azar de lista", "print(random.sample(lista, 3))"),
    ("muestra 3 distintos al azar de lista", "print(random.sample(lista, 3))"),
    ("premiados vale elige 2 de palabras", "premiados = random.sample(palabras, 2)"),
    ("muestra 5 al azar de colores con repetición", "print(random.choices(list(colores), k=5))"),
    ("muestra uno al azar de colores", "print(random.choice(list(colores)))"),
    ("muestra 5 al azar de lista con repetición", "print(random.choices(lista, k=5))"),
    ("muestra una letra al azar", "print(random.choice('abcdefghijklmnñopqrstuvwxyz'))"),
    ("muestra una letra al azar de nombre", "print(random.choice(nombre))"),
    ("muestra una palabra al azar de texto", "print(random.choice(texto.split()))"),
    ("muestra verdadero o falso al azar", "print(random.choice([True, False]))"),
    ("muestra un número entre 1 y 10 al azar", "print(random.randint(1, 10))"),
    ("muestra genera un número aleatorio entre 1 y 10", "print(random.randint(1, 10))"),
    ("x vale genera un número decimal entre 1 y 2", "x = random.uniform(1, 2)"),
    ("muestra un número al azar entre 1 y 2,5", "print(_es.al_azar(1, 2.5))"),
    ("muestra un dado de 20 caras", "print(random.randint(1, 20))"),
    ("muestra tira 2 dados", "print(sum(random.randint(1, 6) for _ in range(2)))"),
]

# ---------------------------------------------------------------------------
# Matemáticas
# ---------------------------------------------------------------------------

MATEMATICAS = [
    ("muestra la raíz cuadrada de 16", "print(math.sqrt(16))"),
    ("muestra el seno de 30 grados", "print(math.sin(math.radians(30)))"),
    ("muestra el seno de 30", "print(math.sin(math.radians(30)))"),
    ("muestra el coseno de 60", "print(math.cos(math.radians(60)))"),
    ("muestra la tangente de 45", "print(math.tan(math.radians(45)))"),
    ("muestra el seno de x en radianes", "print(math.sin(x))"),
    ("muestra el logaritmo de 100", "print(math.log(100))"),
    ("muestra el logaritmo en base 10 de 100", "print(math.log10(100))"),
    ("muestra el logaritmo decimal de 1000", "print(math.log10(1000))"),
    ("muestra el logaritmo binario de 8", "print(math.log2(8))"),
    ("muestra e elevado a 2", "print(math.exp(2))"),
    ("muestra el número e", "print(math.e)"),
    ("muestra el factorial de 5", "print(math.factorial(5))"),
    ("muestra el máximo común divisor de 12 y 18", "print(math.gcd(12, 18))"),
    ("muestra el mcd de 12 y 18", "print(math.gcd(12, 18))"),
    ("muestra el mínimo común múltiplo de 4 y 6", "print(4 * 6 // math.gcd(4, 6))"),
    ("muestra la hipotenusa de 3 y 4", "print(math.hypot(3, 4))"),
    ("muestra trunca 3,7", "print(math.trunc(3.7))"),
    ("muestra 3,7 truncado", "print(math.trunc(3.7))"),
    ("si n es primo muestra primo", "if _es.es_primo(n):\n    print('primo')"),
    ("si 7 es primo muestra sí", "if _es.es_primo(7):\n    print('sí')"),
    ("muestra el producto de numeros", "print(math.prod(numeros))"),
    ("muestra pi", "print(math.pi)"),
    ("muestra el arcoseno de 0,5", "print(math.degrees(math.asin(0.5)))"),
    ("muestra 30 grados en radianes", "print(math.radians(30))"),
    ("muestra pi radianes en grados", "print(math.degrees(math.pi))"),
    ("muestra el redondeo hacia arriba de 3,2", "print(math.ceil(3.2))"),
    ("muestra 3,2 redondeado hacia abajo", "print(math.floor(3.2))"),
    (
        "muestra el mcm de 4, 6 y 10",
        "print(functools.reduce(lambda a, b: a * b // math.gcd(a, b), [4, 6, 10]))",
    ),
    ("muestra las combinaciones de 5 elementos tomados de 2 en 2", "print(math.comb(5, 2))"),
    ("si 7 no es primo muestra compuesto", "if not _es.es_primo(7):\n    print('compuesto')"),
    ("muestra los primos hasta 20", "print([k for k in range(2, 21) if _es.es_primo(k)])"),
    ("muestra el seno del ángulo 30", "print(math.sin(math.radians(30)))"),
    ("muestra la tangente de un ángulo de 45 grados", "print(math.tan(math.radians(45)))"),
    ("muestra el coseno del ángulo x en radianes", "print(math.cos(x))"),
    ("muestra el log10 de 100", "print(math.log10(100))"),
    ("muestra el log2 de 8", "print(math.log2(8))"),
]

# ---------------------------------------------------------------------------
# Tiempo y fechas (solo el código: dependen del día de hoy)
# ---------------------------------------------------------------------------

FECHAS = [
    ("muestra la hora", "print(time.strftime('%H:%M:%S'))"),
    ("muestra la fecha de hoy", "print(datetime.date.today().strftime('%d/%m/%Y'))"),
    ("muestra el año actual", "print(datetime.date.today().year)"),
    ("muestra el mes actual", "print(datetime.date.today().month)"),
    ("muestra el día actual", "print(datetime.date.today().day)"),
    ("muestra el día de la semana", "print(_es.dia_de_la_semana(datetime.date.today()))"),
    ("muestra el nombre del mes", "print(_es.nombre_del_mes(datetime.date.today()))"),
    ("muestra dentro de 3 días", "print(datetime.date.today() + datetime.timedelta(days=3))"),
    ("muestra hace 2 semanas", "print(datetime.date.today() - datetime.timedelta(weeks=2))"),
    (
        "muestra los días que faltan hasta el 25/12/2026",
        "print((datetime.date(2026, 12, 25) - datetime.date.today()).days)",
    ),
    ("inicio vale el tiempo en segundos", "inicio = time.time()"),
    ("muestra los segundos desde 1970", "print(time.time())"),
    (
        "inicio vale el cronómetro\nmuestra el tiempo que ha pasado desde inicio",
        "inicio = time.time()\nprint(time.time() - inicio)",
    ),
    (
        "inicio vale el cronómetro\nmuestra los milisegundos desde inicio",
        "inicio = time.time()\nprint(round((time.time() - inicio) * 1000))",
    ),
    ("muestra la hora y los minutos", "print(time.strftime('%H:%M'))"),
    ("muestra la hora y minutos", "print(time.strftime('%H:%M'))"),
    ("momento vale la fecha y hora de ahora", "momento = datetime.datetime.now().replace(microsecond=0)"),
    ("muestra este año", "print(datetime.date.today().year)"),
    ("muestra en qué mes estamos", "print(datetime.date.today().month)"),
    ("muestra la fecha de dentro de 3 días", "print(datetime.date.today() + datetime.timedelta(days=3))"),
    ("muestra dentro de 2 meses", "print(_es.fecha_mas_meses(datetime.date.today(), 2))"),
    ("muestra hace 3 meses", "print(_es.fecha_mas_meses(datetime.date.today(), -3))"),
    ("muestra dentro de 1 año", "print(_es.fecha_mas_meses(datetime.date.today(), 12))"),
    ("muestra hace 10 años", "print(_es.fecha_mas_meses(datetime.date.today(), -120))"),
    ("muestra dentro de una semana", "print(datetime.date.today() + datetime.timedelta(weeks=1))"),
    ("muestra hace un año", "print(_es.fecha_mas_meses(datetime.date.today(), -12))"),
    ("muestra dentro de un mes", "print(_es.fecha_mas_meses(datetime.date.today(), 1))"),
    (
        "alarma vale dentro de un minuto",
        "alarma = datetime.datetime.now().replace(microsecond=0) + datetime.timedelta(minutes=1)",
    ),
    (
        "si hoy es sábado muestra fiesta",
        "if _es.dia_de_la_semana(datetime.date.today()) == 'sábado':\n    print('fiesta')",
    ),
    (
        "si mañana no es domingo muestra a clase",
        "if _es.dia_de_la_semana(datetime.date.today() + datetime.timedelta(days=1)) != 'domingo':\n    print('a clase')",
    ),
    ("si son más de las 20 muestra buenas noches", "if datetime.datetime.now().hour >= 20:\n    print('buenas noches')"),
    ("si es antes de las 12 muestra buenos días", "if datetime.datetime.now().hour < 12:\n    print('buenos días')"),
    ("si todavía no son las 8 muestra duerme", "if datetime.datetime.now().hour < 8:\n    print('duerme')"),
    ("si son las 14 muestra a comer", "if datetime.datetime.now().hour == 14:\n    print('a comer')"),
    (
        "si son las 8 en punto muestra hola",
        "if datetime.datetime.now().hour == 8 and datetime.datetime.now().minute == 0:\n    print('hola')",
    ),
    ("si es entre las 8 y las 15 muestra abierto", "if 8 <= datetime.datetime.now().hour < 15:\n    print('abierto')"),
    ("mientras sea antes de las 9 muestra espera", "while datetime.datetime.now().hour < 9:\n    print('espera')"),
    (
        "si son más de las 20 o hoy es domingo muestra cerrado",
        "if datetime.datetime.now().hour >= 20 or _es.dia_de_la_semana(datetime.date.today()) == 'domingo':\n"
        "    print('cerrado')",
    ),
    (
        "x vale hoy\nmuestra x más 3 días",
        "x = datetime.date.today().strftime('%d/%m/%Y')\nprint(_es.como_fecha(x) + datetime.timedelta(days=3))",
    ),
    (
        "x vale hoy\nmuestra el día de la semana de x",
        "x = datetime.date.today().strftime('%d/%m/%Y')\nprint(_es.dia_de_la_semana(x))",
    ),
]

# Fechas escritas: no dependen del día de hoy.
FECHAS_FIJAS = [
    ("examen vale la fecha 25/12/2026", "examen = datetime.date(2026, 12, 25)"),
    ("muestra la fecha 25/12/2026 más 7 días", "print(datetime.date(2026, 12, 25) + datetime.timedelta(days=7))"),
    ("muestra la fecha 15/1/2027 menos 2 semanas", "print(datetime.date(2027, 1, 15) - datetime.timedelta(weeks=2))"),
    ("muestra la fecha 31/1/2027 más 1 mes", "print(_es.fecha_mas_meses(datetime.date(2027, 1, 31), 1))"),
    ("muestra la fecha 15/3/2027 menos 2 meses", "print(_es.fecha_mas_meses(datetime.date(2027, 3, 15), -2))"),
    ("muestra la fecha 29/2/2024 más 1 año", "print(_es.fecha_mas_meses(datetime.date(2024, 2, 29), 12))"),
    (
        "muestra los días entre el 1/1/2026 y el 25/12/2026",
        "print((datetime.date(2026, 12, 25) - datetime.date(2026, 1, 1)).days)",
    ),
    ("muestra qué día cae el 25/12/2026", "print(_es.dia_de_la_semana(datetime.date(2026, 12, 25)))"),
    (
        "muestra cuántos años tiene alguien nacido el 5/3/1990",
        "print(_es.anos_cumplidos(datetime.date(1990, 3, 5)))",
    ),
    (
        "si la fecha 26/12/2026 es sábado muestra sí",
        "if _es.dia_de_la_semana(datetime.date(2026, 12, 26)) == 'sábado':\n    print('sí')",
    ),
    ("muestra cuántos días tiene febrero de 2024", "print(calendar.monthrange(2024, 2)[1])"),
    ("x vale 2024 es bisiesto", "x = calendar.isleap(2024)"),
]

# ---------------------------------------------------------------------------
# Estadística y recuentos
# ---------------------------------------------------------------------------

ESTADISTICA = [
    ("muestra la mediana de numeros", "print(statistics.median(numeros))"),
    ("muestra la moda de lista", "print(statistics.mode(lista))"),
    ("muestra la desviación típica de numeros", "print(statistics.pstdev(numeros))"),
    ("muestra la varianza de numeros", "print(statistics.pvariance(numeros))"),
    ("muestra cuántas veces sale cada letra de texto", "print(collections.Counter(texto))"),
    ("muestra los 3 más repetidos de palabras", "print(collections.Counter(palabras).most_common(3))"),
    ("muestra la media aritmética de numeros", "print(statistics.mean(numeros))"),
    ("muestra la media geométrica de numeros", "print(statistics.geometric_mean(numeros))"),
    ("muestra los cuartiles de numeros", "print(statistics.quantiles(numeros, n=4))"),
    ("muestra el recorrido de numeros", "print(max(numeros) - min(numeros))"),
    ("muestra la letra que más se repite en texto", "print(collections.Counter(texto).most_common(1)[0][0])"),
    ("muestra la palabra más repetida de frase", "print(collections.Counter(frase.split()).most_common(1)[0][0])"),
]

# ---------------------------------------------------------------------------
# Frases parecidas que NO son de esta sección (se quedan como estaban)
# ---------------------------------------------------------------------------

PARECIDAS = [
    ("muestra hola y adiós", "print('hola y adiós')"),
    ("muestra pi y hola", "print('pi y hola')"),
    ("si nombre es lunes muestra hola", "if nombre == 'lunes':\n    print('hola')"),
    ("si x es lunes muestra hola", "if x == 'lunes':\n    print('hola')"),
    ("muestra 10/2", "print(10 / 2)"),
    ("x vale 25/12", "x = 25 / 12"),
    ("muestra feliz año nuevo", "print('feliz año nuevo')"),
    ("muestra el año 2024", "print('el año 2024')"),
    ("muestra He pensado un número del 1 al 10", "print('He pensado un número del 1 al 10')"),
    ("muestra el tiempo que hace", "print('el tiempo que hace')"),
    ("muestra buenos días", "print('buenos días')"),
    ("muestra hasta mañana", "print('hasta mañana')"),
    ("muestra los días de la semana", "print('los días de la semana')"),
    ("muestra mañana por la mañana", "print('mañana por la mañana')"),
    ("cita vale mañana por la mañana", "cita = 'mañana por la mañana'"),
    ("x vale 5 al azar", "x = '5 al azar'"),
    ("muestra un número entre 1 y 10", "print('un número entre 1 y 10')"),
    ("muestra genera un número", "print('genera un número')"),
    ("x vale hace un rato", "x = 'hace un rato'"),
    # Sin haber guardado antes el reloj, Python no sabe cuándo empezó el programa.
    ("muestra los segundos desde el inicio", "print('los segundos desde el inicio')"),
    ("genera un error de valor", "raise ValueError"),
    ("muestra el primero de lista", "print(lista[0])"),
    ("muestra el máximo de numeros", "print(max(numeros))"),
    # Nombres de variable que también son palabras de fechas o del azar.
    ("año vale 2020", "año = 2020"),
    ("año vale 2020\nmuestra año", "año = 2020\nprint(año)"),
    ("mes vale 3\nsi mes es 3 muestra marzo", "mes = 3\nif mes == 3:\n    print('marzo')"),
    ("pon el año a 2020", "año = 2020"),
    ("guarda 2020 en año", "año = 2020"),
    ("dado vale tira un dado\nmuestra dado", "dado = random.randint(1, 6)\nprint(dado)"),
    ("hora vale 5\nsi hora es mayor que 3 muestra tarde", "hora = 5\nif hora > 3:\n    print('tarde')"),
]


@pytest.mark.parametrize("frase, esperado", AZAR + MATEMATICAS + FECHAS + FECHAS_FIJAS + ESTADISTICA)
def test_frases_de_modulos(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


@pytest.mark.parametrize("frase, esperado", PARECIDAS)
def test_frases_parecidas_no_se_confunden(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


@pytest.mark.parametrize(
    "frase",
    ["coge el primero de lista", "toma el último de lista", "x vale coge lista[0]", "selecciona una opción"],
)
def test_coger_algo_concreto_no_es_al_azar(frase: str) -> None:
    try:
        obtenido = traducir(frase)
    except Exception:  # no se entiende: tampoco es azar
        return
    assert "random" not in obtenido, obtenido


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("importa las matemáticas", "import math"),
        ("usa el azar", "import random"),
        ("importa la estadística", "import statistics"),
        ("importa el tiempo", "import time"),
        ("importa las fechas", "import datetime"),
        ("importa los contadores", "import collections"),
        ("importa calendario", "import calendar"),
        ("importa la trigonometría", "import math"),
        ("usa los números aleatorios", "import random"),
        ("importa el módulo de matemáticas", "import math"),
        ("importa matemáticas y azar", "import math, random"),
        ("importa fecha y hora", "import datetime"),
        ("usa las fechas y las horas", "import datetime"),
    ],
)
def test_importar_con_nombres_en_espanol(frase: str, esperado: str) -> None:
    codigo = Traductor(dict(CTX), DICCIONARIO).traducir(frase).codigo.strip()
    assert _normal(codigo) == _normal(esperado), codigo


@pytest.mark.parametrize(
    "frase, modulos",
    [
        ("muestra la raíz cuadrada de 16", {"math"}),
        ("tira un dado", {"random"}),
        ("muestra la hora", {"time"}),
        ("muestra dentro de 3 días", {"datetime"}),
        ("muestra la mediana de numeros", {"statistics"}),
        ("muestra los 3 más repetidos de palabras", {"collections"}),
        ("muestra el mcm de 4, 6 y 10", {"functools", "math"}),
    ],
)
def test_los_modulos_se_importan_solos(frase: str, modulos: set) -> None:
    assert modulos <= _importa(frase)


# ---------------------------------------------------------------------------
# Ejecución (solo lo que no depende del azar ni del día)
# ---------------------------------------------------------------------------


def test_ejecutar_matematicas() -> None:
    programa = """
muestra la raíz cuadrada de 16
muestra el factorial de 5
muestra el máximo común divisor de 12 y 18
muestra el mínimo común múltiplo de 4 y 6
muestra la hipotenusa de 3 y 4
muestra 3,7 truncado
muestra el logaritmo en base 10 de 1000
muestra el logaritmo binario de 8
"""
    assert correr(programa) == ["4", "120", "6", "12", "5", "3", "3", "3"]


def test_ejecutar_estadistica_y_recuentos() -> None:
    programa = """
datos vale 1, 2, 2, 3, 9
muestra la mediana de datos
muestra la moda de datos
muestra los 1 más repetidos de datos
"""
    assert correr(programa) == ["2", "2", "[(2, 2)]"]


def test_ejecutar_estadistica_con_decimales_y_textos() -> None:
    programa = """
datos vale 2, 4, 4, 4, 5, 5, 7, 9
muestra la media aritmética de datos
muestra la desviación típica de datos
muestra la varianza de datos
muestra el recorrido de datos
muestra la mediana de datos
frase vale "el sol y el mar y el sol"
muestra la palabra más repetida de frase
muestra la letra que más se repite en "banana"
"""
    assert correr(programa) == ["5", "2", "4", "7", "4,5", "el", "a"]


def test_ejecutar_mas_matematicas() -> None:
    programa = """
muestra los primos hasta 20
muestra el factorial de 6
muestra las combinaciones de 5 elementos tomados de 2 en 2
muestra el mcm de 4, 6 y 10
muestra la raíz cúbica de 27
muestra la raíz cúbica de -8
muestra el seno de 30
muestra el arcoseno de 0,5
"""
    assert correr(programa) == ["[2, 3, 5, 7, 11, 13, 17, 19]", "720", "10", "60", "3", "-2", "0,5", "30"]


def test_ejecutar_azar_con_semilla() -> None:
    """Con la misma semilla sale lo mismo que en Python."""
    programa = """
usa la semilla 42
muestra un número al azar entre 1 y 100
muestra elige entre piedra, papel y tijera
muestra 2 al azar de [10, 20, 30, 40]
"""
    salida = correr(programa)
    random.seed(42)
    esperado = [
        str(random.randint(1, 100)),
        random.choice(["piedra", "papel", "tijera"]),
        "[%s]" % ", ".join(str(n) for n in random.sample([10, 20, 30, 40], 2)),
    ]
    assert salida == esperado


def test_ejecutar_dados_y_monedas() -> None:
    salida = correr("muestra tira un dado\nmuestra lanza una moneda\nmuestra un número al azar entre 5 y 7")
    assert salida[0] in {"1", "2", "3", "4", "5", "6"}
    assert salida[1] in {"cara", "cruz"}
    assert salida[2] in {"5", "6", "7"}


def test_ejecutar_fechas_escritas() -> None:
    programa = """
muestra el día de la semana del 25/12/2026
muestra los días entre el 1/1/2026 y el 25/12/2026
muestra el nombre del mes 3
muestra la fecha 25/12/2026 en letra
muestra los días de febrero de 2024
muestra el mes de la fecha 31/1/2027 más 1 mes
muestra el año de la fecha 29/2/2024 más 1 año
"""
    assert correr(programa) == ["viernes", "358", "marzo", "25 de diciembre de 2026", "29", "2", "2025"]


def test_ejecutar_cuenta_con_fecha_escrita() -> None:
    # Cómo se enseña una fecha es cosa del núcleo: vale día/mes/año o año-mes-día.
    salida = correr("muestra la fecha 31/1/2027 más 1 mes\nmuestra la fecha 25/12/2026 más 7 días")
    assert salida[0] in ("2027-02-28", "28/02/2027", "28/2/2027")
    assert salida[1] in ("2027-01-01", "01/01/2027", "1/1/2027")


def test_ejecutar_fecha_guardada_como_texto() -> None:
    programa = """
cumple vale la fecha de hoy
muestra el año de cumple
muestra el día de la semana de cumple
"""
    hoy = datetime.date.today()
    dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
    assert correr(programa) == [str(hoy.year), dias[hoy.weekday()]]


# ---------------------------------------------------------------------------
# Las ayudas de esta sección
# ---------------------------------------------------------------------------


def test_ayuda_es_primo() -> None:
    es = Ayudas()
    assert [n for n in range(30) if es.es_primo(n)] == [2, 3, 5, 7, 11, 13, 17, 19, 23, 29]
    assert es.es_primo("7") and es.es_primo(7.0)
    assert not es.es_primo(7.5) and not es.es_primo(-7)
    with pytest.raises(Ayudas.ErrorEs) as error:
        es.es_primo("hola")
    assert "hola" in str(error.value)


def test_ayuda_como_fecha() -> None:
    es = Ayudas()
    d = datetime.date
    assert es.como_fecha("25/12/2026") == d(2026, 12, 25)
    assert es.como_fecha("2026-12-25") == d(2026, 12, 25)
    assert es.como_fecha("25 de diciembre de 2026") == d(2026, 12, 25)
    assert es.como_fecha("1 de setiembre de 2026") == d(2026, 9, 1)
    assert es.como_fecha("5-3-90") == d(1990, 3, 5)
    assert es.como_fecha("1/1/20") == d(2020, 1, 1)
    assert es.como_fecha("25/12") == d(d.today().year, 12, 25)
    assert es.como_fecha(d(2026, 1, 1)) == d(2026, 1, 1)
    for malo in ("31/2/2026", "1/13/2026", "mañana no", "", 5):
        with pytest.raises(Ayudas.ErrorEs) as error:
            es.como_fecha(malo)
        assert "no es una fecha" in str(error.value)


def test_ayudas_de_fechas() -> None:
    es = Ayudas()
    d = datetime.date
    assert es.dia_de_la_semana(d(2026, 12, 25)) == "viernes"
    assert es.dia_de_la_semana("26/12/2026") == "sábado"
    assert es.nombre_del_mes(3) == "marzo"
    assert es.nombre_del_mes("12") == "diciembre"
    assert es.nombre_del_mes(d(2026, 8, 1)) == "agosto"
    with pytest.raises(Ayudas.ErrorEs):
        es.nombre_del_mes(13)
    assert es.fecha_en_letra(d(2026, 12, 19)) == "19 de diciembre de 2026"
    assert es.fecha_en_letra(d(2026, 12, 19), completa=True) == "sábado, 19 de diciembre de 2026"


def test_ayuda_fecha_mas_meses() -> None:
    es = Ayudas()
    d = datetime.date
    assert es.fecha_mas_meses(d(2027, 1, 31), 1) == d(2027, 2, 28)
    assert es.fecha_mas_meses(d(2024, 2, 29), 12) == d(2025, 2, 28)
    assert es.fecha_mas_meses(d(2027, 3, 15), -2) == d(2027, 1, 15)
    assert es.fecha_mas_meses(d(2026, 11, 30), 3) == d(2027, 2, 28)
    with pytest.raises(Ayudas.ErrorEs):
        es.fecha_mas_meses(d(9999, 12, 1), 1)


def test_ayuda_anos_cumplidos() -> None:
    es = Ayudas()
    d = datetime.date
    assert es.anos_cumplidos(d(1990, 3, 5), hoy=d(2026, 3, 4)) == 35
    assert es.anos_cumplidos(d(1990, 3, 5), hoy=d(2026, 3, 5)) == 36
    assert es.anos_cumplidos(d(2000, 2, 29), hoy=d(2026, 2, 28)) == 25
    assert es.anos_cumplidos(d(2000, 2, 29), hoy=d(2026, 3, 1)) == 26
