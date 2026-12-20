"""Clases y objetos en el Python en español: clases, métodos, «su nombre»,
objetos nuevos, herencia, «el padre», cómo se muestran y se comparan.

Las frases se traducen sin el contexto de las demás pruebas (una sesión
vacía), así se ve qué crea cada programa; y los programas se ejecutan para
comprobar lo que enseñan.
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


def sale(texto: str) -> List[str]:
    return correr(texto.strip("\n"))


PERRO_CON_NOMBRE = "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    pass\n"


# ---------------------------------------------------------------------------
# Definir clases
# ---------------------------------------------------------------------------


def test_clase_con_datos() -> None:
    igual(
        "clase Perro con nombre y edad",
        "class Perro:\n    def __init__(self, nombre, edad):\n        self.nombre = nombre\n        self.edad = edad\n    pass",
    )


@pytest.mark.parametrize(
    "frase",
    [
        "clase Perro con nombre",
        "la clase Perro con nombre",
        "crea una clase Perro con nombre",
        "define la clase Perro con nombre",
        "clase llamada Perro con nombre",
        "clase Perro con los datos nombre",
        "clase Perro que tiene nombre",
        "clase Perro que guarda nombre",
    ],
)
def test_clase_formas(frase: str) -> None:
    igual(frase, PERRO_CON_NOMBRE.rstrip("\n"))


def test_clase_vacia() -> None:
    igual("clase Perro", "class Perro:\n    pass")


def test_dato_con_valor_inicial() -> None:
    igual(
        "clase Jugador con nombre y puntos 0",
        "class Jugador:\n    def __init__(self, nombre, puntos=0):\n        self.nombre = nombre\n"
        "        self.puntos = puntos\n    pass",
    )
    # El que tiene valor va al final.
    igual(
        "clase Jugador con puntos 0 y nombre",
        "class Jugador:\n    def __init__(self, nombre, puntos=0):\n        self.puntos = puntos\n"
        "        self.nombre = nombre\n    pass",
    )
    # Con varios del mismo nombre, el número es parte del nombre.
    igual(
        "clase Equipo con jugador 1 y jugador 2",
        "class Equipo:\n    def __init__(self, jugador_1, jugador_2):\n        self.jugador_1 = jugador_1\n"
        "        self.jugador_2 = jugador_2\n    pass",
    )


def test_nombre_de_clase_con_mayusculas_dentro() -> None:
    igual("clase CuentaBancaria", "class CuentaBancaria:\n    pass")
    igual("clase cuenta bancaria", "class CuentaBancaria:\n    pass")


@pytest.mark.parametrize(
    "frase",
    [
        "clase Perro hija de Animal",
        "clase Perro hijo de Animal",
        "clase Perro hereda de Animal",
        "clase Perro que hereda de Animal",
        "clase Perro que es un Animal",
        "clase Perro es un Animal",
        "clase Perro derivada de Animal",
        "clase Perro subclase de Animal",
        "clase Perro basada en Animal",
        "clase Perro un tipo de Animal",
    ],
)
def test_herencia_formas(frase: str) -> None:
    igual("clase Animal\nfin\n" + frase, "class Animal:\n    pass\nclass Perro(Animal):\n    pass")


def test_hija_recibe_los_datos_del_padre() -> None:
    igual(
        "clase Animal con nombre\nfin\nclase Gato que es un Animal con color",
        "class Animal:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    pass\n"
        "class Gato(Animal):\n    def __init__(self, nombre, color):\n        super().__init__(nombre)\n"
        "        self.color = color\n    pass",
    )


def test_tres_generaciones() -> None:
    programa = """
