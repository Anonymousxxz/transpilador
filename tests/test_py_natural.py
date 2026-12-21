"""Español más natural: lo que se dice sin pensar en cómo funciona por dentro.

- Los datos de un objeto, dentro de sus métodos, sin decir «mi»: «edad aumenta en 1».
- Contado al revés: primero la variable y luego lo que le pasa («contador sube en 2»).
- Una función que no pide datos se usa por su nombre: «muestra tirada», «x vale tirada».
- Objetos nuevos diciendo sus datos: «rex es un Perro con nombre Rex y edad 3».
- A quién se le hace algo: «rex saluda a Ana».
"""

from __future__ import annotations

from typing import List

import pytest

from test_python_es import _normal, correr
from transpilador.python_es import SesionPython, Traductor
from transpilador.python_es.diccionario import cargar

DICCIONARIO = cargar()


def py(texto: str) -> str:
    """El Python de un programa en una sesión vacía (sin las importaciones)."""
    codigo = Traductor({}, DICCIONARIO).traducir(texto).codigo.strip()
    lineas = [x for x in codigo.splitlines() if not x.startswith(("import ", "from "))]
    return "\n".join(lineas).strip()


def igual(texto: str, esperado: str) -> None:
    assert _normal(py(texto)) == _normal(esperado), py(texto)


def ultima(texto: str) -> str:
    """La última línea del Python de un programa."""
    return py(texto).splitlines()[-1].strip()


def sale(texto: str, entradas: List[str] = []) -> List[str]:
    return correr(texto.strip("\n"), entradas)


PERRO = """
clase Perro con nombre y edad:
    método cumplir:
        edad aumenta en 1
        muestra "{nombre} cumple {edad}"
    método presentarse:
        muestra "Soy {nombre} y tengo {edad} años"
    método envejecer con años:
        edad sube años
        devuelve edad
"""


# ---------------------------------------------------------------------------
# Los datos del objeto, dentro de sus métodos, sin decir «mi»
# ---------------------------------------------------------------------------


def test_los_datos_del_objeto_se_usan_por_su_nombre() -> None:
    igual(
        "clase Perro con nombre:\n    método saludar:\n        muestra nombre",
        "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n"
        "    def saludar(self):\n        print(self.nombre)",
    )


def test_los_datos_del_objeto_dentro_de_un_texto() -> None:
    assert sale(PERRO + 'rex vale nuevo Perro con "Rex" y 3\nrex presentarse') == ["Soy Rex y tengo 3 años"]


def test_un_dato_del_objeto_se_cambia_sin_decir_mi() -> None:
    assert sale(PERRO + 'rex vale nuevo Perro con "Rex" y 3\nrex cumplir\nrex cumplir') == ["Rex cumple 4", "Rex cumple 5"]


def test_guardar_en_un_dato_del_objeto_no_crea_una_variable() -> None:
    igual(
        "clase Cuenta con saldo:\n    método vaciar:\n        saldo vale 0",
        "class Cuenta:\n    def __init__(self, saldo):\n        self.saldo = saldo\n"
        "    def vaciar(self):\n        self.saldo = 0",
    )


def test_un_parametro_que_se_llama_igual_tapa_al_dato() -> None:
    igual(
        "clase Perro con nombre:\n    método renombrar con nombre:\n        mi nombre vale nombre",
        "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n"
        "    def renombrar(self, nombre):\n        self.nombre = nombre",
    )


def test_la_variable_de_un_bucle_tapa_al_dato() -> None:
    programa = """
clase Clase con nombre y alumnos:
    método listar:
        para cada nombre de alumnos:
            muestra nombre
c vale nueva Clase con "1A" y ["Ana", "Luis"]
c listar
"""
    assert sale(programa) == ["Ana", "Luis"]


def test_los_datos_que_se_guardan_en_otro_metodo_tambien_son_suyos() -> None:
    programa = """
clase Coche con marca:
    método arrancar:
        mi velocidad vale 10
    método acelerar:
        velocidad aumenta en 5
        muestra velocidad
c vale nuevo Coche con "Seat"
c arrancar
c acelerar
"""
    assert sale(programa) == ["15"]


