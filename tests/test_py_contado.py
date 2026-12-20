"""Contado como una historia: en primera persona, con infinitivos y con cortesía.

«creo la carpeta fotos y entro en fotos» es lo mismo que «crea la carpeta
fotos y entra en fotos». Solo se lee así lo que tal cual no se entiende.
"""

import pytest

from transpilador.normalizar import orden_de
from transpilador.python_es import SesionPython

from util import ejecutar


def codigo(frase, antes=()):
    sesion = SesionPython()
    for linea in antes:
        assert sesion.ejecutar(linea)
    lineas = sesion.traducir(frase).codigo.strip().splitlines()
    return "\n".join(x for x in lineas if not x.startswith("import "))


IGUALES = [
    # Primera persona
    ("muestro hola", "muestra hola"),
    ("creo la carpeta fotos", "crea la carpeta fotos"),
    ("guardo 5 en x", "guarda 5 en x"),
    ("creo la carpeta fotos y entro en fotos", "crea la carpeta fotos y entra en fotos"),
    ("yo creo la carpeta web, luego entro en web y creo index.html", "crea la carpeta web, luego entra en web y crea index.html"),
    ("escribo hola en notas.txt", "escribe hola en notas.txt"),
    ("borro el archivo viejo.txt", "borra el archivo viejo.txt"),
    ("copio a.txt a b.txt", "copia a.txt a b.txt"),
    ("repito 3 veces: muestro hola", "repite 3 veces: muestra hola"),
    ("pido un número y lo guardo en n", "pide un número y guárdalo en n"),
    ("vuelvo atrás", "vuelve atrás"),
    ("espero 2 segundos", "espera 2 segundos"),
    ("digo hola", "di hola"),
    ("creamos la carpeta fotos", "crea la carpeta fotos"),
    ("me muevo a la carpeta fotos", "entra en la carpeta fotos"),
    ("defino una función doble con n: devuelvo n por 2", "define una función doble con n: devuelve n por 2"),
    # «voy a...», «tengo que...», «hay que...», «quiero...»
    ("voy a mostrar hola", "muestra hola"),
    ("voy a borrar viejo.txt", "borra viejo.txt"),
    ("tengo que mostrar 2 más 2", "muestra 2 más 2"),
    ("hay que borrar el archivo viejo.txt", "borra el archivo viejo.txt"),
    ("quiero ver los archivos", "ver archivos"),
    ("necesito crear la carpeta fotos", "crea la carpeta fotos"),
    # Infinitivos
    ("mostrar hola", "muestra hola"),
    ("borrar el archivo viejo.txt", "borra el archivo viejo.txt"),
    # Cortesía
    ("por favor muestra hola", "muestra hola"),
    ("por favor, muestra hola", "muestra hola"),
    ("muestra hola, por favor", "muestra hola"),
    ("muestra hola por favor", "muestra hola"),
    ("muestra hola, gracias", "muestra hola"),
    ("¿puedes mostrar hola, por favor?", "muestra hola"),
    ("oye, crea la carpeta fotos porfa", "crea la carpeta fotos"),
]


@pytest.mark.parametrize("contado, orden", IGUALES)
def test_contado_es_lo_mismo_que_la_orden(contado, orden):
    assert codigo(contado) == codigo(orden)
    assert codigo(orden)


@pytest.mark.parametrize(
    "contado, orden",
    [
        ("añado 5 a lista", "añade 5 a lista"),
        ("ordeno lista", "ordena lista"),
        ("sumo 1 a contador", "suma 1 a contador"),
        ("muestro lista", "muestra lista"),
    ],
)
def test_contado_con_variables(contado, orden):
    antes = ["lista vale lista con 3, 1 y 2", "contador vale 0"]
    assert codigo(contado, antes) == codigo(orden, antes)


def test_una_historia_entera(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    historia = "\n".join(
        [
            "creo la carpeta web y entro en web",
            "creo index.html",
            "escribo hola en saludo.txt",
            "muestro el contenido de saludo.txt",
            "vuelvo atrás",
            "cuento de 1 a 3: muestro n",
        ]
    )
    assert ejecutar(historia) == "hola\n1\n2\n3\n"
    assert (tmp_path / "web" / "index.html").exists()
    assert (tmp_path / "web" / "saludo.txt").read_text() == "hola"


def test_lo_que_ya_se_entiende_no_cambia():
    # Una variable que acaba en «o» no es un verbo.
    assert codigo("saldo vale 5") == "saldo = 5"
    assert codigo("muestro vale 5\nmuestra muestro") == "muestro = 5\nprint(muestro)"
    # Entre comillas, «por favor» es parte del texto.
    assert codigo("muestra 'hola, por favor'") == "print('hola, por favor')"
    assert codigo('escribe "gracias"') == "print('gracias')"


def test_solo_cortesia_no_hace_nada():
    assert ejecutar("por favor") == ""


def test_lo_que_no_se_entiende_sigue_sin_entenderse():
    assert "No entiendo" in ejecutar("xyzzy plugh")
    assert "No entiendo" in ejecutar("zarandeo la carpeta fotos")


@pytest.mark.parametrize(
    "infinitivo, orden",
    [
        ("borrar", "borra"), ("crear", "crea"), ("mostrar", "muestra"), ("volver", "vuelve"), ("pedir", "pide"),
        ("escribir", "escribe"), ("leer", "lee"), ("poner", "pon"), ("hacer", "haz"), ("repetir", "repite"),
        ("hola", ""), ("x", ""), ("mar", ""),
    ],
)
def test_la_orden_de_un_infinitivo(infinitivo, orden):
    assert orden_de(infinitivo) == orden