clase A con x
fin
clase B hija de A con y
fin
clase C hija de B con z
fin
c vale nuevo C con 1, 2 y 3
muestra c
"""
    assert sale(programa) == ["C(x=1, y=2, z=3)"]
    assert "class B(A):" in py(programa)


def test_clases_de_errores() -> None:
    igual("clase SinSaldo hija de error", "class SinSaldo(Exception):\n    pass")
    igual("clase DatoMalo hija de error de valor", "class DatoMalo(ValueError):\n    pass")
    igual(
        "clase SinSaldo hija de error con cantidad",
        "class SinSaldo(Exception):\n    def __init__(self, cantidad):\n        super().__init__(cantidad)\n"
        "        self.cantidad = cantidad\n    pass",
    )


def test_lo_de_dentro_en_la_misma_linea() -> None:
    igual("clase Perro sabe ladrar", "class Perro:\n    def ladrar(self):\n        pass")


# ---------------------------------------------------------------------------
# Fichas (clases que solo guardan datos)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    ["ficha Libro con título y autor", "registro Libro con título y autor", "estructura Libro con título y autor",
     "una ficha llamada Libro con título y autor"],
)
def test_ficha(frase: str) -> None:
    igual(frase, "@dataclasses.dataclass(repr=False)\nclass Libro:\n    titulo: object\n    autor: object")


def test_ficha_con_valores() -> None:
    igual(
        "ficha Jugador con puntos 0 y nombre",
        "@dataclasses.dataclass(repr=False)\nclass Jugador:\n    nombre: object\n    puntos: object = 0",
    )


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("ficha vale diccionario con nombre Ana y edad 20", "ficha = {'nombre': 'Ana', 'edad': 20}"),
        ("registro vale lista vacía", "registro = []"),
        ("clase vale 3", "clase = 3"),
        ("muestra hola, es tarde", "print('hola, es tarde')"),
        ("di a Ana que venga", "print('a Ana que venga')"),
        ("x vale 3\nmuestra x", "x = 3\nprint(x)"),
    ],
)
def test_no_roba_otras_frases(frase: str, esperado: str) -> None:
    igual(frase, esperado)


def test_programa_fichas() -> None:
    programa = """
ficha Libro con título y autor
uno vale nuevo Libro con Quijote y Cervantes
otro vale nuevo Libro con Quijote y Cervantes
muestra uno
muestra el autor de uno
muestra uno es igual a otro
"""
    assert sale(programa) == ["Libro(titulo='Quijote', autor='Cervantes')", "Cervantes", "verdadero"]


# ---------------------------------------------------------------------------
# Métodos y «su nombre»
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("verbo", ["sabe", "método", "acción", "función", "puede", "es capaz de"])
def test_metodo_sin_datos(verbo: str) -> None:
    igual(
        "clase Perro\n  %s ladrar\n    muestra guau" % verbo,
        "class Perro:\n    def ladrar(self):\n        print('guau')",
    )


def test_metodo_con_datos() -> None:
    igual(
        "clase Perro\n  método saludar a otro\n    muestra hola otro",
        "class Perro:\n    def saludar(self, otro):\n        print(f'hola {_es.texto(otro)}')",
    )
    igual(
        "clase Perro\n  sabe correr con metros y velocidad\n    muestra metros",
        "class Perro:\n    def correr(self, metros, velocidad):\n        print(metros)",
    )


def test_su_y_mi_son_datos_del_objeto() -> None:
    igual(
        "clase Perro\n  método iniciar con nombre\n    su nombre vale nombre\n    mi edad es 3\n"
        "  método saludar\n    muestra hola, soy mi nombre\n    muestra su edad",
        "class Perro:\n    def iniciar(self, nombre):\n        self.nombre = nombre\n        self.edad = 3\n"
        "    def saludar(self):\n        print(f'hola, soy {_es.texto(self.nombre)}')\n        print(self.edad)",
    )


def test_suma_a_su_dato() -> None:
    igual(
        "clase Contador con cuenta\n  sabe avanzar\n    suma 1 a su cuenta",
        "class Contador:\n    def __init__(self, cuenta):\n        self.cuenta = cuenta\n"
        "    def avanzar(self):\n        self.cuenta += 1",
    )


def test_tiene_dentro_de_la_clase() -> None:
    igual(
        "clase Perro\n  tiene nombre y edad\n  sabe ladrar\n    muestra guau",
        "class Perro:\n    def __init__(self, nombre, edad):\n        self.nombre = nombre\n        self.edad = edad\n"
        "    def ladrar(self):\n        print('guau')",
    )
    igual("clase Perro\n  tiene 4 patas", "class Perro:\n    patas = 4")


def test_tiene_en_una_hija() -> None:
    igual(
        "clase Animal con nombre\nfin\nclase Perro hija de Animal\n  tiene raza",
        "class Animal:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    pass\n"
        "class Perro(Animal):\n    def __init__(self, nombre, raza):\n        super().__init__(nombre)\n"
        "        self.raza = raza",
    )


def test_al_crear() -> None:
    igual(
        "clase Perro\n  al crear\n    su energía vale 10",
        "class Perro:\n    def __init__(self):\n        self.energia = 10",
    )
    igual(
        "clase Perro con nombre\n  al crear\n    su energía vale 10",
        "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n"
        "    def __init__(self, nombre):\n        self.nombre = nombre\n        self.energia = 10",
    )


def test_datos_de_la_clase() -> None:
    igual("clase Perro\n  todos los perros tienen 4 patas\n  todos tienen cola",
          "class Perro:\n    patas = 4\n    cola = True")
    programa = """