def test_los_datos_heredados_tambien_se_usan_por_su_nombre() -> None:
    programa = """
clase Animal con nombre:
    método llamarse:
        devuelve nombre
clase Gato hereda de Animal:
    método maullar:
        muestra "{nombre} dice miau"
g vale nuevo Gato con "Misi"
g maullar
"""
    assert sale(programa) == ["Misi dice miau"]


def test_el_dato_de_otro_objeto_sigue_siendo_del_otro() -> None:
    programa = """
clase Perro con nombre y edad:
    método gana a rival:
        devuelve edad es mayor que la edad de rival
    método mayor con rival:
        si mi edad es mayor que la edad de rival:
            devuelve nombre
        devuelve el nombre de rival
a vale nuevo Perro con "Rex" y 5
b vale nuevo Perro con "Toby" y 3
muestra a gana a b
muestra b gana a a
muestra a mayor con b
muestra b mayor con a
"""
    assert sale(programa) == ["verdadero", "falso", "Rex", "Rex"]


def test_fuera_de_los_metodos_un_nombre_es_una_variable_corriente() -> None:
    igual(
        "clase Perro con nombre\nfin\nnombre vale 5\nmuestra nombre",
        "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    pass\nnombre = 5\nprint(nombre)",
    )


# ---------------------------------------------------------------------------
# Contado al revés: «contador aumenta en 1»
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("contador aumenta en 1", "contador += 1"),
        ("contador aumenta 1", "contador += 1"),
        ("contador aumenta", "contador += 1"),
        ("contador sube en 2", "contador += 2"),
        ("contador crece en 3", "contador += 3"),
        ("contador se incrementa en 4", "contador += 4"),
        ("el contador sube", "contador += 1"),
        ("contador gana 5", "contador += 5"),
        ("contador suma 5", "contador += 5"),
        ("contador baja en 1", "contador -= 1"),
        ("contador baja", "contador -= 1"),
        ("contador disminuye en 2", "contador -= 2"),
        ("contador decrece", "contador -= 1"),
        ("contador se reduce en 3", "contador -= 3"),
        ("contador pierde 2", "contador -= 2"),
        ("contador sube a 20", "contador = 20"),
        ("contador baja a 0", "contador = 0"),
        ("contador baja hasta 3", "contador = 3"),
        ("contador se duplica", "contador *= 2"),
        ("contador se dobla", "contador *= 2"),
        ("contador se triplica", "contador *= 3"),
        ("contador se multiplica por 5", "contador *= 5"),
        ("contador se divide entre 2", "contador /= 2"),
        ("contador se divide por 4", "contador /= 4"),
        ("contador se reduce a la mitad", "contador /= 2"),
        ("contador baja a la mitad", "contador /= 2"),
        ("contador aumenta en contador por 2", "contador += contador * 2"),
    ],
)
def test_contado_al_reves(frase: str, esperado: str) -> None:
    assert ultima("contador vale 10\n" + frase) == esperado


def test_contado_al_reves_en_plural() -> None:
    assert ultima("vidas vale 3\nlas vidas bajan en 1") == "vidas -= 1"
    assert ultima("puntos vale 0\nlos puntos suben en 10") == "puntos += 10"
    assert ultima("puntos vale 4\nlos puntos se duplican") == "puntos *= 2"


def test_contado_al_reves_hace_la_cuenta() -> None:
    programa = """
contador vale 0
contador aumenta en 1
contador sube 4
contador se duplica
contador baja en 3
contador se triplica
muestra contador
"""
    assert sale(programa) == ["21"]


def test_contado_al_reves_con_un_dato_del_objeto() -> None:
    igual(
        "clase Juego con vidas:\n    método fallar:\n        vidas baja en 1",
        "class Juego:\n    def __init__(self, vidas):\n        self.vidas = vidas\n"
        "    def fallar(self):\n        self.vidas -= 1",
    )


@pytest.mark.parametrize("frase", ["lista crece", "lista sube en 1", "texto aumenta", "nueva sube", "nueva aumenta en 2"])
def test_solo_cambia_asi_un_numero_que_ya_existe(frase: str) -> None:
    """Ni una lista, ni un texto, ni una variable que no existe «suben»."""
    programa = "lista vale 1, 2 y 3\ntexto vale \"hola\"\n" + frase
    try:
        codigo = py(programa)
    except Exception:
        return
    assert "+=" not in codigo.splitlines()[-1]


