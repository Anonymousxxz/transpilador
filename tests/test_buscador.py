"""El buscador de la ayuda: encuentra frases aunque se pregunte con otras palabras."""

import pytest

from transpilador.buscador import Buscador, raices, raiz, temas
from transpilador.python_es.diccionario import cargar


@pytest.fixture(scope="module")
def buscador():
    return Buscador(cargar().entradas)


@pytest.mark.parametrize(
    "palabras",
    [
        ("ordeno", "ordenar", "ordena", "ordenas", "Ordenamos"),
        ("muestro", "mostrar", "muestra"),
        ("repito", "repetir", "repite"),
        ("listas", "lista"),
        ("archivos", "archivo"),
    ],
)
def test_las_formas_de_una_palabra_tienen_la_misma_raiz(palabras):
    assert len({raiz(p) for p in palabras}) == 1, [raiz(p) for p in palabras]


def test_raices_quita_lo_que_no_dice_nada():
    assert raices("¿Cómo puedo ordenar una lista?") == ["orden", "list"]
    assert raices("de la que", todas=True) == ["de", "la", "que"]


@pytest.mark.parametrize(
    "pregunta, frase",
    [
        ("ordeno una lista", "ordena numeros"),
        ("borro un archivo", "borra el archivo viejo.txt"),
        ("un bucle", "repite 3 veces"),
        ("leo un archivo", "lee el archivo notas.txt"),
        ("hago una clase", "clase Perro con nombre y edad"),
        ("un número al azar", "n vale un número al azar entre 1 y 10"),
    ],
)
def test_buscar(buscador, pregunta, frase):
    frases = [f for entrada in buscador.buscar(pregunta) for f, _ in entrada.ejemplos]
    assert frase in frases, frases[:8]


def test_buscar_sin_resultados(buscador):
    assert buscador.buscar("xyzzy plugh") == []
    assert buscador.buscar("") == []
    assert buscador.buscar("de la que") == []


def test_por_palabra_pone_primero_las_que_lo_hacen(buscador):
    primera = buscador.por_palabra("ordenar")[0]
    assert primera.ejemplos[0][0].startswith("ordena")


def test_temas():
    por_tema = temas(cargar().entradas)
    assert "Texto" in por_tema and "Órdenes básicas" in por_tema
    assert all(entradas for entradas in por_tema.values())
