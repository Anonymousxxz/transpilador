"""Contar lo que haces, en primera persona: «entro en fotos», «creo la carpeta web»."""

import pytest

from transpilador.historia import partir
from transpilador.normalizar import en_infinitivo, infinitivos
from transpilador.reglas import todas_las_reglas

from util import comando, traducir


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("entro en fotos", "cd fotos"),
        ("entramos en fotos", "cd fotos"),
        ("entré en fotos", "cd fotos"),
        ("creo la carpeta web", "mkdir web"),
        ("vuelvo atrás", "cd .."),
        ("copio notas.txt a la carpeta copias", "cp -i notas.txt copias"),
        ("busco hola en notas.txt", "grep -n hola notas.txt"),
        ("ejecuto hola.py", "python3 hola.py"),
        ("miro qué hay", "ls"),
        # Lo que se dice antes de contar lo que se va a hacer.
        ("voy a entrar en fotos", "cd fotos"),
        ("vamos a ver los archivos", "ls"),
        ("tengo que crear la carpeta web", "mkdir web"),
        ("hay que crear la carpeta web", "mkdir web"),
        ("quiero saber dónde estoy", "pwd"),
        ("déjame ver los archivos", "ls"),
        ("ahora entro en fotos", "cd fotos"),
        # «voy» sigue siendo «ir»: «voy a fotos» es entrar en fotos.
        ("voy a fotos", "cd fotos"),
    ],
)
def test_primera_persona(frase, esperado):
    assert comando(frase) == esperado


def test_listo_no_es_listar():
    assert traducir("listo") is None


def test_infinitivos():
    assert infinitivos("entro")[:1] == ["entrar"]
    assert "volver" in infinitivos("vuelvo")
    assert infinitivos("creamos") == ["crear", "crea"]
    assert infinitivos("todo") == []
    assert en_infinitivo("voy a crear la carpeta web") == ["crear la carpeta web"]


@pytest.mark.parametrize(
    "historia, frases",
    [
        ("entro en web, creo index.html y lo abro", ["entrar en web", "creo index.html", "abro index.html"]),
        ("creo la carpeta web y entro", ["creo la carpeta web", "entrar en web"]),
        ("crea la carpeta web y voy a entrar", ["crea la carpeta web", "entrar en web"]),
        ("creo notas.txt y luego lo borro", ["creo notas.txt", "borro notas.txt"]),
    ],
)
def test_historias_en_primera_persona(historia, frases):
    pasos = partir(historia, todas_las_reglas())
    assert pasos is not None
    assert [p.frase for p in pasos] == frases
    for paso in pasos:
        assert traducir(paso.frase) is not None, paso.frase