def test_si_el_verbo_es_un_metodo_del_programa_se_le_pide_al_objeto() -> None:
    programa = """
clase Ascensor con piso:
    método sube:
        piso aumenta en 1
    método baja:
        piso disminuye

función mover con a:
    a sube
    a sube
    a baja
    devuelve a

función contar con n:
    n aumenta en 2
    devuelve n

ascensor es un Ascensor con piso 0
ascensor sube
muestra el piso de ascensor
mismo vale mover con ascensor
muestra el piso de mismo
muestra contar con 5
"""
    codigo = py(programa)
    assert "a.sube()" in codigo and "a.baja()" in codigo and "n += 2" in codigo
    assert sale(programa) == ["1", "2", "7"]


# ---------------------------------------------------------------------------
# Funciones que no piden datos: se usan por su nombre
# ---------------------------------------------------------------------------

TIRADA = "función tirada:\n    devuelve 4\n"


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("muestra tirada", "print(tirada())"),
        ("x vale tirada", "x = tirada()"),
        ("x es tirada", "x = tirada()"),
        ("guarda tirada en x", "x = tirada()"),
        ("muestra tirada más 1", "print(tirada() + 1)"),
        ("muestra 2 por tirada", "print(2 * tirada())"),
        ("muestra el resultado de tirada", "print(tirada())"),
        ("muestra lo que devuelve tirada", "print(tirada())"),
        ("muestra lo que da tirada", "print(tirada())"),
        ("x vale el resultado de tirada", "x = tirada()"),
        ("f vale la función tirada", "f = tirada"),
        ("muestra tirada()", "print(tirada())"),
        ("x vale tirada()", "x = tirada()"),
    ],
)
def test_funcion_sin_datos(frase: str, esperado: str) -> None:
    assert ultima(TIRADA + frase) == esperado


def test_funcion_sin_datos_en_una_condicion_y_en_un_texto() -> None:
    programa = TIRADA + 'si tirada es 4:\n    muestra "cuatro"\nmuestra "salió {tirada}"'
    assert sale(programa) == ["cuatro", "salió 4"]
    assert "if tirada() == 4:" in py(programa)


def test_funcion_sin_datos_con_nombre_de_varias_palabras() -> None:
    programa = """
función número secreto:
    devuelve 7
secreto vale número secreto
muestra secreto más 1
"""
    assert sale(programa) == ["8"]


def test_una_funcion_que_pide_datos_no_se_llama_sola() -> None:
    programa = "función doble con n:\n    devuelve n por 2\nf vale doble\nmuestra f(4)"
    assert sale(programa) == ["8"]
    assert "f = doble" in py(programa)


def test_la_funcion_como_dato_no_se_llama() -> None:
    programa = """
función saludar:
    muestra "hola"
función insistir con acto y veces:
    repite veces veces:
        acto()
insistir con la función saludar y 2
"""
    assert sale(programa) == ["hola", "hola"]


def test_funcion_sin_datos_que_se_pide_dentro_de_otra() -> None:
    programa = """
función base:
    devuelve 10
función total:
    devuelve base más 5
muestra total
"""
    assert sale(programa) == ["15"]


def test_funcion_sin_datos_definida_en_la_consola() -> None:
    sesion_salida: List[str] = []
    sesion = SesionPython(escribir=sesion_salida.append)
    sesion.ejecutar(TIRADA)
    sesion.ejecutar("muestra tirada")
    sesion.ejecutar("x vale tirada\nmuestra x más 1")
    assert sesion_salida == ["4", "5"]


def test_funcion_sin_datos_de_otro_archivo(tmp_path, monkeypatch) -> None:
    from transpilador.python_es import modulos_es

    monkeypatch.chdir(tmp_path)
    (tmp_path / "dados.es").write_text("función tirada:\n    devuelve 6\n", encoding="utf-8")
    try:
        assert sale("usa dados\nmuestra tirada\nx vale tirada\nmuestra x más 1") == ["6", "7"]
    finally:
        modulos_es.olvidar()