clase Perro
  todos los perros tienen 4 patas
  todos tienen cola
rex vale nuevo Perro
muestra las patas de rex
muestra la cola de rex
"""
    assert sale(programa) == ["4", "verdadero"]


def test_cada_uno_su_lista() -> None:
    programa = """
clase Perro con nombre
  sus trucos valen lista vacía
  sabe aprender con truco
    añade truco a sus trucos
fin
rex vale nuevo Perro con Rex
toby vale nuevo Perro con Toby
haz que rex aprenda sentarse
muestra los trucos de rex
muestra los trucos de toby
"""
    assert sale(programa) == ["['sentarse']", "[]"]


# ---------------------------------------------------------------------------
# Cómo se muestra y cómo se compara
# ---------------------------------------------------------------------------


def test_se_muestra_como() -> None:
    cabecera = "class Perro:\n    def __init__(self, nombre):\n        self.nombre = nombre\n"
    igual(
        "clase Perro con nombre: se muestra como perro su nombre",
        cabecera + "    def __repr__(self):\n        return f'perro {_es.texto(self.nombre)}'",
    )
    igual(
        "clase Perro con nombre: al mostrarlo devuelve su nombre",
        cabecera + "    def __repr__(self):\n        return _es.texto(self.nombre)",
    )
    igual(
        "clase Perro con nombre\n  al mostrarlo\n    devuelve su nombre",
        cabecera + "    @_es.clases_texto\n    def __repr__(self):\n        return self.nombre",
    )


def test_programa_se_muestra() -> None:
    programa = """
clase Perro con nombre y edad
  se muestra como el perro su nombre
fin
clase Gato con nombre y edad
  al mostrarlo
    devuelve su edad
fin
rex vale nuevo Perro con Rex y 3
michi vale nuevo Gato con Michi y 2
muestra rex
muestra michi
muestra lista con rex y michi
"""
    assert sale(programa) == ["el perro Rex", "2", "[el perro Rex, 2]"]


def test_comparar() -> None:
    cabecera = "class Perro:\n    def __init__(self, nombre, edad):\n        self.nombre = nombre\n        self.edad = edad\n"
    igual(
        "clase Perro con nombre y edad: se ordenan por edad",
        cabecera + "    def __lt__(self, otro):\n        return self.edad < otro.edad",
    )
    igual(
        "clase Perro con nombre y edad: se ordenan por edad y nombre",
        cabecera + "    def __lt__(self, otro):\n        return (self.edad, self.nombre) < (otro.edad, otro.nombre)",
    )
    igual(
        "clase Perro con nombre y edad: son iguales si tienen el mismo nombre",
        cabecera + "    def __eq__(self, otro):\n        return self.nombre == otro.nombre",
    )
    igual(
        "clase Perro con nombre y edad: dos perros son iguales si tienen el mismo nombre",
        cabecera + "    def __eq__(self, otro):\n        return self.nombre == otro.nombre",
    )
    igual(
        "clase Perro con nombre y edad: es menor que otro si su edad es menor que la edad de otro",
        cabecera + "    def __lt__(self, otro):\n        return self.edad < otro.edad",
    )
    igual(
        "clase Perro con nombre y edad: es igual a otro si su nombre es igual al nombre de otro",
        cabecera + "    def __eq__(self, otro):\n        return self.nombre == otro.nombre",
    )


def test_programa_ordenar_y_comparar() -> None:
    programa = """