# ---------------------------------------------------------------------------
# Objetos nuevos diciendo sus datos
# ---------------------------------------------------------------------------

CLASE_PERRO = "clase Perro con nombre y edad\nfin\n"


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ('rex es un Perro con nombre "Rex" y edad 3', "rex = Perro(nombre='Rex', edad=3)"),
        ("rex es un Perro con nombre Rex y edad 3", "rex = Perro(nombre='Rex', edad=3)"),
        ("rex vale un Perro con nombre Rex y edad 3", "rex = Perro(nombre='Rex', edad=3)"),
        ("rex es una Perro con nombre Rex y edad 3", "rex = Perro(nombre='Rex', edad=3)"),
        ("rex es un Perro que tiene nombre Rex y edad 3", "rex = Perro(nombre='Rex', edad=3)"),
        ("rex es un Perro con nombre Rex", "rex = Perro(nombre='Rex')"),
        ("rex es un nuevo Perro con nombre Rex y edad 3", "rex = Perro(nombre='Rex', edad=3)"),
        ("rex es otro Perro con nombre Rex y edad 3", "rex = Perro(nombre='Rex', edad=3)"),
        ("rex es un Perro llamado Rex con edad 3", "rex = Perro('Rex', edad=3)"),
        ('rex es un Perro llamado "Rex" con edad 3', "rex = Perro('Rex', edad=3)"),
        ("rex es un Perro de nombre Rex y edad 3", "rex = Perro('Rex', edad=3)"),
        ("rex es un Perro que se llama Rex y con edad 3", "rex = Perro('Rex', edad=3)"),
        ("rex es un nuevo Perro llamado Rex con edad 3", "rex = Perro('Rex', edad=3)"),
        ('rex es un Perro con "Rex" y 3', "rex = Perro('Rex', 3)"),
        ("rex es un Perro llamado Rex", "rex = Perro('Rex')"),
        ("rex es un Perro", "rex = Perro()"),
        ("muestra un Perro con nombre Rex y edad 3", "print(Perro(nombre='Rex', edad=3))"),
    ],
)
def test_objeto_nuevo_con_sus_datos(frase: str, esperado: str) -> None:
    assert ultima(CLASE_PERRO + frase) == esperado


def test_objeto_nuevo_con_sus_datos_funciona() -> None:
    assert sale(PERRO + 'rex es un Perro con nombre "Rex" y edad 3\nrex presentarse') == ["Soy Rex y tengo 3 años"]
    assert sale(PERRO + "toby es un Perro llamado Toby con edad 5\ntoby presentarse") == ["Soy Toby y tengo 5 años"]


def test_varios_objetos_nuevos_con_sus_datos_en_una_lista() -> None:
    assert (
        ultima(CLASE_PERRO + "perros vale un Perro con nombre Rex y edad 3, un Perro con nombre Toby y edad 5")
        == "perros = [Perro(nombre='Rex', edad=3), Perro(nombre='Toby', edad=5)]"
    )


def test_un_dato_que_la_clase_no_tiene_no_se_inventa() -> None:
    codigo = ultima(CLASE_PERRO + "rex es un Perro con raza Pastor y edad 3")
    assert "raza=" not in codigo


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("añade un Perro con nombre Rex y edad 3 a perros", "perros.append(Perro(nombre='Rex', edad=3))"),
        ('añade un Perro con nombre "Rex" y edad 3 a perros', "perros.append(Perro(nombre='Rex', edad=3))"),
        ("añade a perros un Perro con nombre Rex y edad 3", "perros.append(Perro(nombre='Rex', edad=3))"),
        ("mete en perros un Perro con nombre Rex y edad 3", "perros.append(Perro(nombre='Rex', edad=3))"),
        ('añade un Perro con "Rex" y 3 a perros', "perros.append(Perro('Rex', 3))"),
        ("añade un Perro llamado Rex con edad 3 a perros", "perros.append(Perro('Rex', edad=3))"),
        ("añade nuevo Perro llamado Rex a perros", "perros.append(Perro('Rex'))"),
        # Dos cosas siguen siendo dos cosas.
        ("añade 4, 5 y 6 a perros", "perros.extend([4, 5, 6])"),
        ("añade pera y uva a perros", "perros.extend(['pera', 'uva'])"),
        ("mete en perros 5", "perros.append(5)"),
    ],
)
def test_anadir_un_objeto_nuevo_a_una_lista(frase: str, esperado: str) -> None:
    assert ultima(CLASE_PERRO + "perros es una lista vacía\n" + frase) == esperado