clase Perro con nombre y edad
  se ordenan por edad
  son iguales si tienen el mismo nombre
  se muestra como su nombre
fin
rex vale nuevo Perro con Rex y 5
toby vale nuevo Perro con Toby y 2
otro vale nuevo Perro con Rex y 9
perros vale lista con rex y toby
ordena perros
muestra perros
muestra rex es igual a otro
muestra toby es menor que rex
"""
    assert sale(programa) == ["[Toby, Rex]", "verdadero", "verdadero"]


# ---------------------------------------------------------------------------
# Crear objetos
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        "rex vale nuevo Perro con Rex",
        "rex vale un nuevo Perro con Rex",
        "rex es un Perro llamado Rex",
        "rex vale un Perro que se llama Rex",
        "rex vale crea un Perro con Rex",
        "rex vale Perro con Rex",
        "rex es un Perro con Rex",
        "rex vale una instancia de Perro con Rex",
    ],
)
def test_nuevo_objeto(frase: str) -> None:
    igual("clase Perro con nombre\nfin\n" + frase, PERRO_CON_NOMBRE + "rex = Perro('Rex')")


def test_nuevo_objeto_sin_datos() -> None:
    igual("clase Perro\nfin\nrex es un Perro", "class Perro:\n    pass\nrex = Perro()")
    igual("clase Perro\nfin\nrex vale nuevo Perro", "class Perro:\n    pass\nrex = Perro()")


def test_un_objeto_en_una_condicion_sigue_siendo_preguntar_su_clase() -> None:
    igual(
        "clase Perro\nfin\nrex vale un Perro\nsi rex es un Perro: muestra guau",
        "class Perro:\n    pass\nrex = Perro()\nif isinstance(rex, Perro):\n    print('guau')",
    )


def test_nuevo_objeto_con_nombres_de_datos() -> None:
    igual(
        "clase Perro con nombre y edad\nfin\nrex vale nuevo Perro con nombre Rex y edad 3",
        "class Perro:\n    def __init__(self, nombre, edad):\n        self.nombre = nombre\n        self.edad = edad\n"
        "    pass\nrex = Perro(nombre='Rex', edad=3)",
    )


PUNTO = "class Punto:\n    def __init__(self, x, y):\n        self.x = x\n        self.y = y\n    pass\n"


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("perros vale lista con nuevo Perro con Rex y nuevo Perro con Toby", "perros = [Perro('Rex'), Perro('Toby')]"),
        ("perros vale lista con un Perro llamado Rex y un Perro llamado Toby", "perros = [Perro('Rex'), Perro('Toby')]"),
        ("perros vale lista con nuevo Perro con Rex, nuevo Perro con Toby", "perros = [Perro('Rex'), Perro('Toby')]"),
        # Sin «lista»: también son varios perros, no un dato del primero.
        ("perros vale nuevo Perro con Rex y nuevo Perro con Toby", "perros = [Perro('Rex'), Perro('Toby')]"),
        (
            "perros vale nuevo Perro con Rex, nuevo Perro con Toby y nuevo Perro con Luna",
            "perros = [Perro('Rex'), Perro('Toby'), Perro('Luna')]",
        ),
        ("muestra nuevo Perro con Rex y nuevo Perro con Toby", "print(Perro('Rex'), Perro('Toby'))"),
        # Lo que sobra no es otro perro: se deja (y al ejecutarlo avisa de que sobra un dato).
        ("rex vale nuevo Perro con Rex y 3", "rex = Perro('Rex', 3)"),
    ],
)
def test_varios_objetos_seguidos(frase: str, esperado: str) -> None:
    igual("clase Perro con nombre\nfin\n" + frase, PERRO_CON_NOMBRE + esperado)


def test_varios_objetos_con_varios_datos() -> None:
    igual("clase Punto con x e y\nfin\np vale nuevo Punto con 1 y 2", PUNTO + "p = Punto(1, 2)")
    igual(
        "clase Punto con x e y\nfin\nps vale lista con nuevo Punto con 1 y 2 y nuevo Punto con 3 y 4",
        PUNTO + "ps = [Punto(1, 2), Punto(3, 4)]",
    )


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("muestra nuevo Perro con Rex", "print(Perro('Rex'))"),
        ("muestra un Perro llamado Rex", "print(Perro('Rex'))"),
        ("muestra nuevo Perro con nombre Rex", "print(Perro(nombre='Rex'))"),
    ],
)
def test_mostrar_un_objeto_nuevo(frase: str, esperado: str) -> None:
    # «Rex» es el dato del perro, no un texto suelto que mostrar.
    igual("clase Perro con nombre\nfin\n" + frase, PERRO_CON_NOMBRE + esperado)


def test_programa_lista_de_objetos() -> None:
    programa = """
clase Animal con nombre
  sabe hablar
    muestra hola
fin
clase Gato hija de Animal
  sabe hablar
    muestra miau, soy su nombre
fin
clase Perro hija de Animal
  sabe hablar
    muestra guau, soy su nombre
fin
animales vale lista con un Gato llamado Misi y un Perro llamado Rex
para cada animal en animales
  haz que animal hable
fin
muestra nuevo Gato con Tom
"""
    assert sale(programa) == ["miau, soy Misi", "guau, soy Rex", "Gato(nombre='Tom')"]


def test_objeto_que_se_llama_como_su_clase() -> None:
    igual(
        "clase Perro con nombre\nfin\nperro vale nuevo Perro con Rex\nmuestra el nombre de perro",
        PERRO_CON_NOMBRE + "perro = Perro('Rex')\nprint(perro.nombre)",
    )


def test_copia_y_datos_de_un_objeto() -> None:
    base = "clase Perro con nombre\nfin\nrex vale nuevo Perro con Rex\n"
    cabecera = PERRO_CON_NOMBRE + "rex = Perro('Rex')\n"
    igual(base + "toby vale una copia de rex", cabecera + "toby = copy.copy(rex)")
    igual(base + "muestra los datos de rex", cabecera + "print(vars(rex))")


def test_datos_de_un_objeto_y_de_un_diccionario() -> None:
    base = "clase Perro con nombre\nfin\nrex vale nuevo Perro con Rex\n"
    cabecera = PERRO_CON_NOMBRE + "rex = Perro('Rex')\n"
    igual(base + "muestra el nombre de rex", cabecera + "print(rex.nombre)")
    igual(base + "pon el nombre de rex a Toby", cabecera + "rex.nombre = 'Toby'")
    igual(
        "persona vale diccionario con nombre Ana y edad 20\nmuestra el nombre de persona",
        "persona = {'nombre': 'Ana', 'edad': 20}\nprint(persona['nombre'])",
    )


# ---------------------------------------------------------------------------
# Pedirle cosas a un objeto
# ---------------------------------------------------------------------------

BASE_PERRO = "clase Perro\n  sabe ladrar\n    muestra guau\n  sabe saludar a otro\n    muestra hola otro\n" \
    "  sabe sentarse\n    muestra sentado\nfin\nrex vale nuevo Perro\n"
CODIGO_PERRO = "class Perro:\n    def ladrar(self):\n        print('guau')\n    def saludar(self, otro):\n" \
    "        print(f'hola {_es.texto(otro)}')\n    def sentarse(self):\n        print('sentado')\nrex = Perro()\n"


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("haz que rex ladre", "rex.ladrar()"),
        ("haz que el rex ladre", "rex.ladrar()"),
        ("haz que rex salude a Ana", "rex.saludar('Ana')"),
        ("dile a rex que salude a Ana", "rex.saludar('Ana')"),
        ("pídele a rex que se siente", "rex.sentarse()"),
        ("haz que rex se siente", "rex.sentarse()"),
        ("llama al método ladrar de rex", "rex.ladrar()"),
        ("llama a ladrar de rex", "rex.ladrar()"),
        ("usa el método saludar de rex con Ana", "rex.saludar('Ana')"),
        ("rex ladra", "_es.ver(rex.ladrar())"),
        ("haz que rex ladre 3 veces", "for _ in range(3):\n    rex.ladrar()"),
        ("dile a rex que se siente 2 veces", "for _ in range(2):\n    rex.sentarse()"),
        ("haz que rex ladre una vez", "rex.ladrar()"),
        ("haz que rex ladre otra vez", "rex.ladrar()"),
    ],
)
def test_pedir_a_un_objeto(frase: str, esperado: str) -> None:
    igual(BASE_PERRO + frase, CODIGO_PERRO + esperado)


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("usa random", "import random"),
        ("haz que x valga 3", "x = 3"),
        ("función saludar con nombre: muestra hola nombre\nllama a saludar con Ana",
         "def saludar(nombre):\n    print(f'hola {_es.texto(nombre)}')\n_es.ver(saludar('Ana'))"),
    ],
)
def test_otras_frases_con_las_mismas_palabras(frase: str, esperado: str) -> None:
    codigo = Traductor({}, DICCIONARIO).traducir(frase).codigo.strip()
    assert _normal(codigo) == _normal(esperado), codigo


def test_pedir_con_un_numero() -> None:
    igual(
        "clase Cuenta con saldo 0\n  sabe sacar con dinero\n    resta dinero a su saldo\nfin\n"
        "c vale nueva Cuenta\nhaz que c saque 5",
        "class Cuenta:\n    def __init__(self, saldo=0):\n        self.saldo = saldo\n"
        "    def sacar(self, dinero):\n        self.saldo -= dinero\nc = Cuenta()\nc.sacar(5)",
    )


def test_verbo_que_parece_compuesto() -> None:
    # «presentarse» no se conjuga como «sentarse»: «se presente», no «se presiente».
    igual(
        "clase Perro\n  sabe presentarse\n    muestra hola\nfin\nrex vale nuevo Perro\nhaz que rex se presente",
        "class Perro:\n    def presentarse(self):\n        print('hola')\nrex = Perro()\nrex.presentarse()",
    )


PERSONA = """
clase Persona con nombre y edad
  sabe mostrar datos
    muestra mi nombre tiene mi edad años
  sabe cumplir años
    suma 1 a su edad
  sabe leer libro con título
    muestra leyendo título