def test_anadir_varios_objetos_nuevos_a_una_lista() -> None:
    programa = "clase Gato con nombre\nfin\ngatos es una lista vacía\nañade un Gato con Misi y un Gato con Tom a gatos"
    assert ultima(programa) == "gatos.extend([Gato('Misi'), Gato('Tom')])"
    # Lo que la clase no pide son otras cosas, no datos del gato.
    assert ultima("clase Gato con nombre\nfin\ncosas es una lista vacía\nañade un Gato con Misi, 5 y 6 a cosas") == (
        "cosas.extend([Gato('Misi'), 5, 6])"
    )


# ---------------------------------------------------------------------------
# A quién se le hace algo: «rex saluda a Ana»
# ---------------------------------------------------------------------------

SALUDOS = """
clase Persona con nombre:
    método saludar a alguien:
        muestra "{nombre} saluda a {alguien}"
    método perseguir a rival:
        muestra "{nombre} persigue a {el nombre de rival}"
    método ir a sitio:
        muestra "{nombre} va a {sitio}"
ana es una Persona con nombre "Ana"
luis es una Persona con nombre "Luis"
"""


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("ana saluda a Pepe", "Ana saluda a Pepe"),
        ("ana saludar a Pepe", "Ana saluda a Pepe"),
        ("ana saluda con Pepe", "Ana saluda a Pepe"),
        ("ana saluda Pepe", "Ana saluda a Pepe"),
        ("ana persigue a luis", "Ana persigue a Luis"),
        ("ana persigue al luis", "Ana persigue a Luis"),
        ("ana ir a Lugo", "Ana va a Lugo"),
        ("dile a ana que salude a Pepe", "Ana saluda a Pepe"),
    ],
)
def test_a_quien_se_le_hace(frase: str, esperado: str) -> None:
    assert sale(SALUDOS + frase) == [esperado]


MASCOTA = """
clase Mascota con nombre:
    método jugar con amiga:
        muestra "{nombre} juega con {el nombre de amiga}"
    método contar hasta tope:
        muestra "{nombre} cuenta hasta {tope}"
    método mostrar:
        muestra "soy {nombre}"
    método correr hacia sitio:
        muestra "{nombre} corre hacia {sitio}"
    método saltar sobre cosa:
        muestra "{nombre} salta sobre {cosa}"
    método luchar contra rival:
        muestra "{nombre} lucha contra {el nombre de rival}"
    método acercarse al sitio:
        muestra "{nombre} se acerca a {sitio}"
    método sentarse:
        muestra "{nombre} se sienta"
rex es una Mascota con nombre "Rex"
luna es una Mascota llamada "Luna"
"""


@pytest.mark.parametrize(
    "frase, esperado",
    [
        # Verbos que también son otras órdenes: detrás de un objeto que sabe hacerlo, son cosa suya.
        ("rex juega con luna", "Rex juega con Luna"),
        ("rex juega luna", "Rex juega con Luna"),
        ("rex muestra", "soy Rex"),
        ("rex cuenta hasta 3", "Rex cuenta hasta 3"),
        ("rex cuenta 3", "Rex cuenta hasta 3"),
        # Otras maneras de decir a quién o hacia dónde.
        ("rex corre hacia casa", "Rex corre hacia casa"),
        ("rex salta sobre la valla", "Rex salta sobre valla"),
        ("rex salta la valla", "Rex salta sobre valla"),
        ("rex lucha contra luna", "Rex lucha contra Luna"),
        ("luna lucha contra rex", "Luna lucha contra Rex"),
        # Verbos con «se».
        ("rex se acerca al parque", "Rex se acerca a parque"),
        ("rex se sienta", "Rex se sienta"),
        ("rex sentarse", "Rex se sienta"),
        ("haz que rex se siente", "Rex se sienta"),
    ],
)
def test_lo_que_sabe_hacer_un_objeto(frase: str, esperado: str) -> None:
    assert sale(MASCOTA + frase) == [esperado]