fin
ana vale nueva Persona con Ana y 30
"""


def test_metodos_de_varias_palabras() -> None:
    codigo = py(PERSONA)
    assert "def mostrar_datos(self):" in codigo
    assert "def cumplir_años(self):" in codigo
    assert "def leer_libro(self, titulo):" in codigo


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("haz que ana cumpla años", "ana.cumplir_años()"),
        ("dile a ana que cumpla años", "ana.cumplir_años()"),
        ("haz que ana muestre datos", "ana.mostrar_datos()"),
        ("pídele a ana que muestre datos", "ana.mostrar_datos()"),
        ("llama a mostrar datos de ana", "ana.mostrar_datos()"),
        ("llama al método cumplir años de ana", "ana.cumplir_años()"),
        ("haz que ana lea libro con Dune", "ana.leer_libro('Dune')"),
    ],
)
def test_pedir_metodos_de_varias_palabras(frase: str, esperado: str) -> None:
    assert py(PERSONA + frase).splitlines()[-1] == esperado


def test_programa_metodos_de_varias_palabras() -> None:
    programa = PERSONA + "haz que ana muestre datos\nhaz que ana cumpla años\nhaz que ana muestre datos"
    assert sale(programa) == ["Ana tiene 30 años", "Ana tiene 31 años"]


def test_nombre_de_varias_palabras_que_no_es_un_metodo() -> None:
    # «muestra» detrás del verbo empieza otra orden: no es parte del nombre.
    igual(
        "clase Perro\n  sabe mostrar muestra hola\nfin",
        "class Perro:\n    def mostrar(self):\n        print('hola')",
    )


def test_no_pide_lo_que_no_sabe() -> None:
    with pytest.raises(Exception):
        py(BASE_PERRO + "haz que rex vuele")
    with pytest.raises(Exception):
        py("haz que ana ladre")


def test_mi_metodo() -> None:
    igual(
        "clase Perro\n  sabe ladrar\n    muestra guau\n  sabe saludar\n    llama a mi método ladrar",
        "class Perro:\n    def ladrar(self):\n        print('guau')\n    def saludar(self):\n        self.ladrar()",
    )


def test_consola_linea_a_linea() -> None:
    salida: List[str] = []
    sesion = SesionPython(escribir=salida.append)
    sesion.ejecutar("clase Perro con nombre\n  sabe ladrar\n    muestra guau, soy su nombre")
    sesion.ejecutar("rex vale nuevo Perro con Rex")
    sesion.ejecutar("haz que rex ladre")
    sesion.ejecutar("rex ladra")
    sesion.ejecutar("muestra el nombre de rex")
    sesion.ejecutar("perro vale nuevo Perro con Toby")
    sesion.ejecutar("haz que perro ladre")
    sesion.ejecutar("muestra Perro")
    assert salida == ["guau, soy Rex", "guau, soy Rex", "Rex", "guau, soy Toby", "clase Perro"]


# ---------------------------------------------------------------------------
# La clase de arriba («el padre»)
# ---------------------------------------------------------------------------


def test_crear_como_el_padre_no_se_repite() -> None:
    igual(
        "clase Animal con nombre\nfin\nclase Perro hija de Animal\n  al crear con nombre y raza\n"
        "    créate como el padre con nombre\n    su raza vale raza",
        "class Animal:\n    def __init__(self, nombre):\n        self.nombre = nombre\n    pass\n"
        "class Perro(Animal):\n    def __init__(self, nombre, raza):\n        super().__init__(nombre)\n"
        "        pass\n        self.raza = raza",
    )


def test_hacer_lo_mismo_que_el_padre() -> None:
    igual(
        "clase Animal\n  sabe hablar\n    muestra hola\nclase Perro hija de Animal\n  sabe hablar\n"
        "    haz lo mismo que el padre\n    muestra guau",
        "class Animal:\n    def hablar(self):\n        print('hola')\nclass Perro(Animal):\n"
        "    def hablar(self):\n        super().hablar()\n        print('guau')",
    )


def test_programa_herencia_y_padre() -> None:
    programa = """
clase Animal
  sabe hablar
    devuelve hola
  sabe comer
    muestra ñam
clase Perro hija de Animal
  sabe hablar
    devuelve lo mismo que el padre
  sabe cenar
    llama al comer del padre
  sabe gruñir
    devuelve hablar del padre
fin
rex vale nuevo Perro
muestra rex habla
haz que rex cene
muestra rex gruñe
"""
    assert sale(programa) == ["hola", "ñam", "hola"]


def test_programa_hija_con_datos_propios() -> None:
    programa = """
clase Animal con nombre
  acción presentarse
    muestra soy mi nombre
clase Gato que es un Animal con color
  acción maullar
    muestra miau, soy su color
fin
michi vale nuevo Gato con Michi y gris
haz que michi se presente
haz que michi maúlle
muestra el nombre de michi
"""
    assert sale(programa) == ["soy Michi", "miau, soy gris", "Michi"]


def test_programa_padre_al_crear() -> None:
    programa = """
clase Animal con nombre
  sabe presentarse
    muestra soy su nombre
fin
clase Perro hija de Animal
  al crear con nombre y raza
    créate como el padre con nombre
    su raza vale raza
  sabe presentarse
    haz lo mismo que el padre
    muestra y soy un su raza
fin
rex vale nuevo Perro con Rex y galgo
haz que rex se presente
"""
    assert sale(programa) == ["soy Rex", "y soy un galgo"]


def test_programa_errores_propios() -> None:
    programa = """
clase SinSaldo hija de error
fin
clase Cuenta con saldo 0
  sabe meter con dinero
    suma dinero a su saldo
  sabe sacar con dinero
    si dinero es mayor que su saldo: lanza SinSaldo con no hay bastante
    resta dinero a su saldo
fin
c vale nueva Cuenta
haz que c meta 10
dile a c que saque 3
muestra el saldo de c
intenta
  haz que c saque 50
si falla
  muestra el error
muestra el saldo de c
"""
    assert sale(programa) == ["7", "no hay bastante", "7"]


def test_ayudas_de_clases() -> None:
    from transpilador.python_es.ayudas import Ayudas

    ayudas = Ayudas()

    class Perro:
        trucos = ayudas.clases_por_objeto([])

        def __init__(self, edad: int) -> None:
            self.edad = edad

        @ayudas.clases_texto
        def __repr__(self) -> str:  # type: ignore[override]
            return self.edad  # type: ignore[return-value]

    a, b = Perro(3), Perro(4)
    a.trucos.append("sentarse")
    assert a.trucos == ["sentarse"] and b.trucos == [] and Perro.trucos == []
    assert repr(a) == "3"