def test_se_solo_vale_con_los_verbos_que_llevan_se() -> None:
    assert sale(MASCOTA + "rex se muestra")[0].startswith("Línea ")


def test_de_1_a_3_sigue_siendo_un_rango() -> None:
    assert sale("para cada i de 1 a 3:\n    muestra i") == ["1", "2", "3"]
    assert sale(SALUDOS + "muestra de 1 a 3") == ["[1, 2, 3]"]


@pytest.mark.parametrize(
    "programa",
    [
        "numero vale 5\npara cada n de 1 a numero:\n    muestra n",
        "número vale 5\npara cada n de 1 a número:\n    muestra n",
        "numero vale 5\npara cada n de 1 al numero:\n    muestra n",
        "numero vale 5\npara cada n de 1 hasta numero:\n    muestra n",
        "pide numero como número\npara cada n de 1 a numero:\n    muestra n",
        "total vale 5\npara cada n de 1 a total:\n    muestra n",
    ],
)
def test_de_1_a_una_variable_cuenta_hasta_ella(programa: str) -> None:
    """Con una variable «numero», «de 1 a numero» cuenta hasta ella (no es «convierte 1 a número»)."""
    assert [x for x in sale(programa, ["5"]) if x != "Numero: "] == ["1", "2", "3", "4", "5"]


def test_de_una_variable_a_otra() -> None:
    assert sale("inicio vale 2\nnumero vale 4\npara cada n de inicio a numero:\n    muestra n") == ["2", "3", "4"]


def test_a_numero_sigue_convirtiendo_textos() -> None:
    assert sale('muestra "7" a número por 2') == ["14"]
    assert sale('numero vale 5\ntexto vale "7"\nmuestra texto a numero por 2') == ["14"]
    assert sale("muestra 7 a número") == ["7"]


# ---------------------------------------------------------------------------
# Todo junto: un programa contado como una historia
# ---------------------------------------------------------------------------


def test_la_tienda() -> None:
    programa = """
clase Producto con nombre, precio y cantidad:
    método total:
        devuelve precio por cantidad
    método vender con unidades:
        si unidades es mayor que cantidad:
            muestra "No hay tantas unidades de {nombre}"
            devuelve falso
        cantidad baja en unidades
        devuelve verdadero
    método reponer con unidades:
        cantidad sube en unidades

inventario es una lista vacía
añade un Producto con nombre "pan", precio 1.5 y cantidad 10 a inventario
añade un Producto llamado "leche" con precio 0.9 y cantidad 20 a inventario
añade un Producto con nombre "queso", precio 7 y cantidad 2 a inventario

para cada producto de inventario:
    muestra "{el nombre de producto}: {producto total} euros"

queso es el último de inventario
si queso vende 5:
    muestra "vendido"
si no:
    muestra "no se pudo"
queso repone con 10
muestra la cantidad de queso

valor vale 0
para cada producto de inventario:
    valor aumenta en producto total
muestra "El inventario vale {valor} euros"
"""
    assert sale(programa) == [
        "pan: 15 euros",
        "leche: 18 euros",
        "queso: 14 euros",
        "No hay tantas unidades de queso",
        "no se pudo",
        "12",
        "El inventario vale 117 euros",
    ]


def test_adivina_el_numero() -> None:
    programa = """
función pedir intento:
    pregunta "¿Qué número crees que es?" y guárdalo en respuesta
    devuelve respuesta

secreto vale 7
intentos vale 0
acertado vale falso
mientras no acertado:
    intento vale pedir intento
    intentos aumenta en 1
    si intento es igual a secreto:
        acertado vale verdadero
        muestra "¡Acertaste en {intentos} intentos!"
    si no, si intento es menor que secreto:
        muestra "Más alto"
    si no:
        muestra "Más bajo"

puntos vale 100
puntos baja en intentos por 10
muestra "Tu puntuación: {puntos}"
"""
    salida = [x for x in sale(programa, ["3", "9", "7"]) if not x.startswith("¿")]
    assert salida == ["Más alto", "Más bajo", "¡Acertaste en 3 intentos!", "Tu puntuación: 70"]
